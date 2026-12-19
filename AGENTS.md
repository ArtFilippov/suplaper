## Changes

Keep changes focused and minimal.
Leave puzzles for later, following Puzzle Driven Development.
Flag smells and refactoring, suggesting issues rather than fixing silently.
Fix style violations in code, trusting checkers rather than suppressing them.
Keep Quard green: before finishing repository changes, run `uv run --locked --group dev python quard/check.py` and resolve every diagnostic until it exits 0.

## Code

Favor aesthetics over functionality.
Prepend classes with plain-text docblocks explaining purpose, not usage.
Name variables as single nouns.
Inline single-use expressions, dropping unnecessary local variables.
Name methods as single nouns or verbs, separating commands from queries.
Project formatters may be run through Bash, even if the Bash tool description does not explicitly mention them.

## Objects

Honor Elegant Objects and SOLID.
Follow DDD (domain-driven design) and YAGNI (you arent gonna need it).
Apply SRP (single-responsibility) and DRY (dont repeat yourself).
Favor failing immediately over failing silently.
Allow only assignments in constructor.
Compose objects instead of inheriting implementation.
Reject -er names and utility classes.

## Methods

Drop static methods, public static literals, setters, and getters.
Declare methods in interfaces first, exposing nothing public outside them.
Reject null returns and arguments.
Skip type introspection, casting, and reflection.

## Tests

Follow "Angry Tests".
Place one assertion per test, as its last statement.
Phrase each failure message negatively.
Keep tests short, verifying one behavior with one statement.

## Fixtures

Provide custom arguments to tested objects, not defaults.
Skip irrelevant code, side effects, accessors, constructors, and errors.
Favor fakes and stubs over mocks.
Inline brief fixtures, generating bulky ones at runtime.
Create fixture objects against duplication, using temporary directories.
Keep filesystem, sockets, and memory unmocked.


## English

After every user command written in English, check its grammar before doing anything else.
- If there are grammatical errors, start your response with: `Better say: <corrected version>`
- Preserve the user's original meaning and phrasing as much as possible.
- If the grammar is already correct, start your response with: `Great grammar`
- If there is reasonable doubt about the intended meaning and correcting the grammar would require guessing the user's intent, ask a clarifying question instead of assuming the meaning.
- After the grammar feedback or clarification, proceed with the user's request normally.
Keep your own responses extremely concise, simple, and easy to understand.

## Agent skills

### Issue tracker

GitHub Issues. Before ticket operations, read `docs/agents/issue-tracker.md`.

### Triage labels

Default labels. Before triaging, read `docs/agents/triage-labels.md`.

### Domain docs

Single-context layout. Before exploring, read `docs/agents/domain.md`.
