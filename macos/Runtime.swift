import SwiftUI

// The optional private installation has its own versioned uv tool and launcher directories.
enum AppRuntime {
    static let base = homeDirectory.appendingPathComponent("Library/Application Support/QuietPhone/CLI/" + requiredVersion)
    static let executable = base.appendingPathComponent("bin/quietphone")
    static var wheel: URL? {
        Bundle.main.url(forResource: "quietphone-\(requiredVersion)-py3-none-any", withExtension: "whl")
    }
    static var uv: URL? {
        toolRoots.map { $0.appendingPathComponent("uv") }
            .first { FileManager.default.isExecutableFile(atPath: $0.path) }
    }

    static func prepare(in target: URL = base, offline: Bool = false) async throws -> URL {
        guard let uv, let wheel else { throw LinkFailure.missing }
        let process = Process()
        process.executableURL = uv
        process.currentDirectoryURL = URL(fileURLWithPath: "/")
        process.arguments = ["tool", "install", "--no-config", "--no-progress", "--python", "3.12"]
            + (offline ? ["--offline"] : []) + [wheel.path]
        var env = try Engine.environment(profile: "")
        env["UV_TOOL_DIR"] = target.appendingPathComponent("tools").path
        env["UV_TOOL_BIN_DIR"] = target.appendingPathComponent("bin").path
        env["UV_HTTP_TIMEOUT"] = "25"
        process.environment = env
        process.standardError = FileHandle.nullDevice
        process.standardOutput = FileHandle.nullDevice
        process.standardInput = FileHandle.nullDevice
        let success: Bool = try await withCheckedThrowingContinuation { continuation in
            process.terminationHandler = { child in continuation.resume(returning: child.terminationStatus == 0) }
            do { try process.run() } catch { continuation.resume(throwing: error) }
        }
        guard success else { throw LinkFailure.missing }
        let path = target.appendingPathComponent("bin/quietphone")
        let reply = try await Worker.checked(["--version"], executable: path)
        guard reply.ok, reply.data.version == requiredVersion else { throw LinkFailure.version }
        return path
    }
}

struct RuntimeSettings: View {
    @ObservedObject var c: Console
    @Binding var installing: Bool
    @State private var ready = false
    @State private var checking = true
    @State private var summary = "QuietPhone CLI 확인 중"
    @State private var path = ""

    private func inspect() async {
        checking = true
        defer { checking = false }
        path = Engine.quietphone.path?.path.replacingOccurrences(of: homeDirectory.path + "/", with: "~/") ?? ""
        ready = false
        guard !path.isEmpty else { summary = "QuietPhone CLI를 설치하세요."; return }
        do {
            let version = try await Worker.checked(["--version"])
            guard version.ok && version.data.version == requiredVersion else { throw LinkFailure.version }
            ready = true
            summary = "QuietPhone \(requiredVersion) 연결됨"
        } catch { summary = LinkFailure.version.detail }
    }

    private func prepare() {
        guard !installing && !checking else { return }
        installing = true
        summary = "앱 전용 CLI를 준비하고 있습니다."
        Task {
            defer { installing = false }
            do {
                _ = try await AppRuntime.prepare()
                await inspect()
            } catch { summary = "설치에 실패했습니다. uv와 네트워크를 확인하세요." }
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack(spacing: 10) {
                if installing || checking { ProgressView().controlSize(.small) }
                else {
                    Image(systemName: ready ? "checkmark.circle.fill" : "exclamationmark.circle")
                        .foregroundStyle(ready ? Color.mintQP : .cautionQP)
                }
                Text(summary).font(.system(size: 13, weight: .medium))
                Spacer()
                Button("다시 확인") { Task { await inspect() } }.buttonStyle(Chip()).disabled(installing || checking)
            }
            if !path.isEmpty { Text(path).font(.system(size: 11, design: .monospaced)).lineLimit(2) }
            Divider()
            if ready {
                Text("모든 명령은 이 CLI에서 검사합니다. QuietPhone을 선택하면 Mac에서 바로 해석하며 외부 모델을 호출하지 않습니다.")
            } else if AppRuntime.wheel != nil {
                Text("앱에 포함된 CLI를 별도 폴더에 설치합니다. uv가 Python 3.12와 필요한 패키지를 내려받을 수 있습니다. 터미널의 기존 CLI는 유지됩니다.")
                if AppRuntime.uv == nil {
                    Link("uv 설치 안내", destination: URL(string: "https://docs.astral.sh/uv/getting-started/installation/")!)
                }
            } else {
                Link("같은 버전의 CLI 설치 안내", destination: URL(string: "https://github.com/deximple/QuietPhone/blob/v\(requiredVersion)/docs/live.ko.md")!)
            }
        }.font(.callout).foregroundStyle(Color.secondaryQP).fixedSize(horizontal: false, vertical: true)
            .padding(17).background(Color.panelQP, in: RoundedRectangle(cornerRadius: 14))
            .task { await inspect() }
        HStack {
            Spacer()
            Button("닫기") { c.settingsVisible = false }.keyboardShortcut(.cancelAction)
                .buttonStyle(Chip()).disabled(installing)
            if ready {
                Button("QuietPhone 사용") { c.settingsVisible = false; c.select(.quietphone) }
                    .buttonStyle(Chip(filled: true)).disabled(checking)
            } else if AppRuntime.wheel != nil {
                Button("앱 전용 CLI 설치") { prepare() }.buttonStyle(Chip(filled: true))
                    .disabled(AppRuntime.uv == nil || installing || checking)
            }
        }
    }
}
