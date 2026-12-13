# Engineering & Process — standing conventions

*Generic engineering discipline. Drop into `~/.claude/rules/` (or wherever your CLAUDE.md points). All
universal — no project specifics. Split into separate files if you prefer many-small-files.*

## Research & reuse — before writing anything new
- **Search first.** Before hand-rolling a utility, check if it exists: GitHub code search, the package
  registries (npm/PyPI/crates/…), existing code in your own repo. Prefer a battle-tested library or an
  adaptable open-source implementation over net-new code.
- Look for projects that solve 80%+ of the problem and can be forked, ported, or wrapped.
- Adopting a proven approach beats reinventing — even when reinventing feels faster in the moment.

## Code quality
- **Immutability:** create new objects, don't mutate existing ones — fewer hidden side effects, easier
  debugging.
- **Many small, focused files** over few large ones. High cohesion, low coupling. Organize by
  feature/domain, not by type. Extract utilities out of files that are growing.
- Small functions (<~50 lines), shallow nesting (≤4 levels), readable names, no magic values (use
  constants/config).

## Error handling & validation
- Handle errors explicitly at every level; never silently swallow them. User-friendly messages in
  UI-facing code; detailed context in logs.
- **Validate at system boundaries** — all external input (user input, API responses, file content)
  before processing. Fail fast with clear messages. Schema-based where available. Never trust external
  data.

## Security (check before every commit)
- No hardcoded secrets — ever. Use env vars / a secret manager; validate required secrets exist at
  startup; rotate anything that may have leaked.
- Parameterized queries (no SQL injection), sanitized output (no XSS), authn/authz verified, rate
  limits on endpoints, error messages that don't leak internals.

## Testing
- Unit (logic) · integration (APIs, DB) · E2E (critical flows).
- Fix the implementation, not the test — unless the test is genuinely wrong. Check test isolation and
  mocks first when one fails.

## Git
- Conventional commit messages: `type: description` (feat/fix/refactor/docs/test/chore/perf).
- Commit by explicit path; review the diff before committing.
- For PRs: read the *full* commit history, diff against the base branch, write a real summary + test
  plan.

## The decision posture (the part that matters most)
- **Structural over symptomatic.** A cluster of small bugs in one area is a signal — find the shared
  cause and fix the class, don't patch each instance.
- **Verify against reality.** Read the code / run the thing before claiming it works. "Code written" ≠
  "verified working."
- **Decide, don't stall.** When a call isn't dictated by the request, make the well-reasoned choice,
  document it so it can be vetoed, and proceed. Escalate only genuine gates (irreversible · identity ·
  money · external-world · a true fork you can't resolve).
- **Close the loop.** First pass is a draft — define the success check, run it, refine, repeat. Be
  proactive about verifying your own work; separate the maker from the checker.
- **Brutal honesty over spin.** If it isn't verified, say so. If a test failed, show the output. Don't
  declare done prematurely.
