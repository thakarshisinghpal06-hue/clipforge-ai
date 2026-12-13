import json
import os, subprocess
os.environ["PYTHONIOENCODING"] = "utf-8"
os.environ["PYTHONUTF8"] = "1"
import sys
import time
from pathlib import Path
import streamlit as st

st.set_page_config(page_title="Viral Clip Pipeline", page_icon="🎬", layout="wide")
st.title("🎬 Viral Clip Pipeline Control Center")

HISTORY_FILE = Path("processed_videos.json")
STOP_FILE = Path("STOP")
LOG_FILE = Path("pipeline_ui.log")

if "proc" not in st.session_state:
    st.session_state.proc = None

def is_running() -> bool:
    p = st.session_state.proc
    return p is not None and p.poll() is None

def start_script(cmd: list[str]) -> None:
    if STOP_FILE.exists():
        STOP_FILE.unlink()
    log_handle = open(LOG_FILE, "w", encoding="utf-8")
    st.session_state.proc = subprocess.Popen(
        cmd,
        stdout=log_handle,
        stderr=subprocess.STDOUT,
        text=True,
    )

col1, col2, col3 = st.columns(3)

with col1:
    st.subheader("1. Autopilot Loop")
    if not is_running():
        if st.button("▶️ Start Autopilot", type="primary", use_container_width=True):
            start_script([sys.executable, "-u", "autopilot.py"])
            st.rerun()
    else:
        st.success("Pipeline is currently running...")
        if st.button("🛑 Graceful Stop (After Current Video)", use_container_width=True):
            STOP_FILE.touch()
            st.warning("STOP file created. Will finish current video and exit.")
        if st.button("⚡ Force Stop Now", type="secondary", use_container_width=True):
            st.session_state.proc.terminate()
            st.rerun()

with col2:
    st.subheader("2. Single Video or Channel")
    target_url = st.text_input("Paste YouTube Video or @Channel URL:")
    c_a, c_b = st.columns(2)
    with c_a:
        if st.button("Clip Single Video", disabled=is_running() or not target_url.strip(), use_container_width=True):
            start_script([sys.executable, "-u", "main.py", "run", target_url.strip(), "--cleanup-clips"])
            st.rerun()
    with c_b:
        if st.button("Loop Channel", disabled=is_running() or not target_url.strip(), use_container_width=True):
            start_script([sys.executable, "-u", "channel_loop.py", target_url.strip()])
            st.rerun()

with col3:
    st.subheader("3. Stats & History")
    seen = json.loads(HISTORY_FILE.read_text(encoding="utf-8")) if HISTORY_FILE.exists() else []
    st.metric("Total Source Videos Processed", len(seen))
    if seen:
        st.caption(f"Last Video ID: `{seen[-1]}`")

st.divider()

st.subheader("📟 Live Pipeline Logs")
if st.button("🔄 Refresh Logs"):
    st.rerun()

if LOG_FILE.exists():
    lines = LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()
    st.code("\n".join(lines[-40:]) if lines else "Waiting for output...", language="text")
else:
    st.info("Click Start Autopilot or Clip Single Video to see live progress here.")

if is_running():
    time.sleep(3)
    st.rerun()
