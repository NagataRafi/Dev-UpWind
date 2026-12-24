/**
 * Layanan API Pembaca Data Upwind
 * Mengambil file JSON statis dari /data/, /hasil-model/, dan /hulu/ dengan penanganan galat HTML SPA yang ramah.
 */

import {
  SystemStatus,
  FrameIndexItem,
  FrameBundle,
  RegionId,
  ModelIndex,
  ModelFrameBundle,
  HuluDataset,
  KerawananDataset,
  DashboardMode,
  HuluSourceMode
} from './types';

// KEPUTUSAN 2026-10-23: Ambang usia data basi 60 menit (sama dengan
// STALE_THRESHOLD_MINUTES di mock/generate_mock_data.py; ubah serentak).
export const DATA_STALE_THRESHOLD_MINUTES = 60;

export const FRIENDLY_DATA_UNAVAILABLE_PREFIX =
  'Data untuk tampilan ini tidak tersedia pada instalasi ini';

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

/**
 * Mengambil dan mengurai JSON dengan pemeriksaan HTML fallback (awal "<" atau content-type text/html)
 * serta status HTTP non-2xx agar tidak memunculkan "Unexpected token '<'".
 */
export async function fetchJsonFriendly<T>(
  url: string,
  fetchImpl: typeof fetch = fetch
): Promise<T> {
  let res: Response;
  try {
    res = await fetchImpl(url);
  } catch (err) {
    console.error(`[Upwind] Gagal mengambil ${url}:`, err);
    throw new Error(`${FRIENDLY_DATA_UNAVAILABLE_PREFIX} (${url})`);
  }

  let text = '';
  try {
    text = await res.text();
  } catch (err) {
    console.error(`[Upwind] Gagal membaca badan respons ${url}:`, err);
    throw new Error(`${FRIENDLY_DATA_UNAVAILABLE_PREFIX} (${url})`);
  }

  const ct = (res.headers.get('content-type') || '').toLowerCase();
  const trimmed = text.trimStart();
  if (!res.ok || ct.includes('text/html') || trimmed.startsWith('<')) {
    console.error(
      `[Upwind] Berkas ${url} tidak valid/tidak tersedia (HTTP ${res.status} ${res.statusText}, content-type="${ct}", cuplikan="${trimmed.slice(0, 60)}")`
    );
    throw new Error(`${FRIENDLY_DATA_UNAVAILABLE_PREFIX} (${url})`);
  }

  try {
    return JSON.parse(text) as T;
  } catch (err) {
    console.error(`[Upwind] Gagal mengurai JSON dari ${url}:`, err);
    throw new Error(`${FRIENDLY_DATA_UNAVAILABLE_PREFIX} (${url})`);
  }
}

export async function fetchSystemStatus(): Promise<SystemStatus> {
  return fetchJsonFriendly<SystemStatus>('/data/status.json');
}

export async function fetchFrameIndex(regionId: RegionId): Promise<FrameIndexItem[]> {
  return fetchJsonFriendly<FrameIndexItem[]>(`/data/${regionId}/index.json`);
}

export async function fetchFrameBundle(
  regionId: RegionId,
  timestampSafe: string
): Promise<FrameBundle> {
  return fetchJsonFriendly<FrameBundle>(`/data/${regionId}/${timestampSafe}.json`);
}

export async function fetchModelIndex(): Promise<ModelIndex> {
  return fetchJsonFriendly<ModelIndex>('/hasil-model/index.json');
}

export async function fetchModelBundle(bundleFile: string): Promise<ModelFrameBundle> {
  return fetchJsonFriendly<ModelFrameBundle>(`/hasil-model/${bundleFile}`);
}

export async function fetchHuluDataset(): Promise<HuluDataset> {
  return fetchJsonFriendly<HuluDataset>('/hulu/studi_kasus_g2.json');
}

async function _fetchHuluJsonIfValid(
  urlPath: string,
  fetchImpl: typeof fetch = fetch
): Promise<HuluDataset | null> {
  try {
    const data = await fetchJsonFriendly<unknown>(urlPath, fetchImpl);
    return isValidTerkiniDataset(data) ? data : null;
  } catch {
    return null;
  }
}

export interface TerkiniFetchResult {
  dataset: HuluDataset;
  fromFallback: boolean;
  fetchedPath: string;
}

export async function fetchHuluTerkiniDatasetForRegion(
  regionId?: RegionId,
  fetcher: (path: string) => Promise<HuluDataset | null> = _fetchHuluJsonIfValid
): Promise<TerkiniFetchResult> {
  if (regionId) {
    const perWilayahPath = `/hulu/terkini_${regionId}.json`;
    const perWilayah = await fetcher(perWilayahPath);
    if (perWilayah) {
      return { dataset: perWilayah, fromFallback: false, fetchedPath: perWilayahPath };
    }
    const fallback = await fetcher('/hulu/terkini.json');
    if (fallback) {
      return {
        dataset: fallback,
        fromFallback: true,
        fetchedPath: '/hulu/terkini.json'
      };
    }
    throw new Error(`${FRIENDLY_DATA_UNAVAILABLE_PREFIX} (${perWilayahPath})`);
  }

  // Tanpa ?wilayah=: periksa terkini.json, lalu terkini_kalteng.json, lalu terkini_riau.json secara paralel
  const candidates = ['/hulu/terkini.json', '/hulu/terkini_kalteng.json', '/hulu/terkini_riau.json'];
  const results = await Promise.all(candidates.map((p) => fetcher(p)));
  for (let i = 0; i < candidates.length; i += 1) {
    const found = results[i];
    if (found) {
      return {
        dataset: found,
        fromFallback: false,
        fetchedPath: candidates[i]
      };
    }
  }
  throw new Error(`${FRIENDLY_DATA_UNAVAILABLE_PREFIX} (/hulu/terkini.json)`);
}

export function cekKetidakcocokanWilayahTerkini(
  dataset: HuluDataset | null,
  wilayahDiminta: RegionId
): { diminta: RegionId; tersedia: string } | null {
  const tersedia = dataset?.scenes?.[0]?.metadata?.region_id;
  if (typeof tersedia === 'string' && tersedia.length > 0 && tersedia !== wilayahDiminta) {
    return { diminta: wilayahDiminta, tersedia };
  }
  return null;
}

export async function fetchHuluTerkiniDataset(regionId?: RegionId): Promise<HuluDataset> {
  const { dataset } = await fetchHuluTerkiniDatasetForRegion(regionId);
  return dataset;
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

export async function probeTerkiniDataset(
  regionId?: RegionId,
  fetcher?: (path: string) => Promise<HuluDataset | null>
): Promise<HuluDataset | null> {
  try {
    const { dataset } = await fetchHuluTerkiniDatasetForRegion(regionId, fetcher);
    return dataset;
  } catch {
    return null;
  }
}

export interface ModeAvailabilityFlags {
  terkini: boolean;
  huluG2: boolean;
  model: boolean;
  mock: boolean;
}

export interface ModeAvailabilityResult extends ModeAvailabilityFlags {
  preloadedTerkini: HuluDataset | null;
}

async function _probeJsonEndpoint(
  url: string,
  validator?: (data: unknown) => boolean,
  fetchImpl: typeof fetch = fetch
): Promise<boolean> {
  try {
    const data = await fetchJsonFriendly<unknown>(url, fetchImpl);
    return validator ? validator(data) : true;
  } catch {
    return false;
  }
}

/**
 * Pemeriksaan ringan saat startup untuk mengetahui mode mana yang indeks datanya tersedia.
 */
export async function probeModeAvailability(
  regionId?: RegionId,
  fetchImpl: typeof fetch = fetch
): Promise<ModeAvailabilityResult> {
  const terkiniFetcher = (p: string) => _fetchHuluJsonIfValid(p, fetchImpl);
  const [preloadedTerkini, huluG2, model, mock] = await Promise.all([
    probeTerkiniDataset(regionId, terkiniFetcher),
    _probeJsonEndpoint(
      '/hulu/studi_kasus_g2.json',
      (d) => Array.isArray((d as HuluDataset)?.scenes) && (d as HuluDataset).scenes.length > 0,
      fetchImpl
    ),
    _probeJsonEndpoint(
      '/hasil-model/index.json',
      (d) => Array.isArray((d as ModelIndex)?.runs),
      fetchImpl
    ),
    _probeJsonEndpoint(
      '/data/status.json',
      (d) => Boolean((d as SystemStatus)?.sources_status),
      fetchImpl
    )
  ]);

  return {
    terkini: isValidTerkiniDataset(preloadedTerkini),
    huluG2,
    model,
    mock,
    preloadedTerkini
  };
}

export interface InitialRouteResolution {
  mode: DashboardMode;
  huluSource: HuluSourceMode;
  preloadedTerkini: HuluDataset | null;
}

export interface InitialRouteProbes {
  probeTerkini?: () => Promise<HuluDataset | null>;
  availability?: Partial<ModeAvailabilityFlags>;
}

/**
 * Menentukan rute awal dasbor:
 * 1) Parameter eksplisit (?mode=mock|model|hulu) dipatuhi langsung.
 * 2) Tanpa ?mode=: Terkini valid -> Hulu Studi Kasus G2 -> Model -> Mock.
 */
export async function resolveInitialRoute(
  search: string,
  probeOrOptions:
    | (() => Promise<HuluDataset | null>)
    | InitialRouteProbes = probeTerkiniDataset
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

  const opts: InitialRouteProbes =
    typeof probeOrOptions === 'function' ? { probeTerkini: probeOrOptions } : probeOrOptions;

  const probeTerkiniFn = opts.probeTerkini ?? (() => probeTerkiniDataset());
  const avail: ModeAvailabilityFlags = {
    terkini: opts.availability?.terkini ?? true,
    huluG2: opts.availability?.huluG2 ?? true,
    model: opts.availability?.model ?? true,
    mock: opts.availability?.mock ?? true
  };

  const terkini = avail.terkini ? await probeTerkiniFn() : null;
  if (isValidTerkiniDataset(terkini)) {
    return { mode: 'hulu', huluSource: 'terkini', preloadedTerkini: terkini };
  }
  if (avail.huluG2) {
    return { mode: 'hulu', huluSource: 'g2', preloadedTerkini: null };
  }
  if (avail.model) {
    return { mode: 'model', huluSource: 'g2', preloadedTerkini: null };
  }
  if (avail.mock) {
    return { mode: 'mock', huluSource: 'g2', preloadedTerkini: null };
  }
  return { mode: 'hulu', huluSource: 'g2', preloadedTerkini: null };
}

/**
 * Validasi struktur minimal keluaran kerawanan_v1.
 */
export function isValidKerawananDataset(data: unknown): data is KerawananDataset {
  if (!data || typeof data !== 'object') return false;
  const obj = data as Partial<KerawananDataset>;
  if (typeof obj.schema_version !== 'string' || !obj.schema_version.startsWith('kerawanan_')) {
    return false;
  }
  if (!obj.grid || typeof obj.grid.resolusi_deg !== 'number' || obj.grid.resolusi_deg <= 0) {
    return false;
  }
  if (typeof obj.ambang_data_usang_jam !== 'number' || obj.ambang_data_usang_jam <= 0) {
    return false;
  }
  if (typeof obj.waktu_terbit_utc !== 'string' || typeof obj.waktu_ambil_data_utc !== 'string') {
    return false;
  }
  if (!Array.isArray(obj.horizons) || obj.horizons.length === 0) {
    return false;
  }
  return obj.horizons.every(
    (h) => h && typeof h.horizon_hari === 'number' && Array.isArray(h.sel)
  );
}

/**
 * Mengambil lapisan Indeks Kerawanan Api untuk wilayah tertentu dari /hulu/kerawanan_<wilayah>.json.
 */
export async function fetchKerawananDatasetForRegion(
  regionId: RegionId,
  fetchImpl: typeof fetch = fetch
): Promise<KerawananDataset> {
  const url = `/hulu/kerawanan_${regionId}.json`;
  const data = await fetchJsonFriendly<unknown>(url, fetchImpl);
  if (!isValidKerawananDataset(data)) {
    console.error(`[Upwind] Skema JSON kerawanan tidak valid pada ${url}`);
    throw new Error(`${FRIENDLY_DATA_UNAVAILABLE_PREFIX} (${url})`);
  }
  return data;
}

export interface KerawananStaleStatus {
  stale: boolean;
  ageHours: number | null;
  thresholdHours: number;
}

/**
 * Menilai apakah data kerawanan harian melebihi ambang_data_usang_jam dari konfigurasi JSON.
 */
export function isKerawananDataStale(
  dataset: KerawananDataset | null,
  nowUtcMs: number = Date.now()
): KerawananStaleStatus {
  const thresholdHours = dataset?.ambang_data_usang_jam ?? 0;
  if (!dataset || thresholdHours <= 0) {
    return { stale: false, ageHours: null, thresholdHours };
  }
  const refMs = Date.parse(dataset.waktu_ambil_data_utc || dataset.waktu_terbit_utc);
  if (Number.isNaN(refMs)) {
    return { stale: false, ageHours: null, thresholdHours };
  }
  const ageHours = Math.max(0, (nowUtcMs - refMs) / (1000 * 60 * 60));
  return { stale: ageHours > thresholdHours, ageHours, thresholdHours };
}
