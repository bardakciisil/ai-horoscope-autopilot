"""The 12 signs (in order: post 1 = first six, post 2 = last six) and Turkish date helpers."""
from datetime import date

SIGNS = [
    # key, name, glyph, emoji, dates
    ("koc", "Koç", "♈", "♈️", "21 Mart – 19 Nisan"),
    ("boga", "Boğa", "♉", "♉️", "20 Nisan – 20 Mayıs"),
    ("ikizler", "İkizler", "♊", "♊️", "21 Mayıs – 20 Haziran"),
    ("yengec", "Yengeç", "♋", "♋️", "21 Haziran – 22 Temmuz"),
    ("aslan", "Aslan", "♌", "♌️", "23 Temmuz – 22 Ağustos"),
    ("basak", "Başak", "♍", "♍️", "23 Ağustos – 22 Eylül"),
    ("terazi", "Terazi", "♎", "♎️", "23 Eylül – 22 Ekim"),
    ("akrep", "Akrep", "♏", "♏️", "23 Ekim – 21 Kasım"),
    ("yay", "Yay", "♐", "♐️", "22 Kasım – 21 Aralık"),
    ("oglak", "Oğlak", "♑", "♑️", "22 Aralık – 19 Ocak"),
    ("kova", "Kova", "♒", "♒️", "20 Ocak – 18 Şubat"),
    ("balik", "Balık", "♓", "♓️", "19 Şubat – 20 Mart"),
]
SIGN_KEYS = [s[0] for s in SIGNS]
PAGES = {1: SIGNS[:6], 2: SIGNS[6:]}

MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
WEEKDAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]


def tr_upper(s: str) -> str:
    """Turkish-aware uppercase (i -> İ, ı -> I)."""
    return s.replace("i", "İ").replace("ı", "I").upper()


def tr_date(d: date, weekday: bool = True) -> str:
    s = f"{d.day} {MONTHS[d.month - 1]} {d.year}"
    return f"{s} · {WEEKDAYS[d.weekday()]}" if weekday else s
