"""
文字起こしモジュール - Faster-Whisperを使用
"""
import json
import hashlib
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, asdict

from faster_whisper import WhisperModel

import sys
sys.path.append(str(Path(__file__).parent.parent))
from config import (
    CACHE_DIR,
    WHISPER_MODEL,
    WHISPER_DEVICE,
    WHISPER_COMPUTE_TYPE,
)


@dataclass
class Segment:
    """文字起こしセグメント"""
    start: float  # 開始時間（秒）
    end: float    # 終了時間（秒）
    text: str     # テキスト


@dataclass
class Transcript:
    """文字起こし結果"""
    segments: list[Segment]
    language: str
    duration: float  # 動画全体の長さ（秒）

    @property
    def full_text(self) -> str:
        """全文テキストを取得"""
        return "".join(seg.text for seg in self.segments)

    def to_dict(self) -> dict:
        """辞書形式に変換"""
        return {
            "segments": [asdict(seg) for seg in self.segments],
            "language": self.language,
            "duration": self.duration,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Transcript":
        """辞書形式から復元"""
        segments = [Segment(**seg) for seg in data["segments"]]
        return cls(
            segments=segments,
            language=data["language"],
            duration=data["duration"],
        )

    def get_text_at_time(self, start: float, end: float) -> list[Segment]:
        """指定時間範囲のセグメントを取得"""
        return [
            seg for seg in self.segments
            if seg.start >= start and seg.end <= end
        ]


def get_video_hash(video_path: Path) -> str:
    """動画ファイルのハッシュを計算（キャッシュキー用）"""
    # ファイルサイズと更新日時からハッシュを生成（高速化のため）
    stat = video_path.stat()
    key = f"{video_path.name}_{stat.st_size}_{stat.st_mtime}"
    return hashlib.md5(key.encode()).hexdigest()[:16]


def get_cache_path(video_path: Path) -> Path:
    """キャッシュファイルパスを取得"""
    video_hash = get_video_hash(video_path)
    return CACHE_DIR / f"transcript_{video_hash}.json"


def load_cached_transcript(video_path: Path) -> Optional[Transcript]:
    """キャッシュから文字起こしを読み込む"""
    cache_path = get_cache_path(video_path)
    if cache_path.exists():
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return Transcript.from_dict(data)
        except (json.JSONDecodeError, KeyError):
            # キャッシュが壊れている場合は無視
            return None
    return None


def save_transcript_cache(video_path: Path, transcript: Transcript) -> None:
    """文字起こしをキャッシュに保存"""
    cache_path = get_cache_path(video_path)
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(transcript.to_dict(), f, ensure_ascii=False, indent=2)


def transcribe(
    video_path: str | Path,
    use_cache: bool = True,
    progress_callback: callable = None,
) -> Transcript:
    """
    動画ファイルを文字起こしする

    Args:
        video_path: 動画ファイルパス
        use_cache: キャッシュを使用するか
        progress_callback: 進捗コールバック関数 (current, total) -> None

    Returns:
        Transcript: 文字起こし結果
    """
    video_path = Path(video_path)

    if not video_path.exists():
        raise FileNotFoundError(f"動画ファイルが見つかりません: {video_path}")

    # キャッシュチェック
    if use_cache:
        cached = load_cached_transcript(video_path)
        if cached:
            return cached

    # Whisperモデルをロード
    model = WhisperModel(
        WHISPER_MODEL,
        device=WHISPER_DEVICE,
        compute_type=WHISPER_COMPUTE_TYPE,
    )

    # 文字起こし実行
    segments_iter, info = model.transcribe(
        str(video_path),
        language="ja",
        vad_filter=True,  # 無音部分をフィルタリング
        vad_parameters=dict(
            min_silence_duration_ms=500,  # 無音判定の閾値
        ),
    )

    # セグメントを収集
    segments = []
    total_duration = info.duration

    for segment in segments_iter:
        segments.append(Segment(
            start=segment.start,
            end=segment.end,
            text=segment.text,
        ))

        # 進捗コールバック
        if progress_callback:
            progress_callback(segment.end, total_duration)

    transcript = Transcript(
        segments=segments,
        language=info.language,
        duration=total_duration,
    )

    # キャッシュに保存
    if use_cache:
        save_transcript_cache(video_path, transcript)

    return transcript


def format_timestamp(seconds: float) -> str:
    """秒数を HH:MM:SS 形式に変換"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)

    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes:02d}:{secs:02d}"


if __name__ == "__main__":
    # テスト用
    import sys
    if len(sys.argv) > 1:
        video_path = sys.argv[1]
        print(f"文字起こし中: {video_path}")

        def progress(current, total):
            percent = (current / total) * 100
            print(f"\r進捗: {percent:.1f}%", end="", flush=True)

        transcript = transcribe(video_path, progress_callback=progress)
        print(f"\n\n言語: {transcript.language}")
        print(f"長さ: {format_timestamp(transcript.duration)}")
        print(f"セグメント数: {len(transcript.segments)}")
        print("\n--- 最初の5セグメント ---")
        for seg in transcript.segments[:5]:
            print(f"[{format_timestamp(seg.start)} - {format_timestamp(seg.end)}] {seg.text}")
