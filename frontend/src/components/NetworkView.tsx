import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Network as NetworkIcon } from 'lucide-react';
import { fetchNetwork, formatInrCompact } from '../lib/api';
import type { FilterOptions, NetworkResponse } from '../types/api';

interface NetworkViewProps {
  filterOptions: FilterOptions;
  initialIda?: string;
}

export const NetworkView: React.FC<NetworkViewProps> = ({ filterOptions, initialIda = '' }) => {
  const [constituency, setConstituency] = useState('');
  const [ida, setIda] = useState(initialIda);
  const [data, setData] = useState<NetworkResponse | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (initialIda) {
      setIda(initialIda);
      setConstituency('');
    }
  }, [initialIda]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    fetchNetwork({
      constituency: constituency || undefined,
      ida: ida || undefined,
      limit: 30,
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
  }, [constituency, ida]);

  const hhiPct = Math.min(100, ((data?.slice_hhi ?? 0) / 10000) * 100);
  const isHighHhi = (data?.slice_hhi ?? 0) >= 2500;

  return (
    <div className="space-y-6">
      {/* Selector Bar */}
      <div className="grid grid-cols-1 gap-4 rounded-xl border border-slate-800 bg-slate-900/70 p-4 md:grid-cols-3">
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-400">Filter by Constituency</label>
          <select
            value={constituency}
            onChange={(e) => {
              setConstituency(e.target.value);
              if (e.target.value) setIda('');
            }}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 focus:border-sky-500 focus:outline-none"
          >
            <option value="">All UP Constituencies</option>
            {filterOptions.constituencies.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs font-medium text-slate-400">Or Filter by IDA</label>
          <select
            value={ida}
            onChange={(e) => {
              setIda(e.target.value);
              if (e.target.value) setConstituency('');
            }}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 focus:border-sky-500 focus:outline-none"
          >
            <option value="">All Implementing Authorities</option>
            {filterOptions.idas.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/70 px-4 py-2">
          <div>
            <div className="text-[11px] uppercase text-slate-400">Slice Vendor HHI</div>
            <div className={`text-xl font-bold ${isHighHhi ? 'text-rose-400' : 'text-emerald-400'}`}>
              {data ? data.slice_hhi.toLocaleString() : '—'}
            </div>
          </div>
          <div className="w-36">
            <div className="mb-1 flex justify-between text-[10px] text-slate-400">
              <span>0</span>
              <span>2,500</span>
              <span>10k</span>
            </div>
            <div className="relative h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
              <div
                className={`h-full rounded-full ${isHighHhi ? 'bg-rose-500' : 'bg-emerald-500'}`}
                style={{ width: `${hhiPct}%` }}
              />
              <div className="absolute left-1/4 top-0 h-full w-0.5 bg-amber-300" />
            </div>
          </div>
        </div>
      </div>

      {loading && <p className="text-sm text-slate-400">Computing entity network…</p>}

      {data && (
        <>
          {/* Summary Pills + Chart */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
            <div className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/70 p-5 lg:col-span-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-slate-100">
                <NetworkIcon className="h-4 w-4 text-sky-400" />
                <span>Entity Graph Summary</span>
              </div>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                  <div className="text-slate-400">Total Slice Spend</div>
                  <div className="mt-1 text-base font-semibold text-slate-100">
                    {formatInrCompact(data.slice_total_disbursed)}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                  <div className="text-slate-400">Unique Vendors</div>
                  <div className="mt-1 text-base font-semibold text-slate-100">
                    {data.slice_unique_vendors.toLocaleString()}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                  <div className="text-slate-400">Graph Nodes</div>
                  <div className="mt-1 text-base font-semibold text-sky-300">{data.nodes.length}</div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                  <div className="text-slate-400">Weighted Edges</div>
                  <div className="mt-1 text-base font-semibold text-violet-300">{data.edges.length}</div>
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 lg:col-span-3">
              <h3 className="mb-3 text-sm font-semibold text-slate-100">Top Vendor Spend Share (%)</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={data.vendor_shares.slice(0, 10)}
                    layout="vertical"
                    margin={{ top: 4, right: 20, left: 10, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis type="number" stroke="#94a3b8" fontSize={11} unit="%" />
                    <YAxis
                      type="category"
                      dataKey="vendor_name_norm"
                      width={150}
                      stroke="#94a3b8"
                      fontSize={10}
                    />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: 8 }}
                    />
                    <Bar dataKey="share_pct" name="Spend Share (%)" fill="#38bdf8" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Top MP -> IDA -> Vendor Triads */}
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="mb-3 text-sm font-semibold text-slate-100">Top MP → IDA → Vendor Triads</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="py-2 pr-3 font-medium">MP</th>
                    <th className="py-2 pr-3 font-medium">IDA</th>
                    <th className="py-2 pr-3 font-medium">Vendor</th>
                    <th className="py-2 pr-3 text-right font-medium">Works</th>
                    <th className="py-2 pr-3 text-right font-medium">Tx</th>
                    <th className="py-2 text-right font-medium">Total Disbursed</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {data.top_triads.map((t, idx) => (
                    <tr key={`${t.mp_name_norm}-${t.vendor_name_norm}-${idx}`} className="hover:bg-slate-800/40">
                      <td className="py-2 pr-3 font-medium text-slate-200">{t.mp_name_norm}</td>
                      <td className="py-2 pr-3 text-slate-400">{t.ida}</td>
                      <td className="py-2 pr-3 font-medium text-amber-300">{t.vendor_name_norm}</td>
                      <td className="py-2 pr-3 text-right text-slate-300">{t.work_count}</td>
                      <td className="py-2 pr-3 text-right text-slate-300">{t.tx_count}</td>
                      <td className="py-2 text-right font-mono font-semibold text-emerald-300">
                        {formatInrCompact(t.total_disbursed)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
