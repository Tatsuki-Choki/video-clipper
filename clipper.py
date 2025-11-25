#!/usr/bin/env python3
"""
動画切り抜きアプリケーション - メインスクリプト

使い方:
    python clipper.py <動画ファイル>
"""
import sys
import argparse
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
from rich.prompt import Prompt, Confirm
from rich.panel import Panel
from rich.text import Text

from config import SUBTITLE_COLORS, OUTPUT_DIR
from src.transcriber import transcribe, format_timestamp, Transcript
from src.fillers import detect_fillers, format_filler_report, FillerSegment
from src.analyzer import analyze_topics, generate_edit_plan, format_topics_table, Topic
from src.editor import execute_edit, preview_edit_plan, EditPlan, ClipRange
from src.subtitles import (
    get_subtitles_for_clips,
    add_subtitles_to_video,
    merge_short_subtitles,
)

console = Console()


def print_header():
    """ヘッダーを表示"""
    header = Text()
    header.append("動画切り抜きツール", style="bold blue")
    header.append(" v1.0", style="dim")
    console.print(Panel(header, expand=False))


def print_step(step: int, total: int, message: str):
    """ステップを表示"""
    console.print(f"\n[bold cyan][{step}/{total}][/bold cyan] {message}")


def transcribe_video(video_path: Path) -> Transcript:
    """動画を文字起こし"""
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("文字起こし中...", total=100)

        def update_progress(current: float, total: float):
            percent = (current / total) * 100
            progress.update(task, completed=percent)

        transcript = transcribe(video_path, progress_callback=update_progress)
        progress.update(task, completed=100)

    return transcript


def display_transcript_info(transcript: Transcript, video_path: Path):
    """文字起こし情報を表示"""
    table = Table(show_header=False, box=None)
    table.add_column("項目", style="dim")
    table.add_column("値")

    table.add_row("ファイル", video_path.name)
    table.add_row("長さ", format_timestamp(transcript.duration))
    table.add_row("セグメント数", str(len(transcript.segments)))
    table.add_row("文字数", f"{len(transcript.full_text):,}")

    console.print(table)


def display_topics(topics: list[Topic]):
    """トピック一覧を表示"""
    if not topics:
        console.print("[yellow]トピックが検出されませんでした。[/yellow]")
        return

    table = Table(title="検出されたトピック")
    table.add_column("#", style="dim", width=3)
    table.add_column("時間", width=15)
    table.add_column("タイトル", width=30)
    table.add_column("内容", width=40)

    for idx, topic in enumerate(topics, 1):
        time_range = f"{format_timestamp(topic.start)} - {format_timestamp(topic.end)}"
        table.add_row(str(idx), time_range, topic.title, topic.summary)

    console.print(table)


def display_edit_plan(edit_plan: EditPlan, fillers: list[FillerSegment]):
    """編集計画を表示"""
    table = Table(title="編集計画")
    table.add_column("#", style="dim", width=3)
    table.add_column("時間", width=15)
    table.add_column("長さ", width=8)
    table.add_column("内容", width=40)

    for idx, clip in enumerate(edit_plan.clips, 1):
        time_range = f"{format_timestamp(clip.start)} - {format_timestamp(clip.end)}"
        duration = format_timestamp(clip.duration)
        table.add_row(str(idx), time_range, duration, clip.label)

    console.print(table)

    # サマリー
    console.print()
    console.print(f"[bold]合計時間:[/bold] {format_timestamp(edit_plan.total_duration)}")
    console.print(f"[bold]フィラー削除:[/bold] {'あり' if edit_plan.remove_fillers else 'なし'}")

    if edit_plan.remove_fillers and fillers:
        # 選択範囲内のフィラー数を計算
        filler_count = sum(
            1 for f in fillers
            for clip in edit_plan.clips
            if clip.start <= f.start <= clip.end
        )
        if filler_count > 0:
            console.print(f"[dim]  → {filler_count}箇所のフィラーを削除予定[/dim]")

    console.print(f"[bold]テロップ:[/bold] {'あり' if edit_plan.add_subtitles else 'なし'}")


def get_user_instruction() -> str:
    """ユーザーの編集指示を取得"""
    console.print()
    console.print("[bold]どのように切り抜きますか？[/bold]")
    console.print("[dim]例: 「○○の話を2分くらいで」「面白いところを切り抜いて」[/dim]")

    instruction = Prompt.ask("\n指示")
    return instruction


def select_subtitle_color() -> str:
    """テロップ色を選択"""
    console.print("\n[bold]テロップの色を選択してください:[/bold]")

    colors = list(SUBTITLE_COLORS.keys())
    for idx, color in enumerate(colors, 1):
        console.print(f"  {idx}. {color}")

    choice = Prompt.ask("番号を入力", default="1")

    try:
        idx = int(choice) - 1
        if 0 <= idx < len(colors):
            return colors[idx]
    except ValueError:
        pass

    return "white"


def execute_with_progress(
    video_path: Path,
    edit_plan: EditPlan,
    fillers: list[FillerSegment],
    transcript: Transcript,
) -> Path:
    """編集を実行して進捗を表示"""
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("編集中...", total=None)

        def update_progress(current: int, total: int, message: str):
            progress.update(task, description=message)

        output_path = execute_edit(
            video_path=video_path,
            edit_plan=edit_plan,
            fillers=fillers if edit_plan.remove_fillers else None,
            transcript=transcript if edit_plan.add_subtitles else None,
            progress_callback=update_progress,
        )

    return output_path


def main():
    """メイン処理"""
    parser = argparse.ArgumentParser(description="動画切り抜きツール")
    parser.add_argument("video", help="動画ファイルのパス")
    parser.add_argument("--no-cache", action="store_true", help="キャッシュを使用しない")
    args = parser.parse_args()

    video_path = Path(args.video)

    if not video_path.exists():
        console.print(f"[red]エラー: ファイルが見つかりません: {video_path}[/red]")
        sys.exit(1)

    print_header()

    # Step 1: 文字起こし
    print_step(1, 4, "文字起こし")
    transcript = transcribe_video(video_path)
    display_transcript_info(transcript, video_path)

    # Step 2: フィラー検出
    print_step(2, 4, "フィラー検出")
    fillers = detect_fillers(transcript)
    console.print(f"検出されたフィラー: [bold]{len(fillers)}[/bold]箇所")

    # Step 3: トピック解析
    print_step(3, 4, "トピック解析")

    with console.status("LLMでトピックを解析中..."):
        try:
            topics = analyze_topics(transcript)
        except Exception as e:
            console.print(f"[yellow]トピック解析をスキップ: {e}[/yellow]")
            topics = []

    display_topics(topics)

    # ユーザー指示を取得
    instruction = get_user_instruction()

    # 編集計画を生成
    with console.status("編集計画を生成中..."):
        try:
            edit_plan = generate_edit_plan(transcript, topics, instruction)
        except Exception as e:
            console.print(f"[red]エラー: 編集計画の生成に失敗しました: {e}[/red]")
            sys.exit(1)

    if not edit_plan.clips:
        console.print("[yellow]指定された内容に合致する部分が見つかりませんでした。[/yellow]")
        sys.exit(0)

    # 編集計画を表示
    console.print()
    display_edit_plan(edit_plan, fillers)

    # テロップ色を選択
    if edit_plan.add_subtitles:
        subtitle_color = select_subtitle_color()
        edit_plan.subtitle_color = subtitle_color
        console.print(f"[dim]テロップ色: {subtitle_color}[/dim]")

    # 確認
    console.print()
    if not Confirm.ask("この計画で編集を実行しますか？"):
        console.print("[yellow]キャンセルしました。[/yellow]")
        sys.exit(0)

    # Step 4: 編集実行
    print_step(4, 4, "動画編集")
    output_path = execute_with_progress(video_path, edit_plan, fillers, transcript)

    # 完了
    console.print()
    console.print(Panel(
        f"[bold green]完了![/bold green]\n\n出力ファイル: [blue]{output_path}[/blue]",
        title="結果",
        expand=False,
    ))


if __name__ == "__main__":
    main()
