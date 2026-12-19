# Risks

| Risk | What we do now |
| --- | --- |
| SkyLight layout changes | Fail closed. Doctor only checks that the symbol loads. |
| Samples miss a focus change | The host continues polling during a worker call. A short visit between samples can still be missed. |
| Vision takes too long to initialize or read a frame | Live OCR stops on a shared frame deadline. The offline `doctor --ocr` check gives first-use initialization a larger budget on generated text. |
| OCR misses a sensitive control | Sensitive policy does not loosen when OCR is empty. Icon-only buttons can still be missed. Documented. |
| Window title is empty or looks like a model name | Title is not a model. Input still needs session confirm plus an agent-desktop window match. |
| Permission is on the wrong app | macOS checks the app that runs QuietPhone. Run doctor in the same place as the agent. |
| Two agents tap one phone | File lock returns `DEVICE_BUSY` between QuietPhone processes. Another automation tool does not share that lock. |
| A post lands and the tool is unsure | `DELIVERY_UNKNOWN`. No automatic replay. `retry_safe: false` is not proof of success. |
| The phone changes between the last OCR and mouse-down | After the last OCR, the window, session, and activity rule are checked with no extra sleep. The gap between that check and the SkyLight mouse-down remains. A mismatch there is unknown delivery, not a second tap. |
| Parallel mode mis-reads the window under the pointer | The live call asks AppKit for the topmost window number. Zero, a failed call, a non-integer, or a mirror that is off the current Space refuses the command. `tests/live` compares the call with the window list on a real desktop. A plausible but wrong window number cannot be detected here. |
| A v0.1 script relies on a busy Mac blocking input | v0.2 defaults to parallel. Add `--mode strict` to each `find`, `tap`, `verify`, and `wait` to retain the Mac-wide idle rule. |
| A caption is outside its icon | Pin `--target home-icon`. Require a unique exact label, its four measured edges and nearby grid evidence on both readings. Missing evidence refuses this target. |
| Another grid resembles the Home Screen | Visual classification cannot identify an app. Start from a known screen and pin the expected kind. Use `--target label` on ordinary buttons. A sparse home page can look like a text page in auto mode. |
| An app restores another page | `--expect-any` accepts known alternatives. A new exact label has to appear twice in a row. A mismatch, timeout or interruption after submission never causes another tap. |
| Approval outlives the window | Window geometry, process launch time, and a 15-minute wall clock all have to match. `session clear` drops a record that those signals cannot see, including a reconnect that keeps the pid, launch time, and window id. |
| agent-desktop JSON shape drifts | Mismatch refuses the tap. |
| The mirror app is told it is active during a tap | QuietPhone samples the front process and keyboard owner before, during, and after a press. Mirror focus blocks the press or makes delivery uncertain. The app is told it is inactive again afterwards, unless the person has taken it. |
| Private API is required for the tap | Isolated in `live_mac.py` and `skylight.py`. |

Not a risk we accepted: activating iPhone Mirroring when the background path fails.

## Guided actions

- Wheel routing depends on the exposed window at the instant of posting. A covering window can arrive between the last hit test and the post. A covered list is refused. Unknown delivery stops further motion.
- The phone may restore an app, a search query or an authentication prompt. Use precise source and destination labels. A prompt requires the person. Input cannot be used to dismiss it.
- Display names, colors and app layouts are visual evidence. They cannot authenticate an account. Korean KakaoTalk support is experimental. Check the exact recipient and obtain explicit authorization before sending. Two people may use the same display name. A bubble on the phone cannot prove recipient delivery.
- The room preview starts a real appliance. A layout or OCR error can select the wrong control. Only use the requested room on a known layout. Check the named status afterward and never replay a start.
- The new private API adapters can fail independently of basic tap readiness. `doctor` checks the common input prerequisites. Individual actions check their own runtime prerequisites and geometry.
