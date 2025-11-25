# Video Clipper - 動画切り抜きツール

長時間動画から面白い部分を**自然言語で指示**して自動的に切り抜くPythonツールです。

## 特徴

- **自然言語で編集指示**: 「〇〇の話を2分くらいで切り抜いて」のように指示するだけ
- **自動文字起こし**: Faster-Whisperによる高精度な日本語音声認識
- **フィラー自動削除**: 「えー」「あのー」などの不要な言葉を自動検出・削除
- **テロップ自動挿入**: 発話内容を字幕として自動追加（色変更可能）
- **トピック解析**: LLMが動画の内容を分析し、話題ごとに分類

## 動作環境

- Python 3.10以上
- macOS / Linux / Windows
- FFmpeg

## セットアップ

### 1. リポジトリをクローン

```bash
git clone https://github.com/YOUR_USERNAME/video-clipper.git
cd video-clipper
```

### 2. Python仮想環境を作成（推奨）

```bash
python -m venv venv
source venv/bin/activate  # macOS/Linux
# venv\Scripts\activate  # Windows
```

### 3. 依存パッケージをインストール

```bash
pip install -r requirements.txt
```

### 4. FFmpegをインストール

**macOS:**
```bash
brew install ffmpeg
```

**Ubuntu/Debian:**
```bash
sudo apt update
sudo apt install ffmpeg
```

**Windows:**
[FFmpeg公式サイト](https://ffmpeg.org/download.html)からダウンロードしてパスを通してください。

### 5. APIキーを設定

Claude APIを使用するため、Anthropic APIキーが必要です。

```bash
export ANTHROPIC_API_KEY="your-api-key-here"
```

> **Note**: APIキーは[Anthropic Console](https://console.anthropic.com/)から取得できます。

## 使い方

### 基本的な使い方

```bash
python clipper.py <動画ファイル>
```

### 実行例

```bash
python clipper.py ~/Videos/podcast.mp4
```

### 実行の流れ

1. **文字起こし**: 動画の音声をテキストに変換（初回のみ、以降はキャッシュを使用）
2. **フィラー検出**: 不要な言葉を自動検出
3. **トピック解析**: LLMが内容を分析してトピック一覧を表示
4. **編集指示**: ユーザーが自然言語で切り抜き内容を指示
5. **編集計画確認**: 提案された編集計画を確認
6. **動画出力**: 編集を実行して動画を出力

### 対話例

```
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

### Whisperモデル

精度と速度のトレードオフに応じて選択：

```python
WHISPER_MODEL = "large-v3"  # tiny, base, small, medium, large-v2, large-v3
```

| モデル | 精度 | 速度 | VRAM |
|--------|------|------|------|
| tiny | 低 | 最速 | 1GB |
| base | 中 | 速い | 1GB |
| small | 中 | 普通 | 2GB |
| medium | 高 | 遅い | 5GB |
| large-v3 | 最高 | 最遅 | 10GB |

### テロップの色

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

### フィラーワード

検出するフィラーワードを追加・削除できます：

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
│   ├── analyzer.py     # LLM解析（Claude API）
│   └── subtitles.py    # テロップ生成
├── cache/              # 文字起こしキャッシュ
└── output/             # 出力先
```

## トラブルシューティング

### 「ANTHROPIC_API_KEY が設定されていません」

環境変数にAPIキーを設定してください：

```bash
export ANTHROPIC_API_KEY="your-api-key-here"
```

### 文字起こしが遅い

`config.py` でより軽量なモデルを選択：

```python
WHISPER_MODEL = "small"  # または "base", "tiny"
```

### メモリ不足エラー

- より軽量なWhisperモデルを使用
- 動画を事前に短く分割

### フォントが見つからない

macOS以外の環境では `config.py` のフォント設定を変更：

```python
SUBTITLE_FONT = "Arial"  # または環境に合わせて変更
```

## 技術スタック

- **音声認識**: [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper)
- **動画編集**: [MoviePy](https://zulko.github.io/moviepy/)
- **LLM**: [Claude API](https://www.anthropic.com/api) (Haiku)
- **CLI UI**: [Rich](https://rich.readthedocs.io/)

## ライセンス

MIT License

## 貢献

Issue や Pull Request を歓迎します。
