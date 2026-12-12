import { useTranslation } from 'react-i18next'
import type { Slot, SlotState } from '../api/types.ts'
import { digits, timeRange } from '../i18n/format.ts'

const stateCls: Record<SlotState, string> = {
  free: 'border-emerald-300 bg-white text-slate-900 hover:border-emerald-600 hover:bg-emerald-50',
  mine: 'border-blue-300 bg-blue-50 text-blue-900',
  taken: 'border-slate-200 bg-slate-100 text-slate-500',
  past: 'border-slate-200 bg-slate-50 text-slate-400',
  closed: 'border-slate-200 bg-slate-100 text-slate-400',
}

const dotCls: Record<SlotState, string> = {
  free: 'bg-emerald-500',
  mine: 'bg-blue-500',
  taken: 'bg-slate-400',
  past: 'bg-slate-300',
  closed: 'bg-slate-300',
}

/** Slots of one pump on one day. Only `free` slots are selectable (when onSelect is given). */
export default function SlotGrid({ slots, selected, onSelect }: {
  slots: Slot[]
  selected?: number | null
  onSelect?: (slot: Slot) => void
}) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  return (
    <div>
      <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {slots.map((s) => {
          const selectable = !!onSelect && s.state === 'free'
          const isSelected = selected === s.slot_no
          return (
            <li key={s.slot_no}>
              <button
                type="button"
                disabled={!selectable}
                aria-pressed={onSelect ? isSelected : undefined}
                onClick={() => selectable && onSelect?.(s)}
                className={`flex min-h-16 w-full flex-col items-start justify-center rounded-xl border-2 px-3 py-2 text-left transition disabled:cursor-default ${
                  isSelected ? 'border-emerald-700 bg-emerald-700 text-white' : stateCls[s.state]}`}
              >
                <span className="text-xs opacity-80">{t('slot.number', { n: digits(String(s.slot_no), lang) })}</span>
                <span className="text-base font-semibold">{timeRange(s.start, s.end, lang)}</span>
                <span className="text-xs">{t(`slot.state.${s.state}`)}</span>
              </button>
            </li>
          )
        })}
      </ul>
      <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600" aria-label={t('slot.legend')}>
        {(['free', 'mine', 'taken', 'past', 'closed'] as SlotState[]).map((st) => (
          <li key={st} className="flex items-center gap-1.5">
            <span className={`h-2.5 w-2.5 rounded-full ${dotCls[st]}`} aria-hidden="true" />
            {t(`slot.state.${st}`)}
          </li>
        ))}
      </ul>
    </div>
  )
}
