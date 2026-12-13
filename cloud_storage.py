import os
from datetime import datetime, timezone
from pathlib import Path
import boto3
from botocore.config import Config


def get_r2_client():
    endpoint = os.environ.get("R2_ENDPOINT_URL", "").strip()
    key_id = os.environ.get("R2_ACCESS_KEY_ID", "").strip()
    secret = os.environ.get("R2_SECRET_ACCESS_KEY", "").strip()
    if not (endpoint and key_id and secret):
        return None
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=key_id,
        aws_secret_access_key=secret,
        config=Config(signature_version="s3v4"),
        region_name="auto",
    )


def upload_clip_and_delete_local(local_path: Path, session_id: str) -> str | None:
    """Uploads an .mp4 to Backblaze B2, deletes local copy immediately, and returns a 1-hour URL."""
    client = get_r2_client()
    bucket = os.environ.get("R2_BUCKET_NAME", "clipforge-temp").strip()
    if not client or not local_path.exists():
        return None

    object_key = f"sessions/{session_id}/{local_path.name}"
    client.upload_file(
        str(local_path),
        bucket,
        object_key,
        ExtraArgs={"ContentType": "video/mp4"},
    )
    local_path.unlink(missing_ok=True)

    return client.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": bucket,
            "Key": object_key,
            "ResponseContentDisposition": f'attachment; filename="{local_path.name}"',
        },
        ExpiresIn=3600,
    )


def purge_expired_cloud_clips(max_age_seconds: int = 3600) -> int:
    """Deletes any object in the Backblaze B2 bucket older than 1 hour."""
    client = get_r2_client()
    bucket = os.environ.get("R2_BUCKET_NAME", "clipforge-temp").strip()
    if not client:
        return 0

    now = datetime.now(timezone.utc)
    deleted = 0
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix="sessions/"):
        for obj in page.get("Contents", []):
            age = (now - obj["LastModified"]).total_seconds()
            if age > max_age_seconds:
                client.delete_object(Bucket=bucket, Key=obj["Key"])
                deleted += 1
    return deleted
