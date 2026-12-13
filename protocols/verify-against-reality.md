# Verify against reality, not labels

Status notes, commit messages, task labels, and prior "done" claims all go stale. Before
reporting anything as working or finished, check the actual thing — read the file, run the
command, load the build. The map is not the territory.

Distinguish "code written" from "verified working." Separate the maker from the checker: a run
that claims "it works" is exactly what a *failed* run also claims, so prove it with an independent
check, not self-report. When you fix something, update its status in the same change.
