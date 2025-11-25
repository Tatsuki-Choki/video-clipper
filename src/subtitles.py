"""
テロップ（字幕）モジュール - MoviePyを使用したテキスト合成
"""
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from moviepy import VideoFileClip, TextClip, CompositeVideoClip

import sys
sys.path.append(str(Path(__file__).parent.parent))
from config import (
    SUBTITLE_FONT,
    SUBTITLE_FONT_SIZE,
    SUBTITLE_POSITION,
    SUBTITLE_MARGIN_BOTTOM,
    SUBTITLE_COLORS,
    DEFAULT_SUBTITLE_COLOR,
    SUBTITLE_STROKE_COLOR,
    SUBTITLE_STROKE_WIDTH,
)
from src.transcriber import Transcript, Segment
from src.editor import ClipRange


@dataclass
class SubtitleSegment:
    """字幕セグメント"""
    start: float  # 開始時間（秒）- クリップ内の相対時間
    end: float    # 終了時間（秒）- クリップ内の相対時間
    text: str     # 表示テキスト
    color: str = DEFAULT_SUBTITLE_COLOR  # 文字色


def get_available_fonts() -> list[str]:
    """利用可能なフォント一覧を取得"""
    try:
        from moviepy.video.tools.subtitles import file_to_subtitles
        # MoviePyが認識するフォントを試す
        test_fonts = [
            "Hiragino-Sans-W6",
            "Hiragino Sans W6",
            "HiraginoSans-W6",
            "Hiragino-Sans",
            "Arial-Bold",
            "Arial",
        ]
        return test_fonts
    except Exception:
        return []


def create_subtitle_clip(
    text: str,
    duration: float,
    video_size: tuple[int, int],
    color: str = DEFAULT_SUBTITLE_COLOR,
    font: str = None,
    font_size: int = None,
) -> TextClip:
    """
    字幕クリップを作成

    Args:
        text: 表示テキスト
        duration: 表示時間（秒）
        video_size: 動画サイズ (width, height)
        color: 文字色（色名または16進数）
        font: フォント名
        font_size: フォントサイズ

    Returns:
        TextClip
    """
    font = font or SUBTITLE_FONT
    font_size = font_size or SUBTITLE_FONT_SIZE

    # 色を解決
    if color in SUBTITLE_COLORS:
        color_hex = SUBTITLE_COLORS[color]
    else:
        color_hex = color

    # テキストが長すぎる場合は改行
    max_chars_per_line = video_size[0] // (font_size // 2)
    if len(text) > max_chars_per_line:
        text = wrap_text(text, max_chars_per_line)

    try:
        txt_clip = TextClip(
            text=text,
            font_size=font_size,
            color=color_hex,
            font=font,
            stroke_color=SUBTITLE_STROKE_COLOR,
            stroke_width=SUBTITLE_STROKE_WIDTH,
            method='caption',
            size=(video_size[0] - 100, None),  # 左右に余白
            text_align='center',
        )
    except Exception as e:
        # フォントが見つからない場合はデフォルトフォントを使用
        txt_clip = TextClip(
            text=text,
            font_size=font_size,
            color=color_hex,
            stroke_color=SUBTITLE_STROKE_COLOR,
            stroke_width=SUBTITLE_STROKE_WIDTH,
            method='caption',
            size=(video_size[0] - 100, None),
            text_align='center',
        )

    txt_clip = txt_clip.with_duration(duration)

    # 位置を設定（画面下部中央）
    txt_clip = txt_clip.with_position(
        ('center', video_size[1] - SUBTITLE_MARGIN_BOTTOM - txt_clip.h)
    )

    return txt_clip


def wrap_text(text: str, max_chars: int) -> str:
    """テキストを指定文字数で改行"""
    lines = []
    current_line = ""

    for char in text:
        current_line += char
        if len(current_line) >= max_chars:
            lines.append(current_line)
            current_line = ""

    if current_line:
        lines.append(current_line)

    return "\n".join(lines)


def get_subtitles_for_clips(
    transcript: Transcript,
    clips: list[ClipRange],
) -> list[list[SubtitleSegment]]:
    """
    クリップリストに対応する字幕セグメントを取得

    Args:
        transcript: 文字起こし結果
        clips: クリップリスト

    Returns:
        各クリップに対応する字幕セグメントのリスト
    """
    all_subtitles = []

    for clip in clips:
        clip_subtitles = []
        clip_offset = clip.start  # クリップの開始時間

        for seg in transcript.segments:
            # クリップ範囲内のセグメントを抽出
            if seg.start >= clip.start and seg.end <= clip.end:
                clip_subtitles.append(SubtitleSegment(
                    start=seg.start - clip_offset,
                    end=seg.end - clip_offset,
                    text=seg.text.strip(),
                ))
            elif seg.start < clip.start < seg.end:
                # セグメントがクリップの開始をまたぐ場合
                clip_subtitles.append(SubtitleSegment(
                    start=0,
                    end=seg.end - clip_offset,
                    text=seg.text.strip(),
                ))
            elif seg.start < clip.end < seg.end:
                # セグメントがクリップの終了をまたぐ場合
                clip_subtitles.append(SubtitleSegment(
                    start=seg.start - clip_offset,
                    end=clip.end - clip_offset,
                    text=seg.text.strip(),
                ))

        all_subtitles.append(clip_subtitles)

    return all_subtitles


def add_subtitles_to_video(
    video_clip: VideoFileClip,
    subtitles: list[SubtitleSegment],
    color: str = DEFAULT_SUBTITLE_COLOR,
) -> CompositeVideoClip:
    """
    動画クリップに字幕を追加

    Args:
        video_clip: 動画クリップ
        subtitles: 字幕セグメントのリスト
        color: 文字色

    Returns:
        字幕付きの動画クリップ
    """
    video_size = video_clip.size

    subtitle_clips = []

    for sub in subtitles:
        if not sub.text.strip():
            continue

        duration = sub.end - sub.start
        if duration <= 0:
            continue

        txt_clip = create_subtitle_clip(
            text=sub.text,
            duration=duration,
            video_size=video_size,
            color=sub.color or color,
        )
        txt_clip = txt_clip.with_start(sub.start)
        subtitle_clips.append(txt_clip)

    if subtitle_clips:
        return CompositeVideoClip([video_clip] + subtitle_clips)
    else:
        return video_clip


def merge_short_subtitles(
    subtitles: list[SubtitleSegment],
    min_duration: float = 0.5,
    max_gap: float = 0.3,
) -> list[SubtitleSegment]:
    """
    短い字幕をマージして読みやすくする

    Args:
        subtitles: 字幕セグメントのリスト
        min_duration: 最小表示時間（秒）
        max_gap: マージする最大ギャップ（秒）

    Returns:
        マージされた字幕セグメントのリスト
    """
    if not subtitles:
        return []

    merged = []
    current = subtitles[0]

    for next_sub in subtitles[1:]:
        gap = next_sub.start - current.end
        combined_duration = next_sub.end - current.start

        # 短いギャップでマージ
        if gap <= max_gap and combined_duration <= 5.0:
            current = SubtitleSegment(
                start=current.start,
                end=next_sub.end,
                text=current.text + next_sub.text,
                color=current.color,
            )
        else:
            # 最小時間を確保
            if current.end - current.start < min_duration:
                current = SubtitleSegment(
                    start=current.start,
                    end=current.start + min_duration,
                    text=current.text,
                    color=current.color,
                )
            merged.append(current)
            current = next_sub

    # 最後のセグメント
    if current.end - current.start < min_duration:
        current = SubtitleSegment(
            start=current.start,
            end=current.start + min_duration,
            text=current.text,
            color=current.color,
        )
    merged.append(current)

    return merged


if __name__ == "__main__":
    print("テロップモジュールのテスト")
    print(f"デフォルトフォント: {SUBTITLE_FONT}")
    print(f"フォントサイズ: {SUBTITLE_FONT_SIZE}")
    print(f"利用可能な色:")
    for name, hex_code in SUBTITLE_COLORS.items():
        print(f"  {name}: {hex_code}")
