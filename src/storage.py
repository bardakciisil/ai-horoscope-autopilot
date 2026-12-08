"""Cloud Storage: upload/download media and make short-lived signed HTTPS URLs that Instagram can fetch."""
from datetime import timedelta
from pathlib import Path

import google.auth
import google.auth.transport.requests
import requests
from google.cloud import storage

from . import config

_client = None


def client() -> storage.Client:
    global _client
    if _client is None:
        _client = storage.Client(project=config.PROJECT_ID)
    return _client


def _split(gs_uri: str) -> tuple[str, str]:
    bucket, blob = gs_uri.removeprefix("gs://").split("/", 1)
    return bucket, blob


def upload(local: Path, blob_name: str, content_type: str) -> str:
    blob = client().bucket(config.BUCKET).blob(blob_name)
    blob.upload_from_filename(str(local), content_type=content_type)
    return f"gs://{config.BUCKET}/{blob_name}"


def download(gs_uri: str, local: Path) -> Path:
    bucket, name = _split(gs_uri)
    local.parent.mkdir(parents=True, exist_ok=True)
    client().bucket(bucket).blob(name).download_to_filename(str(local))
    return local


def signed_url(gs_uri: str, hours: int = 6) -> str:
    bucket_name, blob_name = _split(gs_uri)
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(google.auth.transport.requests.Request())
    blob = storage.Client(project=config.PROJECT_ID, credentials=creds).bucket(bucket_name).blob(blob_name)
    # Cloud Run credentials have no private key, so sign through the IAM signBlob API.
    sa_email = getattr(creds, "service_account_email", None)
    if not sa_email or sa_email == "default":
        sa_email = config.RUNNER_SA
    url = blob.generate_signed_url(
        version="v4", expiration=timedelta(hours=hours), method="GET",
        service_account_email=sa_email, access_token=creds.token,
    )
    r = requests.head(url, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"Signed URL not reachable (HTTP {r.status_code})")
    return url
