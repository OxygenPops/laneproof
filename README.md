# Laneproof

**Predict an output. Trace the state. Change one line.** An offline lab for learning C and OpenMP without an IDE, a GPU, or a working compiler.

**[Launch the lab](https://oxygenpops.github.io/laneproof/)** · [Start with OpenMP](https://oxygenpops.github.io/laneproof/#openmp) · [Try a schedule challenge](https://oxygenpops.github.io/laneproof/#predict=8,3,2,2)

Already comfortable with C? Choose **OpenMP** to skip the refresher. The chooser, score and retry list follow the selected topic. Link to an individual drill when sharing a lesson, for example [A head start](https://oxygenpops.github.io/laneproof/#exercise=seeded-reduction).

For offline use, download **Laneproof-Offline.html** from the [latest release](https://github.com/OxygenPops/laneproof/releases/latest) and open it in a browser with JavaScript enabled. This one file contains the entire deck and schedule lab. No login, external assets, analytics or network requests are needed. Progress stays in your browser when local storage is available. GitHub links are optional.

In the current web lab, choose **Copy challenge** under **Share this schedule**. The learner guesses a thread before seeing the calculation or map, then can try the same iteration with chunk size 1. The link contains the settings, not the guess. You can also start a challenge from the map in a freshly built offline copy. It is for practice, not a secure quiz.

An example: with **8 iterations, 3 threads and a static chunk of 2**, which worker gets iteration 6?

```text
Iteration   0  1  2  3  4  5  6  7
Thread      0  0  1  1  2  2  0  0
```

The fourth chunk wraps to thread 0. [Open the exact 8-iteration example](https://oxygenpops.github.io/laneproof/#schedule=8,3,2,6), then try changing the chunk to 1. Use **Share this schedule** to copy a link that preserves the settings and selected iteration. Assignment is not finish order. This tool models an explicit static chunk size; it does not infer a schedule for an unspecified chunk, a dynamic schedule, or a smaller-than-requested team.

## What you can do

- **Practice.** Fourteen original exercises cover pointer arithmetic, array traversal, integer division, guarding a read, multidimensional arrays and eight parallel examples. See where a wrong prediction came from, step through the highlighted lines, reveal a variation, and retry missed items.
- **Run an experiment.** Compare all 1,152 scheduler settings against an OpenMP runtime, or inspect the C file behind one prediction. Twelve examples have exact output checks. The data race and atomic ordering question are reasoning-only: an observed output would not establish the guarantee.
- **Teach a section.** Start with the [12-minute C and OpenMP mini-lesson](https://oxygenpops.github.io/laneproof/teach.html), with a printable learner handout and instructor notes. Or generate a custom worksheet, answer key, or offline mini-deck. The practice HTML intentionally includes solutions; it is not a secure exam format.

## Terminal quick start

Run from this directory with Python 3.10 or later. The CLI uses only the standard library. On Windows, substitute `py -3` for `python3` where appropriate. Select a UTF-8 terminal for the trace symbols.

```sh
python3 laneproof.py list
python3 laneproof.py play --id offset-window
python3 laneproof.py play --topic OpenMP --count 4 --seed 42
python3 laneproof.py schedule -n 8 -t 3 -c 2
python3 laneproof.py source chunk-owners
```

In a quiz, type the **number** of your answer. Use `h` for a hint or `q` to stop. The CLI displays C as text; it does not execute exercises. The `source` command prints a complete C translation unit, even for reasoning-only questions. Do not compile a data-race example as an answer test.

## Instructor workflow

For a no-install first lesson, open the [mini-lesson](https://oxygenpops.github.io/laneproof/teach.html). Print from the browser for a learner handout; expand **Instructor notes and answer key** on screen. The handout itself works without internet or a compiler.

Keep the seed, topic, count, Python version and deck revision the same for both printouts. Open the files in a browser to print or save as PDF.

```sh
python3 laneproof.py worksheet --topic OpenMP --seed 7 --count 3 -o learners.html
python3 laneproof.py worksheet --topic OpenMP --seed 7 --count 3 --key -o instructor.html
python3 laneproof.py build --topic OpenMP --seed 7 --count 3 -o workshop.html
```

Review the worksheet before sharing it. A learner copy has no answer key, but the teacher file and interactive lab do. To repeat a command for an existing HTML file, add `--force`.

## Verify a checkout

```sh
python3 laneproof.py check --site
python3 -m unittest discover -s tests -v
```

Only after reviewing the checkout, you can opt in to compile and run its C code locally with GCC and the OpenMP runtime:

```sh
python3 tools/prove.py --trust-code
```

The verifier compiles deterministic examples with warnings as errors at `-O0` and `-O2` and checks the schedule mapping with teams of 1–6 threads. Use `--c-only` if OpenMP is unavailable. It is **not a sandbox**. For test details and limitations see [Verification](docs/VERIFICATION.md).

## Contribute

You can help without setting up a compiler. Try one drill and use **Report a problem on GitHub** under it if the explanation is unclear; the issue draft includes the exercise ID. Or pick one of the [good first issues](https://github.com/OxygenPops/laneproof/contribute).

The [browser draft builder](https://oxygenpops.github.io/laneproof/author.html) accepts plain C, checks the draft fields, and downloads one JSON file. Follow the [one-file contribution steps](proposals/README.md) to propose it on GitHub without installing Git, Python, or a compiler. For other work, see the [contributor walkthrough](CONTRIBUTING.md) and [open design work](docs/ROADMAP.md).

**License:** [MIT](LICENSE). The examples and instructional prose are original, AI-assisted material for this project. It is independent of any institution or course. Sources for the language rules are in [Semantics](docs/SEMANTICS.md).
