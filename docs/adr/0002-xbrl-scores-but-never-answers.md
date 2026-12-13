---
status: accepted
---

# XBRL facts score Answers but are never available to the answering code

XBRL facts are the reference that numeric Answers are checked against. If the system could read them while answering, the numeric score would measure a database lookup rather than whether it reads Filings correctly. They therefore sit in their own Postgres schema, and the role used by the app has no permission on it. Only the evaluation and training code can read them.

## Considered Options

- **Let the Generator look up XBRL facts as a tool**: probably the best product for numeric questions, but it removes the thing this project sets out to measure. If it is added later, it needs a different scoring method.
- **Load them from the SEC's company-facts data**: simpler, but it has company-wide totals only. Apple's iPhone sales and Nvidia's Data Center sales are missing, and so is every other product, segment or region figure.
- **Separate them by convention only**: rejected because one careless join would invalidate the results without anyone noticing.

## Consequences

- Reference values come only from the tags inside Corpus Filings, so a later Filing that restates a figure cannot change them. The SEC's company-facts data is used only as a check: its company-wide figures match what we load, sign included.
- When Corpus Filings disagree, the most recently filed value is the expected one, unless the question names a Filing.
- The same facts are also embedded in each Filing's HTML as invisible tags. Two things read them: `xbrl.py`, which fills the facts schema, and the parser's tests, which check each figure, unit and date. The parser itself uses only text a reader can see, and answering code must not import `xbrl.py`.
- A fact's sign can differ from the printed one. Apple prints tax payments on employee shares as (4,452), while the fact is positive. Scoring has to allow for this.
- A fact's dates are occasionally wrong. Broadcom's 2025 Filing prints 858 million of revenue under fiscal 2024 but tags it as 2025. The printed figure is the one a reader sees, so it is the expected one.
- Facts are matched on their Period's dates. The `fy` field in the SEC's data is not the figure's year: it describes the Filing, so 2023 revenue repeated in a 2025 Filing has `fy` 2025.
- Some figures have no XBRL fact, or a company-specific tag. Their expected values are checked by hand.
