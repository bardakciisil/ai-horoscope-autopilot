"""Central settings. Secrets come from environment variables (Cloud Run injects them from Secret Manager)."""
import os
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent

ACCOUNT = "dailyhoroscopeturkey"

PROJECT_ID = os.environ.get("GCP_PROJECT", "")
REGION = os.environ.get("GCP_REGION", "us-central1")
BUCKET = os.environ.get("GCS_BUCKET", "")
RUNNER_SA = f"horoscope-runner@{PROJECT_ID}.iam.gserviceaccount.com"
TZ = ZoneInfo("Europe/Istanbul")

# Publishing times (Istanbul). The jobs start a few minutes earlier, prepare everything, then wait.
POSTS_TIME = os.environ.get("POSTS_TIME", "11:00")
REEL_TIME = os.environ.get("REEL_TIME", "14:00")

CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")

# Post background art: Gemini 3.1 Flash-Lite Image ("Nano Banana"), only served from the global endpoint.
# Falls back to the code-drawn starfield if it fails. Text is always drawn by code.
USE_AI_IMAGES = os.environ.get("USE_AI_IMAGES", "1") == "1"
IMAGE_MODEL = os.environ.get("IMAGE_MODEL", "gemini-3.1-flash-lite-image")
IMAGE_LOCATION = os.environ.get("IMAGE_LOCATION", "global")
POST_BACKGROUNDS_FILE = ROOT / "data" / "post_backgrounds.yaml"

# Reel background: Veo clip (with ambient sound), falls back to a generated starfield if Veo fails.
USE_VEO = os.environ.get("USE_VEO", "1") == "1"
VEO_MODEL = os.environ.get("VEO_MODEL", "veo-3.1-lite-generate-001")
VEO_RESOLUTION = os.environ.get("VEO_RESOLUTION", "1080p")
VEO_DURATION = int(os.environ.get("VEO_DURATION", "8"))

# Reel timing (seconds)
REEL_INTRO_S = float(os.environ.get("REEL_INTRO_S", "3"))
REEL_SIGN_S = float(os.environ.get("REEL_SIGN_S", "5.5"))
REEL_OUTRO_S = float(os.environ.get("REEL_OUTRO_S", "3.5"))

GRAPH_VERSION = os.environ.get("GRAPH_VERSION", "v23.0")

FONTS = ROOT / "assets" / "fonts"
MUSIC_DIR = ROOT / "assets" / "music"
BACKGROUNDS_FILE = ROOT / "data" / "reel_backgrounds.yaml"
SAMPLE_CONTENT = ROOT / "data" / "sample_content.json"
OUTPUT = Path(os.environ.get("OUTPUT_DIR", "/tmp/horoscope" if os.name != "nt" else str(ROOT / "output")))

# Firestore collections (the database is shared with other projects, so names are prefixed)
RUNS = "horoscope_runs"
META = "horoscope_meta"

# Secret Manager name of the Instagram token (refreshed tokens are written back here)
SECRET_IG_TOKEN = "HORO_IG_ACCESS_TOKEN"


def env(name: str, required: bool = True) -> str:
    value = os.environ.get(name, "").strip()
    if required and not value:
        raise RuntimeError(f"Missing environment variable: {name}")
    return value
