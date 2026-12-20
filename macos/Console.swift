import Foundation
import Combine

struct Record: Identifiable {
    let id = UUID()
    let title: String
    let kind: String
    let ok: Bool
    let voice: Double?
    let plan: Double?
    let phone: Double?
    let tps: Double?
    let reused: Bool
    let elapsed: Double
    let milestones: (tap: Double, frame: Double)?
}

@MainActor
final class Console: ObservableObject {
    enum Phase { case idle, checking, starting, ready, busy, stopping }
    @Published var engine: Engine = .quietphone
    @Published var connections: [Engine: PlannerConnection]
    @Published var settingsVisible = false
    @Published var settingsEngine: Engine = .agy
    let preferences: UserDefaults?
    @Published var language = "ko"
    @Published var scope = Scope()
    @Published var host: HostChecks?
    @Published var connectionVisible = false
    @Published var candidate: Int?
    @Published var inputReady = false
    @Published var phase: Phase = .idle
    @Published var mic = false
    @Published var hearing = false
    @Published var meter = [Double](repeating: 0, count: 84)
    @Published var field = ""
    @Published var message = ""
    @Published var warning = false
    @Published var history: [Record] = []
    @Published var hotkey = false
    @Published var hotkeyError = false
    var onRecording: ((Bool) -> Void)?
    var onShortcut: ((Bool) -> Bool)?
    private var pending: (start: Double, voice: Double?)?
    private var acceptAfter = 0.0
    private var turns = 0
    private var input: Task<Void, Never>?
    private var idle: Task<Void, Never>?
    private var worker: Worker?
    private var queuedStart: String?
    private var sessionID = UUID()
    private let executable: URL?

    typealias Listen = @Sendable (String, @escaping MicrophoneFeed.Handler) async throws -> Void
    private let listen: Listen

    init(executable: URL? = nil, defaults: UserDefaults? = nil, listen: @escaping Listen = {
        try await MicrophoneFeed.listen(language: $0, handler: $1)
    }) {
        self.preferences = defaults
        self.connections = PlannerConnection.load(defaults)
        self.executable = executable
        self.listen = listen
    }

    var idleNow: Bool { phase == .idle }
    var allowsText: Bool { phase == .idle || phase == .ready }
    var isActive: Bool { !idleNow && phase != .checking }
    var status: String {
        switch phase {
        case .checking: "창 확인 중"
        case .starting: "준비 중"
        case .busy: "처리 중"
        case .stopping: "종료 중"
        case .ready: mic ? (hearing ? "듣고 있어요" : "음성 준비 중") : "입력 대기"
        case .idle: "대기 중"
        }
    }

    func configureHotkey(_ newValue: Bool) {
        let success = onShortcut?(newValue) ?? false
        hotkeyError = newValue && !success
        hotkey = newValue && success
    }

    func actingError(_ error: Error) {
        if let error = error as? SpeechFailure {
            switch error {
            case .unavailable: message = "Mac에 선택한 언어의 받아쓰기 모델이 필요합니다."
            case .microphone: message = "시스템 설정의 개인정보 보호에서 마이크 권한을 확인하세요."
            case .noPhrase: message = "음성 대기 시간이 끝났습니다."
            case .invalid: message = "음성이 불완전해 멈췄어요. 명령은 반복하지 않습니다."
            }
        } else {
            message = (error as? LinkFailure)?.detail ?? LinkFailure.protocolError.detail
        }
        warning = true
    }

    func dismissConnection() {
        connectionVisible = false
        candidate = nil
    }

    func inspectMirror() {
        guard idleNow else { return }
        connectionVisible = true
        candidate = nil
        phase = .checking
        warning = false
        message = "미러링 창과 Mac 권한을 확인하고 있어요."
        Task {
            defer { phase = .idle }
            do {
                let version = try await Worker.checked(["--version"])
                guard version.data.version == requiredVersion else { throw LinkFailure.version }
                let doctor = try await Worker.checked(["doctor"])
                guard connectionVisible else { return }
                let checks = HostChecks(checks: doctor.data.checks ?? [:])
                host = checks
                inputReady = doctor.data.input_ready == true
                guard doctor.data.observation_ready == true, checks.windowCheckReady else {
                    warning = true
                    message = checks.missing
                    return
                }
                let session = try await Worker.checked(["session", "status"])
                guard session.ok else { throw LinkFailure.occupied }
                guard let id = session.data.window_id else { throw LinkFailure.window }
                guard session.data.can_confirm == true else { throw LinkFailure.occupied }
                guard connectionVisible else { return }
                candidate = id
                message = inputReady ? "" : checks.missing
            } catch { actingError(error) }
        }
    }

    func approve(_ approved: Scope) {
        guard idleNow, let id = approved.windowID, candidate == id,
              !approved.canOpen || inputReady else { return }
        dismissConnection()
        phase = .checking
        Task {
            defer { phase = .idle }
            do {
                let previous = try await Worker.checked(["session", "status"])
                guard previous.ok, previous.data.can_confirm == true else { throw LinkFailure.occupied }
                guard previous.data.window_id == id else { throw LinkFailure.window }
                if previous.data.valid != true {
                    let confirmation = try await Worker.checked(["session", "confirm", "--window-id", String(id)])
                    guard confirmation.ok, confirmation.data.window_id == id else { throw LinkFailure.approval }
                }
                let verified = try await Worker.checked(approved.canOpen ? ["status", "--check"] : ["status"])
                guard verified.ok, verified.data.window_id == id,
                      verified.data.device_identity == "session_confirmed" else {
                    message = verified.ok ? LinkFailure.approval.detail : verified.issue
                    warning = true
                    return
                }
                scope = approved
                message = approved.summary
                warning = false
                history.removeAll()
            } catch { actingError(error) }
        }
    }

    func preview() {
        guard idleNow else { return }
        scope = Scope()
        history.removeAll()
        warning = false
        message = ""
    }

    func toggleVoice() {
        guard !connectionVisible, !settingsVisible, phase != .checking else { return }
        if idleNow { begin(voice: true) }
        else if !mic && phase == .ready { startMic() }
        else { stop() }
    }

    func submit(_ command: String) {
        let phrase = command.trimmingCharacters(in: .whitespaces)
        guard !phrase.isEmpty, !connectionVisible, !settingsVisible, allowsText else { return }
        field = ""
        if idleNow { begin(voice: false, first: phrase) }
        else { dispatch(phrase, signalEnded: nil) }
    }

    private func begin(voice: Bool, first: String? = nil) {
        guard idleNow else { return }
        warning = false
        message = ""
        guard engine == .quietphone || engine.path != nil else {
            warning = true
            message = "\(engine.name) 실행 파일을 찾지 못했습니다."
            return
        }
        do {
            let item = connections[engine]
            guard engine == .quietphone || item?.valid == true && item?.engine == engine
                else { throw LinkFailure.account }
            let link = try Worker(scope.arguments(engine: engine, connection: item), executable: executable,
                                  profile: item?.profile ?? "")
            worker = link
            phase = .starting
            turns = 0
            sessionID = UUID()
            queuedStart = first
            Task {
                do {
                    try await link.read { [self] receipt in try receive(receipt, voice: voice) }
                } catch { actingError(error) }
                if pending != nil {
                    message = "응답이 끊겼습니다. 아이폰을 직접 확인하세요. 명령은 반복하지 않습니다."
                    warning = true
                } else if !link.ready && message.isEmpty {
                    actingError(LinkFailure.protocolError)
                }
                await finish()
            }
        } catch { actingError(error) }
    }

    private func receive(_ receipt: Receipt, voice: Bool) throws {
        guard receipt.command == "live" else { throw LinkFailure.protocolError }
        let data = receipt.data
        if data.event == "ready" {
            guard phase != .stopping else { return }
            guard phase == .starting, receipt.ok, data.version == requiredVersion,
                  data.engine == engine.rawValue, data.preview == scope.preview,
                  data.model == connections[engine]?.variant,
                  (data.effort ?? "") == (connections[engine]?.effort ?? ""),
                  data.window_id == scope.windowID else { throw LinkFailure.version }
            phase = .ready
            scheduleIdle()
            if voice { startMic() }
            if let first = queuedStart {
                queuedStart = nil
                dispatch(first, signalEnded: nil)
            }
            return
        }
        if let current = pending {
            let total = uptimeMS() - current.start + (current.voice ?? 0)
            let kind = receipt.ok ? (scope.preview ? "미리보기" : "iPhone") : "중단"
            let verified = receipt.ok && !scope.preview && data.intent == "open"
                && receipt.delivery == "submitted" && receipt.effect == "verified"
            let marks = verified ? data.voice_ms?.milestones(elapsed: total, voice: current.voice) : nil
            let record = Record(title: receipt.summary, kind: kind, ok: receipt.ok,
                                voice: current.voice, plan: data.voice_ms?.plan,
                                phone: data.voice_ms?.device, tps: data.output_tokens_per_second,
                                reused: data.plan_reused == true, elapsed: total, milestones: marks)
            history = [record] + history.prefix(5)
            pending = nil
        } else if receipt.ok { throw LinkFailure.protocolError }
        if !receipt.ok {
            warning = true
            message = receipt.issue
            stop()
        } else if data.intent == "cancel" || turns >= 32 || phase == .stopping {
            stop()
        } else {
            phase = .ready
            acceptAfter = uptimeMS()
            scheduleIdle()
        }
    }

    private func scheduleIdle() {
        idle?.cancel()
        idle = Task {
            do { try await Task.sleep(for: .seconds(29)) } catch { return }
            if phase == .ready {
                message = "입력이 없어 세션을 종료했어요."
                stop()
            }
        }
    }

    private func dispatch(_ text: String, signalEnded: Double?) {
        guard let worker, phase == .ready, pending == nil else { return }
        do {
            let sent = uptimeMS()
            try worker.send(text)
            idle?.cancel()
            pending = (sent, signalEnded.map { sent - $0 })
            phase = .busy
            turns += 1
            message = ""
            warning = false
        } catch {
            actingError(error)
            stop()
        }
    }

    private func startMic() {
        guard !mic, phase == .ready else { return }
        mic = true
        onRecording?(true)
        let id = sessionID
        let code = language
        let listen = self.listen
        input = Task { [weak self] in
            // listen returns only after its defer has stopped the engine and removed the tap.
            defer { self?.micClosed() }
            do {
                try Task.checkCancellation()
                try await listen(code) { [weak self] change in
                    await self?.handle(change, session: id)
                }
            } catch {
                guard let self, self.sessionID == id, !Task.isCancelled else { return }
                self.actingError(error)
                self.stop()
            }
        }
    }

    private func handle(_ update: AudioUpdate, session: UUID) {
        guard session == sessionID, mic, phase != .stopping else { return }
        switch update {
        case .ready:
            hearing = true
        case .level(let value):
            meter.removeFirst()
            meter.append(value)
        case .final(let phrase):
            if phrase.isStop {
                stop()
                return
            }
            guard phrase.reliable else {
                warning = true
                message = "음성이 불확실해 멈췄어요. 이 문장은 실행하지 않았습니다."
                stop()
                return
            }
            guard phase == .ready, phrase.began >= acceptAfter else {
                message = "처리 중에 겹친 명령은 실행하지 않았어요."
                return
            }
            dispatch(phrase.text, signalEnded: phrase.signalEnded)
        }
    }

    private func micClosed() {
        if mic { onRecording?(false) }
        mic = false
        hearing = false
        meter = meter.map { _ in 0 }
    }

    func stop() {
        guard isActive else { return }
        phase = .stopping
        idle?.cancel()
        input?.cancel()
        queuedStart = nil
        worker?.close(cancel: pending != nil)
    }

    private func finish() async {
        phase = .stopping
        idle?.cancel()
        input?.cancel()
        await input?.value
        input = nil
        worker = nil
        pending = nil
        acceptAfter = 0
        queuedStart = nil
        phase = .idle
        if warning { scope = Scope() }
    }
}
