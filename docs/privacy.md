# Privacy

Defaults:

- No telemetry, analytics, or cloud OCR.
- No model API key.
- No retained screenshot directory.
- No full-screen OCR dump.
- `find` returns matching labels only.
- `status` hides the window title unless `--show-title` is set. The title can identify a phone.

Captures go through `process_private_capture`, which uses a `0700` temporary directory and deletes the file before returning. A crash still drops the directory with the temp cleanup.

OCR text is untrusted. Disconnect wording, password-like wording, and instruction-like wording refuse the command and are not copied into the result.

Logs are the JSON or the short human lines for that command. They do not include a screen transcript.

This does not make OCR a reliable sensitive-screen detector. Empty or wrong OCR refuses the tap. It does not switch to a looser policy.
