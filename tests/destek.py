from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from services import karar_gecmisi, tarla_deposu
from services.tarla_verisi import BOYLAM, ENLEM, TARLA_ADI, ornek_tarlalari_yukle


def tarla_bilgileri(ad="Deneme Tarlası"):
    return {**ornek_tarlalari_yukle().iloc[0].to_dict(), TARLA_ADI: ad, ENLEM: 37.87, BOYLAM: 32.48}


def sayfaya_git(uygulama, sayfa):
    grup = next(grup for grup in uygulama.sidebar.radio if sayfa in grup.options)
    grup.set_value(sayfa).run()


class GeciciVeritabaniTesti(TestCase):
    def setUp(self):
        dizin = Path(self.enterContext(TemporaryDirectory(prefix="agro-test-", dir=Path(__file__).parent)))
        self.tarla_db = dizin / "tarlalar.sqlite3"
        self.karar_db = dizin / "karar_gecmisi.sqlite3"
        self.enterContext(patch.object(tarla_deposu, "TARLA_VERITABANI", self.tarla_db))
        self.enterContext(patch.object(karar_gecmisi, "VERITABANI_DOSYASI", self.karar_db))
