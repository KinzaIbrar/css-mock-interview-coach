# Avatar spec — the interviewer

Today: a procedural React Three Fiber avatar (`src/components/avatar/AvatarScene.tsx`, `InterviewerAvatar.tsx`)
with approximate mouth motion and a flat fallback. No licensed model is in the repo.

## 1. Goal
A believable, professional interviewer (or 3 board members in panel mode) that idles naturally, looks at the
candidate, speaks with roughly matching mouth movement, listens attentively, and never slows the interview down.

## 2. Model source (licence must be clean)
- Team creates the characters in **VRoid Studio** (free) and exports **VRM 1.0**. Formal attire, neutral
  professional look; for panel mode 3 distinct board members (e.g. chair + two members). Store in
  `frontend/public/avatar/*.vrm`, each ≤ 10 MB (reduce texture size in VRoid export).
- If a model from VRoid Hub or elsewhere is used, record its licence terms in `frontend/public/avatar/LICENSES.md`
  and only use models whose terms allow this use. Never commit a model without a licence note.

## 3. Rendering
- `@pixiv/three-vrm` with React Three Fiber (already have `three` and `@react-three/fiber`). Add `@react-three/drei`
  only if it replaces hand-written code; don't add two loaders for the same job.
- Lazy-load the avatar chunk and the `.vrm` after the room UI is interactive; show the 2D fallback until ready.
- Lighting: soft key + fill, neutral office backdrop (simple gradient or blurred image), camera at chest height.
- Cap DPR at 1.5, pause the render loop when the tab is hidden, target 30–60 fps on integrated graphics.

## 4. Behaviour states (driven only by real room state)
| State | Behaviour |
|---|---|
| idle | breathing, blinks every 2–6 s (randomised), small head sway, eyes toward camera (`vrm.lookAt`) |
| speaking | mouth driven by speech (see §5), slight head nods at sentence ends, occasional hand/brow emphasis |
| listening | attentive posture, slower blinks, small nods while the candidate's mic is active |
| thinking | while the evaluator call is in flight: glance down/aside, then back |
| panel handover | the active board member turns toward the candidate; others idle and glance at the speaker |
Avatar expressions are about the **avatar**; never infer or display the candidate's emotions.

## 5. Mouth sync (honest approximation)
Browser Speech Synthesis gives no phonemes, so:
- Use `SpeechSynthesisUtterance` `boundary` events (word boundaries) plus a text-to-viseme approximation
  (map letters/vowel groups of the current word to VRM expressions `aa, ih, ou, ee, oh`, ease between them).
- If boundary events don't fire (some voices), fall back to a time-based open/close pattern for the utterance length.
- Label in docs/UI help: "mouth movement is approximate, not lip-sync". Captions are always shown.
- Keep the speech layer behind an interface (`speak(text): Promise<void>` + viseme callback) so a TTS service
  with viseme data could replace it later without touching the avatar.

## 6. Fallbacks
- No WebGL, `prefers-reduced-motion`, low memory (`navigator.deviceMemory < 4`) or load failure → 2D portrait
  with a subtle speaking indicator (and the existing procedural avatar as the middle tier if it's cheap enough).
- A user setting: "Avatar: 3D / Simple / Off".
- Any avatar error is caught by an error boundary and never breaks the interview.

## 7. Tests
- Unit: state machine (room state → avatar state), viseme mapping for sample words, fallback selection logic.
- Component: renders the 2D fallback in jsdom; error boundary keeps the room usable.
- Manual checklist (document results in PROJECT_STATUS.md): Chrome + Edge on a low-spec laptop, fps, memory,
  speech with 2 voices, panel handover, reduced-motion.
