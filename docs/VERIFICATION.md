# Checking the lab

## Standard library

Run `python3 laneproof.py check --site` and `python3 -m unittest discover -s tests -v`. The tests exercise CLI input and output, hint and retry behavior where applicable, malformed decks, duplicate identifiers and order values, worksheet/answer-key matching, single-draft isolation, browser draft-builder reproducibility, HTML escaping, file overwrite protection, opt-in boundaries and a second scheduler calculation.

The same check validates `proposals/*.json` as data without executing C, adding cards to the published deck, or requiring regenerated HTML from the submitter. The browser suite feeds actual builder downloads through this check path and tests the submission link.

## Optional native checks

Review all executable content first. Run `python3 tools/prove.py --trust-code` with GCC plus libgomp. A temporary directory holds compiler inputs and binaries. Deterministic examples are tested under two optimization levels, with an exact line-and-newline comparison. This verifier uses timeouts and no shell invocation, but it runs code with your permissions and **does not isolate malicious code**. Do not run it on untrusted submissions.

The benchmark varies `n` from 1 to 24, team size from 1 to 6 and chunk size from 1 to 8. It records the owner of every iteration and compares these to the CLI model. The browser test independently compares its displayed assignment to the CLI model. Only the scheduling model spans these 1,152 cases; each quiz exercise uses the constants shown in that exercise.

## Optional browser checks

Install Playwright for Python and a compatible Chromium in your own development environment, then run `python3 tests/browser_smoke.py --chromium /path/to/chromium`. The test loads the local file at 390 × 844 and 1280 × 900, exercises answer feedback, saved answers, trace highlights, retry, reset and schedule controls, compares all assignment maps and checks for external requests. A separate 320px test verifies topic switching, topic-scoped retries, older saved answers and stable lesson links, using a locally fulfilled web URL. A schedule-link test reopens exact settings in a new tab, checks bookmark/reload and reset behavior, and tests malformed links and the clipboard fallback. A draft-only test checks that reporting links and persistent answers are disabled. The browser draft builder is exercised at a phone width: field-level validation, plain-text preview, stale-output protection, and real downloaded JSON accepted by the Python validator. Pass `--screenshots existing-directory` to save local diagnostic screenshots. Browser tooling is optional and is not a runtime dependency.

The browser suite also opens a shared prediction link and checks the DOM and Chromium accessibility tree for an unrevealed result. It tests keyboard and simulated touch input, incorrect and correct answers, the chunk-size-1 comparison, no saved guesses, refresh, malformed links and offline access.

The mini-lesson test opens the handout at phone width, toggles the answer key by keyboard, follows its exercise and scheduler links with local HTML, and generates one-page Letter and A4 learner PDFs with the notes excluded. If available, Poppler's optional `pdftotext` checks the printed contents as well. The standard library suite checks the worksheet's two code fragments and answers against the exercise deck.

No live GitHub workflow, physical phone, Safari or screen reader is required by the local suite. A Chromium mobile viewport and its accessibility tree do not establish device or assistive-technology compatibility. The workflow uses pull-request events with read-only repository contents, no persisted checkout credentials, and no native compilation. Review workflow changes carefully before authorizing additional steps.
