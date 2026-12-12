import { useTranslation } from 'react-i18next'
import BillList from '../../components/BillList.tsx'

export default function FarmerBills() {
  const { t } = useTranslation()
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('nav.bills')}</h1>
      <BillList base="/f/bills" tabs={[
        { key: 'needs_answer', status: 'pending,kept' },
        { key: 'agreed', status: 'accepted,auto_accepted,adjusted' },
        { key: 'disputed', status: 'disputed' },
        { key: 'all' },
      ]} />
    </div>
  )
}
