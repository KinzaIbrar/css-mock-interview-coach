import type { DimensionMeta } from '@/api/types'
import { ProgressBar } from '@/components/ui/Badge'

/** One row per evaluation dimension (each scored 0-10 by the backend). `meta` supplies each dimension's
 * label from the backend's rubric data; a dimension missing from it still renders, with its raw id. */
export function CriteriaBars({ scores, meta }: { scores: Record<string, number>; meta?: Record<string, DimensionMeta> }) {
  return (
    <ul className="space-y-4">
      {Object.keys(scores).map((key) => {
        const value = scores[key] ?? 0
        const label = meta?.[key]?.label ?? key
        const tone = value >= 7.5 ? 'success' : value >= 6 ? 'primary' : value >= 4 ? 'warning' : 'danger'
        return (
          <li key={key}>
            <div className="mb-1.5 flex items-baseline justify-between text-sm">
              <span className="font-medium text-ink">{label}</span>
              <span className="tabular text-ink-2"><span className="font-semibold text-ink">{value.toFixed(1)}</span> / 10</span>
            </div>
            <ProgressBar value={value} max={10} tone={tone} label={`${label}: ${value.toFixed(1)} out of 10`} />
          </li>
        )
      })}
    </ul>
  )
}
