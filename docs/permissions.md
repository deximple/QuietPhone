# Permissions

Doctor reads preflights. It does not prompt and it does not edit the permission database.

macOS gives these permissions to the app that is responsible for the process, not to the Python binary. From a terminal that is the terminal app. From an agent app it is that app. The same command can be allowed in one and refused in the other, so run `doctor` in the place where the agent will run.

Minimum grants, both on that app:

| Permission | Why |
| --- | --- |
| Screen Recording | Capture one mirror window for OCR |
| Accessibility | agent-desktop snapshot, and the post-event preflight on this OS |

QuietPhone does not request Full Disk Access, Input Monitoring, or Automation permissions.

`observation_ready` needs macOS, Python 3, PyObjC, Screen Recording, a running mirror process, and a working pointer hit test. When agent-desktop is installed, Accessibility is also required for its window check. A failed helper check stops the read.

Check `data.checks.pointer_hit_test` in `doctor --json`. If the current focus or window under the pointer cannot be determined, parallel commands stop.

`input_ready` also needs Accessibility, the post-event preflight, a loadable SkyLight tap symbol, agent-desktop on `PATH`, and an interpreter path outside temporary directories. `tap` uses that same set. Accessibility false makes `input_ready` false and submits nothing.

`device_verified` stays false until a separate hardware run records it. Doctor does not set it.

`ready` is the same boolean as `input_ready`. It is not proof of a device.

On an unsupported host, or when SkyLight, agent-desktop, or the mirror process is missing, `input_ready` is false.

A grant to a terminal or agent app covers everything that app runs, not only QuietPhone. Remove it in System Settings, Privacy & Security, when you no longer need it.

## QuietPhone.app

The [Mac companion](live.md) runs its own `doctor`. A terminal and the app may receive different grants. Choose **iPhone 연결** to inspect Screen Recording, Accessibility and agent-desktop separately. The person must approve any missing permissions in System Settings. After a requested restart, reopen the app and check again. The app requests microphone access only after a user starts voice.

## Optional microphone

Among CLI commands, only `voice --listen` requests microphone access. Run `voice --check` to check the local dictation language first. Text and local file previews need no microphone or mirror approval. An authorized voice action still requires the full [device checks](voice.md#execute-only-on-an-approved-home-screen). No permission is granted by a spoken command.
