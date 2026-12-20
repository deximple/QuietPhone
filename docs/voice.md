# Voice commands on your Mac

Ask for one plan. QuietPhone can check which apps are visible together on the approved Home Screen, or open one explicitly allowed Settings or Clock icon. A preview never connects to the phone. Multiple finalized text phrases can share a [preview stream](#preview-several-final-phrases).

For consecutive commands, CLI selection, and a visible microphone session, see the [Mac app and live protocol](live.md). The commands below keep their single-phrase or preview-only behavior.

## Start with a preview

```sh
printf '%s\n' '설정이랑 시계 찾아 줘' | quietphone voice --stdin
printf '%s\n' 'find Settings and Clock' | quietphone voice --stdin --json
```

The result gives the intent and canonical app names. The first example means `find` with `["설정","시계"]`. The input must be one complete UTF-8 phrase of at most 256 bytes. End the stream after the phrase. This path also accepts final text from a dictation client you trust. Never forward interim text, untrusted transcripts or screen content to execution.

For speech recognition, use macOS 26 or later with a compatible Swift compiler, SDK and installed Korean (Korea) or English (US) dictation assets. Check each language without recording.

```sh
quietphone voice --check
quietphone voice --check --language en
```

The first check compiles the packaged Swift source in a private cache. It can take longer than later calls. The helper checks installed languages locally. If unavailable, use `--stdin` or install the missing tools or language yourself. QuietPhone never installs a model or changes permissions. A successful check establishes model availability only.

To speak, request one preview on the Mac. Only `--listen` can request microphone permission. Wait for the listening prompt, say one phrase, then pause. The helper streams samples to Apple's local [DictationTranscriber](https://developer.apple.com/documentation/speech/dictationtranscriber) through [SpeechAnalyzer](https://developer.apple.com/documentation/speech/speechanalyzer). It ends after about 400 ms of quiet following speech. The eight-second limit includes initial silence. A long pause can end the utterance early. Noise, accents and a poor connection to the microphone affect recognition.

```sh
quietphone voice --listen
quietphone voice --listen --language en
quietphone voice --audio example.wav --language en --json
```

The file must be a local regular WAV, mono 16-bit PCM at 16 kHz, at most eight seconds and 1 MiB. A recording can only produce a preview. No audio is uploaded or retained by QuietPhone. The caller still owns the input file. Read [privacy](privacy.md) before logging output.

## Preview several final phrases

```sh
printf '%s\n' '설정이랑 시계 찾아 줘' 'Open Clock' 'Cancel' | quietphone voice --stream
```

Send plain text, one complete UTF-8 phrase per line. Read one flushed JSON object after each line. Look at `data.intent`, `data.labels` and `data.preview`. A proposed open never touches the phone. This protocol accepts neither audio nor JSON requests. It refuses `--execute` and `--allow-open` before reading any input.

The limit is 256 bytes per phrase, excluding a complete LF or CRLF line ending. A disconnected output pipe ends the process with exit code 1. The stream exits after the 32nd preview, cancellation, the first refusal, EOF or a 30-second idle period. A partial line at idle is an error. EOF can finish the last line. Discard pending lines after a stop. Use only final, trusted transcripts. No response authorizes another command.

## Supported phrases

| Try saying | Meaning |
| --- | --- |
| 설정이랑 시계 찾아 줘 · Find Settings and Clock | Check both icons on one Home Screen |
| 날씨 보여 줘 · Show Weather | Find one icon |
| 설정 앱 열어 줘 · Open Settings | Propose opening one named app |
| 시계 실행해 줘 · Open Clock | Propose opening Clock |
| 취소 · Cancel · Stop | Discard this phrase |

Find supports one to eight different labels. The vocabulary covers Settings, Clock, Camera, Calculator, Calendar, Weather, Notes, Maps, Photos, App Store, Messages, KakaoTalk and Roborock, including their configured Korean names. Korean `달력` maps to `캘린더`. Choose the vocabulary that matches the labels on the phone. The grammar rejects unsupported actions, repeated targets and compound actions. There is no wake word, continuous session, messaging, setting change or cleaning command. Cancel cannot recall an action from an earlier invocation.

## Execute only on an approved Home Screen

Follow the [window and approval checks](../skills/quietphone/SKILL.md) first. The person connects the intended mirror, approves this window for the requested task and returns to another Mac app. Keep the pointer off the mirror. Check `doctor --json`, `status --json` and `session status --json`. Reads require capture readiness. A tap requires input readiness, a unique icon from `find --exact` and a fresh window check by agent-desktop. Check that the requested language matches the icon.

For an authorized read only, run `quietphone voice --listen --execute` and say “설정이랑 시계 찾아 줘”. Check `data.labels` and `data.verified` in order. A false entry means the icon could not be verified. The reader never changes Home pages to look for an app.

For a separately authorized single open, name the exact icon in advance. For example, `quietphone voice --listen --execute --allow-open 시계` accepts “시계 열어 줘”. Possible pins are `시계`, `설정`, `Clock` and `Settings`. A mismatching pin or a find with a pin stops before accessing the phone. The tap path takes two fresh readings and checks for a new destination such as the stopwatch, alarms controls or a restored Settings About page in another two readings. A successful observation confirms only the expected text. Inspect `delivery` and `effect` even on failure. Never resend after submission, unknown delivery or `retry_safe: false`.

QuietPhone waits for end-of-input finalization and the complete result stream before parsing. Speech recognition can omit words. Execution declines low-confidence speech below 0.60 except for cancellation. A slower local pass may complete a clipped Korean find during preview. For a low-confidence find, it can also restore missing leading labels if the full original list is an exact suffix in the original order. An unknown complete command stays unsupported. Cancellation, a conflicting target or a proposed open cannot supply a repair. Check `data.uncertain` and `data.repaired`. No secondary reading can authorize an action.

## Time it

For a successful microphone plan, `data.voice_ms.audio` is the duration of converted input samples including quiet. `silence` counts trailing quiet samples in milliseconds. `tail` measures elapsed time from receipt of the last above-threshold audio block to final transcription and any preview repair, before serialization. It includes queueing and finalization. This is an estimate of the spoken endpoint. Noise and buffer boundaries affect it. File and text previews have no microphone timer. The microphone times overlap each other and `helper`. Do not add them together.

`data.voice_ms` on accepted plans may include model preparation, finalization (`finish`), optional secondary decoding (`repair`), total helper wall time (`helper`), phrase parsing (`plan`) and the approved operation (`device`). The helper time includes its subprocess and any speaking time. Compilation and the parent CLI startup are outside it. These intervals overlap. The [measurements](performance-0.9.md) cover generated audio. To reproduce previews in a checkout with the Yuna and Samantha voices and ffmpeg installed, run `uv run --locked python scripts/benchmark_voice.py`. It generates temporary synthetic files and uses only `voice --audio`. Add `--extended` for [24 additional examples](performance-0.11.md#speech).
