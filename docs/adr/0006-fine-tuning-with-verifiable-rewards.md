---
status: accepted
---

# Fine-tuning starts after the baseline, with training data kept apart by company

Training begins only once the untuned system has been evaluated and deployed, because an improvement cannot be shown without a baseline. The order is:

1. **Reranker**: fine-tune on question and Chunk pairs. It is small, quick to train and measured directly by retrieval scores.
2. **Generator, supervised (LoRA)**: teach the answer format, Citations, Refusals and reading of Tables.
3. **Generator, reinforcement learning (GRPO), as a stretch goal**: reward numeric Answers that match XBRL facts.

XBRL facts make the third step possible: they give an automatic right-or-wrong signal, so no human ratings or reward model are needed. This is reinforcement learning with verifiable rewards and should be described that way, not as RLHF.

Training questions are generated from the Filings and XBRL facts of Training companies. Those companies overlap with neither the Corpus nor the Numeric set, and the Gold set is never trained on.

## Considered Options

- **Classic RLHF**: needs many human preference ratings and a separate reward model, neither practical for one person.
- **DPO**: workable for Refusal behaviour and style, but preference pairs are a weaker signal than a checked number. Left out for now.
- **Train on hosted-model outputs**: costs money, and the provider's terms on training with outputs would need checking. Templates over XBRL facts avoid both.

## Consequences

- The reward must also cover Citations and Refusals. Rewarding numbers alone would teach the Generator to guess.
- Models may remember figures for famous companies. A run with no Chunks supplied shows how much of the numeric score comes from memory.
- 16 GB limits model size, context length and batch size. Training examples use fewer Chunks than live questions if needed, and that difference is reported.
- The final comparison uses the Held-out split and the Numeric set, since 40 questions are too few to show small gains.
