"""Real sky data for the day (tropical zodiac), so the texts can reference actual transits."""
import math
from datetime import date, datetime, timedelta, timezone

import ephem

from .signs import SIGNS

BODIES = [
    ("Güneş", ephem.Sun), ("Ay", ephem.Moon), ("Merkür", ephem.Mercury), ("Venüs", ephem.Venus),
    ("Mars", ephem.Mars), ("Jüpiter", ephem.Jupiter), ("Satürn", ephem.Saturn),
]


def _lon(body_cls, when: datetime) -> float:
    d = ephem.Date(when)
    b = body_cls(d)
    ecl = ephem.Ecliptic(ephem.Equatorial(b.g_ra, b.g_dec, epoch=d), epoch=d)
    return math.degrees(float(ecl.lon)) % 360


def _sign(lon: float) -> str:
    return SIGNS[int(lon // 30)][1]


def sky(day: date) -> dict:
    noon = datetime(day.year, day.month, day.day, 9, 0, tzinfo=timezone.utc)  # 12:00 Istanbul
    planets = {}
    for name, cls in BODIES:
        now, before = _lon(cls, noon), _lon(cls, noon - timedelta(days=1))
        diff = (now - before + 540) % 360 - 180
        planets[name] = {"sign": _sign(now), "degree": round(now % 30, 1), "retrograde": diff < 0 and name not in ("Güneş", "Ay")}

    moon = ephem.Moon(ephem.Date(noon))
    illum = moon.phase
    waxing = ephem.Moon(ephem.Date(noon + timedelta(hours=12))).phase > illum
    start = ephem.Date(noon - timedelta(hours=12))
    end = ephem.Date(noon + timedelta(hours=12))
    if ephem.next_new_moon(start) < end:
        phase = "Yeni Ay"
    elif ephem.next_full_moon(start) < end:
        phase = "Dolunay"
    elif illum < 50:
        phase = "Büyüyen Hilal" if waxing else "Küçülen Hilal"
    else:
        phase = "Büyüyen Ay" if waxing else "Küçülen Ay"

    retro = [n for n, p in planets.items() if p["retrograde"]]
    summary = (
        f"Güneş {planets['Güneş']['sign']}, Ay {planets['Ay']['sign']} burcunda ({phase}, %{illum:.0f} aydınlık). "
        + ", ".join(f"{n} {p['sign']}" for n, p in planets.items() if n not in ("Güneş", "Ay"))
        + (f". Retro: {', '.join(retro)}." if retro else ". Retro gezegen yok.")
    )
    return {"planets": planets, "moon_phase": phase, "moon_illumination": round(illum), "retrograde": retro,
            "summary": summary, "badge": f"Ay {planets['Ay']['sign']} burcunda · {phase}"}


if __name__ == "__main__":
    import json
    print(json.dumps(sky(date.today()), ensure_ascii=False, indent=1))
