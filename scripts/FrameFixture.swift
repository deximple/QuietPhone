// Nonactivating image fixture below the desktop. Receives only a generated test grid.

import AppKit

let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let originX = NSScreen.screens[0].frame.midX - 200
let frame = NSRect(x: originX, y: 0, width: 400, height: 866)
let panel = NSPanel(contentRect: frame, styleMask:[.borderless, .nonactivatingPanel],
                    backing:.buffered, defer:false)
panel.title = "QuietPhone synthetic timing"
panel.hidesOnDeactivate = false
panel.isExcludedFromWindowsMenu = true
panel.ignoresMouseEvents = true
panel.hasShadow = false
panel.level = NSWindow.Level(rawValue: Int(CGWindowLevelForKey(.desktopWindow)) - 1)
panel.isOpaque = true
let view = NSImageView(frame: NSRect(origin: .zero, size: frame.size))
view.imageScaling = .scaleAxesIndependently
guard CommandLine.arguments.count == 2, let image = NSImage(contentsOfFile: CommandLine.arguments[1]) else { exit(4) }
view.image = image
panel.contentView = view
panel.setFrameOrigin(frame.origin)
panel.orderBack(nil)
panel.display()
guard panel.windowNumber > 0, !panel.isKeyWindow else { exit(2) }
DispatchQueue.main.asyncAfter(deadline:.now()+0.4) {
    FileHandle.standardOutput.write(Data("\(panel.windowNumber)\n".utf8))
}
DispatchQueue.global().async {
    _ = readLine()
    DispatchQueue.main.async { NSApp.terminate(nil) }
}
DispatchQueue.main.asyncAfter(deadline:.now()+90) { NSApp.terminate(nil) }
app.run()
