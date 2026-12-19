<div align="center">

<img src="docs/images/icon.svg" width="112" height="112" alt="">

# QuietPhone

**맥은 그대로 두고, 에이전트만 아이폰을 씁니다.**

로컬 AI 에이전트가 iPhone Mirroring으로 아이폰을 읽고 누르는 명령줄 도구입니다.
그동안 사람은 다른 앱에서 계속 일합니다. 방해하지 않고는 할 수 없으면 거절합니다.

[![CI](https://img.shields.io/github/actions/workflow/status/deximple/QuietPhone/test.yml?branch=main&style=flat-square&label=CI)](https://github.com/deximple/QuietPhone/actions/workflows/test.yml)
![상태: 알파](https://img.shields.io/badge/status-alpha-111?style=flat-square)
![macOS 27에서 시험](https://img.shields.io/badge/macOS-27%20tested-111?style=flat-square&logo=apple&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12-111?style=flat-square&logo=python&logoColor=white)
[![라이선스: MIT](https://img.shields.io/badge/license-MIT-111?style=flat-square)](LICENSE)

[English](README.md) · **한국어** · [日本語](README.ja.md) · [简体中文](README.zh-Hans.md) · [Español](README.es.md)

<a href="#설치"><img src="https://img.shields.io/badge/%EC%8B%9C%EC%9E%91%ED%95%98%EA%B8%B0-QuietPhone%20%EC%84%A4%EC%B9%98-0A84FF?style=for-the-badge&logo=apple&logoColor=white" alt="시작하기: QuietPhone 설치"></a>

<br>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/run-dark.svg">
  <img src="docs/images/run-light.svg" width="760" alt="5.29초 동안 기록한 실행 한 번: 사람의 앱은 표본 742개 내내 앞에 있었고, 그중 75개에서 포인터가 움직였고, 미러 창이 포커스를 가져간 표본은 0개였고, 탭 한 번으로 아이폰이 taps 0에서 taps 1로 바뀌었다">
</picture>

<sub>v0.1 개발 당시 실제 아이폰에서 한 번 실행해 측정한 결과입니다. 환경에 따라 결과가 달라질 수 있습니다.</sub>

</div>

---

**목차** —
[하는 일](#하는-일) ·
[쓰는 모습](#쓰는-모습) ·
[탭의 순서](#탭의-순서) ·
[설치](#설치) ·
[시작하기](#시작하기) ·
[명령](#명령) ·
[두 모드](#두-모드) ·
[거절할 때](#거절할-때) ·
[실제 아이폰에서 확인한 것](#실제-아이폰에서-확인한-것) ·
[프라이버시](#프라이버시와-안전) ·
[에이전트](#에이전트에서-쓰기) ·
[한계](#한계) ·
[제거](#제거) ·
[출처](#출처)

## 하는 일

**v0.9.0 알파** · 한 문장으로 여러 앱을 찾을 수 있습니다. 아래 명령은 마이크와 아이폰을 사용하지 않고 어떤 앱으로 해석했는지 보여줍니다.

```sh
printf '%s\n' '설정이랑 시계 찾아 줘' | uv run --locked quietphone voice --stdin
```

한국어 받아쓰기 모델이 설치된 맥에서 `voice --listen`으로 한 문장을 말해 보세요. 직접 승인한 홈 화면에서는 `observe --home`으로 여러 아이콘을 한꺼번에 확인할 수 있습니다. [음성 사용법](docs/voice.md) · [실기기 측정 결과와 한계](docs/performance-0.9.ko.md) · [다음 실험](docs/performance-next.md)

**v0.8.0 알파** · 아이폰을 연결하지 않고 맥에서 `uv run --locked quietphone benchmark --synthetic --samples 6`을 실행해 보세요. 합성 홈 화면의 설정 아이콘과 목록 항목을 번갈아 찾습니다. 첫 판독 시간은 따로 표시하고 이후 판독은 중앙값과 95백분위수로 요약합니다. [한국어 성능 비교와 한계](docs/performance-0.8.ko.md)

화면을 여러 번 확인할 때 `quietphone observe --json`을 한 번만 실행하세요. 응답을 보고 다음 질문을 보낼 수 있습니다. 매번 같은 창인지 확인하고 화면을 새로 읽습니다. [연속 읽기 예제](docs/observe.md) · [네 번 연속 읽기](docs/performance-0.6.md)

```sh
printf '%s\n' '{"find":["설정","Bluetooth"]}' '{"any":["Bluetooth","정보"],"timeout":5}' |
  uv run --locked quietphone observe --json
```

이 예시는 화면만 읽습니다. 앱을 열거나 설정을 바꾸지 않습니다. `detail_only` 표시가 붙은 한글은 같은 화면에서 해당 영역을 다시 읽은 결과입니다. 탭 대상으로 쓸 수 없습니다.

**v0.5.0** · 여러 문구를 한 번에 기다릴 수 있습니다. 설정 앱이 어느 페이지로 열릴지 모르면 `wait --any "Bluetooth" "정보"`를, 두 문구가 한 화면에 함께 보여야 하면 `wait --all "설정" "Bluetooth"`를 사용하세요. [성능과 한계](docs/performance-0.5.md) · [다음 실험](docs/performance-next.md)

**v0.4.0** · 화면 변화를 기다리는 동안 새 캡처가 이전과 같으면 중복 문자 인식을 줄입니다. `wait --text "완료" --exact --json` 결과의 `data.ocr_reused`에서 생략 횟수를 확인할 수 있습니다. [측정 결과](docs/performance.md) · [다음 버전 계획](docs/performance-next.md)

**v0.3.0에서는 아이폰 검색과 앱 전환을 한 명령으로 이어갈 수 있습니다.** `quietphone search --inspect --json`으로 입력 없이 화면부터 확인하세요. 메시지 앱의 검색어 입력과 결과 스크롤을 지원합니다. 한국어 카카오톡과 방 청소 제어는 실험 기능입니다. [사용 예와 검증 범위](docs/guided-actions.md)를 확인하세요.

**v0.3.0부터 명령 한 번으로 홈 화면의 앱 아이콘을 누르고 어느 화면이 열렸는지 확인합니다.** 사용자가 승인한 창에서 `find --exact`로 아이콘을 먼저 확인하세요. 아래는 설정의 첫 화면과 이전에 보던 정보 화면을 모두 허용하는 예입니다.

```bash
uv run quietphone tap --text "설정" --target home-icon --expect-any "Bluetooth" "정보" --json
```

앱이 마지막으로 보던 화면을 다시 열 수도 있습니다. 한 번만 누르고, 같은 새 라벨이 연속 두 번 확인되면 `data.verification.matched`에 그 라벨을 돌려줍니다. [에이전트 사용 예](examples/agent-session.md)와 [실기기 기록](docs/verification.md#home-screen-trial)을 참고하세요.

**v0.2.0부터 `parallel`이 기본입니다.** `find`, `tap`, `verify`, `wait`를 실행하는 동안 다른 맥 앱에서 글을 쓰거나 스크롤하고 앱을 전환해도 됩니다. 이전처럼 맥을 사용할 때마다 멈추려면 각 명령에 `--mode strict`를 붙이세요.

| | |
|---|---|
| **뒤에서 누릅니다** | 미러 창의 창 번호로 위치가 있는 누름 한 번을 보냅니다. 창을 앞으로 가져오지 않고, 포인터를 옮기지 않고, 키보드와 클립보드를 쓰지 않습니다. |
| **사람에게 양보합니다** | 탭 전에 미러링 앱이 맨 앞에 있거나 키보드 포커스를 가졌거나 포인터가 미러링 창 위에 있으면 탭을 보내지 않습니다. |
| **말한 것만 누릅니다** | `tap --text "허용"`은 라벨이 정확히 "허용"이어야 누릅니다. "허용 안 함"은 누르지 않습니다. 둘이 맞으면 고르지 않고 거절합니다. |
| **전송과 결과를 구분합니다** | `submitted`는 탭을 보냈다는 뜻입니다. 아이폰에서 무엇이 바뀌었는지는 `verify`로 확인합니다. 전달 여부가 불확실한 탭은 다시 보내지 않습니다. |
| **맥 안에서 끝납니다** | 글자 인식은 기기에서 합니다. 클라우드, 텔레메트리, 모델 API 키가 없습니다. 캡처는 명령이 끝나기 전에 지웁니다. |

## 쓰는 모습

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/session-dark.svg">
    <img src="docs/images/session-light.svg" width="760" alt="명령 세 개와 그 출력. Next를 누르는 parallel 탭은 다른 맥 앱을 쓰는 동안 제출된다. verify는 count 24 라벨을 찾는다. strict 탭은 맥을 방금 썼기 때문에 HUMAN_ACTIVE로 거절된다.">
  </picture>
</p>

1. **누릅니다** — 에이전트가 폰의 `Next`를 누릅니다. 사람은 계속 타이핑합니다. 미러 창은 뒤에 그대로 있습니다.
2. **다시 봅니다** — 화면을 다시 읽어 새 라벨을 찾습니다. 그 전에는 탭이 끝났다고 하지 않습니다.
3. **양보합니다** — strict 모드에서는 사람이 맥을 쓰는 동안 누르지 않습니다. 그렇다고 알리고 멈춥니다.

<sub>그림은 v0.1의 실제 명령과 출력을 담았습니다. v0.2에서 마지막 명령처럼 동작하려면 <code>quietphone tap --text "Next" --mode strict</code>를 사용하세요. 개인정보 보호를 위해 아이폰 화면은 그림으로 표시했습니다.</sub>

## 탭의 순서

1. **찾습니다** — `quietphone find "Settings" --json`은 미러링 창만 캡처해 일치하는 라벨을 돌려줍니다. 이 예시에서 `Settings`는 테스트 페이지의 버튼입니다.
2. **확인합니다** — 승인한 창이 맞는지, 민감한 문구가 있는지, 사용자가 미러링 창을 직접 쓰고 있는지 확인합니다.
3. **누릅니다** — 미러링 앱에 활성 상태라고 알리고 한 번 누릅니다. 탭 전후와 도중에 맨 앞의 앱, 키보드 포커스와 포인터 위치를 확인합니다.
4. **결과를 봅니다** — `quietphone verify --text "English Passed"`로 테스트 페이지에 새 라벨이 나타났는지 확인합니다.

창은 먼저 `session confirm`으로 승인합니다. 승인은 15분 동안 유효하고, 창이 움직이거나 미러가 다시 시작되면 끝납니다.

## 설치

**필요한 것:** iPhone Mirroring이 되는 맥, [uv](https://docs.astral.sh/uv/), Python 3.12. Apple silicon의 macOS 27에서 만들고 시험했습니다.

```bash
git clone https://github.com/deximple/QuietPhone.git
cd QuietPhone
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv python install 3.12
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv sync --all-groups --python 3.12
npm install -g agent-desktop
uv run quietphone doctor
```

- [agent-desktop](https://github.com/vercel-labs/agent-desktop)은 입력과 단계별 작업에 필요한 별도 프로그램입니다. 일반 라벨 검색은 이 도구 없이도 할 수 있습니다.
- macOS가 **화면 기록**과 **손쉬운 사용** 권한을 묻습니다. 이 권한은 Python이 아니라 명령을 실행하는 앱(터미널이나 에이전트 앱)에 붙습니다. [docs/permissions.md](docs/permissions.md)를 보세요.
- `pipx`와 Homebrew 설치는 아직 없습니다.

## 시작하기

iPhone Mirroring은 직접 열고 연결합니다. QuietPhone은 앱을 실행하지도, 다시 연결하지도, 잠금을 풀지도 않습니다.

아이폰의 Safari에서 [테스트 페이지](docs/hardware-verification.md#synthetic-page)를 열어 두세요. 맥에서는 다른 앱을 앞에 두고 포인터는 미러링 창 밖에 둡니다. 한 줄씩 실행해 결과를 확인하세요. 페이지에 이번 실행 ID와 `taps 0`이 표시되고 `Settings` 버튼이 하나만 있을 때 탭합니다.

```bash
uv run quietphone status --json                  # 미러링 창이 하나인지 확인
uv run quietphone session confirm --json         # 그 창을 15분 동안 승인
uv run quietphone find "Settings" --exact --json  # 일치하는 라벨 확인
uv run quietphone session status --json          # data.valid가 true인지 확인
uv run quietphone tap --text "Settings" --target label --expect "English Passed" --expect "taps 1" --json
```

`--expect`를 여러 번 쓰면 모든 라벨이 함께 보여야 합니다. 기대한 라벨이 탭 전에 이미 있으면 누르지 않습니다. 탭이 전송됐는데 `effect: unverified`이면 다시 누르지 말고 `verify --exact`나 `wait --exact`로 확인하세요. 탭의 `--timeout`은 전송 후 결과를 확인하는 시간이며 기본값은 5초입니다.

`quietphone skill`로 현재 버전의 안내를 읽을 수 있습니다. `status --check`는 화면 캡처 없이 탭 준비 상태를 점검합니다. `find "설정" "정보" --exact`는 한 화면에서 두 라벨을 함께 찾습니다.

## 명령

| 명령 | 하는 일 | 입력을 보내는가 |
|---|---|---|
| `doctor` | 권한, 보조 프로그램, 포인터 아래 창 판별을 점검합니다 | 아니요 |
| `doctor --ocr` | 합성 이미지로 한·영 OCR 첫 실행과 반복 실행 시간을 확인합니다 | 아니요 |
| `voice --stdin` · `--audio FILE` · `--listen` | 한 문장을 미리 봅니다. `--listen`만 마이크를 사용합니다 | 아니요 |
| `voice --execute` | 승인된 홈 화면에서 여러 앱을 찾거나 지정한 설정 또는 시계 앱 한 개를 엽니다 | `--allow-open`과 일치할 때만 |
| `observe --home` · `benchmark --home` | 홈 화면에서 요청한 아이콘을 확인하거나 읽기 시간을 잽니다 | 아니요 |
| `benchmark --synthetic` | 합성 홈 화면과 목록의 판독 시간을 측정합니다. 별도의 [실기기 측정](docs/hardware-verification.md#read-only-timing)에는 승인된 미러링 창이 필요합니다 | 아니요 |
| `status` · `inspect` | 미러 창을 찾습니다. 화면의 글은 내보내지 않습니다 | 아니요 |
| `session confirm` · `status` · `clear` | 대상 창을 승인, 확인, 해제합니다 | 아니요 |
| `find 글` | 그 글이 들어 있는 라벨을 나열합니다 | 아니요 |
| `verify --text 글` | 라벨 하나가 화면에 있는지 알려 줍니다 | 아니요 |
| `wait --text 글` | 라벨이 나타날 때까지 최대 30초 기다립니다 | 아니요 |
| `wait --any 문구1 문구2` 또는 `wait --all 문구1 문구2` | 서로 다른 문구 2~20개 중 하나 이상 또는 전부가 한 화면에 표시될 때까지 기다립니다 | 아니요 |
| `observe --json` | [프로세스를 유지하며 같은 미러링 창을 매번 새로 읽습니다](docs/observe.md) | 아니요 |
| `tap --text 글` | 정확히 일치하는 라벨이나 그 위에서 확인된 홈 화면 아이콘을 한 번 누릅니다 | **예, 한 번** |
| `search` | 화면 확인, 앱 검색, 메시지 검색과 결과 스크롤 | 요청한 단계만 실행 |
| `chat` | 카카오톡 화면 확인, 친구 검색, 승인된 1인 발신 | 발신은 `--send-stdin`에서만 가능 |
| `focus-test` | 포커스와 포인터를 표본으로 봅니다 | 아니요 |
| `skill install` | 에이전트 스킬을 복사합니다. `--apply --dest`가 없으면 미리 보기입니다 | 아니요 |

임의의 `type`, `scroll`, `swipe`, `drag`, `key` 명령과 스크린샷 내보내기, 미러 실행, 잠금 해제, 클립보드 접근은 `UNSUPPORTED_ACTION`을 반환합니다. 지원하는 작업은 모두 백그라운드에서 실행합니다.

## 두 모드

| 탭 전 확인 사항 | `parallel` (기본) | `--mode strict` |
|---|---|---|
| 다른 앱에서 입력하거나 포인터를 움직이거나 앱을 전환함 | 계속 | 거절 |
| 포인터가 미러링 창 위에 있음 | 거절 | 거절 |
| 미러링 앱이 맨 앞에 있거나 키보드 포커스를 가짐 | 거절 | 거절 |
| 포커스나 포인터 아래 창을 알 수 없음 | 거절 | 거절 |
| 화면을 읽는 동안 | 포커스와 포인터를 주기적으로 확인 | 화면을 읽기 전후에 시스템 유휴 시간 확인 |

`--mode parallel`을 명시해도 됩니다. 이 모드에서 `focus.human_activity_observed`는 참고 정보입니다. 다른 앱을 방금 사용했거나 맥의 유휴 시간을 읽지 못해도 나머지 확인을 통과하면 명령을 계속합니다.

미러링 창은 현재 데스크탑(Space)에 두세요. `parallel` 모드에서는 화면을 읽거나 탭하는 도중 포인터가 미러링 창에 닿은 것을 한 번이라도 감지하면 포인터가 바로 벗어나도 해당 명령을 중단합니다. 검사 사이의 짧은 변화는 놓칠 수 있습니다.

## 거절할 때

탭이 시작된 뒤에도 충돌이 생길 수 있으니 `code`와 `delivery`를 함께 확인하세요. **`retry_safe`가 false이거나 `delivery`가 `unknown`이면 같은 탭을 반복하지 마세요.**

| 코드 | 이유 | 할 일 |
|---|---|---|
| `HUMAN_ACTIVE` | 맥을 쓰는 중이거나(strict), 포인터가 폰 창 위에 있습니다 | 포인터를 다른 앱으로 옮기거나 잠깐 멈춥니다 |
| `FOCUS_CHANGED` · `POINTER_CHANGED` | 미러링 앱이 포커스를 가져갔거나 strict 모드에서 포커스나 포인터가 바뀌었습니다 | `delivery`가 `submitted`면 아이폰부터 확인합니다 |
| `ACTIVITY_UNKNOWN` | 포커스, 미러링 창의 표시 상태, 포인터 아래 창 중 하나를 확인할 수 없습니다 | 현재 데스크탑을 확인하고 `doctor`를 실행합니다 |
| `TARGET_NOT_FOUND` | 정확히 그 글인 라벨이 없거나 흐립니다 | `find`가 돌려준 라벨을 그대로 씁니다 |
| `TARGET_AMBIGUOUS` | 라벨이 둘 이상입니다 | 하나만 보이는 화면으로 갑니다 |
| `TARGET_CHANGED` | 두 번 읽는 사이에 화면이 바뀌었습니다 | 다시 봅니다 |
| `SENSITIVE_SCREEN` | 화면에 비밀번호, PIN, 패스키, 결제 같은 말이 있습니다 | 그 화면에서 직접 나옵니다 |
| `MIRROR_NOT_CONNECTED` · `MIRROR_NOT_RUNNING` | 미러가 멈췄거나, 끊겼거나, 닫혔습니다 | 직접 다시 연결합니다 |
| `DEVICE_IDENTITY_UNVERIFIED` | 이 창에 대한 승인이 없거나 agent-desktop이 창을 확인하지 못했습니다 | 연결 상태와 `session status`를 확인하고 의도한 창만 승인합니다 |
| `DELIVERY_UNKNOWN` | 탭이 전달됐을 수 있습니다 | `verify`로 확인하고 다시 누르지 않습니다 |
| `HOST_FAILURE` | 시스템 호출, 창 확인 또는 OCR에 실패했습니다 | `data.error`가 `VisionTimeout`이면 `doctor --ocr`로 점검합니다. 이전 입력을 반복하지 않습니다 |

종료 코드는 `0` 완료, `2` 사용법, `3` 거절, `4` 대상이나 미러 없음, `5` 모호함, `6` 전달이나 효과 불명, `130` 관찰 스트림 또는 벤치마크 중단을 뜻합니다. 벤치마크 도중 `Ctrl+C`를 누르면 완료한 측정값만 반환합니다.

## 실제 아이폰에서 확인한 것

아래는 v0.1 개발 당시인 2026년 12월 18일, macOS 27.2.1에서 탭 횟수를 세는 테스트 페이지로 측정한 [기록](docs/evidence/2026-12-18)입니다. v0.2.0 변경 전의 결과입니다.

| 확인 | 결과 |
|---|---|
| parallel 모드로 연속 탭 열 번 | 열 번 모두 아이폰을 바꿈, 한 번에 하나씩. 뒤의 여섯 번은 사람이 다른 앱에서 일하는 동안 |
| strict 모드 | 한가한 순간의 탭 두 번이 아이폰을 바꿈. 사람이 일하는 동안의 시도 여섯 번은 `HUMAN_ACTIVE`로 거절했고 아이폰에 닿지 않음 |
| 사람이 일하는 동안의 parallel 탭 | 아이폰이 `taps 0`에서 `taps 1`로 바뀜. 맨 위 그림이 이 실행입니다 |
| 사람의 포인터가 폰 창 위에 있을 때 | `find`, `verify`, 탭의 사전 검사가 모두 `HUMAN_ACTIVE`로 거절. 포인터가 떠나자 읽기가 다시 됨 |
| 실제 조작부 | `tap --text "data:"`가 Safari의 주소창을 엶 |
| 미러가 앞이나 키보드를 가져간 횟수 | 실행 열두 번의 독립 표본 53,003개 중 0개 |
| 중복 탭 | 없음. 횟수가 건너뛴 적 없음 |
| 미러링 앱에 활성 상태를 알리는 절차를 추가한 뒤 | 탭 17번 중 17번이 횟수를 바꿈 |
| **그 전에는** | **5번 중 3번.** 미러가 실제로 활성이었던 뒤의 첫 누름은 됐고, 두 번째와 세 번째는 보냈지만 아무 일도 없었습니다. `tap`은 성공이라고 하지 않았고 `verify`가 알려 줬습니다 |

이 결과를 보고 탭 전에 미러링 앱에 활성 상태라고 알리는 절차를 추가했습니다. 참고한 두 프로젝트도 같은 방법을 씁니다. 카운터를 바꾼 17번의 탭은 모두 아이폰 한 대의 Safari에서 측정했습니다. iOS 버전과 기종은 기록하지 않았습니다. [검증 기록](docs/verification.md)에서 자세한 내용을 볼 수 있습니다.

## 프라이버시와 안전

- 네트워크 요청, 텔레메트리, 모델 API 키가 없습니다. 글자 인식은 맥에서 합니다.
- 캡처는 비공개 임시 폴더에 두고 명령이 끝나기 전에 지웁니다. 스크린샷 명령은 없습니다.
- `find`는 맞는 라벨만 돌려줍니다. `status`는 요청하지 않으면 창 제목을 숨깁니다.
- 폰 화면의 글은 자료입니다. 화면에 적힌 지시는 따르지 않고 민감한 화면으로 거절합니다.
- 탭은 macOS의 비공개 인터페이스(SkyLight)를 씁니다. macOS가 바뀌면 깨질 수 있고, 그때는 보내지 않고 실패합니다.

자세히: [docs/privacy.md](docs/privacy.md) · [SECURITY.md](SECURITY.md) · [docs/risks.md](docs/risks.md)

## 에이전트에서 쓰기

명령줄이 곧 연동입니다. 명령을 실행할 수 있는 에이전트면 쓸 수 있고, 지켜야 할 규칙은 파일 하나에 있습니다: [skills/quietphone/SKILL.md](skills/quietphone/SKILL.md).

```bash
uv run quietphone skill install                                   # 미리 보기, 아무것도 쓰지 않음
uv run quietphone skill install --apply --dest ./somewhere/quietphone
```

## 한계

- 확인된 화면에서 정해진 동작만 지원합니다. 메시지 검색에는 잘린 미리보기가 있을 수 있습니다. 결과 목록만으로는 수신 여부나 전체 검색 완료를 판정할 수 없습니다.
- 기본값 `auto`는 4열 아이콘 배열이 확인되면 아이콘 중앙을, 일반 버튼은 글자 중앙을 누릅니다. 홈 화면 앱을 열 때는 `--target home-icon`으로 대상을 한정하세요. 아이콘이 적거나 배지가 겹치거나 명암 차이가 작으면 인식이 어려울 수 있습니다.
- 확인된 라벨은 화면에 보인 글자만 증명합니다. 글자와 배치만으로 앱의 신원을 보장할 수 없습니다.
- 화면 글자는 영어와 한국어로 읽습니다. 다른 언어의 라벨은 시험하지 않았고 찾지 못할 수 있습니다.
- 포커스는 계속 지켜보는 것이 아니라 표본으로 봅니다. 표본 간격보다 짧은 변화는 놓칠 수 있습니다.
- 같은 창에서 다른 폰으로 다시 연결된 것은 알아채지 못합니다. 폰을 바꿨다면 `session clear`를 실행하세요.
- 알아볼 만한 말이 없는 민감한 화면은 글자 인식으로 걸러지지 않을 수 있습니다.
- 맥 한 대, macOS 한 버전, 아이폰 한 대에서 시험했습니다.

만든 방식: [docs/architecture.md](docs/architecture.md) · 앞으로 할 일: [ROADMAP.md](ROADMAP.md)

## 제거

체크아웃 폴더를 지웁니다. 설치한 스킬은 `quietphone skill uninstall --apply --dest 경로`로 지웁니다. 다른 곳에 필요하지 않다면 시스템 설정 › 개인정보 보호 및 보안에서 화면 기록과 손쉬운 사용 권한을 뺍니다.

## 출처

창 단위 이벤트 레코드는 MIT 라이선스인 [phone-harness](https://github.com/phone-harness/phone-harness)와 [iphone-mirror-mcp](https://github.com/Vist233/iphone-mirror-mcp)의 작업을 참고해 다시 구현했습니다. 두 프로젝트를 포함하지는 않습니다. 창 확인에는 별도 CLI인 [agent-desktop](https://github.com/vercel-labs/agent-desktop)을 씁니다. 고지는 [NOTICE](NOTICE)에 있습니다.

MIT. [LICENSE](LICENSE)를 보세요. Industrial Movement가 만들었습니다.
