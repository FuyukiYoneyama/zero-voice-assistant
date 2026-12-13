# Zero Voice Assistant for Cardputer Zero

<img src="zero_voice_100.png" alt="Zero Voice Assistant icon" width="100">

M5Stack Cardputer Zeroで、音声でMuse Ember 1.1と会話するための非公式アプリです。Meta、M5Stack、AQUESTとは公式な関係はありません。

SPACEキーを長押しして話し、離すと録音がMeta Model APIへ送られます。Emberが音声の聞き取りと返答生成を行い、返答はCardputer Zero上のAquesTalk Piで読み上げられます。

```text
SPACE長押し録音
  -> Muse Ember 1.1（音声入力、web_search有効）
  -> 返答テキスト
  -> AquesTalk Pi（Zero上で音声合成）
  -> スピーカー再生
```

外部のPCや自宅サーバーは経由しません。必要なのはCardputer Zero、ネットワーク接続、利用者自身のMeta Model APIキーです。

## 必要なもの

- M5Stack Cardputer Zero
- ネットワーク接続
- Meta Model APIキー（`MODEL_API_KEY`）
- AquesTalk Pi
- Python 3、Pillow、Noto CJKフォント
- PipeWireの`pw-record` / `pw-play`、`pactl`

Debian系パッケージの例:

```sh
sudo apt install python3-pil fonts-noto-cjk pipewire-bin pulseaudio-utils curl
```

## インストール

このリポジトリをCardputer Zeroへコピーし、次を実行します。

```sh
sh install.sh
```

インストーラは次を行います。

- `zero_voice.py`を`~/zero-voice/`へ配置
- アイコンを`/usr/share/APPLaunch/share/images/zero_voice_100.png`へ配置
- APPLaunch用`zero-voice.desktop`を作成
- AquesTalk Piがなければ、公式配布元からダウンロードして`~/zero-voice/aquestalkpi/`へ配置

AquesTalk Pi本体と辞書は再配布条件のため、このリポジトリには含めていません。利用条件は公式ページで確認してください。

- https://www.a-quest.com/products/aquestalkpi.html

## APIキーの設定

APIキーはリポジトリやアプリ本体に入れず、Cardputer Zero上の次のファイルへ保存します。

```sh
mkdir -p ~/.config/zero-voice
printf 'MODEL_API_KEY=%s\n' 'YOUR_API_KEY' > ~/.config/zero-voice/env
chmod 600 ~/.config/zero-voice/env
```

`YOUR_API_KEY`を利用者自身のキーに置き換えてください。キーをGitHubへコミットしないでください。コマンド履歴にキーを残したくない場合は、エディタでファイルを作成してください。

同じファイルに、任意でアシスタント名と利用者名も設定できます。

```sh
ASSISTANT_NAME=アシスタント
USER_NAME=利用者
```

## 使い方

APPLaunchから「Muse」を起動します。

| キー | 動作 |
|---|---|
| SPACE長押し | 録音開始。離すと送信 |
| ESC | 再生中は再生中止。それ以外は終了 |
| 4 | 履歴を次へ送る |
| 5 | 履歴を消去 |
| 6 / 7 | 音量を下げる / 上げる |
| 8 | 最後の返答を再生 |
| F / X | 表示テキストをスクロール |
| Enter | 選択中の履歴を再生 |

録音中は画面全体が赤くなり、考え中は青くなります。

## データの扱い

- 録音した音声は、聞き取りと返答生成のためMeta Model APIへ送信されます。録音の一時ファイルは処理後に削除されます。
- 会話履歴と返答WAVは`~/zero-voice/history.log`と`~/zero-voice/history/`へ保存されます。履歴ディレクトリは`700`、履歴ファイルは`600`に設定されます。
- APIキーは`~/.config/zero-voice/env`から読みます。
- 天気やニュースなど最新情報が必要な質問では、Emberの`web_search`ツールを使います。

API利用料は利用者自身のアカウントに課金されます。利用前にMeta Model APIの料金と上限設定を確認してください。

## ファイル

- `zero_voice.py` — アプリ本体
- `zero_voice_100.png` — APPLaunch用アイコン
- `install.sh` — Cardputer Zeroへの配置とAquesTalk Pi取得
- `env.example` — APIキー設定ファイルの例
- `LICENSE` — MIT License

## ライセンス

MIT Licenseです。詳細は`LICENSE`を参照してください。AquesTalk Pi本体と辞書は含まれておらず、その利用条件は別途適用されます。

## 注意

- これは非公式アプリです。Meta、M5Stack、AQUESTの公式製品ではありません。
- AquesTalk Piは個人の非営利利用では無償です。それ以外の利用ではAQUESTの使用ライセンスが必要です。利用条件は公式ページで確認してください。
- Meta Model APIの利用規約、年齢条件、地域別利用ポリシーを確認してください。
  - https://dev.meta.ai/legal/terms-of-service
  - https://dev.meta.ai/legal/geographic-use-policy
- Emberの返答やweb検索結果が常に正しいとは限りません。
