# Privacy

Defaults:

- No telemetry, analytics, or cloud OCR.
- No model API key.
- No retained screenshot directory.
- No full-screen OCR dump.
- `find` returns matching labels only. Several exact queries share a single reading.
- The icon detector uses a downsampled copy of the same private capture in memory. No icon images, neighboring labels, or screen transcripts are written to a session record.
- A verification result selects matching strings from the supplied expectations. It never returns other labels from the destination. Local timing fields contain durations only. Command arguments and JSON may be visible in shell history or caller logs. Avoid personal data in queries.
- `status` hides the window title unless `--show-title` is set. The title can identify a phone.

Captures go through `process_private_capture`, which uses a `0700` temporary directory and deletes the file before returning. Normal returns and handled errors clean up the directory. A process killed abruptly can leave temporary files behind.

OCR text is untrusted. Disconnect wording, password-like wording, and instruction-like wording refuse the command and are not copied into the result.

Logs are the JSON or the short human lines for that command. They do not include a screen transcript.

This does not make OCR a reliable sensitive-screen detector. Empty or wrong OCR refuses the tap. It does not switch to a looser policy.
