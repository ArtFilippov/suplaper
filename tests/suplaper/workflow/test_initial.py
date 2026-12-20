from datetime import date, timedelta
from unittest import TestCase

from .initial_utils import article, selection


# Deterministic initial-selection rules complement real Semantic Scholar HTTP checks.
class TestInitial(TestCase):
    def test_distinct_queries_union_by_paper_id_before_persistence(self) -> None:
        papers = selection(
            {
                "alpha": [
                    article(
                        "shared",
                        date(
                            2026, 12, 19
                        ),
                        "Shared in alpha"
                    ),
                    article(
                        "alpha-only",
                        date(
                            2026, 12, 18
                        ),
                        "Alpha"
                    )
                ],
                "beta": [
                    article(
                        "beta-only",
                        date(
                            2026, 12, 20
                        ),
                        "Beta"
                    ),
                    article(
                        "shared",
                        date(
                            2026, 12, 19
                        ),
                        "Shared in beta"
                    )
                ]
            }
        )
        self.assertEqual(
            [paper.identity() for paper in papers], ["beta-only", "shared", "alpha-only"],
            "Distinct overlapping queries lost an article or passed duplicate paperIds to persistence"
        )

    def test_global_freshest_200_follow_union_before_limit(self) -> None:
        epoch = date(
            2025, 1, 1
        )
        responses = {
            query: [
                article(f"{index}", epoch + timedelta(days=index), f"{query} article {index}")
                for index in indices
            ]
            for query, indices in (
                (
                    "alpha",
                    range(300)
                ),
                (
                    "beta",
                    (
                        *range(100, 220),
                        *range(300, 400)
                    )
                )
            )
        }
        papers = selection(responses)
        self.assertEqual(
            [paper.identity() for paper in papers], [str(index) for index in range(399, 199, -1)],
            "The initial cap preceded deduplication, applied per query or failed to retain the global freshest200"
        )
