# filings-rag: project plan

Updated 12 Dec 2026. Replaces "RAG System Project Plan" (6 Dec 2026). Terms are defined in [CONTEXT.md](../CONTEXT.md), and the reasons behind the main decisions are in [adr/](adr/).

## Goal

Build a question-answering system over US annual reports (SEC 10-K filings), prove how accurate it is, then improve it with fine-tuning and measure the gain.

The hard part, and the part worth showing, is reading long documents full of tables and numbers correctly. Numeric answers are checked against the XBRL figures companies file with the SEC, so most of the scoring is automatic.

It demonstrates:

- **Retrieval:** section- and table-aware parsing, hybrid search and reranking in Postgres with pgvector
- **Evaluation:** a hand-written gold set, a held-out split and a gate on every change
- **Model improvement:** a fine-tuned reranker and generator, compared with untuned and hosted models
- **Deployment:** Docker, CI and a repeatable AWS deployment

If time runs short, drop polish and extra experiments before parsing, evaluation or deployment.

## Scope

Example questions: "What was Microsoft's revenue in fiscal 2024?", "How did Nvidia's gross margin change over three years?", "Which supply-chain risks does Apple list?"

Each answer is short and cites the filing, Item and table. When the filings don't contain the answer, it says so. It never gives investment advice.

**Corpus (frozen):** 30 filings, for filing years 2023 to 2025, from Apple, Microsoft, Nvidia, Alphabet, Amazon, Meta, Broadcom, Oracle, Salesforce and AMD.

**Out of scope:** quarterly reports, non-US filings, earnings calls, user accounts, multi-turn chat and an always-on public site.

## Cost

The target is zero, with two small exceptions accepted on 12 Dec 2026: a short AWS deployment and one Claude comparison.

| Part | How it is run | Cost |
| --- | --- | --- |
| Embedding, reranking, generation, judging | Open models on the RTX 5080 | None (electricity) |
| Fine-tuning | LoRA on the same GPU | None |
| Filings and XBRL data | SEC EDGAR, within its access rules | None |
| CI | Standard GitHub runners, free for public repos | None while the repo is public |
| AWS deployment | Up for a short time, then removed; no new-customer credits, because the owner has had an AWS account before | A few dollars |
| Claude comparison | One run on the Held-out split in Phase 7 | Under $2 (estimate) |

## Architecture

```mermaid
flowchart LR
  subgraph Index
    E[SEC EDGAR] --> P[Parse Items and tables] --> C[Chunk and embed] --> DB[(Postgres + pgvector)]
  end
  subgraph Answer
    Q[Question] --> H[Hybrid search + filters] --> R[Rerank] --> G[Generator] --> V[Check citations] --> A[Answer]
  end
  subgraph Evaluate
    X[(XBRL facts)] --> S[Score]
    GS[Gold set] --> S
  end
  DB --> H
  A --> S
```

The answering code has no access to the XBRL facts ([ADR 0002](adr/0002-xbrl-scores-but-never-answers.md)).

## Tech stack

| Layer | Choice |
| --- | --- |
| Language and tooling | Python 3.12, uv, `pyproject.toml`, src layout, pytest, ruff |
| Parsing | BeautifulSoup or lxml, or an existing EDGAR library if one fits |
| Storage and search | Postgres with pgvector and full-text search |
| Embedding model, reranker | Open models, chosen in Phase 2 and Phase 4; must also run acceptably on CPU |
| Generator | An open model of about 4–8B, served by Ollama; chosen in Phase 3 |
| Hosted comparison | Claude Haiku 5.5 and Sonnet 5.5 through the official Anthropic SDK |
| Fine-tuning | Unsloth, or Hugging Face TRL and PEFT |
| API and page | FastAPI and one minimal web page |
| Packaging and CI | Docker Compose, GitHub Actions |
| Experiment log | A results table in the repo |
| Tracing | One structured log line per question: Configuration, retrieved Chunks, tokens, cost, latency |

`CONTEXT.md`, the ADR format and pytest follow the ai-news repo. The src layout, ruff, uv and `pyproject.toml` are new here.

## Evaluation

### Gold set

100 questions, written and checked by hand and committed before any tuning.

| Type | Tuning split | Held-out split | Total |
| --- | --- | --- | --- |
| Numeric lookup | 18 | 12 | 30 |
| Comparison over years | 12 | 8 | 20 |
| Comparison across companies | 6 | 4 | 10 |
| Text fact | 12 | 8 | 20 |
| Refusal or partial | 12 | 8 | 20 |
| **Total** | **60** | **40** | **100** |

The last type should cover *not in filings*, *out of scope* and *partial*, with most being *not in filings*. Each question records its expected Outcome, expected Answer and Evidence.

### Metrics

| Stage | Metric | How it is scored |
| --- | --- | --- |
| Retrieval | Recall@5, recall@10, MRR | Share of the needed Evidence retrieved, on questions that have Evidence |
| Answer | Numeric and calculation accuracy | Matches the expected value at the precision stated, with the right unit, sign and Period; percentages within ±0.1 points |
| Answer | Faithfulness of text Answers | Tuning split: local Judge. Held-out split: graded by hand, blind to the Generator |
| Answer | Citation validity and correctness | Validity by code; correctness against Evidence |
| Answer | Correct refusals and false refusals | Always reported together |
| Operations | p50 and p95 latency, cost per question | From the logs, separately for GPU and AWS |

"$245.1 billion" therefore matches 245,122 million. Figures with no XBRL fact use a hand-checked value. If Filings disagree, the most recent Filing in the Corpus is correct unless the question names one.

Hand-label 20 text Answers before seeing the Judge's verdicts, and report how often it agrees.

### Experiments

Scored on the Tuning split, changing one thing at a time:

1. Tables as Markdown, one line per row, or both
2. Chunks by Item or by fixed size with overlap
3. Dense, keyword or hybrid search
4. With and without the reranker
5. With and without company and year filters read from the question

### Gate

| Part | Where | Fails when |
| --- | --- | --- |
| Retrieval on the Tuning split | CI, using a published snapshot of the index | Recall@10 drops by more than 3 points |
| Answers on 25 tuning questions | Locally, into a committed results file | More than 2 that passed at baseline now fail |
| Results file check | CI | The file doesn't match the current Configuration |

A change to parsing, chunking or the embedding model needs a new index snapshot, built locally.

## Who does what

The owner does the parts that decide whether the results can be trusted, and the parts an interviewer will ask about. Claude does the plumbing. The owner should still be able to explain every part.

| Phase | Owner | Together | Claude |
| --- | --- | --- | --- |
| 1. Download and parse | Compare a few parsed Tables with the original pages | Chunking rules | Downloader, parser, XBRL facts, `ingest` |
| 2. Gold set and baseline | Write the Gold set; write the first search query, recall@k and MRR | Choose the embedding model | Embedding script, a checker for the Gold set file, reviews |
| 3. Answers | First draft of the prompt; first version of the answer metrics; hand-label 20 text Answers | Work out why 20 wrong Answers failed | Generator interface, citation check, logging, Judge, reviews |
| 4. Experiments | Predict each result first, then choose the Configuration and write ADR 0007 | Read the results table | Experiment runner, hybrid search, reranker |
| 5. Serve and deploy | Set the budget alert, run the deployment, record the demo | Security check before it goes live | API, page, AWS scripts, Gate |
| 6. First results | Grade Held-out text Answers blind; draft the results and failure cases | Edit the README | Charts, confidence intervals |
| 7. Fine-tuning | Choose the training companies and data mix; run the training; explain the result | Review samples of the training questions | Question generator, training and export scripts |

Claude must not write Gold set questions or suggest their answers, and must not see Held-out results before the Configuration is final.

## Phases

About 10–11 weeks at 10–15 hours a week. Phases 0–6 take about 7 and are a finished project on their own.

### Phase 0: Setup (half a week)

**Deliverable:** the `cfungwei/filings-rag` repo, where `docker compose up` starts Postgres with pgvector and CI runs lint and tests.

1. Install WSL2 and Docker Desktop. Neither is on the development PC yet.
2. Create the repo with the tooling above, a README skeleton, `CLAUDE.md`, `CONTEXT.md` and the ADRs.
3. Create separate database roles for the app and the evaluation code, with a test that the app role cannot read XBRL facts.

### Phase 1: Download and parse (weeks 1–2)

**Deliverable:** an `ingest` command that downloads the Corpus and its XBRL facts and stores Chunks with metadata. Running it again adds only what is missing.

1. Download two or three Filings and inspect their sections and tables before writing the parser.
2. Stay within the SEC's limit of 10 requests a second, and cache raw files. The SEC asks for a contact in the User-Agent: read it from an environment variable and never commit it.
3. Split each Filing by Item and extract Tables with captions, units and Periods. Never split a Table without repeating its headers.
4. Cut Chunks of at most 500 tokens from whole paragraphs, without overlap and never across Items. Each Table is its own Chunk, with its notes, as Markdown. Every Chunk starts with its company, Filing year and Item. These are the starting values that Phase 4 tests.
5. Store Filing year and Period as separate fields.
6. Load XBRL facts from the tags inside the Corpus Filings, and check them against the SEC's company-facts data.
7. Test section splitting, table extraction and repeat runs on saved Filings.

### Phase 2: Gold set and baseline (week 3)

**Deliverable:** the committed Gold set and a first scored baseline.

1. Write the Gold set and fix the split before any experiment.
2. Choose an embedding model, build the index and add a `search` command.
3. Implement recall@k and MRR against Evidence, and record the dense-only baseline.

### Phase 3: Answers with citations (week 4)

**Deliverable:** an `ask` command that returns a cited Answer with an Outcome, shows the figures behind any calculation and logs its run.

1. Write the Generator interface with its Ollama implementation. Set the context length explicitly, and fail if a prompt exceeds it.
2. Write a prompt that answers only from the numbered Chunks and ends numeric Answers with a fixed line that code can parse.
3. Check that every Citation points to a retrieved Chunk. Retry once, then return an error.
4. Add the Answer metrics, the Judge and its agreement check.
5. Run once with no Chunks supplied, to see how many numbers the model already knows.

### Phase 4: Retrieval experiments (week 5)

**Deliverable:** a results table for the five experiments and a chosen Configuration, recorded in ADR 0007.

### Phase 5: Serve, deploy and gate (week 6)

**Deliverable:** one command that deploys to AWS and one that removes everything, with measured latency and a recorded demo. The Gate runs on pull requests.

1. Add `/ask`, `/search`, `/health` and `/metrics`, and a page showing the Answer, its Citations with EDGAR links, and a "not investment advice" notice.
2. Estimate the cost of the chosen instance and set a budget alert before deploying.
3. Restrict access by IP address or password while it is up.
4. Publish the index snapshot and turn on the Gate.

### Phase 6: First results (week 7)

**Deliverable:** a README with the architecture, results table, demo and failure cases, including Held-out scores for the untuned system.

### Phase 7: Fine-tuning (weeks 8–11)

**Deliverable:** a before-and-after comparison on the Held-out split and the Numeric set.

1. Choose the Training companies and the Numeric set companies, and commit both lists first.
2. Generate training questions from their Filings and XBRL facts, including unanswerable ones.
3. Fine-tune the reranker and measure retrieval.
4. Fine-tune the Generator with LoRA, export it to Ollama and measure Answers.
5. Compare untuned and tuned local models with Haiku 5.5 and Sonnet 5.5. Set a spend limit on the API key first.
6. Write up what improved, what got worse and why.

## Stretch goals

Only after Phase 7, in this order:

1. **GRPO:** reinforcement learning on the Generator, with XBRL facts as the reward
2. **Calculator tool:** the model calls a function for differences, growth rates and ratios
3. **Scale test:** 20–30 companies as a new Corpus version, reported separately
4. **Quarterly reports** for the same companies

## Risks

| Risk | Response |
| --- | --- |
| Table extraction takes over the schedule | Two weeks for Phase 1; inspect real Filings first |
| The local model is too weak to be useful | Measure in Phase 3 before building further; try another model in the size range |
| Filing year and Period get mixed up | Separate fields, and Gold set questions that test it |
| Training data leaks into evaluation | Company lists committed first, with a test that they don't overlap |
| Fine-tuning shows no gain | Report it; the reranker and Generator are measured separately, so one can still succeed |
| AWS charges continue after the demo | Budget alert, and teardown that checks nothing is left |

## Definition of done

Phases 0–6:

- [ ] Gold set committed, with a results table for the five experiments
- [ ] Held-out scores reported with confidence intervals
- [ ] Correct refusals and false refusals both reported
- [ ] Gate blocks a deliberately worse change
- [ ] AWS deployment repeatable, latency measured and demo recorded
- [ ] Public README with ADRs and failure cases

Phase 7:

- [ ] Tuned and untuned local models compared on the Held-out split and the Numeric set
- [ ] Haiku 5.5 and Sonnet 5.5 compared on the Held-out split
- [ ] Training, Corpus and Numeric set companies shown not to overlap

## Resume bullet

Fill in from the results, and leave out anything not done:

> **Financial Filings RAG.** Built a question-answering system over 30 SEC 10-K filings with table-aware parsing, Postgres/pgvector hybrid search and a cross-encoder reranker, running entirely on local open models. Evaluated on a hand-written 100-question gold set, with numeric answers checked against SEC XBRL data: recall@10 raised from [A]% to [B]%, and held-out numeric accuracy from [C]% to [D]% by fine-tuning the reranker and generator. Deployed with Docker on AWS; a CI gate blocks changes that lower scores.

## Working agreement

- One phase at a time: finish the deliverable, run tests and lint, report the metrics, then wait for approval.
- The owner writes the Gold set and the first version of the retrieval and metrics code. Claude reviews them.
- No retrieval tuning before the Gold set is committed.
