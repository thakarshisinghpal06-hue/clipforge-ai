"""YouTube Shorts Uploader Module for viral-clip-pipeline.

This module provides functions to authenticate with the YouTube Data API v3,
upload short-form videos with progress tracking, and run an interactive OAuth2
authorization flow to obtain refresh and access tokens.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import Resource, build
from googleapiclient.http import MediaFileUpload
from rich.console import Console
from rich.panel import Panel
from tqdm import tqdm

console = Console()

OAUTH2_TOKEN_URI = "https://oauth2.googleapis.com/token"
YOUTUBE_UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"


def get_youtube_service(
    client_id: str, client_secret: str, refresh_token: str
) -> Resource:
    """Builds and returns an authorized YouTube v3 API service resource.

    Step 1: Construct Credentials using client_id, client_secret, refresh_token,
            and token_uri="https://oauth2.googleapis.com/token".
    Step 2: Build and return the YouTube v3 Resource object using build("youtube", "v3", credentials=creds).

    Args:
        client_id: The OAuth 2.0 Client ID from Google Cloud Console.
        client_secret: The OAuth 2.0 Client Secret from Google Cloud Console.
        refresh_token: The long-lived refresh token obtained from OAuth2 flow.

    Returns:
        googleapiclient.discovery.Resource: Authorized YouTube v3 API service instance.
    """
    console.print(
        "[bold cyan]• Initializing YouTube API service with credentials...[/bold cyan]"
    )

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri=OAUTH2_TOKEN_URI,
        client_id=client_id,
        client_secret=client_secret,
    )

    service = build("youtube", "v3", credentials=creds)
    console.print("[bold green]✓ YouTube API service built successfully.[/bold green]")
    return service


def upload_short(
    service: Resource,
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    category_id: str = "22",
    privacy: str = "public",
) -> dict:
    """Uploads a video to YouTube Shorts with resumable upload and progress tracking.

    Step 1: Validate video path existence and prepare snippet and status dictionaries.
    Step 2: Initialize MediaFileUpload with resumable=True and 1MB chunksize.
    Step 3: Construct service.videos().insert() request with snippet and status parts.
    Step 4: Stream video chunks sequentially while updating tqdm progress bar.
    Step 5: Output completion status via rich and return full API response dict.

    Args:
        service: Authorized YouTube v3 API Resource instance.
        video_path: Path object pointing to the video file to upload.
        title: Title of the video.
        description: Description text for the video.
        tags: List of keyword tags.
        category_id: YouTube category ID (defaults to '22' for People & Blogs).
        privacy: Video privacy status ('public', 'private', or 'unlisted'). Defaults to 'public'.

    Returns:
        dict: Full API response dictionary returned by YouTube Data API.

    Raises:
        FileNotFoundError: If video_path does not exist.
    """
    video_path = Path(video_path)
    if not video_path.is_file():
        console.print(f"[bold red]✗ Error: Video file not found at: {video_path}[/bold red]")
        raise FileNotFoundError(f"Video file not found at: {video_path}")

    file_size = video_path.stat().st_size

    # Prepare video metadata payload
    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": category_id,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    console.print(
        Panel.fit(
            f"[bold white]Title:[/bold white] {title}\n"
            f"[bold white]File:[/bold white] {video_path.name} ({file_size / (1024 * 1024):.2f} MB)\n"
            f"[bold white]Privacy:[/bold white] [yellow]{privacy}[/yellow] | "
            f"[bold white]Category ID:[/bold white] {category_id}\n"
            f"[bold white]Tags:[/bold white] {', '.join(tags) if tags else 'None'}",
            title="[bold blue]Preparing YouTube Short Upload[/bold blue]",
            border_style="cyan",
        )
    )

    # Initialize resumable media upload with 1MB chunk size
    media = MediaFileUpload(
        str(video_path),
        chunksize=1024 * 1024,
        resumable=True,
    )

    # Prepare YouTube videos.insert request
    request = service.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    # Execute upload chunks with tqdm progress bar
    response: dict[str, Any] | None = None
    with tqdm(
        total=file_size,
        unit="B",
        unit_scale=True,
        unit_divisor=1024,
        desc=f"Uploading {video_path.name}",
        colour="green",
    ) as pbar:
        while response is None:
            status, response = request.next_chunk()
            if status:
                bytes_uploaded = status.resumable_progress
                pbar_increment = bytes_uploaded - pbar.n
                if pbar_increment > 0:
                    pbar.update(pbar_increment)

        # Ensure bar reaches 100% upon completion
        if pbar.n < file_size:
            pbar.update(file_size - pbar.n)

    video_id = response.get("id", "Unknown")
    short_url = f"https://youtube.com/shorts/{video_id}"

    console.print(
        Panel.fit(
            f"[bold green]✓ Short uploaded successfully![/bold green]\n\n"
            f"[bold white]Video ID:[/bold white] [bold cyan]{video_id}[/bold cyan]\n"
            f"[bold white]Shorts URL:[/bold white] [underline blue]{short_url}[/underline blue]",
            title="[bold green]Upload Complete[/bold green]",
            border_style="green",
        )
    )

    return response


def generate_oauth_tokens(client_id: str, client_secret: str) -> dict:
    """Runs the OAuth2 authorization flow to acquire and print YouTube upload tokens.

    Step 1: Define required OAuth2 scope (https://www.googleapis.com/auth/youtube.upload).
    Step 2: Construct client configuration dictionary using client_id and client_secret.
    Step 3: Initialize InstalledAppFlow from client configuration.
    Step 4: Launch local server for user consent with access_type='offline' and prompt='consent'.
    Step 5: Extract refresh_token and access_token, print them for .env, and return credentials dict.

    Args:
        client_id: OAuth 2.0 Client ID from Google Cloud Console.
        client_secret: OAuth 2.0 Client Secret from Google Cloud Console.

    Returns:
        dict: Credentials dictionary containing token, refresh_token, token_uri,
              client_id, client_secret, and scopes.
    """
    scopes = [YOUTUBE_UPLOAD_SCOPE]

    client_config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": OAUTH2_TOKEN_URI,
            "redirect_uris": ["http://localhost"],
        }
    }

    console.print(
        Panel.fit(
            "Launching browser for YouTube OAuth2 authentication...\n"
            "Please sign in and grant upload permissions to your YouTube channel.",
            title="[bold yellow]OAuth2 Authorization Flow[/bold yellow]",
            border_style="yellow",
        )
    )

    flow = InstalledAppFlow.from_client_config(client_config, scopes=scopes)
    credentials = flow.run_local_server(
        port=0,
        prompt="consent",
        access_type="offline",
    )

    tokens = {
        "token": credentials.token,
        "refresh_token": credentials.refresh_token,
        "token_uri": credentials.token_uri or OAUTH2_TOKEN_URI,
        "client_id": client_id,
        "client_secret": client_secret,
        "scopes": scopes,
    }

    env_output = (
        f"# Copy the following lines to your .env file:\n"
        f"YOUTUBE_CLIENT_ID={client_id}\n"
        f"YOUTUBE_CLIENT_SECRET={client_secret}\n"
        f"YOUTUBE_REFRESH_TOKEN={credentials.refresh_token}\n"
        f"YOUTUBE_ACCESS_TOKEN={credentials.token}"
    )

    console.print(
        Panel(
            env_output,
            title="[bold green]✓ OAuth2 Tokens Generated Successfully[/bold green]",
            subtitle="[dim]Paste these values into your project .env[/dim]",
            border_style="green",
            expand=False,
        )
    )

    if not credentials.refresh_token:
        console.print(
            "[bold red]Warning:[/bold red] No refresh token was returned by Google. "
            "If you have authorized this app previously, revoke access at "
            "https://myaccount.google.com/permissions and run again to force a new refresh token."
        )

    return tokens
