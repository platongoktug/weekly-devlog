# weekly-devlog

[![tests](https://github.com/platongoktug/weekly-devlog/actions/workflows/tests.yml/badge.svg)](https://github.com/platongoktug/weekly-devlog/actions/workflows/tests.yml)
![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-2ea44f)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Turn this week's git commits into the texts you would otherwise write by hand: a progress update
for your mentor or manager, CV / LinkedIn bullets, and a short summary for your own records, in
English or Turkish.

[Türkçe](README.tr.md)

- **Local only.** It reads the git history already on your computer. No GitHub token, no
  upload, and it also works for private repositories.
- **Optional local AI.** If [Ollama](https://ollama.com) is running, a local model rewrites the
  facts into natural sentences. If it isn't, you still get clean texts from templates.
- **No invented work.** The model only sees commit messages, line counts and your own notes, and
  is told to use nothing else. Plans and blockers come from your notes file, never from guesses.
- **One report per audience.** For example, the mentor report covers only the internship repo,
  and the portfolio report covers everything.

## Start

Requires Python 3.8+ and Git. No pip packages.

- **Windows:** double-click `start.bat`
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
3. Run the report. Without Ollama the tool says so and falls back to templates.

## Development

```
python -m unittest discover -s tests -v
```

Tests build throwaway git repositories and a fake Ollama server; no network needed.

## License

MIT
