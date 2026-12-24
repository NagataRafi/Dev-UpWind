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
  ModelLayerVisibility,
  DashboardMode,
  HuluDataset,
  HuluSceneData,
  HuluSourceMode,
  KerawananDataset
} from './types';
import {
  fetchSystemStatus,
  fetchFrameIndex,
  fetchFrameBundle,
  fetchModelIndex,
  fetchModelBundle,
  fetchHuluDataset,
  fetchHuluTerkiniDatasetForRegion,
  fetchKerawananDatasetForRegion,
  cekKetidakcocokanWilayahTerkini,
  probeModeAvailability,
  ModeAvailabilityFlags,
  resolveInitialRoute,
  formatToWIB
} from './api';
import { Collapsible } from './components/Collapsible';
import { Info } from 'lucide-react';
import { Header } from './components/Header';
import { StatusBanner } from './components/StatusBanner';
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
import { KerawananLayerControl } from './components/KerawananLayerControl';

export const App: React.FC = () => {
  // Mode dasbor dan ketersediaan berkas indeks tiap mode
  const [dashboardMode, setDashboardMode] = useState<DashboardMode>('hulu');
  const [initialRouteChecked, setInitialRouteChecked] = useState<boolean>(false);
  const [modeAvailability, setModeAvailability] = useState<ModeAvailabilityFlags>({
    terkini: true,
    huluG2: true,
    model: true,
    mock: true
  });

  // Pemeriksaan ringan startup + resolusi rute awal: Terkini -> Hulu G2 -> Model -> Mock
  useEffect(() => {
    let active = true;
    const urlParams = new URLSearchParams(window.location.search);
    const paramWilayah = urlParams.get('wilayah');
    const requestedWilayah: RegionId | undefined =
      paramWilayah === 'kalteng' || paramWilayah === 'riau' ? paramWilayah : undefined;

    probeModeAvailability(requestedWilayah).then((avail) => {
      if (!active) return;
      setModeAvailability({
        terkini: avail.terkini,
        huluG2: avail.huluG2,
        model: avail.model,
        mock: avail.mock
      });
      return resolveInitialRoute(window.location.search, {
        probeTerkini: async () => avail.preloadedTerkini,
        availability: avail
      }).then((res) => {
        if (!active) return;
        setDashboardMode(res.mode);
        setHuluSource(res.huluSource);
        if (requestedWilayah) {
          setTerkiniRegionId(requestedWilayah);
        } else if (res.preloadedTerkini?.scenes?.[0]?.metadata?.region_id) {
          const reg = res.preloadedTerkini.scenes[0].metadata.region_id;
          if (reg === 'riau' || reg === 'kalteng') {
            setTerkiniRegionId(reg);
          }
        }
        if (res.preloadedTerkini) {
          setHuluDataset(res.preloadedTerkini);
          if (res.preloadedTerkini.scenes.length > 0) {
            setSelectedHuluSceneId(res.preloadedTerkini.scenes[0].scene_id);
          }
          const url = new URL(window.location.href);
          url.searchParams.set('mode', 'hulu');
          url.searchParams.set('sumber', 'terkini');
          window.history.replaceState({}, '', url.toString());
        }
        setInitialRouteChecked(true);
      });
    });
    return () => {
      active = false;
    };
  }, []);

  const handleModeChange = (mode: DashboardMode) => {
    setDashboardMode(mode);
    const url = new URL(window.location.href);
    if (mode === 'mock') {
      url.searchParams.set('mode', 'mock');
      url.searchParams.delete('sumber');
    } else if (mode === 'hulu') {
      url.searchParams.set('mode', 'hulu');
      if (huluSource === 'terkini') {
        url.searchParams.set('sumber', 'terkini');
      } else {
        url.searchParams.delete('sumber');
      }
    } else {
      url.searchParams.delete('mode'); // mode model adalah default
      url.searchParams.delete('sumber');
    }
    window.history.replaceState({}, '', url.toString());
  };

  const handleHuluSourceChange = (src: HuluSourceMode) => {
    setDashboardMode('hulu');
    setHuluSource(src);
    setHuluDataset(null);
    setHuluError(null);
    setSelectedHuluHotspotId(null);
    const url = new URL(window.location.href);
    url.searchParams.set('mode', 'hulu');
    if (src === 'terkini') {
      url.searchParams.set('sumber', 'terkini');
    } else {
      url.searchParams.delete('sumber');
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
  const [isModelLayerCollapsed, setIsModelLayerCollapsed] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.innerWidth < 1280 : true
  );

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

  // State untuk Mode Studi Kasus Hulu Asap (?mode=hulu)
  const [huluSource, setHuluSource] = useState<HuluSourceMode>('g2');
  const [terkiniRegionId, setTerkiniRegionId] = useState<RegionId>('riau');
  const [terkiniFromFallback, setTerkiniFromFallback] = useState<boolean>(false);
  const [huluDataset, setHuluDataset] = useState<HuluDataset | null>(null);
  const [selectedHuluSceneId, setSelectedHuluSceneId] = useState<string>('kalteng_2019-09-24');
  const [huluLoading, setHuluLoading] = useState<boolean>(false);
  const [huluError, setHuluError] = useState<string | null>(null);
  const [selectedHuluHotspotId, setSelectedHuluHotspotId] = useState<string | null>(null);
  const [isHuluMobilePanelOpen, setIsHuluMobilePanelOpen] = useState<boolean>(false);
  const [hideHuluBasemap, setHideHuluBasemap] = useState<boolean>(false);
  const [isHuluInfoCardOpen, setIsHuluInfoCardOpen] = useState<boolean>(false);

  // State untuk Lapisan Indeks Kerawanan Api (eksperimental; DEFAULT MATI)
  const [kerawananDataset, setKerawananDataset] = useState<KerawananDataset | null>(null);
  const [kerawananLoading, setKerawananLoading] = useState<boolean>(false);
  const [kerawananError, setKerawananError] = useState<string | null>(null);
  const [kerawananEnabled, setKerawananEnabled] = useState<boolean>(false);
  const [kerawananHorizon, setKerawananHorizon] = useState<number>(0);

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

  // 1. Muat Status Sistem Global (Hanya untuk Mode Mock — jangan campur ke mode model/terkini)
  useEffect(() => {
    if (!initialRouteChecked || dashboardMode !== 'mock') return;
    fetchSystemStatus()
      .then(setStatus)
      .catch((err) => console.warn('Peringatan status sistem:', err));
  }, [initialRouteChecked, dashboardMode]);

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
    if (!initialRouteChecked || dashboardMode !== 'model') return;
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
  }, [initialRouteChecked, dashboardMode, modelIndex]);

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

  const handleTerkiniRegionChange = (reg: RegionId) => {
    setTerkiniRegionId(reg);
    setHuluDataset(null);
    setHuluError(null);
    setSelectedHuluHotspotId(null);
    const url = new URL(window.location.href);
    url.searchParams.set('mode', 'hulu');
    url.searchParams.set('sumber', 'terkini');
    url.searchParams.set('wilayah', reg);
    window.history.replaceState({}, '', url.toString());
  };

  // 6. Muat Dataset Studi Kasus / Terkini Hulu Asap saat Masuk Mode Hulu
  useEffect(() => {
    if (!initialRouteChecked || dashboardMode !== 'hulu') return;
    if (
      huluSource === 'terkini' &&
      huluDataset?.metadata_global?.sumber_mode === 'terkini' &&
      huluDataset.scenes?.[0]?.metadata?.region_id === terkiniRegionId
    ) {
      return;
    }
    setHuluLoading(true);
    setHuluError(null);
    if (huluSource === 'terkini') {
      fetchHuluTerkiniDatasetForRegion(terkiniRegionId)
        .then(({ dataset, fromFallback }) => {
          setHuluDataset(dataset);
          setTerkiniFromFallback(fromFallback);
          if (dataset.scenes.length > 0) {
            setSelectedHuluSceneId(dataset.scenes[0].scene_id);
          }
          setHuluLoading(false);
        })
        .catch((err) => {
          setHuluDataset(null);
          setTerkiniFromFallback(false);
          setHuluError(err.message);
          setHuluLoading(false);
        });
      return;
    }
    setTerkiniFromFallback(false);
    fetchHuluDataset()
      .then((data) => {
        setHuluDataset(data);
        if (data.scenes.length > 0) {
          setSelectedHuluSceneId(data.scenes[0].scene_id);
        }
        setHuluLoading(false);
      })
      .catch((err) => {
        setHuluDataset(null);
        setHuluError(err.message);
        setHuluLoading(false);
      });
  }, [initialRouteChecked, dashboardMode, huluSource, terkiniRegionId]);

  // 6b. Muat Lapisan Indeks Kerawanan Api hanya di mode Hulu Terkini (lapisan tetap default mati)
  useEffect(() => {
    if (!initialRouteChecked || dashboardMode !== 'hulu' || huluSource !== 'terkini') {
      return;
    }
    let active = true;
    setKerawananDataset(null);
    setKerawananLoading(true);
    setKerawananError(null);
    fetchKerawananDatasetForRegion(terkiniRegionId)
      .then((data) => {
        if (!active) return;
        setKerawananDataset(data);
        setKerawananLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setKerawananDataset(null);
        setKerawananEnabled(false);
        setKerawananError(err.message);
        setKerawananLoading(false);
      });
    return () => {
      active = false;
    };
  }, [initialRouteChecked, dashboardMode, huluSource, terkiniRegionId]);

  const terkiniRegionMismatch = React.useMemo(() => {
    if (huluSource !== 'terkini' || !huluDataset) return null;
    if (!terkiniFromFallback && huluDataset.scenes?.[0]?.metadata?.region_id === terkiniRegionId) {
      return null;
    }
    return cekKetidakcocokanWilayahTerkini(huluDataset, terkiniRegionId);
  }, [huluSource, huluDataset, terkiniRegionId, terkiniFromFallback]);

  const currentHuluScene: HuluSceneData | null = React.useMemo(() => {
    if (!huluDataset || huluDataset.scenes.length === 0) return null;
    return (
      huluDataset.scenes.find((s) => s.scene_id === selectedHuluSceneId) ??
      huluDataset.scenes[0]
    );
  }, [huluDataset, selectedHuluSceneId]);

  const currentHuluMapBundle: FrameBundle | null = React.useMemo(() => {
    if (!currentHuluScene) return null;
    const m = currentHuluScene.metadata;
    return {
      frame: {
        timestamp_utc: m.waktu_citra_utc,
        processed_utc: m.waktu_citra_utc,
        region_id: m.region_id,
        bbox: m.bbox,
        mask_overlay: null,
        probability_overlay: null,
        uncertainty_overlay: null,
        area_km2: m.smoke_area_km2,
        motion: {
          direction_deg: m.arah_gerak_asap_deg,
          speed_kmh: m.wind_speed_kmh,
          quality: 'moderate',
          status_text: `Arah gerak asap ${m.arah_gerak_asap_deg}° dari angin Open-Meteo`
        },
        source_frames: [m.sumber.citra],
        daylight: true,
        cloud_cover_fraction: 0,
        model_version: m.parameter_terkunci.method_version,
        code_version: 'g2-v3',
        is_mock: false
      },
      hotspots: currentHuluScene.hotspots,
      wind: currentHuluScene.wind,
      ranked_sources: currentHuluScene.ranked_sources
    };
  }, [currentHuluScene]);

  return (
    <div className="flex flex-col h-screen w-screen overflow-hidden bg-slate-950 font-sans">
      {/* Header Utama dengan Toggle Mode */}
      <Header
        regionId={regionId}
        onRegionChange={(reg) => setRegionId(reg)}
        status={dashboardMode === 'mock' ? status : null}
        onOpenAbout={() => setIsAboutOpen(true)}
        mode={dashboardMode}
        onModeChange={handleModeChange}
        huluSource={huluSource}
        onSelectTerkini={() => handleHuluSourceChange('terkini')}
        onSelectHuluG2={() => handleHuluSourceChange('g2')}
        terkiniRegionId={terkiniRegionId}
        onTerkiniRegionChange={handleTerkiniRegionChange}
        modeAvailability={modeAvailability}
        huluRegionLabel={
          currentHuluScene
            ? `Terkini: ${currentHuluScene.metadata.region_id.toUpperCase()}`
            : undefined
        }
      />

      {/* TAMPILAN BERDASARKAN MODE */}
      {dashboardMode === 'mock' ? (
        <>
          {/* FR-W11, FR-W12: Bar Status Data Ringkas + SummaryCards di dalam Rincian */}
          <StatusBanner
            status={status}
            currentFrame={bundle?.frame ?? null}
            mockHotspots={bundle?.hotspots ?? []}
          />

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
      ) : dashboardMode === 'hulu' ? (
        /* MODE STUDI KASUS HULU ASAP EKSPERIMENTAL (?mode=hulu) */
        <>
          <StatusBanner
            status={null}
            currentFrame={null}
            mode="hulu"
            huluScene={currentHuluScene}
            huluSource={huluSource}
            terkiniRegionMismatch={terkiniRegionMismatch}
            huluScenes={huluDataset?.scenes ?? []}
            selectedHuluSceneId={selectedHuluSceneId}
            onSelectHuluScene={(id) => {
              setSelectedHuluSceneId(id);
              setSelectedHuluHotspotId(null);
            }}
          />

          {/* Bilah Kontrol Sumber & Peta Dasar Ringkas */}
          <div className="bg-slate-900 border-b border-slate-800 px-2.5 sm:px-3 py-1 flex flex-wrap items-center justify-between gap-1.5 text-[11px] sm:text-xs text-slate-200 flex-shrink-0">
            <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
              <div className="flex bg-slate-800 rounded-lg p-0.5 border border-slate-700">
                <button
                  type="button"
                  disabled={!modeAvailability.huluG2}
                  title={!modeAvailability.huluG2 ? 'Data tidak tersedia pada instalasi ini' : undefined}
                  onClick={() => modeAvailability.huluG2 && handleHuluSourceChange('g2')}
                  className={`px-2 py-0.5 sm:px-2.5 sm:py-1 rounded-md font-medium transition ${
                    !modeAvailability.huluG2
                      ? 'text-slate-500 opacity-50 cursor-not-allowed'
                      : huluSource === 'g2'
                      ? 'bg-sky-700 text-white'
                      : 'text-slate-300 hover:text-white hover:bg-slate-700'
                  }`}
                >
                  <span className="sm:hidden">G2 v3</span>
                  <span className="hidden sm:inline">Studi Kasus G2 v3</span>
                </button>
                <button
                  type="button"
                  disabled={!modeAvailability.terkini}
                  title={!modeAvailability.terkini ? 'Data tidak tersedia pada instalasi ini' : undefined}
                  onClick={() => modeAvailability.terkini && handleHuluSourceChange('terkini')}
                  className={`px-2 py-0.5 sm:px-2.5 sm:py-1 rounded-md font-medium transition ${
                    !modeAvailability.terkini
                      ? 'text-slate-500 opacity-50 cursor-not-allowed'
                      : huluSource === 'terkini'
                      ? 'bg-amber-700 text-white'
                      : 'text-slate-300 hover:text-white hover:bg-slate-700'
                  }`}
                >
                  <span className="sm:hidden">Terkini</span>
                  <span className="hidden sm:inline">Terkini (Eksperimental)</span>
                </button>
              </div>
              {currentHuluScene && (
                <span className="hidden sm:inline text-[11px] text-slate-400 font-mono">
                  {currentHuluScene.scene_id}
                </span>
              )}
            </div>

            <button
              type="button"
              onClick={() => setHideHuluBasemap((v) => !v)}
              className="text-[11px] px-2 py-0.5 sm:px-2.5 sm:py-1 rounded-md bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300"
            >
              {hideHuluBasemap ? 'Tampilkan peta dasar' : 'Tanpa peta dasar'}
            </button>
          </div>

          <div className="relative flex-1 flex flex-col md:flex-row min-h-0 overflow-hidden">
            <div className="relative flex-1 h-full w-full">
              {huluError ? (
                <div className="flex items-center justify-center h-full text-slate-200 p-6 text-center">
                  <div className="max-w-md bg-slate-900/95 border border-amber-500/40 rounded-lg p-5 space-y-2">
                    <p className="font-bold text-amber-300">
                      {huluSource === 'terkini' ? 'Data terkini belum dihasilkan' : 'Gagal memuat data hulu asap'}
                    </p>
                    <p className="text-xs text-slate-300">
                      {huluError}
                      {huluSource === 'terkini' && (
                        <span className="block mt-1 text-slate-400">
                          Jalankan `python -m pipeline.jalankan_terkini --wilayah kalteng` bila ingin menghasilkan JSON lokal.
                        </span>
                      )}
                    </p>
                  </div>
                </div>
              ) : (
                <MapView
                  regionId={currentHuluScene?.metadata.region_id ?? 'kalteng'}
                  bundle={currentHuluMapBundle}
                  layers={{
                    smokeMask: false,
                    smokeMaskOpacity: 0,
                    smokeProb: false,
                    smokeProbOpacity: 0,
                    smokeUnc: false,
                    smokeUncOpacity: 0,
                    hotspots: true,
                    wind: true,
                    motionArrow: true
                  }}
                  selectedHotspotId={selectedHuluHotspotId}
                  onSelectHotspot={(id) => setSelectedHuluHotspotId(id)}
                  hideBasemap={hideHuluBasemap}
                  kerawananDataset={huluSource === 'terkini' ? kerawananDataset : null}
                  kerawananEnabled={huluSource === 'terkini' ? kerawananEnabled : false}
                  kerawananHorizon={kerawananHorizon}
                />
              )}

              {currentHuluScene && (
                <div className="absolute top-3 left-3 z-[1000] flex flex-col items-start gap-1.5">
                  <button
                    type="button"
                    aria-expanded={isHuluInfoCardOpen}
                    aria-label="Info adegan dan titik acuan"
                    onClick={() => setIsHuluInfoCardOpen((v) => !v)}
                    className="w-7 h-7 rounded-full bg-slate-900/90 hover:bg-slate-800 border border-slate-600 text-orange-300 font-bold text-xs shadow-lg flex items-center justify-center focus:outline-none focus:ring-2 focus:ring-sky-400"
                    title="Tampilkan info koordinat adegan"
                  >
                    <Info className="w-3.5 h-3.5" aria-hidden="true" />
                  </button>
                  {isHuluInfoCardOpen && (
                    <div className="max-w-xs bg-slate-900/95 border border-slate-700 rounded-lg p-2.5 text-[11px] text-slate-200 shadow-lg space-y-1">
                      <div className="font-bold text-orange-300">
                        {currentHuluScene.metadata.scene_id} ({formatToWIB(currentHuluScene.metadata.waktu_citra_utc)})
                      </div>
                      <div>
                        Sentroid:{' '}
                        {currentHuluScene.metadata.sentroid_asap
                          ? `${currentHuluScene.metadata.sentroid_asap.lat}, ${currentHuluScene.metadata.sentroid_asap.lon}`
                          : '—'}
                      </div>
                      <div>
                        Tepi Hulu:{' '}
                        {currentHuluScene.metadata.tepi_hulu
                          ? `${currentHuluScene.metadata.tepi_hulu.lat}, ${currentHuluScene.metadata.tepi_hulu.lon}`
                          : '—'}
                      </div>
                      <div className="text-slate-400 text-[10px] pt-1 border-t border-slate-800">
                        {huluSource === 'terkini'
                          ? 'Menampilkan maksimal 30 kandidat teratas (hasil eksperimental satu-kali Otsu B01 + NRT, bukan jaminan penyebab).'
                          : `Menampilkan maksimal ${huluDataset?.metadata_global?.maks_kandidat_ditampilkan_per_adegan ?? 30} kandidat teratas (data statis G2 v3, tanpa kebenaran dasar sumber).`}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {huluSource === 'terkini' && !huluError && (
                <div className="absolute top-3 left-12 z-[1000]">
                  <KerawananLayerControl
                    dataset={kerawananDataset}
                    loading={kerawananLoading}
                    error={kerawananError}
                    enabled={kerawananEnabled}
                    onToggleEnabled={setKerawananEnabled}
                    horizon={kerawananHorizon}
                    onChangeHorizon={setKerawananHorizon}
                  />
                </div>
              )}

              {huluLoading && (
                <div className="absolute top-3 right-3 z-[1000] bg-slate-900/90 text-slate-200 text-xs px-2.5 py-1.5 rounded-lg border border-slate-700 shadow flex items-center gap-2">
                  <span className="w-2.5 h-2.5 border-2 border-orange-500 border-t-transparent rounded-full animate-spin" />
                  <span>Memuat studi kasus hulu...</span>
                </div>
              )}
            </div>

            {currentHuluScene && (
              <UpwindPanel
                rankedSources={currentHuluScene.ranked_sources}
                hotspots={currentHuluScene.hotspots}
                selectedHotspotId={selectedHuluHotspotId}
                onSelectHotspot={(id) => setSelectedHuluHotspotId(id)}
                isOpenMobile={isHuluMobilePanelOpen}
                onToggleMobile={() => setIsHuluMobilePanelOpen(!isHuluMobilePanelOpen)}
                scoreLabel="Skor eksperimental:"
                emptyMessage={huluSource === 'terkini' ? 'Tidak ada kandidat sumber' : undefined}
              />
            )}
          </div>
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

          {/* Baris Ringkas Metrik Model + Rincian Collapsible (tertutup bawaan) */}
          {(() => {
            const ev = modelBundle?.frame?.evaluasi ?? null;
            const iouI = ev?.metrik?.iou_i ?? ev?.iou_i ?? currentModelRun?.evaluasi?.iou_i ?? (currentModelRun as any)?.iou_i ?? null;
            const iouIi = ev?.metrik?.iou_ii ?? ev?.iou_ii ?? currentModelRun?.evaluasi?.iou_ii ?? (currentModelRun as any)?.iou_ii ?? null;
            return (
              <div className="bg-slate-900/95 border-b border-slate-800 px-3 py-1 flex-shrink-0 text-xs text-slate-200">
                <Collapsible
                  storageKey="upwind_rincian_model"
                  defaultOpen={false}
                  buttonLabel="Rincian"
                  contentClassName="mt-1.5"
                  summary={
                    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px]">
                      <span className="font-mono text-purple-300 font-semibold">
                        {currentModelRun?.run_id ?? 'Indeks model'}
                      </span>
                      <span>
                        IoU (i):{' '}
                        <strong className="font-mono text-emerald-300">
                          {typeof iouI === 'number' ? iouI.toFixed(4) : 'tidak tersedia'}
                        </strong>
                      </span>
                      <span>
                        IoU (ii):{' '}
                        <strong className="font-mono text-sky-300">
                          {typeof iouIi === 'number' ? iouIi.toFixed(4) : 'tidak tersedia'}
                        </strong>
                      </span>
                    </div>
                  }
                >
                  <ModelMetricCards
                    run={currentModelRun}
                    evaluasi={modelBundle?.frame?.evaluasi ?? null}
                    areaKm2={modelBundle?.frame?.area_km2 ?? null}
                  />
                </Collapsible>
              </div>
            );
          })()}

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
        status={dashboardMode === 'mock' ? status : null}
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
