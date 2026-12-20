# Read several screens from one process

Start `quietphone observe --json` as a child process and keep its standard input and output private. Send one JSON object followed by a newline. Read the corresponding result before choosing the next request. The process is read-only. It opens no port, stores no screenshots or transcripts and never posts events.

For a single screen, use `find --exact` for several labels or `wait --all` for a single condition. The stream helps when the next question depends on the last answer. It keeps Python, Vision and the trace-free window helper available between reads.

## Try it

With a connected mirror and a different Mac app in front, run this from a checkout. Use labels appropriate for the current screen.

```sh
printf '%s\n' '{"find":["Settings","Bluetooth"]}' '{"any":["Bluetooth","About"],"timeout":5}' |
  uv run --locked quietphone observe --json
```

This reads the selected mirror once for the first request. It then waits up to five seconds for a label in the second request. It never opens Settings. To opt into Mac-wide idle checks, set `--mode strict` when starting the process. The mode cannot change within the stream.

| Request | Meaning |
| --- | --- |
| `{"find":["Settings","About"]}` | One reading, 1–20 whole labels. Check `data.counts`, `data.ambiguous` and the target kind. Zero matches is a valid search result. |
| `{"verify":"Settings"}` | One reading. Require a unique confident whole label. |
| `{"wait":"Settings","timeout":5}` | Wait for one whole label. |
| `{"any":["Bluetooth","About"]}` | Wait for at least one of 2–20 whole labels. |
| `{"all":["Settings","Bluetooth"]}` | Wait for every label in one reading. Matches never accumulate across frames. |

Exact matching normalizes Unicode, case and whitespace. Nonbreaking spaces and full-width spaces from a previous result can be passed back. Line separators and direction overrides are rejected. Use distinct labels of at least two characters without control characters. A wait accepts an optional timeout greater than zero and no more than 30 seconds. The default is 10 seconds. Unknown keys and duplicate keys stop the stream. There is no route to a general command parser, session approval, raw coordinates, or an input command.

The reader keeps an isolated Vision process for the stream. The first request may spend more time loading the frameworks. A successful `find` or `verify` includes `data.timing_ms.capture` and `recognition` on a live Mac. A stalled Vision call, malformed reply or parallel conflict stops the stream. The eight-second limit applies to a frame and its crops together. It excludes the window check and capture. See [timing and diagnosis](troubleshooting.md#slow-first-read).

## Client example

```python
import json
import subprocess

with subprocess.Popen(
    ["quietphone", "observe", "--json"],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
) as reader:
    def ask(request):
        reader.stdin.write(json.dumps(request) + "\n")
        reader.stdin.flush()
        line = reader.stdout.readline()
        if not line:
            raise RuntimeError("Observation stream closed")
        answer = json.loads(line)
        if not answer["ok"]:
            raise RuntimeError(answer["code"])
        return answer["data"]

    try:
        found = ask({"find": ["Settings", "Bluetooth"]})
        if not found["ambiguous"] and found["counts"] == [1, 1]:
            current = ask({"all": ["Settings", "Bluetooth"], "timeout": 2})
            print(current["matched"])
    finally:
        reader.stdin.close()
```

Each line returns the normal `find`, `verify` or `wait` result. The `data.observation` field gives the one-based request index and elapsed milliseconds, excluding time waiting for the caller. A match marked `detail_only` came from a separate crop of the same image and cannot be used as an input target. An error ends the stream and leaves later requests unprocessed. Stop on ambiguity. Close standard input as soon as the task ends. Do not repeat an earlier action after a timeout.

## Boundaries

- One invocation accepts up to 32 requests of at most 4,096 UTF-8 bytes per line. Supply the next complete line within 30 seconds. Idle expiry between requests closes the process. Partial and oversized requests are rejected.
- Each request takes and releases the device lock independently. The reader holds no lock while waiting for a line or writing a response. If another process owns the device, the request returns `DEVICE_BUSY`.
- Every read rechecks permission, window selection, Space, focus and pointer. An installed helper takes a new snapshot for each check. A stream cannot silently fall back if a previously confirmed helper disappears. A moved window or restarted mirror ends the stream. Switching phones inside the same unchanged window can go undetected. Close the reader when changing phones.
- Ordinary observation never reuses results between requests. The separate [Home Screen protocol](#home-screen) may reuse recognition of unchanged pixels. A single wait can reuse an unchanged miss from that same wait. Another process can change the screen between requests. A read never authorizes a tap. Keep any subsequent action in its usual standalone command with fresh approval and target checks.
- Use non-sensitive labels. The caller can retain its own standard input and output. The reader never needs a passcode, a clipboard, a raw screen dump or a log of private text.

## Home Screen

For an explicitly approved, plain Home Screen with labeled icons and no sensitive widgets, use a dedicated stream. Run the [readiness and window checks](../skills/quietphone/SKILL.md) first. Use the exact labels visible on that page.

```sh
printf '%s\n' '{"find":["설정","시계"]}' | quietphone observe --home --json
```

Only `find` with 1–20 distinct whole labels is valid here. The result command is `home`. For example, `data.verified` of `[true,false]` means the first icon was verified and the second remains unverified. It does not prove absence. No OCR text, coordinates or suggestions are returned. A duplicate, a warning, a host conflict or loss of the reference layout ends the stream. Stop on the first error. The ordinary 32-request, 4,096-byte line and 30-second idle limits apply.

Each request checks the window and session again, captures fresh pixels and looks for at least three distinct measured icons in multiple columns within two points of their original centers. The first complete reading establishes the layout. The geometry check is a heuristic. Keep personal screens off the mirror even while testing.

- `data.ocr_reused` marks an identical complete image. `data.timing.partial_ocr` marks a localized observation. `data.timing.alternate_ocr` means the crop was checked against the older of two recent full reads. All three can be false.
- The stream fingerprints all pixels in 16 columns and 64 bands. The newest full reading is checked first. A second reference is eligible only in the same window when both complete reads agree on all requested labels, including missing labels. At least one requested label must be present. Every present label must be unique, confident and within two points of its previous location. Changing the query discards the older reference.
- A change spanning at most eight adjacent bands can be checked with one padded crop. The reference is chosen before recognition. A rejected crop cannot try a different reference. The crop may exclude a word or block a result. It cannot prove a requested icon. A touched target, an unexpected copy in the padding, changes too far apart or expired evidence require a full read. Every changed observation ages both references. Each is limited to eight updates.
- The current image supplies fresh geometry. When too few anchors survive, the reader checks the same frame in full once, within its original deadline. A detected warning or unresolved duplicate ends the check. Neither reference authorizes a new command or input.
- `data.timing.preflight_parts_ms` breaks the Home preflight into initial host and session checks, reader preparation, window confirmation and the return to the last pre-capture guard. [Stage definitions](performance-0.10.md#returning-control) also apply to the Home benchmark.
- Timing fields include preflight, capture and recognition in milliseconds. `data.observation.elapsed_ms` includes additional checks. Measuring this command differs from `benchmark --home`, which checks the layout without a target list and requires agreement of the affected words before reusing them.

A stream does not authorize a tap. Closing it discards the in-memory comparison state. All input paths and verification readings use their own evidence.
