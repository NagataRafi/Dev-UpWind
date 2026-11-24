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
  if (!run || !evaluasi) return null;

  const m = evaluasi.metrik;
  const b = evaluasi.baseline;

  return (
    <div className="bg-slate-900/90 text-slate-100 border-b border-slate-800 px-3 sm:px-4 py-2.5 flex-shrink-0">
      <div className="max-w-7xl mx-auto flex flex-col md:flex-row md:items-center justify-between gap-3">
        {/* Metrik Utama: IoU(i), IoU(ii), Presisi, Recall */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 flex-1">
          {/* IoU (i) */}
          <div className="bg-slate-800/80 rounded-lg p-2 border border-slate-700/60 flex flex-col justify-between">
            <div className="flex items-center justify-between text-slate-400 text-[11px]">
              <span className="font-semibold text-emerald-400">IoU (i)</span>
              <span title="Ragu dianggap bukan-asap">ragu=0</span>
            </div>
            <div className="mt-1 flex items-baseline gap-1.5">
              <span className="text-lg font-bold text-slate-100 font-mono">
                {m.iou_i.toFixed(4)}
              </span>
            </div>
            <span className="text-[10px] text-slate-400">
              Uji LOEO adegan {evaluasi.fold}
            </span>
          </div>

          {/* IoU (ii) */}
          <div className="bg-slate-800/80 rounded-lg p-2 border border-slate-700/60 flex flex-col justify-between">
            <div className="flex items-center justify-between text-slate-400 text-[11px]">
              <span className="font-semibold text-sky-400">IoU (ii)</span>
              <span title="Piksel ragu diabaikan dari evaluasi">ragu diabaikan</span>
            </div>
            <div className="mt-1 flex items-baseline gap-1.5">
              <span className="text-lg font-bold text-slate-100 font-mono">
                {m.iou_ii.toFixed(4)}
              </span>
            </div>
            <span className="text-[10px] text-slate-400">
              Hanya piksel pasti
            </span>
          </div>

          {/* Presisi & Recall */}
          <div className="bg-slate-800/80 rounded-lg p-2 border border-slate-700/60 flex flex-col justify-between">
            <div className="flex items-center justify-between text-slate-400 text-[11px]">
              <span className="font-semibold text-amber-400">Presisi & Recall</span>
              <span>F1: {m.f1.toFixed(3)}</span>
            </div>
            <div className="mt-1 flex items-baseline gap-2 font-mono text-sm font-bold text-slate-100">
              <span title="Presisi">P: {m.presisi.toFixed(3)}</span>
              <span className="text-slate-500">|</span>
              <span title="Recall">R: {m.recall.toFixed(3)}</span>
            </div>
            <span className="text-[10px] text-slate-400">
              Interseksi: {m.n_interseksi.toLocaleString()} px
            </span>
          </div>

          {/* Luas Terdeteksi Model */}
          <div className="bg-slate-800/80 rounded-lg p-2 border border-slate-700/60 flex flex-col justify-between">
            <div className="flex items-center justify-between text-slate-400 text-[11px]">
              <span className="font-semibold text-purple-400">Luas Terdeteksi</span>
              <span>koreksi cos(lat)</span>
            </div>
            <div className="mt-1 flex items-baseline gap-1.5">
              <span className="text-lg font-bold text-slate-100 font-mono">
                {areaKm2 !== null ? areaKm2.toLocaleString('id-ID', { maximumFractionDigits: 1 }) : '-'}
              </span>
              <span className="text-xs text-slate-400">km²</span>
            </div>
            <span className="text-[10px] text-slate-400">
              {m.n_pos_pred.toLocaleString()} px terprediksi
            </span>
          </div>
        </div>

        {/* Pembanding Baseline Kanonikal & Catatan 20 Langkah */}
        <div className="bg-slate-950/80 border border-slate-800 rounded-lg p-2 text-[11px] text-slate-300 md:w-80 flex flex-col justify-between space-y-1">
          <div className="font-semibold text-slate-200 flex items-center justify-between">
            <span>Pembanding Baseline Kanonikal</span>
            <span className="text-[10px] text-slate-400 font-mono">IoU (i)</span>
          </div>
          <div className="grid grid-cols-2 gap-x-2 gap-y-0.5 font-mono text-[10px] text-slate-300">
            <div>Otsu B01: <span className="text-amber-300 font-bold">{b.otsu_b01 ? b.otsu_b01.iou_i.toFixed(4) : '-'}</span></div>
            <div>Otsu B03: <span className="text-amber-300 font-bold">{b.otsu_b03 ? b.otsu_b03.iou_i.toFixed(4) : '-'}</span></div>
            <div>Semua asap: <span className="text-slate-400">{b.konstan_semua_asap ? b.konstan_semua_asap.iou_i.toFixed(4) : '-'}</span></div>
            <div>Semua bukan: <span className="text-slate-400">{b.konstan_semua_bukan ? b.konstan_semua_bukan.iou_i.toFixed(4) : '-'}</span></div>
          </div>
          <p className="text-[10px] text-amber-400/90 leading-tight pt-0.5 border-t border-slate-800">
            Catatan: Model pilot dilatih hanya 20 langkah dengan masukan satu bingkai B03/B02/B01.
          </p>
        </div>
      </div>
    </div>
  );
};
