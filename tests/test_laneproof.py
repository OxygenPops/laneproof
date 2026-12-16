"""No network, browser, compiler or third-party packages required."""
import copy
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import laneproof as lp  # noqa: E402


class Headings(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []
        self.capture = False

    def handle_starttag(self, tag, attrs):
        self.capture = tag == "h2"

    def handle_endtag(self, tag):
        self.capture = False

    def handle_data(self, text):
        if self.capture:
            self.items.append(text)


def cli(*args, stdin="", success=True):
    p = subprocess.run([sys.executable, "-B", str(ROOT / "laneproof.py"), *args],
                       input=stdin, text=True, capture_output=True, timeout=8)
    if (p.returncode == 0) != success:
        raise AssertionError(f"{args}: {p.returncode}: {p.stderr} {p.stdout}")
    return p.stdout if success else p.stderr


class Content(unittest.TestCase):
    def setUp(self):
        self.cards = lp.load_deck()

    def test_order(self):
        orders = [d["order"] for d in self.cards]
        self.assertEqual(sorted(set(orders)), orders)
        self.assertEqual(set(d["topic"] for d in self.cards), set(lp.TOPICS))

    def test_reject_malformed_cards(self):
        card = self.cards[0]
        for field, bad in [
            ("id", "wrong-id"), ("order", True), ("topic", "Ruby"), ("answer", 0),
            ("answer", True), ("choices", [["x", "a"], ["X", "b"]]),
            ("title", "\t"), ("code", "a"*101), ("challenge", None),
            ("trace", [[1, "x", "y"], [99, "x", "y"]]), ("stdout", "wrong"),
        ]:
            with self.subTest(field=field, value=bad):
                ex = {**card, field: bad}
                with self.assertRaises(lp.Invalid):
                    lp.validate(ex, card["id"])

    def test_extra_fields_and_duplicate_keys(self):
        d = self.cards[0]
        with self.assertRaises(lp.Invalid):
            lp.validate({**d, "unknown": 1}, d["id"])
        with self.assertRaises(lp.Invalid):
            json.loads('{"id":"a","id":"b"}', object_pairs_hook=lp.pairs_to_dict)

    def test_duplicate_order_and_bad_file(self):
        with tempfile.TemporaryDirectory() as name:
            base = Path(name)
            with self.assertRaisesRegex(lp.Invalid, "no exercise"):
                lp.load_deck(base)
            for i in [0,1]:
                d = {**self.cards[i], "order": 42}
                (base / (d["id"] + ".json")).write_text(json.dumps(d), encoding="utf8")
            with self.assertRaisesRegex(lp.Invalid, "duplicate order"):
                lp.load_deck(base)
            (base / "a.json").write_text("{", encoding="utf8")
            with self.assertRaisesRegex(lp.Invalid, "a.json"):
                lp.load_deck(base)

    def test_compiled_html_matches_deck(self):
        document = (ROOT / "index.html").read_text(encoding="utf8")
        self.assertEqual(document, lp.render_site(self.cards))
        blob = re.search(r'<script type="application/json" id="deck">(.*?)</script>', document, re.S)
        self.assertEqual(json.loads(blob[1]), self.cards)

    def test_author_html_matches_deck_and_escapes_data(self):
        doc = (ROOT / "author.html").read_text(encoding="utf8")
        self.assertEqual(doc, lp.render_author(self.cards))
        blob = re.search(r'<script id="author-data" type="application/json">(.*?)</script>', doc, re.S)
        data = json.loads(blob[1])
        self.assertEqual(data["ids"], [d["id"] for d in self.cards])
        self.assertEqual(data["orders"], [d["order"] for d in self.cards])
        self.assertEqual(data["max_proposal_bytes"], lp.PROPOSAL_MAX_BYTES)
        self.assertIn("MIT License", doc)
        card = {**self.cards[0], "title": "</script><b>not HTML</b>"}
        self.assertNotIn(card["title"], lp.render_author([card]))

    def test_proposals_are_separate_and_can_share_a_suggested_order(self):
        with tempfile.TemporaryDirectory() as root:
            drafts = Path(root) / "proposals"
            self.assertEqual(lp.load_proposals(self.cards, drafts), [])
            drafts.mkdir()
            (drafts / "README.md").write_text("Review instructions", encoding="utf8")
            deck_before = copy.deepcopy(self.cards)
            for id_ in ("staged-draft-a", "staged-draft-b"):
                d = {**self.cards[0], "id": id_}
                (drafts / f"{id_}.json").write_text(json.dumps(d), encoding="utf8")
            checked = lp.load_proposals(self.cards, drafts)
            self.assertEqual([d["id"] for d in checked], ["staged-draft-a", "staged-draft-b"])
            self.assertEqual([d["order"] for d in checked], [self.cards[0]["order"]] * 2)
            self.assertEqual(self.cards, deck_before)
            self.assertNotIn("staged-draft-a", lp.render_site(self.cards))
            self.assertNotIn("staged-draft-a", lp.render_author(self.cards))

    def test_proposals_reject_duplicate_ids_and_invalid_cards(self):
        with tempfile.TemporaryDirectory() as root:
            drafts = Path(root)
            card = self.cards[0]
            duplicate = drafts / (card["id"] + ".json")
            duplicate.write_text(json.dumps(card), encoding="utf8")
            with self.assertRaisesRegex(lp.Invalid, "already in the live deck"):
                lp.load_proposals(self.cards, drafts)
            duplicate.unlink()
            odd = drafts / "invalid.json"
            odd.write_text(json.dumps({**card, "id": "other", "answer": 0}), encoding="utf8")
            with self.assertRaisesRegex(lp.Invalid, "id must match"):
                lp.load_proposals(self.cards, drafts)
            odd.write_text(json.dumps({**card, "id": "invalid", "answer": 0}), encoding="utf8")
            with self.assertRaisesRegex(lp.Invalid, "invalid answer"):
                lp.load_proposals(self.cards, drafts)

    def test_proposals_reject_large_files_and_non_json_entries(self):
        with tempfile.TemporaryDirectory() as root:
            drafts = Path(root)
            unrelated = drafts / "extra.html"
            unrelated.touch()
            with self.assertRaisesRegex(lp.Invalid, "only ordinary .json"):
                lp.load_proposals(self.cards, drafts)
            unrelated.unlink()
            (drafts / "large.json").write_bytes(b" " * (lp.PROPOSAL_MAX_BYTES + 1))
            with self.assertRaisesRegex(lp.Invalid, "at most 64 KiB"):
                lp.load_proposals(self.cards, drafts)

    def test_generated_html_keeps_the_license(self):
        notice = (ROOT / "LICENSE").read_text(encoding="utf8").strip()
        for document in [lp.render_site(self.cards), lp.worksheet(self.cards, False),
                         lp.worksheet(self.cards, True)]:
            self.assertTrue(document.startswith("<!doctype html>"))
            self.assertIn("<!--\n" + notice + "\n-->", document)

    def test_teaching_codes_and_answers_match_the_deck(self):
        doc = (ROOT / "teach.html").read_text(encoding="utf8")
        notice = (ROOT / "LICENSE").read_text(encoding="utf8").strip()
        self.assertIn("<!--\n" + notice + "\n-->", doc)

        def code(id_):
            match = re.search(r'<code id="' + id_ + r'">(.*?)</code>', doc, re.S)
            self.assertIsNotNone(match, id_)
            return unescape(match[1])

        for id_ in ("offset-window", "chunk-owners"):
            with self.subTest(id=id_):
                card = next(d for d in self.cards if d["id"] == id_)
                self.assertEqual(code("code-" + id_), card["code"])
                self.assertEqual(code("answer-" + id_), card["stdout"])
                self.assertIn(f'href="https://oxygenpops.github.io/laneproof/#exercise={id_}"', doc)
        self.assertEqual(code("answer-chunk-one"), " ".join(str(lp.owners(8, 3, 1)[i]) for i in (2, 6, 7)))

    def test_contributor_text_is_not_html(self):
        d = copy.deepcopy(self.cards[0])
        payload = "</script><b id='injected'>oops</b><script>"
        d["title"] = payload
        self.assertNotIn(payload, lp.render_site([d]))
        self.assertNotIn(payload, lp.worksheet([d], True))
        self.assertIn("&lt;/script&gt;", lp.worksheet([d], False))

    def test_invalid_bounds(self):
        for args in [(0,1,1), (25,1,1), (1,0,1), (1,7,1), (4,2,0), (4,2,9)]:
            with self.assertRaises(lp.Invalid):
                lp.owners(*args)

    def test_complete_schedule_domain(self):
        for n in range(1,25):
            for t in range(1,7):
                for c in range(1,9):
                    expected = []
                    worker = 0
                    while len(expected) < n:
                        expected += [worker]*c
                        worker = (worker + 1) % t
                    self.assertEqual(lp.owners(n,t,c), expected[:n])

    def test_openmp_reasoning_not_run(self):
        for d in self.cards:
            if d["id"] in ("shared-update", "atomic-ticket"):
                self.assertIsNone(d["stdout"])


class Terminal(unittest.TestCase):
    def test_schedule(self):
        s = cli("schedule", "-n", "8", "-t", "3", "-c", "2")
        self.assertIn("T0: 0, 1, 6, 7", s)
        self.assertIn("T3: idle", cli("schedule", "-n", "3", "-t", "4"))
        self.assertIn("iterations", cli("schedule", "-n", "0", success=False))

    def test_check(self):
        self.assertIn("No C executed", cli("check", "--site"))

    def test_play_hint_invalid_wrong_reveal(self):
        s = cli("play", "--id", "offset-window", stdin="z\nh\n2\n\n")
        for phrase in ["Enter a listed", "Hint:", "Not quite.", "Answer: 9 7",
                       "L3:", "Change:", "Score: 0/1"]:
            self.assertIn(phrase, s)

    def test_play_correct_skip_solution_and_quit(self):
        s = cli("play", "--topic", "C", "--count", "2", stdin="1\ns\nq\n")
        self.assertIn("Correct.", s)
        self.assertNotIn("Change:", s)
        self.assertIn("Score: 1/1", s)

    def test_no_input_quits(self):
        self.assertIn("Score: 0/0", cli("play"))

    def test_source_and_filter(self):
        self.assertIn("#include <omp.h>", cli("source", "chunk-owners"))
        self.assertNotIn("omp.h", cli("source", "offset-window"))
        self.assertNotIn("chunk-owners", cli("list", "--topic", "C"))
        self.assertIn("no matching", cli("source", "absent", success=False))
        self.assertIn("count must be", cli("play", "--count", "-1", success=False))

    def test_custom_deck(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "custom.html"
            cli("build", "--topic", "OpenMP", "--count", "2", "-o", str(path))
            self.assertNotIn("offset-window", path.read_text(encoding="utf8"))
            self.assertIn("chunk-owners", path.read_text(encoding="utf8"))
            self.assertIn("exists", cli("build", "-o", str(path), success=False))
            self.assertIn("must end", cli("build", "-o", str(path)+".txt", success=False))

    def test_draft_preview_stays_outside_deck(self):
        card = lp.load_deck()[0].copy()
        card.update(id="draft-pointer", title="A draft <script> sample", order=1234)
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            draft, output = root / "draft-pointer.json", root / "preview.html"
            draft.write_text(json.dumps(card), encoding="utf8")
            before = (ROOT / "index.html").read_bytes()
            cli("preview", str(draft), "-o", str(output))
            page = output.read_text(encoding="utf8")
            self.assertIn("const preview = true;", page)
            self.assertNotIn("<script> sample", page)
            blob = re.search(r'<script type="application/json" id="deck">(.*?)</script>', page, re.S)
            self.assertEqual(json.loads(blob[1]), [card])
            self.assertIn("exists", cli("preview", str(draft), "-o", str(output), success=False))
            self.assertEqual((ROOT / "index.html").read_bytes(), before)
            self.assertNotIn(card["id"], cli("list"))

    def test_draft_preview_rejects_invalid_cards_before_writing(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            draft, output = root / "wrong-id.json", root / "preview.html"
            draft.write_text(json.dumps(lp.load_deck()[0]), encoding="utf8")
            error = cli("preview", str(draft), "-o", str(output), success=False)
            self.assertIn("wrong-id.json", error)
            self.assertIn("id must match", error)
            self.assertFalse(output.exists())
            draft.write_text('{"id":"draft","id":"duplicate"}', encoding="utf8")
            self.assertIn("duplicate JSON key", cli("preview", str(draft), "-o", str(output), success=False))
            self.assertFalse(output.exists())

    def test_worksheet_and_teacher_key_match(self):
        with tempfile.TemporaryDirectory() as name:
            heads = []
            for is_key in [False, True]:
                path = Path(name) / f"test{is_key}.html"
                args = ["worksheet", "--seed", "42", "--count", "5", "-o", str(path)]
                cli(*(args + (["--key"] if is_key else [])))
                content = path.read_text(encoding="utf8")
                self.assertNotIn("<script", content)
                self.assertEqual("Variation:" in content, is_key)
                self.assertEqual("Sketch the state" in content, not is_key)
                h = Headings()
                h.feed(content)
                self.assertEqual(len(h.items), 5)
                heads.append(h.items)
            self.assertEqual(heads[0], heads[1])

    def test_native_requires_explicit_opt_in(self):
        p = subprocess.run([sys.executable, "-B", str(ROOT / "tools" / "prove.py")],
                           text=True, capture_output=True, timeout=5)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("no code executed", p.stderr)


if __name__ == "__main__":
    unittest.main()
