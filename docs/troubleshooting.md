# Troubleshooting

Since v0.2.0, `parallel` is the default for `find`, `tap`, `verify`, and `wait`. An agent can continue if `focus.human_activity_observed` is true and the only activity is in other apps. To yield to all activity, set `--mode strict` on each command. Do not switch modes to bypass a refusal.

Use `quietphone status --check --json` to test the tap preflight without taking a screenshot or approving a window. `input_ready` covers host dependencies. `tap_ready` additionally requires a current approval, a positive window check, and the activity checks. It makes no claim about the phone screen or a particular label.

Use `find "Settings" "Bluetooth" "About" --exact` to check multiple known labels in one reading. For a labeled Home Screen app, require `target: home-icon` and pin `--target home-icon`. A destination can be a restored page. Use `--expect-any` with known alternatives only. Check the matched label before deciding where you landed.

Never repeat a tap with `retry_safe: false` or `delivery: unknown`. If a read-only check is appropriate, use `verify --exact` or `wait --exact`. A timeout does not prove the tap failed. Check `data.timing_ms` to distinguish preflight, target detection, submission, and result-check time.

### Slow first read

Run `quietphone doctor --ocr --json` from the same installation. The opt-in check shows `data.ocr.ready` and `timing_ms.first`, `repeat` and `fixed` under `data.ocr`. It times the first worker call and two more calls on generated Korean and English text. The last uses the fixed languages used for guided actions. This diagnostic needs no connected mirror. The standard host readiness fields can still be false. A first-use model build can take much longer than the following reads, so the diagnostic allows 90 seconds in total for recognition.

For successful live `find` and `verify` calls, compare `data.timing_ms.preflight`, `capture` and `recognition`. The last two are inside `target`. An ordinary frame and all its crops share at most eight seconds of worker time. A smaller remaining wait or effect budget takes precedence. The screen capture utility and window checks have separate limits. If an earlier input was submitted, inspect its receipt before considering any further action.

If the wait budget runs out during OCR, `wait` returns `TARGET_NOT_FOUND` with the reading count and cumulative timings. A submitted tap keeps its receipt with `EFFECT_UNVERIFIED` and the reason `timeout`. If the worker hits its own limit first, a read-only command reports `HOST_FAILURE` with `data.error` set to `VisionTimeout`.

| JSON `code` | What to do |
| --- | --- |
| `MIRROR_NOT_RUNNING` | Open iPhone Mirroring yourself. |
| `MIRROR_NOT_CONNECTED` | Connect the phone yourself. Do not dismiss the system screen with this tool. |
| `WINDOW_AMBIGUOUS` | Leave one portrait mirror window. |
| `PERMISSION_REQUIRED` | Grant Screen Recording and Accessibility to the app that runs QuietPhone. See `permissions.md`. |
| `HUMAN_ACTIVE` | Move the pointer off the mirror. In strict mode, also pause keyboard and pointer use. |
| `FOCUS_CHANGED` / `POINTER_CHANGED` | The mirror took focus, or strict mode detected a change. Check `delivery` and inspect the phone before any new action. |
| `HOST_FAILURE` | Read `delivery` first. For `data.error: VisionTimeout`, run the offline check above. For other host failures run `doctor`. Do not replay a submitted or uncertain event. |
| `ACTIVITY_UNKNOWN` | Check that the mirror is on the current Space, another app has focus, and the pointer is over a known window. Run `doctor` to check `pointer_hit_test`. |
| `TARGET_CHANGED` | The target changed between checks. Inspect the current window with `status` and the approval with `session status`. |
| `TARGET_UNVERIFIED` | The icon geometry or required target kind could not be confirmed. Do not fall back to the label, an offset, or a desktop click. |
| `EXPECTATION_PRESENT` | An expected label was visible before input. No tap was sent. Check whether you are already at the destination. |
| `EFFECT_UNVERIFIED` | Read `delivery` first. After a submitted tap, check `data.verification.reason` for the timeout, conflict, or other failure. Do not resubmit. |
| `TARGET_AMBIGUOUS` | Use a label that appears once. |
| `TARGET_NOT_FOUND` | The label was missing or sat in the window chrome. `tap` needs the whole label, so copy it from `find`. |
| `SENSITIVE_SCREEN` | Leave that screen yourself. |
| `DEVICE_IDENTITY_UNVERIFIED` | Read the message. Check `data.window_check` and `session status`. An `interactive_controls` result can indicate a prompt the person must handle. A window or app mismatch requires checking the intended mirror. Session approval cannot override that refusal. Otherwise run `session status`. Confirm only a window you accept. A moved window, a restarted mirror process, an expired approval, or a changed mirror generation drops the old approval. A title is not a model. |
| `DEVICE_BUSY` | Another QuietPhone process holds the lock. |
| `DELIVERY_UNKNOWN` | Check the screen with `verify` or `wait`. Do not resend the tap. |
| `UNSUPPORTED_ACTION` | That gesture is unavailable. There is no fallback. |
| `UNSUPPORTED_OS` | This build only drives a Mac. |

`doctor` exits 0 when the report prints. Read `observation_ready`, `input_ready`, and `device_verified`. `ready` matches `input_ready`. `--strict` exits 3 when input dependencies are missing.

## Guided actions

- If `data.blocked_context` is `authentication-keypad`, the person must authenticate and return to another Mac app. Recheck the session and inspect the screen. Never ask for the passcode.
- If Spotlight has the previous app name, inspect that result. For a **new** requested app, `--replace-app` accepts a known previous app name only. It requires the measured clear button and an empty field afterward.
- A Messages scroll can stop because the list is covered, the section changed, or the overlap cannot be verified. Treat snippets already collected as partial. Never assume the list ended or repeat the scroll after an uncertain result.
- Check `data.steps` before interpreting an error. `outgoing_verified` can remain true when the optional return failed. Never resend to repair navigation.

See [guided actions](guided-actions.md) for supported screen states and options.
