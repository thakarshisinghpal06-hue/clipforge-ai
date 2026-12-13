import yt_dlp
from pathlib import Path
from typing import Any, Dict, Optional
from tqdm import tqdm
from rich import print as rprint
from rich.console import Console

console = Console()


def download_video(url: str, output_dir: Path) -> Path:
    """
    Downloads the best available MP4 video from the given URL using yt-dlp.

    Args:
        url: The video URL to download.
        output_dir: The target directory to save the video.

    Returns:
        Path: Path to the downloaded file.

    Raises:
        ValueError: If the download fails or the file cannot be located.
    """
    if not url or not isinstance(url, str) or not url.strip():
        raise ValueError("A valid non-empty URL must be provided.")

    target_dir = Path(output_dir)
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        raise ValueError(f"Failed to create output directory '{target_dir}': {exc}") from exc

    rprint(f"[bold cyan]Starting download:[/bold cyan] {url}")
    outtmpl = str(target_dir / "%(id)s.%(ext)s")

    pbar: Optional[tqdm] = None

    def progress_hook(d: Dict[str, Any]) -> None:
        nonlocal pbar
        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            downloaded = d.get("downloaded_bytes", 0)

            if pbar is None:
                filename = Path(d.get("filename", "")).name
                desc = f"Downloading {filename}" if filename else "Downloading video"
                pbar = tqdm(
                    total=total,
                    unit="B",
                    unit_scale=True,
                    unit_divisor=1024,
                    desc=desc,
                    leave=True,
                )

            if total and pbar.total != total:
                pbar.total = total

            diff = downloaded - pbar.n
            if diff > 0:
                pbar.update(diff)

        elif status == "finished":
            if pbar is not None:
                if pbar.total and pbar.n < pbar.total:
                    pbar.update(pbar.total - pbar.n)
                pbar.close()
                pbar = None

        elif status == "error":
            if pbar is not None:
                pbar.close()
                pbar = None

    ydl_opts: Dict[str, Any] = {
        "format": "bestvideo[height<=1080]+bestaudio/best[height<=1080]/best",
        "concurrent_fragment_downloads": 4,
        "merge_output_format": "mp4",
        "outtmpl": outtmpl,
        "progress_hooks": [progress_hook],
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
    except Exception as exc:
        console.print(f"[bold red]Download error:[/bold red] {exc}")
        raise ValueError(f"Failed to download video from '{url}': {exc}") from exc
    finally:
        if pbar is not None:
            pbar.close()

    if not info:
        raise ValueError(f"Failed to download video: no video information returned for '{url}'.")

    if "entries" in info and info["entries"]:
        info = info["entries"][0]

    downloaded_path: Optional[Path] = None

    if info.get("requested_downloads"):
        for req in info["requested_downloads"]:
            filepath = req.get("filepath")
            if filepath and Path(filepath).exists():
                downloaded_path = Path(filepath)
                break

    if downloaded_path is None and info.get("_filename"):
        candidate = Path(info["_filename"])
        if candidate.exists():
            downloaded_path = candidate

    if downloaded_path is None:
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                prepared = Path(ydl.prepare_filename(info))
        except Exception:
            prepared = None

        if prepared and prepared.exists():
            downloaded_path = prepared
        elif prepared and prepared.with_suffix(".mp4").exists():
            downloaded_path = prepared.with_suffix(".mp4")

    if downloaded_path is None:
        video_id = info.get("id")
        if video_id:
            matching_files = list(target_dir.glob(f"{video_id}.*"))
            if matching_files:
                mp4_matches = [f for f in matching_files if f.suffix.lower() == ".mp4"]
                downloaded_path = mp4_matches[0] if mp4_matches else matching_files[0]

    if downloaded_path is None or not downloaded_path.exists():
        raise ValueError(
            f"Download completed but unable to locate downloaded file for '{url}' in '{target_dir}'."
        )

    console.print(f"[bold green]Download complete:[/bold green] {downloaded_path}")
    return downloaded_path


def get_video_info(url: str) -> dict:
    """
    Extracts video metadata using yt-dlp without downloading.

    Args:
        url: The video URL to inspect.

    Returns:
        dict: Video metadata containing id, title, duration, thumbnail, and webpage_url.

    Raises:
        ValueError: If metadata extraction fails.
    """
    if not url or not isinstance(url, str) or not url.strip():
        raise ValueError("A valid non-empty URL must be provided.")

    ydl_opts: Dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
    }

    rprint(f"[bold cyan]Fetching video info:[/bold cyan] {url}")
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:
        console.print(f"[bold red]Failed to retrieve video info:[/bold red] {exc}")
        raise ValueError(f"Failed to fetch video info for '{url}': {exc}") from exc

    if not info:
        raise ValueError(f"Could not retrieve video information for '{url}'.")

    if "entries" in info and info["entries"]:
        info = info["entries"][0]

    video_data = {
        "id": info.get("id"),
        "title": info.get("title"),
        "duration": info.get("duration"),
        "thumbnail": info.get("thumbnail"),
        "webpage_url": info.get("webpage_url") or url,
    }

    console.print(f"[bold green]Retrieved video info:[/bold green] {video_data.get('title')}")
    return video_data
