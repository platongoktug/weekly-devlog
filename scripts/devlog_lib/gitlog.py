"""Read commits from local git repositories (no network, no token)."""
import os
import re
import subprocess
from collections import Counter

RS, US, END = "\x1e", "\x1f", "\x1d"
_FORMAT = RS + US.join(["%H", "%an", "%ae", "%aI", "%P", "%s", "%b"]) + END

CATEGORY_WORDS = [
    ("fix", ("fix", "bug", "hotfix", "patch", "correct", "düzelt")),
    ("tests", ("test", "tests", "ci", "lint")),
    ("docs", ("doc", "readme", "changelog", "comment", "guide")),
    ("remove", ("remove", "delete", "drop", "clean", "sil")),
    ("refactor", ("refactor", "rename", "move", "restructure", "polish", "tidy")),
    ("feature", ("add", "new", "implement", "introduce", "support", "create", "build",
                 "run", "enable", "ekle")),
]


class GitError(Exception):
    pass


def is_git_repo(path):
    return os.path.isdir(os.path.join(path, ".git")) or os.path.isfile(os.path.join(path, ".git"))


def _git(path, *args):
    cmd = ["git", "-c", "i18n.logOutputEncoding=UTF-8", "-C", path] + list(args)
    try:
        out = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    except FileNotFoundError:
        raise GitError("git was not found. Install Git: https://git-scm.com/downloads")
    except subprocess.TimeoutExpired:
        raise GitError("git timed out in " + path)
    if out.returncode != 0:
        raise GitError(out.stderr.decode("utf-8", "replace").strip() or "git failed in " + path)
    return out.stdout.decode("utf-8", "replace")


def fetch(path):
    _git(path, "fetch", "--all", "--quiet", "--prune")


def categorize(subject):
    s = subject.lower()
    if s.startswith("merge pull request") or s.startswith("merge branch"):
        return "merge"
    # Conventional commits: "feat:", "fix(scope):"
    head = s.split(":", 1)[0] if ":" in s[:20] else ""
    conv = {"feat": "feature", "fix": "fix", "docs": "docs", "test": "tests", "ci": "tests",
            "refactor": "refactor", "chore": "refactor", "perf": "refactor", "style": "refactor"}
    for key, cat in conv.items():
        if head.startswith(key):
            return cat
    # "Area: what changed" style: judge the part after the colon
    if ":" in s[:40]:
        s = s.split(":", 1)[1].strip()
    first = s.split()[0] if s.split() else ""
    for cat, words in CATEGORY_WORDS:
        if any(first == w or first.startswith(w) and len(w) > 2 for w in words):
            return cat
    tokens = set(re.findall(r"[a-zçğıöşü]+", s))
    for cat, words in CATEGORY_WORDS:
        if any(w in tokens or (w + "s") in tokens or (w + "es") in tokens for w in words if len(w) > 2):
            return cat
    return "other"


def topic(subject):
    """'Admin: read-only list' -> 'Admin'; conventional 'feat(ui): x' -> 'ui'."""
    m = re.match(r"^\s*[a-z]+\(([^)]{1,30})\)!?:", subject)
    if m:
        return m.group(1)
    m = re.match(r"^\s*([^:]{2,30}):\s+\S", subject)
    if m and not re.match(r"^(feat|fix|docs|test|ci|chore|refactor|perf|style)$", m.group(1).lower()):
        return m.group(1).strip()
    return None


GENERATED = re.compile(
    r"(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|Cargo\.lock|"
    r"composer\.lock|Gemfile\.lock|go\.sum)$|\.min\.(js|css)$|\.map$|"
    r"(^|/)(dist|build|vendor|node_modules|__snapshots__)/")
BIG_FILE_LINES = 3000


def is_data_change(fname, added, deleted, ignore=()):
    import fnmatch
    f = fname.replace("\\", "/")
    if GENERATED.search(f) or any(fnmatch.fnmatch(f, g) for g in ignore):
        return True
    return added + deleted > BIG_FILE_LINES


def _area(filename):
    filename = filename.replace("\\", "/")
    # Renames in numstat: "src/{old => new}/x.py" or "old.py => new.py"
    filename = re.sub(r"\{[^{}]*? => ([^{}]*)\}", r"\1", filename)
    if " => " in filename:
        filename = filename.split(" => ")[-1]
    filename = filename.replace("//", "/")
    parts = [p for p in filename.split("/") if p]
    if len(parts) <= 1:
        return "(root)"
    return parts[0] + "/"


def parse_log(text):
    commits = []
    for record in text.split(RS):
        if not record.strip():
            continue
        if END not in record:
            continue
        header, stats = record.split(END, 1)
        fields = header.split(US)
        if len(fields) < 7:
            continue
        sha, name, email, date, parents, subject, body = fields[:7]
        files = []
        for line in stats.strip().splitlines():
            cols = line.split("\t")
            if len(cols) != 3:
                continue
            a, d, fname = cols
            files.append((fname, int(a) if a.isdigit() else 0, int(d) if d.isdigit() else 0))
        commits.append({
            "sha": sha, "author": name, "email": email, "date": date,
            "subject": subject.strip(), "body": body.strip(),
            "merge": len(parents.split()) > 1,
            "numstat": files, "files": [f for f, _, _ in files],
            "category": categorize(subject), "topic": topic(subject),
        })
    return commits


def author_matches(commit, authors):
    if not authors:
        return True
    hay = (commit["author"].lower(), commit["email"].lower())
    return any(a.strip().lower() in hay for a in authors)


def read_commits(path, since, until, authors=None):
    """Commits on any local or remote-tracking branch in [since, until] by the given authors."""
    if not is_git_repo(path):
        raise GitError("not a git repository: " + path)
    text = _git(path, "log", "--branches", "--remotes", "--tags", "--numstat",
                "--date=iso-strict", "--since=" + since, "--until=" + until,
                "--pretty=format:" + _FORMAT)
    seen, out = set(), []
    for c in parse_log(text):
        if c["sha"] in seen or not author_matches(c, authors):
            continue
        seen.add(c["sha"])
        out.append(c)
    out.sort(key=lambda c: c["date"])
    return out


def summarize_repo(commits, ignore=()):
    work = [c for c in commits if not c["merge"]]
    merges = [c for c in commits if c["merge"]]
    areas, topics = Counter(), Counter()
    added = deleted = data_lines = 0
    for c in work:
        if c.get("topic"):
            topics[c["topic"]] += 1
        for f, a, d in c["numstat"]:
            if is_data_change(f, a, d, ignore):
                data_lines += a + d
                continue
            added += a
            deleted += d
            areas[_area(f)] += 1
    return {
        "commits": len(work),
        "merged_prs": sum(1 for c in merges if c["subject"].lower().startswith("merge pull request")),
        "added": added,
        "deleted": deleted,
        "data_lines": data_lines,
        "topics": [t for t, _ in topics.most_common(6)],
        "files": len({f for c in work for f, _, _ in c["numstat"]}),
        "days": sorted({c["date"][:10] for c in work}),
        "areas": [a for a, _ in areas.most_common(5)],
        "categories": dict(Counter(c["category"] for c in work)),
    }


def discover_repos(root, depth=2):
    """Find git repositories under root (root itself and up to `depth` levels below)."""
    found = []
    root = os.path.abspath(os.path.expanduser(root))
    if is_git_repo(root):
        return [root]

    def walk(path, level):
        try:
            entries = sorted(os.listdir(path))
        except OSError:
            return
        for name in entries:
            if name.startswith(".") or name in ("node_modules", "venv", ".venv", "__pycache__"):
                continue
            full = os.path.join(path, name)
            if not os.path.isdir(full):
                continue
            if is_git_repo(full):
                found.append(full)
            elif level < depth:
                walk(full, level + 1)

    walk(root, 1)
    return found


def recent_authors(path, limit=200):
    try:
        text = _git(path, "log", "--branches", "-n", str(limit), "--pretty=format:%an" + US + "%ae")
    except GitError:
        return []
    return [tuple(line.split(US)) for line in text.splitlines() if US in line]
