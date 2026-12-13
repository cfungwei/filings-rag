---
status: accepted
---

# The Corpus is frozen, and the Gold set points to Evidence rather than Chunks

Every experiment runs on the same 30 Filings: Filing years 2023 to 2025 for Apple, Microsoft, Nvidia, Alphabet, Amazon, Meta, Broadcom, Oracle, Salesforce and AMD. Adding Filings makes retrieval harder and can turn an unanswerable question into an answerable one, so scores taken before and after would not be comparable.

Gold set questions record Evidence (Filing, Item, and a Table or verbatim quote) instead of Chunk identifiers. Two of the planned experiments change how Chunks are made, which would invalidate any Chunk-based label. A retrieved Chunk counts as a hit if it contains the Evidence.

The 100 questions are divided into a Tuning split of 60 and a Held-out split of 40 with the same mix of question types. Choosing the best Configuration and reporting its score on the same questions would overstate it.

## Considered Options

- **Grow to 20–30 companies after Phase 2** (the original plan): now a stretch goal, reported as a separate scale test on a new Corpus version.
- **"The last three fiscal years"**: rejected because companies' year-ends differ, so the set would be uneven and would change over time.
- **Tune and report on all 100 questions**: more precise, but biased upwards.

## Consequences

- Answerable means "stated in any Corpus Filing". Filings repeat earlier Periods, so a filter on Filing year alone can exclude valid Evidence.
- With 40 held-out questions, one question is worth 2.5 points. Results are reported with confidence intervals, and small differences are not claimed as wins.
