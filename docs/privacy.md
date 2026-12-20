# Privacy

In [live sessions](live.md), QuietPhone receives final text and uses local speech recognition in the companion. The app shows recent canonical results in memory. It does not save audio. Explicit external CLI selection can transmit supported instructions and labels to the chosen provider. The CLI may keep local or remote history, load its own configuration or consume account quota. One-shot providers receive the supported phrase in process arguments, which may be visible to local process inspection. agy receives it through stdin. Use the built-in planner for local-only interpretation. The CLI planner receives no OCR or raw phone image from QuietPhone.

Defaults:

- No telemetry, analytics, or cloud OCR.
- No model API key.
- No retained screenshot directory.
- No full-screen OCR dump.
- `text --check-stdin` validates locally without a device. For a draft, supply private standard input once. QuietPhone does not echo the field labels, recipient or content. The destination app may retain a draft or sync it before submission. Never type in a field that sends on change.

- `benchmark --synthetic` generates images in memory without opening the device session. `benchmark --fixture-run` captures the approved window to check a test page. A different page can be recognized before a mismatch is detected. Results include counts, timing, mode, conflict information and generic errors. The fixture ID, OCR text and coordinates are omitted. The ID can be visible in command history.
- `observe` uses private standard input and output. It retains a helper session for one invocation. Ordinary observation repeats OCR for every request. In the opt-in `--home` stream, the last accepted words and pixel fingerprints stay in process memory. A new approved capture may reuse unchanged evidence within that one process. The caller receives only requested verification flags and operational metadata. Capture and window-check subprocesses get an empty standard input. The caller controls the lifetime and logging of its pipes.
- `find` returns matching labels only. Several exact queries share a single reading.
- Grouped waits return only matching names supplied by the caller. No partial match list is returned on timeout or ambiguity. Native timing fields contain durations only.
- The icon detector uses a downsampled copy of the same private capture in memory. No icon images, neighboring labels, or screen transcripts are written to a session record.
- A verification result selects matching strings from the supplied expectations. It never returns other labels from the destination. Local timing fields contain durations only. Command arguments and JSON may be visible in shell history or caller logs. Avoid personal data in queries.
- `status` hides the window title unless `--show-title` is set. The title can identify a phone.

Home Screen checks (`observe --home`, `benchmark --home` and a voice find) take a lossless image of the selected window in memory. A different page can be captured before the layout or sensitivity check stops it. Keep private data off the screen. Images and names are excluded from Home Screen reports. The read-only Home stream can retain tile fingerprints and recognized word boxes from up to two recent full readings in process memory, along with its latest result and original layout anchors. It does not retain the image across requests. Closing the stream drops this state. Ordinary actions never use it.

`voice --stream` accepts finalized text on a bounded local pipe. It never enables a microphone, starts the phone backend or executes a plan. Replies contain canonical app labels and proposed intents. A caller can retain that output, so keep it private. Microphone timing fields contain durations only.

`voice --listen` asks for microphone access only for an explicitly requested phrase. The helper handles audio and dictation locally. It sends the final text to the parent through a private pipe. QuietPhone saves neither recording nor transcript. The compiled helper remains under `~/Library/Caches/QuietPhoneVoice`. `--audio` reads a caller-supplied file without modifying it. Results can include canonical app names and timings. Shell history and caller logs can reveal typed phrases, filenames or output. The optional synthetic voice benchmark creates temporary generated audio files, then removes them.

Other captures go through `process_private_capture`, which uses a `0700` temporary directory. The host reads the PNG bytes and deletes the file before sending any pixels to Vision. Normal returns and handled errors clean up the directory. A process killed abruptly can leave temporary files behind.

The Vision child starts with isolated Python imports, disconnected standard streams and an inherited local socket. It has no listening port. It receives image bytes and numeric geometry over the socket. Its replies can contain private recognized words. The parent filters those words before producing a command result. No frame or word is placed on the worker command line. The child runs as the current user. Process separation bounds blocking calls and does not create an operating system sandbox.

`doctor --ocr` uses generated text and reports durations. Adding `--home` checks a generated portrait grid, including first-use and repeat timing. A failure can include the name of the failed pass and prior durations. It cannot read a phone message, change the active session or post an event.

While waiting for a change, QuietPhone can hold one SHA-256 digest of the complete private PNG and a copy of its recognition result in process memory. The next poll still captures the selected window. A candidate, a different frame, a failed read or the end of the observation discards the previous entry. No image, digest, text or panel evidence is added to the session file. Only counts and durations describe this optimization in the command result.

OCR text is untrusted. Disconnect wording, password-like wording, and instruction-like wording refuse the command and are not copied into the result.

Logs are the JSON or the short human lines for that command. They do not include a screen transcript.

This does not make OCR a reliable sensitive-screen detector. Empty or wrong OCR refuses the tap. It does not switch to a looser policy.

## Guided actions

The default search report contains structural cues and counts. `--snippets` returns matching OCR lines, which can include more than the search phrase. Treat these as private and keep them out of diagnostics. Matching previews can be incomplete or incorrect. Query and contact lookup arguments can appear in the invoking shell and process list. The phone's own search history, suggestions, sync and network behavior are controlled by iOS and the apps.

The KakaoTalk send path reads one recipient and message from standard input. It reports step names and evidence, omitting the draft, contact names and chat text. The caller must also protect the input stream and any logs. A failed operation can leave a search term or unsent draft on the phone. QuietPhone never clears an arbitrary field to recover.

The helper session is closed when the command releases the device lock. Its interactive snapshots are parsed locally and excluded from command output. No device screenshots are bundled in tests or releases.
