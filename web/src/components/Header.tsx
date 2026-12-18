import React from 'react';
import { RegionId, SystemStatus, DashboardMode, HuluSourceMode } from '../types';
import { Flame, Info, AlertTriangle, ShieldAlert } from 'lucide-react';

interface HeaderProps {
  regionId: RegionId;
  onRegionChange: (reg: RegionId) => void;
  status: SystemStatus | null;
  onOpenAbout: () => void;
  mode?: DashboardMode;
  onModeChange?: (mode: DashboardMode) => void;
  huluSource?: HuluSourceMode;
  onSelectTerkini?: () => void;
  onSelectHuluG2?: () => void;
  huluRegionLabel?: string;
  terkiniRegionId?: RegionId;
  onTerkiniRegionChange?: (reg: RegionId) => void;
}

export const Header: React.FC<HeaderProps> = ({
  regionId,
  onRegionChange,
  status,
  onOpenAbout,
  mode = 'mock',
  onModeChange,
  huluSource = 'g2',
  onSelectTerkini,
  onSelectHuluG2,
  huluRegionLabel,
  terkiniRegionId = 'riau',
  onTerkiniRegionChange
}) => {
  const isMock = status?.is_mock ?? true;
  const isModelMode = mode === 'model';
  const isHuluMode = mode === 'hulu';
  const isTerkiniMode = isHuluMode && huluSource === 'terkini';
  const nextMobileMode: DashboardMode = isModelMode ? 'hulu' : isHuluMode ? 'mock' : 'model';
  const nextMobileLabel = isModelMode ? 'Hulu Asap' : isHuluMode ? 'Data Contoh' : 'Hasil Model';

  return (
    <header className="bg-slate-900 text-white shadow-md z-30 flex-shrink-0 border-b border-slate-800">
      {/* FR-W10: Spanduk Permanen Data Tiruan (Hanya jika mode mock) */}
      {mode === 'mock' && isMock && (
        <div 
          role="alert"
          className="bg-amber-600 text-amber-950 font-bold px-3 py-1 text-xs tracking-wider uppercase text-center flex items-center justify-center gap-1.5 shadow-inner"
        >
          <AlertTriangle className="w-4 h-4 text-amber-950 flex-shrink-0" />
          <span>DATA CONTOH, BUKAN DATA ASLI (FR-W10)</span>
          <span className="hidden sm:inline font-normal text-[11px] opacity-90">— Jangan dijadikan acuan operasional lapangan</span>
        </div>
      )}

      {/* Spanduk Permanen Mode Hasil Model (Tanpa tombol tutup) */}
      {isModelMode && (
        <div 
          role="alert"
          className="bg-purple-900 text-purple-100 font-bold px-3 py-1 text-xs tracking-wider uppercase text-center flex items-center justify-center gap-1.5 shadow-inner border-b border-purple-800"
        >
          <ShieldAlert className="w-4 h-4 text-purple-300 flex-shrink-0" />
          <span>HASIL MODEL EKSPLORATIF PADA ADEGAN HISTORIS (UJI DI LUAR SAMPEL), BUKAN PEMANTAUAN REAL-TIME</span>
        </div>
      )}

      {/* Spanduk Permanen Mode Hulu Asap (Terkini / Studi Kasus G2) */}
      {isHuluMode && (
        <div
          role="alert"
          className="bg-orange-900 text-orange-100 font-bold px-2.5 sm:px-3 py-0.5 sm:py-1 text-[10px] sm:text-xs leading-tight tracking-wider uppercase text-center flex items-center justify-center gap-1.5 shadow-inner border-b border-orange-800"
        >
          <ShieldAlert className="w-4 h-4 text-orange-300 flex-shrink-0" />
          <span>
            {isTerkiniMode
              ? 'EKSPERIMENTAL, BUKAN OPERASIONAL, BUKAN ATRIBUSI KAUSAL — HULU ASAP TERKINI (OTSU B01 BELUM TERVALIDASI)'
              : 'EKSPERIMENTAL, BUKAN OPERASIONAL, BUKAN ATRIBUSI KAUSAL — STUDI KASUS HULU ASAP G2'}
          </span>
        </div>
      )}

      {/* Bar Navigasi Utama */}
      <div className="max-w-7xl mx-auto px-3 sm:px-4 py-2 flex items-center justify-between gap-2">
        {/* FR-W17: Identitas Aplikasi & Tab Pemilihan Mode */}
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="bg-red-600 p-1.5 rounded-lg text-white shadow-sm flex-shrink-0">
            <Flame className="w-5 h-5 fill-white" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h1 className="text-base sm:text-lg font-black tracking-tight text-white flex items-center gap-1">
                Upwind
              </h1>
              {/* FR-W13: Label Perkiraan, bukan jaminan */}
              <span className="hidden md:inline-flex items-center text-[10px] bg-slate-800 text-amber-400 border border-amber-500/30 px-1.5 py-0.5 rounded font-medium">
                Perkiraan, bukan jaminan
              </span>
            </div>
            <p className="hidden sm:block text-[11px] sm:text-xs text-slate-300 truncate font-normal">
              {isModelMode
                ? 'Inspeksi hasil model U-Net (Fase 1/1b) pada adegan historis Kalteng'
                : isTerkiniMode
                ? 'Pemantauan satu-kali kandidat titik panas hulu asap terkini (eksperimental)'
                : isHuluMode
                ? 'Studi kasus kualitatif kandidat titik panas hulu asap (eksperimental)'
                : 'Pemantau asap karhutla dan titik panas hulu asap (rancangan contoh)'}
            </p>
          </div>
        </div>

        {/* Tab Pemilihan Mode: Terkini, Hasil Model, Studi Kasus G2, dan Rancangan Operasional */}
        {onModeChange && (
          <div className="hidden lg:flex bg-slate-800 rounded-lg p-0.5 border border-slate-700 text-xs font-semibold">
            <button
              type="button"
              onClick={() => (onSelectTerkini ? onSelectTerkini() : onModeChange('hulu'))}
              className={`px-3 py-1.5 rounded-md transition-all ${
                isTerkiniMode
                  ? 'bg-amber-700 text-white shadow-sm'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              Hulu Asap Terkini (eksperimental)
            </button>
            <button
              type="button"
              onClick={() => onModeChange('model')}
              className={`px-3 py-1.5 rounded-md transition-all ${
                isModelMode
                  ? 'bg-purple-700 text-white shadow-sm'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              Hasil Model (data nyata, adegan historis)
            </button>
            <button
              type="button"
              onClick={() => (onSelectHuluG2 ? onSelectHuluG2() : onModeChange('hulu'))}
              className={`px-3 py-1.5 rounded-md transition-all ${
                isHuluMode && !isTerkiniMode
                  ? 'bg-orange-700 text-white shadow-sm'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              Hulu Asap (eksperimental)
            </button>
            <button
              type="button"
              onClick={() => onModeChange('mock')}
              className={`px-3 py-1.5 rounded-md transition-all ${
                mode === 'mock'
                  ? 'bg-slate-700 text-white shadow-sm'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              Rancangan Operasional (data contoh)
            </button>
          </div>
        )}

        {/* Pilihan Wilayah (FR-W1) dan Tombol Tentang (FR-W13, FR-W14) */}
        <div className="flex items-center gap-2 flex-shrink-0">
          {/* FR-W1: Pilihan Wilayah (Mode mock atau Hulu Terkini) */}
          {mode === 'mock' || isTerkiniMode ? (
            <div className="flex bg-slate-800 rounded-lg p-0.5 border border-slate-700 text-xs font-semibold">
              {(['riau', 'kalteng'] as RegionId[]).map((reg) => {
                const aktif = isTerkiniMode ? terkiniRegionId === reg : regionId === reg;
                const labelReg = reg === 'riau' ? 'Riau' : 'Kalteng';
                return (
                  <button
                    key={reg}
                    type="button"
                    onClick={() =>
                      isTerkiniMode
                        ? onTerkiniRegionChange?.(reg)
                        : onRegionChange(reg)
                    }
                    className={`px-2.5 py-1.5 rounded-md transition-all ${
                      aktif
                        ? isTerkiniMode
                          ? 'bg-amber-600 text-white shadow-sm'
                          : 'bg-red-600 text-white shadow-sm'
                        : 'text-slate-300 hover:text-white hover:bg-slate-700'
                    }`}
                  >
                    {labelReg}
                  </button>
                );
              })}
            </div>
          ) : isHuluMode ? (
            <div className="flex items-center gap-1.5 bg-slate-800 text-orange-300 px-2.5 py-1 rounded-lg border border-orange-800/60 text-xs font-medium">
              <span>Studi Kasus: Kalteng (G2 v3)</span>
            </div>
          ) : (
            <div className="flex items-center gap-1.5 bg-slate-800 text-purple-300 px-2.5 py-1 rounded-lg border border-purple-800/60 text-xs font-medium">
              <span>Wilayah: Kalteng (460×640)</span>
            </div>
          )}

          {/* Tombol switch mode mobile */}
          {onModeChange && (
            <button
              type="button"
              onClick={() => onModeChange(nextMobileMode)}
              className="lg:hidden flex items-center gap-1 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs px-2 py-1.5 rounded-lg border border-slate-700 transition"
              title="Ganti Mode Dasbor"
            >
              {nextMobileLabel}
            </button>
          )}

          {/* Tombol Tentang & Keterbatasan */}
          <button
            type="button"
            onClick={onOpenAbout}
            className="flex items-center gap-1 bg-slate-800 hover:bg-slate-700 text-slate-200 hover:text-white text-xs px-2.5 py-1.5 rounded-lg border border-slate-700 transition"
            title="Tentang metodologi dan keterbatasan satelit"
          >
            <Info className="w-3.5 h-3.5 text-sky-400" />
            <span className="hidden sm:inline font-medium">Tentang</span>
          </button>
        </div>
      </div>
    </header>
  );
};
