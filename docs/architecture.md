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
6. Ask agent-desktop, if it is installed, for a headless snapshot of that window id. A mismatch refuses. A missing binary does not.
7. OCR the window in a private temp directory and delete the file.
8. Refuse disconnect, sensitive, and instruction-like text without echoing it.
9. Require one match at or above confidence 0.5, inside the safe region.
10. Re-read the window, idle time, focus, and pointer. Any change cancels the post.
11. Post mouse-down and mouse-up to that window id. A failed mouse-up is `DELIVERY_UNKNOWN` and is not repeated.
12. Sample focus again. A change after the post is reported and not retried.

`device_model` stays `unverified`. Window size is not a device identity.

## What is not in the process

No daemon, database, web server, Electron app, or model client.
