# Session Hygiene — don't let work or context bleed away

*Two rituals: one for when a chat is ENDING, one for when it's about to be COMPACTED (continuing, but
the history is about to be summarized away). Both have the same job: everything load-bearing reaches
disk before the conversation stops mattering.*

The premise: a chat's transcript is volatile. If something only exists in the conversation — a
decision, a learning, a half-finished thread — it's one compaction or crash from gone. These rituals
make the on-disk state sufficient to continue without the history.

---

## CLOSEOUT — the chat is done

Run when you're wrapping up. In order:

1. **Commit your work.** `git status` first; commit by explicit path (not `git add -A`) with a clear
   message. Push. Nothing load-bearing should be left only in the working tree or only in chat.
2. **Leave nothing armed.** Kill any background loops, scheduled wakeups, or watchers this session
   started. A stale trigger firing into a dead chat is a failure mode.
3. **Gap audit — sweep, don't recall.** Re-scan the session for *every* ask/request/aside the human
   made (including one-liners mid-stream). Map each to a fate: delivered-and-verified · delivered-
   but-unverified (say what would verify it) · partial · deferred · dropped. The quietest loss is
   *scope they implied that never became a task* — name it.
4. **Capture durable lessons.** Anything learned this session that should change future behavior →
   write it to its home (a notes file, a rules file, a memory). Don't let a real correction evaporate.
5. **Brief.** Lead with what needs their attention / decision. Filter hard — they don't need a
   transcript, they need "what you need to know and decide." Put open decisions at the *bottom* so
   they're the last thing read.

## PRECOMPACT — the chat continues through a compaction

Run before context gets summarized away (or when you notice context is high). Same spirit, different
goal: build a **resume anchor**.

1. Commit by path (as above).
2. **Make one on-disk doc sufficient to continue.** A freshly-compacted you should read *one* file and
   keep going seamlessly: current goal, what's done, what's in-flight, the next concrete action, the
   key decisions + their reasoning, pointers to the relevant files.
3. Gap-audit the asks (as above) and route any still-open ones into that anchor.
4. Confirm the anchor is enough — would a stranger with only this doc + the repo continue correctly?

---

## The standing habit underneath both

Keep a **small, live working-memory / state doc** current *as you go* — update it the moment a thread
starts, finishes, parks, or a decision lands. Then closeout and precompact are mostly already done.
The discipline is write-on-state-change, not write-at-the-end.

*Keep it small. The moment the state doc tries to also be the analysis doc, it bloats past "small
enough to resume from" and stops doing its one job.*
