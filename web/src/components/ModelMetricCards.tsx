import React from 'react';
import { ModelEvaluasiData, ModelRunMeta } from '../types';
import { Award, Target, Activity, HelpCircle, Layers } from 'lucide-react';

interface ModelMetricCardsProps {
  run: ModelRunMeta | null;
  evaluasi: ModelEvaluasiData | null;
  areaKm2: number | null;
}

export const ModelMetricCards: React.FC<ModelMetricCardsProps> = ({
  run,
  evaluasi,
  areaKm2
}) => {
  // Nilai metrik diambil dari bundel SmokeFrame (evaluasi.metrik / flat) atau run index meta
  const iouI = evaluasi?.metrik?.iou_i ?? evaluasi?.iou_i ?? run?.evaluasi?.iou_i ?? (run as any)?.iou_i ?? null;
  const iouIi = evaluasi?.metrik?.iou_ii ?? evaluasi?.iou_ii ?? run?.evaluasi?.iou_ii ?? (run as any)?.iou_ii ?? null;
  const presisi = evaluasi?.metrik?.presisi ?? evaluasi?.presisi ?? run?.evaluasi?.presisi ?? (run as any)?.presisi ?? null;
  const recall = evaluasi?.metrik?.recall ?? evaluasi?.recall ?? run?.evaluasi?.recall ?? (run as any)?.recall ?? null;
  const f1 = evaluasi?.metrik?.f1 ?? evaluasi?.f1 ?? run?.evaluasi?.f1 ?? (run as any)?.f1 ?? (presisi !== null && recall !== null && (presisi + recall) > 0 ? (2 * presisi * recall) / (presisi + recall) : null);
  const fold = evaluasi?.fold ?? run?.fold ?? 0;

  // Baseline kanonikal (Otsu B01, Otsu B03, Konstan) dari bundel atau run meta
  const b = evaluasi?.baseline ?? run?.baseline ?? {
    otsu_b01: evaluasi?.pembanding_otsu_b01 ?? null,
    otsu_b03: evaluasi?.pembanding_otsu_b03 ?? null,
    konstan_semua_asap: evaluasi?.prediktor_konstan_semua_1 ?? null,
    konstan_semua_bukan: evaluasi?.prediktor_konstan_semua_0 ?? null
  };
  const sumberPembanding = evaluasi?.sumber_pembanding ?? 'D:\\upwind_data\\histogram_kelas';

  return (
    <div className="bg-slate-900/90 text-slate-100 border-b border-slate-800 px-3 sm:px-4 py-2 flex-shrink-0">
      <div className="max-w-7xl mx-auto flex flex-col md:flex-row md:items-center justify-between gap-2.5">
        {/* Metrik Utama: IoU(i), IoU(ii), Presisi, Recall */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 flex-1">
          {/* IoU (i) */}
          <div className="bg-slate-800/80 rounded-lg p-1.5 sm:p-2 border border-slate-700/60 flex flex-col justify-between">
            <div className="flex items-center justify-between text-slate-400 text-[10px] sm:text-[11px]">
              <span className="font-semibold text-emerald-400">IoU (i)</span>
              <span title="Ragu dianggap bukan-asap">ragu=0</span>
            </div>
            <div className="mt-0.5 flex items-baseline gap-1.5">
              <span className="text-base sm:text-lg font-bold text-slate-100 font-mono">
                {iouI !== null ? iouI.toFixed(4) : <span className="text-xs text-slate-400 font-normal">tidak tersedia</span>}
              </span>
            </div>
            <span className="text-[9px] sm:text-[10px] text-slate-400">
              Uji LOEO adegan {fold}
            </span>
          </div>

          {/* IoU (ii) */}
          <div className="bg-slate-800/80 rounded-lg p-1.5 sm:p-2 border border-slate-700/60 flex flex-col justify-between">
            <div className="flex items-center justify-between text-slate-400 text-[10px] sm:text-[11px]">
              <span className="font-semibold text-sky-400">IoU (ii)</span>
              <span title="Piksel ragu diabaikan dari evaluasi">ragu diabaikan</span>
            </div>
            <div className="mt-0.5 flex items-baseline gap-1.5">
              <span className="text-base sm:text-lg font-bold text-slate-100 font-mono">
                {iouIi !== null ? iouIi.toFixed(4) : <span className="text-xs text-slate-400 font-normal">tidak tersedia</span>}
              </span>
            </div>
            <span className="text-[9px] sm:text-[10px] text-slate-400">
              Hanya piksel pasti
            </span>
          </div>

          {/* Presisi & Recall */}
          <div className="bg-slate-800/80 rounded-lg p-1.5 sm:p-2 border border-slate-700/60 flex flex-col justify-between">
            <div className="flex items-center justify-between text-slate-400 text-[10px] sm:text-[11px]">
              <span className="font-semibold text-amber-400">Presisi & Recall</span>
              <span>
                {f1 !== null ? `F1: ${f1.toFixed(3)}` : 'F1: tidak tersedia'}
              </span>
            </div>
            <div className="mt-0.5 flex items-baseline gap-2 font-mono text-xs sm:text-sm font-bold text-slate-100">
              <span title="Presisi">
                {presisi !== null ? `P: ${presisi.toFixed(3)}` : 'P: tidak tersedia'}
              </span>
              <span className="text-slate-500">|</span>
              <span title="Recall">
                {recall !== null ? `R: ${recall.toFixed(3)}` : 'R: tidak tersedia'}
              </span>
            </div>
            <span className="text-[9px] sm:text-[10px] text-slate-400">
              Satu bingkai 20 langkah
            </span>
          </div>

          {/* Luas Terdeteksi Model */}
          <div className="bg-slate-800/80 rounded-lg p-1.5 sm:p-2 border border-slate-700/60 flex flex-col justify-between">
            <div className="flex items-center justify-between text-slate-400 text-[10px] sm:text-[11px]">
              <span className="font-semibold text-purple-400">Luas Terdeteksi</span>
              <span>cos(lat)</span>
            </div>
            <div className="mt-0.5 flex items-baseline gap-1">
              <span className="text-base sm:text-lg font-bold text-slate-100 font-mono">
                {areaKm2 !== null && areaKm2 !== undefined
                  ? areaKm2.toLocaleString('id-ID', { maximumFractionDigits: 1 })
                  : (run as any)?.area_km2 !== undefined
                  ? (run as any).area_km2.toLocaleString('id-ID', { maximumFractionDigits: 1 })
                  : '-'}
              </span>
              <span className="text-[10px] text-slate-400">km²</span>
            </div>
            <span className="text-[8px] sm:text-[9px] text-slate-400 leading-tight">
              Luas = jumlah piksel prediksi x luas piksel (koreksi cos lintang); perkiraan, bukan luas terverifikasi.
            </span>
          </div>
        </div>

        {/* Pembanding Baseline Kanonikal & Catatan 20 Langkah */}
        <div className="bg-slate-950/80 border border-slate-800 rounded-lg p-1.5 sm:p-2 text-[10px] sm:text-[11px] text-slate-300 md:w-80 flex flex-col justify-between space-y-1">
          <div className="font-semibold text-slate-200 flex items-center justify-between">
            <span title={`Sumber: ${sumberPembanding}`}>Pembanding Baseline Kanonikal</span>
            <span className="text-[9px] sm:text-[10px] text-slate-400 font-mono">IoU (i)</span>
          </div>
          <div className="grid grid-cols-2 gap-x-2 gap-y-0.5 font-mono text-[9px] sm:text-[10px] text-slate-300">
            <div>Otsu B01: <span className="text-amber-300 font-bold">{b?.otsu_b01?.iou_i != null ? b.otsu_b01.iou_i.toFixed(4) : 'tidak tersedia'}</span></div>
            <div>Otsu B03: <span className="text-amber-300 font-bold">{b?.otsu_b03?.iou_i != null ? b.otsu_b03.iou_i.toFixed(4) : 'tidak tersedia'}</span></div>
            <div>Semua asap: <span className="text-slate-400">{b?.konstan_semua_asap?.iou_i != null ? b.konstan_semua_asap.iou_i.toFixed(4) : 'tidak tersedia'}</span></div>
            <div>Semua bukan: <span className="text-slate-400">{b?.konstan_semua_bukan?.iou_i != null ? b.konstan_semua_bukan.iou_i.toFixed(4) : 'tidak tersedia'}</span></div>
          </div>
          <p className="text-[9px] sm:text-[10px] text-amber-400/90 leading-tight pt-0.5 border-t border-slate-800">
            Catatan: Model pilot dilatih hanya 20 langkah dengan masukan satu bingkai B03/B02/B01.
          </p>
        </div>
      </div>
    </div>
  );
};
