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
| The phone changes between the last OCR and mouse-down | The fixture is re-read after the focus wait, immediately before the post. The gap that remains cannot be closed from this process. A mismatch there is unknown delivery, not a second tap. |
| Approval outlives the window | Window geometry, process launch time, mirror generation, and a 15-minute wall clock all have to match. `session clear` drops a record that those signals cannot see, including a reconnect that keeps the pid, launch time, and window id. |
| agent-desktop JSON shape drifts | Mismatch refuses the tap. |
| Private API is required for the tap | Isolated in `live_mac.py` and `skylight.py`. |

Not a risk we accepted: activating iPhone Mirroring when the background path fails.
