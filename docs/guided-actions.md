# Guided actions

QuietPhone can read a named control, verify the result of a tap, or carry out a short sequence on a supported screen. Each command holds the device lock. Keep working in another Mac app on the same Space with the pointer away from the mirror. Use the iPhone only for actions the person requested.

## Check readiness

```bash
quietphone doctor --json
quietphone status --json
quietphone session status --json
```

Check `data.input_ready`, `data.window_identity` and `data.valid`. If the person has accepted this exact mirror, confirm the numeric ID shown by status with `quietphone session confirm --window-id ID --json`. Clear stale approval first. A session lasts at most 15 minutes. Recheck its status before input. Never automate authentication. If the app is locked, let the person authenticate and move to another Mac app. Then inspect the resulting screen.

The following examples are independent. Run only the action needed for the current screen. A submitted step with an uncertain effect must never be replayed.

## Draft text

QuietPhone accepts completed Unicode text. It does not query the iPhone locale, select a keyboard, translate, transliterate, or change the Mac input source. The iPhone keeps its own keyboard and correction settings. Typing `rksk` supplies those literal letters. Supply `가나` if you want those syllables. Language support for screen recognition and voice commands is separate.

For a local check, send a single non-sensitive line through standard input. This works without a phone, language pack or OCR. Output reports the length after NFC normalization and omits the text.

```sh
printf '%s\n' 'Bonjour · 오늘 · नमस्ते · 👩🏽‍💻' | quietphone text --check-stdin --json
```

For an explicitly requested draft, use `quietphone text --draft-stdin --json` with one private JSON object. Supply exactly three strings, `title`, `placeholder` and `text`. The following sample describes the input format.

```json
{"title":"Journal","placeholder":"Memo","text":"明日また会いましょう"}
```

- Use a trusted, non-sensitive editor that does not submit on entry. The upper title and empty placeholder must each be unique. A single, isolated line in the middle of the screen needs a visible blue insertion caret at the start. A blinking, hidden or differently styled caret may be refused. Do not use this path for credentials, payments, search, chat or controls that act on typing. The screen alone cannot establish the app's identity.
- The command checks the approved window and focus. It reads the field once, delivers a single key-down/up pair, then checks the same title, row and exact text in one fresh image. If a result is uncertain, inspect it manually. The text may already be in the field. No automatic clearing, retry, Return key or send follows.
- The limit is 64 UTF-16 units after NFC normalization. Use one line, single spaces, and letters or supported symbols. Combined emoji can use several units. Line breaks, direction overrides, invisible separators and sensitive patterns are refused. Ordinary right-to-left letters and word-shaping joiners are supported.
- Vision uses automatic language detection for this field on supported Macs. Recognition may fail for some scripts, emoji, line wraps, or automatic corrections. Input support does not imply a verified readback for every iPhone keyboard. The initial release was checked with simulated screens and local event construction. No real device draft was posted in this trial.

## Identify the screen

```bash
quietphone search --inspect --json
```

This uses the approved session and returns structural information about the Home Screen, Spotlight or Messages. It never types or scrolls. An unrecognized layout is `unverified`. A blocked authentication keypad can be reported as `data.blocked_context` without echoing its text.

## Switch apps

From a verified Home Screen or empty iPhone Spotlight, look up a single app. Use the localized name visible on the iPhone.

```bash
quietphone search --app Messages --expect-any "Edit" "Filters" --json
```

With `--expect-any`, QuietPhone waits for the measured top app icon even if its title appears first. After one press, the destination label must appear on two consecutive readings with the Spotlight query and suggestions gone. A Home Screen or App Library cannot confirm the launch. Omit the expectation to stop at the search results. The app's name must be 2–16 UTF-16 units and contain letters and their combining marks. An app can restore an unexpected page. A timeout does not permit another tap.

- To start directly from another app, include `--from-label "Known source label"`. This requires one exact, visible label on two readings before the fixed Spotlight shortcut.
- If Spotlight may retain the previous app name, include `--replace-app PreviousApp`. The tool can clear only the named previous query, with its top app icon and the small circular clear control measured. The empty Spotlight field must appear before the new name is entered.
- To inspect an existing result, use `search --app-result Messages`. To open it after a lookup that stopped before pressing, use `search --open-app Messages --expect-any "Edit" "Filters"`. Expectation labels must be absent from the results before opening.
- `search --home-from LABEL` requires the visible source label and checks for Home after a fixed Home shortcut. `--next-apps` and `--apps` use a measured gap on a supported Home page. `--apps` stops at a Messages icon or App Library, after ten page changes at most. `--spotlight` uses the measured Home search control. `--locate-messages` looks for the localized Messages app in empty Spotlight.

App names entered into iPhone Spotlight can be recorded or processed by iOS. Never enter a private message query there.

## Search Messages

Start in the verified Messages list, its empty search field or a supported Home Screen with a measured Messages icon.

```bash
quietphone search --text "Meeting" --pages 2 --json
```

The command opens Messages or focuses its search field if needed, enters the phrase once and looks for the same query in the search field. It does not press Return, open a conversation or send a message. A phrase must be 2–16 UTF-16 units of letters with their marks, decimal digits and single spaces. Some control labels and sensitive phrases are rejected.

Use `--open-messages` or `--focus` to perform just one of those navigation steps. To check an existing search without retyping, use the following form.

```bash
quietphone search --results "Meeting" --json
```

- `--pages` defaults to zero and is capped at 50. A nonzero value can expand a verified Messages section first. `--show-all "Meeting"` explicitly requests that expansion.
- Each scroll needs an exposed portion of the list. QuietPhone checks the window under the chosen list point before each wheel record. Keep that portion unobscured and the pointer elsewhere. The tool will not raise the window or move the pointer.
- An overlapping row must move upward under the same query. A stationary list, lost section or changed query stops the command. No movement does not prove the end of the list.
- Results contain counts by default. Add `--snippets` only when the person requested the matching text and the output destination is private. OCR can truncate, split or merge rows. Matching lines are candidates. Neither inbound direction nor complete history coverage can be established from the list.

## Korean KakaoTalk preview

Use `chat --inspect --to NAME` to identify controls without input. `chat --locate --to NAME` searches for a friend, stopping before a profile or chat is opened. Only a unique exact name under a recognized friend heading is a candidate. Display names are not stable account identifiers. Resolve any known ambiguity with the person.

`chat --draft-stdin` uses a private object with `to` and `text`, checks the named private conversation and stops after a single draft readback. It accepts up to 64 UTF-16 units. It cannot be combined with `--return-to-list`. A draft can persist in the app. A later send command refuses an existing draft.

`chat --send-stdin` is a live action. It requires an explicit request specifying the recipient and exact text. Supply one JSON object through private standard input, with exactly the string fields `to` and `text`. Keep it out of arguments, files, shell history and logs. Do not use genuine messages as smoke tests. Names accept Unicode letters and their marks. The send path accepts short Unicode text with punctuation and symbols. Names and messages to send are limited to 16 UTF-16 units each. The control layout remains specific to Korean KakaoTalk. Sensitive strings, controls, extra fields and duplicate keys are rejected.

The supported path checks the exact friend, a profile with a private chat button, a matching chat title and an empty focused composer. A send requires an exact draft readback and a measured arrow. The command checks for a new outgoing bubble and empty composer afterward. It refuses to start from an arbitrary open room or an existing draft. `--return-to-list` requests a checked return after the bubble appears. Read `data.outgoing_verified` even if subsequent navigation failed. A bubble does not prove network delivery or that the recipient read the message.

## Korean room selection preview

For a supported cleaning map in room mode, check the exact room and a second known control with `find ROOM CONTROL --exact --panel`. The panel reports selection evidence only for the requested labels. Inspect `data.panel.selected_rooms`. Starting a cleaner is a physical action and requires an explicit request for that exact room.

`tap --text ROOM --target room-start` also requires `--expect` or `--expect-any`. Choose a new room-specific status. QuietPhone checks the active room tab, one numbered selection, the matching room label, a highlight, and the play symbol inside its ring twice. It presses the measured play button once. A timeout calls for a read-only status check. Never start a second cycle to test whether the first one worked.

## Interpret a partial result

`data.steps` lists verified actions. `data.unverified_action` identifies a submission that lacked confirmation. `data.last_verified_screen` describes an earlier observation and can already be stale. An input command can return an error after completing some steps. Check `delivery`, `effect`, `retry_safe`, `data.reason` and the focus report. A refusal, lock, timeout or unknown delivery never authorizes switching input paths.

See [verification](verification.md) for what ran against real hardware and [risks](risks.md) for the limitations of visual checks.
