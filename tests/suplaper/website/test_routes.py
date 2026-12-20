from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from .daily_utils import backlog, identities
from .http_utils import cycle, site
from .review_utils import finality, form, submission, values


# The separate GUI preserves browser actions and final results across five real processes.
class TestRoutes(TestCase):
    def test_five_services_preserve_revision_and_deletion_after_restart(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(
                path, separate=True
            ) as address:
                backlog(
                    path,
                    (
                        ("first", "2025", 2),
                        ("second", "2025", 1)
                    )
                )
                published = identities(
                    cycle(address)
                )
                _ = submission(
                    address, "/save?paperId=first",
                    values('GUI <>&"\n+%')
                )
                _ = submission(
                    address, "/delete?paperId=second", {}
                )
            finality(path)
            with site(
                path, separate=True
            ) as address:
                restored = identities(
                    cycle(address)
                )
                edited = form(
                    address, "first"
                )
        self.assertTrue(
            published == ["first", "second"] and restored == ["first"] and edited == values('GUI <>&"\n+%'),
            "Five services lost browser edits, resurrected a deletion or recalculated a final analysis after restart"
        )
