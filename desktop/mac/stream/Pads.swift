// The console's gamepads, given to the page as gamepads.
//
// A page asks a browser for gamepads (navigator.getGamepads), and the browser answers
// with those plugged into its own computer. The pads here are plugged into a console
// in another room, or are phones held as pads, so the answer is made up from what the
// console sends: a small script, put in every page and every frame as it loads,
// answers that one question with the console's pads, in the layout every browser
// calls "standard" (an Xbox pad's). With no console playing, the Mac's own pads are
// what a page gets, as before.
//
// The console sends ["p", pad, "on", 1 or 0] as a pad comes and goes, ["p", pad, "b",
// button, value] for a button by its number in the standard layout (0 to 1: a
// trigger says how far it is pulled), and ["p", pad, "a", axis, value] for a stick's
// axis (-1 to 1).

import Foundation
import WebKit

final class Pads: NSObject, WKScriptMessageHandler {
    weak var web: WKWebView?
    private var frames: [WKFrameInfo] = []  // every frame that has said it is there, newest last
    private var pads: [[String: [Double]]?] = [nil, nil, nil, nil]
    private var due = false

    static let script = """
    (() => {
      if (window.__consolePads) return;
      const state = [null, null, null, null];
      let live = [null, null, null, null];
      const pad = (i, s) => ({
        id: "Xbox 360 Controller (STANDARD GAMEPAD Vendor: 045e Product: 028e)", index: i, connected: true,
        mapping: "standard", axes: s.a.slice(), timestamp: s.t, vibrationActuator: null, hapticActuators: [],
        buttons: s.b.map((v) => ({ pressed: v > 0.5, touched: v > 0, value: v })),
      });
      window.__consolePads = (all) => {
        for (let i = 0; i < 4; i++) {
          const was = state[i], now = all[i];
          state[i] = now ? { a: now.a, b: now.b, t: performance.now() } : null;
          live[i] = state[i] ? pad(i, state[i]) : null;
          if (!was && now) window.dispatchEvent(Object.assign(new Event("gamepadconnected"), { gamepad: live[i] }));
          if (was && !now) window.dispatchEvent(Object.assign(new Event("gamepaddisconnected"), { gamepad: pad(i, was) }));
        }
      };
      const own = navigator.getGamepads ? navigator.getGamepads.bind(navigator) : () => [];
      let asked = false;
      Object.defineProperty(Navigator.prototype, "getGamepads", {
        configurable: true, writable: true,
        value: function () {
          if (!asked) {  // said once, so the app's log shows which pages take a gamepad
            asked = true;
            try { window.webkit.messageHandlers.consolePads.postMessage("asked"); } catch (e) {}
          }
          return live.some(Boolean) ? live.slice() : own();
        },
      });
      try { window.webkit.messageHandlers.consolePads.postMessage("here"); } catch (e) {}
    })();
    """

    init(in controller: WKUserContentController) {
        super.init()
        controller.addUserScript(WKUserScript(source: Pads.script, injectionTime: .atDocumentStart, forMainFrameOnly: false))
        controller.add(self, name: "consolePads")
    }

    /// A frame's script says it is there: it is told the pads as they stand.
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        if (message.body as? String) == "asked" {
            note("page: asks for gamepads (\(message.frameInfo.request.url?.host ?? "a page"))")
            return
        }
        frames.append(message.frameInfo)
        if frames.count > 24 { frames.removeFirst(frames.count - 24) }
        if pads.contains(where: { $0 != nil }) { push(to: [message.frameInfo]) }
    }

    func reset() {
        guard pads.contains(where: { $0 != nil }) else { return }
        pads = [nil, nil, nil, nil]
        push(to: frames)
    }

    func take(_ events: [[Any]]) {
        var changed = false
        for event in events where event.count >= 4 && (event[0] as? String) == "p" {
            guard let index = (event[1] as? NSNumber)?.intValue, (0..<4).contains(index), let what = event[2] as? String else { continue }
            let number = (event[3] as? NSNumber)?.intValue ?? 0
            let value = event.count > 4 ? (event[4] as? NSNumber)?.doubleValue ?? 0 : 0
            switch what {
            case "on":
                pads[index] = number != 0 ? ["a": [0, 0, 0, 0], "b": [Double](repeating: 0, count: 17)] : nil
            case "b":
                if pads[index] == nil { pads[index] = ["a": [0, 0, 0, 0], "b": [Double](repeating: 0, count: 17)] }
                if (0..<17).contains(number) { pads[index]?["b"]?[number] = max(0, min(1, value)) }
            case "a":
                if pads[index] == nil { pads[index] = ["a": [0, 0, 0, 0], "b": [Double](repeating: 0, count: 17)] }
                if (0..<4).contains(number) { pads[index]?["a"]?[number] = max(-1, min(1, value)) }
            default: continue
            }
            changed = true
        }
        // Many events come in one go (a stick moves on two axes): the page is told once.
        if changed && !due {
            due = true
            DispatchQueue.main.async {
                self.due = false
                self.push(to: self.frames)
            }
        }
    }

    private func push(to some: [WKFrameInfo]) {
        guard let web else { return }
        let all: [Any] = pads.map { $0 ?? NSNull() as Any }
        guard let json = try? JSONSerialization.data(withJSONObject: all), let text = String(data: json, encoding: .utf8) else { return }
        for frame in some {
            web.evaluateJavaScript("window.__consolePads && window.__consolePads(\(text)); 0", in: frame, in: .page) { [weak self] result in
                // A frame that has gone answers with an error: it is told no more.
                if case .failure = result { self?.frames.removeAll { $0 === frame } }
            }
        }
    }
}
