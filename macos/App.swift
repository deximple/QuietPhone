import SwiftUI
import Carbon.HIToolbox

@MainActor
final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate {
    let state = Console(defaults: .standard)
    private var window: NSWindow?
    private var indicator: NSStatusItem?
    private var shortcut: EventHotKeyRef?
    private var handler: EventHandlerRef?

    func applicationDidFinishLaunching(_ notification: Notification) {
        let menu = NSMenu()
        let product = menu.addItem(withTitle: "QuietPhone", action: nil, keyEquivalent: "")
        let main = NSMenu()
        main.addItem(withTitle: "설정…", action: #selector(settings), keyEquivalent: ",").target = self
        main.addItem(.separator())
        main.addItem(withTitle: "명령 중단", action: #selector(stop), keyEquivalent: ".").target = self
        main.addItem(.separator())
        main.addItem(withTitle: "QuietPhone 종료", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        product.submenu = main
        let edit = menu.addItem(withTitle: "편집", action: nil, keyEquivalent: "")
        let text = NSMenu(title: "편집")
        for (title, action, key) in [
            ("잘라내기", #selector(NSText.cut(_:)), "x"), ("복사", #selector(NSText.copy(_:)), "c"),
            ("붙여넣기", #selector(NSText.paste(_:)), "v"), ("모두 선택", #selector(NSText.selectAll(_:)), "a")
        ] { text.addItem(withTitle: title, action: action, keyEquivalent: key) }
        edit.submenu = text
        NSApp.mainMenu = menu
        let panel = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 846, height: 596),
                             styleMask: [.titled, .closable, .miniaturizable, .fullSizeContentView],
                             backing: .buffered, defer: false)
        panel.title = "QuietPhone"
        panel.titlebarAppearsTransparent = true
        panel.titleVisibility = .hidden
        panel.appearance = NSAppearance(named: .darkAqua)
        panel.isReleasedWhenClosed = false
        panel.isMovableByWindowBackground = true
        panel.delegate = self
        state.onRecording = { [weak self] active in self?.showIndicator(active) }
        state.onShortcut = { [weak self] enabled in self?.register(enabled) ?? false }
        panel.contentView = NSHostingView(rootView: Dashboard(c: state).ignoresSafeArea())
        window = panel
        panel.center()
        panel.makeKeyAndOrderFront(nil)
        NSApp.activate()
    }

    @objc func settings() { state.openSettings() }
    @objc func stop() { state.stop() }

    private func showIndicator(_ active: Bool) {
        if let existing = indicator {
            NSStatusBar.system.removeStatusItem(existing)
            indicator = nil
        }
        if active {
            let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
            item.button?.title = "◼︎  QP"
            item.button?.image = NSImage(systemSymbolName: "mic.fill", accessibilityDescription: "음성 중단")
            item.button?.toolTip = "QuietPhone 음성 중단"
            item.button?.target = self
            item.button?.action = #selector(stop)
            indicator = item
        }
    }

    private func register(_ enabled: Bool) -> Bool {
        if let shortcut { UnregisterEventHotKey(shortcut); self.shortcut = nil }
        if let handler { RemoveEventHandler(handler); self.handler = nil }
        if !enabled { return true }
        var kind = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
        let result = InstallEventHandler(GetApplicationEventTarget(), { _, event, _ in
            var id = EventHotKeyID()
            guard GetEventParameter(event, EventParamName(kEventParamDirectObject),
                                    EventParamType(typeEventHotKeyID), nil,
                                    MemoryLayout<EventHotKeyID>.size, nil, &id) == noErr,
                  id.signature == 0x51504C56, id.id == 1 else { return OSStatus(eventNotHandledErr) }
            Task { @MainActor in (NSApp.delegate as? AppDelegate)?.state.toggleVoice() }
            return noErr
        }, 1, &kind, nil, &handler)
        guard result == noErr else { return false }
        let id = EventHotKeyID(signature: 0x51504C56, id: 1)
        if RegisterEventHotKey(UInt32(kVK_Space), UInt32(controlKey | optionKey), id,
                               GetApplicationEventTarget(), 0, &shortcut) != noErr {
            _ = register(false)
            return false
        }
        return true
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard state.isActive else { return .terminateNow }
        state.stop()
        Task {
            while state.isActive { try? await Task.sleep(for: .milliseconds(50)) }
            sender.reply(toApplicationShouldTerminate: true)
        }
        return .terminateLater
    }
    func windowWillClose(_ notification: Notification) { state.stop() }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    func applicationWillTerminate(_ notification: Notification) { _ = register(false) }
}

@main
struct QuietPhoneApp {
    @MainActor static func launch() {
        let app = NSApplication.shared
        app.setActivationPolicy(.regular)
        let delegate = AppDelegate()
        app.delegate = delegate
        withExtendedLifetime(delegate) { app.run() }
    }

    @MainActor static func main() async {
        signal(SIGPIPE, SIG_IGN)
        let args = Array(CommandLine.arguments.dropFirst())
        if args.isEmpty || args.first?.hasPrefix("-psn_") == true {
            launch()
            return
        }
        do { try await Diagnostics.run(args) }
        catch {
            FileHandle.standardError.write(Data("QuietPhone check failed. No device input.\n".utf8))
            exit(1)
        }
    }
}
