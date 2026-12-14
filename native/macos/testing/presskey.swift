// presskey <keycode> <down|up>: posts a modifier flagsChanged event (test helper)
import CoreGraphics
let code = CGKeyCode(Int(CommandLine.arguments[1])!), down = CommandLine.arguments[2] == "down"
let masks: [CGKeyCode: UInt64] = [61: 0x80040, 54: 0x100010]  // alternate|right-alt, command|right-cmd
let e = CGEvent(source: nil)!
e.type = .flagsChanged
e.setIntegerValueField(.keyboardEventKeycode, value: Int64(code))
e.flags = CGEventFlags(rawValue: down ? masks[code]! : 0)
e.post(tap: .cghidEventTap)
