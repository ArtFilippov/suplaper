# Issue #8: durable daily-slot quota (P2)

Date: 2026-12-20. Baseline: `ebdcdec` (accepted #7 transport fix included).
Requirements read: `AGENTS.md`, `CODING_STANDARDS.md`, domain/tracker instructions,
`GLOSSARY.md`, #1 and #8 including comments. No ADR directory exists.
Issues were read only.

## Reproduction

Before the fix, this command failed deterministically on the reported symptom:

```bash
uv run --locked --group dev python -m unittest tests.suplaper.website.test_restart -v
```

Result: exit 1, 1 test, 2.453s. Four presaved historical papers, `n=2`;
`older-0` published, `older-1` blocked on a real TCP PDF response, then SIGKILL.
Same-slot restart published `['older-0', 'older-1', 'older-2']`, exceeding 2.
The test now lives in `tests.suplaper.storage.test_portion.TestPortion` as
`test_killed_slot_does_not_select_a_replacement_portion`.

## Design and contracts

- `storage.Portion` wraps `Queue`. One short `BEGIN IMMEDIATE` transaction stores
  a slot marker, the entire ordered selection and a failure-history cursor for
  each selected paper. The marker also represents an empty selection. Both queues
  still use `Daily`'s existing independent limits and priorities.
- Selection is committed before article processing. Each iteration atomically
  marks its paper `started`, commits, then yields it to the unchanged `Master`.
  Advancing the iterator marks that attempt `finished`. Network and ML operations
  run outside SQLite transactions.
- Recovery uses the saved selection, never a new full portion. A `started` paper
  without a durable result or subsequent failure resumes; unstarted selected
  papers remain available. A saved analysis or failure after the selection cursor
  settles the attempt even when the process stopped before its final mark.
  Therefore a failed article neither retries nor gains a replacement within its
  slot. A following slot can select it again using the ordinary queue rules.
- `Queue.pending(n)` now returns `Iterable[Paper]` instead of `Sequence[Paper]`.
  The contract documents durable claims during iteration and sequential,
  exhaustive consumption. Lazy iteration is necessary to distinguish attempted
  articles from the untouched remainder without adding acknowledgements to
  `Master` or the Storage/ML/GUI contracts.
- `Scheduled` accepts a callable `Plan` contract that builds a `Workflow` for its
  pinned slot. Exactly that slot is used for both reservation and completion;
  it is not recomputed after network work. Bootstrap supplies the composition.
- `workflow.Lease` protects the complete scheduled workflow, including the
  completion check, using a nonblocking Linux file lock beside SQLite. Together
  with the short SQL transactions this prevents overlapping process claims.
  Closing the file or SIGKILL releases the lease; no network-long database lock
  or timeout-based reclamation is needed.
- `Daily.pending` no longer owns/commits a transaction: it is a read-only query
  that participates in the reservation's transaction. Otherwise its SQL is
  unchanged. This prevents a nested connection context from committing only part
  of a selection.
- Explicit manual `/cycle` still uses ordinary `Daily`. Publication recovery
  still precedes queue processing and uses saved results without ML. `Master`
  implementation and Storage/ML/GUI contracts are unchanged; no REST API added.
- SQLite preparation adds two tables without rewriting existing data. The old
  recovery test's expected failure count changed from 3 to 2: the already saved
  failure must not be repeated during same-slot recovery.

## Final verification

Run from `/home/user/mediasrc/suplaper`:

```bash
uv run --locked --group dev python -m unittest tests.suplaper.storage.test_portion tests.suplaper.workflow.test_lease tests.suplaper.workflow.test_master tests.suplaper.schedule.test_calendar tests.suplaper.workflow.test_weekly tests.suplaper.website.test_application.TestApplication.test_incomplete_fresh_portion_does_not_enlarge_history tests.suplaper.website.test_application.TestApplication.test_incomplete_history_does_not_enlarge_fresh_portion tests.suplaper.website.test_application.TestApplication.test_two_portions_follow_independent_priorities tests.suplaper.website.test_application.TestApplication.test_termination_finishes_current_portion_before_restart -v
```

Result: **exit 0; 30 tests in 181.857s; 25 passed, 5 explicitly skipped** because
live Semantic Scholar access was not enabled. The 10 new tests cover:

1. Exact reported `n=2` SIGKILL/restart overflow.
2. Repeated SIGKILL and a larger configured `n` without quota refill.
3. Recovery of selected but not-yet-started articles.
4. Independent fresh and historical quotas across restart.
5. Saved failure before final attempt mark: no same-slot retry/refill, next-day retry.
6. Saved success before final mark: no repeated text preparation/analysis.
7. Publication failure before final mark: only publication retries, without ML/refill.
8. Atomic rollback of a partially inserted selection, including its slot marker.
9. Empty selection preserved when recording slot completion fails.
10. A second real application process cannot claim the active daily slot.

Existing checks cover timezone/DST/downtime behavior, failure isolation,
publication recovery, edits/deletion, SIGKILL recovery, manual queue priorities,
incomplete groups and graceful SIGTERM. Editing remains available while the PDF
socket is held, exercising the absence of a network-long SQLite write transaction.

```bash
uv run --locked --group dev python quard/stairfmt.py --fix --project .
uv run --locked --group dev python quard/check.py
```

Final formatter: exit 0, 0 remaining violations/skips/errors.
Final Quard: **exit 0; 0 diagnostics; 8.37s**.
Local report: `.quard/reports/latest.json`; archived raw logs:
`.quard/reports/20261220T114222Z-1ddcd193/raw/`.
No checker/configuration changes or suppressions.

## Scope and limits

- These are isolated scheduling/transport/recovery tests with presaved article
  metadata, the production ML stub, real application HTTP, TCP sockets, PDF/files
  and SQLite. Semantic Scholar is not replaced by a fake: the completed collection
  marker avoids collection altogether. This run makes no new live-source claim;
  prior independent live evidence remains in `issue-8-independent.md` and
  `issue-8-reacceptance.md`.
- Actual SIGKILL is synchronized with the second PDF request. The narrower windows
  after a durable result/failure but before an attempt/slot mark use real SQLite
  abort triggers followed by reopening the application, not timing races or mocks.
- A killed in-flight operation with no committed result/failure may execute again
  for the same selected article. It does not consume another selected identity.
  Previously committed successful analyses are final.
- The persisted selection guarantee applies to slots reserved by this version;
  an incomplete legacy slot has no historical selection to reconstruct. Existing
  completed-slot markers remain effective. Missed slots still coalesce into the
  latest slot, rather than replaying a backlog of daily quotas.
- The lease targets the current Linux monolith and its shared local persistent
  directory. Distributed REST adapters and their remote lease implementation are
  outside this change.
- No implementation blocker remains. Fresh independent acceptance and the final
  full suite are still pending, as requested; this targeted run is not that gate.
