import SwiftUI
import ApplicationServices

// These are the checks of the GUI-launched CLI, which can differ from a shell's permissions.
struct HostChecks {
    let checks: [String: Bool]
    func has(_ name: String) -> Bool { checks[name] == true }
    var screen: Bool { has("screen_capture") }
    var accessible: Bool { has("accessibility") }
    var canPost: Bool { has("post_event") }
    var assist: Bool { accessible && canPost }
    var needsPostRequest: Bool { accessible && !canPost }
    var assistPurpose: String {
        if needsPostRequest { return "창 확인 허용됨 · 입력 권한 필요" }
        if !accessible && canPost { return "입력 허용됨 · 창 확인 권한 필요" }
        return helper ? "창 확인 · 앱 열기 · 홈 복귀" : "앱 열기 · 홈 복귀"
    }
    func guidance(askedAccess: Bool) -> String {
        if needsPostRequest {
            return "창 확인은 허용되어 있습니다. 입력 권한을 요청하고 시스템 설정에서 QuietPhone을 확인하세요."
        }
        if !assist && askedAccess {
            return "이미 켜져 있나요? 이전 버전의 권한이 남아 있을 수 있습니다. 손쉬운 사용 목록에서 QuietPhone만 −로 제거한 뒤, 아래 Finder에 표시된 앱을 +로 다시 추가하세요."
        }
        return "시스템 설정에서 QuietPhone을 켜세요. 목록에 없으면 + 로 앱을 추가하세요. 이 창으로 돌아오면 권한을 다시 확인합니다."
    }
    var helper: Bool { has("agent_desktop_on_path") }
    var windowCheckReady: Bool { !helper || has("accessibility") }
    var missing: String {
        if !screen { return "QuietPhone에 화면 기록 권한이 필요합니다." }
        if !has("mirror_process_running") { return LinkFailure.window.detail }
        if !has("pointer_hit_test") { return "포인터 아래의 창을 확인할 수 없어요. 다른 Mac 앱 위로 포인터를 이동하세요." }
        if !has("pyobjc_importable") { return "QuietPhone CLI의 PyObjC 설치를 확인하세요." }
        if !windowCheckReady { return "미러링 창을 확인하려면 QuietPhone에 손쉬운 사용 권한을 허용하세요." }
        if !assist { return "아이콘 찾기만 가능합니다. 앱을 열려면 손쉬운 사용 권한을 확인하세요." }
        if !helper { return "앱을 열려면 agent-desktop을 ~/.local/bin에 설치하세요." }
        if !has("interpreter_stable") { return "앱을 열려면 안정된 경로에 Python을 설치하세요." }
        if !has("skylight_library_present") { return "이 macOS에서 입력 기능을 준비할 수 없어요." }
        return "연결 준비가 끝났습니다."
    }
}

enum Grant {
    case capture, accessibility

    @MainActor func request() {
        switch self {
        case .capture:
            if !CGPreflightScreenCaptureAccess() && CGRequestScreenCaptureAccess() { return }
        case .accessibility:
            if !AXIsProcessTrusted() {
                let flag = kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String
                _ = AXIsProcessTrustedWithOptions([flag: true] as CFDictionary)
            } else if !CGPreflightPostEventAccess() {
                _ = CGRequestPostEventAccess()
            }
        }
        showSettings()
    }

    @MainActor func showSettings() {
        let pane = self == .capture ? "Privacy_ScreenCapture" : "Privacy_Accessibility"
        if let url = URL(string: "x-apple.systempreferences:com.apple.preference.security?" + pane) {
            NSWorkspace.shared.open(url)
        }
    }
}

struct ConnectionSheet: View {
    @ObservedObject var c: Console
    @State private var scope = Scope()
    @State private var askedScreen = false
    @State private var askedAccess = false

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack {
                Label("iPhone 연결", systemImage: "iphone").font(.title2.bold())
                Spacer()
                if c.phase == .checking { ProgressView().controlSize(.small) }
                Button("다시 확인") { c.inspectMirror() }.disabled(!c.idleNow)
            }
            if let host = c.host {
                Text("이 앱을 실행한 Mac의 권한을 확인합니다. 터미널에서 허용한 권한과 다를 수 있습니다.")
                    .font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                VStack(alignment: .leading, spacing: 10) {
                    check("화면 및 시스템 오디오 기록", "아이콘 찾기", host.screen) {
                        if !host.screen {
                            Button(askedScreen ? "설정 열기" : "권한 요청") {
                                if askedScreen { Grant.capture.showSettings() } else {
                                    askedScreen = true
                                    Grant.capture.request()
                                }
                            }
                        }
                    }
                    Divider()
                    check("손쉬운 사용", host.assistPurpose, host.assist) {
                        if !host.assist {
                            Button(host.needsPostRequest ? "입력 권한 요청" : (askedAccess ? "설정 열기" : "권한 요청")) {
                                if askedAccess && !host.needsPostRequest { Grant.accessibility.showSettings() } else {
                                    askedAccess = true
                                    Grant.accessibility.request()
                                }
                            }
                        }
                    }
                    Divider()
                    check("agent-desktop", "창 확인", host.helper) {
                        Text(host.helper ? "설치됨" : "미설치").font(.callout).foregroundStyle(.secondary)
                    }
                }.padding(15).background(.white.opacity(0.055), in: RoundedRectangle(cornerRadius: 12))
                if !host.screen || !host.assist {
                    Text(host.guidance(askedAccess: askedAccess))
                        .font(.callout).fixedSize(horizontal: false, vertical: true).lineSpacing(3)
                    Button("Finder에서 QuietPhone 보기") {
                        NSWorkspace.shared.activateFileViewerSelecting([Bundle.main.bundleURL])
                    }.buttonStyle(.link)
                }
            }
            if let id = c.candidate {
                Divider()
                Text("미러링 창 \(String(id)) 사용").font(.headline)
                Text("직접 연결한 창에서 홈 화면 아이콘을 찾습니다. 창 승인은 QuietPhone CLI와 공유됩니다.")
                    .fixedSize(horizontal: false, vertical: true).font(.callout).foregroundStyle(.secondary)
                Toggle("시계 열기", isOn: $scope.clock).disabled(!c.inputReady)
                Toggle("설정 열기", isOn: $scope.settings).disabled(!c.inputReady)
                Toggle("방금 연 앱에서 홈으로 돌아가기", isOn: $scope.home)
                    .disabled(!c.inputReady || !scope.canOpen)
            }
            if !c.message.isEmpty {
                Text(c.message).foregroundStyle(c.warning ? Color.cautionQP : .secondaryQP)
                    .fixedSize(horizontal: false, vertical: true).font(.callout)
            }
            HStack {
                Spacer()
                Button("닫기") { c.dismissConnection() }.keyboardShortcut(.cancelAction)
                if let id = c.candidate {
                    Button("이 창 허용") {
                        scope.windowID = id
                        c.approve(scope)
                    }.buttonStyle(.borderedProminent).disabled(!c.idleNow || (scope.canOpen && !c.inputReady))
                }
            }
        }.padding(24).frame(width: 455)
            .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
                // Returning from System Settings only refreshes host checks and the candidate.
                // It cannot approve a window, start listening or dispatch a command.
                guard c.connectionVisible, c.idleNow, let host = c.host,
                      !host.screen || !host.assist else { return }
                c.inspectMirror()
            }
            .onChange(of: c.inputReady) { _, ready in if !ready { scope = Scope() } }
            .onChange(of: c.candidate) { old, new in
                if let old, old != new { scope = Scope() }
            }
    }

    func check<Content: View>(_ title: String, _ purpose: String, _ ok: Bool,
                            @ViewBuilder controls: () -> Content) -> some View {
        HStack(spacing: 10) {
            Image(systemName: ok ? "checkmark.circle.fill" : "exclamationmark.circle.fill")
                .foregroundStyle(ok ? Color.mintQP : .cautionQP).font(.system(size: 17))
                .accessibilityLabel(ok ? "확인됨" : "확인 필요")
            VStack(alignment: .leading, spacing: 3) {
                Text(title).font(.system(size: 13, weight: .medium))
                Text(purpose).font(.system(size: 11)).foregroundStyle(.secondary)
            }
            Spacer()
            controls()
        }
    }
}
