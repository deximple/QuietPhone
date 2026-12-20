// On-device speech adapter. No phone access, files, network or event posting.
import AVFoundation
import Foundation
import Speech

enum SpeechFailure: Error { case noPhrase, unavailable, microphone, invalid }
private let rate = 16_000
private let limit = rate * 8
private func now() -> Double { ProcessInfo.processInfo.systemUptime * 1000 }

private func buffer(_ pcm: [Int16], _ format: AVAudioFormat) throws -> AVAudioPCMBuffer {
    guard !pcm.isEmpty, let audio = AVAudioPCMBuffer(
        pcmFormat: format, frameCapacity: AVAudioFrameCount(pcm.count)
    ), let channel = audio.int16ChannelData?[0] else { throw SpeechFailure.invalid }
    audio.frameLength = audio.frameCapacity
    channel.update(from: pcm, count: pcm.count)
    return audio
}

private func wavInput() throws -> [Int16] {
    var data = Data()
    let input = FileHandle.standardInput
    while data.count <= 2 * limit,
          let block = try input.read(upToCount: min(16384, 2 * limit + 1 - data.count)),
          !block.isEmpty {
        data.append(block)
    }
    guard data.count >= 2, data.count <= 2 * limit, data.count.isMultiple(of: 2)
    else { throw SpeechFailure.invalid }
    var result = [Int16](repeating: 0, count: data.count / 2)
    _ = result.withUnsafeMutableBytes { data.copyBytes(to: $0) }
    return result
}

struct ReceivedBlock: Sendable {
    let samples: [Float]
    let received: Double
}

// AVAudioEngine owns its tap buffers. Enqueue a copy and never wait for analysis on the tap.
func chunks(_ node: AVAudioInputNode, _ native: AVAudioFormat, seconds: Int = 8)
    throws -> AsyncThrowingStream<ReceivedBlock, Error> {
    let (frames, stream) = AsyncThrowingStream<ReceivedBlock, Error>.makeStream(
        bufferingPolicy: .bufferingOldest(32))
    @Sendable func accept(_ block: AVAudioPCMBuffer) {
        guard let ch = block.floatChannelData?[0], block.frameLength > 0,
              block.frameLength <= 16384 else {
            stream.finish(throwing: SpeechFailure.invalid)
            return
        }
        let received = now()
        let copy = Array(UnsafeBufferPointer(start: ch, count: Int(block.frameLength)))
        if case .dropped = stream.yield(ReceivedBlock(samples: copy, received: received)) {
            stream.finish(throwing: SpeechFailure.invalid)
        }
    }
    // Bound wall time too, even when the device stops delivering buffers.
    DispatchQueue.global().asyncAfter(deadline: .now() + .seconds(seconds)) {
        stream.finish(throwing: SpeechFailure.noPhrase)
    }
    #if compiler(>=6.4)
    if #available(macOS 27, *) {
        try node.installAudioTap(onBus: 0, bufferSize: 1024, format: native) { block, _ in
            accept(AVAudioPCMBuffer(copying: block))
        }
    } else {
        node.installTap(onBus: 0, bufferSize: 1024, format: native) { block, _ in accept(block) }
    }
    #else
    node.installTap(onBus: 0, bufferSize: 1024, format: native) { block, _ in accept(block) }
    #endif
    return frames
}

func convert(_ data: [Float], from mono: AVAudioFormat, to format: AVAudioFormat,
                     using converter: AVAudioConverter) throws -> [Int16] {
    guard let input = AVAudioPCMBuffer(pcmFormat: mono, frameCapacity: AVAudioFrameCount(data.count)),
          let dest = input.floatChannelData?[0],
          let output = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(
            Double(data.count) * format.sampleRate / mono.sampleRate + 64
          )) else { throw SpeechFailure.invalid }
    input.frameLength = input.frameCapacity
    dest.update(from: data, count: data.count)
    var provided = false
    var error: NSError?
    let status = converter.convert(to: output, error: &error) { _, flag in
        if provided { flag.pointee = .noDataNow; return nil }
        provided = true
        flag.pointee = .haveData
        return input
    }
    guard status != .error, error == nil, let samples = output.int16ChannelData?[0]
    else { throw SpeechFailure.invalid }
    return Array(UnsafeBufferPointer(start: samples, count: Int(output.frameLength)))
}

private struct Endpoint {
    var heard = 0
    var silent = 0
    var count = 0

    private(set) var lastSignal: Double?

    static func hasSignal(_ chunk: [Int16]) -> Bool {
        !chunk.isEmpty && chunk.reduce(0.0) { $0 + Double($1) * Double($1) }
            > 240 * 240 * Double(chunk.count)
    }

    mutating func complete(_ chunk: [Int16], received: Double) throws -> Bool {
        guard !chunk.isEmpty else { return false }
        count += chunk.count
        guard count <= limit else { throw SpeechFailure.noPhrase }
        if Self.hasSignal(chunk) {
            lastSignal = received
            heard += chunk.count
            silent = 0
        } else {
            silent += chunk.count
        }
        return heard >= rate / 8 && silent >= rate * 2 / 5
    }

    // The last above-threshold buffer is a proxy for the end of speech.
    // Audio lengths are sample counts. Tail time includes queued work and finalization.
    func timing(at end: Double) throws -> [String: Double] {
        guard let lastSignal, end >= lastSignal else { throw SpeechFailure.invalid }
        return ["audio_ms": 1000 * Double(count) / Double(rate),
                "silence_ms": 1000 * Double(silent) / Double(rate),
                "tail_ms": end - lastSignal]
    }
}

private func listen(_ format: AVAudioFormat, feed: ([Int16]) throws -> Void) async throws -> Endpoint {
    let engine = AVAudioEngine()
    let node = engine.inputNode
    let native = node.outputFormat(forBus: 0)
    guard native.channelCount > 0, native.sampleRate >= 8000, native.sampleRate <= 192000,
          native.commonFormat == .pcmFormatFloat32, !native.isInterleaved,
          let mono = AVAudioFormat(standardFormatWithSampleRate: native.sampleRate, channels: 1),
          let converter = AVAudioConverter(from: mono, to: format)
    else { throw SpeechFailure.invalid }
    var endpoint = Endpoint()
    let audio = try chunks(node, native)
    defer { engine.stop(); node.removeTap(onBus: 0) }
    engine.prepare()
    try engine.start()
    FileHandle.standardError.write(Data("Listening for one phrase (8 s max).\n".utf8))
    try feed([Int16](repeating: 0, count: rate / 6))
    for try await block in audio {
        let pcm = try convert(block.samples, from: mono, to: format, using: converter)
        if pcm.isEmpty { continue }
        let done = try endpoint.complete(pcm, received: block.received)
        try feed(pcm)
        if done { return endpoint }
    }
    throw SpeechFailure.noPhrase
}

@available(macOS 26, *)
private struct Passage {
    let text: String
    let confidence: Double
    let prepare: Double
    let finish: Double
    let pcm: [Int16]
    let endpoint: Endpoint?
}

// No partial dispatch. Wait for end-of-input finalization AND the complete result sequence.
@available(macOS 26, *)
private func read(_ language: Locale, samples: [Int16]?,
                  source: (AVAudioFormat, ([Int16]) throws -> Void) async throws -> Endpoint = listen,
                  retainSamples: Bool = true) async throws -> Passage {
    let start = now()
    var preset = DictationTranscriber.Preset.phrase
    preset.reportingOptions = []
    preset.transcriptionOptions = []
    preset.attributeOptions = [.transcriptionConfidence]
    let transcriber = DictationTranscriber(locale: language, preset: preset)
    let analyzer = SpeechAnalyzer(modules: [transcriber])
    #if QUIETPHONE_APP
    let context = AnalysisContext()
    if language.identifier.hasPrefix("ko") {
        // Bias only nouns and explicit refusals. Do not bias the recognizer toward actions or remove negations.
        context.contextualStrings[.general] = ["멈춰", "취소", "그만", "열지 마", "하지 마", "홈 화면", "설정", "시계", "설정이랑 시계",
            "블루투스", "알람", "카카오톡", "로보락"]
        try await analyzer.setContext(context)
    }
    #endif
    guard let format = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: Double(rate),
                                     channels: 1, interleaved: false) else { throw SpeechFailure.invalid }
    try await analyzer.prepareToAnalyze(in: format)
    let response = Task { [transcriber] in
        var text = ""
        var confidence: [Double] = []
        for try await item in transcriber.results {
            text += String(item.text.characters)
            guard text.utf8.count <= 256 else { throw SpeechFailure.invalid }
            for run in item.text.runs {
                if let c = run.transcriptionConfidence { confidence.append(Double(c)) }
            }
        }
        return (text, confidence.min() ?? 0)
    }
    let (stream, input) = AsyncStream<AnalyzerInput>.makeStream()
    var endpoint: Endpoint?
    var recorded: [Int16] = []
    do {
        try await analyzer.start(inputSequence: stream)
        let ready = now()
        if let samples {
            input.yield(AnalyzerInput(buffer: try buffer(samples, format)))
        } else {
            endpoint = try await source(format) { chunk in
                if retainSamples { recorded.append(contentsOf: chunk) }
                input.yield(AnalyzerInput(buffer: try buffer(chunk, format)))
            }
        }
        let sent = now()
        input.finish()
        try await analyzer.finalizeAndFinishThroughEndOfInput()
        let (text, confidence) = try await response.value
        return Passage(text: text, confidence: confidence, prepare: ready-start,
                       finish: now()-sent, pcm: samples ?? recorded, endpoint: endpoint)
    } catch {
        input.finish()
        response.cancel()
        await analyzer.cancelAndFinishNow()
        throw error
    }
}

// Overlap short windows on the strongest local waveform match, preserving pitch.
func slower(_ source: [Int16]) -> [Int16] {
    let overlap = 256, advance = 320, radius = 96, window = advance + overlap
    guard source.count > window * 2 else { return source }
    let hop = Int((Double(advance) * 0.76).rounded())
    let input = source.map(Float.init)
    var output = Array(input.prefix(window))
    var expected = hop
    var previous = 0
    while expected + window < input.count {
        let offset = output.count - overlap
        var best = expected
        var score: Float = -2
        for pos in max(previous + 32, expected - radius)...min(expected + radius, input.count-window) {
            var dot: Float = 0, energy: Float = 1
            for i in stride(from: 0, to: overlap, by: 2) {
                let x = input[pos+i]
                dot += output[offset+i] * x
                energy += x*x
            }
            let corr = dot / energy.squareRoot()
            if corr > score { score = corr; best = pos }
        }
        for i in 0..<overlap {
            let fraction = Float(i) / Float(overlap)
            output[offset+i] = (1-fraction) * output[offset+i] + fraction * input[best+i]
        }
        output.append(contentsOf: input[(best+overlap)..<(best+window)])
        expected += hop
        previous = best
    }
    output.append(contentsOf: input[(previous+window)...])
    return output.map { Int16(clamping: Int($0)) }
}

#if QUIETPHONE_APP
// One prepared analyzer per utterance. Keep the same microphone and converter across turns.
func analyzeLive(_ language: Locale, feed: MicrophoneFeed) async throws -> FinalPhrase {
    var began = 0.0
    let transcript = try await read(language, samples: nil, source: { format, push in
        try await feed.start(format: format)
        var endpoint = Endpoint()
        var leading: [Int16] = []
        while let (samples, time) = try await feed.next() {
            try Task.checkCancellation()
            if began == 0 {
                if !Endpoint.hasSignal(samples) {
                    leading = Array((leading + samples).suffix(rate / 6))
                    continue
                }
                began = time - Double(samples.count) / 16
                // Match a live microphone that was already armed before the person began.
                try push([Int16](repeating: 0, count: max(0, rate / 6 - leading.count)) + leading)
            }
            let done = try endpoint.complete(samples, received: time)
            try push(samples)
            if done { return endpoint }
        }
        throw SpeechFailure.noPhrase
    }, retainSamples: false)
    try Task.checkCancellation()
    guard let endpoint = transcript.endpoint, let ended = endpoint.lastSignal else { throw SpeechFailure.invalid }
    let timing = try endpoint.timing(at: now())
    return FinalPhrase(text: transcript.text, confidence: transcript.confidence,
                       began: began, tail: timing["tail_ms"] ?? 0, signalEnded: ended)
}

func analyzeSample(_ language: Locale) async throws -> FinalPhrase {
    let samples = try wavInput() + [Int16](repeating: 0, count: rate / 2)
    let feed = MicrophoneFeed(sample: samples, handler: { _ in })
    return try await analyzeLive(language, feed: feed)
}
#else
@main
struct Voice {
    static func emit(_ fields: [String: Any]) throws {
        let data = try JSONSerialization.data(withJSONObject: fields)
        FileHandle.standardOutput.write(data)
    }

    @available(macOS 26, *)
    static func run() async throws {
        let args = CommandLine.arguments
        guard args.count == 3 || (args.count == 4 && args[3] == "preview"),
              ["file", "check", "listen"].contains(args[1]), ["ko", "en"].contains(args[2])
        else { throw SpeechFailure.invalid }
        let lang = args[2] == "ko" ? "ko_KR" : "en_US"
        guard let locale = await DictationTranscriber.installedLocales.first(where: {
            $0.identifier.replacingOccurrences(of: "-", with: "_") == lang
        }) else { throw SpeechFailure.unavailable }
        if args[1] == "check" {
            try emit(["ready": true])
            return
        }
        if args[1] == "listen" {
            guard await AVCaptureDevice.requestAccess(for: .audio) else { throw SpeechFailure.microphone }
        }
        let result = try await read(locale, samples: args[1] == "file" ? wavInput() : nil)
        var alternative = ""
        var repair = 0.0
        // Only preview may clarify a clipped phrase or a low-confidence list.
        // The parent checks action and ordered labels before showing the suggestion.
        let first = result.text.replacingOccurrences(of: " ", with: "")
        if args.count == 4 && lang == "ko_KR" &&
            !["열", "실행", "켜", "취소", "그만", "중지", "아니", "말고", "하지", "마", "안"]
                .contains(where: first.contains) &&
            (result.confidence < 0.60 || !["찾아", "보여"].contains(where: first.contains)) {
            let before = now()
            alternative = try await read(locale, samples: slower(result.pcm)).text
            repair = now() - before
        }
        var fields: [String: Any] = [
            "phrase": result.text, "alternative": alternative, "confidence": result.confidence,
            "finish_ms": result.finish, "prepare_ms": result.prepare, "repair_ms": repair
        ]
        if let endpoint = result.endpoint {
            for (key, value) in try endpoint.timing(at: now()) { fields[key] = value }
        }
        try emit(fields)
    }

    static func main() async {
        guard #available(macOS 26, *) else { exit(20) }
        do { try await run() }
        catch SpeechFailure.unavailable { exit(20) }
        catch SpeechFailure.microphone { exit(21) }
        catch SpeechFailure.noPhrase { exit(22) }
        catch { exit(23) }
    }
}
#endif
