import SwiftUI

extension Color {
    init(_ rgb: UInt32) {
        self.init(.sRGB, red: Double(rgb >> 16 & 255) / 255, green: Double(rgb >> 8 & 255) / 255,
                  blue: Double(rgb & 255) / 255, opacity: 1)
    }
    static let mintQP = Color(0x83F3CA)
    static let secondaryQP = Color(0xA5B2C3)
    static let baseQP = Color(0x111820)
    static let panelQP = Color(0x19232E)
    static let lineQP = Color.white.opacity(0.10)
    static let cautionQP = Color(0xFFD28F)
}

struct Mark: View {
    var body: some View {
        ZStack {
            RoundedRectangle(cornerRadius: 9).fill(Color.mintQP)
            HStack(spacing: 2.4) {
                ForEach([7, 16, 22, 13, 6], id: \.self) { h in
                    Capsule().fill(Color.baseQP).frame(width: 2.4, height: CGFloat(h))
                }
            }
        }.frame(width: 34, height: 34)
    }
}

struct Meter: View {
    var levels: [Double]
    var active: Bool
    var body: some View {
        Canvas { context, size in
            let spacing = size.width / CGFloat(levels.count)
            for (i, value) in levels.enumerated() {
                let h = 3 + (size.height - 3) * CGFloat(min(1, sqrt(value)))
                let bar = CGRect(x: CGFloat(i) * spacing, y: (size.height - h) / 2, width: 3, height: h)
                let paint = active ? Color.mintQP.opacity(0.35 + Double(i) * 0.65 / Double(levels.count))
                                   : Color.secondaryQP.opacity(0.32)
                context.fill(Path(roundedRect: bar, cornerRadius: 1.5), with: .color(paint))
            }
        }.accessibilityHidden(true)
    }
}

struct Chip: ButtonStyle {
    var filled = false
    var selected = false
    @Environment(\.isEnabled) var enabled
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.font(.system(size: 13, weight: filled ? .bold : .medium))
            .foregroundStyle(filled ? Color.baseQP : (selected ? .mintQP : .white))
            .padding(.horizontal, 13).frame(height: filled ? 39 : 32)
            .background(filled ? Color.mintQP : (selected ? Color.mintQP.opacity(0.11) : .white.opacity(0.06)),
                        in: RoundedRectangle(cornerRadius: 9))
            .opacity(!enabled ? 0.45 : (configuration.isPressed ? 0.62 : 1))
            .contentShape(Rectangle())
    }
}

private func ms(_ value: Double?) -> String {
    guard let value else { return "–" }
    if value < 0.1 { return "<0.1 ms" }
    return String(format: value < 10 ? "%.1f ms" : "%.0f ms", value)
}

private struct Sidebar: View {
    @ObservedObject var c: Console
    let icons = ["waveform", "sparkles", "asterisk", "chevron.left.forwardslash.chevron.right", "bolt"]
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 10) {
                Mark()
                VStack(alignment: .leading, spacing: 1) {
                    Text("QuietPhone").font(.system(size: 18, weight: .semibold))
                    Text("v" + requiredVersion).font(.system(size: 11, design: .monospaced))
                        .foregroundStyle(Color.secondaryQP)
                }
                Spacer(minLength: 0)
                Button { c.openSettings() } label: {
                    Image(systemName: "gearshape").font(.system(size: 16, weight: .medium))
                        .foregroundStyle(Color.secondaryQP).frame(width: 24, height: 30)
                }.buttonStyle(.plain).help("설정 · CLI 연결 (⌘,)").accessibilityLabel("설정 · CLI 연결")
                    .disabled(!c.idleNow)
            }.padding(.bottom, 23)
            Text("명령을 처리할 CLI").font(.system(size: 12, weight: .medium))
                .foregroundStyle(Color.secondaryQP).padding(.bottom, 9)
            ForEach(Array(Engine.allCases.enumerated()), id: \.element) { i, engine in
                let selected = engine == c.engine
                Button {
                    c.select(engine)
                } label: {
                    HStack(spacing: 10) {
                        Image(systemName: icons[i]).font(.system(size: 15, weight: .medium))
                            .frame(width: 20)
                        Text(engine.name).font(.system(size: 14, weight: .medium))
                        Spacer()
                        if selected { Image(systemName: "checkmark").font(.system(size: 12, weight: .bold)) }
                        else if engine.path == nil { Text("미설치").font(.system(size: 11)) }
                        else if c.connections[engine] != nil {
                            Image(systemName: "link").font(.system(size: 11)).foregroundStyle(Color.mintQP)
                        }
                        else if engine != .quietphone { Text("연결").font(.system(size: 11)) }
                    }.padding(.horizontal, 11).frame(height: 38)
                        .foregroundStyle(selected ? Color.mintQP : .white.opacity(0.82))
                        .background(selected ? Color.mintQP.opacity(0.11) : .clear,
                                    in: RoundedRectangle(cornerRadius: 10)).contentShape(Rectangle())
                }.buttonStyle(.plain).disabled(!c.idleNow)
            }
            if let active = c.connections[c.engine] {
                ModelControls(choice: Binding(get: { c.connections[active.engine] ?? active },
                                               set: { c.saveConnection($0) }), compact: true)
                    .disabled(!c.idleNow).padding(.top, 9)
            }
            Text(c.engine == .quietphone ? "Mac에서 직접 해석합니다.\n외부 모델을 호출하지 않습니다." :
                    "지원 문구를 \(c.engine.name)에 전달합니다. 계정 사용량과 비용이 발생할 수 있습니다.")
                .fixedSize(horizontal: false, vertical: true).lineSpacing(3)
                .foregroundStyle(Color.secondaryQP).font(.system(size: 12)).padding(.top, 14)
            Spacer(minLength: 12)
            Divider().padding(.bottom, 16)
            Toggle("전역 단축키", isOn: Binding(get: { c.hotkey }, set: c.configureHotkey))
                .toggleStyle(.switch).controlSize(.small).tint(.mintQP)
                .frame(maxWidth: .infinity, alignment: .leading)
            Text(c.hotkeyError ? "이미 사용 중인 단축키입니다." : "⌃  ⌥  Space    음성 시작 · 중단")
                .font(.system(size: 12)).foregroundStyle(c.hotkeyError ? Color.cautionQP : .secondaryQP)
                .padding(.top, 8)
        }.padding(.horizontal, 22).padding(.top, 38).padding(.bottom, 25)
            .frame(width: 237).background(Color(0x151E28))
    }
}

private struct Report: View {
    let record: Record
    var body: some View {
        VStack(alignment: .leading, spacing: 13) {
            HStack {
                Text(record.kind).foregroundStyle(record.ok ? Color.mintQP : .cautionQP)
                Text(record.title).lineLimit(2).help(record.title)
                Spacer()
                if record.reused {
                    Text("해석 재사용").foregroundStyle(Color.secondaryQP)
                } else if let rate = record.tps {
                    Text(String(format: "agy %.1f t/s", rate)).monospacedDigit()
                        .help("agy가 보고한 응답 단계의 출력 토큰 수 ÷ 해당 단계 소요 시간. 추론 토큰이 포함될 수 있습니다.")
                }
            }.font(.system(size: 13, weight: .medium))
            HStack(spacing: 0) {
                if let marks = record.milestones {
                    let origin = record.voice == nil ? "명령 전송" : "마지막 음성 신호"
                    if let voice = record.voice {
                        time("음성 확정", voice)
                    } else {
                        time("CLI 해석", record.plan)
                    }
                    time("탭 전송", marks.tap, upper: true)
                        .help("\(origin)부터 Mac에서 탭 전송이 끝날 때까지의 상한입니다.")
                    time("첫 화면", marks.frame, upper: true)
                        .help("\(origin)부터 같은 목적지를 연속 확인한 두 화면 중 첫 화면의 캡처 완료까지의 상한입니다.")
                    time("확인 완료", record.elapsed)
                        .help("\(origin)부터 두 번째 화면을 확인하고 결과를 받을 때까지입니다. 세션 준비 시간은 제외합니다.")
                } else {
                    time("음성 확정", record.voice)
                    time("CLI 해석", record.plan)
                    time("기기 확인", record.phone)
                    time("왕복", record.elapsed)
                        .help("마지막 음성 신호 또는 명령 전송부터 결과 수신까지입니다. 세션 준비 시간은 제외합니다.")
                }
            }
        }
    }
    func time(_ name: String, _ value: Double?, upper: Bool = false) -> some View {
        VStack(alignment: .leading, spacing: 5) {
            Text(name).font(.system(size: 11)).foregroundStyle(Color.secondaryQP)
            Text(upper ? value.map { String(format: "≤ %.0f ms", $0.rounded(.up)) } ?? "–" : ms(value))
                .font(.system(size: 15, weight: .medium, design: .monospaced))
                .lineLimit(1).minimumScaleFactor(0.85)
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct Dashboard: View {
    @ObservedObject var c: Console
    private var examples: [String] {
        c.language == "ko" ? ["시계 찾아줘", "설정 열어줘", "홈 화면"] :
                             ["Find Settings and Clock", "Open Clock", "Go home"]
    }
    private var primaryTitle: String {
        c.mic || c.phase == .stopping ? "중단" : "음성 시작"
    }

    var body: some View {
        HStack(spacing: 0) {
            Sidebar(c: c)
            Rectangle().fill(Color.lineQP).frame(width: 1)
            VStack(alignment: .leading, spacing: 18) {
                HStack(spacing: 7) {
                    Text("음성 제어").font(.system(size: 23, weight: .bold))
                    Spacer()
                    Button("미리보기") { c.preview() }
                        .buttonStyle(Chip(selected: c.scope.preview)).disabled(!c.idleNow)
                    Button { c.inspectMirror() } label: {
                        Label(c.scope.windowID.map { "창 \($0)" } ?? "iPhone 연결", systemImage: "iphone")
                    }.buttonStyle(Chip(selected: !c.scope.preview)).disabled(!c.idleNow)
                }
                VStack(spacing: 12) {
                    HStack {
                        Circle().fill(c.mic ? Color.mintQP : .secondaryQP).frame(width: 7, height: 7)
                        Text(c.status).font(.system(size: 13, weight: .medium))
                        Spacer()
                        Picker("음성 인식", selection: $c.language) {
                            Text("한국어").tag("ko")
                            Text("English").tag("en")
                        }.labelsHidden().fixedSize().controlSize(.small).disabled(!c.idleNow)
                    }
                    Meter(levels: c.meter, active: c.mic).frame(height: 53)
                    HStack {
                        Button { c.toggleVoice() } label: {
                            Label(primaryTitle, systemImage: c.mic ? "stop.fill" : "mic.fill")
                                .frame(minWidth: 98)
                        }.buttonStyle(Chip(filled: true))
                            .disabled(!c.mic && !c.allowsText || c.phase == .stopping)
                        if c.isActive && !c.mic {
                            Button("종료") { c.stop() }.buttonStyle(Chip())
                        }
                        Spacer()
                        Text(c.scope.preview ? "아이폰에 입력하지 않습니다" : c.scope.summary)
                            .font(.system(size: 12)).foregroundStyle(Color.secondaryQP)
                            .lineLimit(2).multilineTextAlignment(.trailing)
                    }
                }.padding(20).background(Color.panelQP, in: RoundedRectangle(cornerRadius: 17))
                HStack(spacing: 10) {
                    Image(systemName: "keyboard").foregroundStyle(Color.secondaryQP)
                    TextField("명령을 직접 입력하세요", text: $c.field)
                        .font(.system(size: 14)).textFieldStyle(.plain)
                        .onSubmit { c.submit(c.field) }.disabled(!c.allowsText)
                    Button { c.submit(c.field) } label: {
                        Image(systemName: "arrow.up.circle.fill").font(.system(size: 25))
                            .foregroundStyle(Color.mintQP)
                    }.buttonStyle(.plain).disabled(!c.allowsText || c.field.isEmpty)
                        .accessibilityLabel("명령 실행")
                }.padding(.horizontal, 14).frame(height: 46)
                    .overlay(RoundedRectangle(cornerRadius: 11).stroke(Color.lineQP))
                if c.scope.preview {
                    HStack(spacing: 8) {
                        ForEach(examples, id: \.self) { text in
                            Button(text) { c.submit(text) }.buttonStyle(Chip()).disabled(!c.allowsText)
                        }
                    }
                }
                Divider()
                if let record = c.history.first {
                    Report(record: record)
                } else {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("실행 결과").font(.system(size: 14, weight: .semibold))
                        Text("명령을 말하거나 입력하면 처리한 내용과 단계별 시간이 여기에 표시됩니다.")
                            .font(.system(size: 13)).foregroundStyle(Color.secondaryQP)
                    }
                }
                Spacer(minLength: 0)
                HStack(alignment: .top, spacing: 7) {
                    Image(systemName: c.warning ? "exclamationmark.triangle" : "info.circle")
                    Text(c.message.isEmpty ? "“멈춰” 또는 Esc로 종료합니다. 약 30초 동안 입력이 없어도 종료됩니다." : c.message)
                        .lineLimit(2).fixedSize(horizontal: false, vertical: true)
                }.font(.system(size: 12)).foregroundStyle(c.warning ? Color.cautionQP : .secondaryQP)
            }.padding(.horizontal, 30).padding(.top, 39).padding(.bottom, 24)
        }.frame(width: 846, height: 596)
            .foregroundStyle(Color.white).background(Color.baseQP)
            .preferredColorScheme(.dark).environment(\.colorScheme, .dark)
            .onExitCommand { c.stop() }
            .sheet(isPresented: $c.settingsVisible) {
                EngineSettings(c: c, initial: c.settingsEngine)
            }
            .sheet(isPresented: Binding(get: { c.connectionVisible }, set: { if !$0 { c.dismissConnection() } })) {
                ConnectionSheet(c: c)
            }
    }
}
