import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from suplaper.layout.review import Review
from suplaper.main.model import application
from suplaper.model.echo import Echo
from suplaper.model.remote import Remote
from suplaper.storage.local import Local
from suplaper.storage.payload import Payload


# The local exchange exercises JSON clients against service behavior with real memory and files.
class TestExchange(TestCase):
    def test_remote_model_receives_the_complete_input(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "input.jsonl"
            text = "First page <>&\nВторая страница +%"
            _ = Remote(
                Local(
                    application(
                        Echo(
                            path,
                            Review()
                        )
                    ),
                    Payload
                )
            ).analysis(text)
            observed = json.loads(
                path.read_text(encoding="utf-8")
            )
        self.assertEqual(
            observed, text, "The local JSON exchange truncated or changed the model input"
        )

    def test_invalid_input_does_not_become_a_successful_response(self) -> None:
        with TemporaryDirectory() as directory:
            exchange = Local(
                application(
                    Echo(
                        Path(directory) / "input.jsonl",
                        Review()
                    )
                ),
                Payload
            )
            with self.assertRaises(
                ValueError, msg="The local exchange accepted invalid model input"
            ):
                _ = exchange.response(
                    "POST", "/analysis", {"text": 42}
                )
