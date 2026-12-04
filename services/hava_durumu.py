import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests

TAHMIN_ADRESI = "https://api.open-meteo.com/v1/forecast"
SAAT_DILIMI = "Europe/Istanbul"


@dataclass(frozen=True)
class HavaTahmini:
    tarih: date
    sicaklik: float
    yagis: float
    enlem: float
    boylam: float


def bugunun_tarihi():
    return datetime.now(ZoneInfo(SAAT_DILIMI)).date()


def yarinin_tahminini_getir(enlem, boylam):
    if not (-90 <= enlem <= 90 and -180 <= boylam <= 180):
        raise ValueError("Enlem -90 ile 90, boylam -180 ile 180 arasında olmalıdır.")

    yarin = bugunun_tarihi() + timedelta(days=1)
    parametreler = {
        "latitude": enlem,
        "longitude": boylam,
        "daily": "temperature_2m_max,precipitation_sum",
        "timezone": SAAT_DILIMI,
        "start_date": yarin.isoformat(),
        "end_date": yarin.isoformat(),
        "temperature_unit": "celsius",
        "precipitation_unit": "mm",
    }
    try:
        yanit = requests.get(TAHMIN_ADRESI, params=parametreler, timeout=(3, 8))
        yanit.raise_for_status()
    except requests.RequestException as hata:
        raise RuntimeError("Open-Meteo’ya ulaşılamadı. Biraz sonra tekrar deneyebilirsin.") from hata

    # Günlük serilerdeki tarih, sıcaklık ve yağış aynı sıradadır.
    try:
        gunluk = yanit.json()["daily"]
        sira = gunluk["time"].index(yarin.isoformat())
        sicaklik = float(gunluk["temperature_2m_max"][sira])
        yagis = float(gunluk["precipitation_sum"][sira])
        if not math.isfinite(sicaklik) or not math.isfinite(yagis) or yagis < 0:
            raise ValueError("Geçersiz sıcaklık veya yağış değeri")
    except (AttributeError, IndexError, KeyError, OverflowError, TypeError, ValueError) as hata:
        raise RuntimeError("Open-Meteo yanıtında yarına ait geçerli tahmin bulunamadı.") from hata

    return HavaTahmini(yarin, sicaklik, yagis, enlem, boylam)
