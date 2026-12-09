"""Reel background: an 8-second cosmic clip (mood follows the day's topic) with ambient sound from Veo 3.1 Lite (Vertex AI)."""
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


MOODS = {
    "love": ("Dreamy, romantic, magical astrology mood, deep violet, midnight blue, rose pink and soft gold palette, "
             "sparkling stars, soft bokeh.", "warm, romantic, slow feeling"),
    "money": ("Luxurious, abundant, magical astrology mood, deep midnight blue, warm gold and a touch of emerald "
              "palette, sparkling stars, soft golden bokeh.", "warm, uplifting, prosperous, slow feeling"),
    "health": ("Calm, fresh, healing, peaceful astrology mood, deep teal, soft green, aqua and silver palette, "
               "gentle light, soft bokeh.", "calm, relaxing, meditative, slow feeling"),
}


def style(topic: str) -> str:
    look, feel = MOODS[topic]
    return ("Vertical 9:16 cinematic background video, no text, no letters, no logos, no people, no faces. "
            "Slow, smooth, hypnotic motion with a gentle slow camera drift; the composition stays calm and fairly dark "
            f"in the middle so white text can be laid over it. {look} "
            f"Sound: soft dreamy ambient music pad with gentle shimmering chimes and a {feel}; "
            "no vocals, no speech, no sudden sounds.")


def pick_scene(topic: str, exclude: str | None = None) -> str:
    scenes = yaml.safe_load(config.BACKGROUNDS_FILE.read_text(encoding="utf-8"))[topic]
    options = [s for s in scenes if s != exclude] or scenes
    return random.choice(options)


def generate(scene: str, topic: str, day: str, attempt: int) -> str:
    client = genai.Client(vertexai=True, project=config.PROJECT_ID, location=config.REGION)
    op = client.models.generate_videos(
        model=config.VEO_MODEL,
        prompt=f"{scene}. {style(topic)}",
        config=types.GenerateVideosConfig(
            aspect_ratio="9:16",
            resolution=config.VEO_RESOLUTION,
            duration_seconds=config.VEO_DURATION,
            number_of_videos=1,
            generate_audio=True,
            output_gcs_uri=f"gs://{config.BUCKET}/reel/{day}/{topic}-bg{attempt}/",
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
