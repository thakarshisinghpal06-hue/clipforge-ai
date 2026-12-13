import os
os.environ["PYTHONIOENCODING"] = "utf-8"
os.environ["PYTHONUTF8"] = "1"
import re
import json
import random
import subprocess
import sys
import time
from pathlib import Path
import yt_dlp

HISTORY_FILE = Path("processed_videos.json")

# Customize your niche search queries or channel URLs here
SEARCH_QUERIES = [
    # Gaming & High-Energy Creators
    "GTA 6 breakdown details commentary",
    "GTA 6 theories secrets explained",
    "IShowSpeed funniest moments highlights",
    "IShowSpeed rage moments clips",
    "MrBeast interview podcast clips",
    "MrBeast behind the scenes explained",
    # Standup Comedy
    "stand up comedy full set crowd work",
    "best stand up comedy bits storytelling",
    # Storytelling & Reddit Stories
    "insane true storytime animated commentary",
    "reddit crazy stories narrated compilation",
    # Ragebait & Heated Debates
    "ragebait moments internet drama explained",
    "podcast heated debate crazy takes",
    # Viral Memes & Brainrot
    "viral internet memes iceberg explained",
    "brainrot lore explained commentary",
    "unhinged internet moments compilation commentary",
    # Podcasts (English)
    "best viral podcast moments english",
    "diary of a ceo joe rogan podcast best clips",
    "mind blowing psychology podcast interview",
    "entrepreneur mindset podcast deep conversation",
]

MIN_DURATION = 480   # 8 minutes
MAX_DURATION = 2700  # 45 minutes
COOLDOWN_SEC = 120   # Pause 2 minutes between full video runs


def load_history() -> set[str]:
    if HISTORY_FILE.exists():
        return set(json.loads(HISTORY_FILE.read_text(encoding="utf-8")))
    return set()


def save_history(seen: set[str]) -> None:
    HISTORY_FILE.write_text(json.dumps(sorted(seen), indent=2), encoding="utf-8")


def pick_random_video(seen: set[str]) -> dict | None:
    query = random.choice(SEARCH_QUERIES)
    print(f"\n[Autopilot] Searching YouTube for: '{query}'...")

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
        "ignoreerrors": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(f"ytsearch15:{query}", download=False)
        entries = (info or {}).get("entries") or []

    candidates = []
    for entry in entries:
        if not entry or entry.get("_type") == "channel":
            continue
        vid_id = entry.get("id")
        duration = entry.get("duration") or 0
        is_live = entry.get("is_live") or entry.get("was_live")

        # Strictly enforce English-only videos (block Hindi/non-English audio & titles)
        subs = entry.get("subtitles") or {}
        auto_subs = entry.get("automatic_captions") or {}
        all_sub_keys = list(subs.keys()) + list(auto_subs.keys())
        has_english_speech = any(k.startswith("en") for k in all_sub_keys)
        has_hindi_track = any(k == "hi-orig" for k in all_sub_keys)
        vid_lang = (entry.get("language") or "").lower()
        title_text = f"{entry.get('title') or ''} {entry.get('channel') or ''}"
        has_devanagari = bool(re.search(r"[ऀ-ॿ]", title_text))
        hindi_keywords = any(
            w in title_text.lower()
            for w in ("hindi", "urdu", "hinglish", "bollywood", "desi", "standup comedy india")
        )
        is_strictly_english = (
            has_english_speech
            and not has_hindi_track
            and not has_devanagari
            and not hindi_keywords
            and (not vid_lang or vid_lang.startswith("en"))
        )

        if (
            vid_id
            and vid_id not in seen
            and not is_live
            and MIN_DURATION <= duration <= MAX_DURATION
            and is_strictly_english
        ):
            candidates.append(entry)

    if not candidates:
        return None
    return random.choice(candidates)


def main() -> None:
    seen = load_history()
    print(f"[Autopilot] Starting autonomous loop ({len(seen)} videos already in history).")
    print("[Autopilot] Press Ctrl+C in this window at any time to stop cleanly.\n")

    while True:
        if Path("STOP").exists():
            Path("STOP").unlink()
            print("[Autopilot] STOP file detected. Exiting cleanly.")
            break
        try:
            video = pick_random_video(seen)
            if not video:
                print("[Autopilot] No fresh spoken videos matched filters; retrying in 30s...")
                time.sleep(30)
                continue

            vid_id = video["id"]
            url = video.get("webpage_url") or f"https://www.youtube.com/watch?v={vid_id}"
            title = video.get("title", "Unknown")
            mins = round((video.get("duration") or 0) / 60, 1)

            print(f"[Autopilot] Selected: '{title}' ({mins} min) -> {url}")

            # Mark as seen before running so a crash doesn't trap the loop on one video
            seen.add(vid_id)
            save_history(seen)

            result = subprocess.run([sys.executable, "main.py", "run", url, "--cleanup-clips"])
            if result.returncode == 0:
                print(f"[Autopilot] Finished '{title}' successfully!")
            else:
                print(f"[Autopilot] Pipeline exited with code {result.returncode}; moving to next video.")

            for f in Path("output").rglob(f"*{vid_id}*"):
                if f.is_file():
                    f.unlink(missing_ok=True)
            print(f"[Autopilot] Cleaned up source files for {vid_id}.")

            print(f"[Autopilot] Cooling down for {COOLDOWN_SEC}s before picking the next video...")
            time.sleep(COOLDOWN_SEC)

        except KeyboardInterrupt:
            print("\n[Autopilot] Stopped by user.")
            break
        except Exception as exc:
            print(f"[Autopilot] Unexpected error: {exc} — retrying in 60s...")
            time.sleep(60)




# === SaaS Autopilot Helpers (Diamond & Legendary Tiers) ===
import os
import shutil

def _is_valid_english_candidate(entry: dict, seen: set[str]) -> bool:
    if not entry or entry.get("_type") == "channel":
        return False
    vid_id = entry.get("id")
    duration = entry.get("duration") or 0
    is_live = entry.get("is_live") or entry.get("was_live")
    if not vid_id or vid_id in seen or is_live:
        return False
    if not (MIN_DURATION <= duration <= MAX_DURATION):
        return False

    subs = entry.get("subtitles") or {}
    auto_subs = entry.get("automatic_captions") or {}
    all_sub_keys = list(subs.keys()) + list(auto_subs.keys())
    has_english_speech = any(k.startswith("en") for k in all_sub_keys)
    has_hindi_track = any(k == "hi-orig" for k in all_sub_keys)
    vid_lang = (entry.get("language") or "").lower()
    title_text = f"{entry.get('title') or ''} {entry.get('channel') or ''}"
    has_devanagari = bool(re.search(r"[\u0900-\u097F]", title_text))
    hindi_keywords = any(
        w in title_text.lower()
        for w in ("hindi", "urdu", "hinglish", "bollywood", "desi", "standup comedy india")
    )
    return (
        has_english_speech
        and not has_hindi_track
        and not has_devanagari
        and not hindi_keywords
        and (not vid_lang or vid_lang.startswith("en"))
    )


def discover_video(seen: set[str], raw_input: str, mode: str = "search") -> dict | None:
    """Finds a fresh English long-form video from channel URLs or niche keywords."""
    items = [line.strip() for line in re.split(r"[\r\n,]+", raw_input) if line.strip()]
    if not items:
        items = list(SEARCH_QUERIES)
    random.shuffle(items)

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
        "ignoreerrors": True,
        "playlistend": 12,
    }

    for target in items:
        is_url = target.startswith("http://") or target.startswith("https://") or target.startswith("@")
        if mode == "channels" or is_url:
            url = target if target.startswith("http") else f"https://www.youtube.com/{target.lstrip('/')}"
            if not url.endswith("/videos") and "/watch" not in url and "youtu.be/" not in url:
                url = url.rstrip("/") + "/videos"
            source_query = url
        else:
            source_query = f"ytsearch15:{target}"

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(source_query, download=False)

        if not info:
            continue
        entries = info.get("entries") if "entries" in info else [info]
        candidates = [e for e in (entries or []) if _is_valid_english_candidate(e, seen)]
        if candidates:
            return random.choice(candidates)
    return None


def run_autopilot_batch(
    raw_input: str,
    mode: str,
    yt_client_id: str,
    yt_client_secret: str,
    yt_refresh_token: str,
    gemini_api_key: str = "",
    max_clips: int = 3,
    log_fn=print,
) -> dict:
    """Discovers 1 video, renders Shorts, uploads to user's YouTube channel, and purges local files."""
    seen = load_history()
    log_fn(f"[Autopilot] Discovering fresh English video ({mode})...")
    video = discover_video(seen, raw_input, mode=mode)
    if not video:
        return {"ok": False, "error": "No fresh English videos (8-45 min) matched your niche/channel right now.", "uploaded": []}

    vid_id = video["id"]
    url = video.get("webpage_url") or f"https://www.youtube.com/watch?v={vid_id}"
    title = video.get("title", "Unknown")
    log_fn(f"[Autopilot] Selected: '{title}' ({url})")

    seen.add(vid_id)
    save_history(seen)

    env = os.environ.copy()
    env["PUBLIC_WEB_MODE"] = "1"
    env["MAX_CLIPS"] = str(max_clips)
    env["YOUTUBE_CLIENT_ID"] = yt_client_id
    env["YOUTUBE_CLIENT_SECRET"] = yt_client_secret
    env["YOUTUBE_REFRESH_TOKEN"] = yt_refresh_token
    if gemini_api_key:
        env["GOOGLE_API_KEY"] = gemini_api_key
        env["GEMINI_API_KEY"] = gemini_api_key

    # Isolate batch clips in a dedicated folder so concurrent users don't collide
    batch_dir = Path("public_sessions") / f"auto_{vid_id}_{random.randint(1000, 9999)}"
    batch_dir.mkdir(parents=True, exist_ok=True)
    clips_dir = Path("output") / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    before_mp4s = {p.resolve() for p in clips_dir.glob("*.mp4")}

    try:
        res = subprocess.run(
            [sys.executable, "main.py", "run", url],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if res.stdout:
            for line in res.stdout.splitlines()[-15:]:
                log_fn(line)
        if res.returncode != 0:
            err_tail = (res.stderr or res.stdout or "Pipeline failed").splitlines()[-5:]
            return {"ok": False, "error": " | ".join(err_tail), "video_title": title, "uploaded": []}

        new_mp4s = sorted(p for p in clips_dir.glob("*.mp4") if p.resolve() not in before_mp4s)
        uploaded_shorts = []

        for idx, mp4_path in enumerate(new_mp4s, start=1):
            dest_mp4 = batch_dir / mp4_path.name
            shutil.move(str(mp4_path), str(dest_mp4))

            meta_src = mp4_path.with_suffix(".json")
            srt_src = mp4_path.with_suffix(".srt")
            clip_title = f"{title[:70]} #Shorts"
            clip_desc = f"Clipped from {title}\n\n#Shorts #Viral"
            clip_tags = ["Shorts", "Viral"]

            if meta_src.exists():
                try:
                    meta = json.loads(meta_src.read_text(encoding="utf-8"))
                    clip_title = str(meta.get("viral_title") or meta.get("title") or clip_title)[:95]
                    if "#shorts" not in clip_title.lower():
                        clip_title = f"{clip_title[:87]} #Shorts"
                    clip_desc = str(meta.get("description") or clip_desc)
                    raw_tags = meta.get("hashtags") or meta.get("tags") or []
                    if isinstance(raw_tags, list) and raw_tags:
                        clip_tags = [str(t).lstrip("#") for t in raw_tags[:10]]
                except Exception:
                    pass
                meta_src.unlink(missing_ok=True)
            srt_src.unlink(missing_ok=True)

            log_fn(f"[Autopilot] Uploading Short #{idx}: '{clip_title}' to YouTube...")
            up_cmd = [
                sys.executable, "main.py", "upload-youtube", str(dest_mp4),
                "--title", clip_title,
                "--description", clip_desc,
            ]
            if clip_tags:
                up_cmd.extend(["--tags", *clip_tags])

            up_res = subprocess.run(
                up_cmd,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            out_txt = (up_res.stdout or "") + "
" + (up_res.stderr or "")
            vid_match = re.search(r"Video ID:\s*([A-Za-z0-9_-]{6,})", out_txt)
            yt_id = vid_match.group(1) if vid_match else ""
            if up_res.returncode == 0:
                yt_url = f"https://youtube.com/shorts/{yt_id}" if yt_id else "Uploaded to Channel"
                log_fn(f"[Autopilot] Uploaded Short #{idx} -> {yt_url}")
                uploaded_shorts.append({"index": idx, "title": clip_title, "url": yt_url})
            else:
                log_fn(f"[Autopilot] Upload failed for Short #{idx}: {out_txt[-300:]}")

        return {"ok": True, "video_title": title, "source_url": url, "uploaded": uploaded_shorts}
    finally:
        # Zero lingering local files
        shutil.rmtree(batch_dir, ignore_errors=True)
        for f in Path("output").rglob(f"*{vid_id}*"):
            if f.is_file():
                f.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
