# Contributing

How the team changes this repository. It applies to everyone, including the person who wrote the rule.

## Branching strategy: GitHub Flow

- `main` always works: its CI is green and it could be delivered.
- Every task starts from an up-to-date `main` in a short branch, and goes back through a pull request.
- A branch should live a day or two. Merge `main` into your branch every day you work on it, so conflicts stay small.
- If two people will touch the same file, say so in the daily Scrum.

**Why GitHub Flow:** we use Scrum, which delivers an increment at the end of each sprint. GitHub Flow keeps `main` deliverable at any moment, and release-please creates the version tag from `main` when we merge its release pull request. GitFlow's `develop` and `release/*` branches are meant for planned releases with several maintained versions, which we do not have.

## Branch names

`<type>/<short-description>`, in English and lowercase, with the type of the conventional commit the branch will produce:

| Type | Use | Example |
|---|---|---|
| `feat` | New behaviour for the user of the database | `feat/close-full-segment` |
| `fix` | A defect | `fix/empty-word-in-search` |
| `test` | Tests only | `test/tombstone-regression` |
| `docs` | Documentation only | `docs/e2-documents` |
| `chore` | CI, configuration, tooling | `chore/ruff-in-ci` |

## Commit messages

We use [Conventional Commits](https://www.conventionalcommits.org/), because release-please reads them to decide the next version:

```text
fix: return [] for deleted words after a merge
feat: close the active segment at its maximum size
feat!: store records as key-value pairs

BREAKING CHANGE: v1 logs cannot be read by v2.
```

- `fix:` raises the patch number, `feat:` the minor number, and `feat!:` or a `BREAKING CHANGE:` line the major number.
- `test:`, `docs:` and `chore:` do not change the version.
- If a pull request is merged with "Squash and merge", its **title** becomes the commit message, so the title must follow the same format.

## Pull requests

1. Open the pull request against `main` and link its issue (`Closes #14`).
2. CI must be green.
3. At least **one other team member** reviews it and approves it on GitHub. Nobody merges their own pull request without that approval. A review given outside GitHub does not count, because it leaves no record.
4. The author merges after the approval, and deletes the branch.

**TODO (team):** agree who reviews whom. Proposal: each person reviews the next one in this order, and the last reviews the first: Miguel → Lucía → Hugo → Miguelchi → Miguel.

### What the reviewer checks

- Does it do what its issue asks, and nothing else?
- Is there a test for the new behaviour, and for a fixed defect a regression test that failed before the fix?
- Do all tests still pass, and has no test been deleted or weakened to make CI green?
- Does it keep the agreed interface and file format (`README.md`), or does it document the change?
- Would someone who did not write it understand it: names, comments, and the README if the behaviour changed?

### How to write a review comment

Start with the severity: **Blocking** (must be fixed before merging) or **Suggestion** (optional). Then three parts:

1. **What I see:** the concrete fact, on a concrete line.
2. **Why it matters:** what can fail, or what is hard to understand.
3. **What I propose:** one possible way out. The author decides how to fix it.

Use "Request changes" if there is any blocking comment.

## Issues

- One issue per user story of the sprint, with a person assigned.
- Each defect is an issue with the labels `defect` and `phase-2`. Write what you did, what you expected, and what happened, with the exact error message.
- Each change to a requirement is an issue with the label `requirement-change`.
- Issues from our client team are labelled `defect`, `decision` or `question`. A decision is also written in `README.md` as a system requirement.

## Before you push

```bash
python -m ruff check --select E4,E9,F .
python -m pytest -v -o "python_files=tests.py test_*.py"
```

Do not commit generated files: logs (`*.log`), `__pycache__/`, `.pytest_cache/` and `.venv/` are in `.gitignore`.
