import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

from suplaper.main.model import application
from suplaper.model.fixed import Fixed
from suplaper.main.__main__ import transport

from ..website.distributed_utils import server
from ..website.daily_utils import backlog, identities
from ..website.http_utils import cycle, site
from ..website.review_utils import status
from .model_utils import document, result, website


# The ML HTTP contract rejects an incomplete result before reporting success.
class TestModel(TestCase):
    def test_monolith_without_authorization_does_not_publish_blank_analysis(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(
                path, ("unused",), SUPLAPER_MODEL_URL="",
                XDG_DATA_HOME=directory, OPENCODE_AUTH_CONTENT="{}"
            ) as address:
                backlog(
                    path, (("article", "2025", 1),)
                )
                rows = identities(
                    cycle(address)
                )
        self.assertEqual(
            rows, [], "The production monolith published a stub without model authorization"
        )

    def test_probe_does_not_create_storage(self) -> None:
        with TemporaryDirectory() as directory, server(
            website(
                json.dumps(
                    result()
                )
            )
        ) as address:
            path = Path(directory) / "article.txt"
            _ = path.write_text(
                "First page\nВторая страница: GAN detection", encoding="utf-8"
            )
            process = subprocess.run(
                [
                    sys.executable, "-m", "suplaper.main.probe",
                    str(path),
                    "--url", address
                ],
                cwd=directory, capture_output=True, text=True, check=True, timeout=15
            )
            observed = json.loads(process.stdout), sorted(entry.name for entry in Path(directory).iterdir())
        self.assertEqual(
            observed,
            (
                {"result": result()},
                ["article.txt"]
            ),
            "The probe changed its result or created Storage files"
        )

    def test_structured_russian_analysis_reaches_the_client(self) -> None:
        with server(
            website(
                json.dumps(
                    result(),
                    ensure_ascii=False
                )
            )
        ) as address:
            response = transport(address).response(
                "POST", "/analysis", {"text": "First page\nВторая страница: GAN detection"}
            ).fields("result")
        self.assertEqual(
            response,
            result(),
            "ML lost structured fields, Russian text or original names and links"
        )

    def test_extra_field_is_not_successful(self) -> None:
        with server(
            website(
                json.dumps(
                    {
                        **result(),
                        "comment": "extra"
                    }
                )
            )
        ) as address:
            code = status(
                address, "/analysis", method="POST",
                body=document()
            )
        self.assertEqual(
            code, 400, "ML accepted an extra analysis field"
        )

    def test_non_string_field_is_not_successful(self) -> None:
        with server(
            website(
                json.dumps(
                    {
                        **result(),
                        "relevance": 9
                    }
                )
            )
        ) as address:
            code = status(
                address, "/analysis", method="POST",
                body=document()
            )
        self.assertEqual(
            code, 400, "ML accepted a numeric field instead of a string"
        )

    def test_invalid_json_is_not_successful(self) -> None:
        with server(
            website("```json\n{}\n```")
        ) as address:
            code = status(
                address, "/analysis", method="POST",
                body=document()
            )
        self.assertEqual(
            code, 400, "ML accepted prose instead of a JSON result"
        )

    def test_array_is_not_successful(self) -> None:
        with server(
            website("[]")
        ) as address:
            code = status(
                address, "/analysis", method="POST",
                body=document()
            )
        self.assertEqual(
            code, 400, "ML accepted an array instead of a JSON object"
        )

    def test_out_of_range_relevance_is_not_successful(self) -> None:
        with server(
            website(
                json.dumps(
                    {
                        **result(),
                        "relevance": "11"
                    }
                )
            )
        ) as address:
            code = status(
                address, "/analysis", method="POST",
                body=document()
            )
        self.assertEqual(
            code, 400, "ML accepted relevance outside 0–10"
        )

    def test_unknown_information_remains_empty(self) -> None:
        expected = dict.fromkeys(
            result(),
            ""
        )
        with server(
            website(
                json.dumps(expected)
            )
        ) as address:
            response = (
                transport(address).response(
                    "POST", "/analysis", {"text": "Available text"}
                ).fields("result")
            )
        self.assertEqual(
            response, expected, "ML rejected or filled unknown information"
        )

    def test_empty_input_is_not_successful(self) -> None:
        with server(
            website(
                json.dumps(
                    result()
                )
            )
        ) as address:
            code = status(
                address, "/analysis", method="POST", body=b'{"text":"  "}'
            )
        self.assertEqual(
            code, 400, "ML accepted empty article text"
        )

    def test_incomplete_analysis_is_not_successful(self) -> None:
        with server(
            application(
                Fixed({"summary": "Неполный ответ"})
            )
        ) as address:
            code = status(
                address, "/analysis", method="POST",
                body=json.dumps({"text": "Available article text"})
                .encode("utf-8")
            )
        self.assertEqual(
            code, 400, "ML accepted an incomplete analysis as a successful response"
        )
