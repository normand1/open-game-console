// What a console's players press and move, given to the page as if it were done at
// this Mac.
//
// The console sends what its keyboards, mice and gamepads said in Linux's own numbers
// (linux/input-event-codes.h). Keys and the mouse are made into the events AppKit
// makes, and handed straight to the web view: nothing is posted to the Mac itself, so
// macOS asks for no permission, the Mac's own pointer stays where it is, and the keys
// reach no other app. The page cannot tell them from a person's, which is the point:
// a browser lets a page play sound, or take the pointer, only after a real press.
//
// The console's pointer is a picture in the window, over the page, since the Mac's
// own pointer never moves. It is hidden while a page holds the pointer for itself (a
// game that is looked round in with the mouse), and then only how far the mouse
// moved is passed on.
//
// A gamepad is given to the page as a gamepad: Pads.script, put in every page as it
// loads, answers the page's own question (navigator.getGamepads) with the console's
// pads, sticks and all.

import AppKit
import Carbon.HIToolbox
import WebKit

/// The pointer's picture. Clicks go through it to the page.
final class PointerView: NSView {
    private let arrow = CALayer()
    private let hot: CGPoint
    private let size: CGSize

    override init(frame: NSRect) {
        let image = NSCursor.arrow.image
        // Half as big again: it is looked at from a sofa.
        size = CGSize(width: image.size.width * 1.5, height: image.size.height * 1.5)
        hot = CGPoint(x: NSCursor.arrow.hotSpot.x * 1.5, y: NSCursor.arrow.hotSpot.y * 1.5)
        super.init(frame: frame)
        wantsLayer = true
        arrow.contents = image
        arrow.contentsGravity = .resizeAspect
        arrow.isHidden = true
        layer?.addSublayer(arrow)
    }

    required init?(coder: NSCoder) { fatalError("made in code") }

    override func hitTest(_ point: NSPoint) -> NSView? { nil }
    override var isFlipped: Bool { true }

    /// `at`: from the view's top left, in points.
    func show(at point: CGPoint?) {
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        if let point {
            // The layer's own coordinates start at the bottom left unless the view's
            // layer is flipped, which a layer made by AppKit for a flipped view is.
            arrow.frame = CGRect(x: point.x - hot.x, y: point.y - hot.y, width: size.width, height: size.height)
            arrow.isHidden = false
        } else {
            arrow.isHidden = true
        }
        CATransaction.commit()
    }
}

final class Input {
    private weak var web: WKWebView?
    private weak var window: NSWindow?
    private weak var pointer: PointerView?
    private var at: CGPoint          // the console's pointer, from the web view's top left, in points
    private var carry = CGPoint.zero // parts of a point not yet moved
    private var flags: NSEvent.ModifierFlags = []
    private var held: Set<Int> = []        // keys down, by Linux's numbers
    private var buttons: Set<Int> = []     // mouse buttons down: 0 left, 1 right, 2 middle
    private var lastClick = (when: 0.0, where_: CGPoint.zero, count: 0, button: -1)
    private var number = 1
    /// A page has taken the pointer for itself.
    var locked = false { didSet { showPointer() } }
    /// How many points the pointer moves for one count of a mouse.
    var speed = 1.0
    private var shown = false

    init(web: WKWebView, window: NSWindow, pointer: PointerView) {
        self.web = web
        self.window = window
        self.pointer = pointer
        at = CGPoint(x: web.bounds.width / 2, y: web.bounds.height / 2)
        Input.answerForButtons()
    }

    /// The console's mouse buttons that are down, as AppKit numbers them (bit 0 the
    /// left), while a console plays.
    nonisolated(unsafe) private static var consoleButtons = 0
    nonisolated(unsafe) private static var answering = false

    /// WebKit tells a page which buttons are down (a mouse event's `buttons`) by
    /// asking AppKit about the Mac's own mouse, not by the event it was given. A game
    /// that turns the view while a button is held would never see the console's. So
    /// within this app, that one question (+[NSEvent pressedMouseButtons]) is
    /// answered with the console's buttons as well as the Mac's.
    private static func answerForButtons() {
        guard !answering, let method = class_getClassMethod(NSEvent.self, #selector(getter: NSEvent.pressedMouseButtons)) else { return }
        answering = true
        typealias Asked = @convention(c) (AnyClass, Selector) -> Int
        let before = unsafeBitCast(method_getImplementation(method), to: Asked.self)
        let answer: @convention(block) (AnyClass) -> Int = { asked in
            before(asked, #selector(getter: NSEvent.pressedMouseButtons)) | Input.consoleButtons
        }
        method_setImplementation(method, imp_implementationWithBlock(answer))
    }

    /// A console began to play, or stopped: every key and button is let go.
    func reset(playing: Bool) {
        for code in held { key(code, down: false) }
        for button in buttons { press(button, down: false) }
        held = []
        buttons = []
        Input.consoleButtons = 0
        flags = []
        shown = false
        locked = false
        showPointer()
    }

    private func showPointer() {
        pointer?.show(at: shown && !locked ? at : nil)
    }

    /// The console's events, each a list: ["k", code, 1, 0 or 2 (held, typing again)] a key, ["m", dx, dy] the
    /// mouse moved, ["b", button, 1 or 0], ["w", dx, dy] its wheel.
    func take(_ events: [[Any]]) {
        for event in events {
            guard let kind = event.first as? String else { continue }
            func int(_ i: Int) -> Int { (event.count > i ? (event[i] as? NSNumber)?.intValue : nil) ?? 0 }
            func real(_ i: Int) -> Double { (event.count > i ? (event[i] as? NSNumber)?.doubleValue : nil) ?? 0 }
            switch kind {
            case "k": key(int(1), down: int(2) != 0, again: int(2) == 2)
            case "m": move(real(1), real(2))
            case "b": press(int(1), down: int(2) != 0)
            case "w": wheel(real(1), real(2))
            default: break
            }
        }
    }

    // ------------------------------------------------------------------ keys

    private static let modifiers: [Int: (code: Int, flag: NSEvent.ModifierFlags)] = [
        42: (kVK_Shift, .shift), 54: (kVK_RightShift, .shift),
        29: (kVK_Control, .control), 97: (kVK_RightControl, .control),
        56: (kVK_Option, .option), 100: (kVK_RightOption, .option),
        125: (kVK_Command, .command), 126: (kVK_RightCommand, .command),
    ]

    /// Linux's key number: the Mac's, what it types, and what it types with Shift.
    private static let keys: [Int: (code: Int, plain: String, shifted: String)] = {
        var all: [Int: (Int, String, String)] = [:]
        func add(_ linux: Int, _ mac: Int, _ plain: String, _ shifted: String? = nil) { all[linux] = (mac, plain, shifted ?? plain) }
        func named(_ scalar: Int) -> String { String(UnicodeScalar(scalar)!) }
        add(1, kVK_Escape, "\u{1B}")
        for (linux, mac, plain, shifted) in [
            (2, kVK_ANSI_1, "1", "!"), (3, kVK_ANSI_2, "2", "@"), (4, kVK_ANSI_3, "3", "#"), (5, kVK_ANSI_4, "4", "$"),
            (6, kVK_ANSI_5, "5", "%"), (7, kVK_ANSI_6, "6", "^"), (8, kVK_ANSI_7, "7", "&"), (9, kVK_ANSI_8, "8", "*"),
            (10, kVK_ANSI_9, "9", "("), (11, kVK_ANSI_0, "0", ")"), (12, kVK_ANSI_Minus, "-", "_"), (13, kVK_ANSI_Equal, "=", "+"),
            (26, kVK_ANSI_LeftBracket, "[", "{"), (27, kVK_ANSI_RightBracket, "]", "}"), (39, kVK_ANSI_Semicolon, ";", ":"),
            (40, kVK_ANSI_Quote, "'", "\""), (41, kVK_ANSI_Grave, "`", "~"), (43, kVK_ANSI_Backslash, "\\", "|"),
            (51, kVK_ANSI_Comma, ",", "<"), (52, kVK_ANSI_Period, ".", ">"), (53, kVK_ANSI_Slash, "/", "?"),
        ] { add(linux, mac, plain, shifted) }
        for (linux, mac, letter) in [
            (16, kVK_ANSI_Q, "q"), (17, kVK_ANSI_W, "w"), (18, kVK_ANSI_E, "e"), (19, kVK_ANSI_R, "r"), (20, kVK_ANSI_T, "t"),
            (21, kVK_ANSI_Y, "y"), (22, kVK_ANSI_U, "u"), (23, kVK_ANSI_I, "i"), (24, kVK_ANSI_O, "o"), (25, kVK_ANSI_P, "p"),
            (30, kVK_ANSI_A, "a"), (31, kVK_ANSI_S, "s"), (32, kVK_ANSI_D, "d"), (33, kVK_ANSI_F, "f"), (34, kVK_ANSI_G, "g"),
            (35, kVK_ANSI_H, "h"), (36, kVK_ANSI_J, "j"), (37, kVK_ANSI_K, "k"), (38, kVK_ANSI_L, "l"), (44, kVK_ANSI_Z, "z"),
            (45, kVK_ANSI_X, "x"), (46, kVK_ANSI_C, "c"), (47, kVK_ANSI_V, "v"), (48, kVK_ANSI_B, "b"), (49, kVK_ANSI_N, "n"),
            (50, kVK_ANSI_M, "m"),
        ] { add(linux, mac, letter, letter.uppercased()) }
        add(14, kVK_Delete, "\u{7F}")
        add(15, kVK_Tab, "\t")
        add(28, kVK_Return, "\r")
        add(57, kVK_Space, " ")
        add(58, kVK_CapsLock, "")
        for (i, mac) in [kVK_F1, kVK_F2, kVK_F3, kVK_F4, kVK_F5, kVK_F6, kVK_F7, kVK_F8, kVK_F9, kVK_F10].enumerated() {
            add(59 + i, mac, named(NSF1FunctionKey + i))
        }
        add(87, kVK_F11, named(NSF11FunctionKey))
        add(88, kVK_F12, named(NSF12FunctionKey))
        for (linux, mac, digit) in [
            (71, kVK_ANSI_Keypad7, "7"), (72, kVK_ANSI_Keypad8, "8"), (73, kVK_ANSI_Keypad9, "9"), (74, kVK_ANSI_KeypadMinus, "-"),
            (75, kVK_ANSI_Keypad4, "4"), (76, kVK_ANSI_Keypad5, "5"), (77, kVK_ANSI_Keypad6, "6"), (78, kVK_ANSI_KeypadPlus, "+"),
            (79, kVK_ANSI_Keypad1, "1"), (80, kVK_ANSI_Keypad2, "2"), (81, kVK_ANSI_Keypad3, "3"), (82, kVK_ANSI_Keypad0, "0"),
            (83, kVK_ANSI_KeypadDecimal, "."), (55, kVK_ANSI_KeypadMultiply, "*"), (98, kVK_ANSI_KeypadDivide, "/"),
        ] { add(linux, mac, digit) }
        add(96, kVK_ANSI_KeypadEnter, "\u{03}")
        add(102, kVK_Home, named(NSHomeFunctionKey))
        add(103, kVK_UpArrow, named(NSUpArrowFunctionKey))
        add(104, kVK_PageUp, named(NSPageUpFunctionKey))
        add(105, kVK_LeftArrow, named(NSLeftArrowFunctionKey))
        add(106, kVK_RightArrow, named(NSRightArrowFunctionKey))
        add(107, kVK_End, named(NSEndFunctionKey))
        add(108, kVK_DownArrow, named(NSDownArrowFunctionKey))
        add(109, kVK_PageDown, named(NSPageDownFunctionKey))
        add(111, kVK_ForwardDelete, named(NSDeleteFunctionKey))
        return all
    }()

    /// `again`: the key is still held, and types once more.
    private func key(_ linux: Int, down: Bool, again: Bool = false) {
        guard let web, let window else { return }
        if again && (!held.contains(linux) || Input.modifiers[linux] != nil) { return }
        if down { held.insert(linux) } else { held.remove(linux) }
        let now = ProcessInfo.processInfo.systemUptime
        if let modifier = Input.modifiers[linux] {
            // Left and right of a kind count as one: let go when neither is down.
            let pair = Input.modifiers.filter { $0.value.flag == modifier.flag }.keys
            if down || !pair.contains(where: { held.contains($0) }) {
                if down { flags.insert(modifier.flag) } else { flags.remove(modifier.flag) }
            }
            if let event = NSEvent.keyEvent(with: .flagsChanged, location: .zero, modifierFlags: flags, timestamp: now,
                                            windowNumber: window.windowNumber, context: nil, characters: "",
                                            charactersIgnoringModifiers: "", isARepeat: false, keyCode: UInt16(modifier.code)) {
                web.flagsChanged(with: event)
            }
            return
        }
        guard let known = Input.keys[linux] else { return }
        var typed = flags.contains(.shift) ? known.shifted : known.plain
        if flags.contains(.control), let letter = known.plain.unicodeScalars.first, letter.value >= 97, letter.value <= 122 {
            typed = String(UnicodeScalar(letter.value - 96)!)  // Control and a letter is that letter's control character
        }
        var with = flags
        if (59...68).contains(linux) || linux == 87 || linux == 88 || (102...111).contains(linux) { with.insert(.function) }
        if [103, 105, 106, 108].contains(linux) || (71...83).contains(linux) || [55, 96, 98].contains(linux) { with.insert(.numericPad) }
        if let event = NSEvent.keyEvent(with: down ? .keyDown : .keyUp, location: .zero, modifierFlags: with, timestamp: now,
                                        windowNumber: window.windowNumber, context: nil, characters: typed,
                                        charactersIgnoringModifiers: known.plain, isARepeat: again, keyCode: UInt16(known.code)) {
            if down { web.keyDown(with: event) } else { web.keyUp(with: event) }
        }
    }

    // ----------------------------------------------------------------- mouse

    /// An event of the mouse at the console's pointer, as the window server would
    /// have made it: only such an event says how far the mouse moved, which is all a
    /// page that holds the pointer goes by.
    private func mouse(_ kind: CGEventType, button: Int, dx: Int = 0, dy: Int = 0, clicks: Int = 0) -> NSEvent? {
        let which: CGMouseButton = button == 1 ? .right : button == 2 ? .center : .left
        return atPointer { place in
            guard let made = CGEvent(mouseEventSource: nil, mouseType: kind, mouseCursorPosition: place, mouseButton: which) else { return nil }
            made.setIntegerValueField(.mouseEventDeltaX, value: Int64(dx))
            made.setIntegerValueField(.mouseEventDeltaY, value: Int64(dy))
            made.setIntegerValueField(.mouseEventClickState, value: Int64(clicks))
            made.setIntegerValueField(.mouseEventNumber, value: Int64(self.number))
            made.flags = CGEventFlags(rawValue: UInt64(self.flags.rawValue))
            return made
        }
    }

    /// An AppKit event from a Quartz one, placed at the console's pointer. AppKit
    /// gives such an event no window, and then reads its place as one on the screen
    /// where the web view reads it as one in the window: the event is made, its place
    /// read back, and made again moved by however far that was off.
    private func atPointer(_ make: (CGPoint) -> CGEvent?) -> NSEvent? {
        guard let web, let window, let screen = NSScreen.screens.first else { return nil }
        let inView = web.isFlipped ? NSPoint(x: at.x, y: at.y) : NSPoint(x: at.x, y: web.bounds.height - at.y)
        let want = web.convert(inView, to: nil)
        let onScreen = window.convertPoint(toScreen: want)
        // Quartz counts down from the first screen's top, AppKit up from its bottom.
        var place = CGPoint(x: onScreen.x, y: screen.frame.height - onScreen.y)
        guard let first = make(place), var event = NSEvent(cgEvent: first) else { return nil }
        let got = event.locationInWindow
        if abs(got.x - want.x) > 0.5 || abs(got.y - want.y) > 0.5 {
            place.x += want.x - got.x
            place.y -= want.y - got.y
            guard let second = make(place), let moved = NSEvent(cgEvent: second) else { return nil }
            event = moved
        }
        return event
    }

    private func move(_ dx: Double, _ dy: Double) {
        guard let web else { return }
        shown = true
        carry.x += dx * speed
        carry.y += dy * speed
        let whole = CGPoint(x: carry.x.rounded(.towardZero), y: carry.y.rounded(.towardZero))
        carry.x -= whole.x
        carry.y -= whole.y
        if !locked {
            at.x = max(0, min(web.bounds.width - 1, at.x + whole.x))
            at.y = max(0, min(web.bounds.height - 1, at.y + whole.y))
        }
        guard whole != .zero else { return }
        // With no button down this is still handed over as a move with the left button,
        // not as a plain move. WebKit gives a plain move to the page only when it
        // takes the page's window for the active one, and otherwise moves nothing but
        // scrollbars (WebFrame::handleMouseEvent): nothing hovered, no pointer held
        // followed. A page is told the move the same either way, and which buttons
        // are down it learns from pressed(), below.
        let kind: CGEventType = buttons.contains(1) && !buttons.contains(0) ? .rightMouseDragged
            : buttons.contains(2) && !buttons.contains(0) ? .otherMouseDragged : .leftMouseDragged
        let button = kind == .rightMouseDragged ? 1 : kind == .otherMouseDragged ? 2 : 0
        guard let event = mouse(kind, button: button, dx: Int(whole.x), dy: Int(whole.y)) else { return }
        switch kind {
        case .leftMouseDragged: web.mouseDragged(with: event)
        case .rightMouseDragged: web.rightMouseDragged(with: event)
        case .otherMouseDragged: web.otherMouseDragged(with: event)
        default: web.mouseDragged(with: event)
        }
        showPointer()
    }

    private func press(_ button: Int, down: Bool) {
        guard let web, (0...2).contains(button) else { return }
        shown = true
        showPointer()
        let now = ProcessInfo.processInfo.systemUptime
        Input.consoleButtons = down ? Input.consoleButtons | (1 << button) : Input.consoleButtons & ~(1 << button)
        if down {
            buttons.insert(button)
            number += 1
            // A second press soon after, in the same place, is a double click.
            let near = abs(at.x - lastClick.where_.x) < 6 && abs(at.y - lastClick.where_.y) < 6
            let again = button == lastClick.button && near && now - lastClick.when < NSEvent.doubleClickInterval
            lastClick = (now, at, again ? lastClick.count + 1 : 1, button)
        } else {
            buttons.remove(button)
        }
        let kind: CGEventType = switch (button, down) {
        case (0, true): .leftMouseDown
        case (0, false): .leftMouseUp
        case (1, true): .rightMouseDown
        case (1, false): .rightMouseUp
        case (_, true): .otherMouseDown
        default: .otherMouseUp
        }
        guard let event = mouse(kind, button: button, clicks: lastClick.count) else { return }
        switch kind {
        case .leftMouseDown: web.mouseDown(with: event)
        case .leftMouseUp: web.mouseUp(with: event)
        case .rightMouseDown: web.rightMouseDown(with: event)
        case .rightMouseUp: web.rightMouseUp(with: event)
        case .otherMouseDown: web.otherMouseDown(with: event)
        default: web.otherMouseUp(with: event)
        }
    }

    /// A wheel's clicks: dy over zero is away from the player, which scrolls a page up.
    private func wheel(_ dx: Double, _ dy: Double) {
        guard let web else { return }
        let event = atPointer { place in
            let made = CGEvent(scrollWheelEvent2Source: nil, units: .line, wheelCount: 2, wheel1: Int32(dy.rounded()),
                               wheel2: Int32(dx.rounded()), wheel3: 0)
            made?.location = place
            return made
        }
        if let event { web.scrollWheel(with: event) }
    }
}
