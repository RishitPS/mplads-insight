import React, { useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertTriangle, Building2, IndianRupee, Layers } from 'lucide-react';
import { formatInrCompact } from '../lib/api';
import type { OverviewResponse } from '../types/api';

interface OverviewViewProps {
  overview: OverviewResponse;
  onSelectTier: (tier: string) => void;
  onSelectIdaNetwork: (ida: string) => void;
}

const TIER_COLORS: Record<string, string> = {
  Critical: '#f43f5e',
  High: '#f59e0b',
  Medium: '#38bdf8',
  Low: '#10b981',
};

export const OverviewView: React.FC<OverviewViewProps> = ({
  overview,
  onSelectTier,
  onSelectIdaNetwork,
}) => {
  const [selectedThreshold, setSelectedThreshold] = useState<'5L' | '10L' | '25L'>('10L');

  const tierData = (['Critical', 'High', 'Medium', 'Low'] as const).map((tier) => ({
    tier,
    count: overview.risk_tier_counts[tier] ?? 0,
  }));

  const thresholdData = overview.threshold_bins.filter(
    (b) => b.threshold_label === selectedThreshold
  );

  const topHhiChartData = overview.top_hhi_idas.map((item) => ({
    ...item,
    shortIda: item.ida.split('(')[0].slice(0, 18),
  }));

  return (
    <div className="space-y-6">
      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-400">
            <span>Total Sanctioned</span>
            <IndianRupee className="h-4 w-4 text-sky-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-slate-100">
            {formatInrCompact(overview.total_sanctioned_inr)}
          </div>
          <p className="mt-1 text-xs text-slate-400">
            {overview.total_works.toLocaleString()} works · {overview.matched_works.toLocaleString()} matched
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-400">
            <span>Total Disbursed</span>
            <Layers className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-slate-100">
            {formatInrCompact(overview.total_disbursed_inr)}
          </div>
          <p className="mt-1 text-xs text-slate-400">
            {overview.overall_utilization_pct.toFixed(1)}% utilization · {overview.total_transactions.toLocaleString()} tx
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-400">
            <span>Critical + High Risk</span>
            <AlertTriangle className="h-4 w-4 text-amber-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-amber-300">
            {((overview.risk_tier_counts.Critical ?? 0) + (overview.risk_tier_counts.High ?? 0)).toLocaleString()}
          </div>
          <p className="mt-1 text-xs text-slate-400">
            {overview.exact_dup_works_count} duplicate-tx works · {overview.completed_zero_exp_count} zero-exp completed
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-400">
            <span>Vendor Footprint</span>
            <Building2 className="h-4 w-4 text-violet-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-slate-100">
            {overview.unique_vendors.toLocaleString()}
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Across {overview.filter_options.idas.length} IDAs & {overview.filter_options.constituencies.length} constituencies
          </p>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Risk Tier Breakdown */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">Risk Tier Distribution</h3>
              <p className="text-xs text-slate-400">Click any bar to inspect works in Anomaly Triage</p>
            </div>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={tierData} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="tier" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: 8 }}
                />
                <Bar
                  dataKey="count"
                  radius={[6, 6, 0, 0]}
                  cursor="pointer"
                  onClick={(data) => data?.tier && onSelectTier(String(data.tier))}
                >
                  {tierData.map((entry) => (
                    <Cell key={entry.tier} fill={TIER_COLORS[entry.tier] ?? '#38bdf8'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Threshold Bunching Histogram */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">Procurement Threshold Bunching (±15%)</h3>
              <p className="text-xs text-slate-400">Amber = below threshold · Slate = at/above threshold</p>
            </div>
            <div className="inline-flex rounded-lg border border-slate-700 bg-slate-950 p-0.5 text-xs">
              {(['5L', '10L', '25L'] as const).map((thr) => (
                <button
                  key={thr}
                  type="button"
                  onClick={() => setSelectedThreshold(thr)}
                  className={`rounded-md px-2.5 py-1 font-medium transition ${
                    selectedThreshold === thr
                      ? 'bg-amber-500/20 text-amber-300'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  ₹{thr}
                </button>
              ))}
            </div>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={thresholdData} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="bin_label" stroke="#94a3b8" fontSize={11} interval={1} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: 8 }}
                />
                <Bar dataKey="work_count" name="Sanctioned Works" radius={[4, 4, 0, 0]}>
                  {thresholdData.map((entry, idx) => (
                    <Cell
                      key={`${entry.bin_label}-${idx}`}
                      fill={entry.is_below_threshold ? '#f59e0b' : '#475569'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Top 10 Concentrated IDAs */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">Top 10 Concentrated IDAs by Vendor HHI (tx ≥ 10)</h3>
            <p className="text-xs text-slate-400">HHI &gt; 2,500 indicates high single-vendor concentration; click a row to inspect its entity graph</p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-5">
          <div className="h-72 xl:col-span-2">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={topHhiChartData}
                layout="vertical"
                margin={{ top: 4, right: 16, left: 8, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis type="number" domain={[0, 10000]} stroke="#94a3b8" fontSize={11} />
                <YAxis type="category" dataKey="shortIda" width={115} stroke="#94a3b8" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: 8 }}
                />
                <Bar dataKey="hhi" name="Vendor HHI" fill="#fb7185" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="overflow-x-auto xl:col-span-3">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 pr-3 font-medium">IDA</th>
                  <th className="py-2 pr-3 font-medium">Top Vendor</th>
                  <th className="py-2 pr-3 text-right font-medium">Top-1 Share</th>
                  <th className="py-2 pr-3 text-right font-medium">HHI</th>
                  <th className="py-2 text-right font-medium">Disbursed</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {overview.top_hhi_idas.map((row) => (
                  <tr
                    key={row.ida}
                    onClick={() => onSelectIdaNetwork(row.ida)}
                    className="cursor-pointer transition hover:bg-slate-800/50"
                  >
                    <td className="py-2 pr-3 font-medium text-slate-200">{row.ida}</td>
                    <td className="py-2 pr-3 text-slate-300">{row.top_vendor}</td>
                    <td className="py-2 pr-3 text-right text-amber-300">
                      {(row.top1_share * 100).toFixed(1)}%
                    </td>
                    <td className="py-2 pr-3 text-right font-semibold text-rose-300">
                      {row.hhi.toLocaleString()}
                    </td>
                    <td className="py-2 text-right text-slate-300">
                      {formatInrCompact(row.total_disbursed)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};
