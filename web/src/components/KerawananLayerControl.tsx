import React from 'react';
import { Flame } from 'lucide-react';
import { KerawananCell, KerawananClass, KerawananDataset, KerawananHorizon } from '../types';
import { formatToWIB, isKerawananDataStale } from '../api';
import { Collapsible } from './Collapsible';

export const KERAWANAN_COLORS: Record<
  KerawananClass | 'tidak_ada_data',
  { fill: string; stroke: string; fillOpacity: number; label: string }
> = {
  rendah: {
    fill: '#22c55e',
    stroke: '#15803d',
    fillOpacity: 0.36,
    label: 'Rendah'
  },
  sedang: {
    fill: '#f59e0b',
    stroke: '#b45309',
    fillOpacity: 0.46,
    label: 'Sedang'
  },
  tinggi: {
    fill: '#dc2626',
    stroke: '#991b1b',
    fillOpacity: 0.56,
    label: 'Tinggi'
  },
  tidak_ada_data: {
    fill: '#64748b',
    stroke: '#cbd5e1',
    fillOpacity: 0.45,
    label: 'Tidak ada data'
  }
};

export const KERAWANAN_HORIZON_LABELS: { value: number; label: string }[] = [
  { value: 0, label: 'Hari ini' },
  { value: 1, label: '+1' },
  { value: 2, label: '+2' },
  { value: 3, label: '+3' }
];

const KOMPONEN_KALIBRASI_LABEL: Record<string, string> = {
  hujan_14h_mm: 'hujan 14 hari',
  soil_moisture_0_7cm_m3m3: 'kelembapan tanah 0–7 cm',
  suhu_maks_c: 'suhu maks harian'
};

function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function fmtNum(val: number | null | undefined, digits: number, suffix = ''): string {
  if (typeof val !== 'number' || Number.isNaN(val)) {
    return '<span style="color:#64748b;font-style:italic;">tidak ada data</span>';
  }
  return `${val.toFixed(digits)}${suffix}`;
}

function fmtNorm(val: number | null | undefined): string {
  if (typeof val !== 'number' || Number.isNaN(val)) {
    return '<span style="color:#64748b;font-style:italic;">tidak ada data</span>';
  }
  return val.toFixed(3);
}

/**
 * Membangun HTML popup sel Indeks Kerawanan Api (fungsi murni agar dapat diuji tanpa browser).
 */
export function buildKerawananPopupHtml(
  cell: KerawananCell,
  dataset: KerawananDataset,
  horizon: KerawananHorizon
): string {
  const isOk = cell.status === 'ok' && cell.kelas !== null && typeof cell.indeks === 'number';
  const styleInfo = isOk && cell.kelas ? KERAWANAN_COLORS[cell.kelas] : KERAWANAN_COLORS.tidak_ada_data;
  const horizonText = horizon.horizon_hari === 0 ? 'Hari ini (h0)' : `+${horizon.horizon_hari} hari (h${horizon.horizon_hari})`;
  const targetDate = escapeHtml(horizon.tanggal_target_utc);
  const cellId = escapeHtml(cell.cell_id);
  const regionLabel = escapeHtml(dataset.region_id.toUpperCase());
  const terbitUtc = escapeHtml(dataset.waktu_terbit_utc);
  const ambilUtc = escapeHtml(dataset.waktu_ambil_data_utc);
  const ambilWib = escapeHtml(formatToWIB(dataset.waktu_ambil_data_utc));
  const kalibrasiStatus = dataset.status_kalibrasi_operasional
    ? escapeHtml(dataset.status_kalibrasi_operasional)
    : 'belum_dikalibrasi';

  const clamped = Array.isArray(cell.di_luar_rentang_kalibrasi) ? cell.di_luar_rentang_kalibrasi : [];
  const clampedHtml =
    clamped.length > 0
      ? `<div style="margin-top:5px;padding:4px 6px;border-radius:4px;background:#fef3c7;border:1px solid #f59e0b;color:#78350f;font-size:10px;line-height:1.35;">
          <strong>Di luar rentang kalibrasi 2022:</strong> nilai ${escapeHtml(
            clamped.map((k) => KOMPONEN_KALIBRASI_LABEL[k] ?? k).join(', ')
          )} dijepit ke simpul ujung (<em>${kalibrasiStatus}</em>).
        </div>`
      : '';

  const ringkasanKelas = isOk && cell.kelas
    ? `<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:5px;">
        <div>
          <span style="font-size:11px;color:#475569;">Indeks:</span>
          <strong style="font-family:monospace;font-size:13px;color:#0f172a;">${cell.indeks!.toFixed(4)}</strong>
        </div>
        <span style="padding:1px 7px;border-radius:9999px;font-size:10px;font-weight:700;background:${styleInfo.fill}26;color:${styleInfo.stroke};border:1px solid ${styleInfo.stroke};">
          ${escapeHtml(styleInfo.label)}
        </span>
      </div>
      <div style="font-size:10px;color:#475569;margin-bottom:5px;">Kelas relatif terhadap periode awal 2019–2022, bukan risiko absolut.</div>`
    : `<div style="padding:4px 6px;margin-bottom:5px;border-radius:4px;background:#f1f5f9;border:1px dashed #64748b;color:#334155;font-size:11px;font-weight:600;">
        Tidak ada data (bukan nol) — salah satu komponen hilang sehingga sel tidak dihitung.
      </div>`;

  const m = cell.komponen_mentah;
  const n = cell.komponen_norm;

  const rows: { nama: string; mentah: string; norm: string }[] = [
    {
      nama: 'Defisit hujan (14 hari)',
      mentah: fmtNum(m.hujan_14h_mm, 1, ' mm'),
      norm: fmtNorm(n?.defisit_hujan)
    },
    {
      nama: 'Hari tanpa hujan berarti (CDD)',
      mentah: fmtNum(m.cdd_hari, 0, ' hari'),
      norm: fmtNorm(n?.cdd)
    },
    {
      nama: 'Kekeringan tanah (0–7 cm)',
      mentah: fmtNum(m.soil_moisture_0_7cm_m3m3, 4, ' m³/m³'),
      norm: fmtNorm(n?.kekeringan_tanah)
    },
    {
      nama: 'Suhu maks harian',
      mentah: fmtNum(m.suhu_maks_c, 2, ' °C'),
      norm: fmtNorm(n?.suhu_maks)
    },
    {
      nama: 'Riwayat hotspot 30 hari (3×3)',
      mentah: fmtNum(m.hotspot_30h_3x3, 0, ' titik'),
      norm: fmtNorm(n?.riwayat_hotspot)
    }
  ];

  const rowsHtml = rows
    .map(
      (r) => `
      <tr style="border-top:1px solid #e2e8f0;">
        <td style="padding:2px 4px 2px 0;color:#334155;">${r.nama}</td>
        <td style="padding:2px 4px;text-align:right;font-family:monospace;white-space:nowrap;color:#0f172a;">${r.mentah}</td>
        <td style="padding:2px 0 2px 4px;text-align:right;font-family:monospace;white-space:nowrap;color:#0f172a;">${r.norm}</td>
      </tr>`
    )
    .join('');

  return `
    <div style="font-family:inherit;font-size:11px;line-height:1.35;min-width:245px;max-width:295px;color:#0f172a;">
      <div style="font-weight:700;color:#9a3412;border-bottom:1px solid #e2e8f0;padding-bottom:3px;margin-bottom:4px;">
        Indeks Kerawanan (eksperimental)
      </div>
      <div style="font-size:10px;color:#475569;margin-bottom:4px;">
        Sel <strong>${cellId}</strong> (${regionLabel}) · ${cell.lat.toFixed(2)}, ${cell.lon.toFixed(2)}<br />
        Horizon: <strong>${horizonText}</strong> · Target ${targetDate} UTC
      </div>
      ${ringkasanKelas}
      <table style="width:100%;border-collapse:collapse;font-size:10px;">
        <thead>
          <tr style="color:#64748b;text-align:left;">
            <th style="font-weight:600;padding-bottom:2px;">Komponen</th>
            <th style="font-weight:600;padding-bottom:2px;text-align:right;">Mentah</th>
            <th style="font-weight:600;padding-bottom:2px;text-align:right;">Norm 0–1</th>
          </tr>
        </thead>
        <tbody>${rowsHtml}</tbody>
      </table>
      ${clampedHtml}
      <div style="margin-top:5px;padding-top:4px;border-top:1px solid #e2e8f0;font-size:9.5px;color:#475569;">
        <div><strong>Diambil:</strong> ${ambilWib} (${ambilUtc})</div>
        <div><strong>Terbit:</strong> ${terbitUtc} · <strong>Kalibrasi:</strong> ${kalibrasiStatus}</div>
      </div>
      <div style="margin-top:5px;padding:4px 6px;border-radius:4px;background:#fff7ed;border:1px solid #fdba74;color:#7c2d12;font-size:9.5px;line-height:1.35;">
        <strong>Peringatan:</strong> BUKAN probabilitas kebakaran dan BUKAN peringatan resmi (rujuk BMKG dan SiPongi+).
        Indeks ini <strong>kurang andal pada musim basah (Nov–Mei)</strong> dan
        <strong>kalibrasi cuaca operasional lebih lemah di kotak Riau</strong>.
      </div>
    </div>
  `.trim();
}

export interface KerawananLayerControlProps {
  dataset: KerawananDataset | null;
  loading: boolean;
  error: string | null;
  enabled: boolean;
  onToggleEnabled: (next: boolean) => void;
  horizon: number;
  onChangeHorizon: (h: number) => void;
  nowUtcMs?: number;
  controlledOpen?: boolean;
  onOpenChange?: (open: boolean) => void;
}

export const KerawananLayerControl: React.FC<KerawananLayerControlProps> = ({
  dataset,
  loading,
  error,
  enabled,
  onToggleEnabled,
  horizon,
  onChangeHorizon,
  nowUtcMs,
  controlledOpen,
  onOpenChange
}) => {
  const available = Boolean(dataset) && !error;
  const staleStatus = isKerawananDataStale(dataset, nowUtcMs);
  const activeHorizon =
    dataset?.horizons.find((h) => h.horizon_hari === horizon) ?? dataset?.horizons[0] ?? null;
  const totalClamped =
    dataset?.ringkasan_di_luar_rentang_kalibrasi?.total_sel_horizon_terjepit ?? 0;

  return (
    <div className="bg-slate-900/95 text-slate-100 border border-slate-700/80 rounded-xl shadow-xl backdrop-blur-md max-w-[calc(100vw-4.5rem)] sm:max-w-xs w-full text-[11px]">
      <div className="px-2.5 py-1.5">
        <Collapsible
          storageKey="upwind_kerawanan_panel"
          defaultOpen={false}
          controlledOpen={controlledOpen}
          onOpenChange={onOpenChange}
          buttonLabel={enabled ? 'Atur' : 'Buka'}
          buttonClassName="!text-[10px] !py-0.5 !px-1.5"
          contentClassName="mt-2 pt-2 border-t border-slate-700/80 space-y-2.5"
          summary={
            <div className="flex flex-wrap items-center gap-1.5 min-w-0">
              <Flame className="w-3.5 h-3.5 text-amber-400 flex-shrink-0" aria-hidden="true" />
              <span className="font-semibold text-slate-100 truncate">
                Indeks Kerawanan (eksperimental)
              </span>
              {enabled && available && (
                <span className="px-1.5 py-0.5 rounded bg-amber-600/30 border border-amber-500/50 text-amber-200 text-[9px] font-semibold">
                  Aktif · {horizon === 0 ? 'Hari ini' : `+${horizon}`}
                </span>
              )}
              {staleStatus.stale && (
                <span
                  className="px-1.5 py-0.5 rounded bg-red-600/30 border border-red-500/60 text-red-200 text-[9px] font-semibold"
                  title={`Usia data ${staleStatus.ageHours?.toFixed(1) ?? '?'} jam > ambang ${staleStatus.thresholdHours} jam`}
                >
                  Data usang
                </span>
              )}
            </div>
          }
        >
          {/* Toggle Lapisan (default mati; nonaktif bila data tidak tersedia) */}
          <label
            className={`flex items-center justify-between gap-2 ${
              available ? 'cursor-pointer text-slate-100' : 'cursor-not-allowed text-slate-500 opacity-70'
            }`}
            title={!available ? 'Data Indeks Kerawanan belum tersedia untuk wilayah ini' : undefined}
          >
            <span className="flex items-center gap-2 font-medium">
              <input
                type="checkbox"
                checked={available ? enabled : false}
                disabled={!available}
                onChange={(e) => available && onToggleEnabled(e.target.checked)}
                className="rounded text-amber-500 focus:ring-0 bg-slate-800 border-slate-600 disabled:cursor-not-allowed"
              />
              <span>Tampilkan lapisan kerawanan</span>
            </span>
            <span className="text-[10px] font-mono text-slate-400">
              {loading ? 'Memuat...' : !available ? 'Nonaktif' : enabled ? 'Nyala' : 'Mati'}
            </span>
          </label>

          {/* Pesan ramah bila JSON hilang/tidak valid */}
          {!available && !loading && (
            <div className="p-2 rounded bg-slate-800/90 border border-slate-700 text-[10px] text-slate-300 leading-snug">
              {error ?? 'Data Indeks Kerawanan belum dihasilkan untuk wilayah ini.'}
            </div>
          )}

          {/* Pilihan Horizon */}
          <div className="space-y-1">
            <div className="flex items-center justify-between text-[10px] text-slate-400">
              <span>Horizon prakiraan</span>
              {activeHorizon && (
                <span className="font-mono text-slate-300">{activeHorizon.tanggal_target_utc} UTC</span>
              )}
            </div>
            <div className="grid grid-cols-4 gap-1">
              {KERAWANAN_HORIZON_LABELS.map((opt) => {
                const isSelected = horizon === opt.value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    disabled={!available}
                    aria-pressed={isSelected}
                    onClick={() => available && onChangeHorizon(opt.value)}
                    className={`px-1.5 py-1 rounded text-[10px] font-semibold border transition ${
                      !available
                        ? 'bg-slate-800/50 border-slate-700 text-slate-500 cursor-not-allowed'
                        : isSelected
                        ? 'bg-amber-600 border-amber-400 text-white'
                        : 'bg-slate-800 border-slate-700 text-slate-300 hover:bg-slate-700'
                    }`}
                  >
                    {opt.label}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Legenda */}
          <div className="space-y-1">
            <div className="text-[10px] text-slate-400">
              Legenda (grid {dataset?.grid.resolusi_deg ?? 0.25}°, relatif terhadap 2019–2022)
            </div>
            <div className="grid grid-cols-2 gap-1.5 text-[10px] text-slate-200">
              <div className="flex items-center gap-1.5">
                <span
                  className="inline-block w-3.5 h-3.5 rounded-sm border flex-shrink-0"
                  style={{
                    backgroundColor: `${KERAWANAN_COLORS.rendah.fill}66`,
                    borderColor: KERAWANAN_COLORS.rendah.stroke
                  }}
                />
                <span>Rendah</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span
                  className="inline-block w-3.5 h-3.5 rounded-sm border flex-shrink-0"
                  style={{
                    backgroundColor: `${KERAWANAN_COLORS.sedang.fill}7a`,
                    borderColor: KERAWANAN_COLORS.sedang.stroke
                  }}
                />
                <span>Sedang</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span
                  className="inline-block w-3.5 h-3.5 rounded-sm border flex-shrink-0"
                  style={{
                    backgroundColor: `${KERAWANAN_COLORS.tinggi.fill}94`,
                    borderColor: KERAWANAN_COLORS.tinggi.stroke
                  }}
                />
                <span>Tinggi</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="kerawanan-no-data-swatch inline-block w-3.5 h-3.5 rounded-sm flex-shrink-0" />
                <span>Tidak ada data</span>
              </div>
            </div>
          </div>

          {/* Metadata waktu & kalibrasi */}
          {dataset && (
            <div className="text-[10px] text-slate-400 space-y-0.5 border-t border-slate-800 pt-2">
              <div>
                Diperbarui: <span className="text-slate-200">{formatToWIB(dataset.waktu_ambil_data_utc)}</span>
              </div>
              <div>
                Kalibrasi:{' '}
                <span className="font-mono text-amber-200">
                  {dataset.status_kalibrasi_operasional ?? 'belum_dikalibrasi'}
                </span>
                {totalClamped > 0 ? ` (${totalClamped} sel-horizon terjepit)` : ''}
              </div>
              {staleStatus.stale && (
                <div className="text-red-300 font-medium">
                  Data harian berusia {staleStatus.ageHours?.toFixed(1) ?? '?'} jam (&gt; ambang{' '}
                  {staleStatus.thresholdHours} jam).
                </div>
              )}
            </div>
          )}

          {/* Peringatan tetap */}
          <div className="p-2 rounded bg-amber-950/50 border border-amber-500/40 text-[9.5px] text-amber-100 leading-snug">
            <strong>Indeks Kerawanan (eksperimental):</strong> BUKAN probabilitas kebakaran dan BUKAN
            peringatan resmi (rujuk BMKG dan SiPongi+). Kelas relatif terhadap 2019–2022; kurang andal
            pada musim basah (Nov–Mei); kalibrasi cuaca operasional lebih lemah di kotak Riau.
          </div>
        </Collapsible>
      </div>
    </div>
  );
};
