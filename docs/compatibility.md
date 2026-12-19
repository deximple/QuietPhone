# Compatibility

| Item | This tree | Untested |
| --- | --- | --- |
| OS | macOS 27.2.1 development host | Other macOS releases |
| CPU | arm64 | Intel |
| Python | 3.12.13 via uv | 3.13, 3.14 as the project runtime |
| PyObjC | 13.1 | Other major versions |
| agent-desktop | 1.0.2 confirmed a connected mirror | Future CLIs with different snapshot JSON |
| iPhone | [v0.1 hardware records](verification.md) include 17 counter changes after adding mirror preparation, across strict and parallel modes. Model and iOS version not recorded | Other apps, models, and iOS versions |
| Home Screen | One approved Korean Settings trial during v0.3 development and read-only checks on an approved grid for v0.9. Labeled icons in a four-column portrait layout | Other layouts and icon styles |
| Speech | Apple silicon, macOS 27.2.1, Swift 6.4.2, installed ko_KR and en_US dictation models, generated voices | Physical microphone, macOS 26 runtime and other speakers |
| Screen text | Read by Vision as English and Korean | Labels in any other language |

iPhone Mirroring is an Apple feature with its own regional and account limits. QuietPhone does not restate those as its own support matrix.

SkyLight symbols were loadable on the development host (`SLPSPostEventRecordTo` present). A later OS can remove them. Doctor then reports the library missing, and taps fail closed.

The agent-desktop check, which a tap requires, expects JSON with `data.app`, `data.window.id`, and `data.ref_count == 0`. A different payload is a refusal, not a guess.

## Guided actions

The supported layouts are intentionally narrow. Real development checks included Korean iPhone Spotlight, a measured top app result, a Korean room selector and an app authentication keypad. Messages result scrolling and the KakaoTalk send path have automated fixtures. The [verification notes](verification.md) separate hardware evidence from simulated steps. No iOS version, model or account is inferred from the mirror.
