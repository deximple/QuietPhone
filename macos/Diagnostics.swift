// Diagnostics never construct a device scope or start a microphone.
// Provider status is queried only when the caller explicitly selects --check-engine.
import SwiftUI

@MainActor
enum Diagnostics {
    static func run(_ args: [String]) async throws {
        switch (args.first, args.count) {
        case ("--icon", 2), ("--render", 2), ("--render-agy", 2), ("--render-result", 3):
            NSApplication.shared.setActivationPolicy(.prohibited)
            if args[0] == "--icon" {
                try render(Mark().scaleEffect(24).frame(width: 1024, height: 1024), to: args[1])
            } else {
                let state = Console(executable: args.count == 3 ? URL(fileURLWithPath: args[2]) : nil)
                if args[0] == "--render-result" {
                    state.submit("설정이랑 시계 찾아 줘")
                    try await wait { !state.history.isEmpty }
                    state.stop()
                    try await wait { state.idleNow }
                }
                if args[0] == "--render-agy" { state.saveConnection(exampleConnection()) }
                try snapshot(state, to: args[1])
            }
        case ("--render-settings", 2), ("--render-picker", 2):
            NSApplication.shared.setActivationPolicy(.prohibited)
            let console = Console()
            let connected = exampleConnection()
            console.saveConnection(connected)
            if args[0] == "--render-settings" {
                try bitmap(EngineSettings(c: console, initial: .agy, example: connected)
                    .environment(\.colorScheme, .dark)
                    .background(Color.baseQP), width: 540, height: nil, to: args[1])
            } else {
                try snapshot(console, to: args[1])
            }
        case ("--render-permissions", 2):
            NSApplication.shared.setActivationPolicy(.prohibited)
            let state = Console()
            state.host = HostChecks(checks: ["agent_desktop_on_path": true])
            state.warning = true
            state.message = state.host?.missing ?? ""
            try bitmap(ConnectionSheet(c: state).environment(\.colorScheme, .dark)
                .background(Color.baseQP), width: 455, height: nil, to: args[1])
        case ("--check-bundled-cli", 1):
            // Only an isolated, offline installation. Never change the person's CLI.
            let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
            try FileManager.default.createDirectory(at: root, withIntermediateDirectories: false)
            defer { try? FileManager.default.removeItem(at: root) }
            let binary = try await AppRuntime.prepare(in: root, offline: true)
            try await check(binary)
        case ("--check-engine", 2...3):
            guard let engine = Engine(rawValue: args[1]), engine != .quietphone else { throw LinkFailure.input }
            let exe = args.count == 3 ? URL(fileURLWithPath: args[2]) : nil
            let receipt = try await Worker.checked(["engines", "--check", engine.rawValue], executable: exe)
            if receipt.data.connection == "login_required" {
                print("\(engine.name) login required")
                return
            }
            let item = try PlannerConnection.checked(receipt, engine: engine, profile: "", prior: nil)
            print("\(engine.name) · \(item.choices.count) model choices · no prompt")
        case ("--host-check", 1):
            // Run the ordinary public doctor inside this app's launch context. No capture.
            let report = try await Worker.checked(["doctor"])
            let values = try JSONEncoder().encode(report.data.checks ?? [:])
            FileHandle.standardOutput.write(values)
        case ("--self-test", 1...2):
            let exe = args.count == 2 ? URL(fileURLWithPath: args[1]) : nil
            try await check(exe)
        case ("--probe", 2...3):
            guard ["ko", "en"].contains(args[1]) else { throw SpeechFailure.invalid }
            let phrase = try await analyzeSample(speechLocale(args[1]))
            guard phrase.isStop || phrase.reliable else { throw SpeechFailure.invalid }
            let exe = args.count == 3 ? URL(fileURLWithPath: args[2]) : nil
            // Transcribed sample data can only ever be previewed with the local parser.
            let state = Console(executable: exe)
            state.submit(phrase.text)
            try await wait { state.idleNow || !state.history.isEmpty }
            state.stop()
            guard let record = state.history.first, record.ok else { throw LinkFailure.protocolError }
            print("preview \(record.title) confidence=\(phrase.confidence) tail_ms=\(phrase.tail) plan_ms=\(record.plan ?? 0)")
        default:
            throw LinkFailure.input
        }
    }

    static func wait(until condition: () -> Bool) async throws {
        let end = uptimeMS() + 6000
        while !condition() {
            if uptimeMS() > end { throw LinkFailure.protocolError }
            try await Task.sleep(for: .milliseconds(5))
        }
    }

    static func check(_ exe: URL?) async throws {
        let result = try await Worker.checked(["--version"], executable: exe)
        guard result.data.version == requiredVersion else { throw LinkFailure.version }
        let state = Console(executable: exe)
        for (i, command) in ["설정이랑 시계 찾아 줘", "Open Clock.", "홈으로", "멈춰"].enumerated() {
            state.submit(command)
            try await wait { state.history.count > i || state.idleNow }
            guard state.history.count > i, state.history.first?.ok == true, !state.mic,
                  state.history.first?.phone == nil else { throw LinkFailure.protocolError }
        }
        try await wait { state.idleNow }
        guard !state.warning, state.scope.preview else { throw LinkFailure.protocolError }
        try checkConnectionSettings()
        let timing = Receipt.Payload.Metrics(plan: 2, device: 950, total: 955, tap_up: 530, first_frame: 775)
        let mic = timing.milestones(elapsed: 1460, voice: 500)
        let text = timing.milestones(elapsed: 960, voice: nil)
        guard mic?.tap == 1035, mic?.frame == 1280, text?.frame == 780,
              timing.milestones(elapsed: 1450, voice: 500) == nil,
              Receipt.Payload.Metrics(plan: nil, device: nil, total: 200, tap_up: 110, first_frame: 95)
                .milestones(elapsed: 220, voice: nil) == nil else { throw LinkFailure.protocolError }
        try await checkShutdown(exe)
        print("QuietPhone \(requiredVersion) · 4 local previews · no microphone, provider or phone")
    }

    static func exampleConnection() -> PlannerConnection {
        PlannerConnection(engine: .agy, profile: "", version: "1.6.1", choices: [
            ModelChoice(id: "gemini-4-carbon", title: "Gemini Carbon", efforts: ["low", "medium", "high"]),
            ModelChoice(id: "gemini-helium", title: "Gemini Helium", efforts: ["low", "medium", "high", "xhigh"])
        ], model: "gemini-helium", effort: "xhigh")
    }

    static func checkConnectionSettings() throws {
        var choice = exampleConnection()
        guard choice.valid, choice.variant == "gemini-helium-xhigh" else { throw LinkFailure.protocolError }
        choice.selectModel("gemini-4-carbon")
        guard choice.effort == "low" else { throw LinkFailure.protocolError }
        choice.effort = "xhigh"
        guard !choice.valid else { throw LinkFailure.protocolError }
        choice.selectModel("")
        guard choice.valid, choice.variant == nil, choice.effort.isEmpty else { throw LinkFailure.protocolError }
        let settings = "dev.inmove.quietphone.test." + UUID().uuidString
        guard let prefs = UserDefaults(suiteName: settings) else { throw LinkFailure.protocolError }
        defer { prefs.removePersistentDomain(forName: settings) }
        let first = Console(defaults: prefs)
        first.saveConnection(exampleConnection())
        let second = Console(defaults: prefs)
        guard second.engine == .quietphone, let saved = second.connections[.agy],
              saved == exampleConnection(), second.scope.preview else { throw LinkFailure.protocolError }
        let argv = Scope().arguments(engine: .agy, connection: saved)
        guard argv.suffix(4) == ["--model", "gemini-helium", "--effort", "xhigh"],
              !argv.contains("--execute") else { throw LinkFailure.protocolError }
        second.disconnect(.agy)
        guard Console(defaults: prefs).connections.isEmpty else { throw LinkFailure.protocolError }
    }

    static func checkShutdown(_ exe: URL?) async throws {
        let uncertain = FinalPhrase(text: "홈으로", confidence: 0.1, began: 0, tail: 0, signalEnded: 0)
        guard !uncertain.reliable, !uncertain.isStop else { throw LinkFailure.protocolError }
        let unavailable = HostChecks(checks: ["agent_desktop_on_path": true, "screen_capture": true,
            "mirror_process_running": true, "pointer_hit_test": true, "pyobjc_importable": true])
        guard !unavailable.windowCheckReady, unavailable.missing.contains("손쉬운 사용"),
              HostChecks(checks: [:]).windowCheckReady else { throw LinkFailure.protocolError }
        let partial = HostChecks(checks: ["accessibility": true, "post_event": false])
        guard partial.windowCheckReady, !partial.assist, partial.needsPostRequest,
              partial.guidance(askedAccess: true).contains("입력 권한"),
              partial.assistPurpose.contains("입력 권한 필요"),
              unavailable.guidance(askedAccess: true).contains("QuietPhone만"),
              !unavailable.guidance(askedAccess: false).contains("제거") else {
            throw LinkFailure.protocolError
        }
        // Suspend the simulated feed in cleanup until the indicator has been checked.
        let (gate, latch) = AsyncStream<Void>.makeStream()
        let state = Console(executable: exe) { _, emit in
            await emit(.ready)
            await Task.detached { for await _ in gate {} }.value
        }
        var indicator: [Bool] = []
        state.onRecording = { indicator.append($0) }
        state.toggleVoice()
        try await wait { state.hearing }
        state.stop()
        let stopping = state.mic && state.phase == .stopping && indicator == [true]
        latch.finish()
        try await wait { state.idleNow }
        guard stopping, !state.mic, !state.hearing, indicator == [true, false],
              state.history.isEmpty else { throw LinkFailure.protocolError }
    }

    static func snapshot(_ state: Console, to path: String) throws {
        try bitmap(Dashboard(c: state), width: 846, height: 596, to: path)
    }

    static func bitmap<V: View>(_ root: V, width: CGFloat, height: CGFloat?, to path: String) throws {
        let content = NSHostingView(rootView: root)
        content.appearance = NSAppearance(named: .darkAqua)
        content.frame = NSRect(x: 0, y: 0, width: width, height: height ?? content.fittingSize.height)
        let window = NSWindow(contentRect: content.bounds, styleMask: .borderless,
                              backing: .buffered, defer: true)
        window.appearance = content.appearance
        window.contentView = content
        content.layoutSubtreeIfNeeded()
        guard let rep = content.bitmapImageRepForCachingDisplay(in: content.bounds)
            else { throw LinkFailure.protocolError }
        content.cacheDisplay(in: content.bounds, to: rep)
        guard let png = rep.representation(using: .png, properties: [:]) else { throw LinkFailure.protocolError }
        try png.write(to: URL(fileURLWithPath: path), options: .atomic)
    }

    static func render<V: View>(_ view: V, to path: String) throws {
        let renderer = ImageRenderer(content: view)
        guard let image = renderer.cgImage,
              let png = NSBitmapImageRep(cgImage: image).representation(using: .png, properties: [:])
            else { throw LinkFailure.protocolError }
        try png.write(to: URL(fileURLWithPath: path), options: .atomic)
    }
}
