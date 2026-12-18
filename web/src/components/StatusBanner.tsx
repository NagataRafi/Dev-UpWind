import React from 'react';
import {
  SystemStatus,
  SmokeFrame,
  DashboardMode,
  HuluSceneData,
  HuluSourceMode,
  HuluSceneMetadata,
  RegionId
} from '../types';
import { formatToWIB, DATA_STALE_THRESHOLD_MINUTES } from '../api';
import { Clock, Moon, CloudRain, AlertCircle, AlertTriangle, ChevronDown } from 'lucide-react';

interface StatusBannerProps {
  status: SystemStatus | null;
  currentFrame: SmokeFrame | null;
  mode?: DashboardMode;
  huluScene?: HuluSceneData | null;
  huluSource?: HuluSourceMode;
  nowUtcMs?: number;
  terkiniRegionMismatch?: { diminta: RegionId; tersedia: string } | null;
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
  terkiniRegionMismatch = null
}) => {
  if (mode === 'hulu') {
    const meta = huluScene?.metadata ?? null;
    const isTerkini = huluSource === 'terkini' || Boolean(meta?.waktu_proses_utc || meta?.status_komponen);
    const sceneUtc = meta?.waktu_scene_utc ?? meta?.waktu_citra_utc ?? null;
    const ageMinutes = isTerkini
      ? computeSceneAgeMinutes(sceneUtc, meta?.latensi_citra_menit, nowUtcMs)
      : null;
    const isUsang = isTerkini && typeof ageMinutes === 'number' && ageMinutes > HULU_USANG_THRESHOLD_MINUTES;
    const isHighCloudMask =
      typeof meta?.fraksi_area_asap === 'number' && meta.fraksi_area_asap > 0.1;
    const otsuWarningText = formatPeringatanOtsuBersih(isHighCloudMask, meta?.peringatan_kualitas);
    const spreadWarning = cekSebaranTopengHulu(meta);
    const jendelaJam = meta?.parameter_terkunci?.jendela_waktu_jam ?? 12;
    const hotspotDalamJendela = meta?.hotspot_dalam_jendela_12j ?? meta?.total_hotspot_masukan ?? 0;

    const regionLabel = meta?.region_id ? meta.region_id.toUpperCase() : '—';
    const ageSummary =
      typeof ageMinutes === 'number'
        ? `${ageMinutes >= 120 ? `${Math.round(ageMinutes / 60)}j` : `${ageMinutes.toFixed(0)}m`}`
        : meta?.waktu_citra_utc?.slice(0, 10) ?? '—';
    const fracSummary =
      typeof meta?.fraksi_area_asap === 'number'
        ? `${(meta.fraksi_area_asap * 100).toFixed(1)}%`
        : `${meta?.smoke_pixels ?? 0} px`;

    return (
      <div className="flex flex-col gap-0.5 sm:gap-1 px-2.5 sm:px-3 py-1 sm:py-1.5 bg-slate-800/95 text-slate-200 border-b border-slate-700 text-[10px] sm:text-xs flex-shrink-0 leading-snug">
        {/* Baris Peringatan Wajib (TIDAK pernah dilipat di HP maupun desktop) */}
        <div className="flex flex-wrap items-center gap-1 sm:gap-2">
          <div className="flex items-center gap-1.5 bg-orange-950/90 border border-orange-500/50 text-orange-200 px-2 py-0.5 sm:px-2.5 sm:py-1 rounded-md font-semibold">
            <AlertTriangle className="w-3 h-3 sm:w-3.5 sm:h-3.5 text-orange-400 flex-shrink-0" />
            <span>EKSPERIMENTAL, bukan operasional, bukan atribusi kausal</span>
          </div>
          {isUsang && (
            <div
              role="alert"
              className="flex items-center gap-1.5 bg-red-950/95 border border-red-500 text-red-200 px-2 py-0.5 sm:px-2.5 sm:py-1 rounded-md font-bold"
            >
              <AlertCircle className="w-3.5 h-3.5 text-red-400 flex-shrink-0" />
              <span>data usang (&gt; 24 jam sejak scene: {Math.round(ageMinutes ?? 0).toLocaleString()} menit)</span>
            </div>
          )}
          {meta && (
            <div className="hidden sm:flex items-center gap-1.5 bg-slate-900/80 border border-slate-700 text-slate-200 px-2.5 py-1 rounded-md">
              <span>
                Angin 10 m: <strong className="text-sky-300">dari {meta.wind_direction_from_deg}° ({meta.wind_speed_kmh} km/h)</strong>
                {' '}→ gerak asap <strong className="text-amber-300">{meta.arah_gerak_asap_deg}°</strong>
                {' '}(d_maks {meta.d_maks_km} km)
              </span>
            </div>
          )}
        </div>

        {/* Desktop >= 640 px: strip info penuh */}
        {meta && (
          <div className="hidden sm:flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-[11px] text-slate-300">
            <div className="flex items-center gap-2 flex-wrap">
              <Clock className="w-3.5 h-3.5 text-slate-400" />
              <span>
                Waktu Scene: <strong className="text-white">{sceneUtc ?? meta.waktu_citra_utc}</strong>{' '}
                (<strong className="text-white">{formatToWIB(sceneUtc ?? meta.waktu_citra_utc)}</strong>)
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
                      <span className="text-slate-400"> (latensi proses {meta.latensi_citra_menit.toFixed(1)} menit)</span>
                    )}
                  </span>
                </>
              )}
              <span className="text-slate-500">|</span>
              <span>
                Area Topeng: <strong className="text-white">{meta.smoke_pixels.toLocaleString()} px</strong>
                {typeof meta.fraksi_area_asap === 'number' && (
                  <span className="text-slate-300"> (fraksi {(meta.fraksi_area_asap * 100).toFixed(2)}%)</span>
                )}
              </span>
              <span className="text-slate-500">|</span>
              <span>
                {isTerkini ? 'Hotspot masuk (24 jam):' : 'Hotspot masukan:'}{' '}
                <strong className="text-white">{meta.total_hotspot_masukan}</strong>{' '}
                <span className="text-slate-300">
                  {`(Lolos: ${meta.jumlah_lolos} dari ${hotspotDalamJendela} hotspot dalam jendela ±${jendelaJam} j dari scene)`}
                </span>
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
        )}

        {/* Mobile < 640 px: Rincian terlipat tertutup bawaan dengan 1 baris ringkasan */}
        {meta && (
          <details className="sm:hidden w-full rounded bg-slate-900/80 border border-slate-700 px-2 py-1 text-[11px] text-slate-200">
            <summary className="cursor-pointer select-none flex items-center justify-between gap-2 font-medium">
              <span className="truncate">
                Rincian: {regionLabel} | {ageSummary} | Area {fracSummary} | Lolos {meta.jumlah_lolos}/{hotspotDalamJendela}
              </span>
              <ChevronDown className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" />
            </summary>
            <div className="mt-1.5 pt-1.5 border-t border-slate-800 space-y-1 text-[11px] text-slate-300">
              <div>
                Angin 10 m: <strong className="text-sky-300">dari {meta.wind_direction_from_deg}° ({meta.wind_speed_kmh} km/h)</strong>{' '}
                → gerak <strong className="text-amber-300">{meta.arah_gerak_asap_deg}°</strong> (d_maks {meta.d_maks_km} km)
              </div>
              <div>
                Waktu Scene: <strong className="text-white">{sceneUtc ?? meta.waktu_citra_utc}</strong>{' '}
                ({formatToWIB(sceneUtc ?? meta.waktu_citra_utc)})
              </div>
              {typeof ageMinutes === 'number' && (
                <div>
                  Usia data: <strong className={isUsang ? 'text-red-300' : 'text-sky-300'}>{ageMinutes.toFixed(1)} menit</strong>
                  {typeof meta.latensi_citra_menit === 'number' && (
                    <span className="text-slate-400"> (latensi proses {meta.latensi_citra_menit.toFixed(1)} menit)</span>
                  )}
                </div>
              )}
              <div>
                Area Topeng: <strong className="text-white">{meta.smoke_pixels.toLocaleString()} px</strong>
                {typeof meta.fraksi_area_asap === 'number' && (
                  <span> (fraksi {(meta.fraksi_area_asap * 100).toFixed(2)}%)</span>
                )}
              </div>
              <div>
                {isTerkini ? 'Hotspot masuk (24 jam):' : 'Hotspot masukan:'}{' '}
                <strong className="text-white">{meta.total_hotspot_masukan}</strong>{' '}
                <span>{`(Lolos: ${meta.jumlah_lolos} dari ${hotspotDalamJendela} hotspot dalam jendela ±${jendelaJam} j dari scene)`}</span>
              </div>
              <div>
                Adegan: <strong className="text-orange-300">{meta.scene_id}</strong> | Sentroid:{' '}
                {meta.sentroid_asap ? `${meta.sentroid_asap.lat}, ${meta.sentroid_asap.lon}` : '—'} | Tepi Hulu:{' '}
                {meta.tepi_hulu ? `${meta.tepi_hulu.lat}, ${meta.tepi_hulu.lon}` : '—'}
              </div>
              {meta.status_komponen ? (
                <div className="flex flex-wrap gap-1.5">
                  <span>Himawari: <strong>{meta.status_komponen.himawari ?? '-'}</strong></span>
                  <span>• FIRMS: <strong>{meta.status_komponen.firms ?? '-'}</strong></span>
                  <span>• Open-Meteo: <strong>{meta.status_komponen.open_meteo ?? '-'}</strong></span>
                </div>
              ) : (
                <div>
                  Sumber: {meta.sumber?.citra ?? 'Himawari/G2 v3'} • {meta.sumber?.hotspot ?? 'NASA FIRMS'} • {meta.sumber?.angin ?? 'Open-Meteo'}
                </div>
              )}
            </div>
          </details>
        )}

        {/* Peringatan topeng & kelengkapan (TIDAK dilipat) */}
        {otsuWarningText && (
          <div className="w-full px-2 py-0.5 sm:py-1 rounded bg-amber-950/70 border border-amber-500/40 text-amber-200 text-[11px]">
            <strong>Peringatan topeng Otsu:</strong> {otsuWarningText}
          </div>
        )}
        {spreadWarning && (
          <div
            role="alert"
            className="w-full px-2 py-0.5 sm:py-1 rounded bg-yellow-950/80 border border-yellow-500/50 text-yellow-200 text-[11px]"
          >
            {spreadWarning.pesan}
          </div>
        )}
        {meta?.catatan_kelengkapan && meta.catatan_kelengkapan.length > 0 && (
          <div className="w-full px-2 py-0.5 sm:py-1 rounded bg-slate-900/90 border border-amber-500/30 text-amber-300 text-[11px]">
            <strong>Data tidak lengkap ({meta.status}):</strong> {meta.catatan_kelengkapan.join(' | ')}
          </div>
        )}
        {isTerkini && terkiniRegionMismatch && (
          <div
            role="alert"
            className="w-full px-2 py-0.5 sm:py-1 rounded bg-red-950/90 border border-red-500/60 text-red-200 text-[11px] font-semibold"
          >
            Peringatan wilayah: diminta &quot;{terkiniRegionMismatch.diminta}&quot;, namun berkas cadangan hanya berisi wilayah &quot;{terkiniRegionMismatch.tersedia}&quot;.
          </div>
        )}
      </div>
    );
  }

  if (!currentFrame) return null;

  const isMock = status?.is_mock ?? currentFrame.is_mock ?? true;
  const isNight = !currentFrame.daylight;
  const isHighCloud = currentFrame.cloud_cover_fraction > 0.7;
  const isDataStale =
    (status?.data_age_minutes ?? 0) > (DATA_STALE_THRESHOLD_MINUTES ?? 60);
  // Sinkron dengan STALE_THRESHOLD_MINUTES di mock/generate_mock_data.py
  const motionUncomputable = currentFrame.motion?.quality === 'unavailable';

  return (
    <div className="flex flex-col gap-1 px-3 py-1.5 bg-slate-800/95 text-slate-200 border-b border-slate-700 text-xs">
      {/* Peringatan Khusus Kasus Sulit (FR-W12, FR-W7, FR-W11) */}
      <div className="flex flex-wrap items-center gap-2">
        {/* Penanda Model Asap Belum Tersedia */}
        {currentFrame.area_km2 === null && (
          <div className="flex items-center gap-1.5 bg-amber-950/80 border border-amber-500/40 text-amber-200 px-2.5 py-1 rounded-md font-medium">
            <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
            <span>Model asap belum tersedia (fase P2 pengolahan citra)</span>
          </div>
        )}

        {/* FR-W12: Penanda Malam Hari */}
        {isNight && (
          <div className="flex items-center gap-1.5 bg-indigo-950/80 border border-indigo-500/40 text-indigo-300 px-2.5 py-1 rounded-md font-medium">
            <Moon className="w-3.5 h-3.5 text-indigo-400" />
            <span>Malam: tidak ada pembaruan asap (citra tampak tidak tersedia)</span>
          </div>
        )}

        {/* FR-W12: Penanda Tutupan Awan Tinggi */}
        {isHighCloud && !isNight && (
          <div className="flex items-center gap-1.5 bg-sky-950/80 border border-sky-500/40 text-sky-200 px-2.5 py-1 rounded-md font-medium">
            <CloudRain className="w-3.5 h-3.5 text-sky-400" />
            <span>
              Awan tebal ({Math.round(currentFrame.cloud_cover_fraction * 100)}%): segmentasi optik mungkin terhalang
            </span>
          </div>
        )}

        {/* FR-W7: Gerak Asap Tidak Dapat Dihitung */}
        {motionUncomputable && (currentFrame.area_km2 ?? 0) > 0 && !isNight && (
          <div className="flex items-center gap-1.5 bg-amber-950/80 border border-amber-500/40 text-amber-200 px-2.5 py-1 rounded-md font-medium">
            <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
            <span>Arah gerak asap: <strong>tidak dapat dihitung</strong> (frame urutan tidak mencukupi)</span>
          </div>
        )}

        {/* FR-W11: Peringatan Data Basi */}
        {isDataStale && (
          <div className="flex items-center gap-1.5 bg-rose-950/80 border border-rose-500/40 text-rose-200 px-2.5 py-1 rounded-md font-medium">
            <AlertCircle className="w-3.5 h-3.5 text-rose-400" />
            <span>Peringatan: Usia data telah mencapai {status?.data_age_minutes} menit (melebihi ambang {DATA_STALE_THRESHOLD_MINUTES} mnt)</span>
          </div>
        )}
      </div>

      {/* FR-W11: Baris Status Data Terkini dan Usia Data */}
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-[11px] text-slate-300">
        <div className="flex items-center gap-2">
          <Clock className="w-3.5 h-3.5 text-slate-400" />
          <span>
            Waktu Bingkai: <strong className="text-white">{formatToWIB(currentFrame.timestamp_utc)}</strong>
          </span>
          <span className="text-slate-500">|</span>
          <span>
            Usia data: <strong className={isDataStale ? 'text-rose-400' : 'text-emerald-400'}>{status?.data_age_minutes != null ? `${status.data_age_minutes} menit` : '-'}</strong>
          </span>
        </div>

        {/* Status Sumber Data */}
        <div className="flex items-center gap-3">
          <span className="text-slate-400 hidden sm:inline">Sumber:</span>
          <span className="flex items-center gap-1">
            <span className={`w-2 h-2 rounded-full ${status?.sources_status.himawari === 'ok' ? 'bg-emerald-400' : 'bg-rose-400'}`} />
            {isMock ? 'Himawari-9 (contoh)' : 'Himawari-9'}
          </span>
          <span className="flex items-center gap-1">
            <span className={`w-2 h-2 rounded-full ${status?.sources_status.hotspot === 'ok' ? 'bg-emerald-400' : 'bg-rose-400'}`} />
            {isMock ? 'FIRMS (contoh)' : 'FIRMS'}
          </span>
          <span className="flex items-center gap-1">
            <span className={`w-2 h-2 rounded-full ${status?.sources_status.wind === 'ok' ? 'bg-emerald-400' : 'bg-rose-400'}`} />
            {isMock ? 'ERA5 (contoh)' : 'ERA5'}
          </span>
        </div>
      </div>
    </div>
  );
};
