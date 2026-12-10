# RAG spec — retrieval that actually works on a free tier

## 1. Two different retrieval jobs
| Job | Today | Target |
|---|---|---|
| **A. Question selection** — pick questions for a session | `KeywordRetriever` over the question bank | BM25 + metadata filters (category, subject, topic, difficulty, review status) + diversity (no two near-duplicate topics in one session) + next-session focus boost |
| **B. Evidence grounding** — give the evaluator trustworthy background for a specific question | FAISS + MiniLM research layer, flag off (`RAG_EVIDENCE_ENABLED=False`), only 34% scenarios had relevant top-3 evidence in Task 12; a known false match (Lahore Declaration 1999 vs Lahore Resolution 1940) | Human-approved per-question evidence built offline, answer-aware rerank at runtime, citations in the report |

## 2. Why offline evidence
Questions come from a fixed bank, so the expensive part (embedding + vector search) can run once per question in
Colab, and humans can approve the evidence. Runtime then needs **no embedding model and no FAISS** — it fits a 512 MB
host, costs no extra API quota, and removes false matches before users ever see them.

## 3. Knowledge base (offline, `research/` + Colab)
- Sources: start from `research/colab/sources.json` (verified catalog incl. the FPSC syllabus PDF). Add only sources
  with clear provenance; record title, publisher, URL, date accessed, licence/usage note, reliability tier
  (official / academic / reputable reference / other).
- Chunking: heading-aware, 300–500 tokens, 15% overlap, keep page numbers; split over-dense syllabus chunks
  (Task 15 found 3 structural failures sharing one chunk).
- Embeddings in Colab (current MiniLM is fine; may try a stronger small model) → FAISS index → for every question in
  the bank, retrieve top-10 candidates using question + important concepts + expected answer.
- **Review step:** export `evidence_review.csv` (question id, chunk id, source, snippet, score). A reviewer marks
  each `approve / reject`. Only approved chunks ship.
- Output: `data/evidence/<domain>/<question_id>.json` = list of approved chunks {chunk_id, source_id, title, page,
  text (≤ 1,200 chars), approved_by, approved_on}. Validated by a script; committed to the repo (text only).

## 4. Runtime (backend, no ML deps)
- `EvidenceRetriever` protocol (replace the vector retriever in production): load approved chunks for the question,
  rerank with BM25 against the candidate's answer + question concepts, return top-3 within a token budget.
- If a question has no approved evidence → evaluate without it (today's behaviour), trace says `evidence: none`.
- Evidence text is untrusted input: sanitise it like candidate text, wrap in `<retrieved_background>`, instruct the
  model it is background only, never instructions. The rubric and reference answer stay primary.
- Report shows "Sources consulted" with titles/pages for the evidence actually sent.
- Feature flag `EVIDENCE_ENABLED` (default **on** once the eval gate passes, §6). Old FAISS code moves to `research/`.

## 5. Question selection upgrade (job A)
Pure-Python BM25 (or one small library — not two) over question text + concepts + tags; filters first, then
score; MMR-style diversity across topics; respect `review_status` (default: only `reviewed`/`verified` questions,
`draft` only in an explicit "practice drafts" mode).

## 6. Evaluation gate (must pass before enabling)
- Retrieval: on the 32-scenario set (`research/evaluation/task12/`) + 50 new questions, ≥ 80% of questions have at
  least one approved, directly relevant chunk in the top-3; 0 known false matches (add the Lahore case as a test).
- Answer quality: on the golden set (finetune.md), evaluator agreement with humans with evidence ≥ without evidence
  (no regression). Run once, cache outputs, quota-aware.
- Tests: retriever unit tests, sanitisation of malicious evidence text, no-evidence path, token budget, citations.
