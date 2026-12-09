"""Daily texts from Claude: general horoscope (11:00 image posts) and the 14:00 Reel, whose topic rotates
love -> money & abundance -> health (see topics.py)."""
import json
import re
from datetime import date

import anthropic

from . import config
from .signs import PAGES, SIGNS, SIGN_KEYS, tr_date, tr_upper
from .topics import TOPICS

STYLE = """Sen @dailyhoroscopeturkey Instagram hesabının astroloğu ve metin yazarısın. Her gün 12 burç için \
Türkçe günlük yorumlar yazıyorsun.

ÜSLUP
- Doğal, akıcı, sıcak ve samimi Türkçe; okura "sen" diye hitap et. Çeviri kokan cümleler kurma.
- Somut ve günlük hayata dokunan ifadeler kullan.
- Pozitif ama gerçekçi: uyarılar nazik ve yapıcı olsun. Korkutma, kesin kehanet verme.
- Sağlık, hukuk, yatırım konularında kesin tavsiye verme; kumar/şans oyunu önerme.
- Her burcun metni farklı bir girişle başlasın; 12 metin birbirinin kopyası gibi durmasın. Klişeleri tekrar etme \
("yıldızlar senin için parlıyor" vb.).
- Verilen gerçek gökyüzü verisine (Ay'ın burcu, evresi, retro gezegenler, gezegen konumları) yer yer ve doğru şekilde \
atıf yap; uydurma gezegen olayı yazma.
- Emoji, hashtag, tırnak işareti ve burç adını metnin içinde KULLANMA (görsele ayrıca yazılıyor).
"""

GENERAL_SYSTEM = STYLE + """
GÖREV: Günün GENEL burç yorumları (iş, arkadaşlar, aile, para, enerji, iletişim, kendine zaman ayırma).

UZUNLUKLAR (önemli, metinler görselin içine sığmalı)
- general: her burç için 150-210 karakter, 2 cümle. Günün genel enerjisi + küçük bir öneri.
- theme: günün genel teması, en fazla 60 karakter (ör. "Sezgilerin yön gösterdiği bir gün").
- posts_hashtags: 14-18 hashtag (Türkçe ağırlıklı + birkaç İngilizce), küçük harf, boşluksuz. Mutlaka \
#dailyhoroscopeturkey #burçyorumları #günlükburç ekle.

YANIT: SADECE aşağıdaki yapıda geçerli bir JSON nesnesi döndür, markdown kod bloğu kullanma. Burç anahtarları: \
koc, boga, ikizler, yengec, aslan, basak, terazi, akrep, yay, oglak, kova, balik.
{"theme": "...", "general": {"koc": "...", ...}, "posts_hashtags": ["#..."]}
"""

REEL_SYSTEM = STYLE + """
GÖREV: Instagram Reels için günün {prompt}

UZUNLUKLAR (önemli, metinler videonun içine sığmalı)
- signs: her burç için 140-200 karakter, 2 cümle.
- short: her burç için en fazla 55 karakter, tek cümlelik özet (caption için).
- reel_hook: reels'in açılış cümlesi, en fazla 45 karakter, merak uyandıran (ör. "{hook_example}").
- reel_hashtags: 14-18 hashtag ({tag_theme}), küçük harf, boşluksuz. Mutlaka #dailyhoroscopeturkey #burçyorumları \
#günlükburç {must_tag} ekle.

YANIT: SADECE aşağıdaki yapıda geçerli bir JSON nesnesi döndür, markdown kod bloğu kullanma. Burç anahtarları: \
koc, boga, ikizler, yengec, aslan, basak, terazi, akrep, yay, oglak, kova, balik.
{{"reel_hook": "...", "signs": {{"koc": "...", ...}}, "short": {{"koc": "...", ...}}, "reel_hashtags": ["#..."]}}
"""


def _ask(system: str, user: str, validate) -> dict:
    client = anthropic.Anthropic(api_key=config.env("ANTHROPIC_API_KEY"))
    last_err = None
    for _ in range(3):
        msg = client.messages.create(
            model=config.CLAUDE_MODEL,
            max_tokens=20000,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        text = "".join(b.text for b in msg.content if b.type == "text").strip()
        start, end = text.find("{"), text.rfind("}")
        try:
            if start < 0 or end < start:
                raise ValueError(f"no JSON object in reply (stop_reason={msg.stop_reason}): {text[:120]!r}")
            data = json.loads(text[start:end + 1])
            validate(data)
            return data
        except (ValueError, KeyError) as e:
            last_err = e
            print(f"Claude response rejected ({e}), retrying")
    raise RuntimeError(f"Claude did not return valid content: {last_err}")


def _sky_lines(day: date, sky: dict) -> str:
    return (f"Tarih: {tr_date(day)}\n"
            f"Gerçek gökyüzü (öğlen, tropikal zodyak): {sky['summary']}\n"
            f"Detay: {json.dumps(sky['planets'], ensure_ascii=False)}\n\n")


def _need(data: dict, keys: tuple, sign_sections: tuple) -> None:
    for k in keys:
        if not data.get(k):
            raise ValueError(f"missing '{k}'")
    for section in sign_sections:
        missing = [s for s in SIGN_KEYS if not str(data[section].get(s, "")).strip()]
        if missing:
            raise ValueError(f"{section} missing signs {missing}")


def generate(day: date, sky: dict, recent: list[dict]) -> dict:
    """General horoscope for the 11:00 posts. recent: content dicts of the last days (to avoid repetition)."""
    prev = [{"theme": c.get("theme"), "koc": c["general"].get("koc"), "akrep": c["general"].get("akrep")}
            for c in recent[:3] if c and c.get("general")]
    user = (_sky_lines(day, sky)
            + f"Son günlerden örnekler (bunları ve benzer cümleleri TEKRAR ETME): {json.dumps(prev, ensure_ascii=False)}\n\n"
            "Bugünün 12 burç genel yorumlarını yaz.")
    return _ask(GENERAL_SYSTEM, user, lambda d: _need(d, ("theme", "general", "posts_hashtags"), ("general",)))


def generate_reel(day: date, sky: dict, topic: str, recent: list[dict]) -> dict:
    """Texts of the 14:00 Reel for one topic. recent: earlier reel contents of the same topic."""
    t = TOPICS[topic]
    prev = [{"hook": r.get("reel_hook"), "koc": r["signs"].get("koc"), "akrep": r["signs"].get("akrep")}
            for r in recent[:2] if r and r.get("signs")]
    user = (_sky_lines(day, sky)
            + f"Önceki aynı konulu yorumlardan örnekler (bunları ve benzer cümleleri TEKRAR ETME): "
              f"{json.dumps(prev, ensure_ascii=False)}\n\n"
            f"Bugünün 12 burç için {t['name'].lower()} yorumlarını yaz.")
    system = REEL_SYSTEM.format(prompt=t["prompt"], hook_example=t["hook_example"], tag_theme=t["tag_theme"],
                                must_tag=t["must_tag"])
    data = _ask(system, user, lambda d: _need(d, ("reel_hook", "signs", "short", "reel_hashtags"), ("signs", "short")))
    data["topic"] = topic
    return data


def sample_reel(content: dict) -> dict:
    """Reel content from data/sample_content.json (love texts), for local previews."""
    return {"topic": "love", "reel_hook": content["reel_hook"], "signs": content["love"],
            "short": content["love_short"], "reel_hashtags": content["reel_hashtags"]}


def _tags(tags: list[str]) -> str:
    out = []
    for t in tags:
        t = "#" + re.sub(r"[\s#]+", "", str(t)).lower()
        if len(t) > 1 and t not in out:
            out.append(t)
    return " ".join(out[:25])


def posts_caption(content: dict, day: date, page: int) -> str:
    lines = [f"✨ {tr_date(day)} | Günlük Burç Yorumları ({page}/2)", "", f"🌙 {content['theme']}", ""]
    for key, name, _g, emoji, _d in PAGES[page]:
        lines += [f"{emoji} {tr_upper(name)}", content["general"][key], ""]
    other = "Terazi, Akrep, Yay, Oğlak, Kova ve Balık" if page == 1 else "Koç, Boğa, İkizler, Yengeç, Aslan ve Başak"
    lines += [f"👉 {other} yorumları diğer gönderide.",
              "💬 Bugün sana en çok hangi cümle dokundu? Yorumlara burcunu yaz!",
              "🔔 Her gün 11:00'de günlük, 14:00'te aşk, para ve sağlık yorumları için takipte kal.", ".", "."]
    return _fit("\n".join(lines), _tags(content["posts_hashtags"]))


def reel_caption(reel: dict, day: date) -> str:
    t = TOPICS[reel["topic"]]
    lines = [t["caption_title"].format(date=tr_date(day)), "", reel["reel_hook"], ""]
    for key, name, _g, emoji, _d in SIGNS:
        lines.append(f"{emoji} {name}: {reel['short'][key]}")
    lines += ["", t["caption_ask"],
              "📌 Kaydet, akşam tekrar bak. 🔔 Takipte kal.", ".", "."]
    return _fit("\n".join(lines), _tags(reel["reel_hashtags"]))


def _fit(body: str, tags: str, limit: int = 2150) -> str:
    """Instagram captions are limited to 2200 characters: drop hashtags first, then trim."""
    while tags and len(body) + 1 + len(tags) > limit:
        tags = tags.rsplit(" ", 1)[0] if " " in tags else ""
    return (body + "\n" + tags)[:limit] if tags else body[:limit]
