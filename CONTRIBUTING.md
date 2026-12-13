# Contributing to Laneproof

The best additions teach a misconception that a compiler run cannot explain by itself. A new exercise, a counterexample, a portability report or a focused accessibility improvement is welcome. See [ideas with acceptance criteria](docs/ROADMAP.md). Do not submit class assessments, scraped exercises, private student data or material you cannot license. By submitting work you agree to its distribution under this project's MIT license.

## Add one exercise

1. Copy [offset-window.json](exercises/offset-window.json) for an exact output, or [atomic-ticket.json](exercises/atomic-ticket.json) for a reasoning question. Use a new lowercase slug as the filename and `id`, and a unique positive `order`. Leave existing order values stable.
2. Write an original fragment that fits inside `main`. The generator includes `stdio.h`, and for OpenMP it adds `omp.h` and calls `omp_set_dynamic(0)`. Use small values, valid array indices and explicit team sizes. Do not read files, touch the network, invoke processes, use uncontrolled loops or request more than six threads.
3. Predict the result **before** running anything. Explain each plausible wrong answer. Number the code lines from 1, excluding the wrapper. Add at least two trace states and a useful variation.
4. Validate, preview and rebuild using the commands below. Include the new JSON and the rebuilt `index.html`; never edit the generated file directly. Check that another person can understand the trace without a compiler.
5. In your pull request, identify the misconception, cite the relevant language rule, state what you tested and disclose any assistance used. A passing test is evidence, not proof that the language guarantees an answer.

```sh
python3 laneproof.py check
python3 laneproof.py play --id offset-window
python3 laneproof.py build --force
python3 laneproof.py check --site
python3 -m unittest discover -s tests -v
```

Replace `offset-window` with your new exercise ID. Inspect the generated C with `python3 laneproof.py source YOUR-ID`. Only run `python3 tools/prove.py --trust-code` on a checkout whose executable code you trust. Reviewers should inspect changes to Python, C, HTML, workflow files and the generated document before invoking them.

## Data contract

Each exercise is a UTF-8 JSON object. All fields are required. The reference validator lives in `laneproof.py`. No HTML, scripts or Markdown are needed inside the fields.

| Field | Meaning |
| --- | --- |
| `id` / `order` | Filename stem using lowercase letters, digits and hyphens, starting with a letter (2–48 characters); unique positive integer for display order. |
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
