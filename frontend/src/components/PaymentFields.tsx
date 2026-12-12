import { useTranslation } from 'react-i18next'
import type { PaymentMethod } from '../api/types.ts'
import Input from './ui/Input.tsx'
import Segmented from './ui/Segmented.tsx'

export interface PaymentFieldValues {
  amount: string
  method: PaymentMethod
  trx: string
  note: string
}

export const EMPTY_PAYMENT: PaymentFieldValues = { amount: '', method: 'cash', trx: '', note: '' }

/** Amount + cash/bKash + TrxID + note, shared by the owner's record form and the farmer's "I paid" form. */
export default function PaymentFields({ value, onChange, errors }: {
  value: PaymentFieldValues
  onChange: (v: PaymentFieldValues) => void
  errors: Record<string, string>
}) {
  const { t } = useTranslation()
  const set = <K extends keyof PaymentFieldValues>(k: K, v: PaymentFieldValues[K]) => onChange({ ...value, [k]: v })
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Input label={t('payment.amount')} type="number" inputMode="numeric" min={1} step={1} value={value.amount}
             onChange={(e) => set('amount', e.target.value)} error={errors.amount_taka} />
      <Segmented label={t('payment.method')} value={value.method} onChange={(m) => set('method', m)}
                 options={[{ value: 'cash', label: t('payment.cash') }, { value: 'bkash', label: 'bKash' }]} />
      {value.method === 'bkash' && (
        <Input label={t('payment.trx')} value={value.trx} maxLength={30} onChange={(e) => set('trx', e.target.value)}
               error={errors.bkash_trx_id} hint={t('common.optional')} />
      )}
      <Input label={t('payment.note')} value={value.note} maxLength={200} onChange={(e) => set('note', e.target.value)}
             hint={t('common.optional')} className={value.method === 'bkash' ? '' : 'sm:col-span-2'} />
    </div>
  )
}
