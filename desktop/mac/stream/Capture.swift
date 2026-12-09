// The picture and the sound of this app's own window, and the encoder that makes the
// picture small enough to send.
//
// ScreenCaptureKit hands over the window's pictures as the window server made them,
// on the graphics card, and the sound the page plays. macOS asks the Mac's owner once
// whether this app may record the screen (System Settings, Privacy & Security, Screen
// & System Audio Recording): it records nothing but its own window.
//
// VideoToolbox encodes on the Mac's own chip. HEVC is the default: a Raspberry Pi 5
// decodes nothing else in hardware, and a Pi 4 decodes it too. No frame waits for a
// later one (no reordering), and a key frame is made only when asked for: when a
// console joins, and after pictures were dropped. A key frame is many times a
// frame's size, and one every second or two would be a stutter on a slow network.

import AppKit
import CoreMedia
import ScreenCaptureKit
import VideoToolbox

struct Trouble: Error, CustomStringConvertible {
    let description: String
    init(_ words: String) { description = words }
}

final class Capture: NSObject, SCStreamOutput, SCStreamDelegate {
    private var stream: SCStream?
    private let pictures = DispatchQueue(label: "org.opengameconsole.stream.pictures", qos: .userInteractive)
    private let sounds = DispatchQueue(label: "org.opengameconsole.stream.sounds", qos: .userInteractive)

    /// Called on queues of this object's own.
    var onPicture: ((CVPixelBuffer, CMTime) -> Void)?
    var onSound: ((Data) -> Void)?
    /// Called on the main queue, when macOS stops the capture.
    var onStopped: ((String) -> Void)?

    var running: Bool { stream != nil }
    private var gap = 0.0      // the least time between two pictures passed on, in seconds
    private var lastAt = 0.0
    private var kinds: [Int: Int] = [:]  // what macOS has handed over since the capture began, by its status (on `pictures`)

    /// `window`: the window's number, as AppKit gives it. `part`: the part of it to
    /// take, in points from the window's top left.
    func start(window: Int, part: CGRect, width: Int, height: Int, fps: Int) async throws {
        let all: SCShareableContent
        do {
            all = try await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: false)
        } catch {
            throw Trouble("macOS would not let Console Stream record its window. Allow it in System Settings, Privacy & Security, Screen & System Audio Recording, then open it again.")
        }
        guard let mine = all.windows.first(where: { $0.windowID == CGWindowID(window) }) else {
            throw Trouble("Console Stream's own window is not among those it may record.")
        }
        let how = SCStreamConfiguration()
        how.sourceRect = part
        how.width = width
        how.height = height
        how.scalesToFit = true
        // Twice as often as wanted: asked for exactly a screen's rate, a picture that
        // comes a moment early is left out (53 to 57 of a page's 60 were sent). The
        // extra ones a faster screen makes are left out below.
        how.minimumFrameInterval = CMTime(value: 1, timescale: CMTimeScale(fps * 2))
        gap = 0.6 / Double(fps)
        how.pixelFormat = kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange  // what the encoder takes as it is
        how.colorSpaceName = CGColorSpace.sRGB
        how.colorMatrix = CGDisplayStream.yCbCrMatrix_ITU_R_709_2
        how.showsCursor = false  // the console's pointer is drawn in the window itself
        how.queueDepth = 4
        how.capturesAudio = true
        how.sampleRate = 48000
        how.channelCount = 2
        how.excludesCurrentProcessAudio = false
        let made = SCStream(filter: SCContentFilter(desktopIndependentWindow: mine), configuration: how, delegate: self)
        try made.addStreamOutput(self, type: .screen, sampleHandlerQueue: pictures)
        try made.addStreamOutput(self, type: .audio, sampleHandlerQueue: sounds)
        pictures.sync { kinds = [:] }
        try await made.startCapture()
        stream = made
        // A capture can start and hand over nothing, with no error: say so, with what
        // did come, or a TV waits for a picture and nothing here says why.
        pictures.asyncAfter(deadline: .now() + 3) { [weak self, weak made] in
            guard let self, let made, self.stream === made else { return }
            if self.kinds[SCFrameStatus.complete.rawValue] == nil {
                let came = self.kinds.sorted { $0.key < $1.key }.map { "\($0.value) of status \($0.key)" }.joined(separator: ", ")
                note("macOS gave no picture of the window in three seconds (\(came.isEmpty ? "nothing came" : came))")
            }
        }
    }

    func stop() {
        guard let was = stream else { return }
        stream = nil
        was.stopCapture { _ in }
    }

    func stream(_ stream: SCStream, didStopWithError error: Error) {
        DispatchQueue.main.async {
            guard self.stream === stream else { return }
            self.stream = nil
            self.onStopped?(error.localizedDescription)
        }
    }

    func stream(_ stream: SCStream, didOutputSampleBuffer sample: CMSampleBuffer, of kind: SCStreamOutputType) {
        guard sample.isValid else { return }
        switch kind {
        case .screen:
            // A window that did not change sends a sample with no picture in it.
            guard let notes = CMSampleBufferGetSampleAttachmentsArray(sample, createIfNecessary: false) as? [[SCStreamFrameInfo: Any]],
                  let state = notes.first?[.status] as? Int else { return }
            kinds[state, default: 0] += 1
            guard state == SCFrameStatus.complete.rawValue, let picture = CMSampleBufferGetImageBuffer(sample) else { return }
            let when = CMSampleBufferGetPresentationTimeStamp(sample)
            if when.seconds - lastAt < gap { return }
            lastAt = when.seconds
            onPicture?(picture, when)
        case .audio:
            if let samples = Capture.pcm(sample) { onSound?(samples) }
        default: break
        }
    }

    /// The sample's sound as 16-bit samples, left and right by turns. ScreenCaptureKit
    /// gives 32-bit floats, a list for each channel.
    static func pcm(_ sample: CMSampleBuffer) -> Data? {
        guard let format = CMSampleBufferGetFormatDescription(sample),
              let shape = CMAudioFormatDescriptionGetStreamBasicDescription(format)?.pointee,
              shape.mFormatID == kAudioFormatLinearPCM, shape.mFormatFlags & kAudioFormatFlagIsFloat != 0,
              shape.mBitsPerChannel == 32 else { return nil }
        let frames = CMSampleBufferGetNumSamples(sample)
        guard frames > 0 else { return nil }
        var out = [Int16](repeating: 0, count: frames * 2)
        let done: Bool? = try? sample.withAudioBufferList { list, _ in
            func put(_ source: UnsafePointer<Float32>, step: Int, into channel: Int) {
                for i in 0..<frames {
                    let v = max(-1, min(1, source[i * step]))
                    out[i * 2 + channel] = Int16(v * 32767)
                }
            }
            if list.count >= 2, let left = list[0].mData, let right = list[1].mData,
               Int(list[0].mDataByteSize) >= frames * 4, Int(list[1].mDataByteSize) >= frames * 4 {
                put(left.assumingMemoryBound(to: Float32.self), step: 1, into: 0)
                put(right.assumingMemoryBound(to: Float32.self), step: 1, into: 1)
                return true
            }
            if list.count == 1, let both = list[0].mData {
                let channels = Int(shape.mChannelsPerFrame)
                guard channels >= 1, Int(list[0].mDataByteSize) >= frames * 4 * channels else { return false }
                let source = both.assumingMemoryBound(to: Float32.self)
                put(source, step: channels, into: 0)
                put(channels > 1 ? source + 1 : source, step: channels, into: 1)
                return true
            }
            return false
        }
        guard done == true else { return nil }
        return out.withUnsafeBufferPointer { Data(buffer: $0) }
    }
}

final class Encoder {
    private var session: VTCompressionSession?
    private let hevc: Bool
    private let lock = NSLock()
    private var keyNext = true

    /// A frame with start codes, whether it is a key frame, and when its picture was
    /// taken (microseconds of this Mac's clock). Called on a queue of VideoToolbox's.
    var onFrame: ((Data, Bool, Int) -> Void)?

    init(width: Int, height: Int, fps: Int, bitsPerSecond: Int, hevc: Bool) throws {
        self.hevc = hevc
        let kind = hevc ? kCMVideoCodecType_HEVC : kCMVideoCodecType_H264
        // Rate control made for calls: it keeps to the rate frame by frame, where the
        // usual kind saves bits up and spends them in a burst.
        let quick: [CFString: Any] = [kVTVideoEncoderSpecification_EnableLowLatencyRateControl: true]
        var made: VTCompressionSession?
        var status = VTCompressionSessionCreate(allocator: nil, width: Int32(width), height: Int32(height), codecType: kind,
                                                encoderSpecification: quick as CFDictionary, imageBufferAttributes: nil,
                                                compressedDataAllocator: nil, outputCallback: nil, refcon: nil,
                                                compressionSessionOut: &made)
        if status != noErr || made == nil {
            status = VTCompressionSessionCreate(allocator: nil, width: Int32(width), height: Int32(height), codecType: kind,
                                                encoderSpecification: nil, imageBufferAttributes: nil,
                                                compressedDataAllocator: nil, outputCallback: nil, refcon: nil,
                                                compressionSessionOut: &made)
        }
        guard status == noErr, let made else { throw Trouble("This Mac has no \(hevc ? "HEVC" : "H.264") encoder to use (\(status)).") }
        session = made
        func set(_ key: CFString, _ value: Any) { VTSessionSetProperty(made, key: key, value: value as CFTypeRef) }
        set(kVTCompressionPropertyKey_RealTime, true)
        set(kVTCompressionPropertyKey_AllowFrameReordering, false)
        set(kVTCompressionPropertyKey_ProfileLevel, hevc ? kVTProfileLevel_HEVC_Main_AutoLevel : kVTProfileLevel_H264_High_AutoLevel)
        set(kVTCompressionPropertyKey_ExpectedFrameRate, fps)
        set(kVTCompressionPropertyKey_MaxKeyFrameInterval, 1_000_000)
        set(kVTCompressionPropertyKey_MaxKeyFrameIntervalDuration, 100_000)
        set(kVTCompressionPropertyKey_PrioritizeEncodingSpeedOverQuality, true)
        set(kVTCompressionPropertyKey_ColorPrimaries, kCVImageBufferColorPrimaries_ITU_R_709_2)
        set(kVTCompressionPropertyKey_TransferFunction, kCVImageBufferTransferFunction_ITU_R_709_2)
        set(kVTCompressionPropertyKey_YCbCrMatrix, kCVImageBufferYCbCrMatrix_ITU_R_709_2)
        setRate(bitsPerSecond)
        VTCompressionSessionPrepareToEncodeFrames(made)
    }

    func setRate(_ bitsPerSecond: Int) {
        guard let session else { return }
        VTSessionSetProperty(session, key: kVTCompressionPropertyKey_AverageBitRate, value: bitsPerSecond as CFTypeRef)
        // And never more than half as much again in any second.
        let most: [Any] = [bitsPerSecond * 3 / 16, 1.0]
        VTSessionSetProperty(session, key: kVTCompressionPropertyKey_DataRateLimits, value: most as CFArray)
    }

    /// The next picture encoded is a key frame.
    func keyFrame() {
        lock.lock()
        keyNext = true
        lock.unlock()
    }

    func encode(_ picture: CVPixelBuffer, at time: CMTime) {
        guard let session else { return }
        lock.lock()
        let key = keyNext
        keyNext = false
        lock.unlock()
        let taken = Server.now()
        let asked: CFDictionary? = key ? [kVTEncodeFrameOptionKey_ForceKeyFrame: true] as CFDictionary : nil
        VTCompressionSessionEncodeFrame(session, imageBuffer: picture, presentationTimeStamp: time, duration: .invalid,
                                        frameProperties: asked, infoFlagsOut: nil) { [weak self] status, _, sample in
            guard let self else { return }
            // No error and no frame is the encoder leaving a picture out to keep to
            // its rate. An error is said, or a TV waits for a picture with no reason given.
            guard status == noErr else { return self.refused(status) }
            guard let sample, let (frame, isKey) = self.withStartCodes(sample) else { return }
            self.onFrame?(frame, isKey, taken)
        }
    }

    private var refusedAt = 0.0

    /// The encoder gave an error for a picture: said on the app's output, at most
    /// once in five seconds.
    private func refused(_ status: OSStatus) {
        let now = ProcessInfo.processInfo.systemUptime
        lock.lock()
        let said = now - refusedAt < 5
        if !said { refusedAt = now }
        lock.unlock()
        if !said { note("the encoder gave no frame for a picture (\(status))") }
    }

    func stop() {
        guard let was = session else { return }
        session = nil
        VTCompressionSessionCompleteFrames(was, untilPresentationTimeStamp: .invalid)
        VTCompressionSessionInvalidate(was)
    }

    /// The encoder writes each part of a frame with its length before it, and keeps
    /// the stream's parameters apart. A player reading a bare stream wants a start
    /// code before each part, and the parameters before every key frame.
    private func withStartCodes(_ sample: CMSampleBuffer) -> (Data, Bool)? {
        guard let block = CMSampleBufferGetDataBuffer(sample), let format = CMSampleBufferGetFormatDescription(sample) else { return nil }
        var isKey = true
        if let notes = CMSampleBufferGetSampleAttachmentsArray(sample, createIfNecessary: false) as? [[CFString: Any]],
           let depends = notes.first?[kCMSampleAttachmentKey_NotSync] as? Bool {
            isKey = !depends
        }
        let code: [UInt8] = [0, 0, 0, 1]
        let length = CMBlockBufferGetDataLength(block)
        var out = Data(capacity: length + 256)
        if isKey {
            var count = 0
            if hevc {
                CMVideoFormatDescriptionGetHEVCParameterSetAtIndex(format, parameterSetIndex: 0, parameterSetPointerOut: nil,
                                                                   parameterSetSizeOut: nil, parameterSetCountOut: &count, nalUnitHeaderLengthOut: nil)
            } else {
                CMVideoFormatDescriptionGetH264ParameterSetAtIndex(format, parameterSetIndex: 0, parameterSetPointerOut: nil,
                                                                   parameterSetSizeOut: nil, parameterSetCountOut: &count, nalUnitHeaderLengthOut: nil)
            }
            for index in 0..<count {
                var bytes: UnsafePointer<UInt8>?
                var size = 0
                let status = hevc
                    ? CMVideoFormatDescriptionGetHEVCParameterSetAtIndex(format, parameterSetIndex: index, parameterSetPointerOut: &bytes,
                                                                         parameterSetSizeOut: &size, parameterSetCountOut: nil, nalUnitHeaderLengthOut: nil)
                    : CMVideoFormatDescriptionGetH264ParameterSetAtIndex(format, parameterSetIndex: index, parameterSetPointerOut: &bytes,
                                                                         parameterSetSizeOut: &size, parameterSetCountOut: nil, nalUnitHeaderLengthOut: nil)
                guard status == noErr, let bytes else { return nil }
                out.append(contentsOf: code)
                out.append(bytes, count: size)
            }
        }
        var whole = [UInt8](repeating: 0, count: length)
        guard CMBlockBufferCopyDataBytes(block, atOffset: 0, dataLength: length, destination: &whole) == kCMBlockBufferNoErr else { return nil }
        var at = 0
        while at + 4 <= length {
            let size = Int(whole[at]) << 24 | Int(whole[at + 1]) << 16 | Int(whole[at + 2]) << 8 | Int(whole[at + 3])
            at += 4
            guard size > 0, at + size <= length else { return nil }
            out.append(contentsOf: code)
            out.append(contentsOf: whole[at..<(at + size)])
            at += size
        }
        return (out, isKey)
    }
}
