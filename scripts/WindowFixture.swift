// Offscreen, nonactivating test window. No user content, input or screen capture.
import AppKit
let application = NSApplication.shared
application.setActivationPolicy(.accessory)
let right = NSScreen.screens.map { $0.frame.maxX }.max()! + 2000
let frame = NSRect(x: right, y: 0, width: 340, height: 550)
let panel = NSPanel(contentRect: frame, styleMask:[.borderless, .nonactivatingPanel],
                    backing:.buffered, defer:false)
panel.title = "QuietPhone local benchmark"
panel.hidesOnDeactivate = false
panel.isExcludedFromWindowsMenu = true
panel.ignoresMouseEvents = true
panel.hasShadow = false
panel.alphaValue = 0
let view = NSView(frame: NSRect(x:0, y:0, width:340,height:550))
let label = NSTextField(labelWithString:"Synthetic check")
label.frame=NSRect(x:50,y:75,width:188,height:28)
view.addSubview(label)
if CommandLine.arguments.contains("--control") {
    let box = NSView(frame: NSRect(x: 20, y: 50, width: 180, height: 90))
    let button = NSButton(title: "Synthetic control", target: nil, action: nil)
    button.frame = NSRect(x: 0, y: 0, width: 145, height: 35)
    box.addSubview(button)
    view.addSubview(box)
}
panel.contentView = view
panel.setFrameOrigin(frame.origin)
panel.orderBack(nil)
guard panel.windowNumber > 0, !panel.isKeyWindow else { exit(2) }
FileHandle.standardOutput.write(Data("\(panel.windowNumber)\n".utf8))
DispatchQueue.global().async {
    _ = readLine()
    DispatchQueue.main.async { NSApp.terminate(nil) }
}
DispatchQueue.main.asyncAfter(deadline:.now()+40) { NSApp.terminate(nil) }
application.run()
