"""Builds the love-horoscope Reel with ffmpeg: looping background (Veo clip or drifting starfield) + timed text slides."""
import random
import subprocess
from pathlib import Path

from . import config

FPS = 30
FADE = 0.45


def _run(cmd: list[str]) -> None:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {res.stderr[-1500:]}")


def has_audio(path: Path) -> bool:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True,
    )
    return bool(res.stdout.strip())


def duration(path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True,
    )
    return float(res.stdout.strip() or 0)


def pingpong(clip: Path, out: Path) -> Path:
    """clip + reversed clip, so it loops without a visible jump."""
    fc = ("[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1,split[a][b];"
          "[b]reverse[r];[a][r]concat=n=2:v=1:a=0[v]")
    maps = ["-map", "[v]"]
    if has_audio(clip):
        fc += ";[0:a]aresample=48000,asplit[x][y];[y]areverse[ry];[x][ry]concat=n=2:v=0:a=1[aud]"
        maps += ["-map", "[aud]"]
    _run(["ffmpeg", "-y", "-i", str(clip), "-filter_complex", fc, *maps,
          "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-c:a", "aac", "-b:a", "192k", str(out)])
    return out


def music_track() -> Path | None:
    files = [p for p in config.MUSIC_DIR.glob("*") if p.suffix.lower() in (".mp3", ".m4a", ".wav", ".aac")]
    return random.choice(files) if files else None


def compose(slides: list[tuple[Path, float, float]], total: float, out: Path,
            bg_video: Path | None = None, bg_image: Path | None = None) -> Path:
    """slides: (transparent png, start second, duration)."""
    T = f"{total:.2f}"
    args: list[str] = []
    if bg_video:
        args += ["-stream_loop", "-1", "-i", str(bg_video)]
        chain = f"[0:v]trim=duration={T},setpts=PTS-STARTPTS,fps={FPS},format=yuv420p[bg0]"
    else:
        args += ["-loop", "1", "-framerate", str(FPS), "-t", T, "-i", str(bg_image)]
        chain = (f"[0:v]crop=1080:1920:x='(iw-1080)/2*(1+0.9*sin(2*PI*t/{total * 1.3:.1f}))':"
                 f"y='(ih-1920)*t/{T}',fps={FPS},format=yuv420p[bg0]")

    music = music_track()
    if music:
        args += ["-stream_loop", "-1", "-i", str(music)]
        audio_in = "1:a"
    elif bg_video and has_audio(bg_video):
        audio_in = "0:a"
    else:
        args += ["-f", "lavfi", "-t", T, "-i", "anullsrc=r=48000:cl=stereo"]
        audio_in = "1:a"
    first_slide = 2 if audio_in == "1:a" else 1

    parts = [chain]
    cur = "bg0"
    for i, (png, start, dur) in enumerate(slides):
        idx = first_slide + i
        args += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.2f}", "-i", str(png)]
        parts.append(
            f"[{idx}:v]format=rgba,fade=t=in:st=0:d={FADE}:alpha=1,fade=t=out:st={dur - FADE:.2f}:d={FADE}:alpha=1,"
            f"setpts=PTS-STARTPTS+{start:.2f}/TB[s{i}]"
        )
        parts.append(f"[{cur}][s{i}]overlay=eof_action=pass:format=auto[o{i}]")
        cur = f"o{i}"
    parts.append(f"[{cur}]format=yuv420p[v]")
    parts.append(f"[{audio_in}]atrim=0:{T},asetpts=PTS-STARTPTS,aresample=48000,"
                 f"afade=t=in:d=0.8,afade=t=out:st={total - 2:.2f}:d=2[a]")

    out.parent.mkdir(parents=True, exist_ok=True)
    _run(["ffmpeg", "-y", *args, "-filter_complex", ";".join(parts), "-map", "[v]", "-map", "[a]", "-t", T,
          "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-profile:v", "high",
          "-maxrate", "12M", "-bufsize", "24M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
          "-movflags", "+faststart", str(out)])
    return out
