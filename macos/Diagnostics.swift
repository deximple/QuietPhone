// Offline checks. None of these options can construct a device scope or start a microphone.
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
                if args[0] == "--render-agy" { state.engine = .agy }
                try snapshot(state, to: args[1])
            }
        case ("--render-permissions", 2):
            NSApplication.shared.setActivationPolicy(.prohibited)
            let state = Console()
            state.host = HostChecks(checks: ["agent_desktop_on_path": true])
            state.warning = true
            state.message = state.host?.missing ?? ""
            try bitmap(ConnectionSheet(c: state).environment(\.colorScheme, .dark)
                .background(Color.baseQP), width: 455, height: nil, to: args[1])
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
        try await checkShutdown(exe)
        print("QuietPhone \(requiredVersion) · 4 local previews · no microphone, provider or phone")
    }

    static func checkShutdown(_ exe: URL?) async throws {
        let uncertain = FinalPhrase(text: "홈으로", confidence: 0.1, began: 0, tail: 0)
        guard !uncertain.reliable, !uncertain.isStop else { throw LinkFailure.protocolError }
        let unavailable = HostChecks(checks: ["agent_desktop_on_path": true, "screen_capture": true,
            "mirror_process_running": true, "pointer_hit_test": true, "pyobjc_importable": true])
        guard !unavailable.windowCheckReady, unavailable.missing.contains("손쉬운 사용"),
              HostChecks(checks: [:]).windowCheckReady else { throw LinkFailure.protocolError }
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
