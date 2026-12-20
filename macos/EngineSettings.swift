import SwiftUI

struct ModelControls: View {
    @Binding var choice: PlannerConnection
    var compact = false

    var body: some View {
        VStack(alignment: .leading, spacing: compact ? 7 : 11) {
            row("모델") {
                Picker("모델", selection: Binding(get: { choice.model }, set: { choice.selectModel($0) })) {
                    ForEach(choice.choices) { model in Text(model.title).tag(model.id) }
                    Divider()
                    Text("CLI 기본").tag("")
                }
            }
            row("추론 강도") {
                Picker("추론 강도", selection: $choice.effort) {
                    ForEach(choice.levels, id: \.self) { level in
                        Text(level == "xhigh" ? "XHigh" : level.capitalized).tag(level)
                    }
                    if choice.engine != .agy || choice.model.isEmpty {
                        Text("CLI 기본").tag("")
                    }
                }.disabled(choice.levels.isEmpty)
            }
        }
    }

    private func row<V: View>(_ label: String, @ViewBuilder content: () -> V) -> some View {
        HStack(spacing: 4) {
            Text(label).foregroundStyle(Color.secondaryQP)
                .font(.system(size: compact ? 11 : 13, weight: .medium))
                .frame(width: compact ? 45 : 72, alignment: .leading)
            content().labelsHidden().controlSize(compact ? .small : .regular)
                .frame(maxWidth: .infinity, alignment: compact ? .trailing : .leading)
        }
    }
}

// Explicitly invoked from Settings. Never relay an account, auth code, or sign-in URL.
@MainActor
final class ConnectionCheck: ObservableObject {
    enum Status { case idle, checking, login, signingIn, ready, unavailable }
    @Published var status = Status.idle
    @Published var draft: PlannerConnection?
    @Published var detail = ""
    private var generation = UUID()
    private var loginProcess: Process?
    private var timeout: Task<Void, Never>?

    var busy: Bool { status == .checking || status == .signingIn }

    func reset() {
        generation = UUID()
        status = .idle
        draft = nil
        detail = ""
        timeout?.cancel()
        timeout = nil
        if loginProcess?.isRunning == true { loginProcess?.terminate() }
        loginProcess = nil
    }

    func inspect(_ engine: Engine, profile: String, prior: PlannerConnection?) {
        guard !busy, engine != .quietphone else { return }
        reset()
        let request = generation
        status = .checking
        Task {
            do {
                let receipt = try await Worker.checked(["engines", "--check", engine.rawValue],
                                                       profile: profile)
                guard request == generation else { return }
                if receipt.data.connection == "login_required" {
                    status = .login
                    return
                }
                let item = try PlannerConnection.checked(receipt, engine: engine, profile: profile, prior: prior)
                draft = item
                status = .ready
            } catch {
                guard request == generation else { return }
                status = .unavailable
                detail = (error as? LinkFailure)?.detail ?? "CLI 버전과 연결 상태를 확인하세요."
            }
        }
    }

    func login(_ engine: Engine, profile: String, prior: PlannerConnection?) {
        guard !busy, let binary = engine.path, !engine.loginArguments.isEmpty else { return }
        reset()
        let request = generation
        do {
            let process = Process()
            process.executableURL = binary
            process.arguments = engine.loginArguments
            process.environment = try Engine.environment(profile: profile)
            process.currentDirectoryURL = URL(fileURLWithPath: "/")
            process.standardInput = FileHandle.nullDevice
            process.standardOutput = FileHandle.nullDevice
            process.standardError = FileHandle.nullDevice
            process.terminationHandler = { [weak self] child in
                let succeeded = child.terminationStatus == 0
                Task { @MainActor [weak self] in
                    guard let self, request == self.generation else { return }
                    self.loginProcess = nil
                    self.timeout?.cancel()
                    self.status = succeeded ? .idle : .login
                    if succeeded { self.inspect(engine, profile: profile, prior: prior) }
                }
            }
            try process.run()
            loginProcess = process
            status = .signingIn
            timeout = Task { [weak self] in
                do { try await Task.sleep(for: .seconds(150)) } catch { return }
                guard let self, request == self.generation else { return }
                self.reset()
                self.status = .login
            }
        } catch {
            status = .unavailable
            detail = "로그인을 시작하지 못했습니다. 선택한 CLI를 확인하세요."
        }
    }
}

struct EngineSettings: View {
    @ObservedObject var c: Console
    @StateObject private var check: ConnectionCheck
    @State private var selected: Engine
    @State private var profile: String
    @State private var profiles: [String] = []
    @State private var installing = false

    init(c: Console, initial: Engine, example: PlannerConnection? = nil) {
        self.c = c
        _selected = State(initialValue: initial)
        _profile = State(initialValue: c.connections[initial]?.profile ?? "")
        let controller = ConnectionCheck()
        if let example { controller.draft = example; controller.status = .ready }
        _check = StateObject(wrappedValue: controller)
    }

    private var saved: PlannerConnection? { c.connections[selected] }
    private var canSave: Bool { check.status == .ready && check.draft?.valid == true }
    private var banner: String {
        if selected.path == nil { return "실행 파일을 찾을 수 없습니다" }
        switch check.status {
        case .idle: return saved == nil ? "연결 전" : "저장됨 · 로그인 재확인 가능"
        case .checking: return "로그인과 모델 목록 확인 중"
        case .signingIn: return "브라우저에서 로그인을 마쳐 주세요"
        case .login: return "로그인이 필요합니다"
        case .ready: return selected == .claude ? "로그인 확인 · 모델 별칭" : "로그인과 모델 목록 확인 완료"
        case .unavailable: return "연결을 확인하지 못했습니다"
        }
    }
    private var binary: String {
        selected.path?.path.replacingOccurrences(of: homeDirectory.path + "/", with: "~/")
            ?? "~/.local/bin/\(selected.rawValue)"
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 17) {
            HStack {
                Label("CLI 연결", systemImage: "terminal").font(.system(size: 19, weight: .semibold))
                Spacer()
                Text("QuietPhone 설정").font(.callout).foregroundStyle(Color.secondaryQP)
            }
            Picker("연결할 CLI", selection: $selected) {
                ForEach(Engine.allCases) { engine in Text(engine.name).tag(engine) }
            }.pickerStyle(.segmented).labelsHidden().disabled(check.busy || installing)
                .frame(maxWidth: .infinity)
            .onChange(of: selected) { _, target in
                check.reset()
                if target == .claude { profiles = Engine.profiles }
                profile = c.connections[target]?.profile ?? ""
            }
            if selected == .quietphone {
                RuntimeSettings(c: c, installing: $installing)
            } else {
                providerBody
            }
        }.padding(24).frame(width: 540).background(Color.baseQP).foregroundStyle(.white)
            .interactiveDismissDisabled(installing)
            .onAppear { if selected == .claude { profiles = Engine.profiles } }
            .onDisappear { check.reset() }
    }

    @ViewBuilder private var providerBody: some View {
        if selected == .claude && !profiles.isEmpty {
            Picker("Claude 프로필", selection: $profile) {
                Text("CLI 기본").tag("")
                ForEach(profiles, id: \.self) { name in Text(name).tag(name) }
            }.disabled(check.busy).onChange(of: profile) { _, _ in check.reset() }
        }
        VStack(alignment: .leading, spacing: 14) {
            HStack(spacing: 10) {
                if check.busy { ProgressView().controlSize(.small) }
                else {
                    Image(systemName: canSave ? "checkmark.circle.fill" : "circle.dotted")
                        .foregroundStyle(canSave ? Color.mintQP : .secondaryQP)
                }
                VStack(alignment: .leading, spacing: 5) {
                    Text(banner).font(.system(size: 13, weight: .semibold))
                        .fixedSize(horizontal: false, vertical: true)
                    Text(binary + (check.draft.map { "  ·  v" + $0.version } ?? ""))
                        .font(.system(size: 11, design: .monospaced)).foregroundStyle(Color.secondaryQP)
                        .lineLimit(1).truncationMode(.middle)
                }
                Spacer()
                if check.status == .signingIn {
                    Button("취소") { check.reset() }.buttonStyle(Chip())
                } else {
                    Button(canSave ? "다시 확인" : "연결 확인") {
                        check.inspect(selected, profile: profile, prior: check.draft ?? saved)
                    }.buttonStyle(Chip(selected: !canSave)).disabled(check.busy || selected.path == nil)
                }
            }
            Divider()
            if let draft = Binding($check.draft), canSave {
                ModelControls(choice: draft)
            } else if selected.path == nil {
                Text("공식 CLI를 설치한 뒤 설정을 다시 여세요. 홈 폴더의 .local/bin과 Homebrew 등 표준 경로를 확인합니다.")
                    .font(.callout).foregroundStyle(Color.secondaryQP).fixedSize(horizontal: false, vertical: true)
            } else if check.status == .login || check.status == .unavailable || check.status == .signingIn {
                if !check.detail.isEmpty { Text(check.detail).foregroundStyle(Color.cautionQP) }
                Text("로그인 창이 열리지 않으면 터미널에서 해당 프로필로 아래 명령을 실행하고 다시 확인하세요.")
                    .fixedSize(horizontal: false, vertical: true).font(.callout).foregroundStyle(Color.secondaryQP)
                HStack {
                    Text(selected.loginHint).font(.system(size: 12, design: .monospaced)).textSelection(.enabled)
                    Spacer()
                    if !check.busy {
                        Button("CLI 로그인") {
                            check.login(selected, profile: profile, prior: saved)
                        }.buttonStyle(Chip(selected: true))
                    }
                }
            } else {
                Text("선택한 CLI의 로그인 상태와 모델 옵션을 확인합니다. 명령을 전송하거나 아이폰을 읽지 않습니다.")
                    .font(.callout).foregroundStyle(Color.secondaryQP).fixedSize(horizontal: false, vertical: true)
            }
        }.padding(17).background(Color.panelQP, in: RoundedRectangle(cornerRadius: 14))
        Text("실행 시 지원 문구가 선택한 서비스로 전달되며 비용이 발생할 수 있습니다. 로그인 정보는 각 CLI가 관리합니다. 연결을 해제해도 로그아웃되지 않습니다.")
            .font(.system(size: 12)).lineSpacing(3).foregroundStyle(Color.secondaryQP)
            .fixedSize(horizontal: false, vertical: true)
        HStack {
            if saved != nil {
                Button("연결 해제") { c.disconnect(selected); check.reset() }.buttonStyle(.plain)
                    .foregroundStyle(Color.cautionQP).disabled(check.busy)
            }
            Spacer()
            Button("닫기") { c.settingsVisible = false }.keyboardShortcut(.cancelAction).buttonStyle(Chip())
            Button("연결하고 사용") {
                if let item = check.draft, item.engine == selected, item.profile == profile {
                    c.saveConnection(item)
                }
            }.buttonStyle(Chip(filled: true)).disabled(!canSave)
        }
    }
}
