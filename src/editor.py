"""
動画編集モジュール - MoviePyを使用したカット・結合処理
"""
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
import datetime

from moviepy import VideoFileClip, concatenate_videoclips, CompositeVideoClip

import sys
sys.path.append(str(Path(__file__).parent.parent))
from config import (
    OUTPUT_DIR,
    OUTPUT_VIDEO_CODEC,
    OUTPUT_AUDIO_CODEC,
    OUTPUT_VIDEO_BITRATE,
    OUTPUT_AUDIO_BITRATE,
    OUTPUT_FPS,
)
from src.transcriber import Transcript, Segment
from src.fillers import FillerSegment, get_segments_without_fillers


@dataclass
class ClipRange:
    """クリップ範囲"""
    start: float  # 開始時間（秒）
    end: float    # 終了時間（秒）
    label: str = ""  # ラベル（説明）

    @property
    def duration(self) -> float:
        return self.end - self.start


@dataclass
class EditPlan:
    """編集計画"""
    clips: list[ClipRange]  # 抽出するクリップ範囲
    remove_fillers: bool = True  # フィラーを削除するか
    add_subtitles: bool = True  # テロップを追加するか
    subtitle_color: str = "white"  # テロップ色

    @property
    def total_duration(self) -> float:
        """合計時間を計算"""
        return sum(clip.duration for clip in self.clips)


def extract_clip(
    video_path: str | Path,
    start: float,
    end: float,
) -> VideoFileClip:
    """
    動画から指定範囲を抽出

    Args:
        video_path: 動画ファイルパス
        start: 開始時間（秒）
        end: 終了時間（秒）

    Returns:
        抽出されたクリップ
    """
    video = VideoFileClip(str(video_path))
    clip = video.subclipped(start, end)
    return clip


def concatenate_clips(clips: list[VideoFileClip]) -> VideoFileClip:
    """
    複数のクリップを結合

    Args:
        clips: クリップのリスト

    Returns:
        結合されたクリップ
    """
    return concatenate_videoclips(clips, method="compose")


def apply_filler_removal(
    video_path: str | Path,
    clip_range: ClipRange,
    fillers: list[FillerSegment],
) -> list[VideoFileClip]:
    """
    クリップ範囲からフィラーを除去したクリップリストを生成

    Args:
        video_path: 動画ファイルパス
        clip_range: クリップ範囲
        fillers: フィラーリスト

    Returns:
        フィラー除去後のクリップリスト
    """
    # クリップ範囲内のフィラーを抽出
    relevant_fillers = [
        f for f in fillers
        if f.start >= clip_range.start and f.end <= clip_range.end
    ]

    if not relevant_fillers:
        # フィラーがなければそのまま抽出
        return [extract_clip(video_path, clip_range.start, clip_range.end)]

    # ダミーのTranscriptを作成してセグメント計算
    dummy_transcript = Transcript(
        segments=[],
        language="ja",
        duration=clip_range.end,
    )

    # フィラー除去後のセグメントを計算
    segments = get_segments_without_fillers(dummy_transcript, relevant_fillers)

    # クリップ範囲内のセグメントのみを抽出
    clips = []
    for seg_start, seg_end in segments:
        if seg_start >= clip_range.start and seg_end <= clip_range.end:
            clips.append(extract_clip(video_path, seg_start, seg_end))
        elif seg_start < clip_range.start < seg_end:
            # 部分的に重なる場合
            clips.append(extract_clip(video_path, clip_range.start, min(seg_end, clip_range.end)))
        elif seg_start < clip_range.end < seg_end:
            clips.append(extract_clip(video_path, max(seg_start, clip_range.start), clip_range.end))

    return clips if clips else [extract_clip(video_path, clip_range.start, clip_range.end)]


def execute_edit(
    video_path: str | Path,
    edit_plan: EditPlan,
    fillers: Optional[list[FillerSegment]] = None,
    transcript: Optional[Transcript] = None,
    output_path: Optional[str | Path] = None,
    progress_callback: callable = None,
) -> Path:
    """
    編集計画を実行して動画を出力

    Args:
        video_path: 元動画ファイルパス
        edit_plan: 編集計画
        fillers: フィラーリスト（remove_fillers=Trueの場合に使用）
        transcript: 文字起こし結果（テロップ用）
        output_path: 出力パス（省略時は自動生成）
        progress_callback: 進捗コールバック

    Returns:
        出力ファイルパス
    """
    from src.subtitles import (
        get_subtitles_for_clips,
        add_subtitles_to_video,
        merge_short_subtitles,
    )

    video_path = Path(video_path)

    # 出力パスを生成
    if output_path is None:
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = OUTPUT_DIR / f"{video_path.stem}_clip_{timestamp}.mp4"
    else:
        output_path = Path(output_path)

    all_clips = []
    total_clips = len(edit_plan.clips)

    # テロップ用の字幕を準備
    subtitles_list = None
    if edit_plan.add_subtitles and transcript:
        subtitles_list = get_subtitles_for_clips(transcript, edit_plan.clips)

    for idx, clip_range in enumerate(edit_plan.clips):
        if progress_callback:
            progress_callback(idx, total_clips, f"クリップ {idx + 1}/{total_clips} を処理中")

        if edit_plan.remove_fillers and fillers:
            # フィラー除去あり
            clips = apply_filler_removal(video_path, clip_range, fillers)
            # フィラー除去した場合は結合してから字幕を付ける
            if len(clips) > 1:
                combined = concatenate_clips(clips)
            else:
                combined = clips[0]

            # テロップを追加
            if subtitles_list and idx < len(subtitles_list):
                subtitles = merge_short_subtitles(subtitles_list[idx])
                combined = add_subtitles_to_video(
                    combined, subtitles, edit_plan.subtitle_color
                )

            all_clips.append(combined)
        else:
            # フィラー除去なし
            clip = extract_clip(video_path, clip_range.start, clip_range.end)

            # テロップを追加
            if subtitles_list and idx < len(subtitles_list):
                subtitles = merge_short_subtitles(subtitles_list[idx])
                clip = add_subtitles_to_video(
                    clip, subtitles, edit_plan.subtitle_color
                )

            all_clips.append(clip)

    if progress_callback:
        progress_callback(total_clips, total_clips, "クリップを結合中")

    # クリップを結合
    if len(all_clips) > 1:
        final_clip = concatenate_clips(all_clips)
    else:
        final_clip = all_clips[0]

    if progress_callback:
        progress_callback(total_clips, total_clips, "動画を書き出し中")

    # 動画を書き出し
    final_clip.write_videofile(
        str(output_path),
        codec=OUTPUT_VIDEO_CODEC,
        audio_codec=OUTPUT_AUDIO_CODEC,
        bitrate=OUTPUT_VIDEO_BITRATE,
        audio_bitrate=OUTPUT_AUDIO_BITRATE,
        fps=OUTPUT_FPS,
        logger=None,  # ログを抑制
    )

    # クリーンアップ
    final_clip.close()
    for clip in all_clips:
        try:
            clip.close()
        except Exception:
            pass

    return output_path


def get_video_duration(video_path: str | Path) -> float:
    """動画の長さを取得"""
    with VideoFileClip(str(video_path)) as video:
        return video.duration


def preview_edit_plan(edit_plan: EditPlan) -> str:
    """編集計画のプレビューを生成"""
    from src.transcriber import format_timestamp

    lines = ["編集計画:"]
    lines.append("-" * 40)

    for idx, clip in enumerate(edit_plan.clips, 1):
        start_str = format_timestamp(clip.start)
        end_str = format_timestamp(clip.end)
        duration_str = format_timestamp(clip.duration)
        label = f" - {clip.label}" if clip.label else ""
        lines.append(f"{idx}. [{start_str} - {end_str}] ({duration_str}){label}")

    lines.append("-" * 40)
    lines.append(f"合計時間: {format_timestamp(edit_plan.total_duration)}")
    lines.append(f"フィラー削除: {'あり' if edit_plan.remove_fillers else 'なし'}")
    lines.append(f"テロップ: {'あり' if edit_plan.add_subtitles else 'なし'}")

    return "\n".join(lines)


if __name__ == "__main__":
    # テスト用
    import sys
    if len(sys.argv) > 1:
        video_path = sys.argv[1]
        print(f"動画の長さを取得: {video_path}")

        duration = get_video_duration(video_path)
        from src.transcriber import format_timestamp
        print(f"長さ: {format_timestamp(duration)}")

        # テスト編集計画
        plan = EditPlan(
            clips=[
                ClipRange(start=0, end=10, label="テスト"),
            ],
            remove_fillers=False,
            add_subtitles=False,
        )
        print("\n" + preview_edit_plan(plan))
