# filings-rag

Answers plain-English questions about US companies' annual reports (SEC 10-K filings), citing the filing, section and table, and measures how often it is right.

## Language

### Filings

**Filing**:
One company's annual report (Form 10-K) for one fiscal year, as published on SEC EDGAR.
_Avoid_: Report, document, 10-K (as a separate concept)

**Filing year**:
The fiscal year a Filing reports on, as the company names it. Nvidia's Filing year 2025 ended in January 2025.
_Avoid_: Year (unqualified), calendar year, filing date

**Period**:
The dates a figure describes: a start and end for flows such as revenue, a single date for balances such as cash. One Filing states figures for several Periods, so a Period is never inferred from the Filing year.
_Avoid_: Year (unqualified), fiscal year (for a figure)

**Item**:
A numbered section of a Filing that the SEC form defines, such as Item 1A (Risk Factors).
_Avoid_: Section (as a separate concept), chapter

**Table**:
One table in a Filing, with its caption, units and Periods.

**Chunk**:
A piece of a Filing that is indexed and retrieved as a unit. Chunks change whenever the Configuration's chunking does, so nothing permanent refers to one.
_Avoid_: Passage, document, node

**Corpus**:
The fixed, versioned set of Filings that questions are asked about. Changing which Filings are in it makes a new version, and scores from different versions are not compared.
_Avoid_: Dataset, index, knowledge base

**XBRL fact**:
A figure the company itself tagged in its Filing, with a concept, unit and Period, and sometimes a breakdown such as a product or segment. Used to score and to train, never shown to the Generator as a source.
_Avoid_: Ground truth, official number

### Answering

**Generator**:
The language model that writes the Answer from retrieved Chunks. It may be local or hosted, tuned or untuned.
_Avoid_: LLM, bot, assistant

**Configuration**:
Everything that can change a score: parsing, chunking, search, reranking, filters, prompt and Generator. Each has an identifier that is recorded with its results.
_Avoid_: Variant, setup, pipeline

**Answer**:
What the system returns for a question, with exactly one **Outcome**:
- *answered*: everything asked for is stated and cited
- *partial*: some of what was asked for was found, and the Answer says what is missing
- *not in filings*: the Corpus does not contain it
- *out of scope*: advice, predictions, or companies outside the Corpus

**Refusal**:
An Answer whose Outcome is *not in filings* or *out of scope*. A Refusal of an answerable question is a **false refusal**, and the two rates are always reported together.
_Avoid_: Failure, error, "I don't know"

**Citation**:
A numbered pointer from a claim in an Answer to a retrieved Chunk, shown to the reader as Filing, Item and Table. A Citation is *valid* if it points to a retrieved Chunk, and *correct* if that Chunk supports the claim.
_Avoid_: Source, reference, footnote

### Evaluation

**Gold set**:
The 100 questions the owner wrote and checked by hand, with expected Answers and Evidence. Never used for training.
_Avoid_: Test set, benchmark, ground truth

**Evidence**:
The place in a Filing that states an expected Answer: the Filing, the Item, and a Table or a short verbatim quote. A question can list several places that each suffice, and a comparison needs Evidence for every figure it uses.
_Avoid_: Gold chunk, relevant document

**Answerable**:
Said of a question whose Evidence exists somewhere in the Corpus, whichever Filing states it. A 2021 figure is answerable if a 2023 Filing repeats it.

**Tuning split**:
The 60 Gold set questions used to compare Configurations and to run the Gate.
_Avoid_: Dev set, training set, validation set

**Held-out split**:
The 40 Gold set questions run only on final Configurations. Headline scores come from here.
_Avoid_: Test set

**Numeric set**:
Automatically generated numeric questions about companies that are in neither the Corpus nor the Training companies. It is large enough to show small differences between Generators.
_Avoid_: Synthetic gold set, test set

**Training companies**:
The companies whose Filings and XBRL facts may be used for training. They never overlap with the Corpus or the Numeric set.

**Judge**:
A local model that scores text Answers on the Tuning split. Its agreement with the owner's own labels is always reported.
_Avoid_: Evaluator, grader (for a model)

**Gate**:
The check that fails a change when scores fall below the committed baseline by more than the allowed margin.
_Avoid_: Regression test, check
