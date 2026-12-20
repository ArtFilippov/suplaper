from http.client import BadStatusLine, IncompleteRead
from unittest import TestCase

from .transport_utils import failure, recovery


# Real TCP faults must reach the production background boundary without ending work.
class TestEndpoint(TestCase):
    def test_interrupted_body_does_not_prevent_the_next_attempt(self) -> None:
        self.assertTrue(
            recovery(b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n10\r\n{"data":'),
            "An interrupted body escaped the background boundary, completed collection or prevented recovery"
        )

    def test_invalid_status_does_not_prevent_the_next_attempt(self) -> None:
        self.assertTrue(
            recovery(b"invalid status\r\n\r\n"),
            "An invalid status escaped the background boundary, completed collection or prevented recovery"
        )

    def test_interrupted_error_body_does_not_prevent_the_next_attempt(self) -> None:
        self.assertTrue(
            recovery(b"HTTP/1.1 503 Unavailable\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n10\r\nbroken"),
            "An interrupted error body escaped the background boundary or prevented recovery"
        )

    def test_interrupted_body_retains_its_original_cause(self) -> None:
        self.assertIsInstance(
            failure(b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n10\r\n{"data":').__cause__, IncompleteRead,
            "The contextual error lost its original interrupted-read cause"
        )

    def test_invalid_status_retains_its_original_cause(self) -> None:
        self.assertIsInstance(
            failure(b"invalid status\r\n\r\n").__cause__, BadStatusLine,
            "The contextual error lost its original invalid-status cause"
        )

    def test_http_error_retains_its_status_body_and_cause(self) -> None:
        exception = failure(b"HTTP/1.1 503 Unavailable\r\nContent-Length: 5\r\nConnection: close\r\n\r\nbusy!")
        self.assertEqual(
            (
                str(exception),
                str(exception.__cause__)
            ),
            (
                "Semantic Scholar HTTP 503: busy!", "HTTP Error 503: Unavailable"
            ),
            "HTTP error translation lost its existing status, response body or original cause"
        )
