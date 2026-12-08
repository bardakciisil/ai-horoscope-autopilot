"""Background art from Gemini 3.1 Flash-Lite Image ("Nano Banana") on Vertex AI.

Only the artwork comes from the model; every letter is drawn by render.py, so Turkish text is always correct.
"""
import io
import os
import random

import yaml
from google import genai
from google.genai import types
from PIL import Image

from . import config


class ImageFailed(Exception):
    pass


STYLE = (
    "Absolutely no text, no letters, no numbers, no words, no zodiac glyphs, no logos, no watermark, no people. "
    "Rich, elegant mystical astrology illustration for a premium Instagram horoscope page: deep midnight blue and "
    "violet palette with soft gold accents, glowing stars, delicate golden line details, painterly nebula texture. "
    "Keep the central area calm, dark and low-contrast because text panels will be placed over it; put the most "
    "detailed elements near the top and the edges."
)


def _client() -> genai.Client:
    token = os.environ.get("GCP_ACCESS_TOKEN")  # local preview only; Cloud Run uses its service account
    creds = None
    if token:
        from google.oauth2.credentials import Credentials
        creds = Credentials(token)
    return genai.Client(vertexai=True, project=config.PROJECT_ID, location=config.IMAGE_LOCATION, credentials=creds)


def generate(prompt: str, aspect: str) -> Image.Image:
    client = _client()  # keep a reference: the SDK closes a client once it is garbage-collected
    resp = client.models.generate_content(
        model=config.IMAGE_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_modalities=["IMAGE"],
            image_config=types.ImageConfig(aspect_ratio=aspect),
        ),
    )
    for cand in resp.candidates or []:
        for part in (cand.content.parts if cand.content else None) or []:
            if part.inline_data and part.inline_data.data:
                return Image.open(io.BytesIO(part.inline_data.data)).convert("RGB")
    reason = resp.candidates[0].finish_reason if resp.candidates else getattr(resp, "prompt_feedback", None)
    raise ImageFailed(f"no image returned ({reason})")


def _scenes() -> list[str]:
    return yaml.safe_load(config.POST_BACKGROUNDS_FILE.read_text(encoding="utf-8"))["scenes"]


def post_background(day: str, page: int, sky: dict) -> Image.Image:
    rnd = random.Random(f"{day}-{page}")
    scene = rnd.choice(_scenes())
    prompt = (f"{scene}. The moon is a {sky['moon_phase']} today. {STYLE} "
              "Vertical 4:5 composition.")
    return generate(prompt, "4:5")


def reel_background(day: str, sky: dict) -> Image.Image:
    scene = random.Random(f"{day}-reel").choice(_scenes())
    prompt = (f"{scene}, with a romantic touch: soft rose-pink glow and a few tiny floating hearts made of light. "
              f"{STYLE} Vertical 9:16 composition.")
    return generate(prompt, "9:16")
