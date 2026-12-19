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
- No result, screen, target or approval is reused between requests. A single wait can reuse an unchanged miss from that same wait. Another process can change the screen between requests. A read never authorizes a tap. Keep any subsequent action in its usual standalone command with fresh approval and target checks.
- Use non-sensitive labels. The caller can retain its own standard input and output. The reader never needs a passcode, a clipboard, a raw screen dump or a log of private text.
