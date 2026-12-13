"""CLI entrypoint for the viral-clip-pipeline project.

Provides subcommands to run the automated video clipping pipeline,
upload clips to YouTube Shorts or Instagram Reels, and generate
OAuth2 authorization tokens.
"""

from __future__ import annotations
import os

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from rich.console import Console
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
)
from rich.table import Table


def parse_arguments() -> argparse.Namespace:
    """Configures and parses command-line arguments using argparse subcommands."""
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="ðŸŽ¬ Viral Clip Pipeline - Turn long YouTube videos into viral Shorts and Reels",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    subparsers = parser.add_subparsers(
        dest="command",
        title="subcommands",
        description="Available pipeline subcommands",
        required=True,
    )

    # Subcommand: run
    run_parser = subparsers.add_parser(
        "run",
        help="Full pipeline: download -> transcribe -> analyze -> clip -> subtitle -> (upload) -> cleanup",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    run_parser.add_argument(
        "youtube_url",
        type=str,
        help="URL of the YouTube video to process",
    )
    run_parser.add_argument(
        "--cleanup-clips",
        action="store_true",
        default=True,
        help=(
            "Delete the rendered Short clips (mp4, srt, json) from ./output/clips/ "
            "after all configured uploads complete successfully. "
            "Only takes effect when at least one upload platform is configured."
        ),
    )

    # Subcommand: upload-youtube
    yt_parser = subparsers.add_parser(
        "upload-youtube",
        help="Upload one clip to YouTube Shorts",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    yt_parser.add_argument(
        "clip_path",
        type=str,
        help="Path to the video clip file (.mp4)",
    )
    yt_parser.add_argument(
        "title",
        type=str,
        help="Title for the YouTube Short",
    )
    yt_parser.add_argument(
        "description",
        type=str,
        help="Description for the YouTube Short",
    )
    yt_parser.add_argument(
        "--tags",
        nargs="*",
        default=[],
        help="Optional list of tags for the video",
    )

    # Subcommand: upload-instagram
    ig_parser = subparsers.add_parser(
        "upload-instagram",
        help="Upload one clip to Instagram Reels",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ig_parser.add_argument(
        "clip_path",
        type=str,
        help="Path to the video clip file (.mp4)",
    )
    ig_parser.add_argument(
        "caption",
        type=str,
        help="Caption for the Instagram Reel",
    )

    # Subcommand: oauth-youtube
    subparsers.add_parser(
        "oauth-youtube",
        help="Run OAuth2 token generation flow for YouTube Data API v3",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    return parser.parse_args()


def _delete_file(path: Path, console: Console, label: str = "") -> None:
    """Silently delete a file, logging success or any OS error."""
    try:
        if path.exists():
            path.unlink()
            console.print(f"[dim]ðŸ—‘  Deleted {label or path.name}[/dim]")
    except OSError as exc:
        console.print(f"[yellow]âš  Could not delete {path.name}: {exc}[/yellow]")


def _cleanup_source_files(video_path: Path, output_dir: Path, video_id: str, console: Console) -> None:
    """
    Delete the raw downloaded source video and any yt-dlp temporary/audio
    sidecar files left in output_dir after rendering is complete.

    Removes:
      - The downloaded source video itself (any extension)
      - Any file in output_dir whose stem matches the video_id (e.g. .m4a,
        .webm, .part, .ytdl temp files produced during muxing)
    """
    console.print("\n[bold yellow]ðŸ§¹ Cleaning up source files...[/bold yellow]")
    removed: list[str] = []

    # Delete the primary downloaded file
    if video_path and video_path.exists():
        _delete_file(video_path, console, f"source video ({video_path.name})")
        removed.append(video_path.name)

    # Delete any sibling temp/audio files with the same video_id stem
    for leftover in output_dir.iterdir():
        if leftover.is_file() and leftover.stem == video_id and leftover not in [video_path]:
            _delete_file(leftover, console, f"temp file ({leftover.name})")
            removed.append(leftover.name)

    if removed:
        console.print(
            f"[bold green]âœ“ Source cleanup complete:[/bold green] "
            f"removed {len(removed)} file(s)."
        )
    else:
        console.print("[dim]  No source files found to remove.[/dim]")


def _auto_upload_clips(
    generated_outputs: list[dict],
    cfg: "Config",
    clips_dir: Path,
    console: Console,
) -> tuple[bool, bool]:
    """
    If upload credentials are configured, automatically upload each clip to
    YouTube Shorts and/or Instagram Reels right after rendering.

    Returns:
        (youtube_ok, instagram_ok) â€” True if that platform was configured AND
        all clips uploaded without error; False if skipped or any upload failed.
    """
    from uploaders.youtube_shorts import get_youtube_service, upload_short
    from uploaders.instagram_reels import upload_reel

    yt_configured = bool(
        cfg.youtube_client_id and cfg.youtube_client_secret and cfg.youtube_refresh_token
    )
    ig_configured = bool(cfg.instagram_access_token and cfg.instagram_user_id)

    if not yt_configured and not ig_configured:
        console.print(
            "\n[dim]â„¹  No upload credentials configured â€” skipping auto-upload. "
            "Set YouTube/Instagram keys in .env to enable.[/dim]"
        )
        return False, False

    if os.environ.get("PUBLIC_WEB_MODE") == "1":
        cfg.youtube_client_id = ""
        cfg.youtube_client_secret = ""
        cfg.youtube_refresh_token = ""
        cfg.instagram_access_token = ""
        cfg.instagram_user_id = ""
    console.print("\n[bold yellow]Step 6: Auto-uploading clips...[/bold yellow]")

    yt_ok = False
    ig_ok = False

    # â”€â”€ YouTube Shorts â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    if yt_configured:
        console.print("[bold cyan]  â–¶ YouTube Shorts upload[/bold cyan]")
        try:
            service = get_youtube_service(
                client_id=cfg.youtube_client_id,
                client_secret=cfg.youtube_client_secret,
                refresh_token=cfg.youtube_refresh_token,
            )
            for item in generated_outputs:
                clip_path = clips_dir / item["clip_file"]
                meta_path = clips_dir / item["json_file"]
                meta: dict = {}
                if meta_path.exists():
                    with open(meta_path, encoding="utf-8") as f:
                        meta = json.load(f)

                title = meta.get("title", item["title"])[:100]
                description = meta.get("description", "")
                tags = meta.get("hashtags", [])

                console.print(f"    Uploading clip {item['clip_idx']}: [cyan]{title}[/cyan]")
                response = upload_short(
                    service=service,
                    video_path=clip_path,
                    title=title,
                    description=description,
                    tags=tags,
                )
                yt_id = response.get("id", "")
                console.print(
                    f"    [bold green]âœ“[/bold green] "
                    f"https://youtube.com/shorts/{yt_id}"
                )
            yt_ok = True
        except Exception as exc:
            console.print(f"  [bold red]âœ— YouTube upload failed:[/bold red] {exc}")
    else:
        console.print("  [dim]YouTube: credentials not configured â€” skipped.[/dim]")

    # â”€â”€ Instagram Reels â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    if ig_configured:
        console.print("[bold magenta]  â–¶ Instagram Reels upload[/bold magenta]")
        try:
            for item in generated_outputs:
                clip_path = clips_dir / item["clip_file"]
                meta_path = clips_dir / item["json_file"]
                meta = {}
                if meta_path.exists():
                    with open(meta_path, encoding="utf-8") as f:
                        meta = json.load(f)

                hashtags_str = " ".join(f"#{t}" for t in meta.get("hashtags", []))
                caption = f"{meta.get('description', item['title'])}\n\n{hashtags_str}".strip()

                console.print(f"    Uploading clip {item['clip_idx']}: [magenta]{item['title'][:50]}[/magenta]")
                result = upload_reel(
                    video_path=clip_path,
                    access_token=cfg.instagram_access_token,
                    user_id=cfg.instagram_user_id,
                    caption=caption,
                )
                published_id = result.get("id") or result.get("media_id", "?")
                console.print(
                    f"    [bold green]âœ“[/bold green] Published media ID: {published_id}"
                )
            ig_ok = True
        except Exception as exc:
            console.print(f"  [bold red]âœ— Instagram upload failed:[/bold red] {exc}")
    else:
        console.print("  [dim]Instagram: credentials not configured â€” skipped.[/dim]")

    return yt_ok, ig_ok


def _cleanup_clips(generated_outputs: list[dict], clips_dir: Path, console: Console) -> None:
    """Delete the rendered Short clips (mp4 + srt + json) after successful upload."""
    console.print("\n[bold yellow]ðŸ§¹ Cleaning up rendered clips (--cleanup-clips)...[/bold yellow]")
    removed = 0
    for item in generated_outputs:
        for key in ("clip_file", "srt_file", "json_file"):
            p = clips_dir / item[key]
            if p.exists():
                _delete_file(p, console)
                removed += 1
    console.print(f"[bold green]âœ“ Clips cleanup complete:[/bold green] removed {removed} file(s).")


def handle_run(args: argparse.Namespace, console: Console) -> None:
    """Executes the full video processing pipeline."""
    from config import Config
    from pipeline.analyzer import analyze_viral_moments
    from pipeline.clipper import check_ffmpeg, crop_to_vertical
    from pipeline.downloader import download_video, get_video_info
    from pipeline.subtitles import burn_subtitles, generate_srt
    from pipeline.transcriber import save_transcript, transcribe, words_to_srt_segments

    cleanup_clips_after_upload: bool = getattr(args, "cleanup_clips", False)

    # 2a. Load config
    cfg = Config.from_env()

    # Verify external dependencies
    check_ffmpeg()

    # 2b. Print rich banner
    console.print(
        Panel.fit(
            "[bold magenta]ðŸŽ¬ Viral Clip Pipeline[/bold magenta]\n"
            "[cyan]Automated YouTube -> Transcribe -> AI Viral Moments -> 9:16 Crop -> Subtitles[/cyan]",
            border_style="magenta",
            padding=(1, 3),
        )
    )

    # 2c. Download video -> show video title and duration
    console.print("\n[bold yellow]Step 1/5: Fetching video metadata and downloading...[/bold yellow]")
    video_info = get_video_info(args.youtube_url)
    video_title = video_info.get("title") or "Unknown Video"
    video_duration = video_info.get("duration") or 0.0
    video_id = str(video_info.get("id") or "video")

    mins, secs = divmod(int(video_duration), 60)
    hrs, mins = divmod(mins, 60)
    duration_str = f"{hrs}h {mins}m {secs}s" if hrs > 0 else (f"{mins}m {secs}s" if mins > 0 else f"{secs}s")

    console.print(
        Panel(
            f"[bold cyan]Title:[/bold cyan] {video_title}\n"
            f"[bold cyan]Video ID:[/bold cyan] {video_id}\n"
            f"[bold cyan]Duration:[/bold cyan] {duration_str} ({video_duration}s)",
            title="[bold green]âœ“ Video Metadata[/bold green]",
            border_style="green",
            expand=False,
        )
    )

    video_path = download_video(args.youtube_url, cfg.output_dir)
    console.print(f"[bold green]âœ“ Video downloaded to:[/bold green] {video_path}")

    # 2d. Transcribe -> show word count
    console.print("\n[bold yellow]Step 2/5: Transcribing video with word-level timestamps...[/bold yellow]")
    words = transcribe(
        video_path=video_path,
        model_size=cfg.whisper_model,
        device=cfg.whisper_device,
        compute_type=cfg.whisper_compute_type,
    )
    word_count = len(words)
    console.print(f"[bold green]âœ“ Transcription complete:[/bold green] {word_count} words transcribed.")

    # Save complete transcript to transcripts_dir
    transcript_file = cfg.transcripts_dir / f"{video_id}_transcript.json"
    save_transcript(words, transcript_file)

    # 2e. Analyze with Gemini -> show 3 moments (table with title, start, end, duration)
    console.print("\n[bold yellow]Step 3/5: Analyzing viral moments using Gemini...[/bold yellow]")
    moments = analyze_viral_moments(
        transcript_words=words,
        api_key=cfg.google_api_key,
        video_title=video_title,
    )

    _max_clips = max(1, int(os.environ.get("MAX_CLIPS", "3")))
    top_moments = moments[:_max_clips]

    moments_table = Table(
        title="ðŸŽ¬ Top 3 Viral Moments Identified",
        header_style="bold magenta",
        border_style="magenta",
        show_header=True,
    )
    moments_table.add_column("#", justify="center", style="bold yellow", width=4)
    moments_table.add_column("Title", style="bold cyan")
    moments_table.add_column("Start", justify="right", style="green")
    moments_table.add_column("End", justify="right", style="green")
    moments_table.add_column("Duration", justify="right", style="bright_yellow")

    for idx, moment in enumerate(top_moments, start=1):
        m_title = str(moment.get("viral_title") or moment.get("title") or f"Moment {idx}")
        start_t = float(moment.get("start_time", moment.get("start", 0.0)))
        end_t = float(moment.get("end_time", moment.get("end", 0.0)))
        dur = max(0.0, end_t - start_t)
        moments_table.add_row(
            str(idx),
            m_title,
            f"{start_t:.2f}s",
            f"{end_t:.2f}s",
            f"{dur:.2f}s",
        )

    console.print()
    console.print(moments_table)
    console.print()

    # 2f. For each of the 3 moments (numbered 1-3):
    console.print("[bold yellow]Step 4/5: Clipping, generating subtitles, and burning...[/bold yellow]")
    generated_outputs: list[dict] = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task_id = progress.add_task("[cyan]Processing clips...", total=len(top_moments))

        import subprocess as _sp
        _probe = _sp.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)],
            capture_output=True, text=True
        )
        _vid_dur = float(_probe.stdout.strip()) if _probe.stdout.strip() else 99999.0

        for i, moment in enumerate(top_moments):
            clip_idx = i + 1
            clip_title = str(moment.get("viral_title") or moment.get("title") or f"Clip {clip_idx}")
            start_time = max(0.0, float(moment.get("start_time", moment.get("start", 0.0))))
            end_time = min(_vid_dur, float(moment.get("end_time", moment.get("end", 0.0))))
            clip_duration = max(0.0, end_time - start_time)
            description = str(moment.get("description", ""))
            hashtags = moment.get("hashtags", [])

            progress.update(
                task_id,
                description=f"[cyan]Processing clip {clip_idx}/{len(top_moments)}: '{clip_title[:28]}...'[/cyan]",
            )

            if start_time >= _vid_dur - 2.0 or clip_duration < 5.0:
                console.print(f"[yellow]Skipping clip {clip_idx}: invalid timestamps ({start_time:.1f}s - {end_time:.1f}s vs video {_vid_dur:.1f}s)[/yellow]")
                progress.advance(task_id)
                continue

            # Paths for intermediate and final files
            temp_crop_path = cfg.clips_dir / f"temp_crop_{clip_idx}_{video_id}.mp4"
            final_clip_path = cfg.clips_dir / f"clip_{clip_idx}_{video_id}.mp4"
            srt_path = cfg.clips_dir / f"clip_{clip_idx}_{video_id}.srt"
            meta_path = cfg.clips_dir / f"clip_{clip_idx}_{video_id}.json"

            try:
                # 1. Extract vertical crop (clipper.crop_to_vertical)
                crop_to_vertical(
                    input_path=video_path,
                    output_path=temp_crop_path,
                    start=start_time,
                    end=end_time,
                )

                # 2. Filter words in range, offset timestamps to clip-relative
                clip_words: list[dict] = []
                for w in words:
                    w_start = float(w.get("start", 0.0))
                    w_end = float(w.get("end", 0.0))
                    if w_start >= start_time and w_end <= end_time:
                        clip_words.append(
                            {
                                "word": w.get("word", ""),
                                "start": max(0.0, w_start - start_time),
                                "end": max(0.0, w_end - start_time),
                                "probability": float(w.get("probability", 1.0)),
                            }
                        )
                    elif w_end > start_time and w_start < end_time:
                        clip_words.append(
                            {
                                "word": w.get("word", ""),
                                "start": max(0.0, w_start - start_time),
                                "end": max(0.0, min(end_time, w_end) - start_time),
                                "probability": float(w.get("probability", 1.0)),
                            }
                        )

                # Generate SRT segments and write to file
                srt_segments = words_to_srt_segments(clip_words)
                generate_srt(srt_segments, srt_path)

                # 3. Burn subtitles onto the cropped clip
                burn_subtitles(
                    video_path=temp_crop_path,
                    subtitle_path=srt_path,
                    output_path=final_clip_path,
                )

                # Clean up intermediate cropped video (temp crop, pre-subtitle burn)
                if temp_crop_path.exists():
                    try:
                        temp_crop_path.unlink()
                    except OSError:
                        pass

                # 4. Save metadata JSON (title, description, hashtags, start, end)
                metadata = {
                    "title": clip_title,
                    "description": description,
                    "hashtags": hashtags,
                    "start": start_time,
                    "end": end_time,
                }
                with open(meta_path, "w", encoding="utf-8") as f:
                    json.dump(metadata, f, indent=2, ensure_ascii=False)

                if not final_clip_path.exists() or final_clip_path.stat().st_size < 100_000:
                    raise RuntimeError(f"Rendered file too small or empty ({final_clip_path.stat().st_size if final_clip_path.exists() else 0} bytes)")

                generated_outputs.append(
                    {
                        "clip_idx": clip_idx,
                        "title": clip_title,
                        "clip_file": final_clip_path.name,
                        "srt_file": srt_path.name,
                        "json_file": meta_path.name,
                        "duration": clip_duration,
                    }
                )
            except Exception as _clip_err:
                console.print(f"[bold red]Clip {clip_idx} failed:[/bold red] {_clip_err}")
                for _bad in (temp_crop_path, final_clip_path, srt_path, meta_path):
                    _bad.unlink(missing_ok=True)

            progress.advance(task_id)

    # â”€â”€ Step 5: Delete raw source video + yt-dlp temp/audio files â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    console.print("\n[bold yellow]Step 5/5: Rendering complete.[/bold yellow]")
    _cleanup_source_files(video_path, cfg.output_dir, video_id, console)
      if os.environ.get("PUBLIC_WEB_MODE") == "1":
          for _tmp in cfg.clips_dir.glob(f"temp_crop_*_{video_id}.mp4"):
              _tmp.unlink(missing_ok=True)
          if "transcript_file" in locals() and transcript_file.exists():
              transcript_file.unlink(missing_ok=True)

    # 2g. Print a summary table of output files
    summary_table = Table(
        title="ðŸŽ¬ Generated Viral Clips & Output Files",
        header_style="bold green",
        border_style="green",
        show_header=True,
    )
    summary_table.add_column("#", justify="center", style="bold yellow", width=4)
    summary_table.add_column("Title", style="bold cyan")
    summary_table.add_column("Video Clip (.mp4)", style="green")
    summary_table.add_column("Subtitles (.srt)", style="yellow")
    summary_table.add_column("Metadata (.json)", style="magenta")
    summary_table.add_column("Duration", justify="right", style="white")

    for item in generated_outputs:
        summary_table.add_row(
            str(item["clip_idx"]),
            item["title"],
            item["clip_file"],
            item["srt_file"],
            item["json_file"],
            f"{item['duration']:.2f}s",
        )

    console.print()
    console.print(summary_table)
    console.print(f"\n[bold green]âœ“ All clips saved to:[/bold green] {cfg.clips_dir}\n")

    # â”€â”€ Step 6: Auto-upload if credentials are configured â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    if os.environ.get("PUBLIC_WEB_MODE") == "1":
        cfg.youtube_client_id = ""
        cfg.youtube_client_secret = ""
        cfg.youtube_refresh_token = ""
        cfg.instagram_access_token = ""
        cfg.instagram_user_id = ""
        yt_ok, ig_ok = False, False
    else:
        yt_ok, ig_ok = _auto_upload_clips(generated_outputs, cfg, cfg.clips_dir, console)

    any_upload_attempted = yt_ok or ig_ok
    all_uploads_succeeded = (
        # At least one platform configured, and every configured platform succeeded
        any_upload_attempted
        and (not bool(cfg.youtube_client_id and cfg.youtube_client_secret and cfg.youtube_refresh_token) or yt_ok)
        and (not bool(cfg.instagram_access_token and cfg.instagram_user_id) or ig_ok)
    )

    # â”€â”€ Step 7: --cleanup-clips (only after all uploads done) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    if cleanup_clips_after_upload:
        if not any_upload_attempted:
            console.print(
                "\n[bold yellow]âš  --cleanup-clips ignored:[/bold yellow] "
                "no upload credentials configured. Clips kept in place."
            )
        elif not all_uploads_succeeded:
            console.print(
                "\n[bold yellow]âš  --cleanup-clips skipped:[/bold yellow] "
                "one or more uploads failed. Clips kept for retry."
            )
        else:
            _cleanup_clips(generated_outputs, cfg.clips_dir, console)

    console.print("\n[bold magenta]ðŸŽ¬ Pipeline complete![/bold magenta]\n")


def handle_upload_youtube(args: argparse.Namespace, console: Console) -> None:
    """Handles the upload-youtube subcommand."""
    from config import Config
    from uploaders.youtube_shorts import get_youtube_service, upload_short

    cfg = Config.from_env()

    clip_path = Path(args.clip_path)
    if not clip_path.is_file():
        raise FileNotFoundError(f"Clip file not found: {clip_path}")

    if not (cfg.youtube_client_id and cfg.youtube_client_secret and cfg.youtube_refresh_token):
        raise ValueError(
            "Missing YouTube credentials. Please ensure YOUTUBE_CLIENT_ID, "
            "YOUTUBE_CLIENT_SECRET, and YOUTUBE_REFRESH_TOKEN are set in .env."
        )

    console.print(
        Panel.fit(
            f"[bold cyan]Uploading to YouTube Shorts[/bold cyan]\n"
            f"[dim]File:[/dim] {clip_path}\n"
            f"[dim]Title:[/dim] {args.title}",
            border_style="cyan",
        )
    )

    service = get_youtube_service(
        client_id=cfg.youtube_client_id,
        client_secret=cfg.youtube_client_secret,
        refresh_token=cfg.youtube_refresh_token,
    )

    tags = args.tags if args.tags else []
    response = upload_short(
        service=service,
        video_path=clip_path,
        title=args.title,
        description=args.description,
        tags=tags,
    )

    video_id = response.get("id", "")
    shorts_url = f"https://youtube.com/shorts/{video_id}" if video_id else "N/A"
    console.print(
        Panel(
            f"[bold green]âœ“ YouTube Short uploaded successfully![/bold green]\n\n"
            f"[cyan]Video ID:[/cyan] {video_id}\n"
            f"[cyan]Shorts URL:[/cyan] {shorts_url}",
            title="[bold green]Upload Complete[/bold green]",
            border_style="green",
        )
    )


def handle_upload_instagram(args: argparse.Namespace, console: Console) -> None:
    """Handles the upload-instagram subcommand."""
    from config import Config
    from uploaders.instagram_reels import upload_reel

    cfg = Config.from_env()

    clip_path = Path(args.clip_path)
    if not clip_path.is_file():
        raise FileNotFoundError(f"Clip file not found: {clip_path}")

    if not (cfg.instagram_access_token and cfg.instagram_user_id):
        raise ValueError(
            "Missing Instagram credentials. Please ensure INSTAGRAM_ACCESS_TOKEN "
            "and INSTAGRAM_USER_ID are configured in .env."
        )

    console.print(
        Panel.fit(
            f"[bold magenta]Uploading to Instagram Reels[/bold magenta]\n"
            f"[dim]File:[/dim] {clip_path}\n"
            f"[dim]Caption:[/dim] {args.caption[:60]}...",
            border_style="magenta",
        )
    )

    result = upload_reel(
        video_path=clip_path,
        access_token=cfg.instagram_access_token,
        user_id=cfg.instagram_user_id,
        caption=args.caption,
    )

    published_id = result.get("id") or result.get("media_id", "N/A")
    console.print(
        Panel(
            f"[bold green]âœ“ Instagram Reel uploaded successfully![/bold green]\n\n"
            f"[magenta]Published Media ID:[/magenta] {published_id}",
            title="[bold green]Upload Complete[/bold green]",
            border_style="green",
        )
    )


def handle_oauth_youtube(args: argparse.Namespace, console: Console) -> None:
    """Handles the oauth-youtube subcommand."""
    from config import Config
    from uploaders.youtube_shorts import generate_oauth_tokens

    cfg = Config.from_env()

    client_id = cfg.youtube_client_id
    client_secret = cfg.youtube_client_secret

    if not client_id or not client_secret:
        raise ValueError(
            "YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET must be configured in your .env file "
            "before running the OAuth token flow."
        )

    console.print(
        Panel.fit(
            "[bold yellow]ðŸŽ¬ YouTube OAuth2 Authorization Flow[/bold yellow]\n"
            "[dim]A local browser window will open to authorize access...[/dim]",
            border_style="yellow",
        )
    )

    generate_oauth_tokens(
        client_id=client_id,
        client_secret=client_secret,
    )


def main() -> None:
    """Main application entrypoint with top-level error handling."""
    console = Console()
    try:
        args = parse_arguments()

        if args.command == "run":
            handle_run(args, console)
        elif args.command == "upload-youtube":
            handle_upload_youtube(args, console)
        elif args.command == "upload-instagram":
            handle_upload_instagram(args, console)
        elif args.command == "oauth-youtube":
            handle_oauth_youtube(args, console)
        else:
            console.print(f"[bold red]Unknown command:[/bold red] {args.command}")
            sys.exit(1)

    except KeyboardInterrupt:
        console.print("\n[bold yellow]Pipeline interrupted by user.[/bold yellow]")
        sys.exit(1)
    except Exception as exc:
        console.print(
            Panel(
                f"[bold red]{type(exc).__name__}:[/bold red] {exc}",
                title="[bold red]Pipeline Error[/bold red]",
                subtitle="[dim]Execution failed[/dim]",
                border_style="red",
                expand=False,
            )
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
