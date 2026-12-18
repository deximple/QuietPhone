<div align="center">

<img src="docs/images/icon.svg" width="112" height="112" alt="">

# QuietPhone

**Mac 仍然归你。智能体得到一部 iPhone。**

一个命令行工具，让本地 AI 智能体通过 iPhone 镜像读取并轻点 iPhone，
而你可以继续在别的 App 里打字。如果做不到不打扰你，它就拒绝执行。

[![CI](https://img.shields.io/github/actions/workflow/status/deximple/QuietPhone/test.yml?branch=main&style=flat-square&label=CI)](https://github.com/deximple/QuietPhone/actions/workflows/test.yml)
![alpha](https://img.shields.io/badge/status-alpha-111?style=flat-square)
![macOS 27](https://img.shields.io/badge/macOS-27%20tested-111?style=flat-square&logo=apple&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12-111?style=flat-square&logo=python&logoColor=white)
[![MIT](https://img.shields.io/badge/license-MIT-111?style=flat-square)](LICENSE)

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · **简体中文** · [Español](README.es.md)

<a href="#安装"><img src="https://img.shields.io/badge/%E5%BC%80%E5%A7%8B%E4%BD%BF%E7%94%A8-%E5%AE%89%E8%A3%85%20QuietPhone-0A84FF?style=for-the-badge&logo=apple&logoColor=white" alt="开始使用：安装 QuietPhone"></a>

<br>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/run-dark.svg">
  <img src="docs/images/run-light.svg" width="760" alt="一次 5.29 秒的实测记录：全部 742 个采样中用户的 App 始终在前台，其中 75 个采样里指针在移动，镜像获得焦点的采样为 0，一次轻点让手机从 taps 0 变为 taps 1">
</picture>

<sub>这是测量结果，不是示意图。它取自真实 iPhone 上的一次运行记录。一次运行不代表成功率。</sub>

</div>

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

## 它做什么

|  |  |
|---|---|
| **在后台轻点** | 按窗口 ID 向镜像窗口发送一次带位置的按压。不会把窗口调到前台，不移动你的指针，不用你的键盘输入，也不使用剪贴板。 |
| **给你让路** | 如果镜像占用了前台或键盘，或者你的指针停在手机窗口上，它会停下，什么都不发送。 |
| **只按你点名的** | `tap --text "Allow"` 需要一个恰好是“Allow”的标签，不会去按“Don't Allow”。出现两个匹配时直接拒绝，不做猜测。 |
| **知道多少说多少** | 轻点的结果是 `submitted`，不是“完成”。手机是否变化要另外用 `verify` 确认。送达情况不明时如实报告为未知，绝不重发。 |
| **留在你的 Mac 上** | OCR 在本机运行。没有云端，没有遥测，不需要模型 API 密钥。截取的画面在命令返回前删除。 |

## 实际效果

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/session-dark.svg">
    <img src="docs/images/session-light.svg" width="760" alt="三条命令及其输出。对 Next 的 parallel 轻点在其他 Mac App 仍在使用时提交。verify 找到了标签 count 24。strict 轻点因为 Mac 刚被使用而以 HUMAN_ACTIVE 被拒绝。">
  </picture>
</p>

1. **轻点** — 智能体按下手机上的 `Next`。你继续打字。镜像窗口留在后面。
2. **确认** — 它重新读取屏幕并找到新的标签。在此之前，轻点不算完成。
3. **让路** — 在 strict 模式下，你使用 Mac 时它不会轻点。它会说明原因并停下。

<sub>命令和输出都是真实的。手机是画出来的，不是照片：不保留任何真实手机的截图。</sub>

## 一次轻点的过程

1. **查看** — `quietphone find "Settings"` 只截取镜像窗口，并返回匹配的标签。屏幕上的其他内容不会返回。
2. **检查** — 在任何输入之前，它确认只有一个镜像窗口、你已批准该窗口、屏幕内容无害，并且你没有在使用手机。
3. **轻点** — 它告知镜像 App 已激活，按一次，再告知它已取消激活。你的前台 App 和键盘不会变化，这一点在之前、期间和之后都会检查。
4. **确认** — `quietphone verify --text "General"` 重新读取屏幕，告诉你变化是否出现。

你先用 `session confirm` 批准窗口。批准有效 15 分钟，窗口移动或镜像重启后即失效。

## 安装

**要求：** 一台能运行 iPhone 镜像的 Mac、[uv](https://docs.astral.sh/uv/) 和 Python 3.12。在 Apple 芯片的 macOS 27 上开发和测试。

```bash
git clone https://github.com/deximple/QuietPhone.git
cd QuietPhone
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv python install 3.12
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv sync --all-groups --python 3.12
npm install -g agent-desktop
uv run quietphone doctor
```

- [agent-desktop](https://github.com/vercel-labs/agent-desktop) 是一个单独的程序，用来确认窗口。轻点需要它，读取不需要。
- macOS 会请求**屏幕录制**和**辅助功能**权限。权限属于运行命令的 App（例如你的终端或智能体 App），而不是 Python。见 [docs/permissions.md](docs/permissions.md)。
- 目前还不支持通过 `pipx` 或 Homebrew 安装。

## 快速开始

请自己打开 iPhone 镜像并连接手机。QuietPhone 不会启动它、重新连接或解锁。

```bash
uv run quietphone status                      # 是否恰好有一个镜像窗口？
uv run quietphone session confirm             # 批准该窗口 15 分钟
uv run quietphone find "Settings"             # 读取
uv run quietphone tap --text "Settings"       # 轻点，strict 模式
uv run quietphone verify --text "General"     # 手机变了吗？
```

任何命令加上 `--json` 都会得到稳定的结果对象。加上 `--mode parallel`，它运行时你可以继续在其他 App 中工作。

## 命令

| 命令 | 作用 | 是否发送输入 |
|---|---|---|
| `doctor` | 检查 Mac：权限、辅助程序、指针命中测试 | 否 |
| `status` · `inspect` | 查找镜像窗口。从不输出屏幕文字 | 否 |
| `session confirm` · `status` · `clear` | 批准、检查或取消目标窗口 | 否 |
| `find TEXT` | 列出包含该文字的标签 | 否 |
| `verify --text TEXT` | 回答某个标签是否在屏幕上 | 否 |
| `wait --text TEXT` | 等待某个标签，最长 30 秒 | 否 |
| `tap --text TEXT` | 按下恰好是该文字的那一个标签 | **是，一次** |
| `focus-test` | 对焦点和指针采样 | 否 |
| `skill install` | 复制智能体技能。不加 `--apply --dest` 时只是演练 | 否 |

输入文字、滚动、轻扫、拖移、按键、截图、启动镜像、解锁以及剪贴板都会返回 `UNSUPPORTED_ACTION`。它们不会被伪装实现，也没有切到前台的后备方案。

## 两种模式

|  | `strict`（默认） | `parallel`（实验性） |
|---|---|---|
| 你正在另一个 App 中打字或移动指针 | 拒绝 | 继续 |
| 你的指针停在手机窗口上 | 拒绝 | 拒绝 |
| 镜像占用了前台或键盘 | 拒绝 | 拒绝 |
| 无法判断指针下面是哪个窗口 | 拒绝 | 拒绝 |
| 读取屏幕期间 | 使用系统空闲时间 | 大约每 40 ms 对焦点和指针采样一次 |

一条命令执行期间只要发现过一次冲突，在该命令内就一直有效。采样之间有间隔，所以每个结果都带有 `sampling_is_not_a_guarantee: true`。

## 它何时拒绝

每次拒绝都带有 `code`。除非表中另有说明，否则不会发送任何输入。

| 代码 | 原因 | 怎么办 |
|---|---|---|
| `HUMAN_ACTIVE` | 你正在使用 Mac（strict），或者你的指针停在手机窗口上 | 把指针移到别的 App，或者暂停一下 |
| `FOCUS_CHANGED` · `POINTER_CHANGED` | 检查期间焦点或指针发生了变化 | 重新查看。如果 `delivery` 是 `submitted`，先检查手机 |
| `ACTIVITY_UNKNOWN` | 无法判断指针下面是哪个窗口 | 运行 `doctor` |
| `TARGET_NOT_FOUND` | 没有可信的标签恰好是该文字 | 从 `find` 的结果中复制标签 |
| `TARGET_AMBIGUOUS` | 该标签出现了不止一次 | 换到它只出现一次的屏幕 |
| `TARGET_CHANGED` | 两次读取之间屏幕变了 | 重新查看 |
| `SENSITIVE_SCREEN` | 屏幕上出现了密码、PIN、通行密钥、付款或类似字样 | 请自己离开该屏幕 |
| `MIRROR_NOT_CONNECTED` · `MIRROR_NOT_RUNNING` | 镜像已暂停、中断或关闭 | 请自己重新连接 |
| `DEVICE_IDENTITY_UNVERIFIED` | 该窗口没有当前有效的批准 | `session confirm` |
| `DELIVERY_UNKNOWN` | 按压可能已经落下。**这是唯一可能已发送输入的情况** | 先 `verify`，再做别的。不要再次轻点 |
| `HOST_FAILURE` | 某个 macOS 调用或 agent-desktop 失败 | 运行 `doctor` |

退出码：`0` 完成，`2` 用法错误，`3` 已拒绝，`4` 未找到或没有镜像，`5` 有歧义，`6` 送达或效果未知。

## 在真实 iPhone 上的验证

2026-12-18，在 macOS 27.2.1 上，针对带轻点计数器的合成页面进行。记录在 [docs/evidence](docs/evidence/2026-12-18)。

| 检查项 | 结果 |
|---|---|
| parallel 模式连续轻点十次 | 十次都改变了手机，每次计数加一。后六次进行时有人在其他 App 中工作 |
| strict 模式 | 安静时刻的两次轻点改变了手机。有人工作时的六次尝试都以 `HUMAN_ACTIVE` 被拒绝，手机没有被触碰 |
| 有人工作时的 parallel 轻点 | 手机从 `taps 0` 变为 `taps 1`。页首的图就是这次运行 |
| 人的指针停在手机窗口上 | `find`、`verify` 和轻点的预检查都以 `HUMAN_ACTIVE` 拒绝。指针离开后读取恢复正常 |
| 真实控件 | `tap --text "data:"` 打开了 Safari 的地址栏 |
| 镜像占用前台或键盘 | 十二次运行、53,003 个独立采样中为 0 |
| 重复轻点 | 没有。计数器从未跳号 |
| 使用当前的轻点流程 | 17 次轻点中 17 次改变了计数器 |
| **在此之前** | **5 次中 3 次。** 镜像真正激活过之后的第一次按压有效。第二次和第三次已提交，但没有任何效果。`tap` 没有声称成功，`verify` 报告了这一点 |

正是这次失败，让轻点现在会先告知镜像 App 它已激活，两个上游项目也是这样做的。在一部手机上的十七次轻点不是成功率。轻点的只有 Safari 中的合成测试页面，不是真实 App。没有记录 iOS 版本和手机型号。见 [docs/verification.md](docs/verification.md)。

## 隐私与安全

- 没有网络请求、遥测或模型 API 密钥。OCR 在 Mac 上运行。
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

- 只有一种手势：轻点文字标签。不支持输入文字、滚动或只有图标的按钮。
- 轻点可能已提交却没有效果。请务必 `verify`。
- 在真实手机上只轻点过 Safari 中的合成测试页面。真实 App 还没有。
- 屏幕文字按英语和韩语识别。包括中文在内的其他语言的标签没有试过，可能找不到。
- parallel 模式是实验性的。默认是 strict。
- 焦点是采样得到的，不是持续监视。比采样间隔更短的变化可能被漏掉。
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
