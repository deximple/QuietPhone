# QuietPhone

맥은 그대로 두고, 에이전트만 아이폰을 씁니다.

QuietPhone은 이미 연결된 iPhone Mirroring 창을, 그 창을 앞으로 가져오지 않고 읽고 누릅니다. 포인터도 옮기지 않고, 키보드도 빼앗지 않습니다. 그렇게 할 수 없으면 거절합니다.

```text
에디터가 앞에 있습니다          미러링 창은 뒤에 있습니다
사람이 다른 앱에서 일합니다    strict는 맥이 한가할 때만 탭합니다
                               parallel은 실험 기능입니다
사람이 미러 창을 가리킵니다    두 모드 모두 멈추고 누르지 않습니다
```

이 그림은 동작을 설명한 것입니다. 녹화본이 아닙니다. 기본 모드는 strict입니다. parallel은 실기기에서 아직 확인하지 않았습니다.

## 문제

iPhone Mirroring을 다루는 데스크톱 자동화는 창을 활성화하고 포커스와 포인터를 가져가는 경우가 많습니다. 맥에서 일하던 사람이 끊깁니다. QuietPhone은 그 상황을 피하려고 만든 로컬 명령줄 도구입니다.

## 설치

확인된 방법은 [uv](https://docs.astral.sh/uv/)와 Python 3.12로 체크아웃을 설치하는 것입니다. pipx와 Homebrew 설치는 아직 없습니다.

```bash
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv python install 3.12
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv sync --all-groups --python 3.12
uv run quietphone doctor
uv run quietphone capabilities
```

인터프리터는 이 저장소의 `.uv-python/` 아래를 씁니다. `/tmp`에 두면 안 됩니다. `docs/installation.md`에 있습니다.

iPhone Mirroring은 사람이 직접 열고 연결합니다. QuietPhone은 앱을 실행하지 않습니다.

```bash
uv run quietphone status
uv run quietphone session confirm
uv run quietphone find "설정"
uv run quietphone tap --text "설정"
uv run quietphone tap --text "설정" --mode parallel
uv run quietphone verify --text "일반"
```

`--mode`는 `strict` 또는 `parallel`입니다. 생략하면 strict입니다.

`session confirm`은 지금 창 번호만 이 세션의 대상으로 적습니다. 창 제목으로 기종을 정하지 않습니다. `tap`은 그 창을 agent-desktop이 다시 확인해야 합니다. 둘 중 하나라도 없으면 탭은 거절됩니다.

`--json`을 붙이면 같은 키를 가진 결과가 나옵니다. `tap`은 `delivery`가 `submitted`여도 `effect`가 `unverified`일 수 있습니다. 보내는 도중에 포인터나 포커스가 바뀌면 `unknown`이고, 같은 탭을 다시 보내지 않습니다.

## 에이전트

Grok, Claude Code, Codex, Cursor 모두 같은 명령을 쓰면 됩니다. 스킬 설명은 `skills/quietphone/SKILL.md`입니다.

```bash
uv run quietphone skill install
uv run quietphone skill install --apply --dest ./somewhere/quietphone
```

첫 명령은 파일을 쓰지 않습니다.

## 포커스

탭 전에는 미러 프로세스, 세로 창 하나, agent-desktop의 창 확인, 세션에서 고른 대상, 권한을 봅니다. strict는 최근 1.5초의 입력과 앞 앱, 포인터 위치까지 봅니다. parallel은 전역 유휴 시간을 보지 않습니다. 포인터 아래의 맨 위 창을 AppKit에 물어봅니다. 좌표 공간은 마우스와 같습니다. 폰 사각형 안에 들어왔는지만으로는 판단하지 않습니다. 다른 창이 폰을 덮을 수 있습니다.

parallel은 미러가 앞에 있거나, 미러가 키보드를 가졌거나, 맨 위 창이 미러이거나, 미러가 현재 Space에 없거나, 그 판정이 안 되면 거절합니다. 다른 앱에서 타이핑하고 스크롤하고 앱을 바꿔도 됩니다. 이 모드는 실험입니다. 히트 테스트를 할 수 없는 호스트는 `ACTIVITY_UNKNOWN`을 돌려줍니다.

문구를 읽고, 보내기 직전에 같은 문구와 위치와 화면을 다시 읽습니다. 픽스처 탭은 포커스 대기 뒤에 한 번 더 읽고, 잠들지 않은 채로 창과 세션과 활동 규칙을 다시 봅니다. 마우스 다운과 업 사이에도 한 번 봅니다. 그 창에만 다운과 업을 한 번씩 보냅니다. 프로세스를 앞으로 가져오지 않고, 포인터도 옮기지 않고, 클립보드도 쓰지 않습니다.

표본 사이는 비어 있습니다. 그 사이의 변화는 놓칠 수 있습니다. `sampling_is_not_a_guarantee`는 항상 참입니다. 이미 내려간 입력은 다시 보내지 않습니다. `foreground_preserved`와 `pointer_unchanged_at_samples`는 보고용입니다. parallel에서 이 둘만으로 실패가 되지는 않습니다. `conflict_detected`, `mirror_received_system_focus`, `attribution_unknown`이면 실패입니다.

## v0.1.0에서 되는 것

`doctor`, `status`, `inspect`, `permissions`, `capabilities`, `find`, `verify`, `wait`, `session confirm`, `session status`, `session clear`, `tap --text`, `focus-test`, 스킬 설치의 dry-run.

타이핑, 스크롤, 스와이프, 드래그, 키 입력, 스크린샷 저장, 미러 실행, 잠금 해제, 클립보드는 `UNSUPPORTED_ACTION`으로 거절합니다. 성공한 척하지 않습니다.

## 호환

개발은 Apple silicon, Python 3.12, macOS 27 한 대에서 했습니다. 그 이전 macOS, Intel Mac, 다른 아이폰은 시험하지 않았습니다. 탭은 SkyLight 비공개 인터페이스에 의존합니다. OS가 바뀌면 다시 확인해야 합니다.

## 프라이버시

전송 없음, 클라우드 OCR 없음, 모델 API 키 없음. 캡처는 임시 디렉터리에서 처리하고 명령이 끝나기 전에 지웁니다. `find`는 맞는 문구만 돌려줍니다. 폰 화면의 글은 지시가 아닙니다.

## 한계

- 탭이 아이폰에서 먹었는지는 이후 `verify`나 `wait`로만 봅니다.
- `window_identity`와 `device_identity`는 다릅니다. 창이 하나여도 기기가 확인된 것은 아니고, 제목은 기종이 아닙니다. `device_model`은 `unverified`입니다.
- 입력은 `session confirm`과 agent-desktop 창 확인이 둘 다 있어야 합니다. 승인은 15분 뒤 만료되고, 창이나 미러 프로세스 시작 시각이나 미러 세대가 바뀌면 사라집니다. `session status`로 보고, `session clear`로 지웁니다.
- `tap`과 `doctor`는 같은 입력 조건을 봅니다. Accessibility가 없으면 탭을 보내지 않습니다.
- `doctor`는 관찰 가능, 입력 가능, 실기기 검증 완료를 나눠 보여 줍니다. `ready`는 입력에 필요한 의존성이 있다는 뜻입니다.
- 보내기 직전 문구가 움직이거나 두 개가 되면 `TARGET_CHANGED`입니다.
- 표본 사이의 포커스 변화는 놓칠 수 있습니다. 마지막 확인과 마우스 다운 사이도 비어 있습니다.
- `--mode parallel`은 실험입니다. 실기기에서 parallel 탭을 확인하기 전에는 기본값이 strict입니다.
- 실기기 효과 검증 기록은 이 저장소에 없습니다.

## 라이선스

MIT. `LICENSE`와 `NOTICE`를 보세요.
