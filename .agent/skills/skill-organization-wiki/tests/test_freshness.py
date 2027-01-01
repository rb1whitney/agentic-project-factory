import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import freshness
import refresh


def risk(rule, service):
    return {"rule": rule, "service": service}


class Freshness(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home, self.repo = Path(tmp.name) / "home", Path(tmp.name) / "copy"
        self.home.mkdir()
        self.git(self.home, "init", "-q", "-b", "main")
        self.old = self.commit("one")
        self.git(self.home, "tag", "1.0")
        self.git(self.home.parent, "clone", "-q", str(self.home), str(self.repo))

    def git(self, where, *args):
        who = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        done = subprocess.run(["git", "-C", where, *who, *args], check=True, capture_output=True, text=True)
        return done.stdout.strip()

    def commit(self, text):
        (self.home / "a.txt").write_text(text)
        self.git(self.home, "add", ".")
        self.git(self.home, "commit", "-qm", text)
        return self.git(self.home, "rev-parse", "HEAD")

    def move_on(self):
        self.commit("two")
        new = self.commit("three")
        self.git(self.repo, "fetch", "-q")
        return new

    def test_newest_code(self):
        found = freshness.look(self.repo, self.old)
        self.assertEqual((found["behind"], found["tag"]), (0, "1.0"))
        self.assertIn("newest code in the local copy", freshness.say(found))

    def test_counts_commits_and_names_the_one_it_compared_with(self):
        new = self.move_on()
        found = freshness.look(self.repo, self.old)
        self.assertEqual((found["behind"], found["newest"]), (2, new))
        text = freshness.say(found)
        for want in ("1.0", self.old[:10], "2 commits", new[:10]):
            self.assertIn(want, text)

    def test_says_which_risks_changed(self):
        self.move_on()
        found = freshness.look(self.repo, self.old)
        was = [risk("repeat-charges", "pay"), risk("unconfirmed-messages", "shop")]
        now = [risk("repeat-charges", "pay"), risk("ignored-failure", "cart")]
        text = freshness.say(found | freshness.changed(was, now))
        self.assertRegex(text, r"[Nn]o longer found there: [^.]*\(shop\)")
        self.assertRegex(text, r"[Nn]ew there: [^.]*\(cart\)")
        self.assertNotIn("(pay)", text)
        self.assertNotIn("fixed", text)

    def test_a_failed_scan_is_said_and_not_read_as_no_change(self):
        self.move_on()
        unread = freshness.changed([risk("repeat-charges", "pay")], None)
        text = freshness.say(freshness.look(self.repo, self.old) | unread)
        self.assertIn("could not be checked", text)
        self.assertNotIn("same risks", text)

    def test_no_remote_is_unknown_and_never_called_current(self):
        found = freshness.look(self.home, self.old)
        self.assertIsNone(found["behind"])
        text = freshness.say(found)
        self.assertIn("not known", text)
        self.assertNotIn("newest code in", text)

    def test_a_tag_cannot_add_markup(self):
        self.git(self.repo, "tag", "-d", "1.0")
        self.git(self.repo, "tag", "<b>x</b>", self.old)
        self.assertIsNone(freshness.look(self.repo, self.old)["tag"])

    def test_line_goes_under_the_title_once_and_hand_written_pages_are_left_alone(self):
        out = self.home.parent
        (out / "start-here.md").write_text("# Shop\n\nText.\n")
        (out / "results.md").write_text("# By hand\n")
        found = freshness.look(self.repo, self.old)
        for _ in range(2):
            freshness.write(out, found)
        self.assertEqual((out / "start-here.md").read_text(), f"# Shop\n\n{freshness.say(found)}\n\nText.\n")
        self.assertEqual((out / "results.md").read_text(), "# By hand\n")
        self.assertEqual(json.loads((out / "freshness.json").read_text())["behind"], 0)

    def test_title_without_a_blank_line_and_a_page_without_a_title(self):
        out, found = self.home.parent, freshness.look(self.repo, self.old)
        (out / "README.md").write_text("# App\nText.\n")
        for _ in range(2):
            freshness.write(out, found)
        self.assertEqual((out / "README.md").read_text(), f"# App\n\n{freshness.say(found)}\n\nText.\n")
        (out / "README.md").write_text("Text.\n")
        with self.assertRaisesRegex(RuntimeError, "README.md"):
            freshness.write(out, found)

    def test_refresh_scans_the_newest_code_and_survives_when_it_cannot(self):
        self.move_on()
        root, out = self.home.parent, self.home.parent / "out"
        out.mkdir()
        (out / "start-here.md").write_text("# Shop\n\nText.\n")
        (out / "what-could-go-wrong.json").write_text(json.dumps({"risks": [risk("repeat-charges", "pay")]}))

        def broken(*_):
            raise RuntimeError("no compose file")

        for prepare, want in ((None, "No longer found there: charged twice (pay)"), (broken, "could not be checked")):
            with self.subTest(want), contextlib.redirect_stdout(io.StringIO()):
                refresh.current({"repo": "copy"}, out, root, self.old, prepare)
                self.assertIn(want, (out / "start-here.md").read_text())


if __name__ == "__main__":
    unittest.main()
