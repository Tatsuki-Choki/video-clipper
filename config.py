"""
動画切り抜きアプリケーション設定ファイル
"""
import os
from pathlib import Path

# プロジェクトルート
PROJECT_ROOT = Path(__file__).parent

# ディレクトリ設定
CACHE_DIR = PROJECT_ROOT / "cache"
OUTPUT_DIR = PROJECT_ROOT / "output"

# キャッシュ・出力ディレクトリを作成
CACHE_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# Whisper設定
WHISPER_MODEL = "large-v3"  # tiny, base, small, medium, large-v2, large-v3
WHISPER_DEVICE = "auto"  # auto, cpu, cuda
WHISPER_COMPUTE_TYPE = "auto"  # auto, int8, float16, float32

# LLM設定（Gemini API）
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
LLM_MODEL = "gemini-2.0-flash"  # 高速・安価モデル

# テロップ設定
SUBTITLE_FONT = "Hiragino-Sans-W6"  # ヒラギノ角ゴシック W6（太め）
SUBTITLE_FONT_SIZE = 48
SUBTITLE_POSITION = ("center", "bottom")  # 画面下部中央
SUBTITLE_MARGIN_BOTTOM = 50  # 下端からのマージン（ピクセル）

# テロップ色設定
SUBTITLE_COLORS = {
    "white": "#FFFFFF",
    "yellow": "#FFFF00",
    "red": "#FF0000",
    "cyan": "#00FFFF",
    "green": "#00FF00",
    "orange": "#FFA500",
}
DEFAULT_SUBTITLE_COLOR = "white"

# テロップスタイル
SUBTITLE_STROKE_COLOR = "#000000"  # 縁取り色（黒）
SUBTITLE_STROKE_WIDTH = 2  # 縁取り太さ

# フィラー設定（日本語）
FILLER_WORDS = [
    "えー", "えーと", "えーっと", "えっと",
    "あー", "あのー", "あの", "あのね",
    "まあ", "まー",
    "なんか", "なんだろう",
    "その", "そのー",
    "ほら", "ほらほら",
    "ね", "ねー",
    "うーん", "うん", "んー",
    "こう", "こうね",
]

# フィラー検出設定
FILLER_MIN_SILENCE_DURATION = 0.3  # フィラー前後の無音判定（秒）
FILLER_REMOVE_PADDING = 0.1  # フィラー削除時の前後パディング（秒）

# 動画出力設定
OUTPUT_VIDEO_CODEC = "libx264"
OUTPUT_AUDIO_CODEC = "aac"
OUTPUT_VIDEO_BITRATE = "5000k"
OUTPUT_AUDIO_BITRATE = "192k"
OUTPUT_FPS = 30
