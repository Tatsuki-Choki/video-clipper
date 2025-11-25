"""
LLM解析モジュール - Gemini APIを使用したトピック解析・編集計画生成
"""
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import google.generativeai as genai

import sys
sys.path.append(str(Path(__file__).parent.parent))
from config import GEMINI_API_KEY, LLM_MODEL
from src.transcriber import Transcript, Segment, format_timestamp
from src.editor import EditPlan, ClipRange


@dataclass
class Topic:
    """トピック"""
    start: float  # 開始時間（秒）
    end: float    # 終了時間（秒）
    title: str    # トピックタイトル
    summary: str  # 要約


def get_model() -> genai.GenerativeModel:
    """Geminiモデルを取得"""
    if not GEMINI_API_KEY:
        raise ValueError(
            "GEMINI_API_KEYが設定されていません。\n"
            "環境変数 GEMINI_API_KEY を設定してください。"
        )
    genai.configure(api_key=GEMINI_API_KEY)
    return genai.GenerativeModel(LLM_MODEL)


def prepare_transcript_for_llm(transcript: Transcript, max_chars: int = 50000) -> str:
    """
    LLM用に文字起こしを整形

    長い動画の場合は要約して送信
    """
    lines = []
    for seg in transcript.segments:
        timestamp = format_timestamp(seg.start)
        lines.append(f"[{timestamp}] {seg.text}")

    full_text = "\n".join(lines)

    # 長すぎる場合は間引く
    if len(full_text) > max_chars:
        # セグメントを間引いて要約
        step = len(transcript.segments) // (max_chars // 100)
        step = max(step, 1)

        lines = []
        for i, seg in enumerate(transcript.segments):
            if i % step == 0:
                timestamp = format_timestamp(seg.start)
                lines.append(f"[{timestamp}] {seg.text}")

        full_text = "\n".join(lines)

    return full_text


def analyze_topics(transcript: Transcript) -> list[Topic]:
    """
    文字起こしからトピックを解析

    Args:
        transcript: 文字起こし結果

    Returns:
        トピックのリスト
    """
    model = get_model()

    transcript_text = prepare_transcript_for_llm(transcript)

    prompt = f"""以下は動画の文字起こしです。この内容からトピック（話題の区切り）を抽出してください。

文字起こし:
{transcript_text}

以下のJSON形式で回答してください。必ず有効なJSONのみを返してください。説明文は不要です：
{{
  "topics": [
    {{
      "start_time": "開始時間（MM:SS形式）",
      "end_time": "終了時間（MM:SS形式）",
      "title": "トピックタイトル（短く）",
      "summary": "内容の要約（1-2文）"
    }}
  ]
}}

注意:
- トピックは内容の区切りで分割してください
- 雑談、本題、質問コーナーなど、内容の変わり目を捉えてください
- 各トピックは少なくとも1分以上の長さにしてください
- JSONのみを返してください。マークダウンのコードブロックは不要です。
"""

    response = model.generate_content(prompt)

    # レスポンスをパース
    response_text = response.text

    # JSONを抽出
    topics = parse_topics_response(response_text, transcript.duration)

    return topics


def parse_topics_response(response_text: str, duration: float) -> list[Topic]:
    """LLMのレスポンスからトピックをパース"""
    # マークダウンのコードブロックを除去
    response_text = re.sub(r'```json\s*', '', response_text)
    response_text = re.sub(r'```\s*', '', response_text)

    # JSON部分を抽出
    json_match = re.search(r'\{[\s\S]*\}', response_text)
    if not json_match:
        return []

    try:
        data = json.loads(json_match.group())
    except json.JSONDecodeError:
        return []

    topics = []
    for item in data.get("topics", []):
        try:
            start = parse_timestamp(item.get("start_time", "0:00"))
            end = parse_timestamp(item.get("end_time", "0:00"))

            # 終了時間が開始時間より前の場合は修正
            if end <= start:
                end = min(start + 300, duration)  # 最低5分

            topics.append(Topic(
                start=start,
                end=min(end, duration),
                title=item.get("title", "不明"),
                summary=item.get("summary", ""),
            ))
        except (ValueError, KeyError):
            continue

    return topics


def parse_timestamp(timestamp: str) -> float:
    """タイムスタンプ文字列を秒数に変換"""
    parts = timestamp.split(":")
    if len(parts) == 2:
        minutes, seconds = map(float, parts)
        return minutes * 60 + seconds
    elif len(parts) == 3:
        hours, minutes, seconds = map(float, parts)
        return hours * 3600 + minutes * 60 + seconds
    else:
        return float(timestamp)


def generate_edit_plan(
    transcript: Transcript,
    topics: list[Topic],
    user_instruction: str,
    target_duration: Optional[float] = None,
) -> EditPlan:
    """
    ユーザーの指示に基づいて編集計画を生成

    Args:
        transcript: 文字起こし結果
        topics: トピックリスト
        user_instruction: ユーザーの指示
        target_duration: 目標の動画長さ（秒）

    Returns:
        編集計画
    """
    model = get_model()

    # トピック一覧を整形
    topics_text = "\n".join([
        f"- [{format_timestamp(t.start)}-{format_timestamp(t.end)}] {t.title}: {t.summary}"
        for t in topics
    ])

    # 文字起こしを整形
    transcript_text = prepare_transcript_for_llm(transcript)

    target_info = ""
    if target_duration:
        target_info = f"\n目標の動画長さ: 約{int(target_duration // 60)}分"

    prompt = f"""以下は動画の情報です。ユーザーの指示に従って、切り抜く部分を選んでください。

トピック一覧:
{topics_text}

文字起こし:
{transcript_text}

ユーザーの指示: {user_instruction}{target_info}

以下のJSON形式で回答してください。必ず有効なJSONのみを返してください。説明文は不要です：
{{
  "clips": [
    {{
      "start_time": "開始時間（MM:SS形式）",
      "end_time": "終了時間（MM:SS形式）",
      "reason": "この部分を選んだ理由"
    }}
  ],
  "remove_fillers": true,
  "add_subtitles": true
}}

注意:
- ユーザーの指示に最も合致する部分を選んでください
- 面白い部分、重要な部分を優先してください
- 各クリップは文脈が分かるように適切な長さにしてください
- フィラー（えー、あのー）は自動で削除されるので、それを考慮してください
- JSONのみを返してください。マークダウンのコードブロックは不要です。
"""

    response = model.generate_content(prompt)
    response_text = response.text

    # レスポンスをパース
    return parse_edit_plan_response(response_text, transcript.duration)


def parse_edit_plan_response(response_text: str, duration: float) -> EditPlan:
    """LLMのレスポンスから編集計画をパース"""
    # マークダウンのコードブロックを除去
    response_text = re.sub(r'```json\s*', '', response_text)
    response_text = re.sub(r'```\s*', '', response_text)

    # JSON部分を抽出
    json_match = re.search(r'\{[\s\S]*\}', response_text)
    if not json_match:
        return EditPlan(clips=[], remove_fillers=True, add_subtitles=True)

    try:
        data = json.loads(json_match.group())
    except json.JSONDecodeError:
        return EditPlan(clips=[], remove_fillers=True, add_subtitles=True)

    clips = []
    for item in data.get("clips", []):
        try:
            start = parse_timestamp(item.get("start_time", "0:00"))
            end = parse_timestamp(item.get("end_time", "0:00"))

            if end <= start:
                continue

            clips.append(ClipRange(
                start=start,
                end=min(end, duration),
                label=item.get("reason", ""),
            ))
        except (ValueError, KeyError):
            continue

    return EditPlan(
        clips=clips,
        remove_fillers=data.get("remove_fillers", True),
        add_subtitles=data.get("add_subtitles", True),
    )


def format_topics_table(topics: list[Topic]) -> str:
    """トピック一覧をテーブル形式で整形"""
    if not topics:
        return "トピックが検出されませんでした。"

    lines = []
    lines.append("検出されたトピック:")
    lines.append("-" * 60)

    for idx, topic in enumerate(topics, 1):
        start_str = format_timestamp(topic.start)
        end_str = format_timestamp(topic.end)
        lines.append(f"{idx}. [{start_str} - {end_str}] {topic.title}")
        if topic.summary:
            lines.append(f"   {topic.summary}")

    lines.append("-" * 60)

    return "\n".join(lines)


if __name__ == "__main__":
    # テスト用
    print("LLM解析モジュールのテスト")
    print(f"使用モデル: {LLM_MODEL}")

    if GEMINI_API_KEY:
        print("APIキー: 設定済み")
    else:
        print("APIキー: 未設定（環境変数 GEMINI_API_KEY を設定してください）")
