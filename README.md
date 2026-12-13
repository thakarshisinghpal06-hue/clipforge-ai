# 🚀 Viral Clip Pipeline

An end-to-end automated pipeline that transforms long-form YouTube videos into high-engagement, vertical short-form content (YouTube Shorts & Instagram Reels). The system downloads videos, transcribes speech with word-level timestamps, utilizes Google Gemini AI to identify viral moments, automatically crops footage to 9:16 vertical aspect ratio, generates dynamic animated subtitles, and publishes clips directly to social platforms.

---

## 📋 Table of Contents

- [1. Overview](#1-overview)
- [2. Architecture](#2-architecture)
- [3. Prerequisites](#3-prerequisites)
- [4. Installation](#4-installation)
- [5. API Keys Setup](#5-api-keys-setup)
  - [Google AI Studio (Gemini API)](#51-google-ai-studio--gemini-api-key)
  - [YouTube Data API v3](#52-youtube-data-api-v3-oauth2)
  - [Meta Graph API (Instagram Reels)](#53-meta-graph-api-instagram-reels)
- [6. Usage](#6-usage)
  - [End-to-End Pipeline (`run`)](#61-end-to-end-pipeline-run)
  - [YouTube Upload (`upload-youtube`)](#62-youtube-shorts-upload-upload-youtube)
  - [Instagram Upload (`upload-instagram`)](#63-instagram-reels-upload-upload-instagram)
- [7. Output Structure](#7-output-structure)
- [8. Configuration](#8-configuration)
- [9. Troubleshooting](#9-troubleshooting)

---

## 1. Overview

The **Viral Clip Pipeline** automates the entire lifecycle of converting long-form video content into viral vertical clips:

1. **Ingestion**: Fetches video and high-fidelity audio streams from YouTube or local media via `yt-dlp`.
2. **Transcription**: Generates word-level timestamped transcripts using OpenAI Whisper / Faster-Whisper.
3. **AI Viral Analysis**: Prompts Google Gemini with the transcript and engagement heuristics (hooks, retention dips, payoff moments, emotional intensity) to locate the highest-potential clip segments (30–60s) with viral scores and generated social copy.
4. **Vertical Reframing**: Crops and centers widescreen (16:9) video into portrait (9:16) orientation with support for face detection, center-cropping, or dynamic blurred-background framing via `FFmpeg`.
5. **Dynamic Subtitles**: Synthesizes and burns synchronized, word-by-word highlighted captions in modern short-form styles (e.g., Alex Hormozi style) using ASS subtitle filters.
6. **Multi-Platform Distribution**: Directly schedules and posts rendered clips to YouTube Shorts (via Google YouTube Data API v3 OAuth2) and Instagram Reels (via Meta Graph API).

---

## 2. Architecture

```mermaid
flowchart TD
    subgraph Ingestion ["1. Video Ingestion"]
        A["YouTube URL / Video Source"] --> B["yt-dlp Engine"]
        B --> C["Raw Video (MP4)"]
        B --> D["Extracted Audio (16kHz WAV)"]
    end

    subgraph Transcription ["2. Transcription"]
        D --> E["Faster-Whisper / OpenAI Whisper"]
        E --> F["Word-Level Timestamped Transcript (JSON / SRT)"]
    end

    subgraph Analysis ["3. AI Viral Analysis"]
        F --> G["Google Gemini 1.5 Flash / Pro"]
        G --> H["Viral Segment Metadata\n- Start & End Timestamps\n- Viral Score (0-100)\n- Hook & Retention Rationale\n- Titles, Captions & Tags"]
    end

    subgraph VideoProcessing ["4. Video Processing & Subtitling"]
        C --> I["FFmpeg Segment Cutter"]
        H --> I
        I --> J["Vertical 9:16 Reframing\n(Face Crop / Blur Padding)"]
        F --> K["ASS Dynamic Subtitle Generator"]
        H --> K
        J --> L["FFmpeg Subtitle Burn-In Engine"]
        K --> L
        L --> M["Rendered Vertical Short (1080x1920 MP4)"]
    end

    subgraph Distribution ["5. Multi-Platform Upload"]
        M --> N{"Publishing Engine"}
        N -->|"OAuth 2.0 Refresh Token"| O["YouTube Data API v3\n(YouTube Shorts)"]
        N -->|"Long-Lived Page Token"| P["Meta Graph API\n(Instagram Reels)"]
    end
```

---

## 3. Prerequisites

- **Python**: Version `3.10` or higher
- **FFmpeg**: Required on your system PATH for video cutting, aspect ratio conversion, and subtitle rendering.
- **yt-dlp**: Required for downloading video and audio streams.
- **Hardware (Optional but Recommended)**: NVIDIA GPU with CUDA support for accelerated Whisper transcription and NVENC video encoding.

### FFmpeg Installation

#### Windows
Install via package manager or manual download:
```powershell
# Using winget (Recommended)
winget install Gyan.FFmpeg

# Using Chocolatey
choco install ffmpeg

# Using Scoop
scoop install ffmpeg
```
*Manual Alternative:* Download the latest release build from [gyan.dev](https://www.gyan.dev/ffmpeg/builds/), extract the folder, and add the `bin` directory to your System `PATH` environment variable.

#### macOS
Install via Homebrew:
```bash
brew update && brew install ffmpeg
```

#### Linux (Debian / Ubuntu / Arch / Fedora)
```bash
# Debian / Ubuntu
sudo apt update && sudo apt install -y ffmpeg

# Arch Linux
sudo pacman -S ffmpeg

# Fedora
sudo dnf install ffmpeg ffmpeg-free-devel
```

#### Verify Installation
Ensure FFmpeg and FFprobe are accessible:
```bash
ffmpeg -version
ffprobe -version
```

---

## 4. Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/your-username/viral-clip-pipeline.git
   cd viral-clip-pipeline
   ```

2. **Create and activate a virtual environment:**
   ```bash
   # Linux / macOS
   python3 -m venv venv
   source venv/bin/activate

   # Windows (PowerShell)
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. **Initialize environment configuration:**
   ```bash
   # Linux / macOS
   cp .env.example .env

   # Windows (PowerShell)
   Copy-Item .env.example .env
   ```

---

## 5. API Keys Setup

### 5.1. Google AI Studio / Gemini API Key

The Gemini API analyzes the video transcript to locate the most viral hooks and clips.

1. Navigate to [Google AI Studio](https://aistudio.google.com/).
2. Sign in with your Google account.
3. In the left navigation menu, click **Get API key**.
4. Click **Create API key** (create it in a new or existing Google Cloud project).
5. Copy the generated key.
6. Paste the key into your `.env` file:
   ```env
   GEMINI_API_KEY=AIzaSyYourGeneratedGeminiKeyHere
   ```

---

### 5.2. YouTube Data API v3 (OAuth2)

Automated YouTube Shorts uploading requires an OAuth2 Client ID and a permanent Refresh Token.

#### Step 1: Create a Google Cloud Project & Enable YouTube API
1. Visit the [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project (e.g., `viral-clip-pipeline`) or select an existing one.
3. Go to **APIs & Services** > **Library**.
4. Search for **YouTube Data API v3** and click **Enable**.

#### Step 2: Configure OAuth Consent Screen
1. Go to **APIs & Services** > **OAuth consent screen**.
2. Select **External** user type and click **Create**.
3. Fill in the required fields:
   - **App name**: `Viral Clip Pipeline`
   - **User support email**: Your email address
   - **Developer contact email**: Your email address
4. Click **Save and Continue**.
5. Under **Scopes**, click **Add or Remove Scopes**, select:
   - `https://www.googleapis.com/auth/youtube.upload`
   - `https://www.googleapis.com/auth/youtube.readonly`
6. Under **Test users**, click **Add Users** and add the exact Google email address associated with the YouTube channel you intend to upload to.
7. Save and finish.

#### Step 3: Create OAuth 2.0 Client Credentials
1. Go to **APIs & Services** > **Credentials**.
2. Click **Create Credentials** > **OAuth client ID**.
3. Set **Application type** to **Desktop app**.
4. Set the name to `Viral Clip Uploader` and click **Create**.
5. Copy the **Client ID** and **Client Secret** into your `.env`:
   ```env
   YOUTUBE_CLIENT_ID=xxxxxxxxxxxx-xxxxxxxxxxxxxxxx.apps.googleusercontent.com
   YOUTUBE_CLIENT_SECRET=GOCSPX-xxxxxxxxxxxxxxxxxxxxxxxx
   ```

#### Step 4: Generate Refresh Token via CLI
Run the built-in OAuth authorization helper:
```bash
python main.py oauth-youtube
```
1. A local web server starts and your default browser opens a Google authorization prompt.
2. Sign in with the Google account owning the YouTube channel (added as a Test User in Step 2).
3. If presented with a *"Google hasn’t verified this app"* screen, click **Advanced** > **Go to Viral Clip Pipeline (unsafe)**.
4. Check all permission boxes and click **Continue**.
5. The terminal captures the OAuth authorization code, exchanges it for tokens, and displays your refresh token:
   ```text
   [SUCCESS] OAuth2 Authentication completed!
   Your Refresh Token is: 1//0gxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ```
6. Add the token to your `.env` file:
   ```env
   YOUTUBE_REFRESH_TOKEN=1//0gxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ```

---

### 5.3. Meta Graph API (Instagram Reels)

Uploading Instagram Reels programmatically requires an Instagram Professional Account linked to a Facebook Page, along with a long-lived Page Access Token.

#### Step 1: Verify Account Requirements
1. Convert your Instagram account to a **Professional Account** (Creator or Business) in Instagram Mobile Settings > Account Type and Tools.
2. Create or navigate to a **Facebook Page** you administer.
3. Connect the Instagram Account to the Facebook Page (Facebook Page Settings > **Linked Accounts** > **Instagram** > **Connect Account**).

#### Step 2: Create a Meta Developer App
1. Go to the [Meta for Developers Portal](https://developers.facebook.com/).
2. Log in and select **My Apps** > **Create App**.
3. Choose **Other** as the use case > Click **Next**.
4. Choose **Business** as the app type > Click **Next**.
5. Provide an App Name (e.g., `Viral Clip Publisher`) and associate your Meta Business Account if available. Click **Create App**.

#### Step 3: Add the Instagram Graph API Product
1. In the App Dashboard, scroll down to **Add products to your app**.
2. Locate **Instagram Graph API** and click **Set up**.

#### Step 4: Generate User Token via Graph API Explorer
1. Navigate to the [Graph API Explorer](https://developers.facebook.com/tools/explorer/).
2. In the top right:
   - Select your newly created App in the **Meta App** dropdown.
   - In the **User or Page** dropdown, select **Get User Access Token**.
3. In the **Permissions** panel, add the following scopes:
   - `instagram_basic`
   - `instagram_content_publish`
   - `pages_show_list`
   - `pages_read_engagement`
   - `business_management`
4. Click **Generate Access Token**. Approve the login dialog and grant access to your Facebook Page and linked Instagram account.

#### Step 5: Retrieve Your Instagram Business Account ID
In the Graph API Explorer query bar, execute:
```http
GET me/accounts?fields=id,name,instagram_business_account
```
Locate the `instagram_business_account` object for your linked page and copy the `id`:
```json
{
  "data": [
    {
      "id": "100293847561023",
      "name": "My Brand Page",
      "instagram_business_account": {
        "id": "17841405829102938"
      }
    }
  ]
}
```
Set this value in `.env`:
```env
INSTAGRAM_ACCOUNT_ID=17841405829102938
```

#### Step 6: Convert to a Never-Expiring Long-Lived Token
1. Open the [Access Token Debugger](https://developers.facebook.com/tools/debug/accesstoken/).
2. Paste the short-lived user token from Step 4 and click **Debug**.
3. Click **Extend Access Token** at the bottom to generate a 60-day long-lived token.
4. Return to the [Graph API Explorer](https://developers.facebook.com/tools/explorer/), paste the 60-day token into the Access Token field, and run:
   ```http
   GET me/accounts?fields=access_token
   ```
5. Copy the `access_token` corresponding to your connected Facebook Page. Tokens obtained this way for managed pages do not expire unless revoked or password credentials are changed.
6. Set this value in `.env`:
   ```env
   INSTAGRAM_ACCESS_TOKEN=EAAGxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ```

---

## 6. Usage

The command-line interface provides both full-pipeline execution and modular, stage-specific subcommands.

### 6.1. End-to-End Pipeline (`run`)

Download, transcribe, find viral hooks, crop to 9:16, burn subtitles, and optionally upload.

```bash
# Process a YouTube video end-to-end
python main.py run --url "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

# Process with a custom limit on generated clips
python main.py run --url "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --max-clips 3

# Define minimum and maximum clip duration (in seconds)
python main.py run --url "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --min-duration 30 --max-duration 60

# Process and immediately publish to both YouTube and Instagram
python main.py run --url "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --auto-upload

# Process an existing local video file
python main.py run --input "downloads/raw_podcast_episode_12.mp4" --max-clips 5
```

### 6.2. YouTube Shorts Upload (`upload-youtube`)

Publish processed clips to YouTube Shorts.

```bash
# Upload a single clip
python main.py upload-youtube \
  --file "clips/dQw4w9WgXcQ/clip_01.mp4" \
  --title "The 1 Rule for Exponential Growth #shorts" \
  --description "Mastering high-leverage decision making. #shorts #business #mindset" \
  --privacy public

# Upload with a scheduled release time (ISO 8601 UTC)
python main.py upload-youtube \
  --file "clips/dQw4w9WgXcQ/clip_02.mp4" \
  --title "Why Most Startups Fail #shorts" \
  --publish-at "2026-12-01T15:00:00Z" \
  --privacy private

# Batch upload all clips from a target directory
python main.py upload-youtube \
  --dir "clips/dQw4w9WgXcQ" \
  --privacy unlisted
```

### 6.3. Instagram Reels Upload (`upload-instagram`)

Publish processed clips directly to Instagram Reels.

```bash
# Upload a single clip with a caption
python main.py upload-instagram \
  --file "clips/dQw4w9WgXcQ/clip_01.mp4" \
  --caption "Unlocking exponential leverage in 2026 🚀 Follow for daily breakdowns! #reels #growth #mindset"

# Upload and share to the primary profile feed
python main.py upload-instagram \
  --file "clips/dQw4w9WgXcQ/clip_01.mp4" \
  --caption "Watch until the end... 🤯 #shorts #reels" \
  --share-to-feed

# Batch upload all clips from a directory
python main.py upload-instagram \
  --dir "clips/dQw4w9WgXcQ"
```

---

## 7. Output Structure

The pipeline organizes assets by video identifier or source name:

```text
viral-clip-pipeline/
├── clips/
│   └── <video_id>/
│       ├── clip_01_the_unexpected_breakthrough.mp4     # Final 1080x1920 video with dynamic captions
│       ├── clip_01_the_unexpected_breakthrough.json    # Clip metadata (virality score, titles, tags)
│       ├── clip_02_mastering_focus.mp4
│       └── clip_02_mastering_focus.json
├── downloads/
│   └── <video_id>/
│       ├── source_video.mp4                            # Downloaded full-length video stream
│       └── audio.wav                                   # Extracted mono 16kHz audio for Whisper
├── transcripts/
│   └── <video_id>/
│       ├── transcript.json                             # Full Whisper transcript with word timestamps
│       ├── transcript.srt                              # Standard SubRip subtitle format
│       └── viral_analysis.json                         # Gemini viral hook analysis and clip intervals
├── uploads/
│   └── <video_id>/
│       └── upload_log.json                             # Records of published video IDs, URLs, timestamps
├── assets/
│   ├── fonts/
│   │   └── Montserrat-Black.ttf                        # Default subtitle font
│   └── subtitle_templates/
│       └── hormozi.ass                                 # Advanced SubStation Alpha styling template
├── .env                                                # Environment variables and secrets
├── .env.example                                        # Environment template
├── main.py                                             # Unified CLI entrypoint
└── requirements.txt                                    # Python dependencies
```

---

## 8. Configuration

All operational parameters and credentials are controlled via the `.env` file:

| Variable Name | Default Value | Required | Description |
| :--- | :--- | :---: | :--- |
| `GEMINI_API_KEY` | `""` | **Yes** | Google AI Studio Gemini API Key. |
| `GEMINI_MODEL` | `gemini-1.5-flash` | No | Model name for viral segment analysis (`gemini-1.5-flash`, `gemini-1.5-pro`). |
| `WHISPER_MODEL` | `base` | No | Whisper model size (`tiny`, `base`, `small`, `medium`, `large-v3`). |
| `WHISPER_DEVICE` | `cuda` | No | Hardware device for Whisper inference (`cuda`, `cpu`). |
| `WHISPER_COMPUTE_TYPE` | `float16` | No | Computation quantization (`float16`, `int8`, `float32`). |
| `YOUTUBE_CLIENT_ID` | `""` | Yes* | Google Cloud OAuth 2.0 Desktop Client ID (*required for YouTube uploads). |
| `YOUTUBE_CLIENT_SECRET` | `""` | Yes* | Google Cloud OAuth 2.0 Desktop Client Secret (*required for YouTube uploads). |
| `YOUTUBE_REFRESH_TOKEN` | `""` | Yes* | Refresh token from `python main.py oauth-youtube`. |
| `YOUTUBE_DEFAULT_PRIVACY` | `private` | No | Default privacy status (`public`, `unlisted`, `private`). |
| `INSTAGRAM_ACCOUNT_ID` | `""` | Yes* | Instagram Professional Account ID from Meta Graph API (*required for IG). |
| `INSTAGRAM_ACCESS_TOKEN` | `""` | Yes* | Long-lived Meta Page Access Token (*required for IG). |
| `INSTAGRAM_HOSTING_URL` | `""` | No | Public HTTPS base URL / S3 bucket for hosting Reels media containers. |
| `VIDEO_CROP_MODE` | `blur_background` | No | Aspect ratio reframing method: `blur_background`, `center_crop`, `smart_face`. |
| `VIDEO_TARGET_RESOLUTION`| `1080x1920` | No | Output portrait resolution (Width x Height). |
| `MIN_CLIP_DURATION` | `30` | No | Minimum length of generated clips in seconds. |
| `MAX_CLIP_DURATION` | `60` | No | Maximum length of generated clips in seconds. |
| `MAX_CLIPS_PER_VIDEO` | `5` | No | Maximum number of clips to extract per source video. |
| `SUBTITLE_FONT` | `Montserrat-Black`| No | Primary font family for burned-in captions. |
| `SUBTITLE_FONT_SIZE` | `24` | No | Primary font size for rendered captions. |
| `SUBTITLE_PRIMARY_COLOR` | `&H00FFFFFF` | No | Caption text color in ASS format (`&HAABBGGRR`, default: White). |
| `SUBTITLE_HIGHLIGHT_COLOR`| `&H0000FFFF` | No | Active word highlight color in ASS format (default: Yellow). |
| `SUBTITLE_STROKE_COLOR` | `&H00000000` | No | Caption outline stroke color (default: Black). |

---

## 9. Troubleshooting

### 1. `ffmpeg` or `ffprobe` Not Found
- **Symptom:** `FileNotFoundError: [Errno 2] No such file or directory: 'ffmpeg'` or `'ffmpeg' is not recognized as an internal or external command`.
- **Cause:** FFmpeg is either not installed or its binary directory has not been registered in your operating system's `PATH`.
- **Solution:**
  - Verify installation by opening a new terminal and typing `ffmpeg -version`.
  - On Windows, ensure `C:\ffmpeg\bin` (or the installation path from `winget`) is present under **System Properties** > **Environment Variables** > **System Variables** > `Path`.
  - Restart your IDE or command prompt after updating system environment variables.

### 2. Gemini API Rate Limits / `429 ResourceExhausted`
- **Symptom:** `google.api_core.exceptions.ResourceExhausted: 429 Quota exceeded for quota metric 'Queries'`.
- **Cause:** Free tier limits on the selected Gemini model have been hit.
- **Solution:**
  - In `.env`, change `GEMINI_MODEL=gemini-1.5-pro` to `GEMINI_MODEL=gemini-1.5-flash`, which has significantly higher requests-per-minute (RPM) quotas on the free tier.
  - If processing high-volume batches, link a billing account in Google AI Studio to unlock Pay-As-You-Go limits.

### 3. YouTube Upload Quota Exceeded (`quotaExceeded` / `uploadLimitExceeded`)
- **Symptom:** `googleapiclient.errors.HttpError: <HttpError 403 "The user has exceeded the number of videos they may upload.">` or `quotaExceeded`.
- **Cause:**
  - The default free YouTube Data API quota is **10,000 units/day**.
  - A video upload action costs **1,600 units**, meaning you can upload roughly 6 videos per project per 24 hours under default limits.
- **Solution:**
  - Space out batch uploads across calendar days or submit a Quota Extension Request via Google Cloud Console (**APIs & Services** > **YouTube Data API v3** > **Quotas**).
  - Test initial pipeline runs with `--privacy private` or skip the upload step using dry-run arguments.

### 4. YouTube OAuth Authorization / Refresh Token Errors
- **Symptom:** `invalid_grant: Bad Request` or `Token has been expired or revoked`.
- **Cause:**
  - While an app is in **Testing** mode on the OAuth consent screen, refresh tokens expire after **7 days**.
  - The user authorization was revoked or the client credentials were changed.
- **Solution:**
  - Re-run `python main.py oauth-youtube` to obtain a fresh refresh token.
  - In Google Cloud Console, ensure your email is added under **Test users**. To prevent 7-day token expiration, publish the OAuth Consent Screen to **Production** status (even if unverified).

### 5. Instagram Graph API `OAuthException` or URL Inaccessible
- **Symptom:** `(#100) The media URL is not accessible` or `OAuthException: Error validating access token`.
- **Cause:**
  - The Meta Reels Publishing API requires a publicly reachable HTTPS URL for video retrieval. Local `file://` paths cannot be processed directly by Meta's servers.
  - The access token has expired or lacks `instagram_content_publish` permissions.
- **Solution:**
  - Provide a valid, publicly accessible cloud URL (e.g. AWS S3, Cloudflare R2, Google Cloud Storage, or an `ngrok` tunnel) in `INSTAGRAM_HOSTING_URL`.
  - Validate your access token in the [Access Token Debugger](https://developers.facebook.com/tools/debug/accesstoken/) to confirm it possesses `instagram_content_publish` and does not indicate an expiration date.
  - Verify that your Instagram account is still linked as a Professional account to the designated Facebook Page.

### 6. Whisper Out-Of-Memory (OOM) on GPU
- **Symptom:** `torch.cuda.OutOfMemoryError: CUDA out of memory`.
- **Cause:** The selected Whisper model (`medium` or `large-v3`) exceeds available VRAM on your graphics card.
- **Solution:**
  - Switch `WHISPER_MODEL=base` or `WHISPER_MODEL=small` in `.env`.
  - Set `WHISPER_COMPUTE_TYPE=int8` to use 8-bit quantization.
  - Set `WHISPER_DEVICE=cpu` to offload transcription to system RAM if GPU memory is constrained.

### 7. Missing Subtitle Fonts or Square Characters in Captions
- **Symptom:** Captions appear as missing character boxes (tofu blocks: `□□□`) or fallback system fonts.
- **Cause:** The configured font family in `SUBTITLE_FONT` is not installed on the host OS.
- **Solution:**
  - Install the required font (e.g., Montserrat, The Bold Font, or Impact) to your system font library.
  - Alternatively, specify the relative path to a local `.ttf` file in `assets/fonts/` within `config/subtitle_style.ass`.

### 8. `yt-dlp` Download Errors (`Sign in to confirm you're not a bot`)
- **Symptom:** `yt_dlp.utils.DownloadError: Sign in to confirm you’re not a bot`.
- **Cause:** YouTube rate limiting or bot detection on specific IP ranges / data center servers.
- **Solution:**
  - Upgrade `yt-dlp` to the latest release: `pip install --upgrade yt-dlp`.
  - Export your browser cookies using a browser extension (or `--cookies-from-browser chrome`) and pass them to `yt-dlp`.
