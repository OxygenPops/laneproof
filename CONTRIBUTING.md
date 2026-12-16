# Contributing to Laneproof

The best additions teach a misconception that a compiler run cannot explain by itself. A new exercise, a counterexample, a portability report or a focused accessibility improvement is welcome. See [ideas with acceptance criteria](docs/ROADMAP.md). Do not submit class assessments, scraped exercises, private student data or material you cannot license. By submitting work you agree to its distribution under this project's MIT license.

## Start with one drill

1. Open the [live lab](https://oxygenpops.github.io/laneproof/) and choose a drill. If you find a mistake or confusing explanation, use **Report a problem on GitHub** below the exercise. It only opens a draft with the exercise ID and release version; nothing is submitted for you.
2. State the line or trace step, what you expected, and which rule supports your interpretation. Check the [open issues](https://github.com/OxygenPops/laneproof/issues) for duplicates. Want to do a walkthrough or write code instead? Pick an [open starter issue](https://github.com/OxygenPops/laneproof/contribute).

## Add one exercise

**No-install route:** [Open the browser draft builder](https://oxygenpops.github.io/laneproof/author.html). Enter original C, your choices, at least two state changes, and a variation. Preview it, then download your JSON. The builder keeps your text in the page until you download it; it does not run C or submit anything. Follow the [one-file GitHub steps](proposals/README.md) to put only that JSON in `proposals/` in a pull request. No Git installation, Python, compiler, or generated HTML is needed from you.

**If you prefer to edit JSON:** Copy [offset-window.json](exercises/offset-window.json) for an exact output or [atomic-ticket.json](exercises/atomic-ticket.json) for reasoning into `proposals/`. Use a new lowercase slug as both filename and `id`. Write a small fragment that fits inside `main`. The wrapper supplies `stdio.h` and, for OpenMP, `omp.h` and `omp_set_dynamic(0)`. Use valid array indices and explicit team sizes. Don't read files, use the network, invoke processes, use uncontrolled loops, or request more than six threads.

Predict the result before running anything, then explain each plausible wrong answer. Number code lines from 1 without the wrapper, add two or more trace states, and include one useful variation. If you already have Python, you can check and preview just your draft:

```sh
python3 laneproof.py preview proposals/your-exercise.json
```

The private HTML preview does not save answers or change the deck. Don't include it in your PR. Identify the misconception, cite the relevant rule, state what you tested or traced by hand, and disclose any assistance used.

## Review and promote an exercise

Review the diff before running any commands. A draft-only PR should change a single ordinary proposal JSON file, not scripts, workflows, or generated HTML. `python3 laneproof.py check --site` validates proposals separately without compiling or executing C; the private preview also displays code as text. Check the language rule, output, feedback, and variation. A passing test alone does not prove what the language guarantees.

When the draft is ready for the learner deck, move it from `proposals/` to `exercises/` and use an unused positive `order`. Two proposals may have started with the same suggested order. Keep the original contributor credited in the promotion and link their review. Run:

```sh
python3 laneproof.py build --force
python3 laneproof.py build-author --force
python3 laneproof.py check --site
python3 -m unittest discover -s tests -v
```

Include the JSON move and rebuilt `index.html` and `author.html` together. To inspect the complete C program after moving it into the deck, run `python3 laneproof.py source YOUR-ID`. Only run `python3 tools/prove.py --trust-code` on a checkout whose executable code you trust.

## Data contract

Each exercise is a UTF-8 JSON object. All fields are required. The reference validator lives in `laneproof.py`. No HTML, scripts or Markdown are needed inside the fields.

| Field | Meaning |
| --- | --- |
| `id` / `order` | Filename stem using lowercase letters, digits and hyphens, starting with a letter (2–48 characters); positive integer for display order (unique in the learner deck). |
| `topic` | `C` or `OpenMP`. |
| `title` / `question` | Brief problem name and an unambiguous prediction prompt. |
| `code` | One string with `\n` line separators and spaces for indentation, at most 32 lines × 100 characters. Escape C string quotes in JSON. |
| `choices` / `answer` | Two to four pairs of `[label, feedback]`, then a **one-based** index of the correct pair. |
| `hint` | A rule or mental model, not the answer. |
| `trace` | Two to twelve `[one-based line, explanation, state]` tuples. Explain conceptual steps rather than claiming a particular runtime interleaving. |
| `challenge` / `solution` | A small modification and what would change, with the reason. |
| `stdout` | One deterministic line without its newline, exactly matching the correct choice label. Otherwise `null`. Reasoning-only cases are never run by the native verifier. |

## Review standard

Reject dependence on undefined behavior, implementation-specific widths or presumed task order unless that distinction is the lesson and `stdout` is null. Check that a supposedly correct result survives different valid schedules. Include a regression test for an engine change. Keep corrections substantive, reviewable and independent of unrelated edits.

Work respectfully. Critique the reasoning, never the learner. Do not publish personal or institutional details from a classroom evaluation. Report unsafe behavior privately to the repository maintainer rather than posting an executable demonstration in a public issue.
