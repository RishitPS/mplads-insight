import React, { useEffect, useState } from 'react';
import { ChevronLeft, ChevronRight, Search } from 'lucide-react';
import { fetchWorks, formatInr, tierBadgeClass } from '../lib/api';
import type { FilterOptions, WorksPageResponse } from '../types/api';

interface TriageViewProps {
  filterOptions: FilterOptions;
  initialTier?: string;
  onSelectWork: (workId: string) => void;
}

export const TriageView: React.FC<TriageViewProps> = ({
  filterOptions,
  initialTier = '',
  onSelectWork,
}) => {
  const [riskTier, setRiskTier] = useState(initialTier);
  const [constituency, setConstituency] = useState('');
  const [workStatus, setWorkStatus] = useState('');
  const [search, setSearch] = useState('');
  const [minScore, setMinScore] = useState<string>('');
  const [sortBy, setSortBy] = useState('composite_risk_score');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState(1);
  const [data, setData] = useState<WorksPageResponse | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setRiskTier(initialTier);
    setPage(1);
  }, [initialTier]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    fetchWorks({
      risk_tier: riskTier || undefined,
      constituency: constituency || undefined,
      work_status: workStatus || undefined,
      search: search || undefined,
      min_score: minScore !== '' ? Number(minScore) : undefined,
      sort_by: sortBy,
      sort_dir: sortDir,
      page,
      page_size: 20,
    })
      .then((res) => {
        if (!cancelled) setData(res);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [riskTier, constituency, workStatus, search, minScore, sortBy, sortDir, page]);

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setSortDir((prev) => (prev === 'desc' ? 'asc' : 'desc'));
    } else {
      setSortBy(col);
      setSortDir('desc');
    }
    setPage(1);
  };

  return (
    <div className="space-y-4">
      {/* Filter Toolbar */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-4 md:grid-cols-5">
        <div className="relative md:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search Work ID, MP, Vendor, or Description…"
            className="w-full rounded-lg border border-slate-700 bg-slate-950 py-2 pl-9 pr-3 text-xs text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
          />
        </div>

        <select
          value={riskTier}
          onChange={(e) => {
            setRiskTier(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 focus:border-sky-500 focus:outline-none"
        >
          <option value="">All Risk Tiers</option>
          {filterOptions.risk_tiers.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>

        <select
          value={constituency}
          onChange={(e) => {
            setConstituency(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 focus:border-sky-500 focus:outline-none"
        >
          <option value="">All Constituencies</option>
          {filterOptions.constituencies.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>

        <div className="flex gap-2">
          <select
            value={workStatus}
            onChange={(e) => {
              setWorkStatus(e.target.value);
              setPage(1);
            }}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 focus:border-sky-500 focus:outline-none"
          >
            <option value="">All Statuses</option>
            {filterOptions.work_statuses.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
          <input
            type="number"
            min={0}
            max={100}
            value={minScore}
            onChange={(e) => {
              setMinScore(e.target.value);
              setPage(1);
            }}
            placeholder="Min Score"
            className="w-24 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-slate-200 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
          />
        </div>
      </div>

      {/* Table */}
      <div className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900/70">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 bg-slate-950/60 text-slate-400">
              <tr>
                <th className="px-4 py-3 font-medium">Work ID</th>
                <th className="px-4 py-3 font-medium">MP / Constituency</th>
                <th className="px-4 py-3 font-medium">Primary Vendor</th>
                <th
                  className="cursor-pointer px-4 py-3 text-right font-medium hover:text-slate-200"
                  onClick={() => toggleSort('sanction_amount')}
                >
                  Sanctioned {sortBy === 'sanction_amount' ? (sortDir === 'desc' ? '↓' : '↑') : ''}
                </th>
                <th
                  className="cursor-pointer px-4 py-3 text-right font-medium hover:text-slate-200"
                  onClick={() => toggleSort('total_disbursed')}
                >
                  Disbursed {sortBy === 'total_disbursed' ? (sortDir === 'desc' ? '↓' : '↑') : ''}
                </th>
                <th
                  className="cursor-pointer px-4 py-3 text-right font-medium hover:text-slate-200"
                  onClick={() => toggleSort('rule_risk_score')}
                >
                  Rule {sortBy === 'rule_risk_score' ? (sortDir === 'desc' ? '↓' : '↑') : ''}
                </th>
                <th
                  className="cursor-pointer px-4 py-3 text-right font-medium hover:text-slate-200"
                  onClick={() => toggleSort('ml_anomaly_score')}
                >
                  ML {sortBy === 'ml_anomaly_score' ? (sortDir === 'desc' ? '↓' : '↑') : ''}
                </th>
                <th
                  className="cursor-pointer px-4 py-3 text-right font-medium hover:text-slate-200"
                  onClick={() => toggleSort('composite_risk_score')}
                >
                  Composite {sortBy === 'composite_risk_score' ? (sortDir === 'desc' ? '↓' : '↑') : ''}
                </th>
                <th className="px-4 py-3 font-medium">Top Signal</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {loading && (
                <tr>
                  <td colSpan={9} className="px-4 py-8 text-center text-slate-400">
                    Loading works…
                  </td>
                </tr>
              )}
              {!loading &&
                data?.items.map((w) => (
                  <tr
                    key={w.work_id}
                    onClick={() => onSelectWork(w.work_id)}
                    className="cursor-pointer transition hover:bg-slate-800/50"
                  >
                    <td className="px-4 py-3 font-mono text-sky-400">{w.work_id}</td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-200">{w.mp_name_norm}</div>
                      <div className="text-[11px] text-slate-400">{w.constituency_norm}</div>
                    </td>
                    <td className="max-w-[180px] truncate px-4 py-3 text-slate-300">
                      {w.primary_vendor || '—'}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-slate-200">
                      {formatInr(w.sanction_amount)}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-emerald-300">
                      {formatInr(w.total_disbursed)}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-slate-300">
                      {w.rule_risk_score.toFixed(1)}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-slate-300">
                      {w.ml_anomaly_score.toFixed(1)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span className={`inline-block rounded-full px-2 py-0.5 font-mono font-semibold ${tierBadgeClass(w.risk_tier)}`}>
                        {w.composite_risk_score.toFixed(1)}
                      </span>
                    </td>
                    <td className="max-w-[260px] truncate px-4 py-3 text-slate-400">
                      {w.top_reasons[0]?.signal ?? 'Normal baseline'}
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {data && (
          <div className="flex items-center justify-between border-t border-slate-800 px-4 py-3 text-xs text-slate-400">
            <span>
              Showing page <strong className="text-slate-200">{data.page}</strong> of{' '}
              <strong className="text-slate-200">{data.total_pages}</strong> ({data.total.toLocaleString()} works)
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-slate-200 disabled:opacity-40"
              >
                <ChevronLeft className="h-3.5 w-3.5" /> Prev
              </button>
              <button
                type="button"
                disabled={page >= data.total_pages}
                onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-slate-200 disabled:opacity-40"
              >
                Next <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
