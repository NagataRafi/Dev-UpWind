import React from 'react';
import { SystemStatus, DashboardMode } from '../types';
import { Collapsible } from './Collapsible';

interface FooterBarProps {
  status: SystemStatus | null;
  onOpenAbout: () => void;
  mode?: DashboardMode;
}

/**
 * FR-W14: Baris atribusi kaki halaman (satu baris ringkas tetap terlihat, atribusi lengkap dalam Collapsible).
 */
export const FooterBar: React.FC<FooterBarProps> = ({ status, onOpenAbout, mode = 'mock' }) => {
  const isMock = status?.is_mock ?? true;
  const isModelMode = mode === 'model';
  const isHuluMode = mode === 'hulu';

  const attributionFull = (
    <div className="mt-1 pt-1 border-t border-slate-700/70 text-[10px] text-slate-300 leading-snug flex flex-wrap items-center gap-x-3 gap-y-1">
      {isHuluMode ? (
        <span className="text-orange-300 font-semibold">
          EKSPERIMENTAL, bukan operasional, bukan atribusi kausal.
        </span>
      ) : isModelMode ? (
        <span className="text-purple-300 font-semibold">
          Hasil model eksploratif pada adegan historis; bukan data contoh dan bukan real-time.
        </span>
      ) : isMock ? (
        <span className="text-orange-400 font-semibold">Saat ini: data contoh, bukan data asli.</span>
      ) : null}
      <span>
        Citra: Himawari-8/9 JMA/NOAA (AWS Open Data), diolah oleh Upwind (bukan data asli).{' '}
        Hotspot: We acknowledge the use of imagery from the NASA LANCE FIRMS
        (https://earthdata.nasa.gov/firms), part of the NASA Earth Science Data and Information
        System (ESDIS).{' '}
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
        Pralatih SmokeViz (CC BY 4.0): Koki et al. (NeurIPS 2025, DOI: belum diverifikasi).{' '}
        Indeks Kerawanan Api (eksperimental) memakai ulang Open-Meteo (CC BY 4.0) dan NASA FIRMS.
      </span>
      <button
        type="button"
        onClick={onOpenAbout}
        className="ml-auto underline hover:text-white transition text-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400 rounded"
      >
        Atribusi dan keterbatasan lengkap di Tentang
      </button>
    </div>
  );

  return (
    <footer className="px-3 py-1 bg-slate-900 border-t border-slate-800 text-[10px] text-slate-300 flex-shrink-0">
      <Collapsible
        storageKey="upwind_footer_atribusi"
        defaultOpen={false}
        buttonLabel="Atribusi lengkap"
        buttonClassName="!py-0.5 !px-1.5 !text-[10px]"
        summary={
          <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[10px] text-slate-300 truncate">
            <span className="truncate">
              Sumber: Himawari JMA/NOAA · NASA FIRMS · Open-Meteo (CC BY 4.0) · SmokeViz (CC BY 4.0)
            </span>
            <button
              type="button"
              onClick={onOpenAbout}
              className="underline hover:text-white transition text-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400 rounded flex-shrink-0"
            >
              Tentang
            </button>
          </div>
        }
      >
        {attributionFull}
      </Collapsible>
    </footer>
  );
};
