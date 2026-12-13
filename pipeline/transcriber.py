import json
import subprocess
import tempfile
from pathlib import Path
from faster_whisper import WhisperModel
from rich.console import Console

console = Console()

def transcribe(
    video_path: Path,
    model_size: str = "base",
    device: str = "cpu",
    compute_type: str = "int8",
) -> list[dict]:
    model_size = "base"
    console.log(
        f"Loading WhisperModel(model_size={model_size!r}, device={device!r}, compute_type={compute_type!r})..."
    )
    model = WhisperModel(model_size, device=device, compute_type=compute_type)
    console.log(f"Transcribing in 10-min chunks (low-RAM mode): {video_path}")

    words: list[dict] = []
    chunk_sec = 600
    with tempfile.TemporaryDirectory() as tmpdir:
        pattern = str(Path(tmpdir) / "chunk_%03d.wav")
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(video_path),
                "-vn", "-ac", "1", "-ar", "16000",
                "-f", "segment", "-segment_time", str(chunk_sec),
                pattern,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        chunks = sorted(Path(tmpdir).glob("chunk_*.wav"))
        for idx, chunk_path in enumerate(chunks):
            offset = idx * chunk_sec
            console.log(f"  Chunk {idx + 1}/{len(chunks)} (offset {offset}s)...")
            segments, info = model.transcribe(
                str(chunk_path),
                word_timestamps=True,
                beam_size=5,
                language=None,
            )
            if getattr(info, "language", "en") != "en" and getattr(info, "language_probability", 0.0) > 0.6:
                console.log(f"[yellow]Skipping non-English audio detected ({info.language}, prob={info.language_probability:.2f}).[/yellow]")
                return []
            for segment in segments:
                if segment.words is None:
                    continue
                for word in segment.words:
                    words.append(
                        {
                            "word": word.word.strip(),
                            "start": float(word.start) + offset,
                            "end": float(word.end) + offset,
                        }
                    )

    return words

def save_transcript(words: list[dict], output_path: Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(words, indent=2, ensure_ascii=False), encoding="utf-8")
    console.log(f"Saved transcript ({len(words)} words) to: {output_path}")
    return output_path

def words_to_srt_segments(words: list[dict], max_words: int = 4, max_duration: float = 2.0) -> list[dict]:
    if not words:
        return []
    segments: list[dict] = []
    chunk: list[dict] = []
    for w in words:
        if not chunk:
            chunk.append(w)
            continue
        duration = float(w["end"]) - float(chunk[0]["start"])
        gap = float(w["start"]) - float(chunk[-1]["end"])
        if len(chunk) >= max_words or duration > max_duration or gap > 0.6:
            segments.append(
                {
                    "index": len(segments) + 1,
                    "start": float(chunk[0]["start"]),
                    "end": float(chunk[-1]["end"]),
                    "text": " ".join(x["word"].strip() for x in chunk if x.get("word")),
                }
            )
            chunk = [w]
        else:
            chunk.append(w)
    if chunk:
        segments.append(
            {
                "index": len(segments) + 1,
                "start": float(chunk[0]["start"]),
                "end": float(chunk[-1]["end"]),
                "text": " ".join(x["word"].strip() for x in chunk if x.get("word")),
            }
        )
    return segments
