# Arsenal repository guidance

## Branches and pull requests

Use one active branch and pull request per independently landable outcome.
Keep intermediate implementation steps as commits on that branch when the
steps will land together. Stack a separate pull request when a slice needs
independent review or landing, and base it on its actual prerequisite.

Check the active pull requests and worktrees before dispatching a feature.
Continue the existing branch for the same outcome. Start from current
`main` after dependencies land. After landing, retire superseded pull
requests and branches once their changes are accounted for and their
worktrees are idle.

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
