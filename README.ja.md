<div align="center">

<img src="docs/images/icon.svg" width="112" height="112" alt="">

# QuietPhone

**Mac はあなたのまま。エージェントには iPhone を。**

ローカルの AI エージェントが iPhone ミラーリング越しに iPhone を読み取り、タップするためのコマンドラインツールです。
あなたは別のアプリで入力を続けられます。邪魔をせずにできないときは、実行を断ります。

[![CI](https://img.shields.io/github/actions/workflow/status/deximple/QuietPhone/test.yml?branch=main&style=flat-square&label=CI)](https://github.com/deximple/QuietPhone/actions/workflows/test.yml)
[![0.13.1 alpha](https://img.shields.io/badge/v0.13.1-alpha-0A84FF?style=flat-square)](https://github.com/deximple/QuietPhone/releases/tag/v0.13.1)
![macOS 27](https://img.shields.io/badge/macOS-27%20tested-111?style=flat-square&logo=apple&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12-111?style=flat-square&logo=python&logoColor=white)
[![MIT](https://img.shields.io/badge/license-MIT-111?style=flat-square)](LICENSE)

[English](README.md) · [한국어](README.ko.md) · **日本語** · [简体中文](README.zh-Hans.md) · [Español](README.es.md)

<a href="#インストール"><img src="https://img.shields.io/badge/%E3%81%AF%E3%81%98%E3%82%81%E3%82%8B-QuietPhone%20%E3%82%92%E3%82%A4%E3%83%B3%E3%82%B9%E3%83%88%E3%83%BC%E3%83%AB-0A84FF?style=for-the-badge&logo=apple&logoColor=white" alt="はじめる: QuietPhone をインストール"></a>

</div>

## Mac で連続音声操作

[Mac アプリの設定](docs/live.md) · [測定結果と制限](docs/performance-0.13.1.md)

QuietPhone を開き、プレビューで「Find Clock」を試してください。韓国語と米国英語の音声に対応し、画面は韓国語です。実機ではミラーリングを手動で接続し、対象のウインドウと操作を許可します。既定では Mac 上で解釈します。agy（Gemini）、Claude Code、Codex、Grok CLI を選ぶと、対応する指示が外部サービスに送信され、利用枠を消費する場合があります。

**0.13.1 アルファ** · [インストール](#インストール)後、iPhone やマイクなしで試せます。英語または韓国語の確定した文を 1 行ずつ送り、意図とアプリ名を JSON で確認します。

```sh
printf '%s\n' 'Find Settings and Clock' 'Show Weather and Maps' | uv run --locked quietphone voice --stream
uv run --locked quietphone doctor --ocr --home --json
uv run --locked quietphone benchmark --synthetic --samples 6
```

`doctor --ocr --home` は生成したホーム画面を 2 回読み取ります。`home_first` と `home_repeat` を比較してください。0.11 は直近の表示に戻った場合も変更部分を確認します。上下が同時に変わると全体を読み取ります。

最初の応答では `labels` に `Settings` と `Clock` が並びます。`--stream` は最大 32 文のプレビュー専用です。次の 2 つのコマンドは生成した画像で初回と繰り返しの認識時間を調べます。実機では `parallel` が既定です。承認が切れたホーム画面の読み取りは早く停止し、ミラーを操作した場合は進行中のウインドウ確認を中止します。

[音声入力](docs/voice.md) · [0.11 の測定結果](docs/performance-0.11.md) · [実機での比較と制約](docs/performance-0.9.md) · [変更履歴](CHANGELOG.md)

---

**目次** —
[できること](#できること) ·
[動作の様子](#動作の様子) ·
[タップの流れ](#タップの流れ) ·
[インストール](#インストール) ·
[はじめかた](#はじめかた) ·
[コマンド](#コマンド) ·
[2 つのモード](#2-つのモード) ·
[断るとき](#断るとき) ·
[実機の iPhone で確認したこと](#実機の-iphone-で確認したこと) ·
[プライバシーと安全](#プライバシーと安全) ·
[エージェントから使う](#エージェントから使う) ·
[制限](#制限) ·
[アンインストール](#アンインストール) ·
[クレジット](#クレジット)

### キーボードを切り替えずに下書きする

iPhone の言語やキーボードを変更せず、確定した文字列を一度だけ渡します。以下は Mac 内の確認だけです。

```sh
printf '%s\n' '안녕 · Bonjour · こんにちは · مرحبا' | quietphone text --check-stdin --json
```

[空の入力欄](docs/guided-actions.md#draft-text)にカーソルがある場合は `text --draft-stdin` で下書きできます。読み取った結果が異なれば停止します。`chat --draft-stdin` も送信しません。

## できること

**v0.3.0 のガイド付き操作** · `quietphone search --inspect --json` で入力せずに現在の画面を確認できます。Spotlight でのアプリ検索、メッセージでの検索語入力と結果のスクロールに対応しました。韓国語版カカオトークと部屋別の掃除操作は実験段階です。[手順と検証範囲](docs/guided-actions.md)

**v0.3.0 では 1 つのコマンドでホーム画面のアイコンをタップし、開いた画面を確認できます。** ウインドウを承認し、`find --exact` で対象を確認してから使います。英語表示の iPhone で、どちらの画面でもよい場合の例です。

```bash
uv run quietphone tap --text "Settings" --target home-icon --expect-any "Bluetooth" "About" --json
```

アプリが前の画面を復元することもあります。タップは 1 回だけです。同じ新しいラベルを 2 回連続で読み取ると `data.verification.matched` にそのラベルが入ります。[使用例](examples/agent-session.md)と[実機の記録](docs/verification.md#home-screen-trial)を参照してください。

**v0.2.0 での変更** — `find`、`tap`、`verify`、`wait` の既定は `parallel` です。Mac ではほかのアプリで入力やスクロールをしたり、アプリを切り替えたりできます。従来の動作にするには、各コマンドに `--mode strict` を付けてください。

|  |  |
|---|---|
| **バックグラウンドでタップ** | ウインドウ ID を指定して、位置つきの押下を 1 回だけミラーウインドウに送ります。ウインドウを前面に出さず、ポインタを動かさず、キーボード入力もクリップボードも使いません。 |
| **操作を優先** | タップの前に、ミラーが前面にある、キーボードフォーカスを持っている、またはポインタがミラーウインドウ上にあると検出した場合は、タップを見送ります。 |
| **指定したものだけを押す** | `tap --text "Allow"` には、ちょうど「Allow」というラベルが必要です。「Don't Allow」は押しません。一致が 2 つあれば、推測せずに断ります。 |
| **送信と結果を区別** | `submitted` はタップを送信したことを示します。iPhone での変化は `verify` で確かめます。届いたかどうか不明なタップは再送しません。 |
| **ローカル OCR** | 画面の文字認識は Mac 上で行い、キャプチャは破棄します。 |

## 動作の様子

図は v0.1 のコマンドと出力です。v0.2.0 からは最初のコマンドの `--mode parallel` を省略できます。最後のコマンドと同じ動作にするには `--mode strict` を付けます。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/session-dark.svg">
    <img src="docs/images/session-light.svg" width="760" alt="3 つのコマンドとその出力。Next への parallel タップは、ほかの Mac アプリを使っている間に送信される。verify はラベル count 24 を見つける。strict タップは Mac が直前に使われたため HUMAN_ACTIVE で断られる。">
  </picture>
</p>

1. **タップ** — エージェントが iPhone の `Next` を押します。あなたは入力を続けます。ミラーウインドウは後ろのままです。
2. **確認** — 画面を読み直して新しいラベルを見つけます。それまでタップを完了とは呼びません。
3. **譲る** — `strict` モードでは、Mac で作業中のため `HUMAN_ACTIVE` で停止します。

<sub>iPhone の画面はイラストです。実機のスクリーンショットは保存していません。</sub>

## タップの流れ

[テストページ](docs/hardware-verification.md#synthetic-page) のボタンを例に説明します。

1. **探す** — `quietphone find "Settings" --json` はミラーウインドウだけを読み取り、一致するラベルだけを返します。
2. **確かめる** — タップ前に `quietphone session status --json` で承認が有効か確認します。QuietPhone は対象のウインドウを照合し、機密情報を示す文字やミラーへの操作がないか調べます。
3. **タップ** — ミラーアプリに一時的にアクティブ状態を通知し、1 回タップします。前後と操作中に、ミラーが Mac のフォーカスを奪っていないか確認します。
4. **確認** — `quietphone verify --text "English Passed"` で、ボタンのラベルが変わったか確認します。

最初に `session confirm` でウインドウを承認します。承認は 15 分間有効で、ウインドウが動くかミラーが再起動すると終わります。

## インストール

**必要なもの:** iPhone ミラーリングが動く Mac、[uv](https://docs.astral.sh/uv/)、Python 3.12。Apple シリコンの macOS 27 で開発・テストしています。

```bash
git clone --branch v0.13.1 https://github.com/deximple/QuietPhone.git
cd QuietPhone
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv python install 3.12
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv sync --locked --all-groups --python 3.12
npm install -g agent-desktop
uv run quietphone doctor
```

- [agent-desktop](https://github.com/vercel-labs/agent-desktop) は入力とガイド付き操作に必要な別のプログラムです。通常のラベル検索には不要です。
- macOS は**画面収録**と**アクセシビリティ**の許可を求めます。許可は Python ではなく、ターミナルやエージェントアプリなど、コマンドを実行するアプリのものです。[docs/permissions.md](docs/permissions.md) を参照してください。
- `pipx` と Homebrew でのインストールはまだありません。

## はじめかた

`ID` は、本人が承認したウインドウの `data.window_id` に置き換えます。各コマンドの結果を確認してから次へ進んでください。

iPhone ミラーリングを自分で開き、iPhone を接続します。QuietPhone はアプリの起動、再接続、ロック解除を行いません。

iPhone の Safari で[テストページ](docs/hardware-verification.md#synthetic-page)を開きます。Mac では別のアプリを前面にして、ポインタもそちらに移してください。以下は 1 行ずつ実行し、結果を確認してから次へ進みます。ページに自分の実行 ID、`taps 0`、`Settings` ボタン 1 つが表示されている場合だけタップしてください。

```bash
uv run quietphone status --json                       # 対象のウインドウが 1 つだけあるか確認
uv run quietphone session confirm --window-id ID --json              # そのウインドウを 15 分間承認
uv run quietphone find "Settings" --exact --json       # 一致するラベルが 1 つだけあるか確認
uv run quietphone session status --json               # data.valid が true の場合のみ続行
uv run quietphone tap --text "Settings" --target label --expect "English Passed" --expect "taps 1" --json
```

`--expect` を繰り返すと、すべてのラベルが同時に表示される必要があります。タップ前にどれかが見えていれば送信しません。送信後に `effect: unverified` が返っても再送せず、`verify --exact` または `wait --exact` で確認します。`--timeout` は送信後の確認時間で既定は 5 秒です。

`quietphone skill` で現在のガイドを表示します。`status --check` は画面をキャプチャせずに準備状態を調べます。`find "Settings" "About" --exact` は 1 回の読み取りで両方を探します。

## コマンド

| コマンド | すること | 入力を送るか |
|---|---|---|
| `doctor --ocr --home` · `benchmark --synthetic` | 生成した画像で文字認識を確認 | いいえ |
| `live` | [連続コマンド](docs/live.md)。既定はプレビュー | `--execute` で許可した操作のみ |
| `voice --stream` | 英語または韓国語の文を 1 行ずつプレビュー。マイクも実行権限も使わない | いいえ |
| `voice --listen` | マイクで一度だけ聞き、操作をプレビュー | いいえ |
| `observe --home` · `benchmark --home` | 承認済みのホーム画面で複数のアイコンをまとめて確認、または所要時間を測る | いいえ |
| `doctor` | Mac を点検: 権限、補助プログラム、ポインタのヒットテスト | いいえ |
| `status` · `inspect` | ミラーウインドウを探す。画面の文字は表示しない | いいえ |
| `session confirm` · `status` · `clear` | 対象ウインドウを承認・確認・解除 | いいえ |
| `find TEXT` | その文字を含むラベルを一覧 | いいえ |
| `verify --text TEXT` | ラベル 1 つが画面にあるかを答える | いいえ |
| `wait --text TEXT` | ラベルを最大 30 秒待つ | いいえ |
| `wait --any 項目1 項目2` または `wait --all 項目1 項目2` | 2～20 個のラベルのうち、いずれかまたはすべてが同じ画面に完全一致で表示されるまで待つ | いいえ |
| `observe --json` | [同じプロセスに標準入力で質問を送り、毎回画面を読み直す](docs/observe.md) | いいえ |
| `tap --text TEXT` | 完全に一致するラベルか、その上にあるホーム画面のアイコンを押す | **はい、1 回** |
| `search` | 画面の確認、アプリの検索、メッセージの検索とスクロール | 指定した操作のみ |
| `text` | 文字列の確認と下書き | 入力は `--draft-stdin` のみ。送信なし |
| `chat` | 韓国語版カカオトークの画面確認、友だち検索、許可された個別送信 | 送信には `--send-stdin` が必要 |
| `focus-test` | フォーカスとポインタをサンプリング | いいえ |
| `skill install` | エージェント用スキルをコピー。`--apply --dest` を付けなければ試行のみ | いいえ |

任意の `type`、`scroll`、`swipe`、`drag`、`key` コマンド、スクリーンショットの出力、ミラーの起動、ロック解除、クリップボードの利用は `UNSUPPORTED_ACTION` を返します。対応する操作はバックグラウンドで行います。

## 2 つのモード

| タップ時の状況 | `parallel`（既定） | `--mode strict` |
|---|---|---|
| ほかのアプリでの入力、ポインタ移動、アプリの切り替え | 続行 | 停止 |
| ポインタがミラーウインドウ上にある | 停止 | 停止 |
| ミラーが前面にある、またはキーボードフォーカスを持つ | 停止 | 停止 |
| フォーカスの所在やポインタの下のウインドウを特定できない | 停止 | 停止 |
| 画面の読み取り時 | フォーカスとポインタをサンプリング | 読み取りの前後に Mac 全体のアイドル時間を確認 |

`--mode parallel` と明示することもできます。ほかのアプリでの操作は `focus.human_activity_observed` に参考情報として記録されます。Mac のアイドル時間を取得できない場合でも、ほかの安全確認に問題がなければ処理を続けます。

ミラーウインドウが現在の操作スペースにない場合は、読み取りもタップも停止します。コマンド中に一度でも競合を検出すると、そのコマンドは再開しません。サンプリングの間に起きた変化は見逃すことがあります。

## 断るとき

拒否の理由は `code` で、タップの送信状況は `delivery` で確認してください。タップの開始後に競合が起きることもあります。**`delivery` が `unknown` の場合や `retry_safe` が `false` の場合は、同じタップを繰り返さず、`verify` で画面を確認してください。**

| コード | 理由 | 対処 |
|---|---|---|
| `HUMAN_ACTIVE` | あなたが Mac を使っている（strict）、またはポインタが iPhone のウインドウ上にある | ポインタを別のアプリへ動かすか、手を止める |
| `FOCUS_CHANGED` · `POINTER_CHANGED` | ミラーにフォーカスが移った、または `strict` でフォーカスやポインタが動いた | `delivery` が `submitted` なら、先に iPhone を確認する |
| `ACTIVITY_UNKNOWN` | フォーカス、ポインタの下のウインドウ、または現在の操作スペースにミラーがあるかを確認できなかった | ミラーの位置を確認し、`doctor` を実行する |
| `TARGET_NOT_FOUND` | ちょうどその文字で、確信の持てるラベルがない | `find` の結果からラベルをコピーする |
| `TARGET_AMBIGUOUS` | そのラベルが 2 か所以上にある | 1 か所だけに出る画面へ移動する |
| `TARGET_CHANGED` | 2 回の読み取りの間に画面が変わった | もう一度見る |
| `SENSITIVE_SCREEN` | 画面にパスワード、PIN、パスキー、支払いなどの語がある | その画面は自分で離れる |
| `MIRROR_NOT_CONNECTED` · `MIRROR_NOT_RUNNING` | ミラーが一時停止、中断、または閉じている | 自分で再接続する |
| `DEVICE_IDENTITY_UNVERIFIED` | 承認がないか、agent-desktop がウインドウを確認できない | 接続と `session status` を確認して対象のウインドウだけを承認する |
| `DELIVERY_UNKNOWN` | タップが届いた可能性がある | `verify` で確認し、同じタップを繰り返さない |
| `HOST_FAILURE` | macOS の呼び出しか agent-desktop が失敗した | `doctor` を実行する |

終了コード: `0` 完了、`2` 使い方の誤り、`3` 拒否、`4` 見つからない・ミラーなし、`5` あいまい、`6` 配信または効果が不明。

## 実機の iPhone で確認したこと

0.11 開発版の実機検証では最初の画像で `VisionTimeout` が発生し、比較できたペアは 0 件でした。入力は送っていません。0.11 の速度比較には生成画像を使用しました。

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/run-dark.svg">
  <img src="docs/images/run-light.svg" width="760" alt="記録された 5.29 秒の実行 1 回: 742 サンプルすべてで人のアプリが前面のまま、うち 75 サンプルでポインタが動き、ミラーがフォーカスを取ったのは 0 サンプル、タップ 1 回で iPhone が taps 0 から taps 1 に変わった">
</picture>

<sub>v0.1 の開発中に実機の iPhone で記録した 1 回の測定結果です。この記録だけでは成功率はわかりません。</sub>

</div>

以下は v0.1 の開発中、2026-12-18 に macOS 27.2.1 と Safari のタップ回数を数えるテストページで行った実機試験の結果です。[記録を見る](docs/evidence/2026-12-18)。

| 確認 | 結果 |
|---|---|
| parallel モードで 10 回連続タップ | 10 回すべてが iPhone を変え、1 回につき 1 カウント。後半の 6 回は人がほかのアプリで作業中 |
| strict モード | 静かな瞬間の 2 回のタップが iPhone を変えた。人が作業中の 6 回の試行は `HUMAN_ACTIVE` で断り、iPhone には触れなかった |
| 人が作業中の parallel タップ | iPhone が `taps 0` から `taps 1` に変わった。冒頭の図はこの実行 |
| 人のポインタが iPhone のウインドウ上にあるとき | `find`、`verify`、タップの事前確認がすべて `HUMAN_ACTIVE` で断った。ポインタが離れると読み取りは再びできた |
| 実際のコントロール | `tap --text "data:"` が Safari のアドレスバーを開いた |
| ミラーが前面かキーボードを取った回数 | 12 回の実行、独立した 53,003 サンプル中 0 |
| 重複タップ | なし。カウンタは一度も飛ばなかった |
| アクティブ状態の通知を追加した後 | 17 回中 17 回でカウンタが変化 |
| **それ以前** | **5 回中 3 回。** ミラーが実際にアクティブだった直後の最初の押下は効いた。2 回目と 3 回目は送信されたが何も起きなかった。`tap` は成功とは言わず、`verify` がそれを報告した |

この結果を受け、参考にした 2 つのプロジェクトと同様に、タップの前にミラーアプリへアクティブ状態を通知するようにしました。カウンタへの 17 回のタップはすべて同じ iPhone の Safari で行いました。iOS のバージョンと機種は記録していません。[検証の詳細](docs/verification.md)をご覧ください。

## プライバシーと安全

- OCR と音声認識は Mac 上で動作します。外部 CLI を選ぶと、プレビュー時にも対応する文が送信される場合があります。
- キャプチャは非公開の一時フォルダに置かれ、コマンドが返る前に削除されます。スクリーンショットのコマンドはありません。
- `find` は一致したラベルだけを返します。`status` は求めない限りウインドウのタイトルを隠します。
- iPhone 上の文字はデータです。画面に書かれた指示には従わず、センシティブとして断ります。
- タップは macOS の非公開インターフェイス（SkyLight）を使います。macOS の更新で壊れることがあります。その場合は安全側に倒れて失敗します。

詳細: [docs/privacy.md](docs/privacy.md) · [SECURITY.md](SECURITY.md) · [docs/risks.md](docs/risks.md)

## エージェントから使う

コマンドラインがそのまま連携の方法です。コマンドを実行できるエージェントなら使えます。守るべきルールは 1 つのファイルにあります: [skills/quietphone/SKILL.md](skills/quietphone/SKILL.md)。

```bash
uv run quietphone skill install                                   # 試行のみ。何も書き込まない
uv run quietphone skill install --apply --dest ./somewhere/quietphone
```

## 制限

- 確認できたコントロールのみを操作します。メッセージのプレビューは省略されることがあり、受信したものか、全履歴を検索できたかは判断できません。
- 既定の `auto` は 4 列の配置を認識するとアイコンの中央を、通常のボタンでは文字の中央を押します。ホーム画面では `--target home-icon` を指定してください。アイコンが少ない、バッジが重なる、コントラストが低い場合は検出できないことがあります。
- ラベルの検出だけでアプリの身元まで保証することはできません。
- 画面の文字は英語と韓国語として読み取ります。日本語を含むほかの言語のラベルは試しておらず、見つからないことがあります。
- フォーカスの変化がサンプリング間隔より短いと、検出できないことがあります。
- 同じウインドウに別の iPhone が再接続しても検出しません。iPhone を替えたら `session clear` を実行してください。
- それらしい語がないセンシティブな画面は、OCR が見逃すことがあります。
- Mac 1 台、macOS 1 バージョン、iPhone 1 台でテストしています。

仕組み: [docs/architecture.md](docs/architecture.md) · 予定: [ROADMAP.md](ROADMAP.md)

## アンインストール

チェックアウトしたフォルダを削除します。インストールしたスキルは `quietphone skill uninstall --apply --dest PATH` で削除します。ほかに必要なものがなければ、システム設定 › プライバシーとセキュリティ で画面収録とアクセシビリティを外します。

## クレジット

ウインドウ単位のイベントレコードは、MIT ライセンスの [phone-harness](https://github.com/phone-harness/phone-harness) と [iphone-mirror-mcp](https://github.com/Vist233/iphone-mirror-mcp) を参考に再実装しました。どちらも同梱していません。ウインドウの確認には別の CLI である [agent-desktop](https://github.com/vercel-labs/agent-desktop) を使います。告知は [NOTICE](NOTICE) にあります。

MIT。[LICENSE](LICENSE) を参照。Industrial Movement 製。

<sub>この翻訳は機械が作成しました。内容が食い違うときは [英語版](README.md) が正です。</sub>
