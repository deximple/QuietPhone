<div align="center">

<img src="docs/images/icon.svg" width="112" height="112" alt="">

# QuietPhone

**맥에서 일하는 동안, 에이전트는 아이폰 화면을 읽습니다.**

QuietPhone은 맥의 iPhone Mirroring 창에서 글자와 앱 아이콘을 찾고, 승인한 대상을 한 번 누른 뒤 결과를 확인하는 명령줄 도구입니다. 다른 앱에서 글을 쓰거나 마우스를 움직여도 계속 진행합니다. 미러링 창을 직접 쓰기 시작하면 에이전트가 양보합니다.

[![CI](https://img.shields.io/github/actions/workflow/status/deximple/QuietPhone/test.yml?branch=main&style=flat-square&label=CI)](https://github.com/deximple/QuietPhone/actions/workflows/test.yml)
[![0.13.1 알파](https://img.shields.io/badge/v0.13.1-alpha-0A84FF?style=flat-square)](https://github.com/deximple/QuietPhone/releases/tag/v0.13.1)
![macOS 27에서 시험](https://img.shields.io/badge/macOS-27%20tested-111?style=flat-square&logo=apple&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12-111?style=flat-square&logo=python&logoColor=white)
[![라이선스: MIT](https://img.shields.io/badge/license-MIT-111?style=flat-square)](LICENSE)

[English](README.md) · **한국어** · [日本語](README.ja.md) · [简体中文](README.zh-Hans.md) · [Español](README.es.md)

[설치](#설치) · [첫 실행](#시작하기) · [명령](#명령) · [실기기 결과](#실제-아이폰에서-확인한-것) · [에이전트 설정](#에이전트에서-쓰기) · [안전 수칙](#프라이버시와-안전)

</div>

## 프로젝트 없이 음성으로 제어하기

[QuietPhone Mac 앱 설치와 권한 안내](docs/live.ko.md) · [속도 측정과 한계](docs/performance-0.13.1.ko.md)

앱을 열고 **미리보기 → 음성 시작**을 누르세요. “시계 찾아줘”라고 말하면 해석 결과가 표시됩니다. 아이폰에서 실행하려면 직접 미러링을 연결하고 **iPhone 연결**에서 창과 허용할 앱을 선택하세요. 시계 열기와 홈 복귀를 허용했다면 “시계 열어줘”, “알람 있어?”, “홈 화면”을 한 문장씩 말하고 결과를 기다립니다. “멈춰”나 Esc로 종료합니다.

[Mac 앱 ZIP](https://github.com/deximple/QuietPhone/releases/tag/v0.13.1)에는 같은 버전의 CLI 설치 파일이 들어 있습니다. **설정(⌘,) → QuietPhone**에서 uv로 준비하세요. 빠른 실행은 로컬 **QuietPhone**을 사용하세요. [CLI 연결](docs/live.ko.md#cli-연결)에서 **agy**, **Claude Code**, **Codex**, **Grok CLI** 중 하나를 선택하고 로그인 확인 후 **모델**과 **추론 강도**를 고를 수 있습니다. 외부 CLI에는 지원 문장이 전달되며 계정 사용량과 비용이 발생할 수 있습니다. **전역 단축키**를 켜면 앱이 실행되는 동안 다른 프로젝트에서도 ⌃⌥Space로 음성을 시작하거나 중단합니다.

**0.13.1 변경점** · 시계 앱 제목과 하단 탭 이름이 같아도 네 탭의 위치와 순서를 두 번 확인합니다. 앱에서 탭 전송과 화면 확인 시간을 구분해 볼 수 있습니다. [합성 창 시험](docs/performance-0.13.1.ko.md)에서 아이콘 두 개를 찾는 중앙값은 199ms에서 160ms로 줄었습니다. 별도의 글자 하나 찾기 시험은 Phone Harness가 빨랐습니다.

## 설치

[uv](https://docs.astral.sh/uv/)와 Python 3.12를 사용합니다. iPhone Mirroring을 지원하는 Apple silicon 맥의 macOS 27에서 시험했습니다.

```sh
git clone --branch v0.13.1 https://github.com/deximple/QuietPhone.git
cd QuietPhone
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv python install 3.12
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv sync --locked --python 3.12
source .venv/bin/activate
quietphone --version
```

### 아이폰 자판을 그대로 두고 초안 입력하기

완성된 문장을 한 번에 전달합니다. 아이폰의 언어 설정과 활성 자판을 바꾸지 않습니다. 아래 예문은 아이폰 연결 없이 맥에서만 확인합니다.

```sh
printf '%s\n' '안녕 · Bonjour · こんにちは · مرحبا' | quietphone text --check-stdin --json
```

[입력할 칸](docs/guided-actions.md#draft-text)에 커서가 있으면 `text --draft-stdin`으로 한 줄을 입력할 수 있습니다. 전후로 한 번씩 읽고, 자동 수정이나 문자 인식 오류로 내용이 다르면 멈춥니다. `chat --draft-stdin`은 카카오톡에서 발신 직전에 멈춥니다.

### 아이폰 없이 먼저 해보기

```sh
printf '%s\n' '설정이랑 시계 찾아 줘' '날씨하고 지도 보여 줘' | quietphone voice --stream
```

문장마다 JSON 한 줄이 나옵니다. 첫 번째 응답에는 `"intent": "find"`, `"labels": ["설정", "시계"]`, `"preview": true`가 들어 있습니다. 아이폰에 해당 앱이 있는지는 확인하지 않습니다. 마이크와 받아쓰기 모델도 필요 없습니다.

```sh
quietphone doctor --ocr --home --json
quietphone benchmark --synthetic --samples 6
```

아이폰을 연결하기 전에 첫 명령으로 짧은 한·영 예문과 800 × 1732 크기의 합성 홈 화면을 점검하세요. `data.ocr.timing_ms`의 `home_first`와 `home_repeat`를 비교하면 첫 판독에 시간이 얼마나 더 걸렸는지 알 수 있습니다. `data.ocr.slow_start`가 참이면 준비 중 실기기 제한인 8초를 넘긴 구간이 있습니다. 기기 연결 항목은 아이폰 없이 실패할 수 있습니다. 두 번째 명령은 합성 홈 화면과 목록을 번갈아 읽습니다.

직접 말해 보려면 `quietphone voice --check`로 한국어 모델을 확인한 뒤 `quietphone voice --listen`을 실행하세요. 듣기 안내가 나오면 한 문장을 말합니다. CLI에서는 `voice --listen`만 마이크를 요청합니다. macOS 26 이상, 호환되는 Swift 컴파일러와 로컬 받아쓰기 모델이 필요합니다. [음성 사용법](docs/voice.md)

## 시작하기

### 승인한 홈 화면에서 두 앱 찾기

1. 아이폰 미러링을 직접 연결하고 개인 정보가 없는 홈 화면을 띄우세요. 미러링 창을 현재 데스크탑에 둔 채 다른 맥 앱으로 돌아오고 포인터도 그쪽에 둡니다.
2. 터미널이나 에이전트 앱의 [화면 기록 권한](docs/permissions.md)을 확인하세요. 입력과 단계별 작업에는 [agent-desktop](https://github.com/vercel-labs/agent-desktop)이 필요합니다. 설치한 경우 아이콘을 찾을 때도 창 확인에 손쉬운 사용 권한이 필요합니다. 필요하면 `npm install -g agent-desktop`으로 설치하세요.
3. 아래 명령을 한 줄씩 실행하세요. `data.window_identity`가 `unique`인지 확인하고 직접 승인한 창의 `data.window_id` 숫자로 `ID`를 바꾸세요. `session status`의 `data.valid`가 참일 때만 다음 단계로 갑니다.

```sh
quietphone doctor --json
quietphone status --json
quietphone session confirm --window-id ID --json
quietphone session status --json
```

```sh
printf '%s\n' '{"find":["설정","시계"]}' | quietphone observe --home --json
```

`data.verified`는 요청 순서대로 돌려줍니다. `[true,false]`면 설정만 확인됐다는 뜻입니다. 시계가 설치돼 있는지는 알 수 없습니다. 홈 화면의 배치나 대상이 불분명하면 중단합니다. [연속 읽기](docs/observe.md) · [거절할 때](#거절할-때)

승인은 최대 15분 동안 유지됩니다. 창이 움직이거나 미러링이 다시 시작되면 새로 확인하세요. `session confirm`은 창을 지정합니다. 같은 창에 다른 아이폰이 연결된 경우를 식별할 수 없으므로, 기기를 바꾸거나 작업을 마치면 `quietphone session clear --json`으로 승인을 지우세요.

## 하는 일

| 하고 싶은 일 | 방법 |
|---|---|
| 받아쓰기 결과를 바로 해석하기 | `voice --stream`에 확정된 문장을 한 줄씩 보냅니다. 최대 32개를 미리 보며 입력을 실행하지 않습니다. |
| 여러 라벨을 한 번에 찾기 | `find "설정" "정보" --exact`로 같은 화면을 한 번 읽습니다. |
| 화면 전환을 확인하기 | `wait --any "Bluetooth" "정보"`는 둘 중 하나를, `wait --all "설정" "Bluetooth"`는 한 화면에서 둘 다 기다립니다. |
| 아이폰에서 앱 찾기, 메시지 검색, 결과 스크롤 | `search --inspect --json`으로 화면을 먼저 확인합니다. [지원하는 단계와 한계](docs/guided-actions.md)를 따르세요. |
| 어디에서 기다렸는지 확인하기 | 승인한 고정 홈 화면에서 `benchmark --home --samples 3 --json`을 실행합니다. `data.samples_ms`의 `preflight_parts_ms.window_check`와 `capture`, `recognition`을 비교하세요. |

**0.11 홈 화면 측정** · 같은 홈 화면이 이전 테마로 돌아오면 바뀐 부분만 다시 읽을 수 있습니다. 합성 화면에서 시계가 움직이거나 두 테마를 오갈 때는 QuietPhone의 중앙값이 더 짧았습니다. 위아래가 동시에 바뀌어 전체 판독이 필요할 때는 Phone Harness가 빨랐습니다. [0.11 측정 결과](docs/performance-0.11.ko.md) · [변경 이력](CHANGELOG.md) · [다음 실험](docs/performance-next.md)

`parallel`이 기본입니다. 일반 맥 작업을 멈출 필요가 없습니다. 맥에서 입력이 있을 때마다 양보하려면 `--mode strict`를 사용합니다. [두 모드 비교](#두-모드) · [한계](#한계)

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

<sub>그림은 v0.1의 실제 명령과 출력을 담았습니다. 마지막 명령처럼 동작하려면 <code>quietphone tap --text "Next" --mode strict</code>를 사용하세요. 개인정보 보호를 위해 아이폰 화면은 그림으로 표시했습니다.</sub>

## 탭의 순서

[연습용 페이지](docs/hardware-verification.md#synthetic-page)에서만 아래 예시를 사용하세요. 홈 화면 테스트와는 별개입니다. 아이폰 Safari에서 직접 열고 해당 창을 승인한 뒤, 실행 ID와 `taps 0`, 하나뿐인 `Settings` 버튼을 확인합니다.

```sh
quietphone find "Settings" --exact --json
quietphone session status --json
quietphone status --check --json
```

`data.valid`와 `data.tap_ready`가 모두 참이고 한 번 누르도록 승인했을 때만 실행하세요.

```sh
quietphone tap --text "Settings" --target label --expect "English Passed" --expect "taps 1" --json
```

`submitted`는 탭을 보냈다는 뜻입니다. 두 라벨이 함께 새로 나타나야 결과가 확인됩니다. `retry_safe`가 거짓이거나 `delivery`가 `unknown`이면 반복하지 마세요. 홈 화면에서는 `--target home-icon`이 라벨 위의 아이콘을 찾습니다. [에이전트 실행 예시](examples/agent-session.md) · [실기기 기록](docs/verification.md#home-screen-trial)

## 명령

| 명령 | 하는 일 | 입력을 보내는가 |
|---|---|---|
| `doctor` | 권한, 보조 프로그램, 포인터 아래 창 판별을 점검합니다 | 아니요 |
| `doctor --ocr --home` | 합성 한·영 예문과 홈 화면의 첫 판독 및 재판독 시간을 확인합니다 | 아니요 |
| `engines` | CLI 설치 여부 또는 선택한 CLI의 로그인과 모델 목록을 확인합니다 | 아니요 |
| `live` | [연속 명령](docs/live.ko.md)을 처리합니다. 기본값은 미리보기입니다 | `--execute`에서 허용한 앱 열기와 홈 복귀만 |
| `voice --stream` | 확정 문장을 한 줄씩 받아 JSON으로 미리 봅니다. `--execute`를 거절합니다 | 아니요 |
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
| `text` | 예문 확인 또는 초점이 있는 빈칸에 초안 입력 | `--draft-stdin`만 입력하며 제출하지 않음 |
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
| `HOST_FAILURE` | 시스템 호출, 창 확인 또는 OCR에 실패했습니다 | `data.error`가 `VisionTimeout`이면 `doctor --ocr --home`로 점검합니다. 이전 입력을 반복하지 않습니다 |

종료 코드는 `0` 완료, `2` 사용법, `3` 거절, `4` 대상이나 미러 없음, `5` 모호함, `6` 전달이나 효과 불명, `130` 관찰 스트림 또는 벤치마크 중단을 뜻합니다. 벤치마크 도중 `Ctrl+C`를 누르면 완료한 측정값만 반환합니다.

## 실제 아이폰에서 확인한 것

0.11 개발판은 첫 화면 판독이 8초를 넘어 `VisionTimeout`으로 중단됐습니다. 실기기 비교 표본은 0개이며 입력은 보내지 않았습니다. [0.11 비교 결과](docs/performance-0.11.ko.md)는 합성 이미지 기준입니다.

[0.9 개발판의 홈 화면 읽기](docs/performance-0.9.ko.md)에서 마지막 비교 12쌍의 중앙값은 QuietPhone 1,152ms, Phone Harness의 같은 이미지 개별 OCR 8회 합계 1,219ms였습니다. QuietPhone이 빨랐던 건 6쌍입니다. Phone Harness가 같은 이미지에서 한 번에 읽은 OCR 중앙값은 178ms였습니다. 양쪽의 기기 조작 전체를 비교한 수치는 아닙니다.

아래 그림과 탭 기록은 초기 개발 버전의 결과입니다.

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/run-dark.svg">
  <img src="docs/images/run-light.svg" width="760" alt="5.29초 동안 기록한 실행 한 번: 사람의 앱은 표본 742개 내내 앞에 있었고, 그중 75개에서 포인터가 움직였고, 미러 창이 포커스를 가져간 표본은 0개였고, 탭 한 번으로 아이폰이 taps 0에서 taps 1로 바뀌었다">
</picture>

<sub>v0.1 개발 당시 실제 아이폰에서 한 번 실행해 측정한 결과입니다. 환경에 따라 결과가 달라질 수 있습니다.</sub>

</div>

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

- 기본 경로는 맥에서 글자와 음성을 인식하며 텔레메트리가 없습니다. 외부 CLI를 선택하면 미리보기에서도 지원 문구가 해당 서비스에 전달될 수 있습니다.
- 홈 화면 확인용 이미지는 메모리에서 처리합니다. 다른 판독에서는 임시 캡처 파일을 문자 인식 전에 지웁니다. 스크린샷을 내보내는 명령은 없습니다.
- `find`는 맞는 라벨만 돌려줍니다. `status`는 요청하지 않으면 창 제목을 숨깁니다.
- 폰 화면의 글은 자료입니다. 화면에 적힌 지시는 따르지 않고 민감한 화면으로 거절합니다.
- 탭은 macOS의 비공개 인터페이스(SkyLight)를 씁니다. macOS가 바뀌면 깨질 수 있고, 그때는 보내지 않고 실패합니다.

자세히: [docs/privacy.md](docs/privacy.md) · [SECURITY.md](SECURITY.md) · [docs/risks.md](docs/risks.md)

## 에이전트에서 쓰기

명령줄이 곧 연동입니다. 명령을 실행할 수 있는 에이전트면 쓸 수 있고, 지켜야 할 규칙은 파일 하나에 있습니다: [skills/quietphone/SKILL.md](skills/quietphone/SKILL.md).

```bash
quietphone skill install                                   # 미리 보기, 아무것도 쓰지 않음
quietphone skill install --apply --dest ./somewhere/quietphone
```

## 한계

- 확인된 화면에서 정해진 동작만 지원합니다. 메시지 검색에는 잘린 미리보기가 있을 수 있습니다. 결과 목록만으로는 수신 여부나 전체 검색 완료를 판정할 수 없습니다.
- 기본값 `auto`는 4열 아이콘 배열이 확인되면 아이콘 중앙을, 일반 버튼은 글자 중앙을 누릅니다. 홈 화면 앱을 열 때는 `--target home-icon`으로 대상을 한정하세요. 아이콘이 적거나 배지가 겹치거나 명암 차이가 작으면 인식이 어려울 수 있습니다.
- 확인된 라벨은 화면에 보인 글자만 증명합니다. 글자와 배치만으로 앱의 신원을 보장할 수 없습니다.
- 일반 초안은 맥의 Vision이 언어를 자동으로 판별합니다. 기존 화면 인식은 주로 한국어와 영어에 맞춰져 있습니다. 아이폰에 입력할 수 있는 문자도 맥이 인식하지 못할 수 있습니다.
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
