import datetime as dt
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))

import devlog  # noqa: E402
from devlog_lib import config as cfgmod  # noqa: E402
from devlog_lib import gitlog, render, writer  # noqa: E402


def git(repo, *args, env=None):
    e = dict(os.environ)
    e.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})
    if env:
        e.update(env)
    subprocess.run(["git", "-C", repo] + list(args), check=True, env=e,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def commit(repo, filename, content, message, author="Ada Dev", email="ada@example.com",
           date="2026-12-08T10:00:00"):
    path = os.path.join(repo, filename)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
    git(repo, "add", "-A")
    env = {"GIT_AUTHOR_NAME": author, "GIT_AUTHOR_EMAIL": email, "GIT_AUTHOR_DATE": date,
           "GIT_COMMITTER_NAME": author, "GIT_COMMITTER_EMAIL": email, "GIT_COMMITTER_DATE": date}
    git(repo, "-c", "commit.gpgsign=false", "commit", "-q", "-m", message, env=env)


class RepoCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.repo = os.path.join(self.tmp, "projects", "alpha")
        os.makedirs(self.repo)
        git(self.repo, "init", "-q", "-b", "main")
        commit(self.repo, "README.md", "a\n", "Initial commit", date="2026-11-01T10:00:00")
        commit(self.repo, "src/app.py", "x = 1\ny = 2\n", "Add login form", date="2026-12-08T10:00:00")
        commit(self.repo, "src/app.py", "x = 1\ny = 3\n", "Fix login redirect\n\nBody line",
               date="2026-12-09T11:00:00")
        commit(self.repo, "docs/guide.md", "g\n", "Add guide", author="Other Person",
               email="other@example.com", date="2026-12-09T12:00:00")
        git(self.repo, "mv", "src", "lib")
        commit(self.repo, "lib/new.py", "n\n", "Move src to lib", date="2026-12-10T09:00:00")
        self.cfg_path = os.path.join(self.tmp, "devlog.json")
        with open(self.cfg_path, "w", encoding="utf-8") as fh:
            json.dump({
                "authors": ["Ada Dev"],
                "repos": {"alpha": {"path": "projects/alpha", "name": "Alpha <App>"}},
                "reports": [
                    {"id": "mentor", "title": "Alpha progress", "repos": ["alpha"],
                     "outputs": ["progress:en", "progress:tr"]},
                    {"id": "cv", "repos": "all", "outputs": ["cv:en", "summary:tr"]},
                ],
                "ollama": {"url": "http://127.0.0.1:9"},
            }, fh)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class GitTests(RepoCase):
    def test_reads_only_period_and_author(self):
        commits = gitlog.read_commits(self.repo, "2026-12-07T00:00:00", "2026-12-13T23:59:59",
                                      ["ada dev"])
        self.assertEqual([c["subject"] for c in commits],
                         ["Add login form", "Fix login redirect", "Move src to lib"])
        self.assertEqual(commits[1]["body"], "Body line")
        self.assertEqual(commits[1]["category"], "fix")

    def test_no_author_filter_includes_everyone(self):
        commits = gitlog.read_commits(self.repo, "2026-12-07T00:00:00", "2026-12-13T23:59:59", [])
        self.assertEqual(len(commits), 4)

    def test_summary_and_rename_areas(self):
        commits = gitlog.read_commits(self.repo, "2026-12-07T00:00:00", "2026-12-13T23:59:59",
                                      ["ada@example.com"])
        s = gitlog.summarize_repo(commits)
        self.assertEqual(s["commits"], 3)
        self.assertEqual(s["days"], ["2026-12-08", "2026-12-09", "2026-12-10"])
        self.assertIn("lib/", s["areas"])
        self.assertFalse(any("}" in a or "=>" in a for a in s["areas"]))

    def test_not_a_repo(self):
        with self.assertRaises(gitlog.GitError):
            gitlog.read_commits(self.tmp, "2026-12-01", "2026-12-02")

    def test_discover(self):
        self.assertEqual(gitlog.discover_repos(os.path.join(self.tmp, "projects")), [self.repo])


class PureTests(unittest.TestCase):
    def test_categorize(self):
        self.assertEqual(gitlog.categorize("feat(ui): dark mode"), "feature")
        self.assertEqual(gitlog.categorize("Merge pull request #3 from x/y"), "merge")
        self.assertEqual(gitlog.categorize("Update README with screenshots"), "docs")
        self.assertEqual(gitlog.categorize("Remove stale build output"), "remove")

    def test_scope_style_subjects(self):
        self.assertEqual(gitlog.categorize("Report wording: technical coverage split"), "other")
        self.assertEqual(gitlog.categorize("Admin: add user list"), "feature")
        self.assertEqual(gitlog.categorize("App: fix port file on Windows"), "fix")
        self.assertEqual(gitlog.topic("Admin: read-only list"), "Admin")
        self.assertEqual(gitlog.topic("feat(ui): dark mode"), "ui")
        self.assertIsNone(gitlog.topic("fix: typo"))
        self.assertIsNone(gitlog.topic("Add login form"))

    def test_data_files_not_counted(self):
        c = {"merge": False, "topic": None, "category": "other", "date": "2026-12-08T10:00:00",
             "numstat": [("scanners/data/cve.json", 133703, 186), ("package-lock.json", 900, 10),
                         ("src/a.py", 40, 2), ("data/x.csv", 50, 0)]}
        s = gitlog.summarize_repo([c], ignore=["data/*"])
        self.assertEqual((s["added"], s["deleted"]), (40, 2))
        self.assertEqual(s["data_lines"], 133703 + 186 + 910 + 50)
        self.assertEqual(s["areas"], ["src/"])

    def test_area_renames(self):
        self.assertEqual(gitlog._area("{server => backend}/app.py"), "backend/")
        self.assertEqual(gitlog._area("src/{a => b}/x.py"), "src/")
        self.assertEqual(gitlog._area("old.py => new.py"), "(root)")

    def test_periods(self):
        sun = dt.date(2026, 12, 13)
        self.assertEqual(cfgmod.period(days=7, today=sun), (dt.date(2026, 12, 7), sun))
        self.assertEqual(cfgmod.period(week="last", today=sun),
                         (dt.date(2026, 11, 30), dt.date(2026, 12, 6)))
        self.assertEqual(cfgmod.period(week="this", today=dt.date(2026, 12, 9)),
                         (dt.date(2026, 12, 7), dt.date(2026, 12, 9)))
        with self.assertRaises(cfgmod.ConfigError):
            cfgmod.period(since="2026-12-10", until="2026-12-01")

    def test_period_label(self):
        self.assertEqual(cfgmod.period_label(dt.date(2026, 12, 7), dt.date(2026, 12, 13)),
                         "7–13 Dec 2026")
        self.assertEqual(cfgmod.period_label(dt.date(2026, 11, 30), dt.date(2026, 12, 6), "tr"),
                         "30 Kas – 6 Ara 2026")

    def test_notes_english_and_turkish(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as fh:
            fh.write("# comment\nSonraki:\n- Admin panel\n* Demo prep\nEngeller: DNS waiting\n"
                     "Notes:\nFree text: with colon later\n")
        try:
            n = cfgmod.read_notes(fh.name)
        finally:
            os.unlink(fh.name)
        self.assertEqual(n["next"], ["Admin panel", "Demo prep"])
        self.assertEqual(n["blockers"], ["DNS waiting"])
        self.assertEqual(n["notes"], ["Free text: with colon later"])

    def test_config_validation(self):
        bad = [{"repos": {}}, {"repos": {"a": {}}},
               {"repos": {"a": {"path": "."}}, "reports": [{"id": "x", "repos": ["zz"]}]},
               {"repos": {"a": {"path": "."}}, "reports": [{"id": "x", "outputs": ["poem:en"]}]}]
        for raw in bad:
            cfg = json.loads(json.dumps(cfgmod.DEFAULTS))
            cfg.update(raw)
            with self.assertRaises(cfgmod.ConfigError):
                cfgmod.validate(cfg)


class FakeOllama(http.server.BaseHTTPRequestHandler):
    prompts = []

    def log_message(self, *a):
        pass

    def _send(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    models = ["qwen2.5:7b"]

    def do_GET(self):
        self._send({"models": [{"name": n} for n in FakeOllama.models]})

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeOllama.prompts.append(data["messages"][-1]["content"])
        self._send({"message": {"content": "<think>hmm</think>MODEL TEXT"}})


class BuildTests(RepoCase):
    def test_templates_when_ollama_down(self):
        cfg = cfgmod.load(self.cfg_path)
        start, end = dt.date(2026, 12, 7), dt.date(2026, 12, 13)
        res = devlog.build(cfg, start, end, echo=lambda m: None)
        self.assertTrue(any("Ollama is not running" in w for w in res["warnings"]))
        mentor = res["reports"][0]
        self.assertEqual([t["kind"] + ":" + t["lang"] for t in mentor["texts"]],
                         ["progress:en", "progress:tr"])
        en = mentor["texts"][0]["text"]
        self.assertIn("**Summary:** 3 commits across Alpha <App>", en)
        self.assertIn("- Fix login redirect", en)
        self.assertNotIn("Add guide", en)  # other author
        self.assertIn("- To be confirmed.", en)
        self.assertIn("**Engeller**\n- Yok.", mentor["texts"][1]["text"])
        self.assertEqual(mentor["stats"]["writer"], "template")

    def test_model_used_when_available(self):
        srv = http.server.HTTPServer(("127.0.0.1", 0), FakeOllama)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            cfg = cfgmod.load(self.cfg_path)
            cfg["ollama"]["url"] = "http://127.0.0.1:%d" % srv.server_port
            res = devlog.build(cfg, dt.date(2026, 12, 7), dt.date(2026, 12, 13), only_report="mentor",
                               echo=lambda m: None)
        finally:
            srv.shutdown()
            srv.server_close()
        self.assertEqual(res["warnings"], [])
        self.assertEqual(res["reports"][0]["texts"][0]["text"], "MODEL TEXT")
        self.assertIn('"Fix login redirect — Body line"', FakeOllama.prompts[-1])
        self.assertNotIn("Add guide", FakeOllama.prompts[-1])

    def test_report_level_authors_and_notes(self):
        with open(self.cfg_path, encoding="utf-8") as fh:
            raw = json.load(fh)
        raw["reports"] = [
            {"id": "team", "title": "Team", "repos": ["alpha"], "authors": [],
             "notes_file": "team-notes.txt", "outputs": ["progress:en"]},
            {"id": "me", "title": "Me", "repos": "all", "outputs": ["progress:en"]},
        ]
        with open(self.cfg_path, "w", encoding="utf-8") as fh:
            json.dump(raw, fh)
        with open(os.path.join(self.tmp, "team-notes.txt"), "w", encoding="utf-8") as fh:
            fh.write("Next:\n- Demo on Friday\n")
        with open(os.path.join(self.tmp, "notes.txt"), "w", encoding="utf-8") as fh:
            fh.write("Next:\n- Personal side project\n")
        cfg = cfgmod.load(self.cfg_path)
        res = devlog.build(cfg, dt.date(2026, 12, 7), dt.date(2026, 12, 13), use_ai=False,
                           echo=lambda m: None)
        team, me = res["reports"][0]["texts"][0]["text"], res["reports"][1]["texts"][0]["text"]
        self.assertIn("Add guide", team)            # other author included
        self.assertIn("- Demo on Friday", team)      # its own notes
        self.assertNotIn("Personal side project", team)
        self.assertNotIn("Add guide", me)
        self.assertIn("- Personal side project", me)

    def test_other_qwen_model_is_used(self):
        FakeOllama.models = ["llama3:8b", "qwen2.5:14b"]
        srv = http.server.HTTPServer(("127.0.0.1", 0), FakeOllama)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            cfg = cfgmod.load(self.cfg_path)
            cfg["ollama"]["url"] = "http://127.0.0.1:%d" % srv.server_port
            res = devlog.build(cfg, dt.date(2026, 12, 7), dt.date(2026, 12, 13), only_report="mentor",
                               echo=lambda m: None)
        finally:
            FakeOllama.models = ["qwen2.5:7b"]
            srv.shutdown()
            srv.server_close()
        self.assertIn("used 'qwen2.5:14b' instead", res["warnings"][0])
        self.assertEqual(res["reports"][0]["stats"]["writer"], "qwen2.5:14b")

    def test_empty_period(self):
        cfg = cfgmod.load(self.cfg_path)
        res = devlog.build(cfg, dt.date(2026, 1, 1), dt.date(2026, 1, 7), use_ai=False,
                           echo=lambda m: None)
        self.assertEqual(res["reports"][0]["texts"], [])

    def test_render_escapes_and_writes(self):
        cfg = cfgmod.load(self.cfg_path)
        res = devlog.build(cfg, dt.date(2026, 12, 7), dt.date(2026, 12, 13), use_ai=False,
                           echo=lambda m: None)
        md, page = render.write(res, os.path.join(self.tmp, "out"))
        with open(page, encoding="utf-8") as fh:
            html_text = fh.read()
        self.assertIn("Alpha &lt;App&gt;", html_text)
        self.assertNotIn("Alpha <App>", html_text)
        self.assertTrue(md.endswith("devlog_2026-12-07_2026-12-13.md"))

    def test_cli_and_init(self):
        cfg_path = os.path.join(self.tmp, "new", "devlog.json")
        os.makedirs(os.path.dirname(cfg_path))
        self.assertEqual(devlog.main(["init", "--scan", os.path.join(self.tmp, "projects"),
                                      "--yes", "--config", cfg_path]), 0)
        with open(cfg_path, encoding="utf-8") as fh:
            made = json.load(fh)
        self.assertEqual(list(made["repos"]), ["alpha"])
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "new", "notes.txt")))
        self.assertEqual(devlog.main(["--config", cfg_path, "--since", "2026-12-07",
                                      "--until", "2026-12-13", "--no-ai"]), 0)
        self.assertEqual(devlog.main(["--config", os.path.join(self.tmp, "missing.json")]), 2)


class WriterTests(unittest.TestCase):
    def test_every_output_has_prompt_and_title(self):
        for kind in cfgmod.OUTPUT_KINDS:
            for lang in cfgmod.LANGS:
                self.assertIn((kind, lang), writer.PROMPTS)
                self.assertIn((kind, lang), writer.TITLES)

    def test_pick_model(self):
        self.assertEqual(writer.pick_model("qwen2.5:7b", ["llama3:8b", "qwen2.5:7b"]), "qwen2.5:7b")
        self.assertEqual(writer.pick_model("qwen2.5:7b", ["qwen2.5:14b"]), "qwen2.5:14b")
        self.assertEqual(writer.pick_model("qwen2.5:7b", ["llama3:8b", "qwen3:8b"]), "qwen3:8b")
        self.assertIsNone(writer.pick_model("qwen2.5:7b", ["llama3:8b"]))
        self.assertIsNone(writer.pick_model("qwen2.5:7b", []))

    def test_clean_model_text(self):
        self.assertEqual(writer.clean_model_text("Here is the update:\n\n**Summary:** ok"), "**Summary:** ok")
        self.assertEqual(writer.clean_model_text("<think>x</think>\nİşte rapor:\n- a\n\nUmarım işine yarar!"), "- a")
        self.assertEqual(writer.clean_model_text("```markdown\n- a\n- b\n```"), "- a\n- b")
        self.assertEqual(writer.clean_model_text("- Here is a bullet that stays"), "- Here is a bullet that stays")

    def test_prompt_forbids_invention(self):
        p = writer.make_prompt("cv", "en", {"projects": []})
        self.assertIn("Use ONLY the facts", p)


if __name__ == "__main__":
    unittest.main()
