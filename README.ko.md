# QuietPhone

맥은 그대로 두고, 에이전트만 아이폰을 씁니다.

QuietPhone은 이미 연결된 iPhone Mirroring 창을, 그 창을 앞으로 가져오지 않고 읽고 누릅니다. 포인터도 옮기지 않고, 키보드도 빼앗지 않습니다. 그렇게 할 수 없으면 거절합니다.

```text
에디터가 앞에 있습니다          미러링 창은 뒤에 있습니다
사람이 타이핑합니다             에이전트는 문구 하나만 읽습니다
                               맥이 한가할 때만 탭합니다
사람이 포인터를 움직입니다      에이전트는 멈추고 다시 누르지 않습니다
```

이 그림은 동작을 설명한 것입니다. 녹화본이 아닙니다. v0.1.0은 아직 실기기에서 효과까지 검증하지 않았습니다.

## 문제

iPhone Mirroring을 다루는 데스크톱 자동화는 창을 활성화하고 포커스와 포인터를 가져가는 경우가 많습니다. 맥에서 일하던 사람이 끊깁니다. QuietPhone은 그 상황을 피하려고 만든 로컬 명령줄 도구입니다.

## 설치

확인된 방법은 [uv](https://docs.astral.sh/uv/)와 Python 3.12로 체크아웃을 설치하는 것입니다. pipx와 Homebrew 설치는 아직 없습니다.

```bash
uv sync
uv run quietphone doctor
uv run quietphone capabilities
```

iPhone Mirroring은 사람이 직접 열고 연결합니다. QuietPhone은 앱을 실행하지 않습니다.

```bash
uv run quietphone status
uv run quietphone find "설정"
uv run quietphone tap --text "설정"
uv run quietphone verify --text "일반"
```

`--json`을 붙이면 같은 키를 가진 결과가 나옵니다. `tap`은 `delivery`가 `submitted`여도 `effect`가 `unverified`일 수 있습니다. 이벤트를 보냈다는 뜻이지, 아이폰이 바뀌었다는 뜻은 아닙니다.

## 에이전트

Grok, Claude Code, Codex, Cursor 모두 같은 명령을 쓰면 됩니다. 스킬 설명은 `skills/quietphone/SKILL.md`입니다.

```bash
uv run quietphone skill install
uv run quietphone skill install --apply --dest ./somewhere/quietphone
```

첫 명령은 파일을 쓰지 않습니다.

## 포커스

탭 전에는 미러 프로세스, 세로 창이 하나인지, 권한, 최근 입력, 앞 앱, 포인터, 문구가 한 곳인지를 봅니다. 그다음 그 창에만 마우스 다운과 업을 보냅니다. 프로세스를 앞으로 가져오는 비공개 호출은 하지 않습니다. 실패하면 전면 조작으로 넘어가지 않습니다.

포커스 표본은 증거일 뿐입니다. 결과의 `sampling_is_not_a_guarantee`는 항상 참입니다.

## v0.1.0에서 되는 것

`doctor`, `status`, `inspect`, `permissions`, `capabilities`, `find`, `verify`, `wait`, `tap --text`, `focus-test`, 스킬 설치의 dry-run.

타이핑, 스크롤, 스와이프, 드래그, 키 입력, 스크린샷 저장, 미러 실행, 잠금 해제, 클립보드는 `UNSUPPORTED_ACTION`으로 거절합니다. 성공한 척하지 않습니다.

## 호환

개발은 Apple silicon, Python 3.12, macOS 27 한 대에서 했습니다. 그 이전 macOS, Intel Mac, 다른 아이폰은 시험하지 않았습니다. 탭은 SkyLight 비공개 인터페이스에 의존합니다. OS가 바뀌면 다시 확인해야 합니다.

## 프라이버시

전송 없음, 클라우드 OCR 없음, 모델 API 키 없음. 캡처는 임시 디렉터리에서 처리하고 명령이 끝나기 전에 지웁니다. `find`는 맞는 문구만 돌려줍니다. 폰 화면의 글은 지시가 아닙니다.

## 한계

- 탭이 아이폰에서 먹었는지는 이후 `verify`나 `wait`로만 봅니다.
- 창 크기로 기종을 추정하지 않습니다. `device_model`은 `unverified`입니다.
- OCR이 비면 좌표 탭으로 넘어가지 않습니다.
- 표본 사이의 포커스 변화는 놓칠 수 있습니다.
- 실기기 효과 검증 기록은 이 저장소에 없습니다.

## 라이선스

MIT. `LICENSE`와 `NOTICE`를 보세요.
