# Changelog

## v0.2.0 · 2026-12-30

### Cited answers across line breaks

The extractive provider now rejoins wrapped prose, favors evidence from explicitly requested documents, and rewards sentences that cover a new part of the question. A webhook regression test checks that the answer includes the payload limit, timeout and signature header without repeating an embedded instruction.

### What changed in the results

Both versions ran against the same 12 CPython docstrings and 16 questions with the same scorer. A cited phrase requires the expected text in the answer, a claim and its linked source passage.

| Development check | v1 | v2 |
| --- | ---: | ---: |
| Expected document selected | 12/12 | 12/12 |
| Expected phrase with a valid citation | 8/12 | 12/12 |
| Correct abstentions | 3/4 | 3/4 |

The four additional matches covered symbolic links, archive defaults, temporary files and circular JSON references. Both versions returned an irrelevant description when asked which Python release introduced the JSON decoder.

These examples informed development. They measure phrase coverage on a small sample. The original 90-question neural benchmark remains a v1 result.

[Baseline results](reports/stdlib-v1.json) · [Current results](reports/stdlib-transfer.json) · [Methodology](docs/evaluation-methodology.md#standard-library-development-check)

### Workbench and testing

- Keep filtered document instructions available under an abstention and skip context preparation when the evidence gate stops generation.
- Clear stale answers before submitting a new question and expose the feedback selection to assistive technology.
- Run desktop and mobile browser tests on isolated servers with a separate database. Cover citations, file uploads, retrieval comparisons, charts, history exports and navigation.
- Distinguish saved evaluation results from the active demo configuration.
