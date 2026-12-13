import type {
  NetworkResponse,
  OverviewResponse,
  ScoreWorkRequest,
  ScoreWorkResponse,
  WorkDossierResponse,
  WorksPageResponse,
} from '../types/api';

const RAW_API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';
const API_BASE = RAW_API_BASE.replace(/\/+$/, '');

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${url}`, init);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export function fetchOverview(): Promise<OverviewResponse> {
  return requestJson<OverviewResponse>('/api/overview');
}

export interface WorksQueryParams {
  risk_tier?: string;
  district?: string;
  ida?: string;
  constituency?: string;
  work_status?: string;
  min_score?: number;
  max_score?: number;
  search?: string;
  sort_by?: string;
  sort_dir?: 'asc' | 'desc';
  page?: number;
  page_size?: number;
}

export function fetchWorks(params: WorksQueryParams): Promise<WorksPageResponse> {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') {
      qs.set(k, String(v));
    }
  });
  return requestJson<WorksPageResponse>(`/api/works?${qs.toString()}`);
}

export function fetchWorkDossier(workId: string): Promise<WorkDossierResponse> {
  return requestJson<WorkDossierResponse>(`/api/works/${encodeURI(workId)}`);
}

export function fetchNetwork(params: {
  constituency?: string;
  ida?: string;
  min_spend?: number;
  min_hhi?: number;
  limit?: number;
}): Promise<NetworkResponse> {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') {
      qs.set(k, String(v));
    }
  });
  return requestJson<NetworkResponse>(`/api/network?${qs.toString()}`);
}

export function scoreCustomWork(payload: ScoreWorkRequest): Promise<ScoreWorkResponse> {
  return requestJson<ScoreWorkResponse>('/api/score', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function formatInr(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(value);
}

export function formatInrCompact(value: number): string {
  if (value >= 1e7) return `₹${(value / 1e7).toFixed(2)} Cr`;
  if (value >= 1e5) return `₹${(value / 1e5).toFixed(2)} L`;
  return formatInr(value);
}

export function tierBadgeClass(tier: string): string {
  switch (tier) {
    case 'Critical':
      return 'bg-rose-500/20 text-rose-300 border border-rose-500/40';
    case 'High':
      return 'bg-amber-500/20 text-amber-300 border border-amber-500/40';
    case 'Medium':
      return 'bg-sky-500/20 text-sky-300 border border-sky-500/40';
    default:
      return 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40';
  }
}
