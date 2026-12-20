from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase

from suplaper.catalog.articles import Articles
from suplaper.catalog.results import Results
from suplaper.main.collector import application
from suplaper.encoding import Encoding
from suplaper.paper.snapshot import Snapshot
from suplaper.storage.local import Local
from suplaper.storage.payload import Payload
from suplaper.text.pdf import Pdf
from urllib.request import build_opener


# Source metadata clients can select an article without a live source substitution.
class TestMetadata(TestCase):
    def test_collector_returns_the_requested_article_metadata(self) -> None:
        with TemporaryDirectory() as directory:
            content = '{"paperId":"chosen","title":"A selected article"}'
            response = Local(
                application(
                    Results({}),
                    Pdf(
                        build_opener(),
                        Path(directory),
                        timeout=1.0
                    ),
                    Encoding(
                        Snapshot, "utf-8"
                    ),
                    Articles(
                        (
                            Snapshot('{"paperId":"other"}'),
                            Snapshot(content)
                        )
                    )
                ),
                Payload
            ).response(
                "GET", "/papers/chosen", {}
            )
        self.assertEqual(
            response.text("metadata"),
            content, "Collector returned metadata for a different source identity"
        )
