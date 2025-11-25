"""
フィラー検出モジュール - 「えー」「あのー」などの検出・削除
"""
import re
from dataclasses import dataclass
from pathlib import Path

import sys
sys.path.append(str(Path(__file__).parent.parent))
from config import FILLER_WORDS, FILLER_REMOVE_PADDING
from src.transcriber import Transcript, Segment


@dataclass
class FillerSegment:
    """フィラーセグメント"""
    start: float  # 開始時間（秒）
    end: float    # 終了時間（秒）
    text: str     # フィラーテキスト
    original_segment_index: int  # 元のセグメントインデックス


def build_filler_pattern() -> re.Pattern:
    """フィラー検出用の正規表現パターンを構築"""
    # フィラーワードをエスケープして正規表現に変換
    escaped_words = [re.escape(word) for word in FILLER_WORDS]
    # 長い順にソート（「えーと」が「えー」より先にマッチするように）
    escaped_words.sort(key=len, reverse=True)
    pattern = "|".join(escaped_words)
    return re.compile(f"({pattern})", re.IGNORECASE)


FILLER_PATTERN = build_filler_pattern()


def detect_fillers(transcript: Transcript) -> list[FillerSegment]:
    """
    文字起こし結果からフィラーを検出

    Args:
        transcript: 文字起こし結果

    Returns:
        検出されたフィラーのリスト
    """
    fillers = []

    for idx, segment in enumerate(transcript.segments):
        text = segment.text.strip()

        # セグメント全体がフィラーの場合
        if is_filler_only(text):
            fillers.append(FillerSegment(
                start=segment.start,
                end=segment.end,
                text=text,
                original_segment_index=idx,
            ))
            continue

        # セグメント内のフィラーを検出
        # 注: Whisperのセグメントは通常短いので、
        # セグメント内でのフィラー位置は推定になる
        matches = list(FILLER_PATTERN.finditer(text))
        if matches:
            # セグメントの時間を文字位置に比例して分割
            segment_duration = segment.end - segment.start
            text_len = len(text)

            for match in matches:
                # フィラーの文字位置から時間を推定
                char_start = match.start()
                char_end = match.end()

                # セグメント先頭のフィラーは削除対象
                if char_start == 0:
                    # フィラーの長さに応じた時間を推定
                    filler_ratio = (char_end - char_start) / text_len
                    filler_duration = segment_duration * filler_ratio

                    fillers.append(FillerSegment(
                        start=segment.start,
                        end=segment.start + filler_duration,
                        text=match.group(),
                        original_segment_index=idx,
                    ))

    return fillers


def is_filler_only(text: str) -> bool:
    """テキストがフィラーのみかどうかを判定"""
    text = text.strip()
    if not text:
        return False

    # フィラーワードを除去
    remaining = FILLER_PATTERN.sub("", text)
    # 残りが空白のみなら、フィラーのみ
    return remaining.strip() == ""


def get_segments_without_fillers(
    transcript: Transcript,
    fillers: list[FillerSegment],
) -> list[tuple[float, float]]:
    """
    フィラーを除外した時間範囲のリストを取得

    Args:
        transcript: 文字起こし結果
        fillers: 検出されたフィラーのリスト

    Returns:
        (start, end) のタプルのリスト
    """
    if not fillers:
        return [(0, transcript.duration)]

    # フィラーを開始時間でソート
    sorted_fillers = sorted(fillers, key=lambda f: f.start)

    segments = []
    current_start = 0

    for filler in sorted_fillers:
        # フィラーの前の部分を追加
        filler_start = max(0, filler.start - FILLER_REMOVE_PADDING)
        if filler_start > current_start:
            segments.append((current_start, filler_start))

        # フィラーの後から再開
        current_start = filler.end + FILLER_REMOVE_PADDING

    # 最後のセグメント
    if current_start < transcript.duration:
        segments.append((current_start, transcript.duration))

    return merge_close_segments(segments)


def merge_close_segments(
    segments: list[tuple[float, float]],
    min_gap: float = 0.1,
) -> list[tuple[float, float]]:
    """
    近接するセグメントをマージ

    Args:
        segments: セグメントのリスト
        min_gap: マージする最小ギャップ（秒）

    Returns:
        マージされたセグメントのリスト
    """
    if not segments:
        return []

    merged = [segments[0]]

    for start, end in segments[1:]:
        prev_start, prev_end = merged[-1]

        # 前のセグメントと近接している場合はマージ
        if start - prev_end <= min_gap:
            merged[-1] = (prev_start, end)
        else:
            merged.append((start, end))

    return merged


def estimate_filler_removal_time(fillers: list[FillerSegment]) -> float:
    """フィラー削除による短縮時間を推定"""
    total = 0
    for filler in fillers:
        total += (filler.end - filler.start) + (FILLER_REMOVE_PADDING * 2)
    return total


def format_filler_report(fillers: list[FillerSegment]) -> str:
    """フィラー検出結果のレポートを生成"""
    if not fillers:
        return "フィラーは検出されませんでした。"

    lines = [f"検出されたフィラー: {len(fillers)}箇所"]

    # フィラーの種類別にカウント
    filler_counts = {}
    for filler in fillers:
        text = filler.text
        filler_counts[text] = filler_counts.get(text, 0) + 1

    lines.append("\n種類別:")
    for text, count in sorted(filler_counts.items(), key=lambda x: -x[1]):
        lines.append(f"  「{text}」: {count}回")

    # 削除による短縮時間
    removal_time = estimate_filler_removal_time(fillers)
    lines.append(f"\n削除による短縮時間: 約{removal_time:.1f}秒")

    return "\n".join(lines)


if __name__ == "__main__":
    # テスト用
    from src.transcriber import transcribe, format_timestamp

    import sys
    if len(sys.argv) > 1:
        video_path = sys.argv[1]
        print(f"文字起こし中: {video_path}")

        transcript = transcribe(video_path)
        print(f"文字起こし完了: {len(transcript.segments)}セグメント\n")

        fillers = detect_fillers(transcript)
        print(format_filler_report(fillers))

        if fillers:
            print("\n--- フィラー位置 ---")
            for filler in fillers[:10]:  # 最初の10個
                print(f"[{format_timestamp(filler.start)}] 「{filler.text}」")
