// Console Stream: plays a web page that a console cannot draw on the console's TV.
//
// Spawn's games (spawn.co) draw with WebGPU, which the browser of a Raspberry Pi gives
// no page: on a Pi 5 a game stops at "Spawn can't find a graphics card". A Mac draws
// them. This app is a browser window on Spawn's site. A console's Spawn tape connects
// to it over the home network, and from then the window's picture and sound play on
// the TV, and what the console's players press comes back as if pressed here: the
// same trade Steam Link makes, for one web page. It is not made by Spawn, and shows
// Spawn's site as any browser does.
//
//   Capture.swift  the window's picture and sound, and the encoder
//   Wire.swift     what goes to and from a console, and who may connect
//   Input.swift    the console's keys, mouse and pointer, given to the page
//   Pads.swift     the console's gamepads, given to the page as gamepads
//
// Options, all for trying it out (build.sh makes the app, which needs none):
//
//   --url URL          the page it opens on, and goes home to (https://www.spawn.co/)
//   --port N           where it waits for a console (4264)
//   --mbit N           the most the stream may be, in megabits a second (12)
//   --h264             encode H.264: no Raspberry Pi 5 decodes that in hardware
//   --no-code          take a console without its code, from this Mac alone: a
//                      console is then reached through `ssh -R`, or is a test here
//
// Started from a terminal, it also takes the TV's code as a line typed there.
//   --behind           open the window behind the others and leave the app in front be
//   --probe            open on probe.html, which shows and says what reaches it
//   --busy             and has it draw a picture that is hard to encode
//   --record FILE      write the stream to FILE as if a console were playing
//   --shot FILE        and one picture of it, as a PNG, as it ends
//   --seconds N        how long --record and --shot run before the app quits (10)

import AppKit
import CoreImage
import WebKit

struct Options {
    var url = URL(string: "https://www.spawn.co/")!
    var port = Wire.port
    var mbit = 12.0
    var hevc = true
    var noCode = false
    var behind = false
    var probe = false
    var busy = false
    var record: String?
    var shot: String?
    var seconds = 10.0

    init(_ words: [String]) {
        var rest = words.dropFirst()
        func value() -> String? { rest.isEmpty ? nil : rest.removeFirst() }
        while let word = value() {
            switch word {
            case "--url": if let text = value(), let given = URL(string: text) { url = given }
            case "--port": if let text = value(), let given = UInt16(text) { port = given }
            case "--mbit": if let text = value(), let given = Double(text), given >= 0.5 { mbit = given }
            case "--h264": hevc = false
            case "--no-code": noCode = true
            case "--behind": behind = true
            case "--probe": probe = true
            case "--busy":
                probe = true
                busy = true
            case "--record": record = value()
            case "--shot": shot = value()
            case "--seconds": if let text = value(), let given = Double(text) { seconds = given }
            default:
                if !word.hasPrefix("-psn") { FileHandle.standardError.write(Data("stream: no such option: \(word)\n".utf8)) }
            }
        }
    }
}

func note(_ words: String) {
    print(words)
    fflush(stdout)
}

/// While a console plays, the page must believe it is being looked at and typed
/// into, whatever the Mac's owner is doing in another window: a page that thinks
/// itself in the background stops drawing, and takes no keys.
final class StreamWindow: NSWindow {
    var playing = false {
        didSet {
            guard playing != oldValue else { return }
            NotificationCenter.default.post(name: playing ? NSWindow.didBecomeKeyNotification : NSWindow.didResignKeyNotification, object: self)
        }
    }
    override var isKeyWindow: Bool { playing || super.isKeyWindow }
    override var isMainWindow: Bool { playing || super.isMainWindow }
    override var canBecomeKey: Bool { true }
    // As tall as the page needs, on a small screen too.
    override func constrainFrameRect(_ frame: NSRect, to screen: NSScreen?) -> NSRect { frame }
}

final class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler, NSTextFieldDelegate {
    let options = Options(CommandLine.arguments)
    var window: StreamWindow!
    var web: WKWebView!
    var pointer: PointerView!
    var words: NSTextField!
    var code: NSTextField!
    var input: Input!
    var pads: Pads!
    var server: Server!
    let capture = Capture()
    var encoder: Encoder?
    var awake: NSObjectProtocol?
    var onShow: NSPanel?    // one point of this app kept on the screen while a console plays (pointOnShow)
    var nudge: Timer?       // moves it now and then
    var playingOn: String?
    var said = "Starting."
    var file: FileHandle?
    var lastPicture: CVPixelBuffer?
    var counter: Timer?
    var mbit = 0.0          // what the encoder is asked for now: less than the most, after the console fell behind
    var lastLate = 0.0

    // The page is laid out 1280 by 720, a TV's shape. On a Retina screen the view is
    // 960 by 540 points with the page at three quarters of its size, which is 1920 by
    // 1080 of the screen's own pixels: a 1080p TV's, with nothing scaled.
    var viewSize: NSSize { retina ? NSSize(width: 960, height: 540) : NSSize(width: 1280, height: 720) }
    var retina: Bool { (NSScreen.main?.backingScaleFactor ?? 2) >= 2 }
    let foot: CGFloat = 34

    func applicationDidFinishLaunching(_ notification: Notification) {
        makeMenu()
        makeWindow()
        input = Input(web: web, window: window, pointer: pointer)
        input.speed = retina ? 0.75 : 1.0  // a count of the mouse is a point of the page

        server = Server(port: options.port, open: options.noCode)
        server.rate = Int(options.mbit * 1_000_000 / 8)
        server.stream = ["codec": options.hevc ? "hevc" : "h264", "w": retina ? 1920 : 1280, "h": retina ? 1080 : 720, "fps": 60]
        server.onLate = { [weak self] behind in self?.fellBehind(behind) }
        server.onSaid = { [weak self] line in
            note(line)
            self?.say(line)
        }
        server.onPlayer = { [weak self] name in self?.play(on: name) }
        server.onAskCode = { [weak self] name, wrong in self?.ask(name, wrong: wrong) }
        server.onInput = { [weak self] events in
            self?.input.take(events)
            self?.pads.take(events)
        }
        server.onGo = { [weak self] to in self?.go(to) }
        server.wantKeyFrame = { [weak self] in self?.encoder?.keyFrame() }
        capture.onStopped = { [weak self] why in
            note("capture stopped: \(why)")
            self?.server.stop(why: "The Mac stopped recording its window.")
            self?.say("macOS stopped the recording: \(why)")
        }
        server.start(announce: true)
        // Started from a terminal, the TV's code may be typed there as well as in the
        // window: whoever can type into the terminal is at this Mac all the same.
        Thread.detachNewThread { [weak self] in
            while let line = readLine() {
                let digits = line.filter(\.isNumber)
                guard digits.count == 6 else { continue }
                DispatchQueue.main.async {
                    guard let self, !self.code.isHidden else { return }
                    self.code.stringValue = digits
                    self.typedCode()
                }
            }
        }

        if options.record != nil || options.shot != nil {
            // A stream with no console, to a file: how the capture and the encoder are tried.
            if let path = options.record {
                FileManager.default.createFile(atPath: path, contents: nil)
                file = FileHandle(forWritingAtPath: path)
            }
            DispatchQueue.main.asyncAfter(deadline: .now() + 2) { self.play(on: "a file") }
            DispatchQueue.main.asyncAfter(deadline: .now() + 2 + options.seconds) { self.finishRecording() }
        }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationWillTerminate(_ notification: Notification) {
        server?.stop(why: "Console Stream was closed on the Mac.")
        capture.stop()
    }

    // ------------------------------------------------------------ the window

    func makeMenu() {
        let bar = NSMenu()
        func menu(_ title: String, _ items: [(String, Selector?, String, NSEvent.ModifierFlags)]) {
            let item = NSMenuItem()
            let made = NSMenu(title: title)
            for (name, action, key, with) in items {
                if name == "-" { made.addItem(.separator()); continue }
                let entry = made.addItem(withTitle: name, action: action, keyEquivalent: key)
                entry.keyEquivalentModifierMask = with
            }
            item.submenu = made
            bar.addItem(item)
        }
        menu("Console Stream", [
            ("Forget Every Console…", #selector(forget), "", []),
            ("-", nil, "", []),
            ("Hide Console Stream", #selector(NSApplication.hide(_:)), "h", .command),
            ("Quit Console Stream", #selector(NSApplication.terminate(_:)), "q", .command),
        ])
        menu("Edit", [
            ("Cut", #selector(NSText.cut(_:)), "x", .command), ("Copy", #selector(NSText.copy(_:)), "c", .command),
            ("Paste", #selector(NSText.paste(_:)), "v", .command), ("Select All", #selector(NSText.selectAll(_:)), "a", .command),
        ])
        menu("Page", [
            ("Home", #selector(home), "h", [.command, .shift]), ("Back", #selector(back), "[", .command),
            ("Forward", #selector(forward), "]", .command), ("Reload", #selector(reload), "r", .command),
        ])
        NSApp.mainMenu = bar
    }

    func makeWindow() {
        let size = viewSize
        window = StreamWindow(contentRect: NSRect(x: 0, y: 0, width: size.width, height: size.height + foot),
                              styleMask: [.titled, .closable, .miniaturizable], backing: .buffered, defer: false)
        window.title = "Console Stream"
        window.isReleasedWhenClosed = false
        let all = NSView(frame: NSRect(x: 0, y: 0, width: size.width, height: size.height + foot))

        let how = WKWebViewConfiguration()
        how.mediaTypesRequiringUserActionForPlayback = []
        // What Safari on this Mac says it is. A web view says less, and sites that
        // look for a browser's name take it for something else.
        let system = ProcessInfo.processInfo.operatingSystemVersion
        how.applicationNameForUserAgent = "Version/\(system.majorVersion).\(system.minorVersion) Safari/605.1.15"
        pads = Pads(in: how.userContentController)
        if options.probe { how.userContentController.add(self, name: "probe") }
        web = WKWebView(frame: NSRect(x: 0, y: foot, width: size.width, height: size.height), configuration: how)
        web.navigationDelegate = self
        web.uiDelegate = self
        web.allowsBackForwardNavigationGestures = false
        if retina { web.pageZoom = 0.75 }
        // The page goes on drawing while another window covers this one: the TV is
        // where it is watched. WebKit has no public switch for it.
        if web.responds(to: Selector(("_setWindowOcclusionDetectionEnabled:"))) {
            web.setValue(false, forKey: "windowOcclusionDetectionEnabled")
        }
        pads.web = web
        all.addSubview(web)

        pointer = PointerView(frame: web.frame)
        all.addSubview(pointer, positioned: .above, relativeTo: web)

        words = NSTextField(labelWithString: said)
        words.frame = NSRect(x: 12, y: 8, width: size.width - 24, height: 18)
        words.lineBreakMode = .byTruncatingTail
        words.textColor = .secondaryLabelColor
        all.addSubview(words)
        code = NSTextField(frame: NSRect(x: size.width - 132, y: 6, width: 120, height: 22))
        code.placeholderString = "The TV's code"
        code.isHidden = true
        code.delegate = self
        code.target = self
        code.action = #selector(typedCode)
        all.addSubview(code)

        window.contentView = all
        window.center()
        if options.behind {
            window.orderBack(nil)
        } else {
            window.makeKeyAndOrderFront(nil)
            NSApp.activate(ignoringOtherApps: true)
        }
        window.makeFirstResponder(web)

        if options.probe {
            let page = URL(fileURLWithPath: CommandLine.arguments[0]).deletingLastPathComponent().appendingPathComponent("probe.html")
            let bundled = Bundle.main.url(forResource: "probe", withExtension: "html")
            let found = FileManager.default.fileExists(atPath: page.path) ? page : (bundled ?? page)
            let whole = found.standardizedFileURL.absoluteURL
            let address = options.busy ? URL(string: whole.absoluteString + "#busy") ?? whole : whole
            web.loadFileURL(address, allowingReadAccessTo: whole.deletingLastPathComponent())
        } else {
            web.load(URLRequest(url: options.url))
        }
    }

    func say(_ line: String) {
        said = line
        words?.stringValue = line
    }

    @objc func home() { go("home") }
    @objc func back() { go("back") }
    @objc func forward() { web.goForward() }
    @objc func reload() { go("reload") }

    func go(_ to: String) {
        switch to {
        case "home":
            if options.probe { web.reload() } else { web.load(URLRequest(url: options.url)) }
        case "back": web.goBack()
        case "reload": web.reload()
        default: break
        }
    }

    @objc func forget() {
        let names = Known.names()
        let alert = NSAlert()
        alert.messageText = names.isEmpty ? "No console has been added." : "Forget \(names.joined(separator: ", "))?"
        alert.informativeText = "A console that is forgotten shows a code on its TV the next time it connects, to be typed here."
        if !names.isEmpty { alert.addButton(withTitle: "Forget") }
        alert.addButton(withTitle: names.isEmpty ? "OK" : "Cancel")
        if alert.runModal() == .alertFirstButtonReturn, !names.isEmpty { Known.forgetAll() }
    }

    // ---------------------------------------------------------- a new console

    func ask(_ name: String, wrong: Bool) {
        guard !name.isEmpty else {
            code.isHidden = true
            code.stringValue = ""
            words.frame.size.width = viewSize.width - 24
            if playingOn == nil { say("Waiting for a console.") }
            return
        }
        say(wrong ? "That is not the code on \(name)'s TV. Type it again:" : "\(name) wants to play here. Type the code on its TV:")
        words.frame.size.width = viewSize.width - 156
        code.isHidden = false
        code.stringValue = ""
        if !options.behind {
            NSApp.activate(ignoringOtherApps: true)
            window.makeKeyAndOrderFront(nil)
        }
        window.makeFirstResponder(code)
        NSApp.requestUserAttention(.informationalRequest)
    }

    @objc func typedCode() {
        let digits = code.stringValue.filter(\.isNumber)
        guard digits.count == 6 else { return }
        code.stringValue = ""
        code.isHidden = true
        say("Checking the code.")
        window.makeFirstResponder(web)
        server.typed(digits)
    }

    func control(_ control: NSControl, textView: NSTextView, doCommandBy command: Selector) -> Bool {
        if command == #selector(NSResponder.cancelOperation(_:)) {
            server.declined()
            return true
        }
        return false
    }

    // ---------------------------------------------------------------- playing

    /// One point in a corner of the screen that is this app's and is always on show:
    /// all but clear, above every window, and nothing to the mouse. While a console
    /// plays it is moved a point along and back, every fifteen seconds.
    ///
    /// macOS slows an app none of whose windows can be seen, whatever the app asks
    /// for. With this window behind others the page drew three to six times a second
    /// within a minute of a console leaving, which costs nobody anything. But the
    /// next console to play then got thirty frames a second, not sixty, for as long
    /// as it played. A window of the app's shown, hidden or moved brought sixty back,
    /// for some forty seconds and no longer, whether or not the window could be
    /// seen: so there is one to move, and it is moved before that time is up.
    static func pointOnShow() -> NSPanel {
        let corner = NSScreen.screens.first?.frame.origin ?? .zero
        let point = NSPanel(contentRect: NSRect(origin: corner, size: NSSize(width: 1, height: 1)),
                            styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        point.level = .statusBar
        point.isOpaque = false
        point.backgroundColor = NSColor.black.withAlphaComponent(0.02)
        point.hasShadow = false
        point.ignoresMouseEvents = true
        point.hidesOnDeactivate = false
        point.isExcludedFromWindowsMenu = true
        point.isReleasedWhenClosed = false
        point.collectionBehavior = [.canJoinAllSpaces, .stationary, .ignoresCycle, .fullScreenAuxiliary]
        point.orderFrontRegardless()
        return point
    }

    /// A console began to play, or the one playing left.
    func play(on name: String?) {
        input.reset(playing: name != nil)
        pads.reset()
        playingOn = name
        window.playing = name != nil
        counter?.invalidate()
        counter = nil
        guard let name else {
            capture.stop()
            encoder?.stop()
            encoder = nil
            if let awake { ProcessInfo.processInfo.endActivity(awake) }
            awake = nil
            nudge?.invalidate()
            nudge = nil
            onShow?.orderOut(nil)
            onShow = nil
            say("Waiting for a console.")
            note("the console left")
            return
        }
        note("playing on \(name)")
        say("Playing on \(name).")
        window.makeFirstResponder(web)
        // The screen stays on, and the app is not slowed for being in the background.
        awake = ProcessInfo.processInfo.beginActivity(options: [.userInitiated, .idleDisplaySleepDisabled, .latencyCritical],
                                                      reason: "A console is playing through this Mac")
        if onShow == nil { onShow = Self.pointOnShow() }
        nudge?.invalidate()
        let moves = Timer(timeInterval: 15, repeats: true) { [weak self] _ in
            guard let point = self?.onShow else { return }
            let corner = NSScreen.screens.first?.frame.origin ?? .zero
            point.setFrameOrigin(NSPoint(x: point.frame.origin.x == corner.x ? corner.x + 1 : corner.x, y: corner.y))
        }
        RunLoop.main.add(moves, forMode: .common)
        nudge = moves
        let width = retina ? 1920 : 1280, height = retina ? 1080 : 720
        let fps = 60
        mbit = options.mbit
        server.rate = Int(mbit * 1_000_000 / 8)
        do {
            let made = try Encoder(width: width, height: height, fps: fps, bitsPerSecond: Int(mbit * 1_000_000), hevc: options.hevc)
            made.onFrame = { [weak self] frame, key, taken in
                guard let self else { return }
                if let file = self.file { file.write(frame) } else { self.server.video(frame, key: key, taken: taken) }
            }
            encoder = made
        } catch {
            say("\(error)")
            server.stop(why: "\(error)")
            return
        }
        capture.onPicture = { [weak self] picture, time in
            guard let self else { return }
            self.lastPicture = picture
            self.encoder?.encode(picture, at: time)
        }
        capture.onSound = { [weak self] samples in self?.server.audio(samples) }
        // The web view's place in the window, from the window's top left.
        let inWindow = web.convert(web.bounds, to: nil)
        let part = CGRect(x: inWindow.minX, y: window.frame.height - inWindow.maxY, width: inWindow.width, height: inWindow.height)
        let number = window.windowNumber
        Task { @MainActor in
            do {
                try await self.capture.start(window: number, part: part, width: width, height: height, fps: fps)
                self.encoder?.keyFrame()
            } catch {
                note("capture: \(error)")
                self.say("\(error)")
                self.server.stop(why: "\(error)")
            }
        }
        counter = Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { [weak self] _ in
            self?.server.count { sent, dropped, bytes in
                guard let self, let name = self.playingOn, self.code.isHidden else { return }
                let rate = String(format: "%.1f", Double(bytes) * 8 / 2 / 1_000_000)
                let line = "Playing on \(name): \(sent / 2) pictures a second, \(rate) Mbit/s" + (dropped > 0 ? ", \(dropped) dropped" : "")
                self.say(line)
                note(line)
            }
            self?.recover()
        }
    }

    /// The console said its picture is late: the network carries less than is being
    /// sent. A quarter less is asked of the encoder, down to 1.5 megabits.
    func fellBehind(_ behind: Int) {
        lastLate = ProcessInfo.processInfo.systemUptime
        setRate(max(1.5, mbit * 0.75))
        note("the console is \(behind) ms behind: now \(String(format: "%.1f", mbit)) Mbit/s")
    }

    /// Ten seconds with nothing late: a tenth more, up to the most.
    func recover() {
        guard mbit < options.mbit, ProcessInfo.processInfo.systemUptime - lastLate > 10 else { return }
        lastLate = ProcessInfo.processInfo.systemUptime
        setRate(min(options.mbit, mbit * 1.1))
    }

    func setRate(_ to: Double) {
        mbit = to
        encoder?.setRate(Int(to * 1_000_000))
        let bytes = Int(to * 1_000_000 / 8)
        server.queue.async { self.server.rate = bytes }
    }

    func finishRecording() {
        if let path = options.shot, let picture = lastPicture {
            let image = CIImage(cvPixelBuffer: picture)
            if let space = CGColorSpace(name: CGColorSpace.sRGB) {
                try? CIContext().writePNGRepresentation(of: image, to: URL(fileURLWithPath: path), format: .RGBA8, colorSpace: space)
            }
            note("shot: \(path) \(CVPixelBufferGetWidth(picture))x\(CVPixelBufferGetHeight(picture))")
        } else if options.shot != nil {
            note("shot: no picture came")
        }
        capture.stop()
        encoder?.stop()
        try? file?.close()
        NSApp.terminate(nil)
    }

    // ------------------------------------------------------------- the page

    /// A link that asks for a new window opens here: there is one window.
    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration, for action: WKNavigationAction,
                 windowFeatures: WKWindowFeatures) -> WKWebView? {
        if action.targetFrame == nil { webView.load(action.request) }
        return nil
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        note("page: \(error.localizedDescription)")
        if playingOn == nil { say("The page did not load: \(error.localizedDescription)") }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        note("page: loaded \(webView.url?.absoluteString ?? "")")
    }

    // A page that asks for the pointer (to be looked round in with the mouse) gets
    // it. WebKit asks an app this by two names it has not made public: without them
    // every such game is refused.
    @objc(_webViewDidRequestPointerLock:completionHandler:)
    func webViewDidRequestPointerLock(_ webView: WKWebView, completionHandler: @escaping (Bool) -> Void) {
        note("page: took the pointer")
        input.locked = true
        completionHandler(true)
    }

    @objc(_webViewDidLosePointerLock:)
    func webViewDidLosePointerLock(_ webView: WKWebView) {
        note("page: gave the pointer back")
        input.locked = false
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping () -> Void) {
        completionHandler()  // nobody at the TV could press its button
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping (Bool) -> Void) {
        completionHandler(true)
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        if message.name == "probe" { note("probe: \(message.body)") }
    }
}

/// AppKit swallows an exception raised as the app starts, and the app is then left
/// open and deaf, with nothing said. This says it.
final class StreamApp: NSApplication {
    override func reportException(_ exception: NSException) {
        note("stopped by \(exception.name.rawValue): \(exception.reason ?? "no reason given")")
        for line in exception.callStackSymbols.prefix(14) { note("  " + line) }
        super.reportException(exception)
    }
}

let app = StreamApp.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
