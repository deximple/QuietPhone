# Third-party notices

QuietPhone is MIT licensed. See `LICENSE`.

Upstream layout notes, copyright lines, and the MIT texts for phone-harness and iphone-mirror-mcp are in `NOTICE`.

| Component | How QuietPhone uses it | License |
| --- | --- | --- |
| phone-harness | Event-record layout only. Not vendored. | MIT |
| iphone-mirror-mcp | Event layout, app preparation, PID-directed Unicode and wheel posting reference. Not vendored. | MIT |
| yabai | Named by phone-harness as the source of one flag byte. Not vendored. | MIT |
| agent-desktop | Separate CLI, required for input. Not vendored. | Apache-2.0 |
| PyObjC | Declared dependency on macOS. | MIT |

No phone-harness cloud client, telemetry, or MCP listener is included.
