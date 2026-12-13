import { useEffect, useState } from 'react';
import { Activity, BarChart3, Clock, Network, ShieldCheck, Sparkles } from 'lucide-react';
import { LiveScorerModal } from './components/LiveScorerModal';
import { NetworkView } from './components/NetworkView';
import { OverviewView } from './components/OverviewView';
import { TriageView } from './components/TriageView';
import { WorkDossierDrawer } from './components/WorkDossierDrawer';
import { fetchOverview } from './lib/api';
import type { OverviewResponse } from './types/api';

type TabKey = 'overview' | 'triage' | 'network';

export function App() {
  const [activeTab, setActiveTab] = useState<TabKey>('overview');
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [coldStartNotice, setColdStartNotice] = useState(false);
  const [triageTierFilter, setTriageTierFilter] = useState('');
  const [networkIdaFilter, setNetworkIdaFilter] = useState('');
  const [selectedWorkId, setSelectedWorkId] = useState<string | null>(null);
  const [scorerOpen, setScorerOpen] = useState(false);

  useEffect(() => {
    let active = true;
    const coldTimer = window.setTimeout(() => {
      if (active) setColdStartNotice(true);
    }, 3000);

    fetchOverview()
      .then((res) => {
        if (!active) return;
        setOverview(res);
        setColdStartNotice(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Failed to connect to FastAPI backend');
        setColdStartNotice(false);
      })
      .finally(() => {
        window.clearTimeout(coldTimer);
      });

    return () => {
      active = false;
      window.clearTimeout(coldTimer);
    };
  }, []);

  const handleSelectTierFromOverview = (tier: string) => {
    setTriageTierFilter(tier);
    setActiveTab('triage');
  };

  const handleSelectIdaFromOverview = (ida: string) => {
    setNetworkIdaFilter(ida);
    setActiveTab('network');
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-slate-800 bg-slate-950/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-3.5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-500/15 text-sky-400">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-sm font-semibold tracking-tight text-slate-100">
                MPLADS Insight · Uttar Pradesh Audit Workbench
              </h1>
              <p className="text-[11px] text-slate-400">
                18th Lok Sabha · Hybrid Rule + Isolation Forest / LOF Anomaly Detection
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <nav className="inline-flex rounded-xl border border-slate-800 bg-slate-900 p-1 text-xs">
              <button
                type="button"
                onClick={() => setActiveTab('overview')}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium transition ${
                  activeTab === 'overview'
                    ? 'bg-slate-800 text-sky-300'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <BarChart3 className="h-3.5 w-3.5" /> Overview
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('triage')}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium transition ${
                  activeTab === 'triage'
                    ? 'bg-slate-800 text-sky-300'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <Activity className="h-3.5 w-3.5" /> Anomaly Triage
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('network')}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium transition ${
                  activeTab === 'network'
                    ? 'bg-slate-800 text-sky-300'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <Network className="h-3.5 w-3.5" /> Entity Network
              </button>
            </nav>

            <button
              type="button"
              onClick={() => setScorerOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-sky-500/40 bg-sky-500/15 px-3 py-2 text-xs font-medium text-sky-300 transition hover:bg-sky-500/25"
            >
              <Sparkles className="h-3.5 w-3.5" /> Live Scorer
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-7xl px-6 py-6">
        {error && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-300">
            {error} — Make sure the FastAPI backend is running on port 8000 (`uvicorn backend.main:app --reload`).
          </div>
        )}

        {!overview && !error && (
          <div className="space-y-4 py-12 text-center">
            <div className="text-sm text-slate-400">Loading UP audit dataset…</div>
            {coldStartNotice && (
              <div className="mx-auto flex max-w-xl items-center gap-3 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-left text-xs text-amber-200">
                <Clock className="h-4 w-4 shrink-0 text-amber-400" />
                <span>
                  The free-tier API server is waking up from idle — this usually takes ~45 seconds on the first request. The dashboard will load automatically once ready.
                </span>
              </div>
            )}
          </div>
        )}

        {overview && activeTab === 'overview' && (
          <OverviewView
            overview={overview}
            onSelectTier={handleSelectTierFromOverview}
            onSelectIdaNetwork={handleSelectIdaFromOverview}
          />
        )}

        {overview && activeTab === 'triage' && (
          <TriageView
            filterOptions={overview.filter_options}
            initialTier={triageTierFilter}
            onSelectWork={setSelectedWorkId}
          />
        )}

        {overview && activeTab === 'network' && (
          <NetworkView
            filterOptions={overview.filter_options}
            initialIda={networkIdaFilter}
          />
        )}
      </main>

      <WorkDossierDrawer workId={selectedWorkId} onClose={() => setSelectedWorkId(null)} />
      <LiveScorerModal open={scorerOpen} onClose={() => setScorerOpen(false)} />
    </div>
  );
}

export default App;
