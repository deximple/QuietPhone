# Risks

| Risk | What we do now |
| --- | --- |
| SkyLight layout changes | Fail closed. Doctor only checks that the symbol loads. |
| Samples miss a focus change | Results say sampling is not a guarantee. |
| OCR misses a sensitive control | Sensitive policy does not loosen when OCR is empty. Icon-only buttons can still be missed. Documented. |
| Window title is empty or looks like a model name | Title is not a model. Input still needs session confirm plus an agent-desktop window match. |
| Permission is on the wrong binary | Doctor reports the interpreter that is running. |
| Two agents tap one phone | File lock returns `DEVICE_BUSY`. |
| A post lands and the tool is unsure | `DELIVERY_UNKNOWN`. No automatic replay. `retry_safe: false` is not proof of success. |
| The phone changes between the last OCR and mouse-down | After the last OCR, the window, session, and activity rule are checked with no extra sleep. The gap between that check and the SkyLight mouse-down remains. A mismatch there is unknown delivery, not a second tap. |
| Parallel mode mis-reads the window under the pointer | The live call asks AppKit for the topmost window number. A failed call, a non-integer, or a mirror that is off the current Space refuses the command. A plausible but wrong window number cannot be detected here. |
| Parallel mode is treated as the shipped default | The default remains strict. Parallel is experimental until a real parallel tap is hardware-verified. |
| Approval outlives the window | Window geometry, process launch time, mirror generation, and a 15-minute wall clock all have to match. `session clear` drops a record that those signals cannot see, including a reconnect that keeps the pid, launch time, and window id. |
| agent-desktop JSON shape drifts | Mismatch refuses the tap. |
| Private API is required for the tap | Isolated in `live_mac.py` and `skylight.py`. |

Not a risk we accepted: activating iPhone Mirroring when the background path fails.
