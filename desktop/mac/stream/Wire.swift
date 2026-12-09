// What goes between this Mac and a console, and who may connect. The console's side
// is menu/pi/streaming/stream_client.py: change the two together.
//
// One TCP connection, opened by the console. Each message is a letter, four bytes of
// length (big-endian), then that many bytes:
//
//   J   words, as JSON: {"t": "hello", ...}. Both ways.
//   V   a picture, to the console: eight bytes of when it was taken (microseconds of
//       this Mac's clock, big-endian), a byte that is 1 for a key frame, then the
//       frame as HEVC or H.264 with start codes (Annex B).
//   A   sound, to the console: 48,000 samples a second, two channels, 16 bits,
//       little-endian.
//
// A console says hello with its name and an id it made once. A Mac that knows the id
// has it prove it holds the key they share (an HMAC of this connection's nonce). One
// it does not know shows a six-digit code on its TV, and whoever is at the Mac types
// it: each side then proves to the other that it knows the code, without sending it,
// and the Mac makes the key. So only a console whose TV somebody at the Mac can see
// is ever added, and a console never plays to a Mac nobody typed its code into.
//
// The key crosses the home network once, in the clear, as the rest of what a console
// says does. What this keeps out is another device on the network connecting; it does
// not hide the stream from one that can listen to the network.

import CryptoKit
import Foundation
import Network

enum Wire {
    static let version = 1
    static let port: UInt16 = 4264
    static let service = "_ogcstream._tcp"  // how a console finds this Mac (Bonjour)
    static let json: UInt8 = 0x4A
    static let video: UInt8 = 0x56
    static let audio: UInt8 = 0x41
    static let longest = 1 << 20  // of what a console may send in one message

    static func pack(_ kind: UInt8, _ body: Data) -> Data {
        var out = Data(capacity: body.count + 5)
        out.append(kind)
        var length = UInt32(body.count).bigEndian
        withUnsafeBytes(of: &length) { out.append(contentsOf: $0) }
        out.append(body)
        return out
    }

    static func words(_ message: [String: Any]) -> Data {
        pack(json, (try? JSONSerialization.data(withJSONObject: message)) ?? Data("{}".utf8))
    }

    static func hex(_ data: Data) -> String { data.map { String(format: "%02x", $0) }.joined() }

    static func unhex(_ text: String) -> Data? {
        guard text.count % 2 == 0 else { return nil }
        var out = Data(capacity: text.count / 2)
        var index = text.startIndex
        while index < text.endIndex {
            let next = text.index(index, offsetBy: 2)
            guard let byte = UInt8(text[index..<next], radix: 16) else { return nil }
            out.append(byte)
            index = next
        }
        return out
    }

    static func random(_ count: Int) -> Data {
        var bytes = [UInt8](repeating: 0, count: count)
        _ = SecRandomCopyBytes(kSecRandomDefault, count, &bytes)
        return Data(bytes)
    }

    /// An HMAC-SHA256 of the pieces, one after another, as hex.
    static func mac(key: Data, _ pieces: [Data]) -> String {
        var all = Data()
        for piece in pieces { all.append(piece) }
        return hex(Data(HMAC<SHA256>.authenticationCode(for: all, using: SymmetricKey(data: key))))
    }

    /// Compared in the same time whatever differs, as a secret should be.
    static func same(_ a: String, _ b: String) -> Bool {
        let x = Array(a.utf8), y = Array(b.utf8)
        guard x.count == y.count else { return false }
        var differs: UInt8 = 0
        for i in 0..<x.count { differs |= x[i] ^ y[i] }
        return differs == 0
    }
}

/// The consoles this Mac has been paired with, kept in its preferences: for each id,
/// the console's name and the key the two share.
enum Known {
    private static let name = "consoles"

    static func key(of id: String) -> Data? {
        let all = UserDefaults.standard.dictionary(forKey: name) ?? [:]
        guard let one = all[id] as? [String: String], let key = one["key"] else { return nil }
        return Wire.unhex(key)
    }

    static func add(id: String, called: String, key: Data) {
        var all = UserDefaults.standard.dictionary(forKey: name) ?? [:]
        all[id] = ["name": called, "key": Wire.hex(key)]
        UserDefaults.standard.set(all, forKey: name)
    }

    static func names() -> [String] {
        let all = UserDefaults.standard.dictionary(forKey: name) ?? [:]
        return all.values.compactMap { ($0 as? [String: String])?["name"] }.sorted()
    }

    static func forgetAll() { UserDefaults.standard.removeObject(forKey: name) }

    /// This Mac's own id, made once: a console keeps a key for each Mac by it.
    static func mine() -> String {
        if let have = UserDefaults.standard.string(forKey: "id") { return have }
        let made = Wire.hex(Wire.random(8))
        UserDefaults.standard.set(made, forKey: "id")
        return made
    }
}

/// One console's connection. Everything here is touched on the server's queue alone.
final class Peer {
    let connection: NWConnection
    let from: String
    var inbox = Data()
    var id = ""
    var name = "A console"
    var nonce = Wire.random(16)
    var salt = Data()
    var typed = ""       // the code somebody typed at this Mac, until the console proves it
    var tries = 0
    var trusted = false
    var waiting = 0      // bytes given to the connection that it has not sent yet
    var skipping = false // too much was waiting: pictures are dropped until a key frame
    var holdUntil = 0.0  // and until this moment, when the console said it was behind
    var closed = false

    init(_ connection: NWConnection) {
        self.connection = connection
        if case let .hostPort(host, _) = connection.endpoint { from = "\(host)" } else { from = "\(connection.endpoint)" }
    }
}

final class Server {
    let queue = DispatchQueue(label: "org.opengameconsole.stream.net", qos: .userInteractive)
    private var listener: NWListener?
    private var peers: [ObjectIdentifier: Peer] = [:]
    private var player: Peer?  // the console being played on: one at a time
    private let port: UInt16
    private let open: Bool     // no code is asked for, and only this Mac itself may connect: for trying it out

    /// What the console is told about the stream it is about to get.
    var stream: [String: Any] = [:]
    /// Bytes a second the encoder is asked for: what "too much waiting" is measured by.
    var rate = 1_000_000

    // Each is called on the main queue.
    var onPlayer: ((String?) -> Void)?           // a console began to play (its name), or the one playing left
    var onAskCode: ((String, Bool) -> Void)?     // a console of this name shows a code: ask for it (true: the last was wrong)
    var onInput: (([[Any]]) -> Void)?            // what the console's players pressed and moved
    var onGo: ((String) -> Void)?                // "home", "back" or "reload"
    var onLate: ((Int) -> Void)?                 // the console is this many milliseconds behind
    var onSaid: ((String) -> Void)?              // a line for the window's foot and the log
    // Called on the server's queue.
    var wantKeyFrame: (() -> Void)?

    private(set) var sent = 0     // pictures, since the last count() was taken
    private(set) var dropped = 0
    private(set) var bytes = 0
    private var asking: Peer?
    private var unannounced = false  // macOS has not let this Mac be found on the network

    init(port: UInt16, open: Bool) {
        self.port = port
        self.open = open
    }

    func start(announce: Bool) {
        queue.async { self.listen(announce: announce) }
    }

    private func listen(announce: Bool) {
        let tcp = NWProtocolTCP.Options()
        tcp.noDelay = true
        tcp.enableKeepalive = true
        tcp.keepaliveIdle = 5
        let how = NWParameters(tls: nil, tcp: tcp)
        how.allowLocalEndpointReuse = true
        if open { how.requiredInterfaceType = .loopback }
        guard let made = try? NWListener(using: how, on: NWEndpoint.Port(rawValue: port)!) else {
            say("Port \(port) could not be opened. Is another Console Stream running?")
            return
        }
        if announce && !open {
            made.service = NWListener.Service(name: Host.current().localizedName ?? "A Mac", type: Wire.service)
            // macOS asks this Mac's owner once whether the app may be found on the
            // network. Until they allow it the app is told nothing: its port is open,
            // and no console finds it. So when no announcement has gone out after a
            // few seconds, the window says what to do.
            var announced = false
            made.serviceRegistrationUpdateHandler = { [weak self] change in
                guard case .add = change else { return }
                announced = true
                guard let self, self.unannounced else { return }
                self.unannounced = false
                if self.player == nil { self.say("Waiting for a console.") }
            }
            queue.asyncAfter(deadline: .now() + 4) { [weak self, weak made] in
                guard let self, let made, self.listener === made, !announced else { return }
                self.unannounced = true
                self.say("Consoles cannot find this Mac yet: allow Console Stream when macOS asks, or under Local Network in System Settings, Privacy & Security.")
            }
        }
        made.stateUpdateHandler = { [weak self] state in
            guard let self else { return }
            switch state {
            case .ready: self.say("Waiting for a console, on port \(self.port).")
            case let .failed(error), let .waiting(error):
                // A Mac that may not announce itself (macOS asks its owner once) can
                // still be found by a console that knew its address before.
                made.cancel()
                if announce {
                    self.say("This Mac could not announce itself (\(error.localizedDescription)): consoles that know it will still find it.")
                    self.listen(announce: false)
                } else {
                    self.say("Port \(self.port) could not be opened: \(error.localizedDescription)")
                }
            default: break
            }
        }
        made.newConnectionHandler = { [weak self] connection in self?.accept(connection) }
        made.start(queue: queue)
        listener = made
    }

    private func say(_ words: String) {
        DispatchQueue.main.async { self.onSaid?(words) }
    }

    // ------------------------------------------------------------------ a console

    private func accept(_ connection: NWConnection) {
        let peer = Peer(connection)
        peers[ObjectIdentifier(peer)] = peer
        connection.stateUpdateHandler = { [weak self, weak peer] state in
            guard let self, let peer else { return }
            switch state {
            case .failed, .cancelled: self.drop(peer, why: nil)
            default: break
            }
        }
        connection.start(queue: queue)
        read(peer)
    }

    private func read(_ peer: Peer) {
        peer.connection.receive(minimumIncompleteLength: 1, maximumLength: 1 << 16) { [weak self, weak peer] data, _, ended, error in
            guard let self, let peer, !peer.closed else { return }
            if let data, !data.isEmpty {
                peer.inbox.append(data)
                while let (kind, body) = self.next(peer) {
                    if kind == Wire.json, let said = (try? JSONSerialization.jsonObject(with: body)) as? [String: Any] {
                        self.heard(peer, said)
                    }
                    if peer.closed { return }
                }
            }
            if ended || error != nil { self.drop(peer, why: nil) } else { self.read(peer) }
        }
    }

    /// The next whole message in a console's inbox, taken out of it.
    private func next(_ peer: Peer) -> (UInt8, Data)? {
        guard peer.inbox.count >= 5 else { return nil }
        let start = peer.inbox.startIndex
        let kind = peer.inbox[start]
        let length = peer.inbox[(start + 1)..<(start + 5)].reduce(0) { ($0 << 8) | Int($1) }
        if length > Wire.longest {
            drop(peer, why: "It sent more than a console does.")
            return nil
        }
        guard peer.inbox.count >= 5 + length else { return nil }
        let body = Data(peer.inbox[(start + 5)..<(start + 5 + length)])
        peer.inbox.removeFirst(5 + length)
        return (kind, body)
    }

    private func send(_ peer: Peer, _ data: Data) {
        guard !peer.closed else { return }
        peer.waiting += data.count
        peer.connection.send(content: data, completion: .contentProcessed { [weak self, weak peer] error in
            // Network calls this on the connection's queue, which is this server's.
            guard let peer else { return }
            peer.waiting -= data.count
            if error != nil { self?.drop(peer, why: nil) }
        })
    }

    private func tell(_ peer: Peer, _ message: [String: Any]) { send(peer, Wire.words(message)) }

    private func drop(_ peer: Peer, why: String?) {
        guard !peer.closed else { return }
        if let why { tell(peer, ["t": "bye", "why": why]) }
        peer.closed = true
        peers[ObjectIdentifier(peer)] = nil
        let connection = peer.connection
        // A moment for the goodbye to go out.
        queue.asyncAfter(deadline: .now() + (why == nil ? 0 : 0.3)) { connection.cancel() }
        if asking === peer {
            asking = nil
            DispatchQueue.main.async { self.onAskCode?("", false) }
        }
        if player === peer {
            player = nil
            DispatchQueue.main.async { self.onPlayer?(nil) }
        }
    }

    private func heard(_ peer: Peer, _ said: [String: Any]) {
        let kind = said["t"] as? String ?? ""
        if !peer.trusted {
            switch kind {
            case "hello": hello(peer, said)
            case "auth": auth(peer, said)
            case "pair": pair(peer)
            case "proof": proof(peer, said)
            case "bye": drop(peer, why: nil)
            default: drop(peer, why: "It did not say who it is.")
            }
            return
        }
        switch kind {
        case "in":
            if peer === player, let events = said["e"] as? [[Any]] {
                DispatchQueue.main.async { self.onInput?(events) }
            }
        case "ping":
            tell(peer, ["t": "pong", "c": said["c"] ?? 0, "h": Server.now()])
        case "go":
            if peer === player, let to = said["to"] as? String {
                DispatchQueue.main.async { self.onGo?(to) }
            }
        case "key":
            if peer === player { wantKeyFrame?() }
        case "late":
            // What the console has not shown yet is waiting somewhere between here and
            // it, mostly in the two systems' own buffers, which this cannot see. No
            // more is added for as long as the console is behind, so that it empties,
            // and the stream starts again from a key frame.
            if peer === player, let behind = said["ms"] as? Int, behind > 0 {
                peer.skipping = true
                peer.holdUntil = ProcessInfo.processInfo.systemUptime + Double(min(behind, 2000)) / 1000
                DispatchQueue.main.async { self.onLate?(behind) }
            }
        case "bye": drop(peer, why: nil)
        default: break
        }
    }

    private func hello(_ peer: Peer, _ said: [String: Any]) {
        guard (said["v"] as? Int) == Wire.version, let id = said["id"] as? String, !id.isEmpty, id.count <= 64 else {
            drop(peer, why: "This Mac's Console Stream and the console's are different versions. Update both.")
            return
        }
        peer.id = id
        if let name = said["name"] as? String, !name.isEmpty { peer.name = String(name.prefix(40)) }
        let known = Known.key(of: id) != nil
        tell(peer, ["t": "welcome", "v": Wire.version, "name": Host.current().localizedName ?? "A Mac",
                    "id": Known.mine(), "nonce": Wire.hex(peer.nonce), "known": known, "open": open])
        if open { trust(peer) }
    }

    private func auth(_ peer: Peer, _ said: [String: Any]) {
        guard let key = Known.key(of: peer.id), let theirs = said["mac"] as? String,
              Wire.same(theirs, Wire.mac(key: key, [peer.nonce, Data(peer.id.utf8)])) else {
            // The console forgets the key, and shows a code as a new one does.
            tell(peer, ["t": "stranger"])
            return
        }
        trust(peer)
    }

    private func pair(_ peer: Peer) {
        guard !peer.id.isEmpty else { return drop(peer, why: "It did not say who it is.") }
        if let other = asking, other !== peer { drop(other, why: "Another console asked to be added.") }
        asking = peer
        let name = peer.name
        DispatchQueue.main.async { self.onAskCode?(name, false) }
    }

    /// Somebody at this Mac typed the code they read off the TV.
    func typed(_ code: String) {
        queue.async {
            guard let peer = self.asking, !peer.closed else { return }
            peer.typed = code
            peer.salt = Wire.random(16)
            // This Mac proves it knows the code first: a console answers nobody else.
            let mine = Wire.mac(key: Data(code.utf8), [Data("mac".utf8), peer.salt, Data(peer.id.utf8)])
            self.tell(peer, ["t": "prove", "salt": Wire.hex(peer.salt), "mac": mine])
        }
    }

    func declined() {
        queue.async {
            if let peer = self.asking { self.drop(peer, why: "Nobody at the Mac typed the code.") }
        }
    }

    private func proof(_ peer: Peer, _ said: [String: Any]) {
        guard peer === asking, !peer.typed.isEmpty else { return drop(peer, why: "It did not say who it is.") }
        let right = Wire.mac(key: Data(peer.typed.utf8), [Data("console".utf8), peer.salt, Data(peer.id.utf8)])
        peer.typed = ""
        guard let theirs = said["mac"] as? String, Wire.same(theirs, right) else {
            peer.tries += 1
            if peer.tries >= 3 { return drop(peer, why: "That was not the code, three times.") }
            let name = peer.name
            DispatchQueue.main.async { self.onAskCode?(name, true) }
            return
        }
        let key = Wire.random(32)
        Known.add(id: peer.id, called: peer.name, key: key)
        asking = nil
        DispatchQueue.main.async { self.onAskCode?("", false) }
        tell(peer, ["t": "paired", "key": Wire.hex(key)])
        trust(peer)
    }

    private func trust(_ peer: Peer) {
        peer.trusted = true
        if let other = player, other !== peer { drop(other, why: "Another console began to play.") }
        player = peer
        var message = stream
        message["t"] = "ok"
        tell(peer, message)
        let name = peer.name
        DispatchQueue.main.async { self.onPlayer?(name) }
    }

    // ------------------------------------------------------------- what is sent

    static func now() -> Int { Int(Date().timeIntervalSince1970 * 1_000_000) }

    /// A picture from the encoder. When more than a quarter of a second of stream is
    /// waiting to go out, the network is behind: pictures are dropped until the
    /// queue has emptied, and it starts again from a key frame, which needs no other.
    func video(_ frame: Data, key: Bool, taken: Int) {
        queue.async {
            guard let peer = self.player, !peer.closed else { return }
            let most = max(self.rate / 4, 96_000)
            if !peer.skipping && peer.waiting > most {
                peer.skipping = true
            }
            if peer.skipping {
                if peer.waiting < most / 4 && ProcessInfo.processInfo.systemUptime >= peer.holdUntil {
                    if key { peer.skipping = false } else { self.wantKeyFrame?() }
                }
                if peer.skipping {
                    self.dropped += 1
                    return
                }
            }
            var body = Data(capacity: frame.count + 9)
            var when = UInt64(taken).bigEndian
            withUnsafeBytes(of: &when) { body.append(contentsOf: $0) }
            body.append(key ? 1 : 0)
            body.append(frame)
            self.send(peer, Wire.pack(Wire.video, body))
            self.sent += 1
            self.bytes += frame.count
        }
    }

    func audio(_ samples: Data) {
        queue.async {
            guard let peer = self.player, !peer.closed, !peer.skipping else { return }
            self.send(peer, Wire.pack(Wire.audio, samples))
        }
    }

    /// Pictures sent and dropped, and bytes, since this was last asked.
    func count(_ done: @escaping (Int, Int, Int) -> Void) {
        queue.async {
            let (sent, dropped, bytes) = (self.sent, self.dropped, self.bytes)
            self.sent = 0
            self.dropped = 0
            self.bytes = 0
            DispatchQueue.main.async { done(sent, dropped, bytes) }
        }
    }

    func stop(why: String) {
        queue.sync {
            for peer in Array(self.peers.values) { self.drop(peer, why: why) }
            self.listener?.cancel()
        }
    }
}
