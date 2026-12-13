"""Instagram Reels Uploader Module for viral-clip-pipeline.

This module provides functions to upload vertical short-form videos to Instagram Reels
via Meta Graph API v19.0 using the resumable upload protocol and retrieve account info.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Optional

import requests
from rich.console import Console

console = Console()

BASE_URL = "https://graph.facebook.com/v19.0"


def upload_reel_by_url(
    video_url: str,
    access_token: str,
    user_id: str,
    caption: str,
    share_to_feed: bool = True,
) -> dict:
    """Direct URL upload placeholder.

    Raises:
        NotImplementedError: Explaining that Meta requires a public URL hosted on CDN/cloud storage
                             or to use the resumable upload flow instead.
    """
    raise NotImplementedError(
        "Direct upload via video_url is not supported: Meta requires a publicly accessible URL. "
        "The file must be hosted on a CDN or cloud storage first, or use the resumable upload flow."
    )


def upload_reel(
    video_path: Path,
    access_token: str,
    user_id: str,
    caption: str,
    share_to_feed: bool = True,
    **kwargs: Any,
) -> dict:
    """Uploads a video to Instagram Reels using Meta Graph API's resumable upload flow.

    Step 1: Initialize upload container via POST /{user_id}/media with:
            media_type="REELS", upload_type="resumable", caption=caption, share_to_feed=share_to_feed.
            Obtain upload_url and video_id.
    Step 2: Upload raw video bytes via POST to upload_url with headers:
            Content-Type: video/mp4, offset: 0, file_size: <size>.
    Step 3: Poll status via GET /{video_id}?fields=status_code until status_code == "FINISHED"
            (maximum 60 polls, spaced 5 seconds apart).
    Step 4: Publish container via POST /{user_id}/media_publish with creation_id=video_id.

    Args:
        video_path: Path to the local MP4 video file.
        access_token: Meta Graph API user or page access token.
        user_id: Instagram account ID (IG user ID).
        caption: Caption text for the Reel.
        share_to_feed: Whether to share the Reel to the main profile feed (default: True).
        **kwargs: Optional additional parameters (e.g. video_url).

    Returns:
        dict: Dictionary containing 'video_id', 'published_media_id', and 'id'.

    Raises:
        NotImplementedError: If video_url is provided instead of a local file path.
        FileNotFoundError: If the local video_path does not exist.
        requests.HTTPError: If any HTTP request fails.
        RuntimeError: If video container processing reports ERROR or EXPIRED status.
        TimeoutError: If status does not reach FINISHED within 60 polls.
    """
    path_str = str(video_path)
    if "video_url" in kwargs or path_str.startswith(("http:", "https:")):
        raise NotImplementedError(
            "Direct upload via video_url is not supported: Meta requires a publicly accessible URL. "
            "The file must be hosted on a CDN or cloud storage first, or use the resumable upload flow."
        )

    video_path = Path(video_path)
    if not video_path.is_file():
        console.print(f"[bold red]✗ Error: Video file not found: {video_path}[/bold red]")
        raise FileNotFoundError(f"Video file not found at: {video_path}")

    # Step 1: Initialize upload container
    console.print(
        f"[bold cyan]• Step 1/4: Initializing resumable upload container for '{video_path.name}'...[/bold cyan]"
    )
    init_url = f"{BASE_URL}/{user_id}/media"
    init_params = {"access_token": access_token}
    init_data = {
        "media_type": "REELS",
        "upload_type": "resumable",
        "caption": caption,
        "share_to_feed": share_to_feed,
    }

    init_res = requests.post(init_url, params=init_params, data=init_data)
    if not init_res.ok:
        console.print(f"[bold red]✗ Failed to initialize upload container: {init_res.text}[/bold red]")
        raise requests.HTTPError(
            f"HTTP {init_res.status_code} error initializing upload container: {init_res.text}",
            response=init_res,
        )

    init_json = init_res.json()
    video_id = init_json.get("id") or init_json.get("video_id")
    upload_url = init_json.get("uri") or init_json.get("upload_url")

    if not video_id or not upload_url:
        raise ValueError(
            f"Initialization response missing container ID or upload URI: {init_json}"
        )

    console.print(
        f"[bold green]✓ Container initialized successfully (video_id: {video_id}).[/bold green]"
    )

    # Step 2: Upload video binary to upload_url
    with open(video_path, "rb") as f:
        video_bytes = f.read()

    file_size = len(video_bytes)
    console.print(
        f"[bold cyan]• Step 2/4: Uploading video bytes ({file_size} bytes) to upload URL...[/bold cyan]"
    )

    upload_headers = {
        "Authorization": f"OAuth {access_token}",
        "offset": "0",
        "file_size": str(file_size),
        "Content-Type": "video/mp4",
    }

    upload_res = requests.post(upload_url, headers=upload_headers, data=video_bytes)
    if not upload_res.ok:
        console.print(f"[bold red]✗ Video binary upload failed: {upload_res.text}[/bold red]")
        raise requests.HTTPError(
            f"HTTP {upload_res.status_code} error uploading video binary: {upload_res.text}",
            response=upload_res,
        )

    console.print("[bold green]✓ Video binary transferred successfully.[/bold green]")

    # Step 3: Poll status until FINISHED
    console.print(
        f"[bold cyan]• Step 3/4: Polling processing status for video container {video_id}...[/bold cyan]"
    )
    poll_url = f"{BASE_URL}/{video_id}"
    poll_params = {
        "fields": "status_code",
        "access_token": access_token,
    }

    max_polls = 60
    poll_interval = 5
    status_code: Optional[str] = None

    for attempt in range(1, max_polls + 1):
        poll_res = requests.get(poll_url, params=poll_params)
        if not poll_res.ok:
            console.print(f"[bold red]✗ Error checking video status: {poll_res.text}[/bold red]")
            raise requests.HTTPError(
                f"HTTP {poll_res.status_code} error checking video status: {poll_res.text}",
                response=poll_res,
            )

        poll_json = poll_res.json()
        status_code = poll_json.get("status_code") or poll_json.get("status")
        console.print(
            f"[dim]  [Poll {attempt}/{max_polls}] status_code: {status_code}[/dim]"
        )

        if status_code == "FINISHED":
            console.print("[bold green]✓ Video container processing FINISHED.[/bold green]")
            break
        elif status_code in ("ERROR", "EXPIRED"):
            console.print(
                f"[bold red]✗ Container processing failed with status: {status_code}[/bold red]"
            )
            raise RuntimeError(
                f"Video container processing failed with status '{status_code}': {poll_res.text}"
            )

        if attempt < max_polls:
            time.sleep(poll_interval)
    else:
        raise TimeoutError(
            f"Video processing did not finish within {max_polls} polls ({max_polls * poll_interval}s). "
            f"Last status: {status_code}"
        )

    # Step 4: Publish container
    console.print(
        f"[bold cyan]• Step 4/4: Publishing media container {video_id}...[/bold cyan]"
    )
    publish_url = f"{BASE_URL}/{user_id}/media_publish"
    publish_params = {"access_token": access_token}
    publish_data = {"creation_id": video_id}

    publish_res = requests.post(publish_url, params=publish_params, data=publish_data)
    if not publish_res.ok:
        console.print(f"[bold red]✗ Failed to publish media: {publish_res.text}[/bold red]")
        raise requests.HTTPError(
            f"HTTP {publish_res.status_code} error publishing media: {publish_res.text}",
            response=publish_res,
        )

    publish_json = publish_res.json()
    published_id = publish_json.get("id") or publish_json.get("published_media_id")
    if not published_id:
        raise ValueError(f"No published media ID returned in response: {publish_json}")

    console.print(
        f"[bold green]✓ Reel published successfully! Published ID: {published_id}[/bold green]"
    )

    return {
        "video_id": video_id,
        "published_media_id": published_id,
        "published_id": published_id,
        "id": published_id,
    }


def get_account_info(access_token: str, user_id: str) -> dict:
    """Retrieves account information for a given Instagram user ID.

    Queries GET /{user_id}?fields=id,name,username,account_type with access_token.

    Args:
        access_token: Meta Graph API user or page access token.
        user_id: Instagram user or business account ID.

    Returns:
        dict: Response dictionary containing id, name, username, account_type.

    Raises:
        requests.HTTPError: If the Graph API request fails.
    """
    console.print(
        f"[bold cyan]• Fetching account info for user_id='{user_id}'...[/bold cyan]"
    )
    url = f"{BASE_URL}/{user_id}"
    params = {
        "fields": "id,name,username,account_type",
        "access_token": access_token,
    }

    response = requests.get(url, params=params)
    if not response.ok:
        console.print(f"[bold red]✗ Failed to get account info: {response.text}[/bold red]")
        raise requests.HTTPError(
            f"HTTP {response.status_code} error fetching account info: {response.text}",
            response=response,
        )

    data = response.json()
    console.print(
        f"[bold green]✓ Successfully retrieved account info for user_id='{user_id}'[/bold green]"
    )
    return data
