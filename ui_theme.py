import os
import streamlit as st
import streamlit.components.v1 as components

def apply_tekton_theme():
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@600;700&family=JetBrains+Mono:wght@500;600&display=swap');
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
    .stApp {
        background-color: #09111E;
        background-image:
            linear-gradient(rgba(255, 255, 255, 0.03) 1px, transparent 1px),
            linear-gradient(90deg, rgba(255, 255, 255, 0.03) 1px, transparent 1px),
            radial-gradient(900px circle at 15% -5%, rgba(99, 102, 241, 0.14), transparent 55%),
            radial-gradient(750px circle at 88% 8%, rgba(255, 87, 34, 0.08), transparent 50%);
        background-size: 56px 56px, 56px 56px, 100% 100%, 100% 100%;
    }
    section[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] {
        display: none !important;
    }
    .block-container {
        max-width: 1140px !important;
        padding-top: 1.4rem !important;
        padding-bottom: 3rem !important;
    }
    [data-testid="stExpander"], div[data-testid="stForm"], div[data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(13, 21, 36, 0.78) !important;
        backdrop-filter: blur(14px);
        border: 1px solid rgba(255, 255, 255, 0.09) !important;
        border-radius: 14px !important;
    }
    input, textarea, div[data-baseweb="select"] > div {
        background-color: rgba(9, 15, 28, 0.94) !important;
        border: 1px solid rgba(255, 255, 255, 0.14) !important;
        border-radius: 8px !important;
        color: #F8FAFC !important;
    }
    input:focus, textarea:focus {
        border-color: #FF5722 !important;
        box-shadow: 0 0 0 2px rgba(255, 87, 34, 0.22) !important;
    }
    button[kind="primary"] {
        background: #FF5722 !important;
        color: #FFFFFF !important;
        font-weight: 600 !important;
        border: none !important;
        border-radius: 6px !important;
        box-shadow: 0 6px 20px rgba(255, 87, 34, 0.30) !important;
        transition: all 0.18s ease !important;
    }
    button[kind="primary"]:hover {
        background: #F4511E !important;
        transform: translateY(-1px);
    }
    button[kind="secondary"] {
        background: transparent !important;
        color: #94A3B8 !important;
        border: none !important;
        border-bottom: 2px solid transparent !important;
        border-radius: 0px !important;
        font-weight: 500 !important;
        padding: 0.35rem 0.15rem !important;
        transition: all 0.15s ease !important;
    }
    button[kind="secondary"]:hover {
        color: #F8FAFC !important;
        border-bottom: 2px solid rgba(255, 87, 34, 0.55) !important;
    }
    [data-testid="stToolbarActions"], [data-testid="stMainMenu"], .stDeployButton, #MainMenu, footer {
        display: none !important;
    }
    header[data-testid="stHeader"] {
        background: transparent !important;
        height: 0 !important;
    }
    .tekton-logo {
        display: inline-flex; align-items: center; gap: 10px;
        font-family: 'Space Grotesk', sans-serif; font-weight: 700;
        font-size: 1.15rem; letter-spacing: 0.12em; color: #F8FAFC;
        padding-top: 6px;
    }
    .tekton-logo-box {
        border: 1px solid rgba(255, 255, 255, 0.45);
        padding: 2px 8px; font-size: 0.78rem; letter-spacing: 0.14em;
        color: #E2E8F0; font-family: 'JetBrains Mono', monospace;
    }
    .tekton-eyebrow {
        display: inline-flex; align-items: center; gap: 10px;
        color: #FF5722; font-family: 'Inter', sans-serif;
        font-size: 0.88rem; font-weight: 600; margin-bottom: 14px;
    }
    .tekton-eyebrow-line {
        width: 22px; height: 2px; background: #FF5722; display: inline-block;
    }
    .tekton-hero-title {
        font-family: 'Space Grotesk', sans-serif;
        font-size: clamp(2.4rem, 4.5vw, 3.6rem);
        font-weight: 700; line-height: 1.08; letter-spacing: -0.03em;
        color: #F1F5F9; margin: 0 0 16px 0;
    }
    .tekton-hero-sub {
        color: #94A3B8; font-size: 1.05rem; line-height: 1.65;
        max-width: 680px; margin-bottom: 26px;
    }
    .tekton-grid {
        display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
        gap: 18px; margin-top: 28px;
    }
    .tekton-card {
        background: rgba(13, 21, 36, 0.72);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 12px; padding: 22px;
    }
    .tekton-step {
        font-family: 'JetBrains Mono', monospace; font-size: 0.74rem;
        color: #FF5722; letter-spacing: 0.08em; margin-bottom: 8px;
    }
    .tekton-card h4 {
        font-family: 'Space Grotesk', sans-serif; color: #F8FAFC;
        font-size: 1.1rem; margin: 0 0 8px 0;
    }
    .tekton-card p {
        color: #94A3B8; font-size: 0.9rem; line-height: 1.55; margin: 0;
    }
    .plan-feature-list {
        list-style: none; padding: 0; margin: 12px 0 0 0;
        color: #CBD5E1; font-size: 0.88rem; line-height: 1.75;
    }
    .plan-feature-list li::before {
        content: "- "; color: #FF5722; font-weight: 700;
    }
    </style>
    """, unsafe_allow_html=True)

def render_tekton_navbar():
    if "active_nav" not in st.session_state:
        st.session_state.active_nav = "Home"

    active = st.session_state.active_nav
    nav_items = [
        ("Home", "nav_home"),
        ("Free Demo", "nav_demo"),
        ("How It Works", "nav_specs"),
        ("API Key", "nav_api"),
        ("Pricing", "nav_pricing"),
    ]

    key_map = dict(nav_items)
    key_map["Upgrade"] = "nav_upgrade"
    active_key = key_map.get(active, "nav_home")

    if active == "Upgrade":
        st.markdown("""
        <style>
        .st-key-nav_upgrade button[kind="primary"] {
            background: #FFFFFF !important;
            color: #09111E !important;
            font-weight: 700 !important;
            box-shadow: 0 0 0 2px #FF5722, 0 8px 24px rgba(255, 87, 34, 0.45) !important;
        }
        </style>
        """, unsafe_allow_html=True)
    else:
        st.markdown(f"""
        <style>
        .st-key-{active_key} button[kind="secondary"] {{
            color: #FFFFFF !important;
            font-weight: 700 !important;
            border-bottom: 2px solid #FF5722 !important;
            background: rgba(255, 87, 34, 0.10) !important;
        }}
        </style>
        """, unsafe_allow_html=True)

    c_logo, c_sp, c1, c2, c3, c4, c5, c_cta = st.columns([2.3, 0.5, 0.85, 1.15, 1.25, 0.95, 0.95, 1.2])
    with c_logo:
        st.markdown('<div class="tekton-logo">CLIPFORGE <span class="tekton-logo-box">AI</span></div>', unsafe_allow_html=True)
    for col, (label, key) in zip([c1, c2, c3, c4, c5], nav_items):
        with col:
            if st.button(label, key=key, use_container_width=True):
                st.session_state.active_nav = label
                st.rerun()
    with c_cta:
        if st.button("Upgrade", key="nav_upgrade", type="primary", use_container_width=True):
            st.session_state.active_nav = "Upgrade"
            st.rerun()

    components.html("""
    <div style="display:flex;justify-content:flex-end;align-items:center;font-family:'JetBrains Mono',monospace;">
        <button id="cf-audio-btn" onclick="toggleAudio()" style="
            background: rgba(13, 21, 36, 0.85);
            color: #F8FAFC;
            border: 1px solid rgba(255, 87, 34, 0.45);
            border-radius: 6px;
            padding: 4px 11px;
            font-size: 11px;
            letter-spacing: 0.08em;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            gap: 7px;
        ">
            <span id="cf-audio-dot" style="width:7px;height:7px;border-radius:50%;background:#64748B;display:inline-block;"></span>
            <span id="cf-audio-label">SOUND: MUTED</span>
        </button>
    </div>
    <script>
    const P = window.parent;
    if (!P._cfAudio) {
        P._cfAudio = {
            ctx: null,
            isMuted: true,
            isPlaying: false,
            timer: null,
            step: 0,
            notes: [110.00, 130.81, 164.81, 196.00, 220.00, 261.63]
        };
    }
    const S = P._cfAudio;

    function playPadNote() {
        if (!S.ctx || S.isMuted || S.ctx.state !== "running") return;
        const now = S.ctx.currentTime;
        const osc = S.ctx.createOscillator();
        const gain = S.ctx.createGain();
        osc.type = "triangle";
        osc.frequency.setValueAtTime(S.notes[S.step % S.notes.length], now);
        S.step++;
        gain.gain.setValueAtTime(0.0001, now);
        gain.gain.exponentialRampToValueAtTime(0.22, now + 0.4);
        gain.gain.exponentialRampToValueAtTime(0.0001, now + 3.2);
        osc.connect(gain);
        gain.connect(S.ctx.destination);
        osc.start(now);
        osc.stop(now + 3.3);
    }

    async function ensureRunning(playNow) {
        const AudioCtx = P.AudioContext || P.webkitAudioContext;
        if (!S.ctx) S.ctx = new AudioCtx();
        if (S.ctx.state === "suspended") await S.ctx.resume();
        if (!S.isPlaying) {
            S.isPlaying = true;
            S.timer = P.setInterval(playPadNote, 2500);
        }
        if (playNow && !S.isMuted) playPadNote();
        updateBtn();
    }

    function updateBtn() {
        const lbl = document.getElementById("cf-audio-label");
        const dot = document.getElementById("cf-audio-dot");
        if (!lbl || !dot) return;
        if (S.isMuted) {
            lbl.innerText = "SOUND: MUTED";
            dot.style.background = "#64748B";
        } else {
            lbl.innerText = "SOUND: ON";
            dot.style.background = "#FF5722";
        }
    }

    async function toggleAudio() {
        S.isMuted = !S.isMuted;
        if (S.isMuted) {
            if (S.ctx && S.ctx.state === "running") await S.ctx.suspend();
            updateBtn();
        } else {
            await ensureRunning(true);
        }
    }

    updateBtn();
    if (!S.isMuted) {
        ensureRunning(false).catch(() => {});
        ["click", "keydown", "touchstart"].forEach(evt => {
            P.document.addEventListener(evt, () => {
                if (!S.isMuted && (!S.ctx || S.ctx.state !== "running")) {
                    ensureRunning(true).catch(() => {});
                }
            }, { once: true });
        });
    }
    </script>
    """, height=34)

    st.markdown("<hr style='border:none;border-top:1px solid rgba(255,255,255,0.08);margin:4px 0 22px 0;'>", unsafe_allow_html=True)
    return st.session_state.active_nav

def render_tekton_hero():
    st.markdown("""
    <div>
        <div class="tekton-eyebrow"><span class="tekton-eyebrow-line"></span>AI Viral Clip Studio &bull; 9:16 Engine</div>
        <h1 class="tekton-hero-title">Off the timeline,<br>onto the feed.</h1>
        <p class="tekton-hero-sub">
            An automated AI studio for long-form creators. Paste any YouTube video to extract high-retention hooks, lock active speakers into 9:16 vertical framing, and burn in dynamic captions in minutes.
        </p>
    </div>
    """, unsafe_allow_html=True)

def render_tekton_specs():
    st.markdown("""
    <div class="tekton-grid">
        <div class="tekton-card">
            <div class="tekton-step">01 / HOOK EXTRACTION</div>
            <h4>Retention Peak Scoring</h4>
            <p>Gemini analyzes transcript pacing and narrative tension to isolate the highest-converting moments.</p>
        </div>
        <div class="tekton-card">
            <div class="tekton-step">02 / ACTIVE SPEAKER CROP</div>
            <h4>Dynamic 9:16 Framing</h4>
            <p>Computer vision tracks speaker movement and locks subjects cleanly inside vertical mobile framing.</p>
        </div>
        <div class="tekton-card">
            <div class="tekton-step">03 / VIRAL CAPTIONS</div>
            <h4>Burned-In Subtitles</h4>
            <p>Word-timed, high-contrast captions rendered directly onto the video stream for Shorts and Reels.</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

def render_ad_slot(tier: str = "Free"):
    if tier != "Free":
        return
    custom_ad_html = os.environ.get("AD_SCRIPT_HTML", "").strip()
    if custom_ad_html:
        components.html(custom_ad_html, height=110)
    else:
        components.html("""
        <div style="
            background: rgba(13, 21, 36, 0.72);
            border: 1px dashed rgba(255, 255, 255, 0.16);
            border-radius: 10px;
            padding: 14px 18px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-family: 'Inter', sans-serif;
            color: #94A3B8;
            font-size: 13px;
        ">
            <div>
                <span style="font-family:'JetBrains Mono',monospace;font-size:10px;color:#FF5722;border:1px solid rgba(255,87,34,0.4);padding:2px 6px;border-radius:4px;margin-right:8px;">SPONSORED</span>
                <strong style="color:#F8FAFC;">Ad Slot Ready</strong> - Add your Adsterra / EthicalAds script via <code style="color:#E2E8F0;">AD_SCRIPT_HTML</code> in Secrets (automatically hidden for Paid Plans).
            </div>
        </div>
        """, height=72)
