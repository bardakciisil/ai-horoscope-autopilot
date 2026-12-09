"""The 14:00 Reel rotates its topic every day: love -> money & abundance -> health -> love -> ...

2026-12-08 was the first love day, so 2026-12-09 is money, 2026-12-10 health, 2026-12-11 love again.
"""
from datetime import date

ROTATION = ("love", "money", "health")
ROTATION_START = date(2026, 12, 8)  # a "love" day

TOPICS = {
    "love": {
        "title": "AŞK YORUMLARI",          # Reel intro card
        "label": "AŞK YORUMU",             # small label on every sign card
        "name": "Aşk",                     # in Telegram messages
        "caption_title": "💘 {date} | Günlük Aşk Yorumları",
        "caption_ask": "💬 Burcunu ve sevdiğinin burcunu yorumlara yaz, uyumunuza bakalım!",
        "outro": ("Burcunu ve sevdiğinin", "burcunu yorumlara yaz!"),
        "planet": "Venüs",                 # shown on the intro card next to the Moon
        "icon": "heart",
        "color": (255, 150, 195),
        "prompt": "AŞK ve ilişkiler: ilişkisi olanlar ve bekarlar için duygusal yorum. Özellikle Venüs ve Ay'dan yararlan.",
        "hook_example": "Bugün kalbin kime çalışıyor?",
        "must_tag": "#aşkyorumu",
        "tag_theme": "aşk temalı",
    },
    "money": {
        "title": "PARA VE ZENGİNLİK",
        "label": "PARA VE ZENGİNLİK",
        "name": "Para ve Zenginlik",
        "caption_title": "💰 {date} | Günlük Para ve Zenginlik Yorumları",
        "caption_ask": "💬 Bolluk enerjisini çağırmak için burcunu yorumlara yaz!",
        "outro": ("Bolluk enerjisi için", "burcunu yorumlara yaz!"),
        "planet": "Jüpiter",
        "icon": "coin",
        "color": (240, 205, 110),
        "prompt": "PARA, kariyer, kazanç ve bolluk: iş fırsatları, harcamalar, birikim, maddi motivasyon. Özellikle Jüpiter, "
                  "Venüs ve Ay'dan yararlan. Yatırım, borsa, kripto veya kumar tavsiyesi verme, kesin kazanç vaat etme.",
        "hook_example": "Bugün bereket hangi burca gülüyor?",
        "must_tag": "#parayorumu",
        "tag_theme": "para, bolluk ve bereket temalı",
    },
    "health": {
        "title": "SAĞLIK YORUMLARI",
        "label": "SAĞLIK YORUMU",
        "name": "Sağlık",
        "caption_title": "🌿 {date} | Günlük Sağlık Yorumları",
        "caption_ask": "💬 Bugün kendin için ne yapacaksın? Burcunu yorumlara yaz!",
        "outro": ("Kendine iyi bak,", "burcunu yorumlara yaz!"),
        "planet": "Mars",
        "icon": "leaf",
        "color": (140, 225, 170),
        "prompt": "SAĞLIK ve iyi oluş: enerji seviyesi, uyku, stres, hareket, beslenme dengesi, dinlenme ve kendine bakım. "
                  "Özellikle Mars ve Ay'dan yararlan. Tıbbi teşhis, hastalık adı, ilaç veya tedavi önerme; "
                  "yalnızca genel ve nazik iyi oluş önerileri ver.",
        "hook_example": "Bugün bedenin sana ne söylüyor?",
        "must_tag": "#sağlıkyorumu",
        "tag_theme": "sağlık, iyi oluş ve enerji temalı",
    },
}


def reel_topic(d: date) -> str:
    return ROTATION[(d - ROTATION_START).days % len(ROTATION)]
