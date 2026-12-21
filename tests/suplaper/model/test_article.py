from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from suplaper.main.__main__ import transport

from ..website.distributed_utils import service, storage
from ..website.review_utils import values
from .authorization_utils import authorization
from .failure_utils import credentials, response
from .model_utils import result
from .publication_utils import publication
from .recovery_utils import recovery


# Article failures and recovery cross HTTP, real OAuth files and durable daily queues.
class TestArticle(TestCase):
    def test_expired_article_attempt_does_not_repeat_in_the_same_daily_slot(self) -> None:
        observed = authorization()
        self.assertEqual(
            observed["retained"], observed["expired"],
            "Replacing authorization repeated a failed attempt in the same daily slot"
        )

    def test_expired_article_failure_survives_storage_restart(self) -> None:
        observed = authorization()
        self.assertEqual(
            observed["restored"], observed["expired"],
            "Storage restart lost an expired-credentials failure"
        )

    def test_next_daily_oauth_attempt_reads_replaced_authorization(self) -> None:
        self.assertEqual(
            [("OpenCode OAuth token expired" in reason, "Expected OpenCode OAuth credentials" in reason) for reason in authorization()["updated"]],
            [
                (
                    True, False
                ),
                (
                    False, True
                )
            ],
            "The next daily attempt lost the old failure or ignored replaced authorization"
        )

    def test_oauth_failures_do_not_publish_a_successful_result(self) -> None:
        observed = authorization()
        self.assertEqual(
            [
                observed["before"], observed["same"], observed["after"]
            ],
            [
                [],
                [],
                []
            ],
            "An OAuth failure produced a visible successful result"
        )

    def test_article_failures_are_readable_after_storage_restart(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with storage(path) as address:
                _ = transport(address).response(
                    "POST", "/papers", {"metadata": '{"paperId":"article"}'}
                )
                _ = transport(address).response(
                    "POST", "/failures/article", {"reason": "OpenCode OAuth token expired"}
                )
            with storage(path) as address:
                history = (
                    transport(address).response(
                        "GET", "/failures/article", {}
                    ).rows("failures")
                )
        self.assertEqual(
            [(entry["paperId"], entry["reason"], bool(entry["occurred"])) for entry in history],
            [("article", "OpenCode OAuth token expired", True)],
            "Storage lost the article failure or its timestamp after restart"
        )

    def test_wrong_authorization_is_a_service_failure(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            credentials(
                path,
                {
                    "openai": {
                        "type": "api",
                        "key": "synthetic"
                    }
                }
            )
            with service(
                path, "model", (), blank=False,
                XDG_DATA_HOME=directory
            ) as address:
                observed = response(address)
        self.assertEqual(
            observed,
            {
                "status": 503,
                "body": {"error": "Article analysis failed: Expected OpenCode OAuth credentials"}
            },
            "Invalid authorization was blamed on the article or lost its cause"
        )

    def test_expired_credentials_are_a_service_failure(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            credentials(
                path,
                {
                    "openai": {
                        "type": "oauth",
                        "expires": 0
                    }
                }
            )
            with service(
                path, "model", (), blank=False, XDG_DATA_HOME=directory
            ) as address:
                observed = response(address)
        self.assertEqual(
            observed,
            {
                "status": 503,
                "body": {"error": "Article analysis failed: OpenCode OAuth token expired"}
            },
            "Expired credentials produced success or lost their cause"
        )

    def test_atomic_authorization_replacement_is_visible_without_restart(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            credentials(
                path,
                {
                    "openai": {
                        "type": "oauth",
                        "expires": 0
                    }
                }
            )
            with service(
                path, "model", (), blank=False, XDG_DATA_HOME=directory
            ) as address:
                before = response(address)
                credentials(
                    path,
                    {
                        "openai": {
                            "type": "api",
                            "key": "synthetic"
                        }
                    }
                )
                after = response(address)
        self.assertEqual(
            [
                before, after
            ],
            [
                {
                    "status": 503,
                    "body": {"error": "Article analysis failed: OpenCode OAuth token expired"}
                },
                {
                    "status": 503,
                    "body": {"error": "Article analysis failed: Expected OpenCode OAuth credentials"}
                }
            ],
            "Brail cached the expired credentials instead of reading the replaced host file"
        )

    def test_malformed_authorization_is_a_service_failure(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            credentials(
                path,
                {
                    "openai": {
                        "type": "oauth",
                        "expires": 0
                    }
                }
            )
            _ = (path / "opencode/auth.json").write_text(
                "{", encoding="utf-8"
            )
            with service(
                path, "model", (), blank=False, XDG_DATA_HOME=directory
            ) as address:
                observed = response(address)
        self.assertTrue(
            observed["status"] == 503 and "Article analysis failed:" in str(observed["body"]),
            "Malformed authorization was blamed on the article or accepted"
        )

    def test_malformed_authorization_shape_keeps_its_diagnostic(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            credentials(
                path, []
            )
            with service(
                path, "model", (), blank=False, XDG_DATA_HOME=directory
            ) as address:
                observed = response(address)
        self.assertTrue(
            observed["status"] == 503 and "Article analysis failed:" in str(observed["body"]),
            "Malformed authorization escaped as an uninformative server error"
        )

    def test_provider_failures_are_retained_without_stopping_the_next_article(self) -> None:
        for code, reason in (
            (401, "Authorization rejected"), (404, "Model unavailable"),
            (400, "Context length exceeded"), (429, "Rate limit reached"), (503, "Provider unavailable")
        ):
            with self.subTest(code=code):
                observed = recovery(
                    code, reason
                )
                self.assertTrue(
                    observed["before"] == ["survivor"] and not observed["rejected"] and reason in str(observed["errors"]),
                    "A provider failure disappeared, became successful or stopped the remaining articles"
                )

    def test_malformed_results_are_retained_without_a_successful_analysis(self) -> None:
        for content in ("```json\n{}\n```", "{}", '{"summary":42}'):
            with self.subTest(content=content):
                observed = recovery(
                    200, content
                )
                self.assertTrue(
                    observed["before"] == ["survivor"] and not observed["rejected"] and bool(observed["errors"]),
                    "An invalid result became successful or lost its failed attempt"
                )

    def test_context_failure_receives_the_complete_available_text(self) -> None:
        self.assertEqual(
            recovery(
                400, "Context length exceeded"
            )["inputs"],
            [
                "Available text for failed " + "complete text\n" * 10000, "Available text for survivor " + "complete text\n" * 10000
            ],
            "The model input was truncated to avoid the context limit"
        )

    def test_failed_attempt_does_not_repeat_in_the_same_daily_slot(self) -> None:
        self.assertEqual(
            recovery(
                401, "Authorization rejected"
            )["same"],
            ["survivor"], "Authorization recovery repeated a failed attempt or enlarged the same daily quota"
        )

    def test_next_daily_slot_recovers_after_restart_using_the_existing_queue_order(self) -> None:
        self.assertEqual(
            recovery(
                401, "Authorization rejected"
            )["after"],
            [
                "survivor", "failed", "waiting"
            ],
            "The next daily slot lost a failed article or changed the queue order"
        )

    def test_failure_history_survives_storage_restart_and_recovery(self) -> None:
        observed = recovery(
            401, "Authorization rejected"
        )
        self.assertEqual(
            [observed["retained"], observed["final"]], [observed["errors"], observed["errors"]],
            "Recovery lost error history or repeated a successful analysis"
        )

    def test_recovery_preserves_manual_edits(self) -> None:
        self.assertEqual(
            recovery(
                401, "Authorization rejected"
            )["edited"],
            values("Manual <>&"),
            "Recovery overwrote a manually edited row"
        )

    def test_recovery_preserves_deleted_rows(self) -> None:
        self.assertEqual(
            recovery(
                401, "Authorization rejected"
            )["restored"],
            [
                "survivor", "waiting"
            ],
            "A restart republished a deleted row"
        )

    def test_final_results_do_not_need_the_model_after_restart(self) -> None:
        self.assertTrue(
            recovery(
                401, "Authorization rejected"
            )["unchanged"],
            "A later daily slot submitted a successful article to the model again"
        )

    def test_analysis_is_committed_before_publication(self) -> None:
        observed = publication()
        self.assertEqual(
            [
                observed["before"], observed["ready"]
            ],
            [
                [],
                True
            ],
            "A publication failure lost the successful analysis or published a partial row"
        )

    def test_publication_recovers_the_original_nonblank_result(self) -> None:
        observed = publication()
        self.assertEqual(
            [
                observed["after"], observed["fields"]
            ],
            [
                ["failed"],
                {
                    **result(),
                    "comment": ""
                }
            ],
            "Publication recovery lost the original model result"
        )

    def test_publication_retry_needs_neither_prepared_text_nor_a_running_model(self) -> None:
        observed = publication()
        self.assertTrue(
            observed["unchanged"] and observed["retained"] == observed["errors"],
            "Publication recovery prepared text or attempted analysis again"
        )
