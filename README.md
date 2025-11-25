# Video Clipper - 動画切り抜きツール

長時間動画から面白い部分を**自然言語で指示**して自動的に切り抜くPythonツールです。

## 特徴

- **自然言語で編集指示**: 「〇〇の話を2分くらいで切り抜いて」のように指示するだけ
- **自動文字起こし**: Faster-Whisperによる高精度な日本語音声認識
- **フィラー自動削除**: 「えー」「あのー」などの不要な言葉を自動検出・削除
- **テロップ自動挿入**: 発話内容を字幕として自動追加（色変更可能）
- **トピック解析**: Gemini AIが動画の内容を分析し、話題ごとに分類
- **低コスト**: Gemini 2.0 Flashを使用し、1動画あたり約0.2円で処理

## 動作環境

- Python 3.10以上
- macOS / Linux / Windows
- FFmpeg

## セットアップ

### ステップ1: リポジトリをクローン

```bash
git clone https://github.com/Tatsuki-Choki/video-clipper.git
cd video-clipper
```

### ステップ2: Python仮想環境を作成（推奨）

```bash
# 仮想環境を作成
python -m venv venv

# 仮想環境を有効化
source venv/bin/activate  # macOS/Linux
# venv\Scripts\activate  # Windows
```

### ステップ3: 依存パッケージをインストール

```bash
pip install -r requirements.txt
```

### ステップ4: FFmpegをインストール

FFmpegは動画処理に必要です。

**macOS（Homebrewを使用）:**
```bash
brew install ffmpeg
```

**Ubuntu/Debian:**
```bash
sudo apt update
sudo apt install ffmpeg
```

**Windows:**
1. [FFmpeg公式サイト](https://ffmpeg.org/download.html)からダウンロード
2. 解凍してパスを通す
3. コマンドプロンプトで `ffmpeg -version` が動作することを確認

### ステップ5: Gemini APIキーを取得・設定

1. [Google AI Studio](https://aistudio.google.com/apikey) にアクセス
2. Googleアカウントでログイン
3. 「Create API Key」をクリックしてAPIキーを生成
4. 環境変数に設定：

```bash
# macOS/Linux
export GEMINI_API_KEY="your-api-key-here"

# .bashrc や .zshrc に追加して永続化（推奨）
echo 'export GEMINI_API_KEY="your-api-key-here"' >> ~/.zshrc
source ~/.zshrc
```

```powershell
# Windows (PowerShell)
$env:GEMINI_API_KEY="your-api-key-here"

# 永続化する場合はシステム環境変数に追加
```

## 使い方

### 基本コマンド

```bash
python clipper.py <動画ファイルのパス>
```

### 使用例

```bash
# 動画を指定して実行
python clipper.py ~/Videos/podcast.mp4

# フルパスで指定
python clipper.py /Users/username/Downloads/interview.mov
```

### 実行の流れ

ツールを実行すると、以下の手順で処理が進みます：

#### 1. 文字起こし
動画の音声をテキストに変換します。初回は時間がかかりますが、2回目以降はキャッシュを使用して高速化されます。

#### 2. フィラー検出
「えー」「あのー」などの不要な言葉を自動検出します。

#### 3. トピック解析
Gemini AIが動画の内容を分析し、話題ごとに分類して一覧表示します。

#### 4. 編集指示の入力
自然言語で切り抜きたい内容を指示します。
- 例: 「AIの話を2分くらいで」
- 例: 「面白いところを切り抜いて」
- 例: 「質問コーナーの部分だけ」

#### 5. 編集計画の確認
AIが提案する編集計画を確認します。問題なければ実行します。

#### 6. 動画出力
編集を実行し、`output/` フォルダに動画を出力します。

### 実行例（対話の流れ）

```
$ python clipper.py ~/Videos/podcast.mp4

╭─────────────────────────────╮
│ 動画切り抜きツール v1.0      │
╰─────────────────────────────╯

[1/4] 文字起こし
文字起こし中... ━━━━━━━━━━━━━ 100% 0:05:32

ファイル      podcast.mp4
長さ          01:32:45
セグメント数  1,523
文字数        45,678

[2/4] フィラー検出
検出されたフィラー: 234箇所

[3/4] トピック解析

検出されたトピック:
┌───┬─────────────────┬────────────────────┬──────────────────────┐
│ # │ 時間            │ タイトル           │ 内容                 │
├───┼─────────────────┼────────────────────┼──────────────────────┤
│ 1 │ 00:00 - 05:30   │ オープニング       │ 挨拶と近況報告       │
│ 2 │ 05:30 - 35:00   │ AIツールの話       │ ChatGPTの活用法      │
│ 3 │ 35:00 - 65:00   │ プログラミング談義 │ 最近のトレンド       │
└───┴─────────────────┴────────────────────┴──────────────────────┘

どのように切り抜きますか？
例: 「○○の話を2分くらいで」「面白いところを切り抜いて」

指示: AIツールの面白い話を2分くらいで

編集計画:
┌───┬─────────────────┬────────┬──────────────────────────┐
│ # │ 時間            │ 長さ   │ 内容                     │
├───┼─────────────────┼────────┼──────────────────────────┤
│ 1 │ 08:15 - 08:45   │ 00:30  │ ChatGPTで仕事が変わった話│
│ 2 │ 15:30 - 16:20   │ 00:50  │ 実際の活用事例           │
│ 3 │ 22:00 - 22:40   │ 00:40  │ おすすめプロンプト       │
└───┴─────────────────┴────────┴──────────────────────────┘

合計時間: 02:00
フィラー削除: あり
テロップ: あり

テロップの色を選択してください:
  1. white
  2. yellow
  3. red
  4. cyan
番号を入力 [1]: 1

この計画で編集を実行しますか？ [Y/n]: y

[4/4] 動画編集
編集中... 0:00:45

╭──────────────────────────────────────────────────╮
│ 完了!                                            │
│                                                  │
│ 出力ファイル: output/podcast_clip_20241125.mp4  │
╰──────────────────────────────────────────────────╯
```

## 設定のカスタマイズ

`config.py` を編集して各種設定を変更できます。

### Whisperモデルの変更

精度と速度のトレードオフに応じて選択できます：

```python
WHISPER_MODEL = "large-v3"  # tiny, base, small, medium, large-v2, large-v3
```

| モデル | 精度 | 速度 | 必要VRAM |
|--------|------|------|----------|
| tiny | 低 | 最速 | 1GB |
| base | 中 | 速い | 1GB |
| small | 中 | 普通 | 2GB |
| medium | 高 | 遅い | 5GB |
| large-v3 | 最高 | 最遅 | 10GB |

### LLMモデルの変更

```python
LLM_MODEL = "gemini-2.0-flash"  # デフォルト（高速・安価）
# LLM_MODEL = "gemini-1.5-flash"  # 代替
# LLM_MODEL = "gemini-1.5-pro"    # より高精度（コスト高）
```

### テロップの色

使用可能な色を追加・変更できます：

```python
SUBTITLE_COLORS = {
    "white": "#FFFFFF",
    "yellow": "#FFFF00",
    "red": "#FF0000",
    "cyan": "#00FFFF",
    "green": "#00FF00",
    "orange": "#FFA500",
}
```

### フィラーワードの追加

検出するフィラーワードをカスタマイズできます：

```python
FILLER_WORDS = [
    "えー", "えーと", "えーっと", "えっと",
    "あー", "あのー", "あの", "あのね",
    "まあ", "まー",
    "なんか", "なんだろう",
    # 追加したいワードをここに
]
```

## ディレクトリ構成

```
video-clipper/
├── clipper.py          # メインスクリプト
├── config.py           # 設定ファイル
├── requirements.txt    # 依存パッケージ
├── src/
│   ├── transcriber.py  # 文字起こし（Faster-Whisper）
│   ├── fillers.py      # フィラー検出
│   ├── editor.py       # 動画編集（MoviePy）
│   ├── analyzer.py     # LLM解析（Gemini API）
│   └── subtitles.py    # テロップ生成
├── cache/              # 文字起こしキャッシュ（自動生成）
└── output/             # 出力先（自動生成）
```

## トラブルシューティング

### 「GEMINI_API_KEY が設定されていません」

環境変数にAPIキーを設定してください：

```bash
export GEMINI_API_KEY="your-api-key-here"
```

設定を確認するには：
```bash
echo $GEMINI_API_KEY
```

### 文字起こしが遅い

`config.py` でより軽量なモデルを選択してください：

```python
WHISPER_MODEL = "small"  # または "base", "tiny"
```

GPUがある場合は自動的に使用されますが、明示的に設定することもできます：
```python
WHISPER_DEVICE = "cuda"  # NVIDIA GPU
WHISPER_DEVICE = "cpu"   # CPUのみ
```

### メモリ不足エラー

- より軽量なWhisperモデル（`small` や `base`）を使用
- 長時間動画は事前に分割することを検討

### フォントが見つからない

macOS以外の環境では `config.py` のフォント設定を変更してください：

```python
# Linux
SUBTITLE_FONT = "Noto-Sans-CJK-JP"

# Windows
SUBTITLE_FONT = "Yu-Gothic-Bold"

# 汎用（フォールバック）
SUBTITLE_FONT = "Arial"
```

### 「FFmpegが見つかりません」

FFmpegがインストールされているか確認してください：
```bash
ffmpeg -version
```

インストールされていない場合は、セットアップのステップ4を参照してください。

## 技術スタック

| コンポーネント | 技術 |
|--------------|------|
| 音声認識 | [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper) |
| 動画編集 | [MoviePy](https://zulko.github.io/moviepy/) |
| LLM | [Gemini API](https://ai.google.dev/) (2.0 Flash) |
| CLI UI | [Rich](https://rich.readthedocs.io/) |

## コスト目安

| 項目 | コスト |
|------|--------|
| 文字起こし（Whisper） | 無料（ローカル実行） |
| LLM（Gemini 2.0 Flash） | 約0.2円/動画 |
| **合計** | **約0.2円/動画** |

※ 1時間の動画を処理した場合の目安

## ライセンス

MIT License

## 貢献

Issue や Pull Request を歓迎します。

## 更新履歴

- **v1.0** - 初回リリース
  - Gemini 2.0 Flash対応
  - 自然言語による編集指示
  - フィラー自動削除
  - テロップ自動挿入
