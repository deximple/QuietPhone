<div align="center">

<img src="docs/images/icon.svg" width="112" height="112" alt="">

# QuietPhone

**Mac はあなたのまま。エージェントには iPhone を。**

ローカルの AI エージェントが iPhone ミラーリング越しに iPhone を読み取り、タップするためのコマンドラインツールです。
あなたは別のアプリで入力を続けられます。邪魔をせずにできないときは、実行を断ります。

[![CI](https://img.shields.io/github/actions/workflow/status/deximple/QuietPhone/test.yml?branch=main&style=flat-square&label=CI)](https://github.com/deximple/QuietPhone/actions/workflows/test.yml)
![alpha](https://img.shields.io/badge/status-alpha-111?style=flat-square)
![macOS 27](https://img.shields.io/badge/macOS-27%20tested-111?style=flat-square&logo=apple&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12-111?style=flat-square&logo=python&logoColor=white)
[![MIT](https://img.shields.io/badge/license-MIT-111?style=flat-square)](LICENSE)

[English](README.md) · [한국어](README.ko.md) · **日本語** · [简体中文](README.zh-Hans.md) · [Español](README.es.md)

<a href="#インストール"><img src="https://img.shields.io/badge/%E3%81%AF%E3%81%98%E3%82%81%E3%82%8B-QuietPhone%20%E3%82%92%E3%82%A4%E3%83%B3%E3%82%B9%E3%83%88%E3%83%BC%E3%83%AB-0A84FF?style=for-the-badge&logo=apple&logoColor=white" alt="はじめる: QuietPhone をインストール"></a>

<br>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/run-dark.svg">
  <img src="docs/images/run-light.svg" width="760" alt="記録された 5.29 秒の実行 1 回: 742 サンプルすべてで人のアプリが前面のまま、うち 75 サンプルでポインタが動き、ミラーがフォーカスを取ったのは 0 サンプル、タップ 1 回で iPhone が taps 0 から taps 1 に変わった">
</picture>

<sub>これは測定であり、モックアップではありません。実機の iPhone での記録 1 回から描いています。1 回の実行は成功率ではありません。</sub>

</div>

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

## できること

|  |  |
|---|---|
| **バックグラウンドでタップ** | ウインドウ ID を指定して、位置つきの押下を 1 回だけミラーウインドウに送ります。ウインドウを前面に出さず、ポインタを動かさず、キーボード入力もクリップボードも使いません。 |
| **あなたに譲る** | ミラーが前面かキーボードを持っているとき、またはポインタが iPhone のウインドウ上にあるときは、止まって何も送りません。 |
| **指定したものだけを押す** | `tap --text "Allow"` には、ちょうど「Allow」というラベルが必要です。「Don't Allow」は押しません。一致が 2 つあれば、推測せずに断ります。 |
| **わかっていることだけを言う** | タップは「完了」ではなく `submitted` です。iPhone が変わったかどうかは別の `verify` で確かめます。届いたか不明なときは不明と報告し、二度送りません。 |
| **Mac の外に出ない** | OCR は端末内で動きます。クラウドもテレメトリもモデルの API キーもありません。キャプチャはコマンドが返る前に削除されます。 |

## 動作の様子

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/session-dark.svg">
    <img src="docs/images/session-light.svg" width="760" alt="3 つのコマンドとその出力。Next への parallel タップは、ほかの Mac アプリを使っている間に送信される。verify はラベル count 24 を見つける。strict タップは Mac が直前に使われたため HUMAN_ACTIVE で断られる。">
  </picture>
</p>

1. **タップ** — エージェントが iPhone の `Next` を押します。あなたは入力を続けます。ミラーウインドウは後ろのままです。
2. **確認** — 画面を読み直して新しいラベルを見つけます。それまでタップを完了とは呼びません。
3. **譲る** — strict モードでは、あなたが Mac を使っている間はタップしません。そう伝えて止まります。

<sub>コマンドと出力は実際のものです。iPhone は写真ではなく描いた図です。実機の画面のスクリーンショットは保存していません。</sub>

## タップの流れ

1. **見る** — `quietphone find "Settings"` はミラーウインドウだけをキャプチャし、一致したラベルを返します。画面上のほかの内容は返しません。
2. **確かめる** — 入力の前に、ミラーウインドウが 1 つであること、そのウインドウをあなたが承認していること、無害な画面であること、あなたが iPhone を使っていないことを確認します。
3. **タップ** — ミラーアプリにアクティブだと伝え、1 回押し、非アクティブに戻ったと伝えます。前面のアプリとキーボードは変わりません。これは前・途中・後で確認します。
4. **確認** — `quietphone verify --text "General"` は画面を読み直し、変化があるかどうかを伝えます。

最初に `session confirm` でウインドウを承認します。承認は 15 分間有効で、ウインドウが動くかミラーが再起動すると終わります。

## インストール

**必要なもの:** iPhone ミラーリングが動く Mac、[uv](https://docs.astral.sh/uv/)、Python 3.12。Apple シリコンの macOS 27 で開発・テストしています。

```bash
git clone https://github.com/deximple/QuietPhone.git
cd QuietPhone
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv python install 3.12
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv sync --all-groups --python 3.12
npm install -g agent-desktop
uv run quietphone doctor
```

- [agent-desktop](https://github.com/vercel-labs/agent-desktop) はウインドウを確認する別のプログラムです。タップには必要で、読み取りには不要です。
- macOS は**画面収録**と**アクセシビリティ**の許可を求めます。許可は Python ではなく、ターミナルやエージェントアプリなど、コマンドを実行するアプリのものです。[docs/permissions.md](docs/permissions.md) を参照してください。
- `pipx` と Homebrew でのインストールはまだありません。

## はじめかた

iPhone ミラーリングは自分で開き、iPhone を接続してください。QuietPhone は起動も再接続もロック解除もしません。

```bash
uv run quietphone status                      # ミラーウインドウはちょうど 1 つ?
uv run quietphone session confirm             # そのウインドウを 15 分間承認
uv run quietphone find "Settings"             # 読む
uv run quietphone tap --text "Settings"       # タップ、strict モード
uv run quietphone verify --text "General"     # iPhone は変わった?
```

どのコマンドにも `--json` を付けると安定した結果オブジェクトが得られます。`--mode parallel` を付けると、実行中もほかのアプリで作業を続けられます。

## コマンド

| コマンド | すること | 入力を送るか |
|---|---|---|
| `doctor` | Mac を点検: 権限、補助プログラム、ポインタのヒットテスト | いいえ |
| `status` · `inspect` | ミラーウインドウを探す。画面の文字は表示しない | いいえ |
| `session confirm` · `status` · `clear` | 対象ウインドウを承認・確認・解除 | いいえ |
| `find TEXT` | その文字を含むラベルを一覧 | いいえ |
| `verify --text TEXT` | ラベル 1 つが画面にあるかを答える | いいえ |
| `wait --text TEXT` | ラベルを最大 30 秒待つ | いいえ |
| `tap --text TEXT` | ちょうどその文字のラベル 1 つを押す | **はい、1 回** |
| `focus-test` | フォーカスとポインタをサンプリング | いいえ |
| `skill install` | エージェント用スキルをコピー。`--apply --dest` を付けなければ試行のみ | いいえ |

文字入力、スクロール、スワイプ、ドラッグ、キー操作、スクリーンショット、ミラーの起動、ロック解除、クリップボードは `UNSUPPORTED_ACTION` を返します。見せかけの実装はなく、前面に出して代行することもありません。

## 2 つのモード

|  | `strict`（既定） | `parallel`（実験的） |
|---|---|---|
| 別のアプリで入力中、またはポインタを動かしている | 断る | 続ける |
| ポインタが iPhone のウインドウ上にある | 断る | 断る |
| ミラーが前面かキーボードを持っている | 断る | 断る |
| ポインタの下のウインドウを特定できない | 断る | 断る |
| 画面を読んでいる間 | システムのアイドル時間を使う | フォーカスとポインタを約 40 ms ごとにサンプリング |

コマンドの途中で一度でも検出した衝突は、そのコマンドの間は有効です。サンプルには隙間があるため、すべての結果に `sampling_is_not_a_guarantee: true` が付きます。

## 断るとき

断るときは必ず `code` が付きます。表に書いてある場合を除き、何も送りません。

| コード | 理由 | 対処 |
|---|---|---|
| `HUMAN_ACTIVE` | あなたが Mac を使っている（strict）、またはポインタが iPhone のウインドウ上にある | ポインタを別のアプリへ動かすか、手を止める |
| `FOCUS_CHANGED` · `POINTER_CHANGED` | 確認の途中でフォーカスかポインタが変わった | もう一度見る。`delivery` が `submitted` なら、先に iPhone を確認する |
| `ACTIVITY_UNKNOWN` | ポインタの下のウインドウを特定できなかった | `doctor` を実行する |
| `TARGET_NOT_FOUND` | ちょうどその文字で、確信の持てるラベルがない | `find` の結果からラベルをコピーする |
| `TARGET_AMBIGUOUS` | そのラベルが 2 か所以上にある | 1 か所だけに出る画面へ移動する |
| `TARGET_CHANGED` | 2 回の読み取りの間に画面が変わった | もう一度見る |
| `SENSITIVE_SCREEN` | 画面にパスワード、PIN、パスキー、支払いなどの語がある | その画面は自分で離れる |
| `MIRROR_NOT_CONNECTED` · `MIRROR_NOT_RUNNING` | ミラーが一時停止、中断、または閉じている | 自分で再接続する |
| `DEVICE_IDENTITY_UNVERIFIED` | このウインドウに有効な承認がない | `session confirm` |
| `DELIVERY_UNKNOWN` | 押下が届いた可能性がある。**入力が送られたかもしれない唯一の場合です** | 何よりも先に `verify`。もう一度タップしない |
| `HOST_FAILURE` | macOS の呼び出しか agent-desktop が失敗した | `doctor` を実行する |

終了コード: `0` 完了、`2` 使い方の誤り、`3` 拒否、`4` 見つからない・ミラーなし、`5` あいまい、`6` 配信または効果が不明。

## 実機の iPhone で確認したこと

2026-12-18、macOS 27.2.1 で、タップ回数を数える合成ページを対象に確認しました。記録は [docs/evidence](docs/evidence/2026-12-18) にあります。

| 確認 | 結果 |
|---|---|
| parallel モードで 10 回連続タップ | 10 回すべてが iPhone を変え、1 回につき 1 カウント。後半の 6 回は人がほかのアプリで作業中 |
| strict モード | 静かな瞬間の 2 回のタップが iPhone を変えた。人が作業中の 6 回の試行は `HUMAN_ACTIVE` で断り、iPhone には触れなかった |
| 人が作業中の parallel タップ | iPhone が `taps 0` から `taps 1` に変わった。冒頭の図はこの実行 |
| 人のポインタが iPhone のウインドウ上にあるとき | `find`、`verify`、タップの事前確認がすべて `HUMAN_ACTIVE` で断った。ポインタが離れると読み取りは再びできた |
| 実際のコントロール | `tap --text "data:"` が Safari のアドレスバーを開いた |
| ミラーが前面かキーボードを取った回数 | 12 回の実行、独立した 53,003 サンプル中 0 |
| 重複タップ | なし。カウンタは一度も飛ばなかった |
| 現在のタップ手順で | 17 回中 17 回がカウンタを変えた |
| **それ以前** | **5 回中 3 回。** ミラーが実際にアクティブだった直後の最初の押下は効いた。2 回目と 3 回目は送信されたが何も起きなかった。`tap` は成功とは言わず、`verify` がそれを報告した |

この失敗が、タップの前にミラーアプリへアクティブだと伝えるようにした理由です。参考にした 2 つのプロジェクトも同じことをしています。1 台の iPhone での 17 回のタップは成功率ではありません。タップしたのは Safari の合成テストページだけで、実際のアプリではありません。iOS のバージョンと機種は記録していません。[docs/verification.md](docs/verification.md) を参照してください。

## プライバシーと安全

- ネットワーク通信、テレメトリ、モデルの API キーはありません。OCR は Mac 上で動きます。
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

- ジェスチャは 1 つ: 文字ラベルへのタップ。文字入力、スクロール、アイコンだけのボタンは不可。
- タップは送信されても効果がないことがあります。必ず `verify` してください。
- 実機でタップしたのは Safari の合成テストページだけです。実際のアプリはまだです。
- 画面の文字は英語と韓国語として読み取ります。日本語を含むほかの言語のラベルは試しておらず、見つからないことがあります。
- parallel モードは実験的です。既定は strict です。
- フォーカスは連続監視ではなくサンプリングです。サンプルの間隔より短い変化は見逃すことがあります。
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
