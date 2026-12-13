import React, { useEffect, useState } from 'react';
import { X, ShieldAlert, Cpu, Receipt, Scale } from 'lucide-react';
import { fetchWorkDossier, formatInr, tierBadgeClass } from '../lib/api';
import type { WorkDossierResponse } from '../types/api';

interface WorkDossierDrawerProps {
  workId: string | null;
  onClose: () => void;
}

const ScoreBar: React.FC<{ label: string; score: number; colorClass: string }> = ({
  label,
  score,
  colorClass,
}) => (
  <div>
    <div className="mb-1 flex justify-between text-xs">
      <span className="text-slate-300">{label}</span>
      <span className="font-mono font-medium text-slate-100">{score.toFixed(1)}</span>
    </div>
    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
      <div
        className={`h-full rounded-full transition-all ${colorClass}`}
        style={{ width: `${Math.min(100, Math.max(0, score))}%` }}
      />
    </div>
  </div>
);

export const WorkDossierDrawer: React.FC<WorkDossierDrawerProps> = ({ workId, onClose }) => {
  const [dossier, setDossier] = useState<WorkDossierResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!workId) {
      setDossier(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetchWorkDossier(workId)
      .then((res) => {
        if (!cancelled) setDossier(res);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to load dossier');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [workId]);

  if (!workId) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-sm">
      <div className="flex h-full w-full max-w-3xl flex-col border-l border-slate-800 bg-slate-950 shadow-2xl">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-slate-800 px-6 py-4">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="font-mono text-sm font-semibold text-sky-400">{workId}</span>
              {dossier && (
                <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${tierBadgeClass(dossier.risk_tier)}`}>
                  {dossier.risk_tier} ({dossier.composite_risk_score.toFixed(1)})
                </span>
              )}
            </div>
            {dossier && (
              <p className="mt-1 text-xs text-slate-400">
                {dossier.mp_name_norm} · {dossier.constituency_norm} · {dossier.ida}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-800 hover:text-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-6 overflow-y-auto p-6">
          {loading && <p className="text-sm text-slate-400">Loading work audit dossier…</p>}
          {error && <p className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-300">{error}</p>}

          {dossier && (
            <>
              {/* Work Metadata & Amounts */}
              <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                <p className="text-xs font-medium text-slate-400">{dossier.activity_name}</p>
                <p className="mt-1 text-sm text-slate-200">{dossier.work_description || 'No description provided'}</p>
                <div className="mt-4 grid grid-cols-2 gap-4 border-t border-slate-800 pt-3 sm:grid-cols-4">
                  <div>
                    <div className="text-[11px] uppercase text-slate-400">Sanctioned</div>
                    <div className="mt-0.5 text-sm font-semibold text-slate-100">{formatInr(dossier.sanction_amount)}</div>
                  </div>
                  <div>
                    <div className="text-[11px] uppercase text-slate-400">Disbursed</div>
                    <div className="mt-0.5 text-sm font-semibold text-emerald-300">{formatInr(dossier.total_disbursed)}</div>
                  </div>
                  <div>
                    <div className="text-[11px] uppercase text-slate-400">Work Status</div>
                    <div className="mt-0.5 text-xs font-medium text-slate-200">{dossier.work_status}</div>
                  </div>
                  <div>
                    <div className="text-[11px] uppercase text-slate-400">Latency (Rec → Sanc → Disb)</div>
                    <div className="mt-0.5 text-xs font-medium text-slate-200">
                      {dossier.days_to_sanction ?? '—'}d → {dossier.days_sanction_to_first_disbursement ?? '—'}d
                    </div>
                  </div>
                </div>
              </div>

              {/* Risk Sub-scores & ML Ensemble */}
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="space-y-3 rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                  <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
                    <ShieldAlert className="h-4 w-4 text-amber-400" />
                    <span>Rule Risk Sub-Scores (Rule: {dossier.rule_risk_score.toFixed(1)})</span>
                  </div>
                  <ScoreBar label="Financial & Threshold" score={dossier.financial_risk} colorClass="bg-sky-400" />
                  <ScoreBar label="Duplication & Batch" score={dossier.duplication_risk} colorClass="bg-rose-400" />
                  <ScoreBar label="Temporal Latency" score={dossier.latency_risk} colorClass="bg-amber-400" />
                  <ScoreBar label="Vendor Concentration" score={dossier.concentration_risk} colorClass="bg-violet-400" />
                </div>

                <div className="space-y-3 rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                  <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
                    <Cpu className="h-4 w-4 text-sky-400" />
                    <span>Unsupervised ML & Peer Benchmarks</span>
                  </div>
                  <ScoreBar label="Isolation Forest Percentile" score={dossier.iforest_score} colorClass="bg-cyan-400" />
                  <ScoreBar label="Local Outlier Factor Percentile" score={dossier.lof_score} colorClass="bg-indigo-400" />
                  <ScoreBar label="ML Ensemble Score" score={dossier.ml_anomaly_score} colorClass="bg-emerald-400" />

                  <div className="grid grid-cols-2 gap-2 border-t border-slate-800 pt-2 text-xs">
                    <div className="text-slate-400">
                      Peer Median:{' '}
                      <span className="font-medium text-slate-200">
                        {formatInr(dossier.peer_benchmarks.peer_median_sanction_inr)}
                      </span>
                    </div>
                    <div className="text-slate-400">
                      Peer Z-Score:{' '}
                      <span className="font-medium text-slate-200">
                        {dossier.peer_benchmarks.sanction_peer_robust_z.toFixed(2)}
                      </span>
                    </div>
                    <div className="text-slate-400">
                      IDA HHI:{' '}
                      <span className="font-medium text-slate-200">
                        {dossier.peer_benchmarks.ida_vendor_hhi.toLocaleString()}
                      </span>
                    </div>
                    <div className="text-slate-400">
                      Vendor IDA Share:{' '}
                      <span className="font-medium text-slate-200">
                        {(dossier.peer_benchmarks.primary_vendor_ida_spend_share * 100).toFixed(1)}%
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              {/* Explainability Attributions */}
              <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
                  <Scale className="h-4 w-4 text-emerald-400" />
                  <span>Top Risk Attributions (Triggered Rules & Saabas TreeSHAP)</span>
                </div>
                {dossier.top_reasons.length === 0 ? (
                  <p className="text-xs text-slate-400">No elevated anomaly signals triggered for this work.</p>
                ) : (
                  <div className="space-y-2.5">
                    {dossier.top_reasons.map((r, idx) => (
                      <div key={`${r.code}-${idx}`} className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5">
                        <div className="flex items-center justify-between gap-2 text-xs">
                          <div className="flex items-center gap-2">
                            <span
                              className={`rounded px-1.5 py-0.5 font-mono text-[10px] uppercase ${
                                r.source === 'rule'
                                  ? 'bg-amber-500/20 text-amber-300'
                                  : 'bg-sky-500/20 text-sky-300'
                              }`}
                            >
                              {r.source}
                            </span>
                            <span className="font-medium text-slate-200">{r.signal}</span>
                          </div>
                          <span className="font-mono text-xs font-semibold text-rose-300">+{r.impact.toFixed(1)}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Underlying Transactions */}
              <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
                  <Receipt className="h-4 w-4 text-violet-400" />
                  <span>Disbursement Ledger ({dossier.transactions.length} transactions)</span>
                </div>
                {dossier.transactions.length === 0 ? (
                  <p className="text-xs text-slate-400">No expenditure transactions recorded for this work.</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-800 text-slate-400">
                        <tr>
                          <th className="py-2 pr-3 font-medium">Date</th>
                          <th className="py-2 pr-3 font-medium">Vendor</th>
                          <th className="py-2 pr-3 font-medium">Status</th>
                          <th className="py-2 text-right font-medium">Disbursed</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800/60">
                        {dossier.transactions.map((tx, idx) => (
                          <tr key={`${tx.sr_no ?? idx}-${idx}`}>
                            <td className="py-2 pr-3 font-mono text-slate-300">{tx.expenditure_date}</td>
                            <td className="py-2 pr-3 text-slate-200">{tx.vendor_name_norm}</td>
                            <td className="py-2 pr-3 text-slate-400">{tx.payment_status}</td>
                            <td className="py-2 text-right font-mono font-medium text-emerald-300">
                              {formatInr(tx.disbursed_amount)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
