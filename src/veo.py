"""Reel background: an 8-second dreamy cosmic clip with ambient sound from Veo 3.1 Lite (Vertex AI)."""
import random
import time

import yaml
from google import genai
from google.genai import types

from . import config


class VideoBlocked(Exception):
    """Veo refused the prompt (safety filter)."""


class VideoTransient(Exception):
    """Temporary Veo/Vertex problem; retry later."""


STYLE = (
    "Vertical 9:16 cinematic background video, no text, no letters, no logos, no people, no faces. "
    "Slow, smooth, hypnotic motion with a gentle slow camera drift; the composition stays calm and fairly dark in the "
    "middle so white text can be laid over it. Dreamy, romantic, magical astrology mood, deep violet, midnight blue, "
    "rose pink and soft gold palette, sparkling stars, soft bokeh. "
    "Sound: soft dreamy ambient music pad with gentle shimmering chimes and a warm, romantic, slow feeling; "
    "no vocals, no speech, no sudden sounds."
)


def pick_scene(exclude: str | None = None) -> str:
    scenes = yaml.safe_load(config.BACKGROUNDS_FILE.read_text(encoding="utf-8"))["scenes"]
    options = [s for s in scenes if s != exclude] or scenes
    return random.choice(options)


def generate(scene: str, day: str, attempt: int) -> str:
    client = genai.Client(vertexai=True, project=config.PROJECT_ID, location=config.REGION)
    op = client.models.generate_videos(
        model=config.VEO_MODEL,
        prompt=f"{scene}. {STYLE}",
        config=types.GenerateVideosConfig(
            aspect_ratio="9:16",
            resolution=config.VEO_RESOLUTION,
            duration_seconds=config.VEO_DURATION,
            number_of_videos=1,
            generate_audio=True,
            output_gcs_uri=f"gs://{config.BUCKET}/reel/{day}/bg{attempt}/",
        ),
    )
    deadline = time.time() + 15 * 60
    while not op.done:
        if time.time() > deadline:
            raise VideoTransient("Veo did not finish within 15 minutes")
        time.sleep(15)
        op = client.operations.get(op)
    if op.error:
        if op.error.get("code") in (8, 9, 13, 14):
            raise VideoTransient(f"Veo temporary error: {op.error}")
        raise RuntimeError(f"Veo error: {op.error}")
    resp = op.response
    videos = (resp.generated_videos if resp else None) or []
    if not videos:
        reasons = getattr(resp, "rai_media_filtered_reasons", None) if resp else None
        raise VideoBlocked(f"Veo returned no video (filtered: {reasons})")
    return videos[0].video.uri
