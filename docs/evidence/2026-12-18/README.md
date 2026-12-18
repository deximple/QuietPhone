# Records from 2026-12-18

Real-device runs on one Mac (macOS 27.2.1) and one iPhone, against a synthetic page that counts taps. No screen text, window title, or coordinate of anything but the synthetic page is stored.

| File | What it is | Tap sequence |
| --- | --- | --- |
| `01-strict.json` | One strict tap through the hardware test | before the prepare step |
| `02-parallel.json` | One parallel tap through the hardware test | before the prepare step |
| `03-parallel-while-working.json` | One parallel tap while a person worked | before the prepare step |
| `04-yield-to-pointer.json` | A person's pointer on the phone window. No input sent | none |
| `05-second-tap-no-effect.json` | An ordinary `tap`. Submitted, phone unchanged | before the prepare step |
| `06-third-tap-hold-only-no-effect.json` | The same with a 50 ms hold. Submitted, phone unchanged | hold only |
| `07-tap-with-prepare.json` | The same screen with the prepare and release steps. Phone changed | current |
| `08-two-taps-in-a-row.json` | Two ordinary taps in a row while a person worked. Both changed the phone | current |
| `09-parallel-while-working.json` | One parallel tap through the hardware test while a person worked. The README figure is drawn from this file | current |
| `10-second-tap.json` | The next tap on the same page. Phone changed | current |
| `11-four-taps-in-a-row.json` | Taps 1 to 4 of ten in a row on a counter page that cycles. All changed the phone | current |
| `12-six-more-taps-in-a-row.json` | Taps 5 to 10 of the same ten, while a person worked. All changed the phone | current |
| `13-strict-taps-and-refusals.json` | Strict mode: two taps in quiet moments changed the phone, six attempts while a person worked were refused | current |

`independent_observer` is a separate process that sampled the front process, the keyboard owner, and the pointer every few milliseconds. `quietphone_record` is what the hardware test wrote. `commit` reads `b88856b-dirty` because the runs used the working tree that became the first public commit.

Runs 03, 09 and 10 reuse one page: it was reloaded between runs, so the run id repeats.

The pages for runs 11 to 13 were loaded by a QA harness that is not part of QuietPhone. QuietPhone itself tapped Safari's address bar open (`tap --text "data:"`), and the harness then sent the address as keys to the mirror process only.
