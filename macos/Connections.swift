import Foundation

struct ModelChoice: Codable, Equatable, Identifiable, Sendable {
    let id: String
    let title: String
    let efforts: [String]
}

struct PlannerConnection: Codable, Equatable, Sendable {
    let engine: Engine
    let profile: String
    let version: String
    var choices: [ModelChoice]
    var model = ""
    var effort = ""

    var levels: [String] { choices.first { $0.id == model }?.efforts ?? [] }
    var variant: String? {
        if model.isEmpty { return nil }
        return engine == .agy ? "\(model)-\(effort)" : model
    }

    var valid: Bool {
        guard engine != .quietphone, !choices.isEmpty,
              profile.isEmpty || engine == .claude && Engine.profileURL(profile) != nil else { return false }
        if model.isEmpty { return effort.isEmpty }
        return choices.contains { $0.id == model } &&
            (levels.contains(effort) || (engine != .agy && effort.isEmpty))
    }

    mutating func selectModel(_ id: String) {
        model = id
        effort = levels.contains("low") ? "low" : (levels.first ?? "")
    }

    static func checked(_ receipt: Receipt, engine: Engine, profile: String,
                        prior: PlannerConnection?) throws -> PlannerConnection {
        let data = receipt.data
        guard receipt.command == "engines", data.version == requiredVersion,
              data.engine == engine.rawValue else { throw LinkFailure.version }
        guard receipt.ok, data.connection == "ready", let version = data.cli_version,
              let choices = data.choices, !choices.isEmpty, choices.count <= 32,
              Set(choices.map(\.id)).count == choices.count else { throw LinkFailure.account }
        var item = PlannerConnection(engine: engine, profile: profile, version: version, choices: choices)
        if let prior, prior.engine == engine && prior.profile == profile {
            item.model = prior.model
            item.effort = prior.effort
            if item.valid { return item }
        }
        item.selectModel(choices[0].id)
        guard item.valid else { throw LinkFailure.account }
        return item
    }

    static func load(_ preferences: UserDefaults?) -> [Engine: PlannerConnection] {
        var saved: [Engine: PlannerConnection] = [:]
        for engine in Engine.providers {
            guard let bytes = preferences?.data(forKey: engine.preferenceKey),
                  let item = try? JSONDecoder().decode(PlannerConnection.self, from: bytes),
                  item.engine == engine, item.valid else { continue }
            saved[engine] = item
        }
        return saved
    }
}

extension Engine {
    static var providers: [Engine] { allCases.filter { $0 != .quietphone } }
    var preferenceKey: String { "provider.v1.\(rawValue)" }

    private static var profilesRoot: URL { homeDirectory.appendingPathComponent(".claude-instances") }
    static func profileURL(_ name: String) -> URL? {
        guard name.range(of: #"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}\z"#, options: .regularExpression) != nil
            else { return nil }
        let url = profilesRoot.appendingPathComponent(name, isDirectory: true)
        guard let attrs = try? url.resourceValues(forKeys: [.isDirectoryKey, .isSymbolicLinkKey]),
              attrs.isDirectory == true, attrs.isSymbolicLink == false,
              url.resolvingSymlinksInPath().deletingLastPathComponent().path == profilesRoot.resolvingSymlinksInPath().path
            else { return nil }
        return url
    }
    // Only directory names, only for the selected Claude tab. The CLI owns its credentials.
    static var profiles: [String] {
        let names = try? FileManager.default.contentsOfDirectory(atPath: profilesRoot.path)
        return (names ?? []).filter { profileURL($0) != nil }.sorted()
    }

    static func environment(profile: String) throws -> [String: String] {
        var env = ProcessInfo.processInfo.environment
        env["PATH"] = (toolRoots.map(\.path) + ["/bin", "/usr/sbin", "/sbin"]).joined(separator: ":")
        env["PYTHONUTF8"] = "1"
        if !profile.isEmpty {
            guard let dir = profileURL(profile) else { throw LinkFailure.account }
            env["CLAUDE_CONFIG_DIR"] = dir.path
        }
        return env
    }

    var loginArguments: [String] {
        switch self {
        case .agy: ["login"]
        case .claude: ["auth", "login"]
        case .codex: ["login"]
        case .grok: ["--no-auto-update", "login", "--oauth"]
        case .quietphone: []
        }
    }
    var loginHint: String { ([rawValue] + loginArguments).joined(separator: " ") }
}

@MainActor
extension Console {
    func select(_ selected: Engine) {
        guard idleNow, !connectionVisible, !settingsVisible else { return }
        if selected != .quietphone && (connections[selected] == nil || selected.path == nil) {
            openSettings(selected)
            return
        }
        engine = selected
        field = ""
        warning = false
        message = ""
        history.removeAll()
    }

    func openSettings(_ proposed: Engine? = nil) {
        guard idleNow, !settingsVisible, !connectionVisible else { return }
        settingsEngine = Engine.quietphone.path == nil ? .quietphone : (proposed ?? engine)
        settingsVisible = true
    }

    func saveConnection(_ item: PlannerConnection) {
        guard idleNow, !connectionVisible, item.valid, let data = try? JSONEncoder().encode(item)
            else { return }
        preferences?.set(data, forKey: item.engine.preferenceKey)
        connections[item.engine] = item
        settingsVisible = false
        engine = item.engine
        warning = false
        field = ""
        message = ""
        history.removeAll()
    }

    func disconnect(_ target: Engine) {
        guard idleNow else { return }
        preferences?.removeObject(forKey: target.preferenceKey)
        connections[target] = nil
        if engine == target {
            engine = .quietphone
            field = ""
            history.removeAll()
            warning = false
            message = ""
        }
    }
}
