# What the lab models

## C

The exercises are C11 fragments inside `main` with `stdio.h` available. See the [WG14 N1570 committee draft](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf): §6.5.2.1 (array subscripting), §6.5.2.4 (postfix increment), §6.5.5 (division and remainder), §6.5.6 (pointer arithmetic) and §6.5.13 (logical AND). In these examples, pointers remain inside their arrays, all division operands are positive and small integer operations fit the required range.

## OpenMP

Code assumes an enabled OpenMP implementation and the team sizes shown. A request alone does not force every runtime to provide that team. The opt-in scheduler check verifies team sizes on its own test machine. Trace explanations show logical steps, not timestamps or a debugger capture.

- **Static, explicit chunk.** For zero-based logical iteration `k`, chunk size `c > 0` and actual team size `t > 0`, assign `floor(k/c) % t`. The final chunk may be short. This rule does not describe `schedule(static)` with an omitted size or `schedule(dynamic)`. For a rectangular collapsed loop with unit increments, number iterations in the original nested-loop order. [OpenMP 5.1, worksharing loops](https://www.openmp.org/spec-html/5.1/openmpsu48.html).
- **Data environment.** [firstprivate](https://www.openmp.org/spec-html/5.2/openmpsu38.html) initializes distinct copies. [lastprivate](https://www.openmp.org/spec-html/5.2/openmpsu39.html) uses the sequentially last assignment in this exercise, not the last worker to return. [Reduction](https://www.openmp.org/spec-html/5.2/openmpsu52.html) includes the original value once when the partial values are combined. Integer addition is exact for these small inputs.
- **Synchronization.** A barrier separates the two phases in `fence-between-phases`. Atomic capture in `atomic-ticket` protects the modification and old-value capture of the shared counter. It does not impose thread-ID order. A joining barrier after an unsynchronized shared update does not remove the data race. See the [OpenMP 5.2 specification](https://www.openmp.org/wp-content/uploads/OpenMP-API-Specification-5-2.pdf), especially §§1.4.1, 15.3.1 and 15.8.4.

The project does not interpret arbitrary C, instrument a live team or prove a program correct. Its hand-authored traces can be wrong. Report inconsistencies using the exercise issue template.
