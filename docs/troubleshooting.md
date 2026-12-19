# Troubleshooting

Since v0.2.0, `parallel` is the default for `find`, `tap`, `verify`, and `wait`. An agent can continue if `focus.human_activity_observed` is true and the only activity is in other apps. To yield to all activity, set `--mode strict` on each command. Do not switch modes to bypass a refusal.

If `tap --text "Settings"` reports `delivery: submitted` and the app stays closed, check for an expected new label with `verify` or `wait`. The tap targets the center of the text. On the Home Screen that point may be outside the app icon's touch area. Never repeat a tap with `retry_safe: false` or `delivery: unknown`, even if a wait times out.

| JSON `code` | What to do |
| --- | --- |
| `MIRROR_NOT_RUNNING` | Open iPhone Mirroring yourself. |
| `MIRROR_NOT_CONNECTED` | Connect the phone yourself. Do not dismiss the system screen with this tool. |
| `WINDOW_AMBIGUOUS` | Leave one portrait mirror window. |
| `PERMISSION_REQUIRED` | Grant Screen Recording and Accessibility to the app that runs QuietPhone. See `permissions.md`. |
| `HUMAN_ACTIVE` | Move the pointer off the mirror. In strict mode, also pause keyboard and pointer use. |
| `FOCUS_CHANGED` / `POINTER_CHANGED` | The mirror took focus, or strict mode detected a change. Check `delivery` and inspect the phone before any new action. |
| `HOST_FAILURE` | A macOS call or agent-desktop failed or timed out. Nothing was sent. `data.error` names the failure type. Run `doctor`. |
| `ACTIVITY_UNKNOWN` | Check that the mirror is on the current Space, another app has focus, and the pointer is over a known window. Run `doctor` to check `pointer_hit_test`. |
| `TARGET_CHANGED` | The target changed between checks. Inspect the current window with `status` and the approval with `session status`. |
| `TARGET_AMBIGUOUS` | Use a label that appears once. |
| `TARGET_NOT_FOUND` | The label was missing or sat in the window chrome. `tap` needs the whole label, so copy it from `find`. |
| `SENSITIVE_SCREEN` | Leave that screen yourself. |
| `DEVICE_IDENTITY_UNVERIFIED` | Read the message. If agent-desktop could not confirm the window, check the connection first. Session approval cannot override that refusal. Otherwise run `session status`. Confirm only a window you accept. A moved window, a restarted mirror process, an expired approval, or a changed mirror generation drops the old approval. A title is not a model. |
| `DEVICE_BUSY` | Another QuietPhone process holds the lock. |
| `DELIVERY_UNKNOWN` | Check the screen with `verify` or `wait`. Do not resend the tap. |
| `UNSUPPORTED_ACTION` | That gesture is unavailable. There is no fallback. |
| `UNSUPPORTED_OS` | This build only drives a Mac. |

`doctor` exits 0 when the report prints. Read `observation_ready`, `input_ready`, and `device_verified`. `ready` matches `input_ready`. `--strict` exits 3 when input dependencies are missing.
