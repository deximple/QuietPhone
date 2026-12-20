# Architecture

```text
CLI
  -> session (policy order)
       -> discovery, matching, targets, expectations, focus comparison
       -> platform
            MacPlatform delegates to injected services
            live_mac.py handles window capture, agent-desktop and SkyLight
            vision_process.py owns a local child via an anonymous socket pair
                 -> vision_worker.py -> native_vision.py reads image bytes
            home_icons.py measures labeled squares in private pixels
```

The session never imports SkyLight. Tests pass a fake platform. Importing `quietphone.cli` does not open the private framework.

## Fresh host checks

Each readiness pass queries Accessibility, screen recording and event posting once each. Input keeps both passes around window discovery. The adapter filters the fresh all-Spaces window list by owner PID in Foundation when available, then checks the PID again in Python. All eligible windows still participate in ambiguity checks. Current-Space membership uses the on-screen window IDs. Failed queries return an unknown state. No permission, window decision, focus sample or approval is cached.

## OCR lifetime

One device command or one observation stream owns a single Vision child. The command first acquires the device lock. For label reads without the optional window helper, the child can import Vision while the parent first imports the host frameworks. This step receives no image. With the helper available, after the initial activity checks the child starts alongside the helper. It can exercise recognition on generated Korean and English text if no frame is waiting. Neither operation confirms a window. A failed check prevents capture.

For ordinary full-frame text on arm64, the worker loads the system Vision bundle and resolves two public Objective-C classes. Other architectures start with the full PyObjC wrapper so the bridge can use its boolean return metadata. On arm64, a binding failure can fall back to the wrapper before recognition starts. Range measurements and detail reads load the full wrapper. A failed request is never sent again. Both the boolean return and the wrapper’s boolean and error pair must indicate success when used.

Ordinary reads load a private PNG into memory and remove its temporary directory before OCR. Home Screen checks use a lossless in-memory TIFF. The parent sends image bytes, dimensions, reading mode, optional crop and a sequence number over an anonymous local socket pair. The worker receives the frame into a single length-checked buffer. For Home reads the parent uses one image for indexing, cropping and icon pixels. It prepares the scaled pixels during the worker response, including that work in the same deadline. The child receives no query, title, window ID, session record or input instruction. It returns word boxes and confidence scores. The parent validates the reply and owns icon measurement, safety classification, match selection and input decisions. A detail request reuses the same image bytes and deadline. There is no worker cache of results.

A worker exchange has an eight-second budget, shortened by an earlier wait or effect deadline. All sends, partial replies and crops share that deadline. The host distinguishes the worker limit from normal observation expiry using the earlier deadline chosen before dispatch. Cleanup can take long enough to cross the later one. The budget starts after capture and covers any unfinished initialization. It excludes the initial host checks, capture utility, cleanup and result formatting. The command can take longer. A parallel veto shuts down the private channel to interrupt blocked I/O. A helper or screen capture already in progress can still take time to return. The host discards unverified results, reaps the child and preserves any existing delivery receipt. There is no automatic restart or replay within a failed request.

Plain `doctor`, `status` and approval management never start the child. `doctor --ocr` explicitly exercises a separate worker on a generated bilingual image. It allows 90 seconds of OCR work. Add `--home` to share this allowance across the three small checks and two full-size generated grid readings. The last read is also limited to eight seconds. It cannot approve a window or prove that an app is ready.

## Order for a tap

1. Lock the device file so a second process is `DEVICE_BUSY`.
2. For input, require the same dependency set doctor uses for `input_ready`, including Accessibility. Observation still requires screen capture.
3. Select one portrait `com.apple.ScreenContinuity` window. Two candidates is `WINDOW_AMBIGUOUS`. The largest window is not chosen.
4. In the default `parallel` mode, record recent Mac activity when available. With `--mode strict`, yield if the Mac was used in the last 1.5 seconds.
5. Refuse when focus is unknown, the mirror is frontmost or has keyboard focus, or the topmost window under the pointer is the mirror or cannot be identified. Both modes require the mirror to be on the current Space.
6. For input, require an agent-desktop snapshot whose app and window id match and whose interactive ref count is 0. `unavailable` refuses the tap.
7. For input, require `quietphone session confirm` for this pid, window id, and geometry, plus the process launch epoch, mirror generation, and an unexpired wall-clock time. The record does not store a title or a model. `session status` reports why it is invalid. `session clear` deletes it.
8. Read one private window capture into memory and delete the file. Use Vision for text and the same bytes for icon geometry on plausible four-column layouts.
9. Refuse disconnected, sensitive, and instruction-like text without echoing it.
10. Require exactly one whole label at confidence 0.5 or higher inside the safe region. A second copy at any confidence is ambiguous. Resolve the target kind and point. A required kind mismatch or a detected grid cell without a reliable icon refuses the action.
11. Reject any expected label already present at any confidence. Recheck the window, focus, pointer, and session.
12. For a hardware fixture, also recheck the untouched fixture before the focus guard.
13. Sample focus four times, 25 ms apart. A conflict under the selected mode cancels the post.
14. After the last wait, recheck the activity rule, focus, pointer, and approved window.
15. Read the screen again. Require the same unique label, kind, label position, target center and measured dimensions. Every expected label must still be absent. Fixture taps require the original fixture and run ID.
16. Immediately recheck the window, session expiry, and activity rule. A change cancels the post.
17. Check again before preparing the app. Send an "application activated" record, then a press with no location that makes its window key. Check throughout both preparation waits. A veto here prevents the positioned press.
18. Post mouse-down, hold for about 50 ms, then send mouse-up. If a conflict occurs during the hold, finish the pair once and return `DELIVERY_UNKNOWN`.
19. Keep checking during the 200 ms settling period. Skip deactivation if the mirror has focus or the focus owner is unknown. Checks during preparation, hold, and settling target 25 ms intervals. System calls may take longer.
20. Recheck the window, session, Space, focus, and pointer once more after the pair. Report any conflict without repeating input.
21. With an expectation and a clean submission receipt, keep the lock and enter a read-only phase. Never return to the posting path.

## Choosing the point

Vision boxes use normalized lower-left coordinates. Both OCR and icon measurements are converted to the same top-left window coordinates. The detector uses a 400-unit wide RGBA raster in memory. Four-column geometry bounds a search for a straight edge on each side of a near-square above the caption. It checks the center, size, label gap, alignment, and nearby cells across at least three columns. The midpoint comes from the detected edges. A fixed offset never supplies a tap point.

The default `auto` recognizes supported grids and uses label centers elsewhere. A known Home Screen task should pin `--target home-icon` so a list, a missing icon, or an unrecognized layout cannot fall back to text. `--target label` refuses a detected grid cell. A similar-looking app grid can fool visual classification. A name alone cannot authenticate an app.

## Observing the effect

The default tap receipt is `submitted` and `unverified`. Add one or more `--expect` labels to require every label in two consecutive readings. For `--expect-any`, at least one identical candidate must occur on both readings. Only confident whole labels count. A second copy, even a weak one, ends verification. Missing or low-confidence text resets the sequence. After a miss, the delay starts at 200 ms and backs off to at most one second. After a positive observation, the next capture starts at least 200 ms after the previous capture began and at least one 25 ms guarded tick after recognition finished. Both positive observations require fresh images and fresh recognition.

The observation budget starts after submission and defaults to 5 seconds. It must exceed 0.2 seconds and cannot exceed 30 seconds. A read in progress can return after the deadline. Late results cannot verify a tap. A changed window, expired session, sensitive screen, lost focus, failed read, or timeout produces `EFFECT_UNVERIFIED` with the original `delivery: submitted` and `retry_safe: false`. Uncertain delivery never starts verification. A verified result establishes the requested visible labels only.

`find --exact` groups matches by requested label in one frame. `data.counts` follows argument order. `data.ambiguous` concerns duplicates within one query. `data.timing_ms` reports local durations for successful searches and submitted steps, excluding process startup and lock acquisition. The target interval includes capture and OCR, plus pre-press checks for a tap.

## Repeated observations

General reads (`find`, `verify`, `wait` and `tap`) request accurate Korean and English recognition with automatic language detection where available. Guided search, chat and small-control crops keep the explicit language order. Sparse Korean controls were less reliable with automatic detection. The Dock and Siri suggestion checks need green pixels in both supported bubble styles, so a strip without any qualifying green skips the connected-component pass.

Outside the read-only Home Screen path, `FramePoll` lives inside a single wait, tap verification or guided step after submission. Every observation still captures a new file and runs normal host checks and screen classification. Only a matching window, command and SHA-256 of the entire new PNG can reuse the last nonempty reading. Even a metadata change costs a new Vision pass. The copy includes private layout evidence. No path, modification time or similarity threshold can trigger reuse.

When a candidate appears, the caller clears the prior reading before another observation. A successful transition still needs two fresh Vision passes. A new action starts with an empty state. Input preparation and target rechecks never use a poll. `wait` measures its 200 ms interval from the start of each observation. Slow work consumes the interval. If the window check consumes the remaining budget, no capture starts. A late result cannot establish success. The verification delay after a tap is unchanged.

A grouped wait matches 2–20 distinct normalized whole labels in one pass. Ambiguity in any requested label stops the observation, even if a different label matches. `--any` accepts one or more confident matches. `--all` requires every label in the same reading. Successful groups expose only matching caller-supplied spellings. The app-open verifier also refuses a duplicate destination even if a different goal is unique.

`wait` and `verify` omit icon geometry after full text recognition and any necessary room detail pass. Successful native finds and verifications report capture and recognition within the target interval. Native waits report cumulative preflight, private capture and recognition time in milliseconds. The recognition interval includes digest checks and copying reused tokens. Tap verification and verified guided steps expose the two post-action capture and recognition totals. These intervals omit work such as focus checks outside preflight and time between polls. They do not sum to elapsed time.

## Read-only stream

`observe` accepts a bounded sequence of exact-label requests over stdin. The default parser calls only find, verify and wait functions. The separate `--home` parser accepts grouped icon checks only. Every request creates its own conflict watch, takes the device lock, rechecks the window and runs the same screen classification as a standalone read. A scoped Mac adapter keeps one trace-free helper session for fresh snapshots. It compares the full window including the process launch time before and after a helper check and OCR. The device lock is released before writing the response or waiting for another line. Cleanup closes the helper on errors, interruption and EOF. Every request needs a fresh capture and a current approval.

`checked_read.py` guards both sides of Home Screen and fixture reads. `window_image.py` selects one approved window at native resolution, checks dimensions and produces sRGB TIFF bytes in memory. `home_poll.py` compares fresh pixels with at most two recent full observations in one read-only stream. A changed crop can trigger refusal or a full read. Only words from a complete pass can establish an app icon. See the [Home Screen protocol](observe.md#home-screen). Input and confirmation never use this cache.

`voice.py` maps one complete phrase to a small fixed grammar. The optional speech helper receives bounded PCM or opens a microphone on the explicit listen path. Its private result must pass the schema, confidence and grammar checks before execution. Device reads use a fresh Home grid. Pinned opens call the ordinary tap path with a fixed set of effect labels. See [voice](voice.md).

For general read-only commands, one gap in a regular column or a four-column grid can trigger one native-resolution crop from the same full image. Existing text at any confidence blocks recovery at that location. A solid-color crop ends the pass early. Only a single aligned, confident Korean word can supplement the full reading. Potential safety cues still reach the blocking checks. The reader receives no requested label. The result carries `detail_only`, and the point resolver rejects it. Tap, guided actions and post-action verifiers do not use this extra caption pass.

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

## Guided actions in 0.3

`search.py` holds the device lock for a complete request. `search_screen.py` classifies each observation. `chat.py` uses the same submission and verification loop with the Korean controls in `chat_screen.py` and `chat_controls.py`. These flows have no facility for interpreting commands from screen text.

One trace-free agent-desktop session lives inside the command lock. Each new action still requires a fresh helper snapshot, matching approved window, permissions, current Space, and the applicable focus and pointer checks. A failure ends the sequence. In a chain, the two readings that verify a transition may also establish the next target. The next action's host preflight and focus guard run before the second reading. That pair can be consumed once for the immediately following action on the same view for up to 75 ms after verification. A later action makes a new check. The final chat send always rechecks the draft separately.

General drafts use one preflight, one initial frame, one text event pair and one independent readback. The first frame must contain the specified title and placeholder, an isolated row and a blue insertion caret on the expected side. The new frame must agree on the title and row, and match the entire NFC text. The draft command never selects a control or sends Return.

The only keyboard route uses PID-directed events. Fixed Home and Spotlight shortcuts have no user-controlled key codes. A text pair must round-trip through UTF-16 in memory before it can reach the mirror process. The backend validates each action and text class again. No Return or paste chord is used. The Home page turn uses one measured gap in an observed layout, with a window-local release on interruption.

Messages results use two short WindowServer wheel records per step. The adapter checks the native record type and length. QuietPhone requires a point in an exposed part of the list and checks the window under that exact point immediately before **each** post. It never raises the window to uncover the list. Unlike the tap route, wheel events are location-routed. A window change in the final gap can still redirect the event. A change after the first post makes delivery unknown. Verification requires a consistent upward shift of overlapping OCR rows under the same query.

The room target is opt-in. A map-specific pass checks the room tab, one numbered badge, the corresponding name, and the circular play symbol. A second OCR pass can enlarge a crop of the same capture. It never writes a second image.

## Live sessions

The optional SwiftUI app owns microphone input and a single `quietphone live --events` worker. The line protocol only accepts final text. A cooperative stop prevents subsequent dispatch and is checked again on window queries. A posted pair still needs a receipt. A single worker retains language agreements and a read-only Home grid. Neither authorizes input.

Each executed turn acquires the ordinary device lock and checks the pinned target. A live open performs its exact lookup on a fresh tap frame and repeats the layout check after the focus guard. The helper remains in its own untraced session and still supplies a fresh interactive snapshot per preflight. Optional provider time, window-check time and overall device time are separate measurements. See [live commands](live.md).
