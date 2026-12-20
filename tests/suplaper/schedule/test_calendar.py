from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from ..website.daily_utils import backlog, identities
from ..website.http_utils import cycle, site
from ..website.schedule_utils import scheduled, snapshot


# Real HTTP cycles exercise scheduled wall-clock slots and durable daily portions.
class TestCalendar(TestCase):
    def test_timezone_moves_the_daily_boundary(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path):
                backlog(
                    path,
                    [
                        (
                            "first", "2020", 2
                        ),
                        (
                            "second", "2019", 1
                        )
                    ]
                )
            with scheduled(
                path, "2026-01-08T00:59:00+00:00", "Europe/Moscow", "04:00"
            ) as address:
                _ = cycle(address)
                before = snapshot(path)["daily"]
            with scheduled(
                path, "2026-01-08T01:00:00+00:00", "Europe/Moscow", "04:00"
            ) as address:
                rows = identities(
                    cycle(address)
                )
                after = snapshot(path)["daily"]
        self.assertEqual(
            (
                before, after, rows
            ),
            (
                "2026-01-07T01:00:00+00:00", "2026-01-08T01:00:00+00:00",
                [
                    "first", "second"
                ]
            ),
            "Daily processing ignored the configured zone or failed to start at its local time"
        )

    def test_autumn_overlap_does_not_repeat_the_portion(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path):
                backlog(
                    path,
                    [
                        (
                            "first", "2020", 2
                        ),
                        (
                            "waiting", "2019", 1
                        )
                    ]
                )
            with scheduled(
                path, "2026-11-01T05:30:00+00:00", "America/New_York", "01:30"
            ) as address:
                _ = cycle(address)
            with scheduled(
                path, "2026-11-01T06:30:00+00:00", "America/New_York", "01:30"
            ) as address:
                rows = identities(
                    cycle(address)
                )
                slot = snapshot(path)["daily"]
        self.assertEqual(
            (
                slot, rows
            ),
            (
                "2026-11-01T05:30:00+00:00",
                ["first"]
            ),
            "The repeated autumn wall-clock hour caused a second daily portion"
        )

    def test_spring_gap_shifts_the_slot_forward(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path):
                backlog(
                    path,
                    [
                        (
                            "first", "2020", 2
                        ),
                        (
                            "second", "2019", 1
                        )
                    ]
                )
            with scheduled(
                path, "2026-03-08T07:29:00+00:00", "America/New_York", "02:30"
            ) as address:
                _ = cycle(address)
                before = snapshot(path)["daily"]
            with scheduled(
                path, "2026-03-08T07:30:00+00:00", "America/New_York", "02:30"
            ) as address:
                rows = identities(
                    cycle(address)
                )
                after = snapshot(path)["daily"]
        self.assertEqual(
            (
                before, after, rows
            ),
            (
                "2026-03-07T07:30:00+00:00", "2026-03-08T07:30:00+00:00",
                [
                    "first", "second"
                ]
            ),
            "The missing spring wall-clock hour lost its daily portion or ran it before the shifted slot"
        )

    def test_weekday_is_local_and_downtime_coalesces_to_one_portion(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path):
                backlog(
                    path,
                    [
                        (
                            "first", "2020", 3
                        ),
                        (
                            "second", "2019", 2
                        ),
                        (
                            "waiting", "2018", 1
                        )
                    ]
                )
            with scheduled(
                path, "2026-01-04T20:59:00+00:00", "Europe/Moscow", "00:00", weekdays=(0,)
            ) as address:
                _ = cycle(address)
                before = snapshot(path)["daily"]
            with scheduled(
                path, "2026-01-25T21:00:00+00:00", "Europe/Moscow", "00:00", weekdays=(0,)
            ) as address:
                _ = cycle(address)
                rows = identities(
                    cycle(address)
                )
                after = snapshot(path)["daily"]
        self.assertEqual(
            (
                before, after, rows
            ),
            (
                "2025-12-28T21:00:00+00:00", "2026-01-25T21:00:00+00:00",
                [
                    "first", "second"
                ]
            ),
            "Local Monday was treated as UTC or missed occurrences caused a burst of portions"
        )
