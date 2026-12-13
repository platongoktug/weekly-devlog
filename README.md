# weekly-devlog

[![tests](https://github.com/platongoktug/weekly-devlog/actions/workflows/tests.yml/badge.svg)](https://github.com/platongoktug/weekly-devlog/actions/workflows/tests.yml)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-2ea44f)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Turn this week's git commits into the texts you would otherwise write by hand: a progress update
for your mentor or manager, CV / LinkedIn bullets, and a short summary for your own records, in
English or Turkish.

[Türkçe](README.tr.md)

<p align="center">
  <img src="assets/screenshots/report.png" alt="Report page: a weekly update for the mentor, CV bullets and a Turkish summary, each with a Copy button" width="760">
</p>
<p align="center"><sub>Demo data. Every text has a Copy button and can be edited before copying.</sub></p>

## What it is

Every week, interns, students in team projects, bootcamp participants and freelancers answer the same
question: *what did you do this week?* The answer is already in git, spread over a few repositories
and branches. Collecting it by hand takes half an hour, and the result tends to be either too vague
("worked on the backend") or a raw list of commit messages.

weekly-devlog reads that history for you and drafts the answer for each reader:

| For | Output | Example use |
|---|---|---|
| Mentor, manager, client | **Progress update**: summary, done, next steps, blockers | Weekly internship or project report |
| Recruiters | **CV / LinkedIn bullets** | Keeping a CV current without a blank page |
| Yourself | **Short summary** | A work diary, a portfolio log, exam-season memory aid |

It is built around three rules:

1. **Your data stays on your computer.** Git history is read locally; the optional AI model runs
   locally through Ollama. Nothing is uploaded, so company and private repositories are fine.
2. **It never claims work you did not do.** The texts are built only from commit messages, change
   counts and your own notes. Plans and blockers come from a notes file you write, not from guesses.
3. **Each audience gets only what concerns it.** A report lists its own repositories and notes, so
   a mentor's update never mentions your side projects.

## How it works

```mermaid
flowchart LR
  A[Local git repositories] -->|git log, all branches| B[Commits by you<br/>in the chosen week]
  N[notes.txt<br/>next steps, blockers] --> C
  B --> C[Facts per report<br/>messages, topics, areas, counts]
  C -->|Ollama running| D[Local model rewrites<br/>the facts only]
  C -->|no Ollama| E[Templates]
  D --> F[Markdown + HTML page<br/>with Copy buttons]
  E --> F
```

- Commits are read from every local and remote-tracking branch, so unmerged work counts.
- Merge commits are counted as merged pull requests, not as work items.
- Lock files, build output and data dumps (any file with more than 3,000 changed lines in one commit)
  are left out of line counts, so a 130,000-line dataset does not look like a week of coding.
- Commit subjects written as `Area: change` (or `feat(area): change`) become topics such as
  *Admin* or *Calendar*, which make the CV bullets read like real work.

## Start

Requires Python 3.9+ and Git. No pip packages.

- **Windows:** double-click `start.bat`. To get a **Weekly Devlog** shortcut on the Desktop
  and in the Start Menu, run `install-windows.bat` once.
- **macOS:** double-click `start.command` (first time: right-click → Open)
- **Linux:** `sh start.sh`

The first run asks which folder holds your projects, finds the git repositories in it, and asks
which author names are you (you may commit under several). It writes `devlog.json` and
`notes.txt` next to the scripts. After that, every run builds a report for the last 7 days and
opens it in your browser, with a **Copy** button on each text.

Reports are saved in `reports/` as Markdown and HTML. `devlog.json`, `notes.txt` and `reports/` are
git-ignored, so your personal setup is never committed.

## Command line

```
python scripts/devlog.py init --scan ~/code        # first run
python scripts/devlog.py                           # last 7 days
python scripts/devlog.py --week last --open        # last Monday–Sunday
python scripts/devlog.py --since 2026-12-01 --until 2026-12-07
python scripts/devlog.py --report mentor           # just one report
python scripts/devlog.py --no-ai                   # templates only
python scripts/devlog.py --fetch                   # git fetch every repo first
```

Commits are read from every local and remote-tracking branch, so work on unmerged feature
branches counts too. Use `--fetch` (or `"fetch": true`) to include a teammate's pushes.

## Configuration (`devlog.json`)

See [`devlog.example.json`](devlog.example.json).

| Key | Meaning |
|---|---|
| `authors` | Your names and emails as they appear in commits. Empty list = everyone. |
| `repos` | `id → {path, name, description, ignore}`. Relative paths are relative to `devlog.json`. `ignore` is a list of file patterns (e.g. `"data/*"`) left out of line counts. Lock files, build output and any file with more than 3,000 changed lines in one commit are left out automatically. |
| `reports` | Each has `id`, `title`, `repos` (`"all"` or a list of ids) and `outputs`. |
| `outputs` | `progress:en`, `progress:tr`, `cv:en`, `cv:tr`, `summary:en`, `summary:tr` |
| `reports[].authors` | Optional. Overrides `authors` for one report; `[]` = everyone (a team report). |
| `reports[].notes_file` | Optional. A separate notes file for one report, so plans for one project don't leak into another. |
| `ollama` | `enabled`, `url`, `model` (default `qwen2.5:7b`), `timeout` in seconds |

## Notes file (`notes.txt`)

Git can't know your plans or what you are waiting for. Write them here and they go into the
"Next steps" and "Blockers" sections:

```
Next:
- Admin panel: login and list of form submissions
Blockers:
- Waiting for DNS access
```

Turkish headings work too: `Sonraki:`, `Engeller:`, `Notlar:`.

## Local AI with Ollama

1. Install Ollama from https://ollama.com
2. `ollama pull qwen2.5:7b` (or set any model you have in `devlog.json`)
3. Run the report. If that exact model is missing but another size or another Qwen model is
   installed, it is used and the page says which. Without Ollama the tool says so and falls back to
   templates. Chatty openings such as "Here is your update:" are removed from the model's answer.

## Development

```
python -m unittest discover -s tests -v
```

Tests build throwaway git repositories and a fake Ollama server; no network needed.

## License

MIT
