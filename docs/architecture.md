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
2. Require macOS, screen capture, and post-event permission.
3. Select one portrait `com.apple.ScreenContinuity` window. Two candidates is `WINDOW_AMBIGUOUS`. The largest window is not chosen.
4. Yield when the Mac was used in the last 1.5 seconds.
5. Refuse when focus is unknown or the mirror is already frontmost.
6. For input, require an agent-desktop snapshot whose app and window id match and whose interactive ref count is 0. `unavailable` refuses the tap.
7. For input, require `quietphone session confirm` for this pid, window id, and geometry. That record does not store a title or a model.
8. OCR the window in a private temp directory and delete the file.
9. Refuse disconnect, sensitive, and instruction-like text without echoing it.
10. Require one match at or above confidence 0.5, inside the safe region.
11. Re-read the window, idle time, focus, and pointer.
12. OCR again. If the label, point, match count, or sensitive state changed, return `TARGET_CHANGED` and do not post.
13. Sample focus four times, 25 ms apart. Any change cancels the post.
14. Post mouse-down, sample once, then mouse-up. Activity between them completes the single pair if needed and returns `DELIVERY_UNKNOWN`. It does not start a second tap.
15. Sample focus again. A change after a finished pair is reported and not retried.

`window_identity` answers whether one portrait mirror window is selected. `device_identity` is `session_confirmed` only after session confirm matches that window. `device_model` stays `unverified`.

Focus sampling is evidence with gaps. It is not a continuous guarantee. `sampling_is_not_a_guarantee` stays true.

## What is not in the process

No daemon, database, web server, Electron app, or model client.
