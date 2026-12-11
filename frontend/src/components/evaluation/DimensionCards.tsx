import { BookOpen, Gavel, HelpCircle, Newspaper, Scale } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { DimensionMeta } from '@/api/types'
import { Card, CardBody } from '@/components/ui/Card'
import { ProgressBar } from '@/components/ui/Badge'
import { formatScore, scoreBand } from '@/utils/format'

// A few known dimension ids get a tailored icon; any other dimension (e.g. a future viva rubric) falls
// back to a generic one below - the label/description always come from the backend's rubric data, never
// hardcoded here.
const DIMENSION_ICONS: Record<string, LucideIcon> = {
  constitutional_understanding: Gavel,
  analytical_depth: Scale,
  subject_expertise: BookOpen,
  policy_awareness: Newspaper,
}

const RING_TONE: Record<'success' | 'primary' | 'warning' | 'danger', string> = {
  success: 'bg-success-soft text-success',
  primary: 'bg-primary-soft text-primary',
  warning: 'bg-warning-soft text-warning',
  danger: 'bg-danger-soft text-danger',
}

/** One evaluation dimension: score (0-10), a short description, and a progress bar. Label/description
 * come from the backend's rubric data (Report.dimension_meta / Dashboard.dimension_meta); the raw id is
 * shown only if that dimension is somehow missing from it. */
export function DimensionCard({ dimension, meta, score, isFocusArea }: { dimension: string; meta?: DimensionMeta; score: number; isFocusArea?: boolean }) {
  const Icon = DIMENSION_ICONS[dimension] ?? HelpCircle
  const label = meta?.label ?? dimension
  const band = scoreBand(score)
  const tone = band.tone === 'success' ? 'success' : band.tone === 'danger' ? 'danger' : band.tone === 'warning' ? 'warning' : 'primary'
  return (
    <Card className="h-full transition-shadow hover:shadow-raised">
      <CardBody className="flex h-full flex-col gap-3">
        <div className="flex items-start justify-between gap-3">
          <span className={`grid size-9 shrink-0 place-items-center rounded-control ${RING_TONE[tone]}`}>
            <Icon className="size-[18px]" aria-hidden />
          </span>
          <div className="text-right">
            <p className="tabular text-xl font-semibold leading-none text-ink">
              {formatScore(score)}<span className="text-xs font-normal text-muted">/10</span>
            </p>
            <p className="mt-0.5 text-xs text-muted">{band.label}</p>
          </div>
        </div>
        <div>
          <h3 className="flex flex-wrap items-center gap-1.5 text-sm font-semibold text-ink">
            {label}
            {isFocusArea && <span className="rounded-full bg-warning-soft px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-warning">Focus area</span>}
          </h3>
          {meta?.description && <p className="mt-1 text-xs leading-relaxed text-muted">{meta.description}</p>}
        </div>
        <ProgressBar className="mt-auto" value={score} max={10} tone={tone} label={`${label}: ${formatScore(score)} out of 10`} />
      </CardBody>
    </Card>
  )
}

/** Grid of dimension cards, one per key in `scores`. `highlightWeakest` marks the lowest-scoring card as
 * a "Focus area" (only when 2+ dimensions are present - with one, "weakest" is meaningless). `meta`
 * supplies each dimension's label/description (from the backend's rubric data); a dimension missing from
 * it still renders, with its raw id as the label. */
export function DimensionCardGrid({ scores, meta, highlightWeakest }: { scores: Record<string, number>; meta?: Record<string, DimensionMeta>; highlightWeakest?: boolean }) {
  const present = Object.keys(scores).filter((c) => scores[c] !== undefined && scores[c] !== null)
  if (present.length === 0) return null
  const weakest = highlightWeakest && present.length > 1
    ? present.reduce((min, c) => (scores[c] < scores[min] ? c : min), present[0])
    : null
  return (
    <div className="grid grid-cols-1 gap-4 min-[30rem]:grid-cols-2 lg:grid-cols-4">
      {present.map((c) => <DimensionCard key={c} dimension={c} meta={meta?.[c]} score={scores[c]} isFocusArea={c === weakest} />)}
    </div>
  )
}
