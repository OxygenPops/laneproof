# Help wanted

These are design proposals, not claims of filed issues, collaborators or adoption. Choose one item, explain the intended outcome in an issue, and keep the patch focused. A complete fix with a regression test is more useful than a collection of superficial changes.

### Model a strided loop
Convert a positive start, exclusive stop and positive step into logical indices, then map those indices to workers. Cover an empty loop, a non-divisible range and a final short chunk. Compare generated owners with the actual runtime in the opt-in verifier. Preserve the current zero-based default.

### Teach shared pointers versus private copies
Write two contrasting examples where `firstprivate(p)` copies a pointer but not its pointee. The safe example should write distinct array slots; the conflicting one must be reasoning-only. Include a state trace that distinguishes the allocation from each pointer object and cites the data-environment rule.

### Explain reduction order without a misleading numeric answer
Design a tiny, bounded floating-point example whose grouping changes its result. Explain the representation assumptions, distinguish a permitted reordering from a data race, and include a deterministic integer control. No exact stdout for a nonportable result.

### Make review harder to memorize
Offer optional, seeded answer permutations in the browser and terminal. Test that feedback, keys and stored answers still refer to the same choice; preserve a stable handout/key pair for instructors.

### Independent runtime checks
Try the trusted deterministic examples with Clang and libomp on a non-GCC platform. Document exact commands, versions and any discrepancy. If flags differ, add a narrowly scoped adapter and a test that preserves GCC behavior. Do not mark a platform supported based only on compilation.

### Accessibility and print layouts
Test the complete wrong-answer and retry path with keyboard-only input and a screen reader. Supply reproducible steps, fix focus or announcement failures, and test the changes at 200% zoom. Check that a printed question is not detached from all its answer options.

### Workshop kit
Design a short lesson plan: one prediction about aliasing, a scheduling experiment, and a transfer problem. Include timing, an explanation prompt and instructor notes. Use feedback from real sessions only with permission; share aggregate outcomes without identifying learners.
