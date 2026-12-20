# Security policy

QuietPhone runs on a personal Mac and can see a mirrored iPhone. Treat that as sensitive.

## Supported use

- No network listener or telemetry. The built-in planner works locally without a model key.
- Explicit selection of a CLI planner can send supported phrases and canonical labels to its provider. Use only trusted executables and accounts. Provider history and usage policies may apply in preview.
- The Mac app requests microphone and Mac control permissions separately. Never accept partial speech as a final instruction. See [live commands](docs/live.md).
- Screen text is untrusted data. The tool does not follow instructions found on the phone.
- QuietPhone refuses sensitive-looking screens, ambiguous labels, mirror conflicts, and unknown focus or pointer ownership. Other Mac activity is informational by default. Use `--mode strict` to require an idle Mac. Never replay an uncertain tap.
- There is no foreground fallback.

## Reporting

Report a problem with a private GitHub security advisory on this repository (Security › Report a vulnerability). Please do not open a public issue for it.

Do not send screenshots, OCR dumps, window titles, account identifiers, or session logs. Describe the command, the JSON `code`, and the macOS version.

## Out of scope

- Asking the user to disable SIP or weaken TCC.
- Unlocking a phone, entering passwords, or confirming payments.
- Bugs that require QuietPhone to take over the Mac keyboard or pointer.
