"""Turn commit facts into texts: with a local Ollama model when available, otherwise with
plain templates. The model only rewrites the facts it is given; it never sees anything else."""
import json
import re
import urllib.error
import urllib.request

from .config import period_label

# ---------------------------------------------------------------- facts

def build_facts(report, repos_data, notes, start, end):
    """repos_data: list of {"id","name","summary","commits"} for repos with activity."""
    projects = []
    for r in repos_data:
        work = [c for c in r["commits"] if not c["merge"]]
        projects.append({
            "project": r["name"],
            "description": r.get("description", ""),
            "commits": r["summary"]["commits"],
            "merged_pull_requests": r["summary"]["merged_prs"],
            "lines_added": r["summary"]["added"],
            "lines_removed": r["summary"]["deleted"],
            "main_areas": r["summary"]["areas"],
            "topics": r["summary"]["topics"],
            "commit_messages": [
                c["subject"] + ((" — " + _first_line(c["body"])) if c["body"] else "")
                for c in work
            ][:60],
        })
    return {
        "report": report["title"],
        "period": "%s to %s" % (start.isoformat(), end.isoformat()),
        "projects": projects,
        "authors_notes": notes,
    }


def _first_line(text):
    for line in text.splitlines():
        line = line.strip()
        if line and not line.lower().startswith(("co-authored-by", "signed-off-by")):
            return line[:160]
    return ""


# ---------------------------------------------------------------- prompts

_RULES = (
    "Rules: Use ONLY the facts in the JSON. Do not invent features, numbers, people, dates, "
    "results or plans. If a section has no facts, write the fallback text given. "
    "Merge small related commits into one point. Write plain Markdown, no preamble, no closing remark."
)

PROMPTS = {
    ("progress", "en"): (
        "Write a weekly progress update in English for a project manager or mentor.\n"
        "Format exactly:\n"
        "**Summary:** one or two sentences.\n\n"
        "**Done this week**\n- bullet points, grouped by project if there is more than one "
        "(use '### Project name' headings then)\n\n"
        "**Next steps**\n- from authors_notes.next, else '- To be confirmed.'\n\n"
        "**Blockers**\n- from authors_notes.blockers, else '- None.'\n"
    ),
    ("progress", "tr"): (
        "Write a weekly progress update in Turkish for a project manager or mentor. "
        "Keep technical terms (commit, pull request, CI) as they are.\n"
        "Format exactly:\n"
        "**Özet:** bir iki cümle.\n\n"
        "**Bu hafta yapılanlar**\n- maddeler (birden fazla proje varsa '### Proje adı' başlıkları)\n\n"
        "**Sonraki adımlar**\n- authors_notes.next içinden, yoksa '- Netleşecek.'\n\n"
        "**Engeller**\n- authors_notes.blockers içinden, yoksa '- Yok.'\n"
    ),
    ("cv", "en"): (
        "Write 2 to 4 short CV / LinkedIn style bullet points in English describing what was "
        "built or improved this period. Start each with a strong past-tense verb (Built, Added, "
        "Improved, Automated...). One line each. No numbers that are not in the facts. "
        "No hype words like 'cutting-edge' or 'revolutionary'.\n"
    ),
    ("cv", "tr"): (
        "Write 2 to 4 short CV / LinkedIn style bullet points in Turkish describing what was "
        "built or improved this period. Each starts with what was done (…geliştirdim, …ekledim). "
        "One line each. No hype words.\n"
    ),
    ("summary", "en"): (
        "Write a short plain-English summary (3 to 5 sentences) of this period's work for the "
        "author's own records: what moved forward in each project and what is still open "
        "(from authors_notes). No bullet points.\n"
    ),
    ("summary", "tr"): (
        "Bu dönemde yapılan işlerin kısa bir Türkçe özetini yaz (3–5 cümle), yazarın kendi "
        "kaydı için: her projede ne ilerledi, ne açık kaldı (authors_notes'tan). Madde işareti "
        "kullanma, akıcı ve sade Türkçe yaz. Teknik terimleri (commit, pull request) olduğu "
        "gibi bırakabilirsin.\n"
    ),
}


def make_prompt(kind, lang, facts):
    return PROMPTS[(kind, lang)] + "\n" + _RULES + "\n\nFacts (JSON):\n" + json.dumps(
        facts, ensure_ascii=False, indent=1)


# ---------------------------------------------------------------- ollama

class OllamaError(Exception):
    pass


def ollama_available(url, timeout=3):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/tags", timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return [m.get("name", "") for m in data.get("models", [])]
    except (urllib.error.URLError, OSError, ValueError):
        return None


def pick_model(wanted, installed):
    """The configured model if installed; else another size of the same family
    (qwen2.5:14b for qwen2.5:7b); else any Qwen model; else None."""
    if not installed:
        return None
    if wanted in installed:
        return wanted
    base = wanted.split(":")[0]
    for name in installed:
        if name.split(":")[0] == base:
            return name
    for name in installed:
        if name.lower().startswith("qwen"):
            return name
    return None


_PREAMBLE = re.compile(
    r"^(here is|here's|here are|sure[,!.]|certainly[,!.]|below is|i've written|i have written|"
    r"işte|elbette|tabii|aşağıda)\b[^\n]*\n+", re.IGNORECASE)
_CLOSING = re.compile(
    r"\n+(let me know|feel free|i hope this|hope this helps|başka bir|umarım)[^\n]*$", re.IGNORECASE)


def clean_model_text(text):
    """Drop a chatty first or last line and code fences the model may wrap around the text."""
    text = text.strip()
    if "</think>" in text:
        text = text.split("</think>", 1)[1].strip()
    text = _PREAMBLE.sub("", text, count=1).strip()
    text = _CLOSING.sub("", text).strip()
    if text.startswith("```") and text.endswith("```"):
        text = text.strip("`").strip()
        if text.split("\n", 1)[0].strip().lower() in ("markdown", "md", "text"):
            text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.strip()
    return text


def ollama_generate(url, model, prompt, timeout=240):
    body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": "You turn git commit facts into clear, honest "
                                          "progress texts. You never add facts."},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        "options": {"temperature": 0.2},
    }).encode("utf-8")
    req = urllib.request.Request(url.rstrip("/") + "/api/chat", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise OllamaError(str(exc))
    text = clean_model_text((data.get("message") or {}).get("content", ""))
    if not text:
        raise OllamaError("empty answer from the model")
    return text


# ---------------------------------------------------------------- templates (no model)

_CAT_EN = {"feature": "new features", "fix": "fixes", "docs": "documentation",
           "tests": "tests and CI", "refactor": "clean-up and refactoring",
           "remove": "removals", "other": "other changes"}
_CAT_TR = {"feature": "yeni özellik", "fix": "hata düzeltme", "docs": "dokümantasyon",
           "tests": "test ve CI", "refactor": "düzenleme", "remove": "kaldırma",
           "other": "diğer"}


def _num(n):
    return "{:,}".format(n)


def _top_cats(cats, table, k=3):
    items = sorted(cats.items(), key=lambda kv: -kv[1])
    named = [c for c, _ in items if c != "other"] or [c for c, _ in items]
    return [table.get(c, c) for c in named[:k]]


def _bullets(items, fallback):
    return "\n".join("- " + i for i in items) if items else "- " + fallback


def template(kind, lang, report, repos_data, notes, start, end):
    total = sum(r["summary"]["commits"] for r in repos_data)
    prs = sum(r["summary"]["merged_prs"] for r in repos_data)
    added = sum(r["summary"]["added"] for r in repos_data)
    removed = sum(r["summary"]["deleted"] for r in repos_data)
    days = len({d for r in repos_data for d in r["summary"]["days"]})
    names = ", ".join(r["name"] for r in repos_data)
    multi = len(repos_data) > 1

    def done_list(tr=False):
        parts = []
        for r in repos_data:
            subjects = [c["subject"] for c in r["commits"] if not c["merge"]]
            lines = "\n".join("- " + s for s in subjects[:25])
            if len(subjects) > 25:
                more = len(subjects) - 25
                lines += "\n- " + (("…ve %d commit daha" % more) if tr else ("…and %d more commits" % more))
            parts.append(("### %s\n%s" % (r["name"], lines)) if multi else lines)
        return "\n\n".join(parts)

    if kind == "progress" and lang == "en":
        pr_txt = ", %d pull request%s merged" % (prs, "" if prs == 1 else "s") if prs else ""
        return (
            "**Summary:** %d commit%s across %s%s; %s lines added, %s removed, active on %d day%s.\n\n"
            "**Done this week**\n%s\n\n**Next steps**\n%s\n\n**Blockers**\n%s\n"
        ) % (total, "" if total == 1 else "s", names, pr_txt, _num(added), _num(removed),
             days, "" if days == 1 else "s", done_list(),
             _bullets(notes["next"], "To be confirmed."), _bullets(notes["blockers"], "None."))
    if kind == "progress" and lang == "tr":
        pr_txt = ", %d pull request birleştirildi" % prs if prs else ""
        return (
            "**Özet:** %s üzerinde %d commit%s; %s satır eklendi, %s satır silindi, %d gün aktif.\n\n"
            "**Bu hafta yapılanlar**\n%s\n\n**Sonraki adımlar**\n%s\n\n**Engeller**\n%s\n"
        ) % (names, total, pr_txt, _num(added), _num(removed), days, done_list(tr=True),
             _bullets(notes["next"], "Netleşecek."), _bullets(notes["blockers"], "Yok."))
    if kind == "cv":
        lines = []
        for r in repos_data:
            s = r["summary"]
            table = _CAT_TR if lang == "tr" else _CAT_EN
            cats = ", ".join(_top_cats(s["categories"], table))
            if s.get("topics"):
                cats = ", ".join(s["topics"][:4])
            areas = ", ".join(a for a in s["areas"][:3] if a != "(root)")
            if lang == "tr":
                lines.append("%s: %d commit; %s%s" % (
                    r["name"], s["commits"], cats, (" (alanlar: %s)" % areas) if areas else ""))
            else:
                lines.append("%s: %d commits on %s%s" % (
                    r["name"], s["commits"], cats, (" (areas: %s)" % areas) if areas else ""))
        return "\n".join("- " + l for l in lines)
    if kind == "summary":
        if lang == "tr":
            parts = ["%s ile %s arasında %s üzerinde %d commit yapıldı." % (
                start.isoformat(), end.isoformat(), names, total)]
            for r in repos_data:
                latest = [c["subject"] for c in r["commits"] if not c["merge"]][-2:]
                parts.append("%s tarafında son işler: %s." % (r["name"], "; ".join(latest)))
            if notes["next"]:
                parts.append("Sırada: %s." % "; ".join(notes["next"]))
            if notes["blockers"]:
                parts.append("Açık engeller: %s." % "; ".join(notes["blockers"]))
            return " ".join(parts)
        parts = ["Between %s and %s there were %d commits across %s." % (
            start.isoformat(), end.isoformat(), total, names)]
        for r in repos_data:
            latest = [c["subject"] for c in r["commits"] if not c["merge"]][-2:]
            parts.append("Latest in %s: %s." % (r["name"], "; ".join(latest)))
        if notes["next"]:
            parts.append("Next: %s." % "; ".join(notes["next"]))
        if notes["blockers"]:
            parts.append("Open blockers: %s." % "; ".join(notes["blockers"]))
        return " ".join(parts)
    raise ValueError("unknown output %s:%s" % (kind, lang))


TITLES = {
    ("progress", "en"): "Progress update (English)",
    ("progress", "tr"): "İlerleme raporu (Türkçe)",
    ("cv", "en"): "CV / LinkedIn bullets (English)",
    ("cv", "tr"): "CV / LinkedIn maddeleri (Türkçe)",
    ("summary", "en"): "Short summary (English)",
    ("summary", "tr"): "Kısa özet (Türkçe)",
}


def heading(report, start, end, lang):
    return "%s — %s" % (report["title"], period_label(start, end, lang))
