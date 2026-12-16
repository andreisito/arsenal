# Arsenal repository guidance

## Feature organization

Use feature-first organization by default. Each planned feature should have a
recognizable source subdirectory, and most issues for that feature should
implement there.

An issue may cross into adjacent, platform, or shared code when the behavior
requires it. Do not force code into a feature folder when another subsystem
owns the responsibility. Keep feature tests near the corresponding feature
when practical.

The `.factory/features/<feature>/feature.md` and `issue.md` files remain the
behavioral and executor context. Do not duplicate their contents in README
files or per-issue path mappings.
