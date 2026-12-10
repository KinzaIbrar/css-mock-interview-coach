# Fine-tuning spec — an approach that can actually run

## 1. Facts that shape the plan (re-check before starting)
- The Gemini API (the project's `GEMINI_API_KEY`) currently has **no model that supports fine-tuning**; Google's docs
  say supervised tuning is available on its Cloud platform (Vertex AI / Gemini Enterprise Agent Platform), which
  needs a Google Cloud project with billing. See `research/finetuning/feasibility_and_integration.md`.
- Dev laptops have no GPU and must not run local models. Free GPU training is possible in **Google Colab**.
- `research/finetuning/train|val|test.jsonl` (84/14/14) are **question-generation** examples. The task that most
  needs tuning is **answer evaluation**, for which no human-rated dataset exists yet.
- Check the Gemini API terms before using Gemini outputs as training labels for another model. Default plan: train
  only on human-written or human-corrected labels.

## 2. Target task
Evaluator: input = question, rubric (domain dimensions + band descriptors), reference key points, approved evidence,
candidate answer → output = strict JSON (per-dimension scores 0–10, strengths, weaknesses, missing points,
optional follow-up). Same schema as `agents/schemas.py` so any tuned model drops into `LLMProvider`.

## 3. Data (shared by all tracks)
- `research/finetuning/evaluator/` with `answers.jsonl`: 400+ examples across categories and quality bands
  (strong / adequate / weak / off-topic / injection attempts), from: team-written answers at deliberately varied
  quality, and pilot users' answers **only with research opt-in consent** (safety.md §4), de-identified.
- Labels: two human raters per example using the rubric; disagreements > 2 points resolved by a third.
  Store inter-rater agreement — it is the ceiling for any model.
- Split by question (not by answer) 70/15/15 to avoid leakage. Version the dataset (`v1`, `v2`, …) with a datasheet.

## 4. Track A — calibration without weight changes (production, now, free)
Not fine-tuning, and must be called "prompt calibration" in the report.
- Pick 3–5 anchor examples per category from the train split; insert as few-shot examples in the evaluation prompt.
- Tune prompt wording and band descriptors on the val split; measure on test.
- Ship if within-one-band agreement improves without hurting JSON validity. Quota-aware runner, cached results.

## 5. Track B — real LoRA fine-tune of a small open model (Colab, free GPU)
- Base: a small open instruct model (≈ 1–4B parameters) whose licence allows this use — choose the current best
  option when starting and record why.
- Notebook `research/finetuning/evaluator_lora.ipynb`: load data → chat-format with the exact prompt contract →
  LoRA/QLoRA SFT (PEFT + TRL, or Unsloth) on a Colab T4 → evaluate on the test split → save adapter + merged model
  to Hugging Face Hub (private) or Drive. Fixed seeds; log hyperparameters and metrics to `results.json`.
- Metrics vs baseline (current Gemini prompt and Track A): within-one-band agreement per dimension, mean absolute
  error, JSON validity rate, refusal/injection robustness on the adversarial subset, latency.
- Serving (only if it wins): an `OpenModelProvider` implementing `LLMProvider`, pointing at a hosted endpoint
  configured by env vars, behind `EVALUATOR_PROVIDER=gemini|open_model` (default `gemini`). The labelled fallback
  chain stays. No model runs on dev laptops or the 512 MB backend host.

## 6. Track C — Gemini supervised tuning on Vertex AI (only if the department provides billing/credits)
Use `research/finetuning/training_config.json` as the starting point, convert the evaluator dataset to the required
JSONL format, run a tuning job, evaluate exactly like Track B, and add the tuned model id via the existing provider
pool (one additive client-construction branch, per the feasibility report).

## 7. Decision rule
Adopt a tuned evaluator in production only if, on the held-out test split: agreement with humans is at least
5 points higher than the best non-tuned option, JSON validity ≥ 99%, no regression on injection robustness, and
serving cost/latency fit the budget. Otherwise keep it as a documented research result — that is still a valid FYP outcome.

## 8. Deliverables
Dataset + datasheet, rating guide, notebooks, `results.json` per run, comparison table in
`research/finetuning/RESULTS.md`, provider class + flag (if adopted), and a section for the FYP report.
