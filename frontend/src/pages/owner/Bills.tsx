import { useTranslation } from 'react-i18next'
import BillList from '../../components/BillList.tsx'

export default function OwnerBills() {
  const { t } = useTranslation()
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('nav.bills')}</h1>
      <BillList base="/o/bills" showFarmer tabs={[
        { key: 'disputed', status: 'disputed' },
        { key: 'pending', status: 'pending' },
        { key: 'agreed', status: 'accepted,auto_accepted,adjusted' },
        { key: 'all' },
      ]} />
    </div>
  )
}
