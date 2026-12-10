# Dataset spec — a complete CSS interview dataset

Today: 112 hand-written sample questions in `data/questions/` (7 subjects × 16), all `is_sample: true`, unverified.

## 1. What the exam looks like (verify against the current FPSC documents before finalising)
CSS has an MPT screening stage, a written exam of 1,200 marks (600 compulsory + 600 optional from groups I–VII) and a
viva voce of 300 marks; the psychological assessment has no separate marks but informs the viva.
Compulsory papers: English Essay; English (Precis & Composition); General Science & Ability; Current Affairs;
Pakistan Affairs; Islamic Studies **or** Comparative Study of Major Religions.
Official syllabus source: `research/colab/sources.json` → FPSC "Syllabus for CE-2016 and onwards" (archived copy).
Re-check the live FPSC site for CE-2027 changes and record what was checked and when.

## 2. Coverage plan ("complete" for an interview coach)
| Block | Categories | Target |
|---|---|---|
| Viva voce — personal | background & education, motivation for civil service, service-group preference (PAS, PSP, FSP, etc.), strengths/weaknesses, hobbies probed | 120 |
| Viva voce — situational & ethics | integrity dilemmas, public-service scenarios, crisis/governance judgement, conduct rules | 120 |
| Compulsory subjects (interview depth) | Pakistan Affairs, Current Affairs, Islamic Studies, Comparative Study of Major Religions, General Science & Ability, English (communication, essay-style reasoning) | 40 each → 240 |
| Governance & constitution | Constitution of Pakistan, institutions, federalism/18th Amendment, local government, public policy | 80 |
| International relations & foreign policy | neighbours, major powers, multilateral bodies, regional issues | 80 |
| Optional subjects (phase 1) | start with ~10 the team and pilot users choose, e.g. Political Science, International Relations, Public Administration, Governance & Public Policies, Gender Studies, Criminology, Sociology, History of Pakistan & India, Islamic History & Culture, Economics | 25 each → 250 |
| **Total** | | **≈ 890** (balanced easy/medium/hard ≈ 30/45/25) |
Optional subjects beyond phase 1 are added later with the same process.

## 3. Schema v2 (extends today's record; validator updated, unknown fields still rejected)
```json
{
  "id": "pa-0042",
  "domain": "css",
  "category": "compulsory_subject",          // viva_personal | viva_situational | compulsory_subject | governance | ir | optional_subject
  "subject": "Pakistan Affairs",
  "topic": "Constitutional History",
  "syllabus_ref": "FPSC CE-2016+ syllabus, Pakistan Affairs §II",   // required for subject questions
  "difficulty": "medium",
  "question": "...",
  "expected_answer": "...",                  // key points a strong answer covers, not a model essay to memorise
  "important_concepts": ["..."],
  "evaluation_criteria": ["..."],
  "follow_up_seeds": ["..."],                // 1-3 probing follow-ups the board might ask
  "tags": ["constitution"],
  "source_refs": [{"title": "...", "publisher": "...", "url": "...", "page": "...", "accessed": "2026-12-10"}],
  "time_sensitive": false,
  "valid_as_of": null,                       // required date when time_sensitive is true (current affairs)
  "review_status": "draft",                  // draft | reviewed | verified
  "reviewed_by": null, "reviewed_on": null,
  "is_sample": true,
  "generated_with_ai": true
}
```
Rules: `verified` requires ≥ 1 source_ref checked by a human; `time_sensitive` questions expire 6 months after
`valid_as_of` and drop back to `draft`; never claim a question is an official FPSC past question unless quoted from
an official FPSC document with a reference. Opinion questions (situational/ethics) have criteria, not one right answer.

## 4. Production workflow (repeatable per batch of ~25)
1. `data/domains/css/syllabus.json`: subjects → topics from the official syllabus (built once, with page refs).
2. Draft: `backend/scripts/generate_questions.py` (extend it) drafts a batch for one subject/topic set from the
   syllabus topics, in schema v2, `review_status: draft`, `generated_with_ai: true`. Uses Gemini sparingly (quota)
   or the team writes them by hand.
3. Review sheet: export the batch to CSV; a team member checks facts against `source_refs`, edits, and marks
   reviewed/verified. Import back. Two-person rule for `verified`.
4. Validate (`python -m app.rag.validate`), dedupe (exact + near-duplicate), coverage report
   (`python -m app.rag.coverage` → counts by category/subject/topic/difficulty/status vs targets in §2).
5. Build evidence for new questions (rag.md §3).

## 5. Migration of the existing 112
Convert to schema v2 (`category`, `syllabus_ref`, `review_status: draft`), keep ids stable, no content loss.
Existing interviews referencing old questions keep working.

## 6. Tests
Validator for every new rule (required fields per category, time-sensitive dates, verified-needs-source), migration
of v1 records, coverage report numbers, seeding idempotency, and that `draft` questions are excluded from
default sessions.
