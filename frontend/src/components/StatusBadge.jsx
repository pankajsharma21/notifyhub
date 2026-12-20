const STATUS_STYLES = {
  APPROVED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  SENT: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  SIMULATED: 'bg-sky-50 text-sky-700 border-sky-200',
  PENDING: 'bg-amber-50 text-amber-700 border-amber-200',
  DRAFT: 'bg-slate-100 text-slate-600 border-slate-200',
  LOCAL_ONLY: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  REJECTED: 'bg-rose-50 text-rose-700 border-rose-200',
  FAILED: 'bg-rose-50 text-rose-700 border-rose-200',
  PAUSED: 'bg-orange-50 text-orange-700 border-orange-200',
  SKIPPED_DISABLED: 'bg-slate-100 text-slate-500 border-slate-200',
  SKIPPED_NO_TEMPLATE: 'bg-slate-100 text-slate-500 border-slate-200',
  SKIPPED_MISSING_RECIPIENT: 'bg-amber-50 text-amber-700 border-amber-200',
  SKIPPED_NOT_APPROVED: 'bg-amber-50 text-amber-700 border-amber-200',
};

const STATUS_LABELS = {
  APPROVED: 'Approved',
  SENT: 'Sent',
  SIMULATED: 'Simulated',
  PENDING: 'Pending',
  DRAFT: 'Draft',
  LOCAL_ONLY: 'Local only',
  REJECTED: 'Rejected',
  FAILED: 'Failed',
  PAUSED: 'Paused',
  SKIPPED_DISABLED: 'Skipped (Off)',
  SKIPPED_NO_TEMPLATE: 'No template',
  SKIPPED_MISSING_RECIPIENT: 'No recipient',
  SKIPPED_NOT_APPROVED: 'Not approved',
};

export function StatusBadge({ status }) {
  const style = STATUS_STYLES[status] || 'bg-slate-100 text-slate-600 border-slate-200';
  const label = STATUS_LABELS[status] || status;
  return (
    <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium ${style}`}>
      {label}
    </span>
  );
}
