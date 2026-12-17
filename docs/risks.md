# Risks

| Risk | What we do now |
| --- | --- |
| SkyLight layout changes | Fail closed. Doctor only checks that the symbol loads. |
| Samples miss a focus change | Results say sampling is not a guarantee. |
| OCR misses a sensitive control | Sensitive policy does not loosen when OCR is empty. Icon-only buttons can still be missed. Documented. |
| Window title is empty or looks like a model name | Title is not a model. Input still needs session confirm plus an agent-desktop window match. |
| Permission is on the wrong binary | Doctor reports the interpreter that is running. |
| Two agents tap one phone | File lock returns `DEVICE_BUSY`. |
| A post lands and the tool is unsure | `DELIVERY_UNKNOWN` or `retry_safe: false`. No automatic replay. |
| agent-desktop JSON shape drifts | Mismatch refuses the tap. |
| Private API is required for the tap | Isolated in `live_mac.py` and `skylight.py`. |

Not a risk we accepted: activating iPhone Mirroring when the background path fails.
