// syscap: writes the Mac's system audio (everything the speakers play, e.g. the meeting) to stdout
// as raw float32 mono PCM at 16 kHz. Uses ScreenCaptureKit, so no virtual audio driver is needed.
// Needs "Screen & System Audio Recording" permission for the app that runs it (e.g. Terminal).
// Optional: --keys 61,54 also reports those keys (modifier keycodes, e.g. 61 = right Option,
// 54 = right Command) as "KEY_DOWN <code>" / "KEY_UP <code>" lines on stderr, from any app.
// That needs "Input Monitoring" permission.
// `syscap --mic` instead writes the MICROPHONE (16 kHz mono float32). That needs "Microphone" permission. Build: swiftc -O syscap.swift -o syscap
import AVFoundation
import Foundation
import ScreenCaptureKit
import CoreMedia

func fail(_ msg: String) -> Never {
    FileHandle.standardError.write((msg + "\n").data(using: .utf8)!)
    exit(1)
}

final class Sink: NSObject, SCStreamOutput, SCStreamDelegate {
    let out = FileHandle.standardOutput
    func stream(_ stream: SCStream, didOutputSampleBuffer sb: CMSampleBuffer, of type: SCStreamOutputType) {
        guard type == .audio, sb.isValid else { return }  // video frames are required by SCStream but ignored
        try? sb.withAudioBufferList { list, _ in
            for buf in list where buf.mData != nil {
                out.write(Data(bytes: buf.mData!, count: Int(buf.mDataByteSize)))
            }
        }
    }
    func stream(_ stream: SCStream, didStopWithError error: Error) { fail("syscap stopped: \(error)") }
}

let sink = Sink()
var stream: SCStream?  // kept alive for the life of the process
let micMode = CommandLine.arguments.contains("--mic")
let micEngine = AVAudioEngine()

var micObserver: NSObjectProtocol?

func runMicrophone() {
    // A new input device (e.g. headphones plugged in) stops the engine: set it up again for the new format.
    if micObserver == nil {
        micObserver = NotificationCenter.default.addObserver(forName: .AVAudioEngineConfigurationChange, object: micEngine,
                                                             queue: .main) { _ in
            micEngine.stop()
            micEngine.inputNode.removeTap(onBus: 0)
            FileHandle.standardError.write("syscap: microphone changed, restarting\n".data(using: .utf8)!)
            runMicrophone()
        }
    }
    // Plain microphone capture. Speaker echo (the other participants heard through the mic) is removed later from
    // the transcript, where it shows up as the same words as the system-audio stream at the same time.
    let input = micEngine.inputNode
    let inFormat = input.outputFormat(forBus: 0)
    guard let outFormat = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: 16000, channels: 1, interleaved: false),
          let converter = AVAudioConverter(from: inFormat, to: outFormat) else { fail("syscap: microphone format not supported") }
    input.installTap(onBus: 0, bufferSize: 4096, format: inFormat) { buf, _ in
        let capacity = AVAudioFrameCount(Double(buf.frameLength) * 16000 / inFormat.sampleRate) + 64
        guard let out = AVAudioPCMBuffer(pcmFormat: outFormat, frameCapacity: capacity) else { return }
        var given = false
        var err: NSError?
        converter.convert(to: out, error: &err) { _, status in
            if given { status.pointee = .noDataNow; return nil }
            given = true
            status.pointee = .haveData
            return buf
        }
        if let ch = out.floatChannelData, out.frameLength > 0 {
            FileHandle.standardOutput.write(Data(bytes: ch[0], count: Int(out.frameLength) * 4))
        }
    }
    do { try micEngine.start() } catch { fail("syscap: microphone: \(error.localizedDescription)") }
    FileHandle.standardError.write("syscap: capturing microphone\n".data(using: .utf8)!)
}

if micMode { runMicrophone() } else { Task {
    do {
        let content = try await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: true)
        guard let display = content.displays.first else { fail("syscap: no display found") }
        let cfg = SCStreamConfiguration()
        cfg.capturesAudio = true
        cfg.sampleRate = 16000
        cfg.channelCount = 1
        cfg.excludesCurrentProcessAudio = true
        cfg.width = 2
        cfg.height = 2
        cfg.minimumFrameInterval = CMTime(value: 1, timescale: 1)
        let s = SCStream(filter: SCContentFilter(display: display, excludingWindows: []), configuration: cfg, delegate: sink)
        try s.addStreamOutput(sink, type: .audio, sampleHandlerQueue: DispatchQueue(label: "audio"))
        try s.addStreamOutput(sink, type: .screen, sampleHandlerQueue: DispatchQueue(label: "screen"))
        try await s.startCapture()
        stream = s
        FileHandle.standardError.write("syscap: capturing system audio\n".data(using: .utf8)!)
    } catch {
        fail("syscap: \(error.localizedDescription)")
    }
} }
// Global hold keys: listen-only tap on modifier changes; each event for a watched key flips its state.
var watched: [Int64: Bool] = [:]
// NX_DEVICE*KEYMASK bits in CGEventFlags: tell left and right modifiers apart.
let deviceMask: [Int64: UInt64] = [61: 0x40, 58: 0x20, 54: 0x10, 55: 0x08, 62: 0x2000, 59: 0x01, 60: 0x04, 56: 0x02]
var tapRef: CFMachPort?
if let i = CommandLine.arguments.firstIndex(of: "--keys"), i + 1 < CommandLine.arguments.count {
    for k in CommandLine.arguments[i + 1].split(separator: ",") { if let c = Int64(k) { watched[c] = false } }
}
if !watched.isEmpty {
    _ = CGRequestListenEventAccess()
    let cb: CGEventTapCallBack = { _, type, event, _ in
        if type == .tapDisabledByTimeout || type == .tapDisabledByUserInput {  // macOS can switch a tap off
            if let t = tapRef { CGEvent.tapEnable(tap: t, enable: true) }
            return Unmanaged.passUnretained(event)
        }
        let code = event.getIntegerValueField(.keyboardEventKeycode)
        if type == .keyDown {
            if watched.values.contains(true) { FileHandle.standardError.write("KEY_OTHER \(code)\n".data(using: .utf8)!) }
            return Unmanaged.passUnretained(event)
        }
        if type == .flagsChanged, let wasDown = watched[code] {
            // Read the real key state from the device-specific modifier bits (never drifts out of sync);
            // unknown keys fall back to toggling.
            let isDown = deviceMask[code].map { event.flags.rawValue & $0 != 0 } ?? !wasDown
            if isDown != wasDown {
                watched[code] = isDown
                FileHandle.standardError.write("\(isDown ? "KEY_DOWN" : "KEY_UP") \(code)\n".data(using: .utf8)!)
            }
        }
        return Unmanaged.passUnretained(event)
    }
    if let tap = CGEvent.tapCreate(tap: .cgSessionEventTap, place: .headInsertEventTap, options: .listenOnly,
                                   eventsOfInterest: CGEventMask(1 << CGEventType.flagsChanged.rawValue) | CGEventMask(1 << CGEventType.keyDown.rawValue),
                                   callback: cb, userInfo: nil) {
        tapRef = tap
        CFRunLoopAddSource(CFRunLoopGetMain(), CFMachPortCreateRunLoopSource(nil, tap, 0), .commonModes)
        CGEvent.tapEnable(tap: tap, enable: true)
        FileHandle.standardError.write("syscap: hotkeys active\n".data(using: .utf8)!)
    } else {
        FileHandle.standardError.write("syscap: NO_HOTKEY (give Terminal 'Input Monitoring' permission)\n".data(using: .utf8)!)
    }
}
signal(SIGPIPE, SIG_DFL)  // parent closed the pipe -> exit quietly
CFRunLoopRun()
