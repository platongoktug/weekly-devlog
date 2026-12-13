#!/usr/bin/env python3
"""weekly-devlog: turn this week's git commits into a progress update, CV bullets and a
short summary. Reads local repositories only; uses a local Ollama model if one is running.

  python scripts/devlog.py init --scan C:\\Users\\me\\Projects   # first run: writes devlog.json
  python scripts/devlog.py                                       # last 7 days
  python scripts/devlog.py --week last --open                    # last Monday–Sunday, open page
  python scripts/devlog.py --since 2026-12-01 --until 2026-12-07 --no-ai
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import webbrowser
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from devlog_lib import config as cfgmod  # noqa: E402
from devlog_lib import gitlog, render, writer  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CONFIG = os.path.join(ROOT, "devlog.json")


def log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------- build

def build(cfg, start, end, use_ai=True, only_report=None, do_fetch=False, echo=log):
    since, until = cfgmod.git_range(start, end)
    warnings = []

    # 1. Read every repo once.
    data = {}
    for rid, repo in cfg["repos"].items():
        try:
            if do_fetch or repo.get("fetch", cfg["fetch"]):
                try:
                    gitlog.fetch(repo["path"])
                except gitlog.GitError as exc:
                    warnings.append("%s: fetch failed (%s), using local history" % (repo["name"], exc))
            commits = gitlog.read_commits(repo["path"], since, until, None)
        except gitlog.GitError as exc:
            warnings.append("%s: %s" % (repo["name"], exc))
            continue
        data[rid] = {"id": rid, "name": repo["name"], "description": repo.get("description", ""),
                     "all_commits": commits}
        mine = [c for c in commits if gitlog.author_matches(c, cfg["authors"]) and not c["merge"]]
        echo("  %-28s %3d commits" % (repo["name"], len(mine)))

    # 2. Is a model available?
    model = None
    if use_ai and cfg["ollama"].get("enabled", True):
        names = writer.ollama_available(cfg["ollama"]["url"])
        wanted = cfg["ollama"]["model"]
        if names is None:
            warnings.append("Ollama is not running, texts were written from templates "
                            "(start Ollama for natural wording)")
        else:
            model = writer.pick_model(wanted, names)
            if model is None:
                warnings.append("Ollama model '%s' is not installed (run: ollama pull %s); "
                                "texts were written from templates" % (wanted, wanted))
            elif model != wanted:
                warnings.append("Ollama model '%s' is not installed, used '%s' instead (set "
                                "\"model\" in devlog.json to keep it)" % (wanted, model))

    # 3. Each report.
    reports = []
    for rep in cfg["reports"]:
        if only_report and rep["id"] != only_report:
            continue
        authors = rep["authors"] if "authors" in rep else cfg["authors"]
        notes = cfgmod.read_notes(rep["notes_file"] if rep.get("notes_file") else cfg["notes_file"])
        active = []
        for r in cfgmod.report_repo_ids(cfg, rep):
            if r not in data:
                continue
            commits = [c for c in data[r]["all_commits"] if gitlog.author_matches(c, authors)]
            summary = gitlog.summarize_repo(commits, cfg["repos"][r].get("ignore", ()))
            if summary["commits"] > 0:
                active.append(dict(data[r], commits=commits, summary=summary))
        entry = {"id": rep["id"], "heading": writer.heading(rep, start, end, "en"),
                 "texts": [], "stats": None}
        if active:
            facts = writer.build_facts(rep, active, notes, start, end)
            wrote_with = set()
            for out in rep["outputs"]:
                kind, _, lang = out.partition(":")
                lang = lang or "en"
                text = None
                if model:
                    echo("  writing %s / %s with %s …" % (rep["id"], out, model))
                    try:
                        text = writer.ollama_generate(cfg["ollama"]["url"], model,
                                                      writer.make_prompt(kind, lang, facts),
                                                      cfg["ollama"].get("timeout", 240))
                        wrote_with.add(model)
                    except writer.OllamaError as exc:
                        warnings.append("%s %s: model failed (%s), used template" % (rep["id"], out, exc))
                if text is None:
                    text = writer.template(kind, lang, rep, active, notes, start, end)
                    wrote_with.add("template")
                entry["texts"].append({"kind": kind, "lang": lang,
                                       "title": writer.TITLES[(kind, lang)], "text": text})
            entry["stats"] = {
                "commits": sum(r["summary"]["commits"] for r in active),
                "prs": sum(r["summary"]["merged_prs"] for r in active),
                "added": sum(r["summary"]["added"] for r in active),
                "removed": sum(r["summary"]["deleted"] for r in active),
                "data_lines": sum(r["summary"]["data_lines"] for r in active),
                "days": len({d for r in active for d in r["summary"]["days"]}),
                "writer": " + ".join(sorted(wrote_with)),
            }
        reports.append(entry)
    if only_report and not reports:
        raise cfgmod.ConfigError('no report with id "%s"' % only_report)
    return {"start": start, "end": end, "reports": reports, "warnings": warnings,
            "repos": {k: {"name": v["name"]} for k, v in data.items()}}


# ---------------------------------------------------------------- init

def _git_identity():
    out = []
    for key in ("user.name", "user.email"):
        try:
            r = subprocess.run(["git", "config", "--global", key], stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, timeout=10)
            v = r.stdout.decode("utf-8", "replace").strip()
            if v:
                out.append(v)
        except (OSError, subprocess.SubprocessError):
            pass
    return out


def init(scan_dir, config_path, assume_yes=False):
    if os.path.exists(config_path):
        log("devlog.json already exists: %s (delete it to start over)" % config_path)
        return 1
    if not scan_dir and not assume_yes:
        log("Which folder holds your projects? (e.g. C:\\Users\\you\\Documents\\GitHub)")
        log("Projelerinin bulunduğu klasör hangisi? (ör. C:\\Users\\sen\\Documents\\GitHub)")
        scan_dir = input("> ").strip().strip('"')
    if not scan_dir or not os.path.isdir(os.path.expanduser(scan_dir)):
        log("Folder not found / klasör bulunamadı: %s" % scan_dir)
        return 1
    repos = gitlog.discover_repos(scan_dir)
    if not repos:
        log("No git repositories found under %s" % scan_dir)
        return 1
    log("Found %d repositories:" % len(repos))
    for p in repos:
        log("  - " + p)

    counts = Counter()
    for p in repos:
        for name, email in gitlog.recent_authors(p):
            counts[name] += 1
            counts[email] += 1
    identity = _git_identity()
    names = [n for n, _ in counts.most_common(12)]
    default = [n for n in names if n in identity] or names[:1]
    authors = default
    if not assume_yes and names:
        log("\nWhich of these are you? Type numbers separated by commas, Enter = %s" % ", ".join(default))
        log("Hangileri sensin? Virgülle numara yaz, Enter = önerilen")
        for i, n in enumerate(names, 1):
            log("  %2d. %s" % (i, n))
        ans = input("> ").strip()
        if ans:
            picked = []
            for tok in ans.replace(" ", "").split(","):
                if tok.isdigit() and 1 <= int(tok) <= len(names):
                    picked.append(names[int(tok) - 1])
            authors = picked or default

    base = os.path.dirname(os.path.abspath(config_path))
    repo_cfg = {}
    for p in repos:
        rid = os.path.basename(p)
        while rid in repo_cfg:
            rid += "_"
        repo_cfg[rid] = {"path": p, "name": os.path.basename(p)}
    cfg = {
        "authors": authors,
        "repos": repo_cfg,
        "reports": [
            {"id": "weekly", "title": "Weekly progress", "repos": "all",
             "outputs": ["progress:en", "cv:en", "summary:tr"]},
        ],
        "ollama": {"enabled": True, "url": "http://127.0.0.1:11434", "model": "qwen2.5:7b"},
        "fetch": False,
        "output_dir": "reports",
        "notes_file": "notes.txt",
    }
    with open(config_path, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    notes = os.path.join(base, "notes.txt")
    if not os.path.exists(notes):
        with open(notes, "w", encoding="utf-8") as fh:
            fh.write(NOTES_TEMPLATE)
    log("\nWrote %s and notes.txt. Edit them any time (see README)." % config_path)
    return 0


NOTES_TEMPLATE = """# Optional. Things git can't know: plans and blockers. Lines starting with # are ignored.
# İsteğe bağlı: git'in bilemeyeceği şeyler. Türkçe başlıklar da olur (Sonraki: / Engeller: / Notlar:).

Next:

Blockers:

Notes:
"""


# ---------------------------------------------------------------- main

def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")  # old Windows consoles
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Weekly progress texts from your git commits.")
    sub = ap.add_subparsers(dest="cmd")
    pi = sub.add_parser("init", help="find your repositories and write devlog.json")
    pi.add_argument("--scan", help="folder that contains your projects")
    pi.add_argument("--yes", action="store_true", help="no questions, use defaults")
    pi.add_argument("--config", default=DEFAULT_CONFIG)

    ap.add_argument("--config", default=DEFAULT_CONFIG, help="path to devlog.json")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--days", type=int, default=7, help="last N days including today (default 7)")
    g.add_argument("--week", choices=["this", "last"], help="calendar week, Monday–Sunday")
    g.add_argument("--since", help="start date YYYY-MM-DD")
    ap.add_argument("--until", help="end date YYYY-MM-DD (with --since)")
    ap.add_argument("--report", help="only this report id")
    ap.add_argument("--no-ai", action="store_true", help="templates only, do not call Ollama")
    ap.add_argument("--fetch", action="store_true", help="git fetch every repo first")
    ap.add_argument("--open", action="store_true", help="open the HTML page when done")
    ap.add_argument("--json", action="store_true", help="also print the raw facts as JSON")
    args = ap.parse_args(argv)

    if args.cmd == "init":
        return init(args.scan, args.config, args.yes)

    try:
        cfg = cfgmod.load(args.config)
        start, end = cfgmod.period(days=args.days, week=args.week, since=args.since, until=args.until)
    except (cfgmod.ConfigError, ValueError) as exc:
        log("Error: %s" % exc)
        if not os.path.exists(args.config):
            log("Run first:  python scripts/devlog.py init")
        return 2

    log("weekly-devlog · %s → %s" % (start.isoformat(), end.isoformat()))
    try:
        result = build(cfg, start, end, use_ai=not args.no_ai, only_report=args.report,
                       do_fetch=args.fetch)
    except cfgmod.ConfigError as exc:
        log("Error: %s" % exc)
        return 2
    md_path, html_path = render.write(result, cfg["output_dir"])
    for w in result["warnings"]:
        log("! " + w)
    log("Saved:\n  %s\n  %s" % (md_path, html_path))
    if args.json:
        print(json.dumps(result, default=str, ensure_ascii=False, indent=2))
    if args.open:
        webbrowser.open("file:///" + html_path.replace("\\", "/").lstrip("/"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
