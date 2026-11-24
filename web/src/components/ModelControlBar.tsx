import React from 'react';
import { ModelIndex, ModelRunMeta } from '../types';
import { Layers, Calendar, Cpu, Hash } from 'lucide-react';

interface ModelControlBarProps {
  modelIndex: ModelIndex | null;
  selectedSkenario: 'A' | 'B';
  onSelectSkenario: (skenario: 'A' | 'B') => void;
  selectedFold: number;
  onSelectFold: (fold: number) => void;
  selectedSeed: number;
  onSelectSeed: (seed: number) => void;
  currentRun: ModelRunMeta | null;
}

export const ModelControlBar: React.FC<ModelControlBarProps> = ({
  modelIndex,
  selectedSkenario,
  onSelectSkenario,
  selectedFold,
  onSelectFold,
  selectedSeed,
  onSelectSeed,
  currentRun
}) => {
  const adeganOptions = [
    { fold: 0, id: 'asap_2019-09-05', label: '05 Sep 2019 (Fold 0 - Asap Pekat)' },
    { fold: 1, id: 'asap_2019-09-14', label: '14 Sep 2019 (Fold 1 - Puncak Karhutla)' },
    { fold: 2, id: 'terkini_2026-10-23', label: '23 Okt 2026 (Fold 2 - Hujan/Bersih)' }
  ];

  return (
    <div className="bg-slate-900 text-slate-200 border-b border-slate-800 px-3 sm:px-4 py-2 flex flex-wrap items-center justify-between gap-3 text-xs">
      <div className="flex flex-wrap items-center gap-3">
        {/* Selector Adegan (Fold) */}
        <div className="flex items-center gap-1.5">
          <Calendar className="w-3.5 h-3.5 text-sky-400" />
          <span className="font-semibold text-slate-300">Adegan:</span>
          <select
            value={selectedFold}
            onChange={(e) => onSelectFold(parseInt(e.target.value, 10))}
            className="bg-slate-800 text-slate-100 border border-slate-700 rounded-md px-2 py-1 text-xs focus:ring-1 focus:ring-red-500 focus:outline-none"
          >
            {adeganOptions.map((opt) => (
              <option key={opt.fold} value={opt.fold}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        {/* Selector Skenario A / B */}
        <div className="flex items-center gap-1.5">
          <Cpu className="w-3.5 h-3.5 text-emerald-400" />
          <span className="font-semibold text-slate-300">Model:</span>
          <div className="flex bg-slate-800 rounded-md p-0.5 border border-slate-700">
            <button
              type="button"
              onClick={() => onSelectSkenario('A')}
              className={`px-2 py-0.5 rounded text-xs transition font-medium ${
                selectedSkenario === 'A'
                  ? 'bg-red-600 text-white shadow-sm'
                  : 'text-slate-400 hover:text-white'
              }`}
              title="Skenario A: Dari nol (scratch)"
            >
              A (Dari Nol)
            </button>
            <button
              type="button"
              onClick={() => onSelectSkenario('B')}
              className={`px-2 py-0.5 rounded text-xs transition font-medium ${
                selectedSkenario === 'B'
                  ? 'bg-red-600 text-white shadow-sm'
                  : 'text-slate-400 hover:text-white'
              }`}
              title="Skenario B: Pralatih SmokeViz lalu fine-tune"
            >
              B (Pralatih SmokeViz)
            </button>
          </div>
        </div>

        {/* Selector Seed 0, 1, 2 */}
        <div className="flex items-center gap-1.5">
          <Hash className="w-3.5 h-3.5 text-amber-400" />
          <span className="font-semibold text-slate-300">Seed:</span>
          <div className="flex bg-slate-800 rounded-md p-0.5 border border-slate-700">
            {[0, 1, 2].map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => onSelectSeed(s)}
                className={`px-2 py-0.5 rounded text-xs transition font-mono ${
                  selectedSeed === s
                    ? 'bg-slate-700 text-amber-300 font-bold shadow-sm'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                {s}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Info Run Saat Ini */}
      {currentRun && (
        <div className="text-[11px] text-slate-400 flex items-center gap-2">
          <span className="font-mono text-slate-300">{currentRun.run_id}</span>
          <span>•</span>
          <span>Uji LOEO adegan {currentRun.fold} (di luar sampel)</span>
        </div>
      )}
    </div>
  );
};
