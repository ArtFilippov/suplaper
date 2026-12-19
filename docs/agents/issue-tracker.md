# Issue tracker: GitHub

Issues and specs live in ArtFilippov/suplaper. Use the gh CLI.
Before creating issues, verify the target with gh repo view --json nameWithOwner.
File issues only in this repository.

## Operations

- Create: gh issue create --title "..." --body "...".
- Read: gh issue view <number> --json number,title,body,labels,comments.
- List: gh issue list --state open; filter with --label as needed.
- Comment: gh issue comment <number> --body "...".
- Labels: gh issue edit <number> --add-label "..." or --remove-label "...".
- Close: comment with the explanation, then gh issue close <number>.
- Parent/child: use native GitHub sub-issues when supported; otherwise add
  "Part of #<parent>" to the child and a task-list link to the parent.
- Blocking: use native GitHub issue dependencies when supported; otherwise
  add "Blocked by: #<number>" to the ticket. All blockers must be closed.

Publishing to the issue tracker means creating a GitHub issue.
Fetching a ticket means reading the issue and its comments.

## Pull requests as a triage surface

PRs as a request surface: no.
