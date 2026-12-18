import React, { useState, useEffect } from 'react';
import { Image as ImageIcon, Grid, Layers, Info } from 'lucide-react';
import { fetchJsonFriendly } from '../api';

interface PatchItem {
  patch_id: string;
  scene_id: string;
  fold: number;
  patch_idx: number;
  iou_patch_str: string;
  iou_patch_val: number | null;
  panels: {
    citra: string;
    konsensus: string;
    prediksi: string;
  };
}

interface AdeganItem {
  scene_id: string;
  fold: number;
  label: string;
  iou_ab: number;
  panels: {
    citra_rgb: string;
    anotasi_a: string;
    anotasi_b: string;
    konsensus: string;
  };
}

interface GaleriIndex {
  keterangan_wajib: string[];
  legenda_warna: Record<string, { label: string; warna: string }>;
  adegan: AdeganItem[];
  patches: PatchItem[];
}

interface ModelGalleryProps {
  selectedFold: number;
  selectedSkenario: 'A' | 'B';
  selectedSeed: number;
  predOverlayUrl?: string;
  selisihOverlayUrl?: string;
  iouPred?: number;
}

export const ModelGallery: React.FC<ModelGalleryProps> = ({
  selectedFold,
  selectedSkenario,
  selectedSeed,
  predOverlayUrl,
  selisihOverlayUrl,
  iouPred
}) => {
  const [galeriData, setGaleriData] = useState<GaleriIndex | null>(null);
  const [viewTab, setViewTab] = useState<'adegan' | 'patch'>('adegan');
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    fetchJsonFriendly<GaleriIndex>('/hasil-model/galeri/index_galeri.json')
      .then((data) => {
        setGaleriData(data);
        setLoading(false);
      })
      .catch((err) => {
        console.warn('Galeri hasil model tidak tersedia:', err);
        setLoading(false);
      });
  }, []);

  if (loading) {
    return (
      <div className="p-4 text-center text-xs text-slate-400">
        Memuat Galeri Anotasi dan Prediksi...
      </div>
    );
  }

  if (!galeriData) {
    return null;
  }

  const currentAdegan = galeriData.adegan.find((a) => a.fold === selectedFold) || galeriData.adegan[0];

  return (
    <div className="bg-slate-950 text-slate-100 border-t border-slate-800 p-4 space-y-4">
      {/* Header Galeri */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
        <div>
          <h2 className="text-base font-bold text-white flex items-center gap-2">
            <ImageIcon className="w-5 h-5 text-purple-400" />
            <span>Galeri Anotasi dan Prediksi</span>
          </h2>
          <p className="text-xs text-slate-400">
            Perbandingan visual resolusi penuh dan grid 18 patch berlabel LOEO
          </p>
        </div>

        {/* Tab Pemilih Tampilan Galeri */}
        <div className="flex bg-slate-900 rounded-lg p-0.5 border border-slate-800 text-xs font-semibold">
          <button
            type="button"
            onClick={() => setViewTab('adegan')}
            className={`px-3 py-1.5 rounded-md transition ${
              viewTab === 'adegan'
                ? 'bg-purple-700 text-white shadow-sm'
                : 'text-slate-400 hover:text-white'
            }`}
          >
            Tampilan Adegan (6 Panel)
          </button>
          <button
            type="button"
            onClick={() => setViewTab('patch')}
            className={`px-3 py-1.5 rounded-md transition ${
              viewTab === 'patch'
                ? 'bg-purple-700 text-white shadow-sm'
                : 'text-slate-400 hover:text-white'
            }`}
          >
            Grid 18 Patch (3 Baris × 6 Patch) — Prediksi: Skenario B, seed 0
          </button>
        </div>
      </div>

      {/* Keterangan Wajib & Legenda Teks */}
      <div className="bg-slate-900/90 rounded-lg p-3 border border-slate-800 space-y-2 text-xs">
        <div className="flex items-start gap-2 text-amber-400 font-medium">
          <Info className="w-4 h-4 flex-shrink-0 mt-0.5" />
          <div className="space-y-0.5">
            {galeriData.keterangan_wajib.map((ket, idx) => (
              <p key={idx}>• {ket}</p>
            ))}
          </div>
        </div>

        {/* Legenda Teks Warna Ramah Buta Warna */}
        <div className="pt-2 border-t border-slate-800 flex flex-wrap gap-x-4 gap-y-1.5 text-[11px] text-slate-300">
          <span className="font-semibold text-slate-400">Legenda Teks:</span>
          <span className="flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-sm bg-[#d94801] inline-block"></span>
            <span>Asap pasti (Oranye-merah)</span>
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-sm bg-[#e6b400] inline-block"></span>
            <span>Ragu (Kuning)</span>
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-sm bg-[#787878] inline-block"></span>
            <span>Luar bingkai (Abu-abu)</span>
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-sm bg-[#d63384] inline-block"></span>
            <span>Prediksi model (Magenta)</span>
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-sm bg-[#1f77b4] inline-block"></span>
            <span>Anotasi A (Biru)</span>
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-sm bg-[#20b2aa] inline-block"></span>
            <span>Anotasi B (Hijau-kebiruan)</span>
          </span>
        </div>
      </div>

      {/* TAMPILAN 1: PER ADEGAN (6 PANEL BERDAMPINGAN) */}
      {viewTab === 'adegan' && currentAdegan && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between text-xs font-semibold text-slate-200 bg-slate-900 px-3 py-2 rounded-lg border border-slate-800">
            <span>Adegan: {currentAdegan.label}</span>
            <div className="flex gap-4">
              <span>
                IoU Kesepakatan A vs B:{' '}
                <strong className="text-amber-400 font-mono">
                  {currentAdegan.iou_ab.toFixed(4)}
                </strong>
              </span>
              <span>
                IoU Prediksi ({selectedSkenario} seed {selectedSeed}):{' '}
                <strong className="text-emerald-400 font-mono">
                  {iouPred !== undefined ? iouPred.toFixed(4) : '-'}
                </strong>
              </span>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {/* Panel 1: Citra RGB */}
            <div className="bg-slate-900 rounded-lg p-2 border border-slate-800 flex flex-col items-center">
              <span className="text-xs font-semibold text-slate-300 mb-1.5">
                1. Citra Komposit B03/B02/B01
              </span>
              <img
                src={`/hasil-model/${currentAdegan.panels.citra_rgb}`}
                alt="Citra RGB Komposit"
                className="w-full h-auto rounded border border-slate-800 object-contain"
              />
            </div>

            {/* Panel 2: Anotasi A */}
            <div className="bg-slate-900 rounded-lg p-2 border border-slate-800 flex flex-col items-center">
              <span className="text-xs font-semibold text-sky-400 mb-1.5">
                2. Anotasi A (Biru)
              </span>
              <div className="relative w-full aspect-[640/460] bg-slate-950 rounded border border-slate-800 overflow-hidden">
                <img
                  src={`/hasil-model/${currentAdegan.panels.citra_rgb}`}
                  alt="Citra Base"
                  className="absolute inset-0 w-full h-full object-contain opacity-40"
                />
                <img
                  src={`/hasil-model/${currentAdegan.panels.anotasi_a}`}
                  alt="Anotasi A"
                  className="absolute inset-0 w-full h-full object-contain"
                />
              </div>
            </div>

            {/* Panel 3: Anotasi B */}
            <div className="bg-slate-900 rounded-lg p-2 border border-slate-800 flex flex-col items-center">
              <span className="text-xs font-semibold text-teal-400 mb-1.5">
                3. Anotasi B (Hijau-kebiruan)
              </span>
              <div className="relative w-full aspect-[640/460] bg-slate-950 rounded border border-slate-800 overflow-hidden">
                <img
                  src={`/hasil-model/${currentAdegan.panels.citra_rgb}`}
                  alt="Citra Base"
                  className="absolute inset-0 w-full h-full object-contain opacity-40"
                />
                <img
                  src={`/hasil-model/${currentAdegan.panels.anotasi_b}`}
                  alt="Anotasi B"
                  className="absolute inset-0 w-full h-full object-contain"
                />
              </div>
            </div>

            {/* Panel 4: Konsensus */}
            <div className="bg-slate-900 rounded-lg p-2 border border-slate-800 flex flex-col items-center">
              <span className="text-xs font-semibold text-orange-400 mb-1.5">
                4. Konsensus (Pasti, Ragu, Luar Bingkai)
              </span>
              <div className="relative w-full aspect-[640/460] bg-slate-950 rounded border border-slate-800 overflow-hidden">
                <img
                  src={`/hasil-model/${currentAdegan.panels.citra_rgb}`}
                  alt="Citra Base"
                  className="absolute inset-0 w-full h-full object-contain opacity-40"
                />
                <img
                  src={`/hasil-model/${currentAdegan.panels.konsensus}`}
                  alt="Konsensus"
                  className="absolute inset-0 w-full h-full object-contain"
                />
              </div>
            </div>

            {/* Panel 5: Prediksi Model */}
            <div className="bg-slate-900 rounded-lg p-2 border border-slate-800 flex flex-col items-center">
              <span className="text-xs font-semibold text-pink-400 mb-1.5">
                5. Prediksi Model ({selectedSkenario} Seed {selectedSeed})
              </span>
              <div className="relative w-full aspect-[640/460] bg-slate-950 rounded border border-slate-800 overflow-hidden">
                <img
                  src={`/hasil-model/${currentAdegan.panels.citra_rgb}`}
                  alt="Citra Base"
                  className="absolute inset-0 w-full h-full object-contain opacity-40"
                />
                {predOverlayUrl && (
                  <img
                    src={predOverlayUrl}
                    alt="Prediksi Model"
                    className="absolute inset-0 w-full h-full object-contain"
                  />
                )}
              </div>
            </div>

            {/* Panel 6: Selisih (TP / FP / FN) */}
            <div className="bg-slate-900 rounded-lg p-2 border border-slate-800 flex flex-col items-center">
              <span className="text-xs font-semibold text-slate-300 mb-1.5">
                6. Selisih TP (Hijau) / FP (Oranye) / FN (Biru)
              </span>
              <div className="relative w-full aspect-[640/460] bg-slate-950 rounded border border-slate-800 overflow-hidden">
                <img
                  src={`/hasil-model/${currentAdegan.panels.citra_rgb}`}
                  alt="Citra Base"
                  className="absolute inset-0 w-full h-full object-contain opacity-40"
                />
                {selisihOverlayUrl && (
                  <img
                    src={selisihOverlayUrl}
                    alt="Selisih TP FP FN"
                    className="absolute inset-0 w-full h-full object-contain"
                  />
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAMPILAN 2: GRID 18 PATCH (3 ADEGAN × 6 PATCH) */}
      {viewTab === 'patch' && (
        <div className="space-y-6">
          <div className="bg-slate-900/90 px-3 py-2 rounded-md border border-slate-800 flex items-center justify-between text-xs font-semibold text-purple-300">
            <span>Grid 18 Patch (3 Baris × 6 Patch) — Prediksi: Skenario B, seed 0</span>
            <span className="text-slate-400 font-normal text-[11px]">Ambang biner 0,5 | 20 langkah</span>
          </div>
          {[0, 1, 2].map((fld) => {
            const adg = galeriData.adegan.find((a) => a.fold === fld);
            const patchList = galeriData.patches.filter((p) => p.fold === fld);

            return (
              <div key={fld} className="space-y-2">
                <div className="bg-slate-900 px-3 py-1.5 rounded-md border border-slate-800 text-xs font-semibold text-slate-300 flex items-center justify-between">
                  <span>Adegan {fld}: {adg?.label}</span>
                  <span className="text-slate-400 font-normal">6 Patch (p00 s.d. p05)</span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
                  {patchList.map((ptch) => (
                    <div
                      key={ptch.patch_id}
                      className="bg-slate-900 rounded-lg p-2 border border-slate-800 space-y-1.5"
                    >
                      <div className="flex items-center justify-between text-[11px] font-semibold text-slate-300">
                        <span>p{ptch.patch_idx.toString().padStart(2, '0')}</span>
                        <span className="text-purple-400 font-mono">
                          {ptch.iou_patch_str}
                        </span>
                      </div>

                      {/* 3 Panel Kecil: Citra | Konsensus | Prediksi */}
                      <div className="space-y-1">
                        <div>
                          <span className="text-[9px] text-slate-400">Citra B03/02/01</span>
                          <img
                            src={`/hasil-model/${ptch.panels.citra}`}
                            alt="Patch Citra"
                            className="w-full h-auto rounded border border-slate-800"
                          />
                        </div>
                        <div>
                          <span className="text-[9px] text-orange-400">Konsensus</span>
                          <img
                            src={`/hasil-model/${ptch.panels.konsensus}`}
                            alt="Patch Konsensus"
                            className="w-full h-auto rounded border border-slate-800"
                          />
                        </div>
                        <div>
                          <span className="text-[9px] text-pink-400">Prediksi Model</span>
                          <img
                            src={`/hasil-model/${ptch.panels.prediksi}`}
                            alt="Patch Prediksi"
                            className="w-full h-auto rounded border border-slate-800"
                          />
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
