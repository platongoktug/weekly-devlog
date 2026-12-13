"""Config file (devlog.json), report periods and the notes file."""
import datetime as dt
import json
import os
import re

OUTPUT_KINDS = ("progress", "cv", "summary")
LANGS = ("en", "tr")

DEFAULTS = {
    "authors": [],
    "fetch": False,
    "output_dir": "reports",
    "notes_file": "notes.txt",
    "ollama": {"enabled": True, "url": "http://127.0.0.1:11434", "model": "qwen2.5:7b",
               "timeout": 240},
    "repos": {},
    "reports": [],
}


class ConfigError(Exception):
    pass


def load(path):
    if not os.path.isfile(path):
        raise ConfigError("config not found: " + path)
    with open(path, encoding="utf-8") as fh:
        try:
            raw = json.load(fh)
        except ValueError as exc:
            raise ConfigError("devlog.json is not valid JSON: %s" % exc)
    cfg = json.loads(json.dumps(DEFAULTS))
    for key, value in raw.items():
        if key == "ollama" and isinstance(value, dict):
            cfg["ollama"].update(value)
        else:
            cfg[key] = value
    base = os.path.dirname(os.path.abspath(path))
    cfg["_base"] = base
    validate(cfg)
    for repo in cfg["repos"].values():
        repo["path"] = os.path.normpath(os.path.join(base, os.path.expanduser(repo["path"])))
        repo.setdefault("name", os.path.basename(repo["path"]))
    cfg["output_dir"] = os.path.join(base, cfg["output_dir"])
    cfg["notes_file"] = os.path.join(base, cfg["notes_file"])
    for rep in cfg["reports"]:
        if rep.get("notes_file"):
            rep["notes_file"] = os.path.join(base, rep["notes_file"])
    return cfg


def validate(cfg):
    if not isinstance(cfg["repos"], dict) or not cfg["repos"]:
        raise ConfigError('"repos" must list at least one repository')
    for rid, repo in cfg["repos"].items():
        if not isinstance(repo, dict) or "path" not in repo:
            raise ConfigError('repo "%s" needs a "path"' % rid)
    if not cfg["reports"]:
        cfg["reports"] = [{"id": "weekly", "title": "Weekly progress", "repos": "all",
                           "outputs": ["progress:en", "cv:en", "summary:tr"]}]
    for rep in cfg["reports"]:
        if "id" not in rep:
            raise ConfigError("every report needs an \"id\"")
        rep.setdefault("title", rep["id"])
        rep.setdefault("repos", "all")
        rep.setdefault("outputs", ["progress:en"])
        if "authors" in rep and not isinstance(rep["authors"], list):
            raise ConfigError('report "%s": "authors" must be a list ([] = everyone)' % rep["id"])
        if rep["repos"] != "all":
            for rid in rep["repos"]:
                if rid not in cfg["repos"]:
                    raise ConfigError('report "%s" uses unknown repo "%s"' % (rep["id"], rid))
        for out in rep["outputs"]:
            kind, _, lang = out.partition(":")
            if kind not in OUTPUT_KINDS or (lang or "en") not in LANGS:
                raise ConfigError('report "%s": unknown output "%s" (use e.g. progress:en, '
                                  'cv:en, summary:tr)' % (rep["id"], out))


def report_repo_ids(cfg, report):
    return list(cfg["repos"]) if report["repos"] == "all" else list(report["repos"])


# ---------------------------------------------------------------- periods

def period(days=None, week=None, since=None, until=None, today=None):
    """Return (start_date, end_date) inclusive, as datetime.date."""
    today = today or dt.date.today()
    if since:
        start = dt.date.fromisoformat(since)
        end = dt.date.fromisoformat(until) if until else today
    elif week in ("this", "last"):
        monday = today - dt.timedelta(days=today.weekday())
        if week == "last":
            monday -= dt.timedelta(days=7)
        start, end = monday, monday + dt.timedelta(days=6)
        end = min(end, today)
    else:
        n = int(days or 7)
        start, end = today - dt.timedelta(days=n - 1), today
    if start > end:
        raise ConfigError("start date is after end date")
    return start, end


def git_range(start, end):
    return start.isoformat() + "T00:00:00", end.isoformat() + "T23:59:59"


def period_label(start, end, lang="en"):
    months_en = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    months_tr = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
    m = months_tr if lang == "tr" else months_en
    if start.year == end.year and start.month == end.month:
        return "%d–%d %s %d" % (start.day, end.day, m[end.month - 1], end.year)
    return "%d %s – %d %s %d" % (start.day, m[start.month - 1], end.day, m[end.month - 1], end.year)


# ---------------------------------------------------------------- notes

_SECTION_NAMES = {
    "next": ("next", "plan", "sonraki", "planlanan", "gelecek hafta"),
    "blockers": ("blockers", "blocker", "blocked", "engeller", "engel", "sorunlar"),
    "notes": ("notes", "note", "notlar", "not"),
}


def read_notes(path):
    """Plain-text notes: lines under 'Next:', 'Blockers:' and 'Notes:' headings
    (Turkish 'Sonraki:', 'Engeller:', 'Notlar:' also work). Lines starting with # are ignored."""
    result = {"next": [], "blockers": [], "notes": []}
    if not path or not os.path.isfile(path):
        return result
    current = "notes"
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            m = re.match(r"^([^:\-*•]{2,25}):\s*(.*)$", line)
            if m:
                head = m.group(1).strip().lower()
                for key, names in _SECTION_NAMES.items():
                    if head in names:
                        current = key
                        if m.group(2):
                            result[current].append(m.group(2).strip())
                        break
                else:
                    result[current].append(line)
                continue
            result[current].append(line.lstrip("-*• ").strip())
    return result
