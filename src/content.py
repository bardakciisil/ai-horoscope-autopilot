"""Daily texts from Claude: general horoscope (11:00 image posts) and love horoscope (14:00 Reel) for all 12 signs."""
import json
import re
from datetime import date

import anthropic

from . import config
from .signs import PAGES, SIGNS, SIGN_KEYS, tr_date, tr_upper

SYSTEM = """Sen @dailyhoroscopeturkey Instagram hesabının astroloğu ve metin yazarısın. Her gün 12 burç için \
Türkçe günlük yorumlar yazıyorsun.

ÜSLUP
- Doğal, akıcı, sıcak ve samimi Türkçe; okura "sen" diye hitap et. Çeviri kokan cümleler kurma.
- Somut ve günlük hayata dokunan ifadeler kullan (iş, arkadaşlar, aile, para, enerji, iletişim, kendine zaman ayırma).
- Pozitif ama gerçekçi: uyarılar nazik ve yapıcı olsun. Korkutma, kesin kehanet verme.
- Sağlık, hukuk, yatırım konularında kesin tavsiye verme; kumar/şans oyunu önerme.
- Her burcun metni farklı bir girişle başlasın; 12 metin birbirinin kopyası gibi durmasın. Klişeleri tekrar etme \
("yıldızlar senin için parlıyor" vb.).
- Verilen gerçek gökyüzü verisine (Ay'ın burcu, evresi, retro gezegenler, Venüs/Mars konumu) yer yer ve doğru şekilde \
atıf yap; uydurma gezegen olayı yazma. Aşk yorumlarında özellikle Venüs ve Ay'dan yararlan.
- Emoji, hashtag, tırnak işareti ve burç adını metnin içinde KULLANMA (görsele ayrıca yazılıyor).

UZUNLUKLAR (önemli, metinler görselin içine sığmalı)
- general: her burç için 150-210 karakter, 2 cümle. Günün genel enerjisi + küçük bir öneri.
- love: her burç için 140-200 karakter, 2 cümle. İlişkisi olanlar ve bekarlar için aşk/duygusal yorum.
- love_short: her burç için en fazla 55 karakter, tek cümlelik aşk özeti (caption için).
- theme: günün genel teması, en fazla 60 karakter (ör. "Sezgilerin yön gösterdiği bir gün").
- reel_hook: aşk reels'inin açılış cümlesi, en fazla 45 karakter, merak uyandıran (ör. "Bugün kalbin kime çalışıyor?").
- posts_hashtags: 14-18 hashtag (Türkçe ağırlıklı + birkaç İngilizce), reel_hashtags: 14-18 hashtag (aşk temalı). \
Küçük harf, boşluksuz. Mutlaka #dailyhoroscopeturkey #burçyorumları #günlükburç ekle; reel için #aşkyorumu da ekle.

YANIT: SADECE aşağıdaki yapıda geçerli bir JSON nesnesi döndür, markdown kod bloğu kullanma. Burç anahtarları: \
koc, boga, ikizler, yengec, aslan, basak, terazi, akrep, yay, oglak, kova, balik.
{"theme": "...", "reel_hook": "...", "general": {"koc": "...", ...}, "love": {"koc": "...", ...}, \
"love_short": {"koc": "...", ...}, "posts_hashtags": ["#..."], "reel_hashtags": ["#..."]}
"""


def generate(day: date, sky: dict, recent: list[dict]) -> dict:
    """recent: content dicts of the last days (to avoid repetition)."""
    prev = []
    for c in recent[:3]:
        if c and c.get("general"):
            prev.append({"theme": c.get("theme"), "koc_genel": c["general"].get("koc"), "akrep_ask": c.get("love", {}).get("akrep")})
    user = (
        f"Tarih: {tr_date(day)}\n"
        f"Gerçek gökyüzü (öğlen, tropikal zodyak): {sky['summary']}\n"
        f"Detay: {json.dumps(sky['planets'], ensure_ascii=False)}\n\n"
        f"Son günlerden örnekler (bunları ve benzer cümleleri TEKRAR ETME): {json.dumps(prev, ensure_ascii=False)}\n\n"
        "Bugünün 12 burç yorumlarını yaz."
    )
    client = anthropic.Anthropic(api_key=config.env("ANTHROPIC_API_KEY"))
    last_err = None
    for _ in range(2):
        msg = client.messages.create(
            model=config.CLAUDE_MODEL,
            max_tokens=20000,
            system=SYSTEM,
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
            print(f"Claude response rejected ({e}), retrying once")
    raise RuntimeError(f"Claude did not return valid content: {last_err}")


def validate(data: dict) -> None:
    for k in ("theme", "reel_hook", "general", "love", "love_short", "posts_hashtags", "reel_hashtags"):
        if not data.get(k):
            raise ValueError(f"missing '{k}'")
    for section in ("general", "love", "love_short"):
        missing = [s for s in SIGN_KEYS if not str(data[section].get(s, "")).strip()]
        if missing:
            raise ValueError(f"{section} missing signs {missing}")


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
              "🔔 Her gün 11:00'de günlük, 14:00'te aşk yorumları için takipte kal.", ".", "."]
    return _fit("\n".join(lines), _tags(content["posts_hashtags"]))


def reel_caption(content: dict, day: date) -> str:
    lines = [f"💘 {tr_date(day)} | Günlük Aşk Yorumları", "", content["reel_hook"], ""]
    for key, name, _g, emoji, _d in SIGNS:
        lines.append(f"{emoji} {name}: {content['love_short'][key]}")
    lines += ["", "💬 Burcunu ve sevdiğinin burcunu yorumlara yaz, uyumunuza bakalım!",
              "📌 Kaydet, akşam tekrar bak. 🔔 Takipte kal.", ".", "."]
    return _fit("\n".join(lines), _tags(content["reel_hashtags"]))


def _fit(body: str, tags: str, limit: int = 2150) -> str:
    """Instagram captions are limited to 2200 characters: drop hashtags first, then trim."""
    while tags and len(body) + 1 + len(tags) > limit:
        tags = tags.rsplit(" ", 1)[0] if " " in tags else ""
    return (body + "\n" + tags)[:limit] if tags else body[:limit]
