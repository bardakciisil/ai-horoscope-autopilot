"""Daily pipeline for @dailyhoroscopeturkey. Idempotent and resumable: every step is saved to Firestore for today.

Usage:
  python -m src.main posts              # 11:00 job: 2 image posts with the general horoscope (6 + 6 signs)
  python -m src.main reel               # 14:00 job: Reel for all 12 signs; topic rotates love -> money -> health
  add --dry-run    to prepare everything (Claude, images/video, upload) but not publish
  add --no-wait    to publish right away instead of waiting for the scheduled minute
  python -m src.main preview [--sample] [--bg-clip FILE] [--topic love|money|health]
                                        # local test without Google Cloud: renders into output/preview/
"""
import argparse
import json
import sys
import time
import traceback
from datetime import date, datetime
from pathlib import Path

from . import astro, config, notify, render
from . import content as texts
from .signs import SIGNS
from .topics import TOPICS, reel_topic


def wait_until(hhmm: str) -> None:
    h, m = map(int, hhmm.split(":"))
    now = datetime.now(config.TZ)
    target = now.replace(hour=h, minute=m, second=0, microsecond=0)
    secs = (target - now).total_seconds()
    if 0 < secs < 3 * 3600:
        print(f"Waiting {secs:.0f} s until {hhmm} to publish")
        time.sleep(secs)


def ensure_content(day: str, d: date, doc: dict) -> tuple[dict, dict]:
    from . import state
    sky = astro.sky(d)
    if doc.get("content"):
        return doc["content"], sky
    recent = [r.get("content") for r in state.recent_runs(5) if r.get("content") and r.get("date") != day]
    c = texts.generate(d, sky, recent)
    state.save_run(day, date=day, content=c, sky=sky["summary"])
    doc["content"] = c
    print(f"Content ready: {c['theme']}")
    return c, sky


def ensure_reel_content(day: str, d: date, doc: dict, sky: dict, topic: str) -> dict:
    from . import state
    rc = doc.get("reel_content")
    if rc and rc.get("topic") == topic:
        return rc
    recent = [r["reel_content"] for r in state.recent_runs(10)
              if r.get("date") != day and (r.get("reel_content") or {}).get("topic") == topic]
    rc = texts.generate_reel(d, sky, topic, recent)
    state.save_run(day, reel_content=rc, reel_topic=topic)
    doc["reel_content"] = rc
    print(f"Reel content ready ({topic}): {rc['reel_hook']}")
    return rc


def ai_art(kind: str, day: str, sky: dict, page: int = 0):
    """Background art from Gemini 3.1 Flash-Lite Image; None (= code-drawn starfield) if disabled or failed."""
    if not config.USE_AI_IMAGES:
        return None
    from . import image_gen
    for attempt in (1, 2):
        try:
            if kind == "post":
                return image_gen.post_background(day, page, sky)
            return image_gen.reel_background(day, sky)
        except Exception as e:  # noqa: BLE001 - never block publishing because of background art
            print(f"AI background ({kind} {page}) attempt {attempt} failed: {e}")
            last = e
            time.sleep(5)
    notify.send(f"⚠️ Nano Banana arka planı üretilemedi ({kind}), yıldızlı arka planla devam ediliyor.\n{str(last)[:300]}")
    return None


def build_reel(d: date, rc: dict, sky: dict, work: Path, bg_video: Path | None, art=None) -> Path:
    from . import video
    work.mkdir(parents=True, exist_ok=True)
    topic = rc["topic"]
    slides, t = [(render.reel_intro(d, rc, sky, work / "intro.png"), 0.0, config.REEL_INTRO_S)], config.REEL_INTRO_S
    for sign in SIGNS:
        slides.append((render.reel_sign(sign, rc["signs"][sign[0]], topic, work / f"{sign[0]}.png"), t, config.REEL_SIGN_S))
        t += config.REEL_SIGN_S
    slides.append((render.reel_outro(topic, work / "outro.png"), t, config.REEL_OUTRO_S))
    t += config.REEL_OUTRO_S
    bg_image = None if bg_video else render.reel_background(d, work / "bg.jpg", art)
    return video.compose(slides, t, work / "reel.mp4", bg_video=bg_video, bg_image=bg_image)


# ------------------------------------------------------------------ 11:00 posts

def run_posts(dry_run: bool, no_wait: bool) -> None:
    from . import instagram, state, storage
    day = state.today()
    d = date.fromisoformat(day)
    doc = state.get_run(day)
    if doc.get("posts_status") == "published":
        print(f"{day}: posts already published, nothing to do.")
        return
    notify.send(f"🔮 Günlük burç gönderileri hazırlanıyor ({day})" + (" — deneme, paylaşılmayacak" if dry_run else ""))
    step = "token"
    try:
        if not dry_run and instagram.refresh_token_if_needed():
            print("Instagram token refreshed.")
        step = "content"
        c, sky = ensure_content(day, d, doc)

        step = "render"
        for page in (1, 2):
            key = f"p{page}_image_uri"
            if not doc.get(key):
                art = ai_art("post", day, sky, page)
                path = render.post_image(d, page, c, sky, config.OUTPUT / day / f"post{page}.jpg", art)
                doc[key] = storage.upload(path, f"posts/{day}/post{page}.jpg", "image/jpeg")
                state.save_run(day, **{key: doc[key]})

        if dry_run:
            links = "\n".join(storage.signed_url(doc[f"p{p}_image_uri"]) for p in (1, 2))
            notify.send(f"🧪 Dry run tamam ({day})\nTema: {c['theme']}\n{links}\n\n{texts.posts_caption(c, d, 1)[:1500]}")
            return

        step = "wait"
        if not no_wait:
            wait_until(config.POSTS_TIME)

        for page in (1, 2):
            if doc.get(f"p{page}_permalink"):
                continue
            step = f"instagram post {page}"
            url = storage.signed_url(doc[f"p{page}_image_uri"])
            cid = instagram.create_image_container(url, texts.posts_caption(c, d, page))
            instagram.wait_until_ready(cid, timeout_s=300, every_s=3)
            media_id, link = instagram.publish(cid)
            doc[f"p{page}_permalink"] = link
            state.save_run(day, **{f"p{page}_media_id": media_id, f"p{page}_permalink": link})
            print(f"Post {page} published: {link}")
        state.save_run(day, posts_status="published")
        notify.send(f"✅ Günlük burç yorumları yayında ({day})\n1/2: {doc['p1_permalink']}\n2/2: {doc['p2_permalink']}")
    except Exception as e:
        traceback.print_exc()
        state.save_run(day, posts_status="failed", posts_error=f"{step}: {e}"[:1000])
        notify.send(f"❌ Burç gönderileri hata verdi ({day})\nAdım: {step}\n{str(e)[:500]}")
        raise


# ------------------------------------------------------------------ 14:00 reel

def _veo_background(day: str, doc: dict, work: Path, topic: str) -> Path | None:
    from . import state, storage, veo, video
    # A clip made for another topic (e.g. before the rotation existed, those were all love) is not reused.
    if doc.get("reel_bg_uri") and doc.get("reel_bg_topic", "love") != topic:
        doc.pop("reel_bg_uri")
    if not doc.get("reel_bg_uri"):
        prev_scene = next((r.get("reel_scene") for r in state.recent_runs(10)
                           if r.get("date") != day and r.get("reel_bg_topic") == topic), None)
        for attempt in (1, 2, 3):
            scene = veo.pick_scene(topic, exclude=prev_scene)
            try:
                uri = veo.generate(scene, topic, day, attempt)
            except veo.VideoBlocked as e:
                print(f"Veo blocked: {e}")
                prev_scene = scene
                continue
            except veo.VideoTransient as e:
                print(f"Veo transient: {e} — retrying in 60 s")
                time.sleep(60)
                continue
            doc["reel_bg_uri"] = uri
            state.save_run(day, reel_bg_uri=uri, reel_scene=scene, reel_bg_topic=topic)
            break
    if not doc.get("reel_bg_uri"):
        return None
    clip = storage.download(doc["reel_bg_uri"], work / "veo.mp4")
    return video.pingpong(clip, work / "bg_loop.mp4")


def run_reel(dry_run: bool, no_wait: bool) -> None:
    from . import instagram, state, storage
    day = state.today()
    d = date.fromisoformat(day)
    doc = state.get_run(day)
    if doc.get("reel_status") == "published":
        print(f"{day}: reel already published, nothing to do.")
        return
    topic = reel_topic(d)
    name = TOPICS[topic]["name"]
    # A video made for another topic (e.g. before the rotation existed) is not published.
    if doc.get("reel_video_uri") and (doc.get("reel_content") or {}).get("topic") != topic:
        doc.pop("reel_video_uri")
    notify.send(f"🎬 {name} yorumları Reels'i hazırlanıyor ({day})" + (" — deneme, paylaşılmayacak" if dry_run else ""))
    step = "token"
    try:
        if not dry_run and instagram.refresh_token_if_needed():
            print("Instagram token refreshed.")
        step = "content"
        sky = astro.sky(d)
        rc = ensure_reel_content(day, d, doc, sky, topic)

        if not doc.get("reel_video_uri"):
            work = config.OUTPUT / day / "reel"
            work.mkdir(parents=True, exist_ok=True)
            bg = None
            if config.USE_VEO:
                step = "veo"
                try:
                    bg = _veo_background(day, doc, work, topic)
                except Exception as e:  # noqa: BLE001 - the Reel still goes out with the starfield background
                    traceback.print_exc()
                    notify.send(f"⚠️ Veo arka planı üretilemedi, yıldızlı arka planla devam ediliyor.\n{str(e)[:300]}")
            art = None if bg else ai_art("reel", day, sky)
            step = "video"
            out = build_reel(d, rc, sky, work, bg, art)
            doc["reel_video_uri"] = storage.upload(out, f"reel/{day}/reel.mp4", "video/mp4")
            state.save_run(day, reel_video_uri=doc["reel_video_uri"], reel_status="video_ready")

        if dry_run:
            notify.send(f"🧪 Reels dry run tamam ({day})\n{storage.signed_url(doc['reel_video_uri'])}\n\n"
                        f"{texts.reel_caption(rc, d)[:1200]}")
            return

        step = "instagram"
        url = storage.signed_url(doc["reel_video_uri"])
        cid = instagram.create_reel_container(url, texts.reel_caption(rc, d))
        state.save_run(day, reel_container=cid, reel_status="processing")
        instagram.wait_until_ready(cid, timeout_s=1200, every_s=15)
        if not no_wait:
            wait_until(config.REEL_TIME)
        media_id, link = instagram.publish(cid)
        state.save_run(day, reel_media_id=media_id, reel_permalink=link, reel_status="published")
        print(f"Reel published: {link}")
        notify.send(f"✅ {name} yorumları Reels'i yayında ({day})\n{link}")
    except Exception as e:
        traceback.print_exc()
        state.save_run(day, reel_status="failed", reel_error=f"{step}: {e}"[:1000])
        notify.send(f"❌ {name} Reels'i hata verdi ({day})\nAdım: {step}\n{str(e)[:500]}")
        raise


# ------------------------------------------------------------------ local preview

def run_preview(sample: bool, bg_clip: str | None, day: str | None, ai_bg: bool = False, topic: str | None = None) -> None:
    from . import video
    d = date.fromisoformat(day) if day else datetime.now(config.TZ).date()
    sky = astro.sky(d)
    c = json.loads(config.SAMPLE_CONTENT.read_text(encoding="utf-8")) if sample else texts.generate(d, sky, [])
    topic = topic or reel_topic(d)
    if sample:
        rc = texts.sample_reel(c)
        rc["topic"] = topic  # sample texts are love texts; only the design follows the topic
    else:
        rc = texts.generate_reel(d, sky, topic, [])
    out = config.ROOT / "output" / "preview" / d.isoformat()
    out.mkdir(parents=True, exist_ok=True)
    (out / "content.json").write_text(json.dumps({**c, "reel_content": rc}, ensure_ascii=False, indent=1), encoding="utf-8")
    if not ai_bg:
        config.USE_AI_IMAGES = False
    for p in (1, 2):
        render.post_image(d, p, c, sky, out / f"post{p}.jpg", ai_art("post", d.isoformat(), sky, p))
        (out / f"post{p}_caption.txt").write_text(texts.posts_caption(c, d, p), encoding="utf-8")
    (out / "reel_caption.txt").write_text(texts.reel_caption(rc, d), encoding="utf-8")
    bg = video.pingpong(Path(bg_clip), out / "bg_loop.mp4") if bg_clip else None
    reel = build_reel(d, rc, sky, out / "reel", bg, None if bg else ai_art("reel", d.isoformat(), sky))
    print(f"Preview written to {out} (reel: {reel}, {video.duration(reel):.1f} s)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("task", choices=["posts", "reel", "preview"])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-wait", action="store_true")
    ap.add_argument("--sample", action="store_true", help="preview: use data/sample_content.json instead of Claude")
    ap.add_argument("--bg-clip", help="preview: a local video file to use as the Reel background")
    ap.add_argument("--date", help="preview: YYYY-MM-DD")
    ap.add_argument("--topic", choices=list(TOPICS), help="preview: Reel topic (default: the date's rotation)")
    ap.add_argument("--ai-bg", action="store_true", help="preview: Nano Banana backgrounds (needs GCP_PROJECT + GCP_ACCESS_TOKEN)")
    a = ap.parse_args()
    try:
        if a.task == "posts":
            run_posts(a.dry_run, a.no_wait)
        elif a.task == "reel":
            run_reel(a.dry_run, a.no_wait)
        else:
            run_preview(a.sample, a.bg_clip, a.date, a.ai_bg, a.topic)
        return 0
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
