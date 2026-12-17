# Architecture

```text
CLI
  -> session (policy order)
       -> discovery, matching, focus comparison
       -> platform
            MacPlatform delegates to injected services
            live_mac.py talks to Quartz, Vision, agent-desktop, SkyLight
```

The session never imports SkyLight. Tests pass a fake platform. Importing `quietphone.cli` does not open the private framework.

## Order for a tap in strict mode

1. Lock the device file so a second process is `DEVICE_BUSY`.
2. For input, require the same dependency set doctor uses for `input_ready`, including Accessibility. Observation still requires screen capture.
3. Select one portrait `com.apple.ScreenContinuity` window. Two candidates is `WINDOW_AMBIGUOUS`. The largest window is not chosen.
4. Yield when the Mac was used in the last 1.5 seconds.
5. Refuse when focus is unknown or the mirror is already frontmost.
6. For input, require an agent-desktop snapshot whose app and window id match and whose interactive ref count is 0. `unavailable` refuses the tap.
7. For input, require `quietphone session confirm` for this pid, window id, and geometry, plus the process launch epoch, mirror generation, and an unexpired wall-clock time. The record does not store a title or a model. `session status` reports why it is invalid. `session clear` deletes it.
8. OCR the window in a private temp directory and delete the file.
9. Refuse disconnect, sensitive, and instruction-like text without echoing it.
10. Require one match at or above confidence 0.5, inside the safe region.
11. Re-read the window, idle time, focus, and pointer.
12. OCR again. If the label, point, match count, or sensitive state changed, return `TARGET_CHANGED` and do not post.
13. Sample focus four times, 25 ms apart. Any global change cancels the post.
14. After the last wait, and with no extra sleep, check idle time, focus, pointer, and the approved window again.
15. A fixture tap reads the screen once more. One reading must still be the untouched fixture, including exactly one valid run id.
16. Immediately after that reading, with no sleep and no further OCR, recheck the window, the session expiry, and the activity rule. A change here cancels the post. Nothing has been submitted.
17. Post mouse-down, sample once, then mouse-up. Activity between them completes the single pair if needed and returns `DELIVERY_UNKNOWN`. It does not start a second tap.
18. Sample focus again. A change after a finished pair is reported and not retried.

## Modes

`strict` is the default and follows the order above. Steps 4, 5, 11, 13, and 14 are the global idle and pointer rules. Parallel mode replaces those checks with the conflict watch and still runs the window, session, OCR, and post steps.

`parallel` is experimental. `find`, `verify`, `wait`, and `tap` accept `--mode parallel`. It does not read global idle. Typing, scrolling, pointer motion, and app switches in other Mac apps continue. It refuses when the mirror is frontmost, when the mirror process has keyboard focus, when the topmost window under the pointer is the mirror, when the mirror is not on the current Space, or when focus or the hit test cannot be trusted. The hit test is `NSWindow.windowNumberAtPoint` in the same coordinate space as `NSEvent.mouseLocation`. Rectangle inclusion is not the decision. A covered phone, a negative coordinate on another display, and a Retina scale stay inside that AppKit call.

A conflict seen once during the command stays. Observation also stops when the mirror itself is the conflict. It does not stop because another app is in use, and it does not change focus.

`foreground_preserved` and `pointer_unchanged_at_samples` remain in the focus report. In parallel mode they are not a failure on their own. The separate fields are `human_activity_observed`, `mirror_interaction_detected`, `mirror_received_system_focus`, `foreground_changed`, `pointer_changed`, `automation_requested_activation`, `automation_requested_pointer_movement`, `input_target_verified`, `conflict_detected`, and `attribution_unknown`. The two automation flags stay false. QuietPhone does not activate a window and does not move the pointer.

A host that cannot hit-test refuses parallel commands with `ACTIVITY_UNKNOWN`. The default stays strict until a real parallel tap is hardware-verified.

The check in step 16 and the SkyLight mouse-down are still separate. A change in that gap can make delivery unknown. That pair is not replayed.

`window_identity` answers whether one portrait mirror window is selected. `device_identity` is `session_confirmed` only after session confirm matches that window. `device_model` stays `unverified`.

Focus sampling is evidence with gaps. It is not a continuous guarantee. `sampling_is_not_a_guarantee` stays true.

## What is not in the process

No daemon, database, web server, Electron app, or model client.
