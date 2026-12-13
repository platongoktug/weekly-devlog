# CLAUDE.md

Instructions for AI coding agents working in this repository.

## Project

weekly-devlog: progress texts from local git history. Python 3.9+, standard library only.

- `scripts/devlog.py`: command line and `init`. Started by `start.bat` / `start.command` / `start.sh`;
  `install-windows.bat` adds Desktop / Start Menu shortcuts to `start.bat`.
- `scripts/devlog_lib/`: `gitlog.py` (reading commits), `config.py` (devlog.json, periods,
  notes file), `writer.py` (prompts, Ollama client, templates), `render.py` (Markdown + HTML).

## Rules

- Commits show only the repository owner. Do not add `Co-Authored-By` lines, "Generated with"
  footers or any other AI attribution to commits or pull requests.
- Work on a branch and open a pull request; do not commit directly to `main`.
- No pip dependencies. No network calls except the local Ollama URL from the config.
- Run before every commit: `python -m unittest discover -s tests -v`. All tests must pass.
  Every bug fix gets a regression test.
- The texts must never claim work that is not in the commits or the notes file. Prompts keep the
  "use only the facts" rule; templates only reuse commit subjects, counts and notes.
- Personal files (`devlog.json`, `notes.txt`, `reports/`) stay git-ignored.
- Docs: English in `README.md`, Turkish in `README.tr.md`; keep both in step.
