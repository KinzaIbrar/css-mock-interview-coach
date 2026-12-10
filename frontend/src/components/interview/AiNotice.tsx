import { Alert } from '@/components/ui/Feedback'

/** What the user must know about how their answer was (or was not) evaluated by AI. */
export function AiNotice({ source, notice, unknown }: { source: string | null; notice: string | null; unknown?: boolean }) {
  if (unknown) {
    return (
      <Alert tone="warning" title="Your answer was saved">
        We could not show how it was evaluated here (the page reconnected after a dropped connection, or the answer was already recorded from another tab). The evaluation details will appear in your report.
      </Alert>
    )
  }
  if (notice) {
    return (
      <Alert tone="warning" title="Not evaluated by AI">
        {notice}
      </Alert>
    )
  }
  if (source === 'gemini') {
    return <Alert tone="info" live="off">Evaluated by the AI. Your scores and feedback will be in your report when you finish.</Alert>
  }
  return null
}

/** Shown whenever something that looked like a personal ID number, phone number, or email was masked
 * before this answer was sent to the AI. Independent of AiNotice: masking can happen either way the
 * answer was evaluated, so this is rendered alongside it, not as one more branch inside it. */
export function PiiMaskedNotice({ masked }: { masked?: boolean }) {
  if (!masked) return null
  return (
    <Alert tone="info" live="off">
      We noticed what looked like a personal ID number, phone number, or email in your answer and masked it before sending anything to the AI. Your saved answer is unchanged.
    </Alert>
  )
}
