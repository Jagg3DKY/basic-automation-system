# Hooks — make a behavior automatic instead of hoping you remember it

*The single highest-leverage idea in this whole package. If you internalize one thing, this.*

## The principle

A behavior that **must** fire at a specific moment gets a **deterministic trigger that owns that
moment** — never a free-floating "should" buried in an instructions file. A "should" depends on a
future mind noticing it; under load, it won't. Build the structure that makes the behavior automatic,
and you never coach it again.

This is the difference between *"remember to never paste secrets"* (a rule that fails the one time it
matters) and *a pre-commit check that blocks the commit when it sees a secret* (a structure that can't
forget). Prefer the structure, every time.

## In Claude Code, that structure is a **hook**

Claude Code lets you register shell commands that fire on events — `SessionStart`, `UserPromptSubmit`,
`PreToolUse`, `PostToolUse`, `Stop`, etc. (configured in `settings.json` under `"hooks"`). A hook can
inspect what's happening and inject context, nudge, or **block** the action (a non-zero exit on a
`PreToolUse`/`Stop` hook stops the turn and feeds your message back).

Worked examples of behaviors worth wiring to a hook:
- **SessionStart** → recite your current state doc so every session resumes grounded (no "where was I").
- **PreToolUse on git commit** → scan the diff for secrets / for `git add -A` and block if found.
- **Stop** (fires when the assistant finishes) → lint the outgoing message for a recurring mistake
  you keep making (e.g. dumping a multi-line command inline when it should go in a file).
- **PostToolUse on a write** → nudge to open a task list once the work is clearly multi-step.

## The safety pattern (every hook follows it — this is not optional)

A bad hook wedges your sessions, which is worse than the problem it solves. So:
- **Fail OPEN.** Any error, any uncertainty → exit 0 (allow). A hook should never be able to lock you
  out.
- **Bound it.** Nudge at most once or twice per session (track a per-session flag); a hook that can
  re-fire on its own output can loop forever.
- **Scope tightly.** Match the exact condition, so it stays silent when it shouldn't fire.
- **Nudge before you block.** Start a new hook as a soft nudge; only promote it to a hard block once
  you've watched its false-positive rate and trust it.

## How to add one

Ask your Claude: *"wire a hook that does X at moment Y, following the fail-open / bounded / tightly-
scoped safety pattern."* Write it in whatever's native to your OS (PowerShell on Windows, sh on
mac/Linux) — keep the script tiny and the logic in one place. Test it on a throwaway session before
trusting it.

*The mindset: every time you catch yourself re-correcting the same mistake, that's a hook waiting to
be written. Stop coaching; build the lever.*
