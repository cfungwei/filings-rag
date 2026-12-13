---
status: accepted
---

# Everything runs on local models by default, and hosted Claude is a one-off comparison

The target running cost is zero. Embedding, reranking, generation, judging and training all run on the owner's RTX 5080 (16 GB), with the Generator served by Ollama. The only paid API use is one comparison run.

The Generator sits behind one small interface, with Ollama and the Anthropic API as its two implementations. The Anthropic one is off unless a key is set. Its purpose is a single comparison of the final Configuration on the Held-out split in Phase 7, estimated at under $2 for Haiku 5.5 and Sonnet 5.5 together.

All Generators use the same numbered Citations, checked by our own code. Claude's built-in citations feature is not used because local models have no equivalent, and different citation methods would make the comparison unfair.

Text Answers on the Held-out split are graded by the owner, without seeing which Generator wrote them. There are only about eight per Generator, so this is practical and more credible than a model's verdict. A local Judge, from a different model family than the Generator, scores text Answers on the Tuning split.

## Considered Options

- **Claude Haiku 5.5 as the default Generator with Opus 5.5 as Judge**: cheap (about $0.13 plus $1 per full run) and likely more accurate, but not free, and fine-tuning needs a local model anyway.
- **No hosted model at all**: free, but the results would have no familiar reference point, which is worth the small cost.

## Consequences

- An untuned 4–8B model will probably make more mistakes than a hosted one. That is acceptable because the result is the measured improvement.
- Context must be budgeted. Ollama's context length has to be set explicitly, since a prompt that exceeds it can be cut without an error.
- GitHub's standard runners have no GPU, so the Gate has two parts. CI scores retrieval. Answers are scored locally into a committed results file, and CI checks that the file matches the current Configuration and meets the margin.
- That second part relies on the owner committing honest results. A self-hosted GPU runner would remove that trust, but attaching one to a public repo would let pull requests run code on the owner's machine.
