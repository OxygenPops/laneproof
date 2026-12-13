#!/usr/bin/env python3
"""Compile reviewed C fragments, then cross-check the static scheduler with GCC."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import laneproof as lp  # noqa: E402


BENCH = r"""
#include <stdio.h>
#include <omp.h>

int main(void) {
    omp_set_dynamic(0);
    for (int t = 1; t <= 6; ++t) {
        int actual = -1;
        #pragma omp parallel num_threads(t)
        {
            #pragma omp single
            actual = omp_get_num_threads();
        }
        if (actual != t) {
            fprintf(stderr, "Required %d threads, runtime supplied %d\n", t, actual);
            return 2;
        }
        for (int n = 1; n <= 24; ++n) {
            for (int c = 1; c <= 8; ++c) {
                int owner[24];
                #pragma omp parallel for num_threads(t) schedule(static, c)
                for (int i = 0; i < n; ++i)
                    owner[i] = omp_get_thread_num();
                printf("%d %d %d ", t, n, c);
                for (int i = 0; i < n; ++i)
                    printf("%d", owner[i]);
                printf("\n");
            }
        }
    }
    return 0;
}
"""


def run(argv, cwd):
    env = os.environ.copy()
    env.update(OMP_DYNAMIC="FALSE", OMP_DISPLAY_ENV="FALSE", OMP_NUM_THREADS="4")
    p = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, env=env,
                       stdin=subprocess.DEVNULL, timeout=20, check=False)
    if p.returncode != 0:
        raise lp.Invalid(f"{Path(argv[0]).name} exited {p.returncode}: {p.stderr.strip()}")
    return p.stdout


def execute(tmp, src, compiler, omp, optimization):
    folder = Path(tmp)
    path = folder / "example.c"
    binary = folder / ("example.exe" if os.name == "nt" else "example")
    path.write_text(src, encoding="utf8")
    flags = ["-std=c11", "-Wall", "-Wextra", "-Werror", optimization]
    if omp:
        flags.append("-fopenmp")
    run([compiler, *flags, str(path), "-o", str(binary)], folder)
    return run([str(binary)], folder)


def check_owners(data):
    observed = set()
    for row in data.splitlines():
        t, n, c, owner_text = row.split()
        t, n, c = int(t), int(n), int(c)
        expected = "".join(str(i) for i in lp.owners(n, t, c))
        lp.require(owner_text == expected, f"schedule mismatch: {row} expected {expected}")
        observed.add((t, n, c))
    lp.require(len(observed) == 6 * 24 * 8, "incomplete schedule output")
    return len(observed)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--trust-code", action="store_true",
                   help="I reviewed the source. Compile and execute it with my permissions.")
    p.add_argument("--c-only", action="store_true", help="skip OpenMP on machines without libgomp")
    p.add_argument("--cc", default="gcc", help="trusted C compiler executable (default: gcc)")
    a = p.parse_args()
    if not a.trust_code:
        p.error("no code executed: review this checkout first, then explicitly pass --trust-code")
    cc = shutil.which(a.cc)
    if not cc:
        p.error("C compiler not found. Install GCC or use --cc with a compatible compiler.")
    cc = str(Path(cc).resolve())
    try:
        cards = lp.load_deck()
        if a.c_only:
            cards = [d for d in cards if d["topic"] == "C"]
        count = 0
        with tempfile.TemporaryDirectory(prefix="laneproof-") as tmp:
            if not a.c_only:
                n = check_owners(execute(tmp, BENCH, cc, True, "-O2"))
                print(f"PASS: all {n} static schedules matched the OpenMP runtime")
            for d in cards:
                if d["stdout"] is None:
                    print(f"SKIP: {d['id']} (reasoning only)")
                    continue
                for opt in ("-O0", "-O2"):
                    result = execute(tmp, lp.source(d), cc, d["topic"] == "OpenMP", opt)
                    lp.require(result == d["stdout"] + "\n", f"{d['id']} {opt}: got {result!r}, "
                               f"expected {d['stdout']!r} plus newline")
                print(f"PASS: {d['id']} (-O0 and -O2)")
                count += 1
        print(f"Checked {count} deterministic examples at two optimization levels.")
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
