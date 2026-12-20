from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from suplaper.gui.remote import Remote
from suplaper.main.__main__ import transport

from ..website.daily_utils import backlog, identities
from ..website.http_utils import cycle, site
from ..website.review_utils import values


# The unchanged Python GUI contract crosses real sockets without erasing manual decisions.
class TestRemote(TestCase):
    def test_contract_preserves_edits_and_tombstone_during_repeated_publication(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(
                path, separate=True
            ) as address:
                backlog(
                    path,
                    (
                        (
                            "article", "2025", 1
                        ),
                    )
                )
                _ = cycle(address)
                gui = Remote(
                    transport(address)
                )
                gui.revise(
                    "article",
                    values("Manual <>&")
                )
                gui.publish("article")
                edited = gui.form("article")
                gui.remove("article")
                gui.publish("article")
                visible = identities(
                    gui.page()
                )
        self.assertTrue(
            "Manual &lt;&gt;&amp;" in edited and not visible,
            "The HTTP GUI contract overwrote edits or resurrected a removed row on repeated publication"
        )
