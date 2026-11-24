import React from 'react';
import { SystemStatus } from '../types';

interface FooterBarProps {
  status: SystemStatus | null;
  onOpenAbout: () => void;
  mode?: 'mock' | 'model';
}

/**
 * FR-W14: Baris atribusi kaki halaman.
 * Teks mode model eksploratif terpisah dari mode operasional mock data.
 */
export const FooterBar: React.FC<FooterBarProps> = ({ status, onOpenAbout, mode = 'mock' }) => {
  const isMock = status?.is_mock ?? true;
  const isModelMode = mode === 'model';

  if (isModelMode) {
    return (
      <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5 px-3 py-1 bg-slate-900 border-t border-slate-800 text-[10px] text-slate-300">
        <span>
          Hasil model eksploratif pada adegan historis; bukan data contoh dan bukan real-time. Citra: Himawari-8/9 (JMA/NOAA via AWS Open Data), diolah oleh Upwind (bukan data asli).
        </span>
        <button
          type="button"
          onClick={onOpenAbout}
          className="ml-auto underline hover:text-white transition text-sky-400"
        >
          Atribusi dan keterbatasan lengkap di Tentang
        </button>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5 px-3 py-1 bg-slate-800/95 border-t border-slate-700 text-[10px] text-slate-400">
      <span>Sumber direncanakan (data asli): Himawari-9 JMA/NOAA - FIRMS NASA - Angin Prakiraan Model Open-Meteo (CC BY 4.0) / ERA5-Land ECMWF</span>
      {isMock && (
        <span className="text-orange-400 font-semibold">
          Saat ini: data contoh, bukan data asli
        </span>
      )}
      <button
        type="button"
        onClick={onOpenAbout}
        className="ml-auto underline hover:text-white transition"
      >
        Atribusi dan keterbatasan lengkap di Tentang
      </button>
    </div>
  );
};
