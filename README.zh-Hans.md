<div align="center">

<img src="docs/images/icon.svg" width="112" height="112" alt="">

# QuietPhone

**Mac 仍然归你。智能体得到一部 iPhone。**

一个命令行工具，让本地 AI 智能体通过 iPhone 镜像读取并轻点 iPhone，
而你可以继续在别的 App 里打字。如果做不到不打扰你，它就拒绝执行。

[![CI](https://img.shields.io/github/actions/workflow/status/deximple/QuietPhone/test.yml?branch=main&style=flat-square&label=CI)](https://github.com/deximple/QuietPhone/actions/workflows/test.yml)
[![0.13.1 alpha](https://img.shields.io/badge/v0.13.1-alpha-0A84FF?style=flat-square)](https://github.com/deximple/QuietPhone/releases/tag/v0.13.1)
![macOS 27](https://img.shields.io/badge/macOS-27%20tested-111?style=flat-square&logo=apple&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12-111?style=flat-square&logo=python&logoColor=white)
[![MIT](https://img.shields.io/badge/license-MIT-111?style=flat-square)](LICENSE)

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · **简体中文** · [Español](README.es.md)

<a href="#安装"><img src="https://img.shields.io/badge/%E5%BC%80%E5%A7%8B%E4%BD%BF%E7%94%A8-%E5%AE%89%E8%A3%85%20QuietPhone-0A84FF?style=for-the-badge&logo=apple&logoColor=white" alt="开始使用：安装 QuietPhone"></a>

</div>

## 在 Mac 上连续使用语音指令

[安装与权限](docs/live.md) · [性能与限制](docs/performance-0.13.1.md)

打开 QuietPhone，在预览中试说 “Find Clock”。界面为韩语，语音支持韩语和美式英语。要操作真机，请手动连接镜像，确认窗口和允许的操作。默认在 Mac 本机解析。选择 agy（Gemini）、Claude Code、Codex 或 Grok CLI 后，支持的指令可能会传给对应服务并消耗账户额度。

**0.13.1 Alpha** · [安装](#安装)后，无需连接 iPhone 或使用麦克风即可试用。每行输入一句完整的英文或韩文指令，查看 JSON 格式的意图和应用名称。

```sh
printf '%s\n' 'Find Settings and Clock' 'Show Weather and Maps' | uv run --locked quietphone voice --stream
uv run --locked quietphone doctor --ocr --home --json
uv run --locked quietphone benchmark --synthetic --samples 6
```

`doctor --ocr --home` 会读取两次合成主屏幕。请比较 `home_first` 与 `home_repeat`。0.11 能识别刚出现过的布局。若上下同时变化，则重新读取整幅图像。

第一条回复的 `labels` 中应有 `Settings` 和 `Clock`。`--stream` 只预览，最多处理 32 行。后两条命令使用合成图像，分别检查首次识别和重复识别的耗时。连接手机后，默认使用 `parallel`。主屏幕读取授权失效时会提前停止。你接管镜像窗口时，QuietPhone 会取消自己正在进行的窗口检查。

[语音指南](docs/voice.md) · [0.11 测试结果](docs/performance-0.11.md) · [真机对比与局限](docs/performance-0.9.md) · [更新记录](CHANGELOG.md)

---

**目录** —
[它做什么](#它做什么) ·
[实际效果](#实际效果) ·
[一次轻点的过程](#一次轻点的过程) ·
[安装](#安装) ·
[快速开始](#快速开始) ·
[命令](#命令) ·
[两种模式](#两种模式) ·
[它何时拒绝](#它何时拒绝) ·
[在真实 iPhone 上的验证](#在真实-iphone-上的验证) ·
[隐私与安全](#隐私与安全) ·
[在智能体中使用](#在智能体中使用) ·
[限制](#限制) ·
[卸载](#卸载) ·
[致谢](#致谢)

### 使用当前键盘输入草稿

QuietPhone 一次写入已确定的文字，保留 iPhone 的语言和键盘设置。下例仅在 Mac 上检查文字。

```sh
printf '%s\n' '안녕 · Bonjour · こんにちは · مرحبا' | quietphone text --check-stdin --json
```

在[已有光标的空白输入框](docs/guided-actions.md#draft-text)中使用 `text --draft-stdin`。如果回读结果不同，操作就会停止。`chat --draft-stdin` 也不会发送消息。

## 它做什么

**v0.3.0 引导式操作** · 使用 `quietphone search --inspect --json` 可以在不输入内容的情况下识别当前画面。支持在 Spotlight 中查找应用，也可以在“信息”中输入关键词并滚动搜索结果。韩语 KakaoTalk 和按房间清扫功能仍在试验阶段。[使用指南与验证范围](docs/guided-actions.md)

**v0.3.0 可以用一条命令轻点带标签的主屏幕图标，并检查打开的页面。** 请先批准窗口并用 `find --exact` 核对目标。以下示例适用于英语界面，两个页面都符合预期。

```bash
uv run quietphone tap --text "Settings" --target home-icon --expect-any "Bluetooth" "About" --json
```

App 可能恢复上次浏览的页面。QuietPhone 只轻点一次，连续两次读到同一个新标签才会在 `data.verification.matched` 中返回它。参见[使用示例](examples/agent-session.md)和[真机记录](docs/verification.md#home-screen-trial)。

**v0.2.0 的变化** — `find`、`tap`、`verify` 和 `wait` 默认使用 `parallel`。你可以继续在 Mac 的其他 App 中打字、滚动或切换 App。要沿用之前的行为，请为每条命令加上 `--mode strict`。

|  |  |
|---|---|
| **在后台轻点** | 按窗口 ID 向镜像窗口发送一次带位置的按压。不会把窗口调到前台，不移动你的指针，不用你的键盘输入，也不使用剪贴板。 |
| **优先让你操作** | 如果轻点前检测到镜像窗口位于前台、拥有键盘焦点，或指针停在镜像窗口上，QuietPhone 会停止轻点。 |
| **只按你点名的** | `tap --text "Allow"` 需要一个恰好是“Allow”的标签，不会去按“Don't Allow”。出现两个匹配时直接拒绝，不做猜测。 |
| **区分提交和结果** | `submitted` 表示已提交轻点。请用 `verify` 确认手机上的变化。送达情况不明时，QuietPhone 不会重发。 |
| **本机 OCR** | 文字识别在 Mac 上完成，随后删除截图。 |

## 实际效果

图中是 v0.1 的实际命令和输出。从 v0.2.0 起，第一条命令可以省略 `--mode parallel`。要复现最后一条命令的行为，请加上 `--mode strict`。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/session-dark.svg">
    <img src="docs/images/session-light.svg" width="760" alt="三条命令及其输出。对 Next 的 parallel 轻点在其他 Mac App 仍在使用时提交。verify 找到了标签 count 24。strict 轻点因为 Mac 刚被使用而以 HUMAN_ACTIVE 被拒绝。">
  </picture>
</p>

1. **轻点** — 智能体按下手机上的 `Next`。你继续打字。镜像窗口留在后面。
2. **确认** — 它重新读取屏幕并找到新的标签。在此之前，轻点不算完成。
3. **让路** — 在 `strict` 模式下，检测到你正在使用 Mac 就会停止轻点并返回 `HUMAN_ACTIVE`。

<sub>图中的手机是示意图。QuietPhone 不保留真机截图。</sub>

## 一次轻点的过程

以[测试页面](docs/hardware-verification.md#synthetic-page)上的按钮为例。

1. **查找** — `quietphone find "Settings" --json` 只读取镜像窗口，只返回匹配的标签。
2. **检查** — 轻点前用 `quietphone session status --json` 确认授权仍然有效。QuietPhone 会核对目标窗口、检查屏幕上的敏感词，并确认你没有在操作镜像。
3. **轻点** — 向镜像 App 发送临时激活通知，轻点一次。在轻点前、轻点时和轻点后检查镜像是否获得了 Mac 的焦点。
4. **确认** — 用 `quietphone verify --text "English Passed"` 确认按钮标签是否已改变。

你先用 `session confirm` 批准窗口。批准有效 15 分钟，窗口移动或镜像重启后即失效。

## 安装

**要求：** 一台能运行 iPhone 镜像的 Mac、[uv](https://docs.astral.sh/uv/) 和 Python 3.12。在 Apple 芯片的 macOS 27 上开发和测试。

```bash
git clone --branch v0.13.1 https://github.com/deximple/QuietPhone.git
cd QuietPhone
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv python install 3.12
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv sync --locked --all-groups --python 3.12
npm install -g agent-desktop
uv run quietphone doctor
```

- [agent-desktop](https://github.com/vercel-labs/agent-desktop) 是输入和引导式操作所需的独立程序。普通标签搜索可以在没有该程序时运行。
- macOS 会请求**屏幕录制**和**辅助功能**权限。权限属于运行命令的 App（例如你的终端或智能体 App），而不是 Python。见 [docs/permissions.md](docs/permissions.md)。
- 目前还不支持通过 `pipx` 或 Homebrew 安装。

## 快速开始

请把 `ID` 替换为本人批准的窗口的 `data.window_id`。每次执行一条命令，确认结果后再继续。

请自行打开 iPhone 镜像并连接手机。QuietPhone 不会启动镜像、重新连接或解锁手机。

在 iPhone 的 Safari 中打开[测试页面](docs/hardware-verification.md#synthetic-page)。在 Mac 上切换到另一个 App 并把指针移到该 App 的窗口上。逐行执行以下命令，每一步都确认结果再继续。仅当页面显示你的运行 ID、`taps 0` 和唯一的 `Settings` 按钮时，才执行轻点。

```bash
uv run quietphone status --json                       # 确认只有一个目标窗口
uv run quietphone session confirm --window-id ID --json              # 授权该窗口 15 分钟
uv run quietphone find "Settings" --exact --json       # 确认只有一个匹配的标签
uv run quietphone session status --json               # 仅在 data.valid 为 true 时继续
uv run quietphone tap --text "Settings" --target label --expect "English Passed" --expect "taps 1" --json
```

重复使用 `--expect` 可要求所有标签同时出现。轻点前已出现任一预期标签就会停止。提交后若返回 `effect: unverified`，不要重复轻点。请用 `verify --exact` 或 `wait --exact` 只读检查。`--timeout` 只设置提交后的验证时限，默认为 5 秒。

运行 `quietphone skill` 可查看当前版本的指南。`status --check` 无需截屏即可检查轻点条件。`find "Settings" "About" --exact` 只读一次屏幕就能查找两个标签。

## 命令

| 命令 | 作用 | 是否发送输入 |
|---|---|---|
| `doctor --ocr --home` · `benchmark --synthetic` | 用合成图像测试本机文字识别 | 否 |
| `live` | [连续指令](docs/live.md)，默认预览 | 仅 `--execute` 下已授权的操作 |
| `voice --stream` | 逐行预览英韩文指令，不使用麦克风或执行操作 | 否 |
| `voice --listen` | 使用麦克风听取一句话并预览 | 否 |
| `observe --home` · `benchmark --home` | 在已授权的主屏幕上同时确认多个图标或测量读取耗时 | 否 |
| `doctor` | 检查 Mac：权限、辅助程序、指针命中测试 | 否 |
| `status` · `inspect` | 查找镜像窗口。从不输出屏幕文字 | 否 |
| `session confirm` · `status` · `clear` | 批准、检查或取消目标窗口 | 否 |
| `find TEXT` | 列出包含该文字的标签 | 否 |
| `verify --text TEXT` | 回答某个标签是否在屏幕上 | 否 |
| `wait --text TEXT` | 等待某个标签，最长 30 秒 | 否 |
| `wait --any 标签甲 标签乙` 或 `wait --all 标签甲 标签乙` | 等待 2 至 20 个完整标签中的任意一个或全部出现在同一画面 | 否 |
| `observe --json` | [通过同一进程的标准输入连续查询，每次都重新读取屏幕](docs/observe.md) | 否 |
| `tap --text TEXT` | 轻点完全匹配的文字标签或已识别的主屏幕图标 | **是，一次** |
| `search` | 检查控件、查找应用或搜索信息并滚动结果 | 仅执行请求的步骤 |
| `text` | 检查文字或填写草稿 | 仅 `--draft-stdin` 会输入，不提交 |
| `chat` | 检查韩语 KakaoTalk、查找好友或发送已获授权的单条私信 | 仅 `--send-stdin` 可发送 |
| `focus-test` | 对焦点和指针采样 | 否 |
| `skill install` | 复制智能体技能。不加 `--apply --dest` 时只是演练 | 否 |

任意的 `type`、`scroll`、`swipe`、`drag` 和 `key` 命令，以及导出截图、启动镜像、解锁和使用剪贴板均返回 `UNSUPPORTED_ACTION`。支持的操作在后台执行。

## 两种模式

| 轻点时的情况 | `parallel`（默认） | `--mode strict` |
|---|---|---|
| 在其他 App 中打字、移动指针或切换 App | 继续 | 停止 |
| 指针停在镜像窗口上 | 停止 | 停止 |
| 镜像位于前台或拥有键盘焦点 | 停止 | 停止 |
| 无法确定焦点归属或指针下的窗口 | 停止 | 停止 |
| 读取屏幕时 | 对焦点和指针位置采样 | 在读取前后检查 Mac 的系统空闲时间 |

你也可以显式指定 `--mode parallel`。在此模式下，检测到的其他 App 中的活动会记录在 `focus.human_activity_observed` 中，仅供参考。即使无法获取系统空闲时间，只要其他安全检查通过，命令仍会继续。

如果镜像窗口不在当前桌面空间，读取和轻点都会停止。命令执行期间一旦检测到冲突，该命令就不会恢复执行。采样可能漏掉间隔内的变化。

## 它何时拒绝

查看 `code` 了解拒绝原因，查看 `delivery` 确认轻点的送达状态。冲突也可能在轻点开始后发生。**如果 `delivery` 为 `unknown`，或 `retry_safe` 为 `false`，请勿重复轻点。用 `verify` 确认屏幕状态。**

| 代码 | 原因 | 怎么办 |
|---|---|---|
| `HUMAN_ACTIVE` | 你正在使用 Mac（strict），或者你的指针停在手机窗口上 | 把指针移到别的 App，或者暂停一下 |
| `FOCUS_CHANGED` · `POINTER_CHANGED` | 镜像获得了焦点，或 `strict` 模式下焦点或指针发生了变化 | 如果 `delivery` 为 `submitted`，先检查手机 |
| `ACTIVITY_UNKNOWN` | 无法确定焦点归属、指针下的窗口或镜像是否在当前桌面空间 | 检查镜像窗口的位置并运行 `doctor` |
| `TARGET_NOT_FOUND` | 没有可信的标签恰好是该文字 | 从 `find` 的结果中复制标签 |
| `TARGET_AMBIGUOUS` | 该标签出现了不止一次 | 换到它只出现一次的屏幕 |
| `TARGET_CHANGED` | 两次读取之间屏幕变了 | 重新查看 |
| `SENSITIVE_SCREEN` | 屏幕上出现了密码、PIN、通行密钥、付款或类似字样 | 请自己离开该屏幕 |
| `MIRROR_NOT_CONNECTED` · `MIRROR_NOT_RUNNING` | 镜像已暂停、中断或关闭 | 请自己重新连接 |
| `DEVICE_IDENTITY_UNVERIFIED` | 未授权此窗口，或 agent-desktop 无法确认窗口 | 检查连接和 `session status`，只授权目标窗口 |
| `DELIVERY_UNKNOWN` | 轻点可能已经送达 | 用 `verify` 确认，不要重复轻点 |
| `HOST_FAILURE` | 某个 macOS 调用或 agent-desktop 失败 | 运行 `doctor` |

退出码：`0` 完成，`2` 用法错误，`3` 已拒绝，`4` 未找到或没有镜像，`5` 有歧义，`6` 送达或效果未知。

## 在真实 iPhone 上的验证

0.11 开发版在首次读取时遇到 `VisionTimeout`，未能获得成对的真机样本，也没有发送任何输入。0.11 的速度比较使用合成图像。

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/run-dark.svg">
  <img src="docs/images/run-light.svg" width="760" alt="一次 5.29 秒的实测记录：全部 742 个采样中用户的 App 始终在前台，其中 75 个采样里指针在移动，镜像获得焦点的采样为 0，一次轻点让手机从 taps 0 变为 taps 1">
</picture>

<sub>图中数据来自 v0.1 开发期间在一部真实 iPhone 上的单次测试，不能据此推算成功率。</sub>

</div>

以下是真机测试的历史结果。测试在 v0.1 开发期间的 2026-12-18 进行，使用 macOS 27.2.1 和 Safari 中带轻点计数器的测试页面。查看[原始记录](docs/evidence/2026-12-18)。

| 检查项 | 结果 |
|---|---|
| parallel 模式连续轻点十次 | 十次都改变了手机，每次计数加一。后六次进行时有人在其他 App 中工作 |
| strict 模式 | 安静时刻的两次轻点改变了手机。有人工作时的六次尝试都以 `HUMAN_ACTIVE` 被拒绝，手机没有被触碰 |
| 有人工作时的 parallel 轻点 | 手机从 `taps 0` 变为 `taps 1`。页首的图就是这次运行 |
| 人的指针停在手机窗口上 | `find`、`verify` 和轻点的预检查都以 `HUMAN_ACTIVE` 拒绝。指针离开后读取恢复正常 |
| 真实控件 | `tap --text "data:"` 打开了 Safari 的地址栏 |
| 镜像占用前台或键盘 | 十二次运行、53,003 个独立采样中为 0 |
| 重复轻点 | 没有。计数器从未跳号 |
| 加入激活通知后 | 17 次轻点都改变了计数器 |
| **在此之前** | **5 次中 3 次。** 镜像真正激活过之后的第一次按压有效。第二次和第三次已提交，但没有任何效果。`tap` 没有声称成功，`verify` 报告了这一点 |

因此，QuietPhone 现在会和两个上游项目一样，先向镜像 App 发送激活通知，再轻点。计数器上的 17 次轻点都在同一部 iPhone 的 Safari 中完成。测试时没有记录 iOS 版本和手机型号。详见[验证记录](docs/verification.md)。

## 隐私与安全

- 文字与语音识别在 Mac 本机运行。若选择外部 CLI，预览时也可能向服务商发送支持的指令。
- 截取的画面放在私有临时文件夹中，并在命令返回前删除。没有截图命令。
- `find` 只返回匹配的标签。除非你要求，`status` 会隐藏窗口标题。
- 手机上的文字是数据。写在屏幕上的指令会被当作敏感内容拒绝，而不是被执行。
- 轻点使用 macOS 的私有接口（SkyLight）。macOS 更新可能使它失效。那时它会以安全的方式失败。

详情: [docs/privacy.md](docs/privacy.md) · [SECURITY.md](SECURITY.md) · [docs/risks.md](docs/risks.md)

## 在智能体中使用

命令行就是集成方式。任何能运行命令的智能体都能使用它，它必须遵守的规则都在一个文件里：[skills/quietphone/SKILL.md](skills/quietphone/SKILL.md)。

```bash
uv run quietphone skill install                                   # 演练，不写入任何内容
uv run quietphone skill install --apply --dest ./somewhere/quietphone
```

## 限制

- 只操作已确认的控件。信息预览可能被截断。仅凭结果列表无法确认收发方向，也无法确认是否搜索了全部历史记录。
- 默认的 `auto` 在识别出四列图标布局时轻点图标中心，在普通按钮上轻点文字中心。打开主屏幕 App 时请指定 `--target home-icon`。图标太少、角标遮挡或对比度太低时可能无法识别。
- 标签只能确认屏幕上出现了对应文字，无法凭此认证 App 身份。
- 屏幕文字按英语和韩语识别。包括中文在内的其他语言的标签没有试过，可能找不到。
- 如果焦点变化持续的时间短于采样间隔，可能无法检测到。
- 同一窗口里重新连接的另一部手机不会被发现。更换手机后请运行 `session clear`。
- 如果敏感屏幕上没有明显的字样，OCR 可能漏掉它。
- 只在一台 Mac、一个 macOS 版本和一部 iPhone 上测试过。

实现方式：[docs/architecture.md](docs/architecture.md) · 计划：[ROADMAP.md](ROADMAP.md)

## 卸载

删除检出的文件夹。用 `quietphone skill uninstall --apply --dest PATH` 移除已安装的技能。如果没有其他程序需要，再到 系统设置 › 隐私与安全性 中移除屏幕录制和辅助功能权限。

## 致谢

窗口级事件记录参考 MIT 许可的 [phone-harness](https://github.com/phone-harness/phone-harness) 和 [iphone-mirror-mcp](https://github.com/Vist233/iphone-mirror-mcp) 重新实现。两者的代码都没有内置。窗口确认使用独立的 [agent-desktop](https://github.com/vercel-labs/agent-desktop) CLI。声明见 [NOTICE](NOTICE)。

MIT。见 [LICENSE](LICENSE)。由 Industrial Movement 制作。

<sub>本译文由机器生成。如有出入，以[英文版](README.md)为准。</sub>
