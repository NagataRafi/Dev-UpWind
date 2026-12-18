import React, { useEffect, useState } from 'react';
import {
  SystemStatus,
  SmokeFrame,
  DashboardMode,
  HuluSceneData,
  HuluSourceMode,
  HuluSceneMetadata,
  RegionId,
  Hotspot
} from '../types';
import { formatToWIB, formatTimeOnlyWIB, DATA_STALE_THRESHOLD_MINUTES } from '../api';
import { formatRibuanId } from '../utils/formatters';
import { Collapsible, readStorageBool, writeStorageBool } from './Collapsible';
import { SummaryCards } from './SummaryCards';
import { Clock, Moon, CloudRain, AlertCircle, AlertTriangle } from 'lucide-react';

interface StatusBannerProps {
  status: SystemStatus | null;
  currentFrame: SmokeFrame | null;
  mode?: DashboardMode;
  huluScene?: HuluSceneData | null;
  huluSource?: HuluSourceMode;
  nowUtcMs?: number;
  terkiniRegionMismatch?: { diminta: RegionId; tersedia: string } | null;
  huluScenes?: HuluSceneData[];
  selectedHuluSceneId?: string;
  onSelectHuluScene?: (sceneId: string) => void;
  mockHotspots?: Hotspot[];
}

export const HULU_USANG_THRESHOLD_MINUTES = 24 * 60;

const WGS84_A = 6378137.0;
const WGS84_F = 1.0 / 298.257223563;
const WGS84_B = (1.0 - WGS84_F) * WGS84_A;

/**
 * Menghitung jarak geodesik WGS84 (km) antara dua koordinat (rumus Vincenty inverse
 * selaras dengan `pipeline/smoke_to_source.py::jarak_dan_bearing_wgs84`).
 */
export function hitungJarakGeodesikKm(
  lat1: number,
  lon1: number,
  lat2: number,
  lon2: number
): number {
  const phi1 = (lat1 * Math.PI) / 180;
  const phi2 = (lat2 * Math.PI) / 180;
  const lam1 = (lon1 * Math.PI) / 180;
  const lam2 = (lon2 * Math.PI) / 180;

  if (Math.abs(phi1 - phi2) < 1e-12 && Math.abs(lam1 - lam2) < 1e-12) {
    return 0;
  }

  const U1 = Math.atan((1 - WGS84_F) * Math.tan(phi1));
  const U2 = Math.atan((1 - WGS84_F) * Math.tan(phi2));
  let L = (lam2 - lam1 + Math.PI) % (2 * Math.PI);
  if (L < 0) L += 2 * Math.PI;
  L -= Math.PI;

  const sinU1 = Math.sin(U1);
  const cosU1 = Math.cos(U1);
  const sinU2 = Math.sin(U2);
  const cosU2 = Math.cos(U2);

  let lam = L;
  let converged = false;
  let sinSigma = 0;
  let cosSigma = 1;
  let sigma = 0;
  let cosSqAlpha = 1;
  let cos2SigmaM = 0;

  for (let i = 0; i < 200; i += 1) {
    const sinLam = Math.sin(lam);
    const cosLam = Math.cos(lam);
    const t1 = cosU2 * sinLam;
    const t2 = cosU1 * sinU2 - sinU1 * cosU2 * cosLam;
    sinSigma = Math.hypot(t1, t2);
    if (sinSigma < 1e-15) {
      return 0;
    }
    cosSigma = sinU1 * sinU2 + cosU1 * cosU2 * cosLam;
    sigma = Math.atan2(sinSigma, cosSigma);
    const sinAlpha = (cosU1 * cosU2 * sinLam) / sinSigma;
    cosSqAlpha = Math.max(0, 1 - sinAlpha * sinAlpha);
    cos2SigmaM = cosSqAlpha > 1e-15 ? cosSigma - (2 * sinU1 * sinU2) / cosSqAlpha : 0;
    const C = (WGS84_F / 16) * cosSqAlpha * (4 + WGS84_F * (4 - 3 * cosSqAlpha));
    const lamPrev = lam;
    lam =
      L +
      (1 - C) *
        WGS84_F *
        sinAlpha *
        (sigma +
          C * sinSigma * (cos2SigmaM + C * cosSigma * (-1 + 2 * cos2SigmaM * cos2SigmaM)));
    if (Math.abs(lam - lamPrev) < 1e-12) {
      converged = true;
      break;
    }
  }

  if (!converged) {
    const rEarthKm = 6371.0088;
    const dphi = phi2 - phi1;
    const aHav =
      Math.sin(dphi / 2) ** 2 + Math.cos(phi1) * Math.cos(phi2) * Math.sin(L / 2) ** 2;
    return 2 * rEarthKm * Math.asin(Math.min(1, Math.sqrt(aHav)));
  }

  const uSq = (cosSqAlpha * (WGS84_A * WGS84_A - WGS84_B * WGS84_B)) / (WGS84_B * WGS84_B);
  const A = 1 + (uSq / 16384) * (4096 + uSq * (-768 + uSq * (320 - 175 * uSq)));
  const B = (uSq / 1024) * (256 + uSq * (-128 + uSq * (74 - 47 * uSq)));
  const deltaSigma =
    B *
    sinSigma *
    (cos2SigmaM +
      (B / 4) *
        (cosSigma * (-1 + 2 * cos2SigmaM * cos2SigmaM) -
          (B / 6) *
            cos2SigmaM *
            (-3 + 4 * sinSigma * sinSigma) *
            (-3 + 4 * cos2SigmaM * cos2SigmaM)));
  return (WGS84_B * A * (sigma - deltaSigma)) / 1000;
}

export interface SpreadWarningInfo {
  jarakKm: number;
  dMaksKm: number;
  pesan: string;
}

/**
 * Mengevaluasi apakah jarak geodesik sentroid–tepi hulu melebihi `d_maks_km` pada JSON.
 */
export function cekSebaranTopengHulu(
  meta: HuluSceneMetadata | null | undefined
): SpreadWarningInfo | null {
  if (!meta) return null;
  const s = meta.sentroid_asap;
  const t = meta.tepi_hulu;
  const dMaks = meta.d_maks_km;
  if (
    !s ||
    !t ||
    typeof s.lat !== 'number' ||
    typeof s.lon !== 'number' ||
    typeof t.lat !== 'number' ||
    typeof t.lon !== 'number' ||
    typeof dMaks !== 'number' ||
    !Number.isFinite(s.lat) ||
    !Number.isFinite(s.lon) ||
    !Number.isFinite(t.lat) ||
    !Number.isFinite(t.lon) ||
    !Number.isFinite(dMaks)
  ) {
    return null;
  }

  const jarakKm = hitungJarakGeodesikKm(s.lat, s.lon, t.lat, t.lon);
  if (jarakKm <= dMaks) {
    return null;
  }

  const xRound = Math.round(jarakKm);
  const yRound = Math.round(dMaks);
  return {
    jarakKm,
    dMaksKm: dMaks,
    pesan: `Topeng tersebar: jarak sentroid–tepi hulu ${xRound} km melebihi jangkauan asap d_maks ${yRound} km; titik acuan hulu tidak mewakili satu gumpalan asap. Hasil peringkat tidak bermakna.`
  };
}

function formatPeringatanOtsuBersih(
  isHighCloudMask: boolean,
  peringatanKualitas?: string
): string | null {
  if (!isHighCloudMask && !peringatanKualitas) return null;
  const raw = (peringatanKualitas ?? '').trim();
  const isStandarOtsu =
    raw === '' ||
    raw.toLowerCase().includes('topeng tidak tervalidasi') ||
    raw.toLowerCase().includes('26–30% area') ||
    raw.toLowerCase().includes('26-30% area');
  if (isStandarOtsu) {
    if (isHighCloudMask) {
      return 'kemungkinan besar awan; topeng belum tervalidasi. Pada adegan berawan tanpa asap metode ini menandai 26–30% area.';
    }
    return 'topeng belum tervalidasi. Pada adegan berawan tanpa asap metode ini menandai 26–30% area.';
  }
  return isHighCloudMask
    ? `kemungkinan besar awan; topeng belum tervalidasi. ${raw}`
    : raw;
}

export function computeSceneAgeMinutes(
  sceneUtc: string | null | undefined,
  fallbackMinutes?: number | null,
  nowUtcMs: number = Date.now()
): number | null {
  if (sceneUtc) {
    const parsed = Date.parse(sceneUtc);
    if (!Number.isNaN(parsed)) {
      return Math.max(0, (nowUtcMs - parsed) / 60000);
    }
  }
  return typeof fallbackMinutes === 'number' ? fallbackMinutes : null;
}

export const StatusBanner: React.FC<StatusBannerProps> = ({
  status,
  currentFrame,
  mode = 'mock',
  huluScene = null,
  huluSource = 'g2',
  nowUtcMs = Date.now(),
  terkiniRegionMismatch = null,
  huluScenes = [],
  selectedHuluSceneId,
  onSelectHuluScene,
  mockHotspots = []
}) => {
  const storageKey =
    mode === 'hulu'
      ? huluSource === 'terkini'
        ? 'upwind_rincian_hulu_terkini'
        : 'upwind_rincian_hulu_g2'
      : 'upwind_rincian_mock';

  const [rincianOpen, setRincianOpen] = useState<boolean>(() =>
    readStorageBool(storageKey, false)
  );

  useEffect(() => {
    setRincianOpen(readStorageBool(storageKey, false));
  }, [storageKey]);

  const openRincianFromChip = () => {
    setRincianOpen(true);
    writeStorageBool(storageKey, true);
  };

  if (mode === 'hulu') {
    const meta = huluScene?.metadata ?? null;
    const isTerkini =
      huluSource === 'terkini' || Boolean(meta?.waktu_proses_utc || meta?.status_komponen);
    const sceneUtc = meta?.waktu_scene_utc ?? meta?.waktu_citra_utc ?? null;
    const ageMinutes = isTerkini
      ? computeSceneAgeMinutes(sceneUtc, meta?.latensi_citra_menit, nowUtcMs)
      : null;
    const isUsang =
      isTerkini && typeof ageMinutes === 'number' && ageMinutes > HULU_USANG_THRESHOLD_MINUTES;
    const isHighCloudMask =
      typeof meta?.fraksi_area_asap === 'number' && meta.fraksi_area_asap > 0.1;
    const otsuWarningText = formatPeringatanOtsuBersih(isHighCloudMask, meta?.peringatan_kualitas);
    const spreadWarning = cekSebaranTopengHulu(meta);
    const jendelaJam = meta?.parameter_terkunci?.jendela_waktu_jam ?? 12;
    const hotspotDalamJendela = meta?.hotspot_dalam_jendela_12j ?? meta?.total_hotspot_masukan ?? 0;

    const regionNama = meta?.region_id === 'riau' ? 'Riau' : meta?.region_id === 'kalteng' ? 'Kalteng' : '—';
    const sceneShortWib = sceneUtc
      ? isTerkini
        ? formatTimeOnlyWIB(sceneUtc)
        : formatToWIB(sceneUtc)
      : '—';
    const areaShort =
      typeof meta?.fraksi_area_asap === 'number'
        ? `${(meta.fraksi_area_asap * 100).toLocaleString('id-ID', {
            minimumFractionDigits: 1,
            maximumFractionDigits: 1
          })}%`
        : meta
        ? `${formatRibuanId(Math.round(meta.smoke_area_km2))} km²`
        : '—';

    const summaryLine = meta ? (
      <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-200">
        <span className="font-medium text-white">
          {regionNama} · scene {sceneShortWib}
          {typeof ageMinutes === 'number' ? ` · usia ${Math.round(ageMinutes).toLocaleString('id-ID')} mnt` : ''}
          {` · area topeng ${areaShort} · hotspot ${formatRibuanId(meta.total_hotspot_masukan)} (lolos ${formatRibuanId(meta.jumlah_lolos)})`}
        </span>

        {/* Chip peringatan pendek dapat diklik untuk membuka Rincian */}
        <button
          type="button"
          onClick={openRincianFromChip}
          title="Klik untuk membuka Rincian peringatan"
          className="px-1.5 py-0.5 rounded bg-amber-950/90 border border-amber-500/60 text-amber-200 text-[10px] font-semibold hover:bg-amber-900 focus:outline-none focus:ring-2 focus:ring-amber-400"
        >
          Topeng belum tervalidasi
        </button>

        {spreadWarning && (
          <button
            type="button"
            onClick={openRincianFromChip}
            title="Klik untuk membuka Rincian sebaran topeng"
            className="px-1.5 py-0.5 rounded bg-yellow-950/90 border border-yellow-500/70 text-yellow-200 text-[10px] font-semibold hover:bg-yellow-900 focus:outline-none focus:ring-2 focus:ring-yellow-400"
          >
            Topeng tersebar
          </button>
        )}

        {isUsang && (
          <button
            type="button"
            onClick={openRincianFromChip}
            title="Klik untuk membuka Rincian data usang"
            className="px-1.5 py-0.5 rounded bg-red-950/95 border border-red-500 text-red-200 text-[10px] font-bold hover:bg-red-900 focus:outline-none focus:ring-2 focus:ring-red-400"
          >
            Data usang
          </button>
        )}

        {meta.catatan_kelengkapan && meta.catatan_kelengkapan.length > 0 && (
          <button
            type="button"
            onClick={openRincianFromChip}
            className="px-1.5 py-0.5 rounded bg-slate-900 border border-amber-500/40 text-amber-300 text-[10px] font-semibold hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-amber-400"
          >
            Data tidak lengkap
          </button>
        )}

        {isTerkini && terkiniRegionMismatch && (
          <button
            type="button"
            onClick={openRincianFromChip}
            className="px-1.5 py-0.5 rounded bg-red-950/95 border border-red-500 text-red-200 text-[10px] font-bold hover:bg-red-900 focus:outline-none focus:ring-2 focus:ring-red-400"
          >
            Wilayah cadangan ({terkiniRegionMismatch.tersedia})
          </button>
        )}
      </div>
    ) : (
      <span className="text-[11px] text-slate-300">
        {regionNama} · Memuat ringkasan adegan hulu asap...
      </span>
    );

    return (
      <div className="px-3 py-1 bg-slate-800/95 text-slate-200 border-b border-slate-700 text-xs flex-shrink-0">
        <Collapsible
          storageKey={storageKey}
          defaultOpen={false}
          controlledOpen={rincianOpen}
          onOpenChange={setRincianOpen}
          buttonLabel="Rincian"
          summary={summaryLine}
          contentClassName="mt-1.5 pt-1.5 border-t border-slate-700/80 space-y-1.5 text-[11px] text-slate-300"
        >
          {meta && (
            <>
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <span>
                  Angin 10 m:{' '}
                  <strong className="text-sky-300">
                    dari {meta.wind_direction_from_deg}° ({meta.wind_speed_kmh} km/h)
                  </strong>{' '}
                  → gerak asap <strong className="text-amber-300">{meta.arah_gerak_asap_deg}°</strong> (d_maks{' '}
                  {meta.d_maks_km} km)
                </span>
                <span className="text-slate-500">|</span>
                <span className="inline-flex items-center gap-1">
                  <Clock className="w-3.5 h-3.5 text-slate-400" />
                  Waktu Scene: <strong className="text-white">{sceneUtc ?? meta.waktu_citra_utc}</strong> (
                  <strong className="text-white">{formatToWIB(sceneUtc ?? meta.waktu_citra_utc)}</strong>)
                </span>
                {typeof ageMinutes === 'number' && (
                  <>
                    <span className="text-slate-500">|</span>
                    <span>
                      Usia data:{' '}
                      <strong className={isUsang ? 'text-red-300' : 'text-sky-300'}>
                        {ageMinutes.toFixed(1)} menit
                      </strong>
                      {typeof meta.latensi_citra_menit === 'number' && (
                        <span className="text-slate-400">
                          {' '}
                          (latensi proses {meta.latensi_citra_menit.toFixed(1)} menit)
                        </span>
                      )}
                    </span>
                  </>
                )}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                  <span>
                    Area Topeng: <strong className="text-white">{formatRibuanId(meta.smoke_pixels)} px</strong>
                    {typeof meta.fraksi_area_asap === 'number' && (
                      <span> (fraksi {(meta.fraksi_area_asap * 100).toFixed(2)}%)</span>
                    )}
                  </span>
                  <span className="text-slate-500">|</span>
                  <span>
                    {isTerkini ? 'Hotspot masuk (24 jam):' : 'Hotspot masukan:'}{' '}
                    <strong className="text-white">{formatRibuanId(meta.total_hotspot_masukan)}</strong>{' '}
                    <span className="text-slate-300">
                      {`(Lolos: ${formatRibuanId(meta.jumlah_lolos)} dari ${formatRibuanId(
                        hotspotDalamJendela
                      )} hotspot dalam jendela ±${jendelaJam} j dari scene)`}
                    </span>
                  </span>
                  <span className="text-slate-500">|</span>
                  <span>
                    Jendela ±{jendelaJam}j UTC | Sektor ±{meta.parameter_terkunci.delta_theta_deg}°
                  </span>
                </div>

                <div className="flex flex-wrap items-center gap-2 text-slate-300">
                  {meta.status_komponen ? (
                    <>
                      <span className="text-slate-400">Komponen:</span>
                      <span className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-700">
                        Himawari: <strong>{meta.status_komponen.himawari ?? '-'}</strong>
                      </span>
                      <span className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-700">
                        FIRMS: <strong>{meta.status_komponen.firms ?? '-'}</strong>
                      </span>
                      <span className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-700">
                        Open-Meteo: <strong>{meta.status_komponen.open_meteo ?? '-'}</strong>
                      </span>
                    </>
                  ) : (
                    <>
                      <span className="text-slate-400">Sumber:</span>
                      <span>{meta.sumber?.citra ?? 'Himawari/G2 v3'}</span>
                      <span className="text-slate-600">•</span>
                      <span>{meta.sumber?.hotspot ?? 'NASA FIRMS (VIIRS_SNPP_SP)'}</span>
                      <span className="text-slate-600">•</span>
                      <span>{meta.sumber?.angin ?? 'Open-Meteo Archive'}</span>
                    </>
                  )}
                </div>
              </div>

              {huluScenes.length > 1 && onSelectHuluScene && (
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-slate-400 font-medium">Adegan:</span>
                  <div className="flex flex-wrap bg-slate-900 rounded-lg p-0.5 border border-slate-700 gap-1">
                    {huluScenes.map((sc) => (
                      <button
                        key={sc.scene_id}
                        type="button"
                        onClick={() => onSelectHuluScene(sc.scene_id)}
                        className={`px-2 py-0.5 rounded-md font-medium transition ${
                          selectedHuluSceneId === sc.scene_id
                            ? 'bg-orange-700 text-white'
                            : 'text-slate-300 hover:text-white hover:bg-slate-800'
                        }`}
                      >
                        {sc.scene_id}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {isUsang && (
                <div
                  role="alert"
                  className="flex items-center gap-1.5 bg-red-950/95 border border-red-500 text-red-200 px-2 py-1 rounded-md font-bold"
                >
                  <AlertCircle className="w-3.5 h-3.5 text-red-400 flex-shrink-0" />
                  <span>
                    data usang (&gt; 24 jam sejak scene: {Math.round(ageMinutes ?? 0).toLocaleString('id-ID')} menit)
                  </span>
                </div>
              )}

              {otsuWarningText && (
                <div className="w-full px-2 py-1 rounded bg-amber-950/70 border border-amber-500/40 text-amber-200">
                  <strong>Peringatan topeng Otsu:</strong> {otsuWarningText}
                </div>
              )}

              {spreadWarning && (
                <div
                  role="alert"
                  className="w-full px-2 py-1 rounded bg-yellow-950/80 border border-yellow-500/50 text-yellow-200"
                >
                  {spreadWarning.pesan}
                </div>
              )}

              {meta.catatan_kelengkapan && meta.catatan_kelengkapan.length > 0 && (
                <div className="w-full px-2 py-1 rounded bg-slate-900/90 border border-amber-500/30 text-amber-300">
                  <strong>Data tidak lengkap ({meta.status}):</strong>{' '}
                  {meta.catatan_kelengkapan.join(' | ')}
                </div>
              )}

              {isTerkini && terkiniRegionMismatch && (
                <div
                  role="alert"
                  className="w-full px-2 py-1 rounded bg-red-950/90 border border-red-500/60 text-red-200 font-semibold"
                >
                  Peringatan wilayah: diminta &quot;{terkiniRegionMismatch.diminta}&quot;, namun berkas cadangan hanya berisi wilayah &quot;{terkiniRegionMismatch.tersedia}&quot;.
                </div>
              )}
            </>
          )}
        </Collapsible>
      </div>
    );
  }

  if (!currentFrame) return null;

  const isMock = status?.is_mock ?? currentFrame.is_mock ?? true;
  const isNight = !currentFrame.daylight;
  const isHighCloud = currentFrame.cloud_cover_fraction > 0.7;
  const isDataStale =
    (status?.data_age_minutes ?? 0) > (DATA_STALE_THRESHOLD_MINUTES ?? 60);
  const motionUncomputable = currentFrame.motion?.quality === 'unavailable';
  const regionNama = currentFrame.region_id === 'riau' ? 'Riau' : 'Kalteng';
  const luasSummary =
    currentFrame.area_km2 === null
      ? 'belum tersedia'
      : `${(currentFrame.daylight ? currentFrame.area_km2 : 0).toLocaleString('id-ID')} km²`;

  return (
    <div className="px-3 py-1 bg-slate-800/95 text-slate-200 border-b border-slate-700 text-xs flex-shrink-0">
      <Collapsible
        storageKey={storageKey}
        defaultOpen={false}
        controlledOpen={rincianOpen}
        onOpenChange={setRincianOpen}
        buttonLabel="Rincian"
        contentClassName="mt-1.5 pt-1.5 border-t border-slate-700/80 space-y-2 text-[11px] text-slate-300"
        summary={
          <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-200">
            <span className="font-medium text-white">
              {regionNama} · bingkai {formatTimeOnlyWIB(currentFrame.timestamp_utc)} · usia{' '}
              {status?.data_age_minutes != null ? `${status.data_age_minutes} mnt` : '—'} · luas{' '}
              {luasSummary} · hotspot {formatRibuanId(mockHotspots.length)}
            </span>
            {isDataStale && (
              <button
                type="button"
                onClick={openRincianFromChip}
                className="px-1.5 py-0.5 rounded bg-rose-950/90 border border-rose-500/60 text-rose-200 text-[10px] font-semibold"
              >
                Data basi
              </button>
            )}
            {isNight && (
              <button
                type="button"
                onClick={openRincianFromChip}
                className="px-1.5 py-0.5 rounded bg-indigo-950/90 border border-indigo-500/60 text-indigo-200 text-[10px] font-semibold"
              >
                Malam
              </button>
            )}
            {isHighCloud && !isNight && (
              <button
                type="button"
                onClick={openRincianFromChip}
                className="px-1.5 py-0.5 rounded bg-sky-950/90 border border-sky-500/60 text-sky-200 text-[10px] font-semibold"
              >
                Awan tebal
              </button>
            )}
            {currentFrame.area_km2 === null && (
              <button
                type="button"
                onClick={openRincianFromChip}
                className="px-1.5 py-0.5 rounded bg-amber-950/90 border border-amber-500/60 text-amber-200 text-[10px] font-semibold"
              >
                Model belum tersedia
              </button>
            )}
          </div>
        }
      >
        <div className="flex flex-wrap items-center gap-2">
          {currentFrame.area_km2 === null && (
            <div className="flex items-center gap-1.5 bg-amber-950/80 border border-amber-500/40 text-amber-200 px-2.5 py-1 rounded-md font-medium">
              <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
              <span>Model asap belum tersedia (fase P2 pengolahan citra)</span>
            </div>
          )}
          {isNight && (
            <div className="flex items-center gap-1.5 bg-indigo-950/80 border border-indigo-500/40 text-indigo-300 px-2.5 py-1 rounded-md font-medium">
              <Moon className="w-3.5 h-3.5 text-indigo-400" />
              <span>Malam: tidak ada pembaruan asap (citra tampak tidak tersedia)</span>
            </div>
          )}
          {isHighCloud && !isNight && (
            <div className="flex items-center gap-1.5 bg-sky-950/80 border border-sky-500/40 text-sky-200 px-2.5 py-1 rounded-md font-medium">
              <CloudRain className="w-3.5 h-3.5 text-sky-400" />
              <span>
                Awan tebal ({Math.round(currentFrame.cloud_cover_fraction * 100)}%): segmentasi optik mungkin terhalang
              </span>
            </div>
          )}
          {motionUncomputable && (currentFrame.area_km2 ?? 0) > 0 && !isNight && (
            <div className="flex items-center gap-1.5 bg-amber-950/80 border border-amber-500/40 text-amber-200 px-2.5 py-1 rounded-md font-medium">
              <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
              <span>
                Arah gerak asap: <strong>tidak dapat dihitung</strong> (frame urutan tidak mencukupi)
              </span>
            </div>
          )}
          {isDataStale && (
            <div className="flex items-center gap-1.5 bg-rose-950/80 border border-rose-500/40 text-rose-200 px-2.5 py-1 rounded-md font-medium">
              <AlertCircle className="w-3.5 h-3.5 text-rose-400" />
              <span>
                Peringatan: Usia data telah mencapai {status?.data_age_minutes} menit (melebihi ambang{' '}
                {DATA_STALE_THRESHOLD_MINUTES} mnt)
              </span>
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
          <div className="flex items-center gap-2">
            <Clock className="w-3.5 h-3.5 text-slate-400" />
            <span>
              Waktu Bingkai: <strong className="text-white">{formatToWIB(currentFrame.timestamp_utc)}</strong>
            </span>
            <span className="text-slate-500">|</span>
            <span>
              Usia data:{' '}
              <strong className={isDataStale ? 'text-rose-400' : 'text-emerald-400'}>
                {status?.data_age_minutes != null ? `${status.data_age_minutes} menit` : '-'}
              </strong>
            </span>
          </div>

          <div className="flex items-center gap-3">
            <span className="text-slate-400 hidden sm:inline">Sumber:</span>
            <span className="flex items-center gap-1">
              <span
                className={`w-2 h-2 rounded-full ${
                  status?.sources_status.himawari === 'ok' ? 'bg-emerald-400' : 'bg-rose-400'
                }`}
              />
              {isMock ? 'Himawari-9 (contoh)' : 'Himawari-9'}
            </span>
            <span className="flex items-center gap-1">
              <span
                className={`w-2 h-2 rounded-full ${
                  status?.sources_status.hotspot === 'ok' ? 'bg-emerald-400' : 'bg-rose-400'
                }`}
              />
              {isMock ? 'FIRMS (contoh)' : 'FIRMS'}
            </span>
            <span className="flex items-center gap-1">
              <span
                className={`w-2 h-2 rounded-full ${
                  status?.sources_status.wind === 'ok' ? 'bg-emerald-400' : 'bg-rose-400'
                }`}
              />
              {isMock ? 'ERA5 (contoh)' : 'ERA5'}
            </span>
          </div>
        </div>

        <SummaryCards frame={currentFrame} hotspots={mockHotspots} />
      </Collapsible>
    </div>
  );
};
