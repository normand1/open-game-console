// Open Game Console for the Mac: the console's own page for sending it games, in a
// window of its own with a Dock icon to drop games on.
//
// The page is the console's (store/pi/portal/page in the console's repository): this
// program finds the console on the network, shows that page, and gives it what a
// browser's tab cannot: files chosen from a panel, and games dropped on the Dock icon,
// which it sends itself the way the page does (in pieces, to the same calls), so they
// show on the page like any other.
//
//   build.sh builds "Open Game Console.app" from this file.
//
// For trying it out, from a terminal:
//   --console HOST[:PORT]   go to this address, and look nowhere else (or OGC_CONSOLE)
//   --snapshot FILE.png     a picture of the window after --after seconds (6), then quit
//   --run-script FILE.js    run in the console's page a second after it loads, once: to
//                           press its buttons with nobody at the keyboard
//   any other argument      a file or folder to send, as if dropped on the Dock icon

import AppKit
import Network
import WebKit

let defaultHost = "open-game-console.local"
let defaultPort = 4263
let serviceType = "_ogconsole._tcp"
let pieceSize = 8 * 1024 * 1024
let shell = NSColor(srgbRed: 0x22 / 255.0, green: 0x23 / 255.0, blue: 0x26 / 255.0, alpha: 1)

/// Where a console's receiver answers.
struct Where: Equatable {
    let host: String
    let port: Int

    var base: String { host.contains(":") ? "http://[\(host)]:\(port)" : "http://\(host):\(port)" }
    var words: String { port == defaultPort ? host : "\(host):\(port)" }

    init(host: String, port: Int) {
        self.host = host
        self.port = port
    }

    /// What a person typed: a name or an address, with or without http:// and a port.
    init?(typed: String) {
        var text = typed.trimmingCharacters(in: .whitespacesAndNewlines)
        for start in ["http://", "https://"] where text.lowercased().hasPrefix(start) {
            text = String(text.dropFirst(start.count))
        }
        if let slash = text.firstIndex(of: "/") { text = String(text[..<slash]) }
        var port = defaultPort
        if let colon = text.lastIndex(of: ":"), !text.hasSuffix("]"), text.filter({ $0 == ":" }).count == 1 || text.contains("]") {
            guard let number = Int(text[text.index(after: colon)...]), (1...65535).contains(number) else { return nil }
            port = number
            text = String(text[..<colon])
        }
        text = text.trimmingCharacters(in: CharacterSet(charactersIn: "[]"))
        let allowed = CharacterSet.alphanumerics.union(CharacterSet(charactersIn: ".-:"))
        guard !text.isEmpty, text.unicodeScalars.allSatisfy({ allowed.contains($0) }) else { return nil }
        self.init(host: text, port: port)
    }
}

/// A line for whoever started this from a terminal: where it looked and what answered.
func note(_ words: String) {
    FileHandle.standardError.write(Data(("[console] " + words + "\n").utf8))
}

/// Something to say to the person, in the console's words where it gave any.
struct Wrong: Error {
    let words: String
}

/// One call to the console, waited for. Not for the main thread.
func ask(_ console: Where, _ method: String, _ path: String, token: String = "", json: Any? = nil, body: Data? = nil,
         timeout: TimeInterval = 30) throws -> (Int, [String: Any]) {
    guard let url = URL(string: console.base + path) else { throw Wrong(words: "That is no address.") }
    var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: timeout)
    request.httpMethod = method
    if !token.isEmpty { request.setValue(token, forHTTPHeaderField: "X-Console-Computer") }
    if let json = json {
        request.httpBody = try JSONSerialization.data(withJSONObject: json)
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
    } else if let body = body {
        request.httpBody = body
        request.setValue("application/octet-stream", forHTTPHeaderField: "Content-Type")
    } else if method == "POST" {
        request.httpBody = Data("{}".utf8)
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
    }
    let done = DispatchSemaphore(value: 0)
    var answer: (Data?, URLResponse?, Error?) = (nil, nil, nil)
    URLSession.shared.dataTask(with: request) { data, response, error in
        answer = (data, response, error)
        done.signal()
    }.resume()
    done.wait()
    if let error = answer.2 { throw error }
    let status = (answer.1 as? HTTPURLResponse)?.statusCode ?? 0
    let said = (try? JSONSerialization.jsonObject(with: answer.0 ?? Data())) as? [String: Any] ?? [:]
    return (status, said)
}

/// The files of what was dropped, each with the name the console is told: a folder's
/// files keep their path from the folder's own name down, which is how the console
/// knows a game's folder.
func gather(_ urls: [URL]) -> [(name: String, url: URL, size: Int)] {
    func junk(_ name: String) -> Bool {
        let last = (name as NSString).lastPathComponent
        return last == ".DS_Store" || last.hasPrefix("._") || last == "Thumbs.db" || last == "desktop.ini"
            || name.contains("__MACOSX/")
    }
    var found: [(name: String, url: URL, size: Int)] = []
    let files = FileManager.default
    for url in urls {
        var folder: ObjCBool = false
        guard files.fileExists(atPath: url.path, isDirectory: &folder) else { continue }
        if folder.boolValue {
            let top = url.standardizedFileURL
            let walk = files.enumerator(at: top, includingPropertiesForKeys: [.isRegularFileKey, .fileSizeKey])
            while let file = walk?.nextObject() as? URL {
                let values = try? file.resourceValues(forKeys: [.isRegularFileKey, .fileSizeKey])
                guard values?.isRegularFile == true else { continue }
                let inside = file.standardizedFileURL.path.dropFirst(top.path.count).drop(while: { $0 == "/" })
                found.append((name: top.lastPathComponent + "/" + inside, url: file, size: values?.fileSize ?? 0))
            }
        } else {
            let size = (try? url.resourceValues(forKeys: [.fileSizeKey]))?.fileSize ?? 0
            found.append((name: url.lastPathComponent, url: url, size: size))
        }
    }
    return found.filter { !junk($0.name) }.sorted { $0.name < $1.name }
}

/// Sends files as one batch, in pieces, going on from where the console says a file
/// stands when a piece fails. Not for the main thread.
func upload(_ files: [(name: String, url: URL, size: Int)], to console: Where, token: String) throws {
    let (status, batch) = try ask(console, "POST", "/api/batches", token: token,
                                  json: ["files": files.map { ["name": $0.name, "size": $0.size] }])
    guard status == 200, let id = batch["batch"] as? String, let listed = batch["files"] as? [[String: Any]] else {
        throw Wrong(words: batch["error"] as? String ?? "The console would not take them.")
    }
    var tries = 0
    for about in listed {
        guard let n = about["n"] as? Int, n < files.count, let size = about["size"] as? Int else { continue }
        var have = about["have"] as? Int ?? 0
        guard size > 0 else { continue }
        let handle = try FileHandle(forReadingFrom: files[n].url)
        defer { try? handle.close() }
        while have < size {
            try handle.seek(toOffset: UInt64(have))
            let piece = handle.readData(ofLength: min(pieceSize, size - have))
            if piece.isEmpty { throw Wrong(words: "\(files[n].name) is shorter than it was when this began.") }
            do {
                let (status, said) = try ask(console, "PUT", "/api/batches/\(id)/\(n)?offset=\(have)", token: token,
                                             body: piece, timeout: 120)
                if status == 200 || status == 409, let stands = said["have"] as? Int {
                    have = stands
                    if status == 200 { tries = 0 }
                } else if status == 403 {
                    throw Wrong(words: "The console no longer trusts this Mac. Type the code on its TV again.")
                } else {
                    throw Wrong(words: said["error"] as? String ?? "The console refused \(files[n].name).")
                }
            } catch let wrong as Wrong {
                throw wrong
            } catch {
                // The link dropped: wait, ask the console where the file stands, and go on.
                tries += 1
                if tries > 10 {
                    throw Wrong(words: "The console cannot be reached. What arrived is kept: send the same files again to go on from there.")
                }
                Thread.sleep(forTimeInterval: Double(min(tries, 8)))
                if let (status, said) = try? ask(console, "GET", "/api/batches/\(id)", token: token), status == 200,
                   let stand = said["files"] as? [[String: Any]],
                   let mine = stand.first(where: { $0["n"] as? Int == n }), let stands = mine["have"] as? Int {
                    have = stands
                }
            }
        }
    }
    let (ended, said) = try ask(console, "POST", "/api/batches/\(id)/done", token: token)
    if ended != 200 { throw Wrong(words: said["error"] as? String ?? "The console could not sort what arrived.") }
}

/// What the window shows until a console is found: in the console's colours, with its
/// letters (the app carries the two fonts), and a place to type an address.
let finderPage = """
<!doctype html><html><head><meta charset="utf-8"><style>
@font-face { font-family: "Jersey 25"; src: url("jersey25.ttf"); }
@font-face { font-family: "Jersey 10"; src: url("jersey10.ttf"); }
html, body { margin: 0; height: 100%; background: #0e5e62; color: #f5efe2; font: 24px/1.2 "Jersey 10", Menlo, monospace; }
header { height: 76px; background: #222326; border-bottom: 5px solid #f2796b; display: flex; align-items: center; gap: 16px; padding: 0 24px; }
header img { width: 48px; height: 48px; image-rendering: pixelated; }
h1 { font: 46px/0.9 "Jersey 25", Menlo, monospace; margin: 0; }
main { max-width: 700px; margin: 0 auto; padding: 60px 24px; }
h2 { font: 58px/0.95 "Jersey 25", Menlo, monospace; margin: 0 0 14px; }
p { color: #a9d9d3; margin: 0 0 22px; }
#say { color: #f5efe2; background: #0a4b50; border-left: 5px solid #f2796b; padding: 10px 14px; }
#say:empty { display: none; }
form { display: flex; gap: 12px; }
input { flex: 1; font: inherit; color: #222326; background: #f5efe2; border: 0; padding: 9px 12px 11px; box-shadow: inset 0 4px 0 rgba(0,0,0,.18); }
button { font: inherit; color: #222326; background: #f2796b; border: 0; padding: 10px 18px 12px; box-shadow: 0 5px 0 rgba(0,0,0,.4); cursor: pointer; }
button:active { transform: translateY(5px); box-shadow: none; }
:focus-visible { outline: 3px solid #f2796b; outline-offset: 3px; }
#typed { display: none; }
#may { margin-top: 26px; font-size: 0.86em; }
body.ask #typed { display: block; }
</style></head><body>
<header><img src="icon.png" alt=""><h1>Send games</h1></header>
<main>
<h2 id="head">Looking for your console</h2>
<p id="words">It has to be on, and on the same network as this Mac.</p>
<p id="say"></p>
<div id="typed">
<p>Its menu has its address: Menu, then Send from a computer.</p>
<form onsubmit="event.preventDefault(); say(''); window.webkit.messageHandlers.portal.postMessage({connect: address.value});">
<input id="address" placeholder="192.168.1.20" autocomplete="off" spellcheck="false" aria-label="The console's address">
<button>Connect</button>
</form>
<p id="may">On and still not found? macOS decides whether this app may look for devices on your network, and asks once. To let it: System Settings, Privacy &amp; Security, Local Network, then turn on Open Game Console.</p>
</div>
</main>
<script>
function say(words) { document.getElementById('say').textContent = words; }
function notFound() {
  document.getElementById('head').textContent = 'No console found yet';
  document.getElementById('words').textContent = 'Still looking. If it is on, type its address.';
  document.body.classList.add('ask');
}
function choose() {
  document.getElementById('head').textContent = 'Which console?';
  document.getElementById('words').textContent = 'Type the address of the one to send to.';
  document.body.classList.add('ask');
}
</script></body></html>
"""

final class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler {
    var window: NSWindow!
    var web: WKWebView!
    var console: Where?          // the console whose page shows
    var browser: NWBrowser?
    var probing: [String] = []   // addresses asked and not yet answered
    var waiting: [URL] = []      // dropped before the page could say this Mac is trusted
    var sending = 0              // batches this program is sending now
    var only: Where?             // --console: the one address to go to
    var snapshot: String?
    var snapshotAfter = 6.0
    var script: String?          // --run-script: what to run in the console's page, once
    var finderUp = false         // the window's own first screen has finished loading
    var wanted: URL?             // the console's page, to open once it has
    var later: [String] = []     // what to say on the first screen, once it has

    func applicationDidFinishLaunching(_ note: Notification) {
        var arguments = Array(CommandLine.arguments.dropFirst())
        var typed = ProcessInfo.processInfo.environment["OGC_CONSOLE"] ?? ""
        var files: [URL] = []
        while !arguments.isEmpty {
            let argument = arguments.removeFirst()
            switch argument {
            case "--console": typed = arguments.isEmpty ? "" : arguments.removeFirst()
            case "--snapshot": snapshot = arguments.isEmpty ? nil : arguments.removeFirst()
            case "--after": snapshotAfter = Double(arguments.isEmpty ? "" : arguments.removeFirst()) ?? 6.0
            case "--run-script": script = arguments.isEmpty ? nil : try? String(contentsOfFile: arguments.removeFirst(), encoding: .utf8)
            default:
                // Not what macOS adds of its own (-NSDocumentRevisionsDebugMode YES, and so on).
                if !argument.hasPrefix("-") && FileManager.default.fileExists(atPath: argument) {
                    files.append(URL(fileURLWithPath: argument))
                }
            }
        }
        only = typed.isEmpty ? nil : Where(typed: typed)
        makeMenu()
        makeWindow()
        showFinder()
        look()
        if !files.isEmpty { send(files) }
        // What was dropped before this Mac was trusted goes once it is.
        Timer.scheduledTimer(withTimeInterval: 1.5, repeats: true) { [weak self] _ in
            guard let self = self, !self.waiting.isEmpty, self.console != nil else { return }
            let held = self.waiting
            self.waiting = []
            self.send(held, bring: false)
        }
        // A console switched on after this program: asked for again now and then.
        Timer.scheduledTimer(withTimeInterval: 10, repeats: true) { [weak self] _ in
            guard let self = self, self.console == nil, self.only == nil, self.browser != nil else { return }
            self.knock()
        }
        if let file = snapshot {
            DispatchQueue.main.asyncAfter(deadline: .now() + snapshotAfter) {
                self.web.takeSnapshot(with: nil) { image, _ in
                    if let tiff = image?.tiffRepresentation, let picture = NSBitmapImageRep(data: tiff),
                       let png = picture.representation(using: .png, properties: [:]) {
                        try? png.write(to: URL(fileURLWithPath: file))
                    }
                    NSApp.terminate(nil)
                }
            }
        }
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    /// Games dropped on the Dock icon, or opened with this program.
    func application(_ application: NSApplication, open urls: [URL]) {
        send(urls.filter { $0.isFileURL })
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard snapshot == nil else { return .terminateNow }
        // Something still on its way: asked first.
        web.evaluateJavaScript("typeof sends === 'undefined' ? 0 : sends.length") { value, _ in
            let busy = self.sending + (value as? Int ?? 0) + (self.waiting.isEmpty ? 0 : 1)
            guard busy > 0 else { return NSApp.reply(toApplicationShouldTerminate: true) }
            let alert = NSAlert()
            alert.messageText = "Games are still being sent."
            alert.informativeText = "What has arrived is kept on the console. Send the same files again later and it goes on from there."
            alert.addButton(withTitle: "Keep Sending")
            alert.addButton(withTitle: "Quit")
            NSApp.reply(toApplicationShouldTerminate: alert.runModal() == .alertSecondButtonReturn)
        }
        return .terminateLater
    }

    // ------------------------------------------------------------------ the window

    func makeMenu() {
        let main = NSMenu()
        func menu(_ title: String, _ items: [(String, Selector?, String)]) {
            let item = NSMenuItem()
            let made = NSMenu(title: title)
            for (name, action, key) in items {
                if name == "-" { made.addItem(.separator()) } else { made.addItem(withTitle: name, action: action, keyEquivalent: key) }
            }
            item.submenu = made
            main.addItem(item)
        }
        menu("Open Game Console", [
            ("About Open Game Console", #selector(NSApplication.orderFrontStandardAboutPanel(_:)), ""), ("-", nil, ""),
            ("Hide Open Game Console", #selector(NSApplication.hide(_:)), "h"), ("-", nil, ""),
            ("Quit Open Game Console", #selector(NSApplication.terminate(_:)), "q")])
        menu("File", [
            ("Send Games…", #selector(chooseGames), "o"), ("-", nil, ""),
            ("Another Console…", #selector(anotherConsole), ""), ("Reload", #selector(reload), "r"), ("-", nil, ""),
            ("Close", #selector(NSWindow.performClose(_:)), "w")])
        menu("Edit", [
            ("Undo", Selector(("undo:")), "z"), ("-", nil, ""), ("Cut", #selector(NSText.cut(_:)), "x"),
            ("Copy", #selector(NSText.copy(_:)), "c"), ("Paste", #selector(NSText.paste(_:)), "v"),
            ("Select All", #selector(NSText.selectAll(_:)), "a")])
        NSApp.mainMenu = main
    }

    func makeWindow() {
        let settings = WKWebViewConfiguration()
        // What the page calls this computer, until its owner types another name.
        let name = Host.current().localizedName ?? "A Mac"
        let quoted = String(data: (try? JSONSerialization.data(withJSONObject: [name])) ?? Data("[\"A Mac\"]".utf8), encoding: .utf8)!
        settings.userContentController.addUserScript(WKUserScript(
            source: "window.consoleComputerName = \(quoted)[0]; window.consoleShell = 'mac';",
            injectionTime: .atDocumentStart, forMainFrameOnly: true))
        settings.userContentController.add(self, name: "portal")
        web = WKWebView(frame: NSRect(x: 0, y: 0, width: 1180, height: 820), configuration: settings)
        web.navigationDelegate = self
        web.uiDelegate = self
        web.underPageBackgroundColor = shell
        web.autoresizingMask = [.width, .height]
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1180, height: 820),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = "Open Game Console"
        window.backgroundColor = shell
        window.minSize = NSSize(width: 520, height: 480)
        window.contentView = web
        window.isReleasedWhenClosed = false
        window.center()
        window.setFrameAutosaveName("console")
        window.makeKeyAndOrderFront(nil)
    }

    func showFinder() {
        console = nil
        wanted = nil
        later = []
        finderUp = false
        web.loadHTMLString(finderPage, baseURL: Bundle.main.resourceURL)
    }

    /// Says something on the first screen: once it is up, since an address that
    /// refuses answers before the screen has loaded.
    func finder(_ script: String) {
        guard console == nil else { return }
        if finderUp { web.evaluateJavaScript(script, completionHandler: nil) } else { later.append(script) }
    }

    // ------------------------------------------------------- finding the console

    /// Looks where a console may be: where one was last time, the name a new console
    /// has, and whatever says on the network that it is one. The first to answer as a
    /// console is the one.
    func look() {
        if let only = only {
            probe(only, typed: true)
            return
        }
        knock()
        browser?.cancel()
        let network = NWParameters.tcp
        let found = NWBrowser(for: .bonjour(type: serviceType, domain: nil), using: network)
        found.browseResultsChangedHandler = { [weak self] results, _ in
            for result in results { self?.resolve(result.endpoint) }
        }
        // Why nothing is found, when macOS will not let this app look: the log says so.
        found.stateUpdateHandler = { state in
            switch state {
            case .waiting(let error): note("looking on the network: waiting, \(error)")
            case .failed(let error): note("looking on the network: failed, \(error)")
            default: break
            }
        }
        found.start(queue: .main)
        browser = found
        DispatchQueue.main.asyncAfter(deadline: .now() + 7) { self.finder("notFound()") }
    }

    /// Asks at the two addresses a console is likely to have: where one was last time,
    /// and the name a new console gives itself.
    func knock() {
        if let kept = UserDefaults.standard.string(forKey: "console"), let last = Where(typed: kept) { probe(last) }
        probe(Where(host: defaultHost, port: defaultPort))
    }

    /// A console that said it is one: its name on the network, then its address, since
    /// the page keeps this Mac's trust by the address it was opened at, and a name
    /// outlasts a number the router gives out again.
    func resolve(_ endpoint: NWEndpoint) {
        note("the network names a console: \(endpoint)")
        if case let .service(name, _, _, _) = endpoint, let named = Where(typed: name + ".local") { probe(named) }
        let old = NWParameters.tcp
        (old.defaultProtocolStack.internetProtocol as? NWProtocolIP.Options)?.version = .v4
        let link = NWConnection(to: endpoint, using: old)
        link.stateUpdateHandler = { [weak self] state in
            switch state {
            case .ready:
                if case let .hostPort(host, port)? = link.currentPath?.remoteEndpoint, case let .ipv4(address) = host {
                    let number = "\(address)".split(separator: "%")[0]
                    let at = Where(host: String(number), port: Int(port.rawValue))
                    DispatchQueue.main.asyncAfter(deadline: .now() + 1.0) { self?.probe(at) }  // a name first, if one answers
                }
                link.cancel()
            case .failed:
                link.cancel()
            default:
                break
            }
        }
        link.start(queue: .main)
    }

    /// Asks an address whether a console is there, and opens its page if so.
    func probe(_ place: Where, typed: Bool = false) {
        guard console == nil, !probing.contains(place.base) else { return }
        probing.append(place.base)
        DispatchQueue.global().async {
            var answer: (Int, [String: Any])?
            do {
                answer = try ask(place, "GET", "/api/state", timeout: typed ? 8 : 5)
                note("\(place.words): answered \(answer?.0 ?? 0)\(answer?.1["console"] == nil ? ", but not as a console" : " as a console")")
            } catch {
                note("\(place.words): \(error.localizedDescription)")
            }
            DispatchQueue.main.async {
                self.probing.removeAll { $0 == place.base }
                if answer?.0 == 200, answer?.1["console"] != nil {
                    self.open(place)
                } else if typed {
                    let quoted = String(data: (try? JSONSerialization.data(withJSONObject: ["No console answers at \(place.words)."])) ?? Data(), encoding: .utf8) ?? "['']"
                    self.finder("notFound(); say(\(quoted)[0])")
                }
            }
        }
    }

    func open(_ place: Where) {
        guard console == nil, let url = URL(string: place.base + "/") else { return }
        console = place
        browser?.cancel()
        browser = nil
        if only == nil { UserDefaults.standard.set(place.words, forKey: "console") }
        // A page asked for while the first screen is still loading is dropped without a
        // word, and the first screen stays: it waits for that screen.
        if finderUp { web.load(URLRequest(url: url)) } else { wanted = url }
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let said = message.body as? [String: Any], let typed = said["connect"] as? String else { return }
        if let place = Where(typed: typed) {
            probe(place, typed: true)
        } else {
            finder("say('That is not an address. It looks like 192.168.1.20, or open-game-console.local.')")
        }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        if webView.url?.isFileURL != false {
            // The window's own first screen is up: the console's page can take its place.
            finderUp = true
            if let page = wanted {
                wanted = nil
                webView.load(URLRequest(url: page))
            } else {
                for said in later { webView.evaluateJavaScript(said, completionHandler: nil) }
            }
            later = []
            return
        }
        guard console != nil, let once = script else { return }
        script = nil
        DispatchQueue.main.asyncAfter(deadline: .now() + 1) { webView.evaluateJavaScript(once, completionHandler: nil) }
    }

    /// The console's page could not be loaded: it has gone, or moved. Look again.
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        guard let lost = console, webView.url?.isFileURL != true || wanted == nil else { return }
        note("\(lost.words): its page did not load: \(error.localizedDescription)")
        showFinder()
        DispatchQueue.main.asyncAfter(deadline: .now() + 1) { self.look() }
    }

    /// Only the console's own page is shown here: any other link opens in the browser.
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url, let console = console, url.scheme == "http" || url.scheme == "https" else {
            return decisionHandler(.allow)
        }
        if url.absoluteString.hasPrefix(console.base + "/") || url.absoluteString == console.base {
            decisionHandler(.allow)
        } else {
            NSWorkspace.shared.open(url)
            decisionHandler(.cancel)
        }
    }

    /// Another console than the one found: typed, since looking would find the same one.
    @objc func anotherConsole() {
        UserDefaults.standard.removeObject(forKey: "console")
        only = nil
        browser?.cancel()
        browser = nil
        showFinder()
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { self.finder("choose()") }
    }

    @objc func reload() {
        if console != nil { web.reload() } else { showFinder(); look() }
    }

    // ---------------------------------------------------------- choosing and sending

    /// The page's own "Choose files" and "Choose a folder": a web view has no panel
    /// of its own for them.
    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping ([URL]?) -> Void) {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = parameters.allowsDirectories
        panel.canChooseFiles = !parameters.allowsDirectories
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.beginSheetModal(for: window) { answer in completionHandler(answer == .OK ? panel.urls : nil) }
    }

    @objc func chooseGames() {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = true
        panel.allowsMultipleSelection = true
        panel.prompt = "Send"
        panel.message = "ROMs, GOG installers, or a game's folder or zip"
        panel.beginSheetModal(for: window) { answer in if answer == .OK { self.send(panel.urls) } }
    }

    /// Sends files and folders to the console, as the page would: once the page says
    /// this Mac is trusted, with the page's own word for it.
    func send(_ urls: [URL], bring: Bool = true) {
        guard !urls.isEmpty else { return }
        if bring {
            window.makeKeyAndOrderFront(nil)
            NSApp.activate(ignoringOtherApps: true)
        }
        guard let console = console else {
            waiting += urls
            return
        }
        web.evaluateJavaScript("window.consolePortal && consolePortal.paired() ? consolePortal.token() : ''") { value, _ in
            let token = value as? String ?? ""
            guard !token.isEmpty else {
                self.waiting += urls  // the page is asking for the TV's code: sent once it is typed
                return
            }
            self.sending += 1
            DispatchQueue.global(qos: .userInitiated).async {
                var wrong = ""
                do {
                    let files = gather(urls)
                    if files.isEmpty { throw Wrong(words: "There was nothing in that to send.") }
                    try upload(files, to: console, token: token)
                } catch let error as Wrong {
                    wrong = error.words
                } catch {
                    wrong = error.localizedDescription
                }
                DispatchQueue.main.async {
                    self.sending -= 1
                    self.web.evaluateJavaScript("window.consolePortal && consolePortal.refresh()", completionHandler: nil)
                    guard !wrong.isEmpty else { return }
                    let alert = NSAlert()
                    alert.messageText = "That could not be sent."
                    alert.informativeText = wrong
                    alert.beginSheetModal(for: self.window, completionHandler: nil)
                }
            }
        }
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
