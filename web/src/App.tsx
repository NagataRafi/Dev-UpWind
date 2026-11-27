import React, { useState, useEffect } from 'react';
import {
  RegionId,
  SystemStatus,
  FrameIndexItem,
  FrameBundle,
  LayerVisibility,
  ModelIndex,
  ModelFrameBundle,
  ModelRunMeta,
  ModelLayerVisibility
} from './types';
import {
  fetchSystemStatus,
  fetchFrameIndex,
  fetchFrameBundle,
  fetchModelIndex,
  fetchModelBundle
} from './api';
import { Header } from './components/Header';
import { StatusBanner } from './components/StatusBanner';
import { SummaryCards } from './components/SummaryCards';
import { MapView } from './components/MapView';
import { LayerControl } from './components/LayerControl';
import { UpwindPanel } from './components/UpwindPanel';
import { TimeSlider } from './components/TimeSlider';
import { AboutModal } from './components/AboutModal';
import { FooterBar } from './components/FooterBar';
import { ModelControlBar } from './components/ModelControlBar';
import { ModelMetricCards } from './components/ModelMetricCards';
import { ModelMapView } from './components/ModelMapView';
import { ModelLayerControl } from './components/ModelLayerControl';
import { ModelGallery } from './components/ModelGallery';

export const App: React.FC = () => {
  // Mode dasbor: 'model' (default bawaan) atau 'mock' (?mode=mock)
  const [dashboardMode, setDashboardMode] = useState<'mock' | 'model'>('model');

  // Inisialisasi mode dari query string URL saat pertama dimuat
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get('mode') === 'mock') {
      setDashboardMode('mock');
    } else if (params.get('mode') === 'model') {
      setDashboardMode('model');
    }
  }, []);

  const handleModeChange = (mode: 'mock' | 'model') => {
    setDashboardMode(mode);
    const url = new URL(window.location.href);
    if (mode === 'mock') {
      url.searchParams.set('mode', 'mock');
    } else {
      url.searchParams.delete('mode'); // mode model adalah default
    }
    window.history.replaceState({}, '', url.toString());
  };

  // State untuk Mode Operasional (Mock)
  const [regionId, setRegionId] = useState<RegionId>('riau');
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [indexItems, setIndexItems] = useState<FrameIndexItem[]>([]);
  const [currentIndex, setCurrentIndex] = useState<number>(0);
  const [bundle, setBundle] = useState<FrameBundle | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Status Lapisan Peta Mode Mock
  const [layers, setLayers] = useState<LayerVisibility>({
    smokeMask: true,
    smokeMaskOpacity: 0.85,
    smokeProb: false,
    smokeProbOpacity: 0.8,
    smokeUnc: false,
    smokeUncOpacity: 0.8,
    hotspots: true,
    wind: true,
    motionArrow: true
  });

  const [selectedHotspotId, setSelectedHotspotId] = useState<string | null>(null);
  const [isAboutOpen, setIsAboutOpen] = useState<boolean>(false);
  const [isLayerControlCollapsed, setIsLayerControlCollapsed] = useState<boolean>(true);
  const [isMobilePanelOpen, setIsMobilePanelOpen] = useState<boolean>(false);

  // State untuk Mode Hasil Model (Eksploratif)
  const [modelIndex, setModelIndex] = useState<ModelIndex | null>(null);
  const [selectedSkenario, setSelectedSkenario] = useState<'A' | 'B'>('B');
  const [selectedFold, setSelectedFold] = useState<number>(0);
  const [selectedSeed, setSelectedSeed] = useState<number>(0);
  const [modelBundle, setModelBundle] = useState<ModelFrameBundle | null>(null);
  const [modelLoading, setModelLoading] = useState<boolean>(false);
  const [modelError, setModelError] = useState<string | null>(null);
  const [isModelLayerCollapsed, setIsModelLayerCollapsed] = useState<boolean>(false);

  // Status Lapisan Peta Mode Model (Default Bawaan: Hanya Selisih aktif, Prediksi Biner & Label Konsensus mati)
  const [modelLayers, setModelLayers] = useState<ModelLayerVisibility>({
    predBiner: false,
    predBinerOpacity: 0.85,
    probabilitas: false,
    probabilitasOpacity: 0.8,
    labelKonsensus: false,
    labelKonsensusOpacity: 0.75,
    selisih: true,
    selisihOpacity: 0.8
  });
  const [isCompareMode, setIsCompareMode] = useState<boolean>(false);
  const [hideModelBasemap, setHideModelBasemap] = useState<boolean>(false);
  const [hideMockBasemap, setHideMockBasemap] = useState<boolean>(false);

  const handleToggleCompare = () => {
    setIsCompareMode((prev) => {
      const next = !prev;
      if (next) {
        setModelLayers((l) => ({
          ...l,
          predBiner: true,
          labelKonsensus: true,
          selisih: false,
          probabilitas: false
        }));
      }
      return next;
    });
  };

  const handleModelLayersChange = (next: ModelLayerVisibility) => {
    setModelLayers(next);
    if (isCompareMode && (!next.predBiner || !next.labelKonsensus)) {
      setIsCompareMode(false);
    }
  };

  // 1. Muat Status Sistem Global (Mode Mock)
  useEffect(() => {
    fetchSystemStatus()
      .then(setStatus)
      .catch((err) => console.warn('Peringatan status sistem:', err));
  }, []);

  // 2. Muat Indeks Bingkai saat Wilayah Berganti (Mode Mock, FR-W1)
  useEffect(() => {
    if (dashboardMode !== 'mock') return;
    setLoading(true);
    setError(null);
    setSelectedHotspotId(null);

    fetchFrameIndex(regionId)
      .then((items) => {
        setIndexItems(items);
        if (items.length > 0) {
          const latestIdx = items.length - 1;
          setCurrentIndex(latestIdx);
        }
      })
      .catch((err) => {
        setError(err.message);
        setLoading(false);
      });
  }, [regionId, dashboardMode]);

  // 3. Muat Data Bingkai Terpilih (Mode Mock, FR-W9, FR-W16)
  useEffect(() => {
    if (dashboardMode !== 'mock') return;
    if (indexItems.length === 0 || currentIndex < 0 || currentIndex >= indexItems.length) return;

    const item = indexItems[currentIndex];
    setLoading(true);

    fetchFrameBundle(regionId, item.timestamp_safe)
      .then((data) => {
        setBundle(data);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message);
        setLoading(false);
      });
  }, [regionId, indexItems, currentIndex, dashboardMode]);

  // 4. Muat Indeks Hasil Model saat Masuk Mode Model
  useEffect(() => {
    if (dashboardMode !== 'model') return;
    if (!modelIndex) {
      setModelLoading(true);
      fetchModelIndex()
        .then((idx) => {
          setModelIndex(idx);
          setModelLoading(false);
        })
        .catch((err) => {
          setModelError(err.message);
          setModelLoading(false);
        });
    }
  }, [dashboardMode, modelIndex]);

  // Cari Run Meta yang Cocok di Mode Model
  const currentModelRun: ModelRunMeta | null = React.useMemo(() => {
    if (!modelIndex) return null;
    return (
      modelIndex.runs.find(
        (r) =>
          ((r as any).scenario === selectedSkenario || r.skenario === selectedSkenario) &&
          r.fold === selectedFold &&
          r.seed === selectedSeed
      ) ?? null
    );
  }, [modelIndex, selectedSkenario, selectedFold, selectedSeed]);

  // 5. Muat Bundel Hasil Model Sesuai Skenario, Fold, Seed
  useEffect(() => {
    if (dashboardMode !== 'model' || !currentModelRun) return;

    setModelLoading(true);
    setModelError(null);

    fetchModelBundle(currentModelRun.bundle_file)
      .then((data) => {
        setModelBundle(data);
        setModelLoading(false);
      })
      .catch((err) => {
        setModelError(err.message);
        setModelLoading(false);
      });
  }, [dashboardMode, currentModelRun]);

  return (
    <div className="flex flex-col h-screen w-screen overflow-hidden bg-slate-950 font-sans">
      {/* Header Utama dengan Toggle Mode */}
      <Header
        regionId={regionId}
        onRegionChange={(reg) => setRegionId(reg)}
        status={status}
        onOpenAbout={() => setIsAboutOpen(true)}
        mode={dashboardMode}
        onModeChange={handleModeChange}
      />

      {/* TAMPILAN BERDASARKAN MODE */}
      {dashboardMode === 'mock' ? (
        <>
          {/* FR-W11, FR-W12: Bar Status Data, Usia Data & Indikator Malam/Awan */}
          <StatusBanner
            status={status}
            currentFrame={bundle?.frame ?? null}
          />

          {/* FR-W8: Kartu Ringkasan (Luas Asap, Hotspot, Penanganan Desa) */}
          {bundle && (
            <SummaryCards
              frame={bundle.frame}
              hotspots={bundle.hotspots}
            />
          )}

          {/* Area Tengah: Peta Utama & Panel Hulu Asap */}
          <div className="relative flex-1 flex flex-col md:flex-row min-h-0 overflow-hidden">
            {/* Peta Interaktif Leaflet */}
            <div className="relative flex-1 h-full w-full">
              {error ? (
                <div className="flex items-center justify-center h-full text-red-400 p-4 text-center">
                  <div>
                    <p className="font-bold">Gagal memuat data:</p>
                    <p className="text-xs text-slate-400 mt-1">{error}</p>
                  </div>
                </div>
              ) : (
                <MapView
                  regionId={regionId}
                  bundle={bundle}
                  layers={layers}
                  selectedHotspotId={selectedHotspotId}
                  onSelectHotspot={(id) => setSelectedHotspotId(id)}
                  hideBasemap={hideMockBasemap}
                />
              )}

              {/* Floating Kontrol Lapisan Peta di pojok kiri atas */}
              <div className="absolute top-3 left-3 z-[1000]">
                <LayerControl
                  layers={layers}
                  onChange={setLayers}
                  isCollapsed={isLayerControlCollapsed}
                  onToggleCollapse={() => setIsLayerControlCollapsed(!isLayerControlCollapsed)}
                  hideBasemap={hideMockBasemap}
                  onToggleBasemap={() => setHideMockBasemap((v) => !v)}
                />
              </div>

              {/* Loading Indicator */}
              {loading && (
                <div className="absolute top-3 right-3 z-[1000] bg-slate-900/90 text-slate-200 text-xs px-2.5 py-1.5 rounded-lg border border-slate-700 shadow flex items-center gap-2">
                  <span className="w-2.5 h-2.5 border-2 border-red-500 border-t-transparent rounded-full animate-spin" />
                  <span>Memuat bingkai...</span>
                </div>
              )}
            </div>

            {/* FR-W6 & FR-W15: Panel Titik Panas Hulu Asap */}
            {bundle && (
              <UpwindPanel
                rankedSources={bundle.ranked_sources}
                hotspots={bundle.hotspots}
                selectedHotspotId={selectedHotspotId}
                onSelectHotspot={(id) => setSelectedHotspotId(id)}
                isOpenMobile={isMobilePanelOpen}
                onToggleMobile={() => setIsMobilePanelOpen(!isMobilePanelOpen)}
              />
            )}
          </div>

          {/* FR-W9: Slider Linimasa Waktu 24 Jam Terakhir */}
          <TimeSlider
            indexItems={indexItems}
            currentIndex={currentIndex}
            onSelectIndex={(idx) => setCurrentIndex(idx)}
          />
        </>
      ) : (
        /* MODE HASIL MODEL TERLATIH (EKSPLORATIF) */
        <div className="flex-1 flex flex-col min-h-0 overflow-y-auto">
          {/* Bar Kontrol Skenario, Adegan (Fold), dan Seed */}
          <ModelControlBar
            modelIndex={modelIndex}
            selectedSkenario={selectedSkenario}
            onSelectSkenario={setSelectedSkenario}
            selectedFold={selectedFold}
            onSelectFold={setSelectedFold}
            selectedSeed={selectedSeed}
            onSelectSeed={setSelectedSeed}
            currentRun={currentModelRun}
          />

          {/* Kartu Metrik IoU(i), IoU(ii), Presisi, Recall, Baseline */}
          <ModelMetricCards
            run={currentModelRun}
            evaluasi={modelBundle?.frame?.evaluasi ?? null}
            areaKm2={modelBundle?.frame?.area_km2 ?? null}
          />

          {/* Area Peta Model (Tinggi tetap responsif pada desktop) */}
          <div className="relative w-full h-[520px] lg:h-[620px] flex-shrink-0 overflow-hidden bg-slate-900 border-b border-slate-800">
            {modelError ? (
              <div className="flex items-center justify-center h-full text-red-400 p-4 text-center">
                <div>
                  <p className="font-bold">Gagal memuat hasil model:</p>
                  <p className="text-xs text-slate-400 mt-1">{modelError}</p>
                </div>
              </div>
            ) : (
              <ModelMapView
                bundle={modelBundle}
                runMeta={currentModelRun}
                layers={modelLayers}
                compareMode={isCompareMode}
                hideBasemap={hideModelBasemap}
              />
            )}

            {/* Kontrol Lapisan Khusus Model */}
            <div className="absolute top-3 left-3 z-[1000]">
              <ModelLayerControl
                layers={modelLayers}
                onChange={handleModelLayersChange}
                isCollapsed={isModelLayerCollapsed}
                onToggleCollapse={() => setIsModelLayerCollapsed(!isModelLayerCollapsed)}
                compareMode={isCompareMode}
                onToggleCompare={handleToggleCompare}
                hideBasemap={hideModelBasemap}
                onToggleBasemap={() => setHideModelBasemap((v) => !v)}
              />
            </div>

            {/* Loading Indicator */}
            {modelLoading && (
              <div className="absolute top-3 right-3 z-[1000] bg-slate-900/90 text-slate-200 text-xs px-2.5 py-1.5 rounded-lg border border-slate-700 shadow flex items-center gap-2">
                <span className="w-2.5 h-2.5 border-2 border-purple-500 border-t-transparent rounded-full animate-spin" />
                <span>Memuat hasil model...</span>
              </div>
            )}
          </div>

          {/* Bagian Galeri Anotasi dan Prediksi Model */}
          <ModelGallery
            selectedFold={selectedFold}
            selectedSkenario={selectedSkenario}
            selectedSeed={selectedSeed}
            predOverlayUrl={currentModelRun ? `/hasil-model/${currentModelRun.overlays?.pred_biner || 'overlays/' + currentModelRun.run_id + '/pred_biner.png'}` : undefined}
            selisihOverlayUrl={currentModelRun ? `/hasil-model/${currentModelRun.overlays?.selisih || 'overlays/' + currentModelRun.run_id + '/selisih.png'}` : undefined}
            iouPred={(currentModelRun as any)?.iou_i ?? currentModelRun?.evaluasi?.iou_i}
          />
        </div>
      )}

      {/* FR-W14: Atribusi kaki halaman */}
      <FooterBar
        status={status}
        onOpenAbout={() => setIsAboutOpen(true)}
        mode={dashboardMode}
      />

      {/* FR-W13, FR-W14: Modal Tentang & Keterbatasan */}
      <AboutModal
        isOpen={isAboutOpen}
        onClose={() => setIsAboutOpen(false)}
      />
    </div>
  );
};
