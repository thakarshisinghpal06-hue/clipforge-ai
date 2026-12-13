import urllib.parse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
import zipfile
from datetime import date
from pathlib import Path

import streamlit as st
from ui_theme import apply_tekton_theme, render_tekton_navbar, render_tekton_hero, render_tekton_specs, render_ad_slot
from dotenv import load_dotenv
from cloud_storage import upload_clip_and_delete_local, purge_expired_cloud_clips
from payments import PLAN_PRICES_INR, create_razorpay_payment_link, lookup_active_license, verify_and_fulfill_callback, verify_gumroad_license

load_dotenv()
try:
    for _k,_v in st.secrets.items():
        if isinstance(_v,str) and _k not in os.environ: os.environ[_k]=_v
except Exception: pass

st.set_page_config(
    page_title="ClipForge AI - Viral YouTube Shorts Generator",
    page_icon="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 1 1%22/>",
    layout="wide", initial_sidebar_state="expanded",
)

apply_tekton_theme()
ROOT_DIR = Path(__file__).resolve().parent
CLIPS_DIR = ROOT_DIR / "output" / "clips"
PUBLIC_SESSIONS_DIR = ROOT_DIR / "public_sessions"
QUOTA_FILE = ROOT_DIR / "daily_quotas.json"
PUBLIC_SESSIONS_DIR.mkdir(parents=True, exist_ok=True)

# Auto-delete expired local session folders & Backblaze B2 cloud objects older than 1 hour
for _old_dir in PUBLIC_SESSIONS_DIR.iterdir():
    if _old_dir.is_dir() and (time.time() - _old_dir.stat().st_mtime) > 3600:
        shutil.rmtree(_old_dir, ignore_errors=True)

try:
    purge_expired_cloud_clips(3600)
except Exception:
    pass

TIER_CODES = {
    os.environ.get("CODE_PREMIUM", "CF-PREM-3050"): "Premium",
    os.environ.get("CODE_DIAMOND", "CF-DIAM-70100"): "Diamond",
    os.environ.get("CODE_LEGENDARY", "CF-LEGD-130150"): "Legendary",
}

if "session_id" not in st.session_state:
    st.session_state.session_id = uuid.uuid4().hex[:12]
if "generated_clips" not in st.session_state:
    st.session_state.generated_clips = []
if "active_tier" not in st.session_state:
    st.session_state.active_tier = "Free"
if "legendary_running" not in st.session_state:
    st.session_state.legendary_running = False


def load_quotas() -> dict:
    today_str = date.today().isoformat()
    if QUOTA_FILE.exists():
        try:
            data = json.loads(QUOTA_FILE.read_text(encoding="utf-8"))
            if data.get("date") == today_str:
                return data
        except Exception:
            pass
    return {"date": today_str, "users": {}}


def get_clips_used_today(user_key: str) -> int:
    data = load_quotas()
    return int(data["users"].get(user_key, 0))


def add_clips_used_today(user_key: str, count: int) -> None:
    data = load_quotas()
    data["users"][user_key] = int(data["users"].get(user_key, 0)) + count
    QUOTA_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def extract_video_id(url: str) -> str:
    m = re.search(r"(?:v=|/shorts/|youtu\.be/|/embed/)([A-Za-z0-9_-]{11})", url.strip())
    return m.group(1) if m else ""


_cb_result = verify_and_fulfill_callback(dict(st.query_params))
if _cb_result and _cb_result.get("ok"):
    st.session_state.active_tier = _cb_result["tier"]
    st.session_state.issued_license = _cb_result["code"]
    st.query_params.clear()

# --- TEKTON TOP NAVBAR & STATE ---
active_nav = render_tekton_navbar()
user_api_key = st.session_state.get("saved_byok", "").strip()
has_byok = bool(user_api_key)
tier = st.session_state.active_tier
user_identity = hashlib.sha256((user_api_key if has_byok else st.session_state.session_id).encode()).hexdigest()[:24]
daily_limit = 9 if has_byok else 6
used_today = load_quotas().get(user_identity, 0)
used_today = used_today if isinstance(used_today, int) else used_today.get("count", 0)

if active_nav == "Home":
    render_tekton_hero()
    b1, b2, _ = st.columns([1.45, 1.45, 3.1])
    with b1:
        if st.button("Launch Free Demo ->", type="primary", use_container_width=True):
            st.session_state.active_nav = "Free Demo"
            st.rerun()
    with b2:
        if st.button("Compare Subscriptions", use_container_width=True):
            st.session_state.active_nav = "Pricing"
            st.rerun()
    st.markdown("""
    <div class="tekton-grid">
        <div class="tekton-card">
            <div class="tekton-step">FOR CREATORS &amp; PODCASTERS</div>
            <h4>Hours of Editing in Minutes</h4>
            <p>Turn long-form interviews, streams, and podcasts into ready-to-post YouTube Shorts and Reels without manual timeline scrubbing.</p>
        </div>
        <div class="tekton-card">
            <div class="tekton-step">ENGINEERED FOR WATCH TIME</div>
            <h4>Hook-First Clip Selection</h4>
            <p>Every segment is ranked for opening hook strength, emotional payoff, and pacing before a single frame is rendered.</p>
        </div>
        <div class="tekton-card">
            <div class="tekton-step">ZERO LOCAL SETUP</div>
            <h4>Cloud-Ready 9:16 Delivery</h4>
            <p>Test immediately with 6 free clips/day (or 9/day with your own Gemini API key) and download crisp MP4s or ZIP bundles.</p>
        </div>
    </div>
    """, unsafe_allow_html=True)
    st.stop()

if active_nav == "How It Works":
    st.markdown('<div class="tekton-eyebrow"><span class="tekton-eyebrow-line"></span>System Architecture &amp; Pipeline</div><h1 class="tekton-hero-title">Inside the 9:16<br>Automation Engine.</h1><p class="tekton-hero-sub">A four-stage automated pipeline transforms raw 16:9 YouTube URLs into vertical, captioned short-form videos.</p>', unsafe_allow_html=True)
    st.markdown("""
    <div class="tekton-grid">
        <div class="tekton-card">
            <div class="tekton-step">STAGE 01 // INGESTION</div>
            <h4>Stream &amp; Transcript Extraction</h4>
            <p>Fetches video stream metadata, audio tracks, and timestamped speech segments directly from any public YouTube URL.</p>
        </div>
        <div class="tekton-card">
            <div class="tekton-step">STAGE 02 // GEMINI SCORING</div>
            <h4>Retention Peak Detection</h4>
            <p>Gemini evaluates narrative hooks, curiosity gaps, and punchlines to isolate standalone 30â€“60 second high-retention windows.</p>
        </div>
        <div class="tekton-card">
            <div class="tekton-step">STAGE 03 // VISION CROP</div>
            <h4>Active Speaker 9:16 Framing</h4>
            <p>Face and speaker tracking dynamically pans the 1080x1920 vertical viewport so subjects stay centered across cuts.</p>
        </div>
        <div class="tekton-card">
            <div class="tekton-step">STAGE 04 // RENDERING</div>
            <h4>FFmpeg Dynamic Subtitles</h4>
            <p>Word-timed, high-contrast captions are burned directly into the H.264 MP4 stream for instant Shorts and Reels publishing.</p>
        </div>
    </div>
    """, unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("Test It in Free Demo ->", type="primary"):
        st.session_state.active_nav = "Free Demo"
        st.rerun()
    st.stop()

if active_nav == "API Key":
    st.markdown('<div class="tekton-eyebrow"><span class="tekton-eyebrow-line"></span>BYOK Configuration</div><h2 style="font-family:Space Grotesk,sans-serif;color:#F8FAFC;margin:0 0 18px 0;">Bring Your Own Gemini API Key</h2>', unsafe_allow_html=True)
    with st.container(border=True):
        st.subheader("Gemini API Key (BYOK)")
        key_in = st.text_input("Your Gemini API Key", value=user_api_key, type="password", placeholder="AIzaSy...", help="Bring your own free Google AI Studio key for 9 free clips/day & discounted plans.")
        c_save, c_clear, _ = st.columns([1.2, 1.2, 3])
        with c_save:
            if st.button("Save API Key", type="primary", use_container_width=True):
                import urllib.request as ur
                _k = key_in.strip()
                try:
                    ur.urlopen(f"https://generativelanguage.googleapis.com/v1beta/models?key={_k}", timeout=6)
                    st.session_state.saved_byok = _k
                except Exception:
                    st.error("Invalid Gemini API key â€” verification failed.")
                    st.stop()
                st.rerun()
        with c_clear:
            if user_api_key and st.button("Remove Key", use_container_width=True):
                st.session_state.saved_byok = ""
                st.rerun()
        st.caption("BYOK Active - 9 daily clips & discounted plans unlocked." if has_byok else "Paste a free Google AI Studio key for 9 clips/day & discounted plans.")
    st.stop()

if active_nav == "Pricing":
    st.markdown('<div class="tekton-eyebrow"><span class="tekton-eyebrow-line"></span>Subscription Breakdown</div><h2 style="font-family:Space Grotesk,sans-serif;color:#F8FAFC;margin:0 0 8px 0;">All Plans &amp; Capabilities</h2><p style="color:#94A3B8;margin:0 0 22px 0;">Every paid subscription unlocks 30-day access. Bring your own Gemini API key (BYOK) for discounted monthly pricing.</p>', unsafe_allow_html=True)
    p1, p2, p3, p4 = st.columns(4)
    with p1:
        with st.container(border=True):
            st.markdown('<div class="tekton-step">TIER 01 // STARTER</div>', unsafe_allow_html=True)
            st.markdown("**Free Demo**")
            st.markdown("### â‚¹0 / mo")
            st.markdown("""
            <ul class="plan-feature-list">
                <li>6 clips/day (9/day with BYOK)</li>
                <li>Up to 3 clips per video run</li>
                <li>Gemini hook peak detection</li>
                <li>9:16 active speaker face crop</li>
                <li>Burned-in dynamic subtitles</li>
                <li>Instant MP4 &amp; ZIP download</li>
            </ul>
            """, unsafe_allow_html=True)
    with p2:
        with st.container(border=True):
            st.markdown('<div class="tekton-step">TIER 02 // CREATOR</div>', unsafe_allow_html=True)
            st.markdown("**Premium**")
            st.markdown(f"### â‚¹{PLAN_PRICES_INR['Premium']['standard']} / mo")
            st.caption(f"BYOK Discount: â‚¹{PLAN_PRICES_INR['Premium']['byok']} / mo")
            st.markdown("""
            <ul class="plan-feature-list">
                <li>Unlimited daily clip generation</li>
                <li>No daily quota throttling</li>
                <li>Priority retention hook scoring</li>
                <li>9:16 active speaker face crop</li>
                <li>Burned-in dynamic subtitles</li>
                <li>30-day license key access</li>
            </ul>
            """, unsafe_allow_html=True)
    with p3:
        with st.container(border=True):
            st.markdown('<div class="tekton-step">TIER 03 // AUTOPILOT</div>', unsafe_allow_html=True)
            st.markdown("**Diamond**")
            st.markdown(f"### â‚¹{PLAN_PRICES_INR['Diamond']['standard']} / mo")
            st.caption(f"BYOK Discount: â‚¹{PLAN_PRICES_INR['Diamond']['byok']} / mo")
            st.markdown("""
            <ul class="plan-feature-list">
                <li>Everything in Premium</li>
                <li>24/7 YouTube channel watcher</li>
                <li>Automatic Shorts rendering</li>
                <li>Direct YouTube API auto-upload</li>
                <li>Custom OAuth channel linking</li>
                <li>Hands-free daily publishing</li>
            </ul>
            """, unsafe_allow_html=True)
    with p4:
        with st.container(border=True):
            st.markdown('<div class="tekton-step">TIER 04 // STUDIO</div>', unsafe_allow_html=True)
            st.markdown("**Legendary**")
            st.markdown(f"### â‚¹{PLAN_PRICES_INR['Legendary']['standard']} / mo")
            st.caption(f"BYOK Discount: â‚¹{PLAN_PRICES_INR['Legendary']['byok']} / mo")
            st.markdown("""
            <ul class="plan-feature-list">
                <li>Everything in Diamond</li>
                <li>Multi-channel automation</li>
                <li>Highest processing throughput</li>
                <li>Priority queue &amp; support</li>
                <li>Full cloud storage delivery</li>
                <li>Built for agencies &amp; networks</li>
            </ul>
            """, unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)
    st.caption("Ready to activate a plan? Click the orange Upgrade button in the top-right corner to complete checkout or enter your license key.")
    st.stop()

if active_nav == "Upgrade":
    st.markdown('<div class="tekton-eyebrow"><span class="tekton-eyebrow-line"></span>Checkout &amp; Activation</div><h2 style="font-family:Space Grotesk,sans-serif;color:#F8FAFC;margin:0 0 18px 0;">Upgrade Your Plan or Redeem License</h2>', unsafe_allow_html=True)
    col_pay, col_act = st.columns([1.3, 1])
    with col_pay:
        with st.container(border=True):
            st.subheader("1. Instant Checkout")
            selected_upgrade = st.selectbox("Select Plan", ["Premium", "Diamond", "Legendary"])
            up_price = PLAN_PRICES_INR[selected_upgrade]["byok" if has_byok else "standard"]
            if os.environ.get("RAZORPAY_KEY_ID", "").strip():
                if st.button(f"Pay via Razorpay (â‚¹{up_price})", type="primary", use_container_width=True):
                    pr = create_razorpay_payment_link(selected_upgrade, has_byok, os.environ.get("APP_BASE_URL", "http://localhost:8502").strip())
                    if pr.get("ok"):
                        st.session_state.rzp_link, st.session_state.rzp_label = pr["short_url"], f"Complete Payment â‚¹{pr['amount_inr']} ->"
                if st.session_state.get("rzp_link"):
                    st.link_button(st.session_state.rzp_label, st.session_state.rzp_link, type="primary", use_container_width=True)
            upi_id = os.environ.get("UPI_ID", "").strip()
            support_contact = os.environ.get("SUPPORT_CONTACT", "").strip()
            gumroad_url = os.environ.get(f"GUMROAD_URL_{selected_upgrade.upper()}", "").strip()
            if upi_id:
                upi_uri = f"upi://pay?pa={upi_id}&pn=ClipForge%20AI&am={up_price}&cu=INR&tn={urllib.parse.quote('ClipForge ' + selected_upgrade)}"
                st.markdown(f"**Pay â‚¹{up_price} via UPI:**")
                st.image(f"https://api.qrserver.com/v1/create-qr-code/?size=200x200&data={urllib.parse.quote(upi_uri)}", width=155, caption=f"Scan with GPay / PhonePe ({upi_id})")
                st.code(upi_id, language="text")
                if support_contact:
                    st.caption(f"Send screenshot/UTR to [{support_contact}](https://mail.google.com/mail/?view=cm&fs=1&to={support_contact}&su=License%20Key%20Request) for your 30-day license key."); st.code(support_contact, language=None)
            if gumroad_url:
                st.link_button("Pay with Card / PayPal (Gumroad) ->", gumroad_url, type="primary", use_container_width=True)
    with col_act:
        with st.container(border=True):
            st.subheader("2. Activate License Key")
            st.caption(f"Current Active Tier: **{tier}**")
            unlock_input = st.text_input("Enter License / Unlock Code", type="password", placeholder="CF-PREM-...").strip()
            if st.session_state.get("issued_license"):
                st.success(f"Payment Verified! License Key: `{st.session_state.issued_license}`")
            if unlock_input:
                _pt = lookup_active_license(unlock_input) or verify_gumroad_license(unlock_input)
                if unlock_input in TIER_CODES:
                    st.session_state.active_tier = TIER_CODES[unlock_input]
                    st.success(f"Unlocked **{st.session_state.active_tier}** Plan!")
                elif _pt:
                    st.session_state.active_tier = _pt
                    st.success(f"Unlocked **{st.session_state.active_tier}** Plan (30-Day License)!")
                else:
                    st.error("Invalid or expired unlock code.")
    st.stop()

# --- FREE DEMO STUDIO HEADER ---
rem_clips = max(0, daily_limit - used_today)
quota_badge = f"{rem_clips} / {daily_limit} Free Clips Left Today" if tier == "Free" else f"{tier} Plan â€¢ Unlimited Clips"
st.markdown(f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;margin-bottom:14px;"><div><div class="tekton-eyebrow" style="margin-bottom:4px;"><span class="tekton-eyebrow-line"></span>Live 9:16 Clip Generator</div><h2 style="font-family:Space Grotesk,sans-serif;color:#F8FAFC;margin:0;">Free Demo Studio</h2></div><div style="font-family:JetBrains Mono,monospace;font-size:0.8rem;color:#F8FAFC;background:rgba(255,87,34,0.14);border:1px solid rgba(255,87,34,0.45);padding:6px 12px;border-radius:8px;">{quota_badge}</div></div>', unsafe_allow_html=True)

# --- MAIN WORKSPACE ---

yt_client_id = ""
yt_client_secret = ""
yt_refresh_token = ""

if tier in ("Diamond", "Legendary"):
    with st.expander("\U0001F4FA Your YouTube Channel Auto-Upload Credentials", expanded=True):
        c1, c2, c3 = st.columns(3)
        yt_client_id = c1.text_input("YouTube Client ID", type="password").strip()
        yt_client_secret = c2.text_input("YouTube Client Secret", type="password").strip()
        yt_refresh_token = c3.text_input("YouTube Refresh Token", type="password").strip()

# --- MODE 1 & 2: FREE & PREMIUM ---
if tier in ("Free", "Premium"):
    col_url, col_clips = st.columns([4, 1])
    with col_url:
        video_url = st.text_input(
            "YouTube Video URL",
            placeholder="https://www.youtube.com/watch?v=...",
        ).strip()
    with col_clips:
        max_allowed_now = min(3, max(1, daily_limit - used_today)) if tier == "Free" else 3
        max_clips = st.selectbox(
            "Max Clips",
            options=[1, 2, 3],
            index=max_allowed_now - 1,
        )

    run_clicked = st.button("Generate Viral Shorts", type="primary", use_container_width=True)

    if run_clicked:
        effective_key = user_api_key or os.environ.get("GEMINI_API_KEY", "") or os.environ.get("GOOGLE_API_KEY", "")
        if not effective_key:
            st.error("No Gemini API key configured. Paste your free Gemini API key under the API Key tab in the top bar.")
            st.stop()
        if tier == "Free" and (used_today + max_clips) > daily_limit:
            st.warning(
                f"Daily limit reached ({used_today}/{daily_limit} clips used today). "
                + ("Upgrade to **Premium (?30/mo)** for unlimited clips!" if has_byok else "Paste your own Gemini API key for **9 clips/day**, or upgrade to **Premium (?50/mo)**!")
            )
            st.stop()

        vid_id = extract_video_id(video_url)
        if not vid_id:
            st.error("Please enter a valid YouTube video or Shorts URL.")
            st.stop()

        session_out_dir = PUBLIC_SESSIONS_DIR / st.session_state.session_id
        if session_out_dir.exists():
            shutil.rmtree(session_out_dir, ignore_errors=True)
        session_out_dir.mkdir(parents=True, exist_ok=True)
        st.session_state.generated_clips = []

        env = os.environ.copy()
        env["GEMINI_API_KEY"] = effective_key
        env["PYTHONUTF8"] = "1"
        env["PUBLIC_WEB_MODE"] = "1"

        env["MAX_CLIPS"] = str(max_clips)
        cmd = [sys.executable, "main.py", "run", video_url]

        status_box = st.status("Processing video through AI pipeline...", expanded=True)
        log_placeholder = status_box.empty()
        log_lines = []

        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(ROOT_DIR),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            assert proc.stdout is not None
            for raw_line in proc.stdout:
                clean = re.sub(r"\[[0-9;]*m", "", raw_line).rstrip()
                if clean:
                    log_lines.append(clean)
                    log_placeholder.code("\n".join(log_lines[-18:]), language="text")
            proc.wait()

            CLIPS_DIR.mkdir(parents=True, exist_ok=True)
            produced = sorted(CLIPS_DIR.glob(f"*{vid_id}*.mp4"))
            saved_clips = []
            for idx, clip_file in enumerate(produced[:max_clips], start=1):
                dest_mp4 = session_out_dir / clip_file.name
                shutil.move(str(clip_file), str(dest_mp4))
                for ext in (".json", ".srt"):
                    sidecar = clip_file.with_suffix(ext)
                    if sidecar.exists():
                        sidecar.unlink(missing_ok=True)
                cloud_url = upload_clip_and_delete_local(dest_mp4, st.session_state.session_id)
                saved_clips.append({
                    "index": idx,
                    "name": dest_mp4.name,
                    "path": str(dest_mp4),
                    "url": cloud_url or "",
                })

            st.session_state.generated_clips = saved_clips
            if saved_clips:
                add_clips_used_today(user_identity, len(saved_clips))
                status_box.update(label=f"\u2705 Generated {len(saved_clips)} viral Short(s) & synced to cloud!", state="complete")
            else:
                status_box.update(label="\u26A0\uFE0F No clips produced - check logs above.", state="error")
        except Exception as exc:
            status_box.update(label=f"\u274C Pipeline error: {exc}", state="error")

# --- MODE 3: DIAMOND ---
elif tier == "Diamond":
    st.subheader("\U0001F4A0 Diamond Autopilot - Auto Video Selection & Channel Upload")
    niche_query = st.text_input(
        "Topic / Niche or Source Channel URL to Auto-Select Videos From",
        placeholder="e.g. tech podcasts, motivational speeches, or https://www.youtube.com/@ChannelName",
    ).strip()
    if st.button("\u26A1 Auto-Select & Upload Clips to My Channel", type="primary", use_container_width=True):
        if not niche_query:
            st.error("Enter a topic/niche or source channel URL first.")
        elif not (yt_client_id and yt_client_secret and yt_refresh_token):
            st.error("Please fill in your YouTube Client ID, Client Secret, and Refresh Token above.")
        else:
            from autopilot import run_autopilot_batch
            logs = []
            with st.status(f"Running Diamond Autopilot for '{niche_query}'...", expanded=True) as d_status:
                log_area = st.empty()
                def _d_log(msg: str) -> None:
                    logs.append(msg)
                    log_area.code("\n".join(logs[-25:]), language="text")
                result = run_autopilot_batch(
                    raw_input=niche_query,
                    mode="search",
                    yt_client_id=yt_client_id,
                    yt_client_secret=yt_client_secret,
                    yt_refresh_token=yt_refresh_token,
                    gemini_api_key=user_gemini_key,
                    max_clips=3,
                    log_fn=_d_log,
                )
                if result.get("ok") and result.get("uploaded"):
                    d_status.update(label=f"Uploaded {len(result['uploaded'])} Short(s) from '{result['video_title']}'!", state="complete")
                    for u in result["uploaded"]:
                        st.success(f"Short #{u['index']}: **{u['title']}** -> {u['url']}")
                elif result.get("ok"):
                    d_status.update(label="Clips rendered, but YouTube upload returned no video ID ? check logs.", state="error")
                else:
                    d_status.update(label=f"Autopilot error: {result.get('error')}", state="error")

# --- MODE 4: LEGENDARY ---
elif tier == "Legendary":
    st.subheader("\U0001F451 Legendary 24/7 Loop Engine")
    loop_scope = st.radio(
        "Choose Autonomous Clipping Scope",
        options=[
            "\U0001F3AF Clip Specific YouTube Channel(s)",
            "\U0001F310 Clip Whole YouTube (Trending & Viral Discovery)",
        ],
        horizontal=True,
    )
    if loop_scope.startswith("\U0001F3AF"):
        target_channels = st.text_area(
            "Target YouTube Channel URLs / Handles (one per line)",
            placeholder="https://www.youtube.com/@JoeRogan\nhttps://www.youtube.com/@LexFridman",
        ).strip()
    else:
        target_niches = st.text_input(
            "Global YouTube Discovery Keywords / Categories",
            value="trending podcasts, science breakthroughs, startup stories",
        ).strip()

    col_start, col_stop = st.columns(2)
    if col_start.button("\u25B6\uFE0F Start 24/7 Legendary Loop", type="primary", use_container_width=True):
        if not (yt_client_id and yt_client_secret and yt_refresh_token):
            st.error("Configure your YouTube OAuth credentials above before starting the 24/7 loop.")
        else:
            st.session_state.legendary_running = True
    if col_stop.button("\u23F9\uFE0F Stop Loop", use_container_width=True):
        st.session_state.legendary_running = False

    if st.session_state.legendary_running:
        from autopilot import run_autopilot_batch
        st.success(f"\U0001F7E2 Legendary Loop Active ({loop_scope}) - continuously clipping and uploading to your YouTube channel.")
        l_mode = "channels" if loop_scope.startswith("\U0001F3AF") else "search"
        l_input = target_channels if l_mode == "channels" else target_niches
        if not l_input:
            st.warning("Enter at least one channel URL or discovery keyword above.")
            st.session_state.legendary_running = False
        else:
            logs = []
            with st.status("Legendary Engine: Running autonomous cycle...", expanded=True) as l_status:
                log_area = st.empty()
                def _l_log(msg: str) -> None:
                    logs.append(msg)
                    log_area.code("\n".join(logs[-25:]), language="text")
                res = run_autopilot_batch(
                    raw_input=l_input,
                    mode=l_mode,
                    yt_client_id=yt_client_id,
                    yt_client_secret=yt_client_secret,
                    yt_refresh_token=yt_refresh_token,
                    gemini_api_key=user_gemini_key,
                    max_clips=3,
                    log_fn=_l_log,
                )
                if res.get("ok"):
                    l_status.update(label=f"Cycle finished ({len(res.get('uploaded', []))} Short(s) uploaded). Cooling down 20s before next cycle...", state="complete")
                else:
                    l_status.update(label=f"Cycle skipped/error: {res.get('error')} ? retrying in 20s...", state="error")
            time.sleep(20)
            st.rerun()

# --- RENDER DOWNLOAD GALLERY ---
if st.session_state.generated_clips:
    st.divider()
    st.subheader("\u2728 Your Rendered Shorts")
    has_local = any(Path(item["path"]).exists() for item in st.session_state.generated_clips)
    if len(st.session_state.generated_clips) > 1 and has_local:
        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for item in st.session_state.generated_clips:
                mp = Path(item["path"])
                if mp.exists():
                    zf.write(mp, arcname=mp.name)
        st.download_button(
            label=f"\U0001F4E6 Download All {len(st.session_state.generated_clips)} Clips (.ZIP)",
            data=zip_buf.getvalue(),
            file_name="clipforge_shorts.zip",
            mime="application/zip",
        )

    cols = st.columns(len(st.session_state.generated_clips))
    for col, item in zip(cols, st.session_state.generated_clips):
        clip_url = item.get("url", "")
        clip_path = Path(item["path"])
        with col:
            st.markdown(f"**Clip #{item['index']}**")
            if clip_url:
                st.video(clip_url)
                st.link_button(
                    label=f"\u2B07\uFE0F Download Clip #{item['index']} (Cloud - 1h link)",
                    url=clip_url,
                    use_container_width=True,
                )
            elif clip_path.exists():
                st.video(str(clip_path))
                with open(clip_path, "rb") as f:
                    st.download_button(
                        label=f"\u2B07\uFE0F Download Clip #{item['index']}",
                        data=f.read(),
                        file_name=item["name"],
                        mime="video/mp4",
                        key=f"dl_{item['index']}_{st.session_state.session_id}",
                        use_container_width=True,
                    )


render_ad_slot(tier)


