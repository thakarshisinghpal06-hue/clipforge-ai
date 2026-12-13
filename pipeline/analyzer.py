"""
Viral Clip Analyzer Module.

Analyzes timestamped video transcripts using Google Gemini 2.0 Flash
to identify top viral moments for short-form clips (TikTok, Reels, Shorts).
"""

import json
import os
from typing import TypedDict

import google.genai as genai
from google.genai import types
from rich.console import Console

# Rich console for formatted logging and status messages
console = Console()

# Target model identifier
MODEL_NAME = "gemini-3.5-flash-lite"


class ViralMoment(TypedDict):
    """Schema for a single viral clip moment."""
    viral_title: str
    description: str
    hashtags: list[str]
    start_time: float
    end_time: float
    hook_reason: str
    payoff_reason: str
    virality_score: int


# Structured output schema using google.genai types.Schema
VIRAL_MOMENT_SCHEMA = types.Schema(
    type=types.Type.OBJECT,
    properties={
        "viral_title": types.Schema(
            type=types.Type.STRING,
            description="Punchy, curiosity-inducing hook title strictly under 70 characters.",
        ),
        "description": types.Schema(
            type=types.Type.STRING,
            description="2-3 sentence hook-driven description optimized for short-form video captions.",
        ),
        "hashtags": types.Schema(
            type=types.Type.ARRAY,
            items=types.Schema(type=types.Type.STRING),
            description="List of 5 to 8 high-relevance hashtags without '#' symbols.",
        ),
        "start_time": types.Schema(
            type=types.Type.NUMBER,
            description="Exact start timestamp of the viral moment in seconds (float).",
        ),
        "end_time": types.Schema(
            type=types.Type.NUMBER,
            description="Exact end timestamp of the viral moment in seconds (float).",
        ),
        "hook_reason": types.Schema(
            type=types.Type.STRING,
            description="Single sentence explaining why the opening hook captures attention immediately.",
        ),
        "virality_score": types.Schema(
            type=types.Type.INTEGER,
            description="Strict 0-100 virality score based on first-3-second hook strength, emotional/comedic spike, and standalone clarity. Only genuinely scroll-stopping moments score 75+.",
        ),
        "payoff_reason": types.Schema(
            type=types.Type.STRING,
            description="Single sentence explaining how the ending delivers a satisfying payoff or punchline.",
        ),
    },
    required=[
        "viral_title",
        "description",
        "hashtags",
        "start_time",
        "end_time",
        "hook_reason",
        "payoff_reason",
    ],
)

VIRAL_MOMENTS_RESPONSE_SCHEMA = types.Schema(
    type=types.Type.ARRAY,
    items=VIRAL_MOMENT_SCHEMA,
    description="List of all qualifying viral moments (up to 12) extracted from the video transcript.",
)


def _format_timestamp(seconds: float) -> str:
    """
    Format seconds into [M:SS.S] timestamp string, e.g. [0:12.3].
    """
    rounded = round(float(seconds), 1)
    minutes = int(rounded // 60)
    remaining_sec = rounded % 60
    return f"[{minutes}:{remaining_sec:04.1f}]"


def _build_transcript_string(transcript_words: list[dict]) -> str:
    """
    Builds a plain-text transcript string from a word list.
    Joins words with spaces, including timestamps in format [0:12.3] before each word.
    """
    tokens: list[str] = []
    for item in transcript_words:
        word = str(
            item.get("word")
            or item.get("text")
            or ""
        ).strip()
        if not word:
            continue

        start_val = item.get("start")
        if start_val is None:
            start_val = item.get("start_time")
        if start_val is None:
            start_val = item.get("startTime", 0.0)

        try:
            start_sec = float(start_val)
        except (ValueError, TypeError):
            start_sec = 0.0

        ts_str = _format_timestamp(start_sec)
        tokens.append(f"{ts_str}{word}")

    return " ".join(tokens)


def analyze_viral_moments(
    transcript_words: list[dict],
    api_key: str,
    video_title: str = "",
) -> list[dict]:
    """
    Analyzes word-level transcript to identify the TOP 3 viral moments.

    Parameters:
        transcript_words: List of dicts representing words, each with text and timestamps.
                          e.g. [{"word": "Hello", "start": 0.5, "end": 0.8}, ...]
        api_key: Google Gemini API key.
        video_title: Optional title of the source video for additional context.

    Returns:
        List of dicts representing the top 3 viral moments, each containing:
            - viral_title (str, <70 chars)
            - description (str, 2-3 sentences)
            - hashtags (list of 5-8 strings without #)
            - start_time (float, seconds)
            - end_time (float, seconds)
            - hook_reason (str, 1 sentence)
            - payoff_reason (str, 1 sentence)
    """
    console.print(
        f"[bold cyan]🔍 [Viral Analyzer][/bold cyan] Initiating analysis "
        f"(Title: '[yellow]{video_title or 'Untitled'}[/yellow]', Words: {len(transcript_words)})"
    )

    if not api_key or not api_key.strip():
        console.print("[bold red]❌ Error: API key is required but missing.[/bold red]")
        raise ValueError("A valid Google Gemini API key is required.")

    if not transcript_words:
        console.print("[bold yellow]⚠ Warning: transcript_words list is empty. No moments to analyze.[/bold yellow]")
        return []

    console.print("[dim]  • Building timestamped transcript string...[/dim]")
    formatted_transcript = _build_transcript_string(transcript_words)

    if not formatted_transcript.strip():
        console.print("[bold yellow]⚠ Warning: No valid words found in transcript. Returning empty list.[/bold yellow]")
        return []

    console.print(f"[dim]  • Transcript built ({len(formatted_transcript)} characters)[/dim]")

    prompt = f"""You are a master viral content editor and short-form video strategist for platforms like TikTok, YouTube Shorts, and Instagram Reels.

Your objective is to analyze the timestamped transcript below and extract ALL genuinely funny, dramatic, shocking, or high-retention viral moments that can stand alone as complete clips (typically 2 to 6 clips depending on how many strong moments exist?do not force weak filler clips, and do not skip great moments).

VIDEO TITLE: {video_title if video_title.strip() else "Untitled Video"}

CRITICAL EDITORIAL RULES:
1. DURATION: Each clip MUST be between 25 and 55 seconds long (duration = end_time - start_time).
   - Never select clips shorter than 25.0 seconds.
   - Never select clips longer than 55.0 seconds.
2. HOOK (START TIME):
   - The clip MUST start RIGHT on a powerful, scroll-stopping hook (a surprising statement, bold claim, or high-emotion moment).
   - Zero warmup, filler words, or throat-clearing before the hook.
3. PAYOFF (END TIME):
   - The clip MUST end cleanly at the natural payoff, resolution, punchline, or mic-drop moment.
   - Absolutely no padding, awkward trailing thoughts, or dead air after the payoff.
4. EMOTIONAL PEAKS & ARCS:
   - Choose moments with high emotional energy, counterintuitive revelations, intense debates, or compelling mini-storytelling arcs.
   - Ensure the clip makes complete sense independently to a cold viewer with no prior knowledge of the full video.

TRANSCRIPT WITH TIMESTAMPS:
The transcript includes timestamps formatted as [M:SS.S] before each word. Use these exact timestamps to determine the float start_time and end_time (in total seconds).

{formatted_transcript}

REQUIRED OUTPUT:
Return all qualifying viral moments (between 1 and 6 clips based on actual funny/viral density) conforming to the schema:
- viral_title: Punchy, high-CTR hook title strictly under 70 characters.
- description: 2-3 sentences of hook-driven caption copy.
- hashtags: 5-8 trending hashtags (strings without '#').
- start_time: Exact start timestamp in seconds (float) taken ONLY from the provided transcript timestamps (must be <= the last transcript timestamp).
- end_time: Exact end timestamp in seconds (float).
- hook_reason: 1 sentence explaining why this opening hook grabs attention immediately.
- payoff_reason: 1 sentence explaining why the ending payoff/punchline satisfies the viewer.
"""

    console.print(f"[bold blue]🤖 Requesting viral analysis from Gemini ({MODEL_NAME})...[/bold blue]")

    client = genai.Client(api_key=api_key.strip())

    import time
    response = None
    last_exc = None
    for _model in [MODEL_NAME, "gemini-3.8-flash"]:
        for _attempt in range(3):
            try:
                response = client.models.generate_content(
                    model=_model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=VIRAL_MOMENTS_RESPONSE_SCHEMA,
                        temperature=0.7,
                    ),
                )
                break
            except Exception as _e:
                last_exc = _e
                if "503" in str(_e) or "429" in str(_e):
                    time.sleep(4 * (_attempt + 1))
                    continue
                raise
        if response is not None:
            break
    try:
        if response is None:
            raise last_exc
    except Exception as exc:
        console.print(f"[bold red]❌ Gemini API call failed:[/bold red] {exc}")
        raise

    raw_text = (response.text or "").strip()
    if not raw_text:
        console.print("[bold red]❌ Error: Empty response received from Gemini.[/bold red]")
        return []

    # Clean potential markdown wrapping if present
    if raw_text.startswith("```"):
        lines = raw_text.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        raw_text = "\n".join(lines).strip()

    try:
        parsed_data = json.loads(raw_text)
    except json.JSONDecodeError as err:
        console.print(f"[bold red]❌ Failed to parse JSON response:[/bold red] {err}")
        console.print(f"[dim]Raw response text: {raw_text[:500]}[/dim]")
        raise

    if isinstance(parsed_data, list):
        raw_moments = parsed_data
    elif isinstance(parsed_data, dict):
        for val in parsed_data.values():
            if isinstance(val, list):
                raw_moments = val
                break
        else:
            raw_moments = [parsed_data]
    else:
        raw_moments = []

    viral_moments: list[dict] = []
    for item in raw_moments:
        if not isinstance(item, dict):
            continue

        # Clean hashtags: remove '#' and leading/trailing whitespace
        raw_tags = item.get("hashtags", [])
        if isinstance(raw_tags, list):
            cleaned_tags = [
                str(t).strip().lstrip("#")
                for t in raw_tags
                if str(t).strip()
            ]
        elif isinstance(raw_tags, str):
            cleaned_tags = [
                t.strip().lstrip("#")
                for t in raw_tags.replace(",", " ").split()
                if t.strip()
            ]
        else:
            cleaned_tags = []

        try:
            start_time = float(item.get("start_time", 0.0))
        except (ValueError, TypeError):
            start_time = 0.0

        try:
            end_time = float(item.get("end_time", 0.0))
        except (ValueError, TypeError):
            end_time = 0.0

        moment: dict = {
            "viral_title": str(item.get("viral_title", "")).strip(),
            "description": str(item.get("description", "")).strip(),
            "hashtags": cleaned_tags,
            "start_time": start_time,
            "end_time": end_time,
            "hook_reason": str(item.get("hook_reason", "")).strip(),
            "payoff_reason": str(item.get("payoff_reason", "")).strip(),
        "virality_score": int(item.get("virality_score", 80) or 80),
        }
        max_ts = max([float(w.get('end', 0)) for v in locals().values() if isinstance(v, list) for w in v if isinstance(w, dict) and 'end' in w] or [300.0])
        if end_time > max_ts:
            end_time = max_ts
            start_time = max(0.0, end_time - 30.0)
        if end_time - start_time >= 10.0:
            viral_moments.append(moment)

    viral_moments.sort(key=lambda x: x.get("virality_score", 0), reverse=True)
    high_scoring = [m for m in viral_moments if m.get("virality_score", 0) >= 75]
    if high_scoring:
        skipped = len(viral_moments) - len(high_scoring)
        if skipped > 0:
            console.print(f"[yellow]Filtered out {skipped} low-scoring clip(s) (< 75 virality score).[/yellow]")
        viral_moments = high_scoring
    elif viral_moments:
        console.print(f"[yellow]All clips scored below 75; keeping top clip ({viral_moments[0].get('virality_score')}/100) as fallback.[/yellow]")
        viral_moments = viral_moments[:1]

    console.print(f"[bold green]✅ Successfully identified {len(viral_moments)} viral moment(s):[/bold green]")
    for idx, m in enumerate(viral_moments, start=1):
        duration = m["end_time"] - m["start_time"]
        console.print(
            f"  [bold cyan]#{idx}:[/bold cyan] [bold]\"{m['viral_title']}\"[/bold] "
            f"([yellow]{m['start_time']:.1f}s - {m['end_time']:.1f}s[/yellow], "
            f"duration: {duration:.1f}s)"
        )
        console.print(f"     [magenta]Hook:[/magenta] {m['hook_reason']}")
        console.print(f"     [green]Payoff:[/green] {m['payoff_reason']}")
        console.print(f"     [dim]Tags: {', '.join(m['hashtags'])}[/dim]")

    return viral_moments




