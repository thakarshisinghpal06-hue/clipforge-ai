from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    google_api_key: str
    youtube_client_id: str
    youtube_client_secret: str
    youtube_refresh_token: str
    instagram_access_token: str
    instagram_user_id: str
    output_dir: Path = Path("./output")
    whisper_model: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    def __post_init__(self) -> None:
        if isinstance(self.output_dir, str):
            self.output_dir = Path(self.output_dir)

    @classmethod
    def from_env(cls, dotenv_path: str | Path | None = None) -> Config:
        if dotenv_path is not None:
            load_dotenv(dotenv_path=dotenv_path)
        else:
            load_dotenv()

        google_api_key = os.getenv("GOOGLE_API_KEY")
        if not google_api_key or not google_api_key.strip():
            raise ValueError("GOOGLE_API_KEY environment variable is missing or empty")

        return cls(
            google_api_key=google_api_key,
            youtube_client_id=os.getenv("YOUTUBE_CLIENT_ID", ""),
            youtube_client_secret=os.getenv("YOUTUBE_CLIENT_SECRET", ""),
            youtube_refresh_token=os.getenv("YOUTUBE_REFRESH_TOKEN", ""),
            instagram_access_token=os.getenv("INSTAGRAM_ACCESS_TOKEN", ""),
            instagram_user_id=os.getenv("INSTAGRAM_USER_ID", ""),
            output_dir=Path(os.getenv("OUTPUT_DIR") or "./output"),
            whisper_model=os.getenv("WHISPER_MODEL") or "small",
            whisper_device=os.getenv("WHISPER_DEVICE") or "cpu",
            whisper_compute_type=os.getenv("WHISPER_COMPUTE_TYPE") or "int8",
        )

    @property
    def clips_dir(self) -> Path:
        path = self.output_dir / "clips"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def transcripts_dir(self) -> Path:
        path = self.output_dir / "transcripts"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def uploads_dir(self) -> Path:
        path = self.output_dir / "uploads"
        path.mkdir(parents=True, exist_ok=True)
        return path
