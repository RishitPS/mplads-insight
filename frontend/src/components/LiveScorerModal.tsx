import React, { useState } from 'react';
import { Sparkles, X } from 'lucide-react';
import { scoreCustomWork, tierBadgeClass } from '../lib/api';
import type { ScoreWorkRequest, ScoreWorkResponse } from '../types/api';

interface LiveScorerModalProps {
  open: boolean;
  onClose: () => void;
}

const DEFAULT_FORM: ScoreWorkRequest = {
  sanction_amount: 985000,
  total_disbursed: 985000,
  payment_count: 1,
  work_status: 'Physical Inspection',
  primary_vendor: 'TEST ENTERPRISES',
  exact_dup_tx_count: 0,
  max_same_day_vendor_batch_size: 1,
  disbursement_cv: 0,
  recommendation_to_sanction_days: 75,
  sanction_to_first_disbursement_days: 90,
  stalled_work_age_days: 0,
  sanction_peer_robust_z: 0.5,
  sanction_activity_robust_z: 0.4,
  sanction_latency_peer_robust_z: 0.2,
  disbursement_latency_peer_robust_z: 0.1,
  ida_vendor_hhi: 3200,
  constituency_vendor_hhi: 2800,
  primary_vendor_ida_spend_share: 0.45,
  mp_vendor_repeat_spend_share: 0.35,
  vendor_ida_degree: 1,
  vendor_mp_degree: 1,
};

export const LiveScorerModal: React.FC<LiveScorerModalProps> = ({ open, onClose }) => {
  const [form, setForm] = useState<ScoreWorkRequest>(DEFAULT_FORM);
  const [result, setResult] = useState<ScoreWorkResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const handleScore = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await scoreCustomWork(form);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Scoring failed');
    } finally {
      setLoading(false);
    }
  };

  const numField = (label: string, key: keyof ScoreWorkRequest, step = '1') => (
    <div>
      <label className="mb-1 block text-[11px] font-medium text-slate-400">{label}</label>
      <input
        type="number"
        step={step}
        value={Number(form[key] ?? 0)}
        onChange={(e) => setForm({ ...form, [key]: Number(e.target.value) })}
        className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
      />
    </div>
  );

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-800 bg-slate-950 p-6 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-sky-400" />
            <h2 className="text-sm font-semibold text-slate-100">Real-Time What-If Anomaly Scorer</h2>
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-800">
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleScore} className="mt-4 space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {numField('Sanction Amount (₹)', 'sanction_amount', '1000')}
            {numField('Total Disbursed (₹)', 'total_disbursed', '1000')}
            {numField('Payment Count', 'payment_count')}
            {numField('Exact Duplicate Tx', 'exact_dup_tx_count')}
            {numField('Same-Day Batch Size', 'max_same_day_vendor_batch_size')}
            {numField('IDA Vendor HHI (0-10k)', 'ida_vendor_hhi', '100')}
            {numField('Vendor IDA Share (0-1)', 'primary_vendor_ida_spend_share', '0.05')}
            {numField('MP Repeat Share (0-1)', 'mp_vendor_repeat_spend_share', '0.05')}
            {numField('Stalled Age (Days)', 'stalled_work_age_days')}
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="submit"
              disabled={loading}
              className="rounded-lg bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-sky-400 disabled:opacity-50"
            >
              {loading ? 'Scoring…' : 'Run Live Inference'}
            </button>
          </div>
        </form>

        {error && <p className="mt-3 text-xs text-rose-400">{error}</p>}

        {result && (
          <div className="mt-5 space-y-3 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="flex items-center justify-between">
              <div className="text-xs text-slate-400">
                Rule: <strong className="text-slate-200">{result.rule_risk_score}</strong> · ML:{' '}
                <strong className="text-slate-200">{result.ml_anomaly_score}</strong>
              </div>
              <span className={`rounded-full px-3 py-0.5 text-xs font-semibold ${tierBadgeClass(result.risk_tier)}`}>
                {result.risk_tier} — {result.composite_risk_score.toFixed(1)}
              </span>
            </div>
            <div className="space-y-1.5">
              {result.top_reasons.map((r, i) => (
                <div key={i} className="flex justify-between text-xs text-slate-300">
                  <span>
                    <span className="font-mono text-sky-400">[{r.code}]</span> {r.signal}
                  </span>
                  <span className="font-mono text-rose-300">+{r.impact.toFixed(1)}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
