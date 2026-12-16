#!/usr/bin/env python3
"""Laneproof: a dependency-free, offline C and OpenMP prediction lab."""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
import random
import re
import sys

ROOT = Path(__file__).resolve().parent
VERSION = "0.2.0"
TOPICS = ("C", "OpenMP")
PROPOSAL_MAX_BYTES = 64 * 1024
FIELDS = {
    "id", "order", "topic", "title", "question", "code", "choices", "answer",
    "hint", "trace", "challenge", "solution", "stdout",
}


class Invalid(ValueError):
    """A deck, command line, or output path needs attention."""


def require(ok, message):
    if not ok:
        raise Invalid(message)


def pairs_to_dict(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, f"duplicate JSON key: {key}")
        out[key] = value
    return out


def clean(s):
    return isinstance(s, str) and bool(s.strip()) and not re.search(r"[\x00-\x09\x0b-\x1f\x7f]", s)


def validate(d, stem):
    """Validate one exercise. Never interpret its code as part of validation."""
    require(isinstance(d, dict), "expected a JSON object")
    require(set(d) == FIELDS, f"unexpected or missing fields: {sorted(set(d) ^ FIELDS)}")
    require(clean(d["id"]) and d["id"] == stem and re.fullmatch(r"[a-z][a-z0-9-]{1,47}", stem),
            "id must match the lowercase, hyphenated filename")
    require(type(d["order"]) is int and d["order"] > 0, "order must be a positive integer")
    require(d["topic"] in TOPICS, "topic must be C or OpenMP")
    for name in ("title", "question", "code", "hint", "challenge", "solution"):
        require(clean(d[name]), f"{name} must be non-empty text; use spaces, not tabs")
    lines = d["code"].splitlines()
    require(1 <= len(lines) <= 32 and all(len(x) <= 100 for x in lines),
            "code must fit 32 lines of at most 100 characters")
    choices = d["choices"]
    require(isinstance(choices, list) and 2 <= len(choices) <= 4,
            "expected two to four choices")
    for c in choices:
        require(isinstance(c, list) and len(c) == 2 and all(clean(x) for x in c),
                "each choice needs [label, feedback]")
    require(len({c[0].strip().casefold() for c in choices}) == len(choices), "duplicate choice")
    require(type(d["answer"]) is int and 1 <= d["answer"] <= len(choices), "invalid answer")
    require(isinstance(d["trace"], list) and 2 <= len(d["trace"]) <= 12, "expected 2–12 steps")
    for step in d["trace"]:
        require(isinstance(step, list) and len(step) == 3 and type(step[0]) is int
                and 1 <= step[0] <= len(lines) and clean(step[1]) and clean(step[2]),
                "each trace step needs [valid line number, explanation, state]")
    out = d["stdout"]
    require(out is None or (clean(out) and "\n" not in out and out == out.strip()),
            "stdout must be null or one line without surrounding whitespace")
    if out is not None:
        require(choices[d["answer"] - 1][0] == out, "correct answer must match stdout")
    return d


def load_card(path):
    """Load one validated card without reading or modifying the deck."""
    f = Path(path)
    try:
        require(f.suffix == ".json", "exercise filename must end in .json")
        require(not f.is_symlink(), "symlinks are not supported")
        return validate(json.loads(f.read_text(encoding="utf8"), object_pairs_hook=pairs_to_dict),
                        f.stem)
    except (OSError, ValueError, RecursionError) as exc:
        raise Invalid(f"{f.name}: {exc}") from exc


def load_deck(path=None):
    directory = Path(path) if path else ROOT / "exercises"
    cards, orders = [], set()
    for f in sorted(directory.glob("*.json")):
        d = load_card(f)
        if d["order"] in orders:
            raise Invalid(f"{f.name}: duplicate order {d['order']}")
        orders.add(d["order"])
        cards.append(d)
    require(cards, f"no exercise JSON files found at {directory}")
    return sorted(cards, key=lambda d: d["order"])


def load_proposals(deck, path=None):
    """Validate an intake folder without adding its drafts to the live deck."""
    directory = Path(path) if path is not None else ROOT / "proposals"
    require(not directory.is_symlink(), "proposals/ must not be a symlink")
    if not directory.exists():
        return []
    require(directory.is_dir(), "proposals/ must be a directory")
    ids = {d["id"] for d in deck}
    cards = []
    for f in sorted(directory.iterdir()):
        if f.name == "README.md" and not f.is_symlink() and f.is_file():
            continue
        require(f.suffix == ".json" and not f.is_symlink() and f.is_file(),
                f"proposals/{f.name}: only ordinary .json drafts belong here")
        require(f.stat().st_size <= PROPOSAL_MAX_BYTES,
                f"proposals/{f.name}: draft JSON must be at most {PROPOSAL_MAX_BYTES // 1024} KiB")
        d = load_card(f)
        require(d["id"] not in ids, f"proposals/{f.name}: ID is already in the live deck")
        # Two contributors may independently pick the same display order. Resolve it on promotion.
        cards.append(d)
    return cards


def select(deck, args):
    if getattr(args, "topic", None):
        deck = [d for d in deck if d["topic"] == args.topic]
    if getattr(args, "id", None):
        deck = [d for d in deck if d["id"] == args.id]
    require(deck, "no matching exercises; run 'list' to see available IDs")
    seed = getattr(args, "seed", None)
    if seed is not None:
        random.Random(seed).shuffle(deck)
    count = getattr(args, "count", None)
    if count is not None:
        require(1 <= count <= len(deck), f"count must be between 1 and {len(deck)}")
        deck = deck[:count]
    return deck


def owners(n, threads, chunk):
    """The owner of each logical iteration under schedule(static, chunk)."""
    require(1 <= threads <= 6 and 1 <= n <= 24 and 1 <= chunk <= 8,
            "use 1–6 threads, 1–24 iterations and a chunk of 1–8")
    return [(i // chunk) % threads for i in range(n)]


def licensed_html(content):
    """Keep the MIT notice with generated HTML when distributed separately."""
    notice = (ROOT / "LICENSE").read_text(encoding="utf8").rstrip()
    require("--" not in notice, "license text must be safe inside an HTML comment")
    return content.replace("<!doctype html>", "<!doctype html>\n<!--\n" + notice + "\n-->\n", 1)


def render_site(deck, *, preview=False):
    template = (ROOT / "web" / "lab.html").read_text(encoding="utf8")
    for marker in ("%%EXERCISE_DATA%%", "%%PREVIEW%%", "%%VERSION%%"):
        require(template.count(marker) == 1, f"missing or duplicate {marker} marker")
    template = template.replace("%%PREVIEW%%", "true" if preview else "false")
    template = template.replace("%%VERSION%%", VERSION)
    # Never let contributed exercise text terminate the JSON script element.
    encoded = (json.dumps(deck, ensure_ascii=False, separators=(",", ":"))
               .replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026"))
    return licensed_html(template.replace("%%EXERCISE_DATA%%", encoded))


def render_author(deck):
    template = (ROOT / "web" / "author.html").read_text(encoding="utf8")
    require(template.count("%%AUTHOR_DATA%%") == 1, "missing or duplicate author marker")
    # These are public deck fields, not any draft entered in the author's browser.
    config = {"ids": [d["id"] for d in deck], "orders": [d["order"] for d in deck],
              "example": next((d for d in deck if d["stdout"] is not None), deck[0]),
              "max_proposal_bytes": PROPOSAL_MAX_BYTES}
    data = (json.dumps(config, ensure_ascii=False, separators=(",", ":"))
            .replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026"))
    return licensed_html(template.replace("%%AUTHOR_DATA%%", data))


def source(d):
    """Materialize, but never execute, a fragment as a complete translation unit."""
    omp = d["topic"] == "OpenMP"
    header = "#include <stdio.h>\n" + ("#include <omp.h>\n" if omp else "")
    body = "\n".join("    " + line for line in d["code"].splitlines())
    setup = "    omp_set_dynamic(0);\n" if omp else ""
    return header + "\nint main(void) {\n" + setup + body + "\n    return 0;\n}\n"


def prompt_card(d, index, total):
    print(f"\n{index}/{total}  {d['topic']} | {d['title']}\n")
    for n, line in enumerate(d["code"].splitlines(), 1):
        print(f"  {n:>2}  {line}")
    print("\n" + d["question"])
    for n, choice in enumerate(d["choices"], 1):
        print(f"  {n}. {choice[0]}")


def play(deck):
    correct, attempted = 0, 0
    print("Assume requested team sizes. The code is displayed, not executed.")
    for i, d in enumerate(deck, 1):
        prompt_card(d, i, len(deck))
        while True:
            try:
                user = input("Your pick (number, h for hint, q to quit): ").strip().lower()
            except EOFError:
                user = "q"
            if user == "q":
                print(f"\nScore: {correct}/{attempted} attempted.")
                return
            if user == "h":
                print("Hint:", d["hint"])
                continue
            if user in {str(n) for n in range(1, len(d["choices"]) + 1)}:
                break
            print("Enter a listed number, h or q.")
        answer = int(user)
        attempted += 1
        correct += int(answer == d["answer"])
        print("\n" + ("Correct." if answer == d["answer"] else "Not quite."),
              d["choices"][answer - 1][1])
        if answer != d["answer"]:
            print("Answer:", d["choices"][d["answer"] - 1][0])
        for line, why, state in d["trace"]:
            print(f"  L{line}: {why}  [{state}]")
        print("Try:", d["challenge"])
        try:
            reply = input("Enter to reveal the change, or s to skip: ").strip().lower()
        except EOFError:
            reply = "s"
        if reply != "s":
            print("Change:", d["solution"])
    print(f"\nScore: {correct}/{attempted} attempted.")


def worksheet(deck, key):
    esc = html.escape
    title = "Answer key" if key else "Prediction worksheet"
    blocks = []
    for i, d in enumerate(deck, 1):
        lead = (f"<section><h2>{i}. {esc(d['title'])} · {d['topic']}</h2>"
                f"<pre>{esc(d['code'])}</pre><p>{esc(d['question'])}</p>")
        if key:
            label, feedback = d["choices"][d["answer"] - 1]
            body = f"<p><b>{esc(label)}</b> · {esc(feedback)}</p><ol>"
            for line, why, state in d["trace"]:
                body += f"<li>L{line}: {esc(why)} <code>{esc(state)}</code></li>"
            body += "</ol><p><b>Variation:</b> " + esc(d["solution"]) + "</p>"
        else:
            body = "<ol type='A'>" + "".join(f"<li>{esc(c[0])}</li>" for c in d["choices"])
            body += "</ol><p><b>Why? Sketch the state:</b></p><div></div>"
            body += "<p><b>Change:</b> " + esc(d["challenge"]) + "</p><div></div>"
        blocks.append(lead + body + "</section>")
    return licensed_html("<!doctype html><html lang='en'><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>Laneproof · " + title + "</title><style>"
            "body{font:16px/1.45 system-ui,sans-serif;max-width:48rem;margin:2rem auto;"
            "padding:0 1rem;color:#102e31}h2{font-size:1.2em}pre,code{white-space:pre-wrap;"
            "overflow-wrap:anywhere;background:#eff5ef}pre{padding:1em}section{break-inside:avoid;"
            "border-top:2px solid #327c68;margin-top:2rem}div{height:3rem;border-bottom:1px dotted}"
            "@media print{body{font-size:10pt;margin:0}section{margin-top:1em}}</style>"
            "<h1>Laneproof · " + title + "</h1><p>Assume requested team sizes and an OpenMP-enabled "
            "compiler. Trace state before deciding what is guaranteed.</p>" + "".join(blocks) + "</html>\n")


def output_file(path, content, force):
    dest = Path(path)
    require(dest.suffix.lower() == ".html", "output filename must end in .html")
    require(not dest.is_symlink(), "refusing a symlink output")
    require(force or not dest.exists(), f"{dest} exists; pass --force to replace it")
    with dest.open("w" if force else "x", encoding="utf8", newline="\n") as f:
        f.write(content)
    print(f"Wrote {dest}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version=f"Laneproof {VERSION}")
    commands = p.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="validate the deck and proposal JSON without running C code").add_argument(
        "--site", action="store_true", help="also check generated HTML against the live deck")
    for name, help_text in (("list", "list exercise IDs"), ("play", "start a terminal quiz"),
                            ("worksheet", "create a printable HTML worksheet or teacher key"),
                            ("build", "build a self-contained interactive HTML file")):
        c = commands.add_parser(name, help=help_text)
        c.add_argument("--topic", choices=TOPICS)
        c.add_argument("--id")
        if name != "list":
            c.add_argument("--count", type=int)
            c.add_argument("--seed", type=int, help="shuffle in reproducible order")
        if name in ("worksheet", "build"):
            c.add_argument("-o", "--output", default="index.html" if name == "build" else "worksheet.html")
            c.add_argument("--force", action="store_true", help="replace an existing HTML output")
        if name == "worksheet":
            c.add_argument("--key", action="store_true", help="include solutions instead of blanks")
    author = commands.add_parser("build-author", help="build the standalone exercise draft builder")
    author.add_argument("-o", "--output", default="author.html")
    author.add_argument("--force", action="store_true", help="replace an existing author HTML file")
    draft = commands.add_parser("preview", help="validate and preview a draft without modifying the deck")
    draft.add_argument("file", help="path to one exercise JSON file")
    draft.add_argument("-o", "--output", default="draft-preview.html")
    draft.add_argument("--force", action="store_true", help="replace an existing preview HTML file")
    src = commands.add_parser("source", help="print a complete C file; never compiles it")
    src.add_argument("id")
    sched = commands.add_parser("schedule", help="map logical iterations for schedule(static, chunk)")
    sched.add_argument("-n", "--iterations", type=int, default=12)
    sched.add_argument("-t", "--threads", type=int, default=3)
    sched.add_argument("-c", "--chunk", type=int, default=2)
    args = p.parse_args(argv)
    try:
        if args.command == "preview":
            output_file(args.output, render_site([load_card(args.file)], preview=True), args.force)
            return 0
        if args.command == "schedule":
            own = owners(args.iterations, args.threads, args.chunk)
            print("Iteration:", " ".join(f"{i:2}" for i in range(len(own))))
            print("Thread:   ", " ".join(f"{t:2}" for t in own))
            for t in range(args.threads):
                print(f"T{t}:", ", ".join(str(i) for i, x in enumerate(own) if x == t) or "idle")
            return 0
        deck = select(load_deck(), args)
        if args.command == "check":
            proposals = load_proposals(deck)
            if args.site:
                require((ROOT / "index.html").read_text(encoding="utf8") == render_site(deck),
                        "stale index.html; run 'python3 laneproof.py build --force'")
                require((ROOT / "author.html").read_text(encoding="utf8") == render_author(deck),
                        "stale author.html; run 'python3 laneproof.py build-author --force'")
            print(f"OK: {len(deck)} exercises, {sum(d['stdout'] is not None for d in deck)} "
                  "with output checks. No C executed.")
            if proposals:
                print(f"OK: {len(proposals)} proposal(s) checked separately from the live deck.")
        elif args.command == "list":
            for d in deck:
                print(f"{d['id']:<24} {d['topic']:<8} {d['title']}")
        elif args.command == "play":
            play(deck)
        elif args.command == "source":
            print(source(deck[0]), end="")
        elif args.command == "build":
            output_file(args.output, render_site(deck), args.force)
        elif args.command == "worksheet":
            output_file(args.output, worksheet(deck, args.key), args.force)
        elif args.command == "build-author":
            output_file(args.output, render_author(deck), args.force)
    except (OSError, Invalid) as exc:
        p.error(str(exc))
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
