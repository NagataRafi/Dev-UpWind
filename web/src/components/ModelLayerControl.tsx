import React from 'react';
import { ModelLayerVisibility } from '../types';
import { Layers, ChevronDown, ChevronUp, Eye, EyeOff, SplitSquareHorizontal, Map as MapIcon } from 'lucide-react';

interface ModelLayerControlProps {
  layers: ModelLayerVisibility;
  onChange: (layers: ModelLayerVisibility) => void;
  isCollapsed: boolean;
  onToggleCollapse: () => void;
  compareMode: boolean;
  onToggleCompare: () => void;
  hideBasemap: boolean;
  onToggleBasemap: () => void;
}

export const ModelLayerControl: React.FC<ModelLayerControlProps> = ({
  layers,
  onChange,
  isCollapsed,
  onToggleCollapse,
  compareMode,
  onToggleCompare,
  hideBasemap,
  onToggleBasemap
}) => {
  const toggleLayer = (key: keyof Omit<ModelLayerVisibility, 'predBinerOpacity' | 'probabilitasOpacity' | 'labelKonsensusOpacity' | 'selisihOpacity'>) => {
    onChange({
      ...layers,
      [key]: !layers[key]
    });
  };

  const updateOpacity = (key: 'predBinerOpacity' | 'probabilitasOpacity' | 'labelKonsensusOpacity' | 'selisihOpacity', val: number) => {
    onChange({
      ...layers,
      [key]: val
    });
  };

  return (
    <div className="bg-slate-900/95 text-slate-100 rounded-xl border border-slate-700 shadow-xl backdrop-blur-md w-72 sm:w-80 text-xs overflow-hidden transition-all duration-200">
      {/* Header Panel */}
      <div className="px-3.5 py-2.5 bg-slate-800/80 border-b border-slate-700/80 flex items-center justify-between select-none">
        <div className="flex items-center gap-2 font-bold text-slate-100">
          <Layers className="w-4 h-4 text-emerald-400" />
          <span>Lapisan Hasil Model (640×460)</span>
        </div>
        <button
          type="button"
          onClick={onToggleCollapse}
          aria-expanded={!isCollapsed}
          className="text-slate-300 hover:text-white p-1 rounded transition focus:outline-none focus:ring-2 focus:ring-sky-400"
          aria-label={isCollapsed ? 'Buka kontrol lapisan' : 'Tutup kontrol lapisan'}
        >
          {isCollapsed ? <ChevronDown className="w-4 h-4" /> : <ChevronUp className="w-4 h-4" />}
        </button>
      </div>

      {/* Daftar Lapisan */}
      {!isCollapsed && (
        <div className="p-3 space-y-3.5 max-h-[70vh] overflow-y-auto">
          {/* 1. Prediksi Biner */}
          <div className="space-y-1.5 bg-slate-800/40 p-2 rounded-lg border border-slate-700/50">
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2 cursor-pointer font-semibold text-slate-200">
                <input
                  type="checkbox"
                  checked={layers.predBiner}
                  onChange={() => toggleLayer('predBiner')}
                  className="rounded border-slate-600 text-red-600 focus:ring-red-500 bg-slate-700 w-3.5 h-3.5"
                />
                <span className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-red-600 inline-block shadow-sm"></span>
                  Prediksi Biner (P &ge; 0,5)
                </span>
              </label>
              <button
                type="button"
                onClick={() => toggleLayer('predBiner')}
                className="text-slate-400 hover:text-white"
              >
                {layers.predBiner ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5 text-slate-600" />}
              </button>
            </div>
            {layers.predBiner && (
              <div className="flex items-center gap-2 pt-1 pl-5">
                <span className="text-[10px] text-slate-400 w-12">Opasitas:</span>
                <input
                  type="range"
                  min="0.1"
                  max="1"
                  step="0.05"
                  value={layers.predBinerOpacity}
                  onChange={(e) => updateOpacity('predBinerOpacity', parseFloat(e.target.value))}
                  className="w-full h-1 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-red-500"
                />
                <span className="text-[10px] text-slate-400 w-7 text-right">
                  {Math.round(layers.predBinerOpacity * 100)}%
                </span>
              </div>
            )}
          </div>

          {/* 2. Probabilitas Kontinu */}
          <div className="space-y-1.5 bg-slate-800/40 p-2 rounded-lg border border-slate-700/50">
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2 cursor-pointer font-semibold text-slate-200">
                <input
                  type="checkbox"
                  checked={layers.probabilitas}
                  onChange={() => toggleLayer('probabilitas')}
                  className="rounded border-slate-600 text-amber-500 focus:ring-amber-400 bg-slate-700 w-3.5 h-3.5"
                />
                <span className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-gradient-to-r from-blue-500 via-amber-400 to-red-600 inline-block"></span>
                  Probabilitas (Gradien P)
                </span>
              </label>
              <button
                type="button"
                onClick={() => toggleLayer('probabilitas')}
                className="text-slate-400 hover:text-white"
              >
                {layers.probabilitas ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5 text-slate-600" />}
              </button>
            </div>
            {layers.probabilitas && (
              <div className="flex items-center gap-2 pt-1 pl-5">
                <span className="text-[10px] text-slate-400 w-12">Opasitas:</span>
                <input
                  type="range"
                  min="0.1"
                  max="1"
                  step="0.05"
                  value={layers.probabilitasOpacity}
                  onChange={(e) => updateOpacity('probabilitasOpacity', parseFloat(e.target.value))}
                  className="w-full h-1 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-amber-500"
                />
                <span className="text-[10px] text-slate-400 w-7 text-right">
                  {Math.round(layers.probabilitasOpacity * 100)}%
                </span>
              </div>
            )}
          </div>

          {/* 3. Label Konsensus */}
          <div className="space-y-1.5 bg-slate-800/40 p-2 rounded-lg border border-slate-700/50">
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2 cursor-pointer font-semibold text-slate-200">
                <input
                  type="checkbox"
                  checked={layers.labelKonsensus}
                  onChange={() => toggleLayer('labelKonsensus')}
                  className="rounded border-slate-600 text-emerald-500 focus:ring-emerald-400 bg-slate-700 w-3.5 h-3.5"
                />
                <span className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 inline-block shadow-sm"></span>
                  Label Konsensus (Pasti)
                </span>
              </label>
              <button
                type="button"
                onClick={() => toggleLayer('labelKonsensus')}
                className="text-slate-400 hover:text-white"
              >
                {layers.labelKonsensus ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5 text-slate-600" />}
              </button>
            </div>
            {layers.labelKonsensus && (
              <div className="flex items-center gap-2 pt-1 pl-5">
                <span className="text-[10px] text-slate-400 w-12">Opasitas:</span>
                <input
                  type="range"
                  min="0.1"
                  max="1"
                  step="0.05"
                  value={layers.labelKonsensusOpacity}
                  onChange={(e) => updateOpacity('labelKonsensusOpacity', parseFloat(e.target.value))}
                  className="w-full h-1 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-emerald-500"
                />
                <span className="text-[10px] text-slate-400 w-7 text-right">
                  {Math.round(layers.labelKonsensusOpacity * 100)}%
                </span>
              </div>
            )}
          </div>

          {/* 4. Selisih TP / FP / FN */}
          <div className="space-y-1.5 bg-slate-800/40 p-2 rounded-lg border border-slate-700/50">
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2 cursor-pointer font-semibold text-slate-200">
                <input
                  type="checkbox"
                  checked={layers.selisih}
                  onChange={() => toggleLayer('selisih')}
                  className="rounded border-slate-600 text-sky-500 focus:ring-sky-400 bg-slate-700 w-3.5 h-3.5"
                />
                <span className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-sky-500 inline-block shadow-sm"></span>
                  Selisih (TP / FP / FN)
                </span>
              </label>
              <button
                type="button"
                onClick={() => toggleLayer('selisih')}
                className="text-slate-400 hover:text-white"
              >
                {layers.selisih ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5 text-slate-600" />}
              </button>
            </div>
            {layers.selisih && (
              <div className="space-y-2 pt-1 pl-5">
                <div className="flex items-center gap-2">
                  <span className="text-[10px] text-slate-400 w-12">Opasitas:</span>
                  <input
                    type="range"
                    min="0.1"
                    max="1"
                    step="0.05"
                    value={layers.selisihOpacity}
                    onChange={(e) => updateOpacity('selisihOpacity', parseFloat(e.target.value))}
                    className="w-full h-1 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-sky-500"
                  />
                  <span className="text-[10px] text-slate-400 w-7 text-right">
                    {Math.round(layers.selisihOpacity * 100)}%
                  </span>
                </div>
                {/* Legenda Selisih Aksesibel */}
                <div className="grid grid-cols-3 gap-1 bg-slate-900/80 p-1.5 rounded text-[10px]">
                  <div className="flex items-center gap-1">
                    <span className="w-2 h-2 rounded-sm bg-[#2ca02c] inline-block"></span>
                    <span className="text-slate-300">TP (Hijau)</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <span className="w-2 h-2 rounded-sm bg-[#ff7f0e] inline-block"></span>
                    <span className="text-slate-300">FP (Oranye)</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <span className="w-2 h-2 rounded-sm bg-[#1f77b4] inline-block"></span>
                    <span className="text-slate-300">FN (Biru)</span>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Tombol Aksi: Bandingkan & Tanpa Peta Dasar */}
          <div className="flex flex-wrap gap-1.5 pt-1">
            <button
              type="button"
              onClick={onToggleCompare}
              aria-pressed={compareMode}
              className={`flex-1 flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg border font-semibold transition ${
                compareMode
                  ? 'bg-purple-600/90 border-purple-400 text-white shadow-sm'
                  : 'bg-slate-800/80 border-slate-700 text-slate-200 hover:bg-slate-700'
              }`}
            >
              <SplitSquareHorizontal className="w-3.5 h-3.5" />
              <span>Bandingkan</span>
            </button>
            <button
              type="button"
              onClick={onToggleBasemap}
              aria-pressed={hideBasemap}
              className={`flex-1 flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg border font-semibold transition ${
                hideBasemap
                  ? 'bg-amber-600/90 border-amber-400 text-white shadow-sm'
                  : 'bg-slate-800/80 border-slate-700 text-slate-200 hover:bg-slate-700'
              }`}
            >
              <MapIcon className="w-3.5 h-3.5" />
              <span>Tanpa peta dasar</span>
            </button>
          </div>

          {/* Keterangan Ringkas Lapisan */}
          <p className="text-[10px] text-slate-300 leading-relaxed bg-slate-950/60 border border-slate-800 rounded-lg px-2.5 py-1.5">
            Merah: prediksi; hijau: label konsensus; Selisih: TP hijau, FP oranye, FN biru.
          </p>
        </div>
      )}
    </div>
  );
};
