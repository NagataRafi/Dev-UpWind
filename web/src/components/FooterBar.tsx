import React from 'react';
import { SystemStatus, DashboardMode } from '../types';

interface FooterBarProps {
  status: SystemStatus | null;
  onOpenAbout: () => void;
  mode?: DashboardMode;
}

/**
 * FR-W14: Baris atribusi kaki halaman (teks mengikuti THIRD_PARTY_NOTICES.md & DATA_NOTICE.md).
 */
export const FooterBar: React.FC<FooterBarProps> = ({ status, onOpenAbout, mode = 'mock' }) => {
  const isMock = status?.is_mock ?? true;
  const isModelMode = mode === 'model';
  const isHuluMode = mode === 'hulu';

  const attributionCommon = (
    <span className="leading-snug">
      Citra: Himawari-8/9 JMA/NOAA (AWS Open Data), diolah oleh Upwind (bukan data asli).{' '}
      Hotspot: We acknowledge the use of imagery from the NASA LANCE FIRMS (https://earthdata.nasa.gov/firms), part of the NASA Earth Science Data and Information System (ESDIS).{' '}
      Angin:{' '}
      <a
        href="https://open-meteo.com/"
        target="_blank"
        rel="noreferrer"
        className="underline hover:text-white"
      >
        Weather data by Open-Meteo.com
      </a>{' '}
      (CC BY 4.0).{' '}
      Pralatih SmokeViz (CC BY 4.0): Koki et al. (NeurIPS 2025, DOI: belum diverifikasi).
    </span>
  );

  if (isHuluMode) {
    return (
      <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5 px-3 py-1 bg-slate-900 border-t border-slate-800 text-[10px] text-slate-300">
        <span className="text-orange-300 font-semibold">
          EKSPERIMENTAL, bukan operasional, bukan atribusi kausal.
        </span>
        {attributionCommon}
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

  if (isModelMode) {
    return (
      <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5 px-3 py-1 bg-slate-900 border-t border-slate-800 text-[10px] text-slate-300">
        <span>
          Hasil model eksploratif pada adegan historis; bukan data contoh dan bukan real-time.
        </span>
        {attributionCommon}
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
      {attributionCommon}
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
