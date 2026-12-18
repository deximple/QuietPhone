# Compatibility

| Item | This tree | Untested |
| --- | --- | --- |
| OS | macOS 27.2.1 development host | Other macOS releases |
| CPU | arm64 | Intel |
| Python | 3.12.13 via uv | 3.13, 3.14 as the project runtime |
| PyObjC | 13.1 | Other major versions |
| agent-desktop | 1.0.2 help text checked | Future CLIs with different snapshot JSON |
| iPhone | One strict tap verified. Model and iOS version not recorded | Every other model and iOS version |

iPhone Mirroring is an Apple feature with its own regional and account limits. QuietPhone does not restate those as its own support matrix.

SkyLight symbols were loadable on the development host (`SLPSPostEventRecordTo` present). A later OS can remove them. Doctor then reports the library missing, and taps fail closed.

The agent-desktop check, which a tap requires, expects JSON with `data.app`, `data.window.id`, and `data.ref_count == 0`. A different payload is a refusal, not a guess.
