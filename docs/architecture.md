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

## Order for a tap

1. Lock the device file so a second process is `DEVICE_BUSY`.
2. For input, require the same dependency set doctor uses for `input_ready`, including Accessibility. Observation still requires screen capture.
3. Select one portrait `com.apple.ScreenContinuity` window. Two candidates is `WINDOW_AMBIGUOUS`. The largest window is not chosen.
4. In the default `parallel` mode, record recent Mac activity when available. With `--mode strict`, yield if the Mac was used in the last 1.5 seconds.
5. Refuse when focus is unknown, the mirror is frontmost or has keyboard focus, or the topmost window under the pointer is the mirror or cannot be identified. Both modes require the mirror to be on the current Space.
6. For input, require an agent-desktop snapshot whose app and window id match and whose interactive ref count is 0. `unavailable` refuses the tap.
7. For input, require `quietphone session confirm` for this pid, window id, and geometry, plus the process launch epoch, mirror generation, and an unexpired wall-clock time. The record does not store a title or a model. `session status` reports why it is invalid. `session clear` deletes it.
8. OCR the window in a private temp directory and delete the file.
9. Refuse disconnect, sensitive, and instruction-like text without echoing it.
10. Require one token whose whole text is the label, at or above confidence 0.5, inside the safe region. A second copy at any confidence is ambiguous. The tap point is the text center. No icon position is inferred.
11. Recheck the window, focus, pointer, and activity rule for the selected mode.
12. OCR again. If the label, point, or match count changed, return `TARGET_CHANGED`. If the screen now looks sensitive or disconnected, return that code. Do not post.
13. Sample focus four times, 25 ms apart. A conflict under the selected mode cancels the post.
14. After the last wait, recheck the activity rule, focus, pointer, and approved window.
15. A fixture tap reads the screen once more. One reading must still be the untouched fixture, including exactly one valid run id.
16. Immediately after that reading, with no sleep and no further OCR, recheck the window, the session expiry, and the activity rule. A change here cancels the post. Nothing has been submitted.
17. Check again before preparing the app. Send an "application activated" record, then a press with no location that makes its window key. Check throughout both preparation waits. A veto here prevents the positioned press.
18. Post mouse-down, hold for about 50 ms, then send mouse-up. If a conflict occurs during the hold, finish the pair once and return `DELIVERY_UNKNOWN`.
19. Keep checking during the 200 ms settling period. Skip deactivation if the mirror has focus or the focus owner is unknown. Checks during preparation, hold, and settling target 25 ms intervals. System calls may take longer.
20. Recheck the window, session, Space, focus, and pointer once more after the pair. Report any conflict without repeating input.

## Modes

`find`, `verify`, `wait`, and `tap` default to `parallel`. Explicit `--mode parallel` has the same effect. Typing, scrolling, pointer motion, and app switches in other Mac apps can continue. QuietPhone includes recent activity in `focus.human_activity_observed` when it can read the system idle timer. Neither recent activity nor an unavailable idle reading blocks a parallel command on its own. `--mode strict` keeps the previous Mac-wide idle rule and rejects changes to focus or the pointer around a tap.

Parallel mode refuses even a read when the mirror is frontmost, holds keyboard focus, sits under the pointer, or is off the current Space. Unknown focus or an untrusted hit test also stops the command. AppKit’s `NSWindow.windowNumberAtPoint` and `NSEvent.mouseLocation` use the same coordinate space. A window covering the mirror can own the pointer even inside the mirror’s rectangle.

A conflict seen once during the command stays. Capture, OCR, and the agent-desktop call run on a worker thread while the main thread samples. A `wait` that detects a different mirror between polls returns `TARGET_CHANGED`. On the development Mac, v0.1 recorded 34 samples in 1.3 seconds. `NSWindow.windowNumberAtPoint` returned 0 for every point until the process had a shared `NSApplication`. The adapter creates one without requesting activation and treats 0 as unknown.

`foreground_preserved` and `pointer_unchanged_at_samples` remain in the focus report. In parallel mode they are not a failure on their own. The separate fields are `human_activity_observed`, `mirror_interaction_detected`, `mirror_received_system_focus`, `foreground_changed`, `pointer_changed`, `automation_requested_activation`, `automation_requested_pointer_movement`, `input_target_verified`, `conflict_detected`, and `attribution_unknown`. The two automation flags stay false. QuietPhone does not activate a window and does not move the pointer.

A host that cannot hit-test refuses all four commands. `doctor` reports it as `pointer_hit_test`.

An unexpected host failure before the press returns `HOST_FAILURE`. An error once a positioned press may have started returns `DELIVERY_UNKNOWN`. Check `delivery` even on an error. Never replay a tap when `retry_safe` is false or `delivery` is `unknown`.

The check in step 16 and the SkyLight mouse-down are still separate. A change in that gap can make delivery unknown. That pair is not replayed.

## Why the app is told it is active

During [v0.1 hardware checks](verification.md), only the first press after a real activation of the mirror changed the phone. The next two were submitted and did nothing, even with a 50 ms hold. With the activated and deactivated event records around the press, the same screen responded. Both upstream projects do the same. These records go to one process. QuietPhone never asks WindowServer to bring the mirror forward. A submitted tap reports `mirror_app_notified_active: true`.

`window_identity` answers whether one portrait mirror window is selected. `device_identity` is `session_confirmed` only after session confirm matches that window. `device_model` stays `unverified`.

Focus sampling is evidence with gaps. It is not a continuous guarantee. `sampling_is_not_a_guarantee` stays true.

## What is not in the process

No daemon, database, web server, Electron app, or model client.
