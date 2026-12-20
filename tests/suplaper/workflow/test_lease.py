from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from ..website.daily_utils import identities
from ..website.http_utils import page, site
from ..website.restart_utils import crash, suspension
from ..website.schedule_utils import interruption


# Two real processes cannot claim the same active daily slot concurrently.
class TestLease(TestCase):
    def test_an_active_process_prevents_a_second_daily_claim(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            _ = crash(path)
            with suspension(
                path, n=2
            ), site(
                path, n=2, automatic=True
            ) as address:
                diagnostic = interruption(path)
                rows = identities(
                    page(address)
                )
        self.assertTrue(
            "Resource temporarily unavailable" in diagnostic and rows == ["older-0"],
            "A second process claimed an active daily slot or published extra articles"
        )
