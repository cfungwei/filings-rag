---
status: accepted
---

# XBRL facts score Answers but are never available to the answering code

XBRL facts are the reference that numeric Answers are checked against. If the system could read them while answering, the numeric score would measure a database lookup rather than whether it reads Filings correctly. They therefore sit in their own Postgres schema, and the role used by the app has no permission on it. Only the evaluation and training code can read them.

## Considered Options

- **Let the Generator look up XBRL facts as a tool**: probably the best product for numeric questions, but it removes the thing this project sets out to measure. If it is added later, it needs a different scoring method.
- **Separate them by convention only**: rejected because one careless join would invalidate the results without anyone noticing.

## Consequences

- Reference values come only from facts reported in Corpus Filings, matched by accession number. The SEC's company-facts data also includes later Filings, which may have restated a figure.
- When Corpus Filings disagree, the most recently filed value is the expected one, unless the question names a Filing.
- The same facts are also embedded in each Filing's HTML as invisible tags. The parser uses only text a reader can see, and only tests read the tags, to check that the parser got each figure, unit and date right.
- A fact's sign can differ from the printed one. Apple prints tax payments on employee shares as (4,452), while the fact is positive. Scoring has to allow for this.
- A fact's dates are occasionally wrong. Broadcom's 2025 Filing prints 858 million of revenue under fiscal 2024 but tags it as 2025. The printed figure is the one a reader sees, so it is the expected one.
- Facts are matched on their Period's dates, not on the data's `fy` field, which appears to describe the Filing that reported the fact. Confirm this in Phase 1.
- Some figures have no XBRL fact, or a company-specific tag. Their expected values are checked by hand.
