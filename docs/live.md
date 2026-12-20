# Live commands on a Mac

[한국어](live.ko.md) · [Measurements and limits](performance-0.13.1.md) · [One-shot voice commands](voice.md)

Run QuietPhone from Applications. No project, terminal session, phone-side installation, cloud account or always-on service is needed for the local planner. The app has a Korean interface and understands a bounded set of Korean or US English commands. It opens in preview with its microphone off.

## Install the companion

Use an Apple silicon Mac running macOS 26 or later. The app needs **the matching 0.13.1 CLI**, which remains responsible for all phone operations. Get the arm64 app ZIP and checksums from [v0.13.1](https://github.com/deximple/QuietPhone/releases/tag/v0.13.1). Verify the download and move the app into Applications. **Settings (⌘,) → QuietPhone** checks the installed version. **앱 전용 CLI 설치** installs the bundled wheel with [uv](https://docs.astral.sh/uv/getting-started/installation/). This may download Python 3.12 and dependencies. It preserves your existing terminal tools. The companion prefers the private installation under `~/Library/Application Support/QuietPhone/CLI/0.13.1`.

For a CLI also available in a terminal, download the separate wheel and run the following commands.

```sh
uv tool install --python 3.12 ./quietphone-0.13.1-py3-none-any.whl
"$HOME/.local/bin/quietphone" --version
```

If you already have a CLI or use a custom tool directory, check the executable before replacing anything. The app looks in `~/.local/bin`, `~/.grok/bin`, `~/.npm-global/bin`, `/opt/homebrew/bin`, `/usr/local/bin` and `/usr/bin` in order. It does not search the current project. Check signing and notarization status in the release notes. If macOS blocks it, build locally from the tagged source with the macOS 26 SDK or later. Keep Gatekeeper enabled.

```sh
# From the v0.13.1 checkout after the normal CLI installation
uv run --locked python scripts/build_mac_app.py --output "$HOME/Applications/QuietPhone.app"
"$HOME/Applications/QuietPhone.app/Contents/MacOS/QuietPhone" --self-test
```

The builder requires a new destination. Supply `--wheel PATH` to embed a matching wheel. A local build without `--identity` uses an ad-hoc signature. `--cli PATH` only selects a CLI for the build check. The app embeds no developer machine path. The test exercises four local previews without a microphone or phone. To uninstall, quit and remove the app. Remove its private CLI folder above if you used the in-app setup. If you installed the CLI as a uv tool, `uv tool uninstall quietphone` removes that copy.

## First minute

1. Choose **QuietPhone** and **미리보기** (preview). Select **English** or **한국어**. Type `Find Clock` and press Return. A preview confirms interpretation only.
2. Click **음성 시작** and allow microphone access. Wait for **듣고 있어요**. Say “Find Clock”, wait for the receipt, then say “Stop”. Only final phrases are eligible. The language must already be installed for on-device dictation. Check with `quietphone voice --check --language en --json` or `--language ko`.
3. For a real read, manually connect iPhone Mirroring on a Home Screen. Keep the pointer off the mirror. Click **iPhone 연결**. The sheet checks the app's own rights. A successful doctor run in Terminal can differ. Allow **Screen & System Audio Recording** for QuietPhone. If [agent-desktop](installation.md) is installed, allow **Accessibility** even for a read. Input requires the helper and both grants. If macOS asks, quit and reopen the app, then click **다시 확인**.
4. Verify the displayed window ID and allow only the actions you want. The default is Home icon lookup. You may allow Clock, Settings and a return from an app just opened. Clicking **이 창 허용** uses QuietPhone's shared window approval for up to 15 minutes. The selected action list belongs to this app. Switching to preview ends this app's selection. The CLI approval has its own lifetime. Moving or resizing the same window requires another explicit confirmation. The app preserves any active approval for a different window.
5. Use a fresh final command after each reply. A busy session discards overlapping commands. **멈춰**, **취소**, **Stop**, Esc, ⌘. or the menu-bar stop control end listening. The optional **전역 단축키** registers Control–Option–Space while the app is open. It starts or stops voice without focusing another app. No mic starts automatically. The worker ends after 32 requests, approximately 30 seconds idle, or a refusal. A microphone session also has a three-minute cap and an eight-second utterance limit.

A readable negative label check returns `ok: true` with `effect: "contradicted"`. You may still request Home, which rechecks the original anchor. Empty, ambiguous or unreliable readings end the session.

A stop interrupts planning and blocks pending input at the next guard. It cannot retract an input already delivered. Inspect an uncertain result directly. There is no automatic replay. A new app build may need a fresh macOS permission grant.

| Goal | English | 한국어 | Execution boundary |
|---|---|---|---|
| Locate up to eight apps | Find Clock and Settings | 시계랑 설정 찾아줘 | One approved Home Screen. Each label has its own result. |
| Open once | Open Clock | 시계 열어줘 | Only the allowed Settings or Clock label, with an exact icon and a verified destination. |
| Check a label | Check Timers | 알람 있어? | Only a fixed destination label after a verified open. No toggle or modification. |
| Return | Go home | 홈 화면 | Requires a verified source and a separately allowed return. |
| End | Stop | 멈춰 | Local even with a selected provider. |

Use the language of the visible labels. A successful destination check verifies an expected label in consecutive frames. App identity, device model and changes to settings remain unverified. There is no general voice-driven sending, typing, authentication or arbitrary app launch.

### When Accessibility appears to be on

The connection panel refreshes missing permissions when you return from System Settings. Window inspection and permission to post input are reported separately. If inspection is enabled and posting is missing, use **입력 권한 요청**. An older locally signed build may still be listed. Check **Finder에서 QuietPhone 보기** for the installed app. If necessary, remove only its outdated Accessibility entry and add the current app. Leave other grants intact.

Live Clock opens require all four bottom tabs in order, with stable positions in two consecutive frames. A page heading can repeat one name. The heading and its matching tab are excluded from the Home anchor. If the effect is uncertain, check the phone directly and do not repeat the input.

## Choose a planner

### Connect a CLI

Open **QuietPhone → 설정…** (⌘,) or use the sidebar gear. Select one installed CLI and click **연결 확인**. The check can contact the provider for account and model metadata. No prompt is submitted. **CLI 로그인** starts that tool’s browser sign-in when needed. If the browser does not open, run the command shown in the appropriate terminal profile. Claude profiles under `~/.claude-instances` can be selected explicitly. QuietPhone does not collect credentials.

Choose **모델** and **추론 강도**, then **연결하고 사용**. After a session ends, either picker is also available in the sidebar. Per-CLI choices are saved locally. Launch always starts with QuietPhone in preview. **연결 해제** forgets the selection without logging out of the CLI. A connection check cannot guarantee access to an individual model or predict billing.

| Planner | Source of choices and flags |
|---|---|
| agy | `agy models` filters known families and exact variants. Gemini Helium with High requests `gemini-helium-high`. |
| [Claude Code](https://code.claude.com/docs/en/model-config) | After a login check, choose a model alias and `--effort`. Account and organization policy determine access and the effective effort. |
| [Codex](https://developers.openai.com/codex/config-reference/) | Visible GPT entries from `codex debug models`, with the listed `model_reasoning_effort` options. |
| [Grok CLI](https://docs.grok.com/build/cli/reference) | `grok models` intersected with supported [reasoning levels](https://docs.grok.com/developers/model-capabilities/text/reasoning). |

`quietphone engines --json` lists installations. `quietphone engines --check agy --json` checks one login and lists supported choices. `quietphone live --engine agy --model gemini-helium --effort low` selects an exact pair. The CLI default omits both flags.

The shortest path is the default **QuietPhone** grammar on the Mac. Explicitly selecting **agy**, **Claude Code**, **Codex** or **Grok CLI** uses that installed, signed-in CLI as a second interpreter. A supported phrase and fixed label names can reach the provider, including in preview. Account quotas, billing, logs and retention follow that CLI. The wrapper uses a separate temporary directory. It supplies no phone pixels, microphone audio, window metadata, personal messages, free-form shell instructions or OCR transcript. Other CLIs may load their own account configuration.

Only a complete locally supported phrase in scope is eligible. The response must agree on the action and exact ordered targets. A mismatch, tool step in the agy stream, failed login, timeout or missing executable stops the session. A repeated intent can reuse its interpretation in this session. All screen, window and posting checks still run. A CLI cannot grant phone permissions. For agy, one [streaming conversation](https://antigravity.google/docs/cli/headless/) serves the session. Choose a listed Gemini or Claude variant or the CLI default. The installed account determines availability.

## Line protocol

```sh
printf '%s\n' 'Find Clock' 'Open Clock' 'Go home' 'Stop' | quietphone live
```

The default previews locally. For a trusted interactive terminal, run `quietphone live --events --execute --window-id ID --allow-open Clock --allow-home` after checking the approved window. Replace `ID` with its number. Repeat `--allow-open` for each explicitly approved label. Omit both action flags for reads. The default mode is parallel. Use `--mode strict` to yield to all Mac activity.

`--events` adds an initial ready JSON line. It confirms worker setup, never phone readiness. Send one final UTF-8 phrase of up to 256 bytes followed by LF. Wait for the complete JSON result before sending another. Execution rejects a buffer containing a second request. Never pipe recordings, tentative transcripts or untrusted content to an executing worker. `voice --stream` and audio files remain preview-only.

CLI users can select `--engine agy --model gemini-helium-low`, `--engine claude`, `--engine codex` or `--engine grok`. Only a chosen external planner may use a provider. Measure `data.voice_ms.plan` separately from `device`. The latter includes `window_check`. `data.window_checks` counts confirmation attempts. A reused interpretation has `plan_reused: true` and no new token rate. The app shows time after the last detected voice signal plus the command round trip. Startup, speech duration and idle time are excluded.

### Reading a verified open

The optional `data.voice_ms.tap_up` and `first_frame` fields are milliseconds from the worker receiving the final phrase. They mark completion of the host's up event and the first full capture in the pair that verified the destination. Neither establishes when the phone displayed its first changed pixel. Missing, out-of-order and unverified times are omitted.

The Mac app starts at the last above-threshold audio buffer, or at dispatch for typed input. It includes speech finalization for voice. **탭 전송** and **첫 화면** include the unallocated app-to-worker round trip, so the app marks both upper bounds with **≤**. **확인 완료** ends when the app receives the verified result. The values are cumulative. Warm-up and speech duration are excluded.
