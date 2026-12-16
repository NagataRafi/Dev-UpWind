/**
 * Layanan API Pembaca Data Upwind
 * Mengambil file JSON statis dari /data/ yang disediakan oleh generator mock atau pipeline data asli.
 */

import { SystemStatus, FrameIndexItem, FrameBundle, RegionId, ModelIndex, ModelFrameBundle, HuluDataset, DashboardMode, HuluSourceMode } from './types';

// KEPUTUSAN 2026-10-23: Ambang usia data basi 60 menit (sama dengan
// STALE_THRESHOLD_MINUTES di mock/generate_mock_data.py; ubah serentak).
export const DATA_STALE_THRESHOLD_MINUTES = 60;

// Format waktu UTC string ke tampilan WIB (UTC+7)
export function formatToWIB(utcString: string): string {
  try {
    const d = new Date(utcString);
    if (isNaN(d.getTime())) return utcString;
    // Tambah 7 jam untuk WIB
    const wibDate = new Date(d.getTime() + 7 * 60 * 60 * 1000);
    const yyyy = wibDate.getUTCFullYear();
    const mm = String(wibDate.getUTCMonth() + 1).padStart(2, '0');
    const dd = String(wibDate.getUTCDate()).padStart(2, '0');
    const hh = String(wibDate.getUTCHours()).padStart(2, '0');
    const min = String(wibDate.getUTCMinutes()).padStart(2, '0');
    return `${dd}/${mm}/${yyyy} ${hh}:${min} WIB`;
  } catch {
    return utcString;
  }
}

export function formatTimeOnlyWIB(utcString: string): string {
  try {
    const d = new Date(utcString);
    if (isNaN(d.getTime())) return utcString;
    const wibDate = new Date(d.getTime() + 7 * 60 * 60 * 1000);
    const hh = String(wibDate.getUTCHours()).padStart(2, '0');
    const min = String(wibDate.getUTCMinutes()).padStart(2, '0');
    return `${hh}:${min} WIB`;
  } catch {
    return utcString;
  }
}

export async function fetchSystemStatus(): Promise<SystemStatus> {
  const res = await fetch('/data/status.json');
  if (!res.ok) {
    throw new Error(`Gagal memuat status sistem: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchFrameIndex(regionId: RegionId): Promise<FrameIndexItem[]> {
  const res = await fetch(`/data/${regionId}/index.json`);
  if (!res.ok) {
    throw new Error(`Gagal memuat indeks bingkai untuk wilayah ${regionId}: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchFrameBundle(regionId: RegionId, timestampSafe: string): Promise<FrameBundle> {
  const res = await fetch(`/data/${regionId}/${timestampSafe}.json`);
  if (!res.ok) {
    throw new Error(`Gagal memuat data bingkai ${timestampSafe}: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchModelIndex(): Promise<ModelIndex> {
  const res = await fetch('/hasil-model/index.json');
  if (!res.ok) {
    throw new Error(`Gagal memuat indeks hasil model: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchModelBundle(bundleFile: string): Promise<ModelFrameBundle> {
  const res = await fetch(`/hasil-model/${bundleFile}`);
  if (!res.ok) {
    throw new Error(`Gagal memuat bundel hasil model ${bundleFile}: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchHuluDataset(): Promise<HuluDataset> {
  const res = await fetch('/hulu/studi_kasus_g2.json');
  if (!res.ok) {
    throw new Error(`Gagal memuat data studi kasus hulu asap: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchHuluTerkiniDataset(): Promise<HuluDataset> {
  const res = await fetch('/hulu/terkini.json');
  const ct = res.headers.get('content-type') || '';
  if (!res.ok || !ct.includes('application/json')) {
    throw new Error('Data terkini belum dihasilkan');
  }
  try {
    return await res.json();
  } catch {
    throw new Error('Data terkini belum dihasilkan');
  }
}

export function isValidTerkiniDataset(data: unknown): data is HuluDataset {
  if (!data || typeof data !== 'object') return false;
  const obj = data as Partial<HuluDataset>;
  if (!Array.isArray(obj.scenes) || obj.scenes.length === 0) return false;
  const first = obj.scenes[0];
  if (!first || typeof first !== 'object' || !first.metadata) return false;
  return (
    typeof first.metadata.waktu_citra_utc === 'string' &&
    first.metadata.waktu_citra_utc.length > 0 &&
    typeof first.metadata.status === 'string'
  );
}

export async function probeTerkiniDataset(): Promise<HuluDataset | null> {
  try {
    const data = await fetchHuluTerkiniDataset();
    return isValidTerkiniDataset(data) ? data : null;
  } catch {
    return null;
  }
}

export interface InitialRouteResolution {
  mode: DashboardMode;
  huluSource: HuluSourceMode;
  preloadedTerkini: HuluDataset | null;
}

export async function resolveInitialRoute(
  search: string,
  probeFn: () => Promise<HuluDataset | null> = probeTerkiniDataset
): Promise<InitialRouteResolution> {
  const params = new URLSearchParams(search);
  const m = params.get('mode');
  if (m === 'mock') {
    return { mode: 'mock', huluSource: 'g2', preloadedTerkini: null };
  }
  if (m === 'model') {
    return { mode: 'model', huluSource: 'g2', preloadedTerkini: null };
  }
  if (m === 'hulu') {
    const s = params.get('sumber') === 'terkini' ? 'terkini' : 'g2';
    return { mode: 'hulu', huluSource: s, preloadedTerkini: null };
  }
  const terkini = await probeFn();
  if (isValidTerkiniDataset(terkini)) {
    return { mode: 'hulu', huluSource: 'terkini', preloadedTerkini: terkini };
  }
  return { mode: 'model', huluSource: 'g2', preloadedTerkini: null };
}
