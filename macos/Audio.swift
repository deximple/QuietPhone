// A microphone exists only while the person has a visible, active voice session.
import AVFoundation
import Foundation
import Speech

struct FinalPhrase: Sendable {
    let text: String
    let confidence: Double
    let began: Double
    let tail: Double
    let signalEnded: Double

    var reliable: Bool { confidence >= 0.60 && !text.isEmpty }

    var isStop: Bool {
        let phrase = text.lowercased().trimmingCharacters(in: .whitespacesAndNewlines)
            .trimmingCharacters(in: CharacterSet(charactersIn: ".!?"))
            .replacingOccurrences(of: " ", with: "")
        return ["멈춰", "멈춰줘", "정지", "중지", "잠깐", "아니", "취소", "취소해", "취소해줘",
                "그만", "끝", "cancel", "stop", "stoplistening"].contains(phrase)
    }
}

func uptimeMS() -> Double { ProcessInfo.processInfo.systemUptime * 1000 }

func speechLocale(_ language: String) async throws -> Locale {
    let code = language == "ko" ? "ko_KR" : "en_US"
    guard let locale = await DictationTranscriber.installedLocales.first(where: {
        $0.identifier.replacingOccurrences(of: "-", with: "_") == code
    }) else { throw SpeechFailure.unavailable }
    return locale
}

enum AudioUpdate: Sendable {
    case ready
    case level(Double)
    case final(FinalPhrase)
}

// Iterated by a single task. Start once, keep the tap alive while the previous result is checked.
final class MicrophoneFeed {
    typealias Handler = @Sendable (AudioUpdate) async -> Void
    private let handler: Handler
    private var engine: AVAudioEngine?
    private var iterator: AsyncThrowingStream<ReceivedBlock, Error>.Iterator?
    private var converter: AVAudioConverter?
    private var lastMeter = 0.0
    private var sample: [Int16]?
    private var offset = 0

    init(sample: [Int16]? = nil, handler: @escaping Handler) {
        self.sample = sample
        self.handler = handler
    }

    func start(format: AVAudioFormat) async throws {
        try Task.checkCancellation()
        if engine == nil && sample == nil {
            let active = AVAudioEngine()
            let node = active.inputNode
            let native = node.outputFormat(forBus: 0)
            guard native.channelCount > 0, (8000...192000).contains(native.sampleRate),
                  native.commonFormat == .pcmFormatFloat32, !native.isInterleaved,
                  let mono = AVAudioFormat(standardFormatWithSampleRate: native.sampleRate, channels: 1),
                  let converter = AVAudioConverter(from: mono, to: format) else { throw SpeechFailure.invalid }
            self.converter = converter
            iterator = try chunks(node, native, seconds: 180).makeAsyncIterator()
            engine = active
            active.prepare()
            try Task.checkCancellation()
            try active.start()
        }
        await handler(.ready)
    }

    func next() async throws -> ([Int16], Double)? {
        if let sample {
            // Only for the offline probe. It has no command worker or microphone.
            guard offset < sample.count else { return nil }
            let end = min(offset + 320, sample.count)
            let block = Array(sample[offset..<end])
            offset = end
            try await Task.sleep(for: .milliseconds(20))
            return (block, uptimeMS())
        }
        guard let converter else { throw SpeechFailure.invalid }
        while let block = try await iterator?.next() {
            try Task.checkCancellation()
            guard uptimeMS() - block.received < 750 else { throw SpeechFailure.invalid }
            let pcm = try convert(block.samples, from: converter.inputFormat, to: converter.outputFormat,
                                  using: converter)
            if pcm.isEmpty { continue }
            if block.received - lastMeter >= 66 {
                lastMeter = block.received
                let power = pcm.reduce(0.0) { $0 + Double($1) * Double($1) } / Double(pcm.count)
                await handler(.level(min(1, sqrt(power) / 3400)))
            }
            return (pcm, block.received)
        }
        return nil
    }

    func close() {
        engine?.stop()
        engine?.inputNode.removeTap(onBus: 0)
        engine = nil
        iterator = nil
    }

    static func listen(language: String, handler: @escaping Handler) async throws {
        let locale = try await speechLocale(language)
        try Task.checkCancellation()
        guard await AVCaptureDevice.requestAccess(for: .audio) else { throw SpeechFailure.microphone }
        let feed = MicrophoneFeed(handler: handler)
        defer { feed.close() }
        while !Task.isCancelled {
            let result = try await analyzeLive(locale, feed: feed)
            try Task.checkCancellation()
            await handler(.final(result))
            if result.isStop { break }
        }
    }
}
