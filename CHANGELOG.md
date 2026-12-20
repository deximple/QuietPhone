# Changelog

## [0.13.1] - 2026-12-21

- Verify a live Clock open using two complete, stable rows of bottom tabs. A repeated page heading cannot become the anchor for Home. Other duplicate targets still stop the action.
- Capture fresh live frames in memory. Overlap up to 75 ms of sampled conflict checks with recognition in parallel mode. Keep the last wait, both pre-press checks and independent destination readings.
- Show tap submission and the first confirmed frame separately from receipt time. Refresh the permission panel after returning from System Settings and distinguish window access from event posting.
- Publish [generated fixtures and timings](docs/performance-0.13.1.md) with missed readings retained. The comparison covers screen reading only.

## [0.13.0] - 2026-12-21

- Add an optional [Mac companion](docs/live.md) for bounded Korean and English speech sessions, typed commands, explicit window scopes and an opt-in global shortcut. Diagnose Mac app permissions separately from the terminal.
- Add `live` for final phrases. Default to local preview. Choose agy with a Gemini model, Claude Code, Codex or Grok CLI explicitly. Validate every plan against the local grammar and keep phone output out of provider prompts.
- Bundle the matching CLI wheel in the Mac ZIP. Settings can prepare a private CLI, check a selected login and choose model and reasoning effort per provider. Add `engines --check`, `live --model` and `--effort`.
- Narrow window checks by validated app name and window ID. Use one fresh helper check for a live open, two fresh pre-press frames and two destination readings. Report helper time and call count. [Fixture and speech results](docs/performance-0.13.md).

## [0.12.0] - 2026-12-21

- Pass a Unicode line to the existing keyboard without switching languages, changing the Mac input source or using the clipboard. Preserve combining marks, right-to-left scripts and joined emoji.
- Add `text --check-stdin` for a local check and [`text --draft-stdin`](docs/guided-actions.md#draft-text) for one already focused empty field. Read once before input and once afterward. Never submit, clear or retry.
- Add `chat --draft-stdin`. The separate, explicitly requested `--send-stdin` path keeps the recipient and final draft checks. Search terms and display names now accept script-specific marks.

## [0.11.0] - 2026-12-20

- Check a returning Home appearance against at most two recent full readings. Inspect every pixel and resolve geometry on the current screen. `data.timing.alternate_ocr` identifies a crop against the older reading. No input uses this path.
- Receive the image in one bounded worker buffer, reuse a single parent image and prepare icon pixels while Vision runs. The same deadline covers the crop and any full fallback.
- Run `doctor --ocr --home --json` for a generated bilingual sample and a full portrait. Check `slow_start`, the two Home times and `failed_pass` on a failure. Live reads keep their eight-second limit.
- In preview, an uncertain Korean find can recover leading labels when the second reading preserves the complete original suffix. Neither a correction nor an audio file can authorize execution.
- Add a [three-condition comparison](docs/performance-0.11.md) and [58 generated speech checks](docs/performance-0.11.md#speech). The first real Home read timed out. No paired device result or live microphone time is available for 0.11.

## [0.10.0] - 2026-12-20

- Preview up to 32 final Korean or English phrases with [`voice --stream`](docs/voice.md). Read the JSON result for each before sending another. The stream cannot execute. Text previews skip loading the phone and speech backends.
- End a stale Home or fixture request before window confirmation. On a parallel conflict, interrupt only this observer's interactive snapshot and still end its session. Every approved request checks the window and permissions again.
- Split Home preflight time into four numeric stages. Report the length of recorded input, trailing quiet and time from the last above-threshold microphone buffer to the completed helper result.
- Reduce work in the Home tile index and reject impossible icon edges early. Keep the original tile fingerprints and all measurements for successful edges.
- Update all five README editions and publish [grouped comparisons](docs/performance-0.10.md), the [Korean report](docs/performance-0.10.ko.md) and [0.11 priorities](docs/performance-next.md).

## [0.9.0] - 2026-12-20

- Learn what a Korean or English [voice command](docs/voice.md) would do. The default preview accepts one text phrase, a local WAV, or an explicitly requested microphone utterance. Execution requires a separate option. Only a pinned Settings or Clock command can post an event.
- Add `observe --home` for exact groups of app icons and `benchmark --home` for approved read-only measurements. Verify the current window and capture again on every request. Report flags and timings, keeping screen text private. Recheck small changes locally and use full OCR if the target may have changed.
- Report the stage of a Vision timeout. Keep the existing single deadline across crops, full reads and fallback. Leave the tap verification path independent.
- Publish the [paired measurements](docs/performance-0.9.md), [Korean report](docs/performance-0.9.ko.md) and [0.10 plan](docs/performance-plan-0.10.md). The final candidate won six of twelve rounds against eight separate OCR calls. A general speed advantage remains unverified.

## [0.8.0] - 2026-12-20

- Run `benchmark --synthetic` without a phone. Check the actual icon center and a list target in alternating generated pictures. The separate `benchmark --fixture-run` requires approval and checks the untouched synthetic page on every read. Neither command posts events. Interrupting a measurement preserves completed samples and exits with status 130.
- On arm64, start ordinary text recognition with two public Vision classes. Other architectures keep the full wrapper. Load additional metadata for detail or chat reads. Use a bilingual warmup only while awaiting a request.
- Count time spent recognizing a positive result toward the next independent confirmation. Preserve the backoff after misses, the input guards, two fresh readings and the no-replay rule.
- Publish [paired results](docs/performance-0.8.md) and [the next experiments](docs/performance-next.md). The device matrix is still open.

## [0.7.0] - 2026-12-20

- Prepare Apple Vision in a private local process alongside the window check. A helper-free read can load frameworks while the host starts. Every screen still needs its own permission, window, Space and focus checks.
- Remove the private PNG before recognition. Bound the worker exchange to eight seconds for a full frame and its crops together. An earlier wait or verification deadline limits the remaining time. In parallel mode a mirror conflict interrupts the exchange. An unverified effect never repeats an input.
- Add `doctor --ocr` for a timed, generated Korean and English sample. Successful native `find` and `verify` responses now separate capture and recognition in `data.timing_ms`.
- [First answers and reader comparison](docs/performance-0.7.md) include the cost of starting a process without the window helper. [Next experiments](docs/performance-next.md) cover the remaining device work.

## [0.6.0] - 2026-12-20

- [Read several screens](docs/observe.md) with one local `observe --json` process. The five read-only request forms use fresh host checks, helper snapshots and screen captures. Each response releases the device lock before the next request.
- A changed window, restarted process, lost helper verification or refused request ends the stream. The mode is fixed at launch. Input commands and approval changes are unavailable over this pipe.
- Recover an isolated missing Korean caption from the same image when neighboring labels form a regular layout. A match marked `detail_only` cannot authorize input.
- [Performance and limitations](docs/performance-0.6.md) cover fresh processes, the four-read workload, a separate mixed-script set, and a direct reader comparison.

## [0.5.0] - 2026-12-20

- New read-only `wait --any` and `wait --all` check 2–20 exact labels on one screen. Success returns only matching requested names. A duplicate destination also stops app-open verification, even if another expected label is unique.
- Each readiness pass visits each permission once. Window discovery filters the full list by owner before importing records. Current-Space checks use fresh IDs. Both input readiness passes remain in place.
- Text-only waits and verification skip icon measurement. Native wait results report cumulative preflight, capture and recognition durations. Post-action verification reports its capture and recognition totals.
- See the [host and reader measurements](docs/performance-0.5.md) and [0.6 plan](https://github.com/deximple/QuietPhone/blob/v0.5.0/docs/performance-next.md). No live phone input was used in these benchmarks.

## [0.4.0] - 2026-12-20

- A pending wait or post-action check can skip a repeated Vision pass when a fresh private capture has the same full-file digest, window and command as its last miss. Candidates clear this state, so both positive confirmations and all pre-input checks still get independent readings.
- `wait` accounts for work already done in each polling interval and rejects late matches. It reports `readings`, `ocr_reused` and `elapsed_ms` on success and timeout. Tap verification and verified guided steps also report reuse counts.
- General label reads use Vision language detection where available. Guided search and chat keep their fixed Korean and English order. The Dock recognizer skips connected components when the required green pixels are absent.
- See the [synthetic reader measurements](docs/performance.md) and [next performance milestones](docs/performance-next.md). These measurements exclude device interaction.

## [0.3.1] - 2026-12-19

- With `search --app NAME --expect-any ...`, a Spotlight result can load its title before its icon. QuietPhone now waits for the measured icon within the original time limit. It never retypes the app name or presses a caption.
- A new label cannot confirm an app launch while the Home Screen, App Library, Spotlight suggestions, top hit or previous query is still visible. Authentication stops the command even if a requested label appears. A v0.3.0 skill copy can be updated in place.

## [0.3.0] - 2026-12-19

- [Guided actions](docs/guided-actions.md) can identify a named app in iPhone Spotlight and check the result, or search Messages and scroll over overlapping visible rows. Personal searches never submit Return. Snippets require explicit opt-in. Preview direction and total coverage remain unverified.
- Experimental Korean controls can check a selected room before pressing its play button or follow an explicitly requested KakaoTalk friend and private message. Generic keyboard, clipboard, gesture, unlocking and screenshot commands remain unavailable.
- A locked command reuses a trace-free agent-desktop session and requests a fresh snapshot per action. Consecutive guided steps can share verification readings. Authentication keypads yield to the person.

- On a supported four-column Home Screen, `tap --text` can resolve the labeled icon from the same frame as its caption. The default `auto` still uses text centers on ordinary buttons. Use `--target home-icon` or `--target label` to reject a different kind. No coordinate input was added.
- `--expect` verifies all requested new exact labels on two consecutive readings after one tap. `--expect-any` accepts a stable alternative when an app restores a previous screen. The lock, session, and activity policy continue through verification. A timeout never replays a tap.
- `find --exact` can search several labels in one reading. `verify --exact` and `wait --exact` distinguish counts such as `taps 1` and `taps 10`. Timing information is local to the result.
- `status --check` tests the input preflight without taking a phone screenshot. Window checks report a limited reason code. `session confirm --window-id ID` pins approval to the accepted window. `quietphone skill` prints the installed guide.
- A [single real-device trial](docs/verification.md#home-screen-trial) reached a different Settings page than expected. The initial check timed out. A separate exact reading found a label on the restored page. The alternative matcher was added afterwards and exercised on synthetic screens.

## [0.2.2] - 2026-12-19

- In strict mode, a simultaneous focus or pointer change could mask loss of the current Space during the last check after a tap. Uncertain visibility or ownership now takes precedence and reports `delivery: unknown`. The tap is never repeated.

## [0.2.1] - 2026-12-19

- Fixed a gap in `--mode strict` that allowed a mirror on another macOS Space. Both modes now require the mirror to be on the current Space for reads and taps, including checks after OCR and during delivery.
- Both modes recheck the approved target at the end of a tap. A lost or uncertain target at that point returns unknown delivery. The tap is never repeated.

## [0.2.0] - 2026-12-19

### Parallel by default

- `find`, `tap`, `verify`, and `wait` now run while you work in other Mac apps. To retain the previous Mac-wide idle check, add `--mode strict` to each command. The Python entry points and opt-in hardware test use the same default.
- Parallel commands report recent input and observed focus or pointer changes in `focus.human_activity_observed`. A missing idle reading alone cannot interrupt them. The mirror must stay on the current Space, outside the pointer and without foreground or keyboard focus. Unknown focus or pointer ownership stops the command.
- QuietPhone checks the mirror again after window confirmation and OCR, watches between wait polls, and samples through preparation, hold, and settling. A conflict before the press cancels it. A conflict during the press finishes the pair once and reports unknown delivery.
- `doctor` includes pointer hit testing in observation readiness. Strict reads check for activity around blocking calls. The updated agent skill can replace a marked v0.1 copy when explicitly installed.

### Limits

- A tap still targets the center of one whole text label. A Home Screen label can sit outside an app icon’s touch area. Verify a new label on the phone. Never repeat a tap if `retry_safe` is false or delivery is unknown.
- Automated tests simulate the phone. The [real iPhone records](docs/verification.md) predate this release.

## [0.1.0] - 2026-12-18

First public alpha.

### What is in it

- `find`, `verify`, and `wait` read one iPhone Mirroring window with on-device OCR and return only matching labels.
- `tap --text` presses one label whose whole text matches, in the background. It does not bring the window forward, move the pointer, type, or use the clipboard.
- `strict` mode, the default, waits until the Mac is idle. `parallel` mode, experimental, keeps working while you use other apps.
- Both modes refuse when the mirror has the foreground or the keyboard, when the pointer is on the phone window, or when that cannot be determined.
- `session confirm` approves one window for 15 minutes. A tap also needs agent-desktop to confirm that window.
- `doctor` separates observation, input, and device verification, and checks that the pointer hit test works.
- Every command returns the same JSON keys. A tap is `submitted`, its effect is checked separately, and unknown delivery is never sent again.
- Sensitive, paused, and disconnected screens are refused without echoing their text.
- A synthetic test page, an opt-in hardware test, and opt-in read-only checks of the macOS adapters.
- A portable agent skill with a dry-run installer.

### Found on a real iPhone and fixed before release

- The pointer hit test answered 0 for every point, so parallel mode did not notice a pointer on the phone window. It needed a shared application, and 0 is now treated as unknown.
- `tap` pressed a longer label that contained the text, such as "Don't Allow" for "Allow".
- Only the first press after a real activation of the mirror reached the phone. A tap now tells the mirror app it is active, presses, and tells it it is inactive again.
- Safari on the phone did not run scripts in a `data:` page, so the prepared test page counts taps with CSS.

### Known limits

- One gesture. No typing, scrolling, or icon-only buttons.
- Only synthetic test pages in Safari have been tapped on a real phone. Real apps have not.
- Tested on one Mac, one macOS version, and one iPhone.
- The tap depends on a private macOS interface.
