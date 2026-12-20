// Each GUI session owns a single line-oriented QuietPhone worker. No shell or clipboard.
import Foundation

let requiredVersion = "0.13.1"
let homeDirectory = FileManager.default.homeDirectoryForCurrentUser
let toolRoots = [
    homeDirectory.appendingPathComponent(".local/bin"),
    homeDirectory.appendingPathComponent(".grok/bin"),
    homeDirectory.appendingPathComponent(".npm-global/bin"),
    URL(fileURLWithPath: "/opt/homebrew/bin"),
    URL(fileURLWithPath: "/usr/local/bin"),
    URL(fileURLWithPath: "/usr/bin")
]

enum Engine: String, CaseIterable, Identifiable, Codable, Sendable {
    case quietphone, agy, claude, codex, grok
    var id: String { rawValue }
    var name: String {
        switch self {
        case .quietphone: "QuietPhone"
        case .agy: "agy"
        case .claude: "Claude Code"
        case .codex: "Codex"
        case .grok: "Grok CLI"
        }
    }
    var path: URL? {
        if self == .quietphone && FileManager.default.isExecutableFile(atPath: AppRuntime.executable.path) {
            return AppRuntime.executable
        }
        return toolRoots.map { $0.appendingPathComponent(rawValue) }
            .first { FileManager.default.isExecutableFile(atPath: $0.path) }
    }
}

struct Scope: Equatable {
    var windowID: Int?
    var clock = false
    var settings = false
    var home = false
    var canOpen: Bool { clock || settings }
    var labels: [String] { (clock ? ["시계", "Clock"] : []) + (settings ? ["설정", "Settings"] : []) }
    var preview: Bool { windowID == nil }
    var summary: String {
        (["아이콘 찾기"] + (clock ? ["시계 열기"] : []) + (settings ? ["설정 열기"] : [])
         + (home && canOpen ? ["홈 복귀"] : [])).joined(separator: " · ")
    }
    func arguments(engine: Engine, connection: PlannerConnection?) -> [String] {
        var options = ["live", "--events", "--engine", engine.rawValue]
        if let connection {
            if !connection.model.isEmpty { options += ["--model", connection.model] }
            if !connection.effort.isEmpty { options += ["--effort", connection.effort] }
        }
        if let windowID {
            options += ["--execute", "--window-id", String(windowID)]
            for label in labels { options += ["--allow-open", label] }
            if home && canOpen { options += ["--allow-home"] }
        }
        return options
    }
}

struct Receipt: Decodable, Sendable {
    struct Payload: Decodable, Sendable {
        struct Metrics: Decodable, Sendable {
            let plan: Double?
            let device: Double?
            let total: Double?
            let tap_up, first_frame: Double?

            // Worker offsets use the same monotonic clock within the child. Add the
            // unmeasured pipe interval to give upper bounds in the app's clock domain.
            func milestones(elapsed: Double, voice: Double?) -> (tap: Double, frame: Double)? {
                guard let tap = tap_up, let frame = first_frame, let total,
                      elapsed.isFinite, (voice ?? 0) >= 0,
                      elapsed >= total + (voice ?? 0) - 0.001,
                      0 <= tap, tap <= frame, frame <= total else { return nil }
                let base = elapsed - total
                return (max(0, base + tap), max(0, base + frame))
            }
        }
        let event, version, engine, intent, window_identity, device_identity, reason, window_check: String?
        let model, effort, connection, cli_version: String?
        let choices: [ModelChoice]?
        let labels: [String]?
        let verified: [Bool]?
        let window_id: Int?
        let valid, can_confirm, preview, input_ready, observation_ready: Bool?
        let checks: [String: Bool]?
        let voice_ms: Metrics?
        let output_tokens_per_second: Double?
        let plan_reused: Bool?
    }
    let ok: Bool
    let command, delivery, effect: String
    let code: String?
    let data: Payload

    var issue: String {
        if delivery == "unknown" || delivery == "submitted" && effect != "verified" {
            return "전송 결과를 확인하지 못했어요. 아이폰을 직접 확인하세요. 자동으로 반복하지 않습니다."
        }
        if data.window_check == "interactive_controls" {
            return "미러링에 연결 안내가 떠 있어요. 직접 연결한 뒤 QuietPhone으로 돌아오세요."
        }
        switch code {
        case "HUMAN_ACTIVE", "FOCUS_CHANGED", "POINTER_CHANGED", "ACTIVITY_UNKNOWN":
            return "미러링에서 포인터를 빼고 다른 Mac 앱으로 돌아오세요."
        case "DEVICE_IDENTITY_UNVERIFIED", "TARGET_CHANGED":
            return "승인이 만료됐거나 창이 바뀌었어요. 미러링 창을 확인하세요."
        case "DEVICE_BUSY": return "다른 작업에서 아이폰을 사용하고 있어요."
        case "SENSITIVE_SCREEN": return "민감한 화면에서 멈췄어요. 직접 안전한 화면으로 이동하세요."
        case "PERMISSION_REQUIRED": return "Mac의 화면 기록과 손쉬운 사용 권한을 확인하세요."
        case "UNSUPPORTED_ACTION": return "지원하지 않거나 허용하지 않은 명령이라 멈췄어요."
        case "TARGET_UNVERIFIED": return "대상 또는 CLI 응답을 확인할 수 없어 멈췄어요."
        case "MIRROR_NOT_RUNNING", "MIRROR_NOT_CONNECTED", "WINDOW_AMBIGUOUS":
            return "iPhone 미러링에 직접 연결한 뒤 창 하나만 남겨 주세요."
        default: return "진행을 멈췄어요. " + (code ?? "연결을 확인하세요.")
        }
    }

    var summary: String {
        if !ok { return issue }
        let labels = data.labels ?? []
        let names = labels.joined(separator: ", ")
        if data.preview == true {
            switch data.intent {
            case "find": return "\(names) 찾기"
            case "check": return "\(names) 표시 여부 확인"
            case "open": return "\(names) 열기"
            case "home": return "홈 화면으로 돌아가기"
            default: return "종료"
            }
        }
        if data.intent == "find", let verified = data.verified, verified.count == labels.count {
            return zip(labels, verified).map { "\($0) \($1 ? "확인" : "미확인")" }.joined(separator: " · ")
        }
        if data.intent == "check" {
            if effect == "verified" { return "\(names) 표시 확인" }
            if effect == "contradicted" { return "이번 화면에서 \(names) 미확인" }
        }
        if effect == "verified" {
            return data.intent == "home" ? "홈 화면 확인" : "\(names) 목적 화면 확인"
        }
        return "결과 미확인"
    }
}

enum LinkFailure: Error {
    case missing, protocolError, input, window, permissions, occupied, version, approval, account
    var detail: String {
        switch self {
        case .account: "설정에서 CLI 로그인과 모델을 다시 확인하세요."
        case .missing: "설정(⌘,)에서 QuietPhone CLI를 준비하세요."
        case .version: "앱과 CLI 버전이 다릅니다. 둘 다 \(requiredVersion)으로 맞춰 주세요."
        case .protocolError: "CLI 응답을 확인하지 못했어요. 입력을 반복하지 마세요."
        case .input: "한 번에 한 문장만 입력하세요. 최대 256바이트입니다."
        case .window: "직접 연결한 iPhone 미러링 창 하나를 홈 화면에 두세요."
        case .permissions: "quietphone doctor로 Mac 권한과 agent-desktop 설치를 확인하세요."
        case .occupied: "다른 창이 승인되어 있어요. 기존 세션은 유지했습니다."
        case .approval: "승인된 창과 일치하지 않아요. 미러링을 확인하세요."
        }
    }
}

@MainActor
final class Worker {
    let process = Process()
    private let input = Pipe()
    private let output = Pipe()
    private var closed = false
    private(set) var ready = false
    init(_ args: [String], executable: URL? = nil, profile: String = "") throws {
        guard let binary = executable ?? Engine.quietphone.path else { throw LinkFailure.missing }
        process.executableURL = binary
        process.arguments = args
        process.currentDirectoryURL = URL(fileURLWithPath: "/")
        process.environment = try Engine.environment(profile: profile)
        process.standardInput = input
        process.standardOutput = output
        process.standardError = FileHandle.nullDevice
    }
    func read(_ receive: (Receipt) throws -> Void) async throws {
        try process.run()
        defer { close() }
        for try await line in output.fileHandleForReading.bytes.lines {
            guard line.utf8.count < 65536 else { throw LinkFailure.protocolError }
            let r = try JSONDecoder().decode(Receipt.self, from: Data(line.utf8))
            if r.data.event == "ready" { ready = true }
            try receive(r)
        }
    }
    func send(_ text: String) throws {
        guard !closed, ready, process.isRunning, !text.isEmpty, text.utf8.count <= 256,
              !text.contains(where: \.isNewline), !text.contains("\0") else { throw LinkFailure.input }
        try input.fileHandleForWriting.write(contentsOf: Data((text + "\n").utf8))
    }
    func close(cancel: Bool = false) {
        if closed { return }
        closed = true
        // The CLI handles this cooperatively. A posted down/up pair may still have to finish.
        if cancel && ready && process.isRunning { kill(process.processIdentifier, SIGUSR1) }
        try? input.fileHandleForWriting.close()
    }
    static func checked(_ args: [String], executable: URL? = nil, profile: String = "") async throws -> Receipt {
        let worker = try Worker(args + ["--json"], executable: executable, profile: profile)
        var answer: Receipt?
        try await worker.read { result in
            guard answer == nil else { throw LinkFailure.protocolError }
            answer = result
        }
        guard let answer else { throw LinkFailure.protocolError }
        return answer
    }
}
