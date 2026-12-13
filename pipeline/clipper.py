"""Video clipping and cropping module for the viral-clip-pipeline project.

Provides functions to check FFmpeg availability, crop videos to vertical 9:16
format for Shorts/Reels, and extract clips without cropping.
"""

import logging
from pathlib import Path
import shutil
import subprocess

import ffmpeg
from rich.console import Console
from rich.logging import RichHandler

console = Console()

logger = logging.getLogger("pipeline.clipper")
if not logger.handlers:
    handler = RichHandler(
        console=console,
        rich_tracebacks=True,
        show_time=True,
        show_level=True,
    )
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def check_ffmpeg() -> bool:
    """Checks if ffmpeg is on PATH, raises RuntimeError if not.

    Returns:
        bool: True if ffmpeg is found on PATH.

    Raises:
        RuntimeError: If ffmpeg is not found on PATH.
    """
    if shutil.which("ffmpeg") is None:
        logger.error("ffmpeg executable not found on system PATH.")
        raise RuntimeError("ffmpeg is not installed or not found on PATH.")
    return True



def _detect_face_center_x(video_path: Path, start: float, end: float, src_w: int) -> int | None:
    """Samples up to 8 frames across [start, end] to find the median speaker face X coordinate."""
    try:
        import cv2
        import statistics

        cascade_cls = getattr(cv2, "CascadeClassifier", None)
        data_mod = getattr(cv2, "data", None)
        if cascade_cls is None or data_mod is None:
            return None

        cascade_path = data_mod.haarcascades + "haarcascade_frontalface_default.xml"
        face_cascade = cascade_cls(cascade_path)
        if face_cascade.empty():
            return None

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return None

        duration = max(1.0, end - start)
        samples = 8
        face_centers_x: list[float] = []

        try:
            for i in range(samples):
                t_sec = start + (duration * (i + 0.5) / samples)
                cap.set(cv2.CAP_PROP_POS_MSEC, t_sec * 1000.0)
                ok, frame = cap.read()
                if not ok or frame is None:
                    continue
                h, w = frame.shape[:2]
                scale = 480.0 / max(w, 1)
                small = cv2.resize(frame, (int(w * scale), int(h * scale))) if scale < 1.0 else frame
                gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
                faces = face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(24, 24))
                if len(faces) > 0:
                    fx, fy, fw, fh = max(faces, key=lambda r: r[2] * r[3])
                    center_x_norm = (fx + fw / 2.0) / small.shape[1]
                    face_centers_x.append(center_x_norm * src_w)
        finally:
            cap.release()

        if not face_centers_x:
            return None
        return int(statistics.median(face_centers_x))
    except Exception:
        return None


def crop_to_vertical(
    input_path: Path,
    output_path: Path,
    start: float,
    end: float,
    target_w: int = 1080,
    target_h: int = 1920,
) -> Path:
    """Crops a video to a vertical 9:16 aspect ratio centered horizontally, then scales it.

    Uses ffmpeg-python to:
      1. Trim video: ss=start, to=end
      2. Detect source dimensions using ffprobe (via ffmpeg.probe)
      3. Calculate crop: crop to 9:16 by cropping width from center (crop=min(iw, ih*9/16):ih:center)
      4. Scale to target_w x target_h
      5. Apply video filter chain: crop then scale
      6. Use libx264 (video), aac (audio), crf=18, preset=fast
      7. Overwrite output

    Args:
        input_path: Path to the input video file.
        output_path: Path where the processed vertical video should be saved.
        start: Start time in seconds.
        end: End time in seconds.
        target_w: Target output width in pixels (default: 1080).
        target_h: Target output height in pixels (default: 1920).

    Returns:
        Path: Path to the output video file.

    Raises:
        RuntimeError: If ffmpeg is not installed or ffmpeg execution fails.
        ValueError: If video streams are not found in the input file.
    """
    check_ffmpeg()
    input_path = Path(input_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    logger.info(
        f"Cropping video '{input_path}' to vertical 9:16 ({target_w}x{target_h}) "
        f"from {start}s to {end}s"
    )

    # 1. Trim video: ss=start, to=end
    in_file = ffmpeg.input(str(input_path), ss=start, to=end)

    # 2. Detect source dimensions using ffprobe (via ffmpeg.probe)
    try:
        probe_data = ffmpeg.probe(str(input_path))
    except ffmpeg.Error as exc:
        err_msg = exc.stderr.decode("utf-8", errors="replace") if exc.stderr else str(exc)
        logger.error(f"ffprobe failed for {input_path}: {err_msg}")
        raise RuntimeError(f"ffprobe failed for {input_path}: {err_msg}") from exc

    video_streams = [
        s for s in probe_data.get("streams", []) if s.get("codec_type") == "video"
    ]
    if not video_streams:
        logger.error(f"No video stream found in {input_path}")
        raise ValueError(f"No video stream found in {input_path}")

    src_w = int(video_streams[0]["width"])
    src_h = int(video_streams[0]["height"])
    logger.info(f"Detected source dimensions: {src_w}x{src_h}")

    # 3. Calculate crop: crop to 9:16 by cropping width from center (crop=min(iw, ih*9/16):ih:center)
    crop_w = int(min(src_w, src_h * 9 / 16)) & ~1
    crop_h = int(src_h) & ~1
    crop_x = int((src_w - crop_w) / 2)
    crop_y = 0
    if src_w > crop_w:
        face_x = _detect_face_center_x(input_path, start, end, src_w)
        if face_x is not None:
            crop_x = max(0, min(src_w - crop_w, face_x - (crop_w // 2)))
            logger.info(f"Smart face-track lock: face_x={face_x} -> adjusted crop_x={crop_x}")
        else:
            logger.info("No face detected in sample frames; using default center crop.")
    logger.info(
        f"Calculated 9:16 crop box: width={crop_w}, height={crop_h}, x={crop_x}, y={crop_y}"
    )

    # 4 & 5. Apply video filter chain: crop then scale
    video = (
        in_file.video
        .crop(crop_x, crop_y, crop_w, crop_h)
        .filter("scale", target_w, target_h)
        .filter("setsar", "1")
    )

    # 6. Use libx264 (video), aac (audio), crf=18, preset=fast
    # 7. Overwrite output
    out = ffmpeg.output(
        video,
        in_file.audio,
        str(output_path),
        vcodec="libx264",
        acodec="aac",
        pix_fmt="yuv420p",
        crf=18,
        preset="fast",
    ).overwrite_output()

    try:
        out.run(capture_stdout=True, capture_stderr=True)
    except ffmpeg.Error as exc:
        err_msg = exc.stderr.decode("utf-8", errors="replace") if exc.stderr else str(exc)
        logger.error(f"FFmpeg execution failed: {err_msg}")
        raise RuntimeError(f"FFmpeg execution failed: {err_msg}") from exc

    logger.info(f"Successfully generated vertical clip: {output_path}")
    return output_path


def extract_clip(
    input_path: Path,
    output_path: Path,
    start: float,
    end: float,
) -> Path:
    """Extracts clip WITHOUT cropping (for subtitle burning step).

    Uses -ss and -to with copy codec for speed, then re-encode if needed.

    Args:
        input_path: Path to the input video.
        output_path: Path where the extracted clip will be saved.
        start: Start time in seconds.
        end: End time in seconds.

    Returns:
        Path: Path to the extracted output clip.

    Raises:
        RuntimeError: If ffmpeg is not found on PATH or extraction fails.
    """
    check_ffmpeg()
    input_path = Path(input_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    logger.info(
        f"Extracting clip without crop from '{input_path}' to '{output_path}' "
        f"[{start}s - {end}s]"
    )

    # Attempt fast stream copy using -ss and -to with copy codec
    copy_cmd = [
        "ffmpeg",
        "-y",
        "-ss", str(start),
        "-to", str(end),
        "-i", str(input_path),
        "-c", "copy",
        str(output_path),
    ]

    logger.info(f"Running fast stream copy: {' '.join(copy_cmd)}")
    result = subprocess.run(
        copy_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    if result.returncode == 0:
        logger.info(f"Fast stream copy successful: {output_path}")
        return output_path

    logger.warning(
        f"Stream copy failed (returncode {result.returncode}): {result.stderr.strip()}. "
        "Falling back to re-encoding clip..."
    )

    # Re-encode fallback
    reencode_cmd = [
        "ffmpeg",
        "-y",
        "-ss", str(start),
        "-to", str(end),
        "-i", str(input_path),
        "-c:v", "libx264",
        "-c:a", "aac",
        "-preset", "fast",
        "-crf", "18",
        str(output_path),
    ]

    logger.info(f"Running re-encode: {' '.join(reencode_cmd)}")
    reencode_result = subprocess.run(
        reencode_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    if reencode_result.returncode != 0:
        err_text = reencode_result.stderr.strip()
        logger.error(f"Re-encoding failed: {err_text}")
        raise RuntimeError(f"Clip extraction failed during re-encode: {err_text}")

    logger.info(f"Re-encoded clip extracted successfully: {output_path}")
    return output_path
