import React, { useCallback, useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import { ModelFrameBundle, ModelLayerVisibility, ModelRunMeta } from '../types';

interface ModelMapViewProps {
  bundle: ModelFrameBundle | null;
  runMeta: ModelRunMeta | null;
  layers: ModelLayerVisibility;
  compareMode: boolean;
  hideBasemap: boolean;
}

export const ModelMapView: React.FC<ModelMapViewProps> = ({
  bundle,
  runMeta,
  layers,
  compareMode,
  hideBasemap
}) => {
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapInstanceRef = useRef<L.Map | null>(null);
  const tileLayerRef = useRef<L.TileLayer | null>(null);
  const [swipePercent, setSwipePercent] = useState<number>(50);
  const isDraggingRef = useRef<boolean>(false);

  // Layer groups untuk 4 overlay
  const predBinerOverlayRef = useRef<L.ImageOverlay | null>(null);
  const probabilitasOverlayRef = useRef<L.ImageOverlay | null>(null);
  const labelKonsensusOverlayRef = useRef<L.ImageOverlay | null>(null);
  const selisihOverlayRef = useRef<L.ImageOverlay | null>(null);

  // Inisialisasi Peta
  useEffect(() => {
    if (!mapContainerRef.current || mapInstanceRef.current) return;

    // Titik pusat Kalteng
    const initialCenter: [number, number] = [-2.5, 113.0];
    const initialZoom = 7;

    const map = L.map(mapContainerRef.current, {
      center: initialCenter,
      zoom: initialZoom,
      zoomControl: false,
      attributionControl: true
    });

    const tileLayer = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; Kontributor OpenStreetMap'
    });
    tileLayerRef.current = tileLayer;
    if (!hideBasemap) {
      tileLayer.addTo(map);
    }

    L.control.zoom({ position: 'bottomright' }).addTo(map);

    mapInstanceRef.current = map;

    return () => {
      map.remove();
      mapInstanceRef.current = null;
      tileLayerRef.current = null;
    };
  }, []);

  // Toggle peta dasar OpenStreetMap vs latar polos offline
  useEffect(() => {
    const map = mapInstanceRef.current;
    const tileLayer = tileLayerRef.current;
    if (!map || !tileLayer) return;
    if (hideBasemap) {
      if (map.hasLayer(tileLayer)) {
        map.removeLayer(tileLayer);
      }
    } else {
      if (!map.hasLayer(tileLayer)) {
        tileLayer.addTo(map);
      }
    }
  }, [hideBasemap]);

  // Update bounds & overlays saat bundle / runMeta / layers berubah
  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map || !bundle || !runMeta) return;

    // Bounding Box Kalteng: [109.8, -4.8, 116.2, -0.2]
    // Leaflet ImageOverlay LatLngBounds: [[south, west], [north, east]]
    // [[-4.8, 109.8], [-0.2, 116.2]]
    const [minLon, minLat, maxLon, maxLat] = bundle.frame.bbox;
    const bounds = L.latLngBounds([minLat, minLon], [maxLat, maxLon]);

    // PERBAIKAN A: Peta selalu fitBounds ke bbox bingkai tiap kali adegan/bundle berubah
    map.fitBounds(bounds, { padding: [10, 10], maxZoom: 8 });

    // Gunakan pane 'overlayPane' Leaflet dengan z-index teratur
    // 1. Prediksi Biner (url dari bundle.frame.mask_overlay atau runMeta)
    const urlPredBiner = bundle.frame.mask_overlay || `/hasil-model/overlays/${runMeta.run_id}/pred_biner.png`;
    if (layers.predBiner) {
      if (predBinerOverlayRef.current) {
        predBinerOverlayRef.current.setUrl(urlPredBiner);
        predBinerOverlayRef.current.setBounds(bounds);
        predBinerOverlayRef.current.setOpacity(layers.predBinerOpacity);
      } else {
        predBinerOverlayRef.current = L.imageOverlay(urlPredBiner, bounds, {
          opacity: layers.predBinerOpacity,
          interactive: false,
          zIndex: 10
        }).addTo(map);
      }
    } else if (predBinerOverlayRef.current) {
      map.removeLayer(predBinerOverlayRef.current);
      predBinerOverlayRef.current = null;
    }

    // 2. Probabilitas
    const urlProb = bundle.frame.probability_overlay || `/hasil-model/overlays/${runMeta.run_id}/probabilitas.png`;
    if (layers.probabilitas) {
      if (probabilitasOverlayRef.current) {
        probabilitasOverlayRef.current.setUrl(urlProb);
        probabilitasOverlayRef.current.setBounds(bounds);
        probabilitasOverlayRef.current.setOpacity(layers.probabilitasOpacity);
      } else {
        probabilitasOverlayRef.current = L.imageOverlay(urlProb, bounds, {
          opacity: layers.probabilitasOpacity,
          interactive: false,
          zIndex: 8
        }).addTo(map);
      }
    } else if (probabilitasOverlayRef.current) {
      map.removeLayer(probabilitasOverlayRef.current);
      probabilitasOverlayRef.current = null;
    }

    // 3. Label Konsensus
    const urlLabel = (bundle.frame as any).consensus_overlay || `/hasil-model/overlays/${runMeta.run_id}/label_konsensus.png`;
    if (layers.labelKonsensus) {
      if (labelKonsensusOverlayRef.current) {
        labelKonsensusOverlayRef.current.setUrl(urlLabel);
        labelKonsensusOverlayRef.current.setBounds(bounds);
        labelKonsensusOverlayRef.current.setOpacity(layers.labelKonsensusOpacity);
      } else {
        labelKonsensusOverlayRef.current = L.imageOverlay(urlLabel, bounds, {
          opacity: layers.labelKonsensusOpacity,
          interactive: false,
          zIndex: 5
        }).addTo(map);
      }
    } else if (labelKonsensusOverlayRef.current) {
      map.removeLayer(labelKonsensusOverlayRef.current);
      labelKonsensusOverlayRef.current = null;
    }

    // 4. Selisih
    const urlSelisih = bundle.frame.uncertainty_overlay || `/hasil-model/overlays/${runMeta.run_id}/selisih.png`;
    if (layers.selisih) {
      if (selisihOverlayRef.current) {
        selisihOverlayRef.current.setUrl(urlSelisih);
        selisihOverlayRef.current.setBounds(bounds);
        selisihOverlayRef.current.setOpacity(layers.selisihOpacity);
      } else {
        selisihOverlayRef.current = L.imageOverlay(urlSelisih, bounds, {
          opacity: layers.selisihOpacity,
          interactive: false,
          zIndex: 12
        }).addTo(map);
      }
    } else if (selisihOverlayRef.current) {
      map.removeLayer(selisihOverlayRef.current);
      selisihOverlayRef.current = null;
    }
  }, [bundle, runMeta, layers]);

  // Terapkan clip-path pembanding geser (swipe) pada overlay Prediksi (kiri) dan Label Konsensus (kanan)
  const applySwipeClip = useCallback(() => {
    const container = mapContainerRef.current;
    const predEl = predBinerOverlayRef.current?.getElement();
    const labelEl = labelKonsensusOverlayRef.current?.getElement();

    if (!compareMode || !container) {
      if (predEl) predEl.style.clipPath = '';
      if (labelEl) labelEl.style.clipPath = '';
      return;
    }

    const containerRect = container.getBoundingClientRect();
    const splitX = containerRect.left + (swipePercent / 100) * containerRect.width;

    if (predEl) {
      const r = predEl.getBoundingClientRect();
      if (r.width > 0) {
        const pct = Math.max(0, Math.min(100, ((splitX - r.left) / r.width) * 100));
        predEl.style.clipPath = `inset(0 ${100 - pct}% 0 0)`;
      }
    }
    if (labelEl) {
      const r = labelEl.getBoundingClientRect();
      if (r.width > 0) {
        const pct = Math.max(0, Math.min(100, ((splitX - r.left) / r.width) * 100));
        labelEl.style.clipPath = `inset(0 0 0 ${pct}%)`;
      }
    }
  }, [compareMode, swipePercent]);

  useEffect(() => {
    applySwipeClip();
    const map = mapInstanceRef.current;
    if (!map) return;
    map.on('move', applySwipeClip);
    map.on('zoom', applySwipeClip);
    map.on('resize', applySwipeClip);
    return () => {
      map.off('move', applySwipeClip);
      map.off('zoom', applySwipeClip);
      map.off('resize', applySwipeClip);
    };
  }, [applySwipeClip, bundle, runMeta, layers]);

  const updateSwipeFromClientX = useCallback((clientX: number) => {
    const container = mapContainerRef.current;
    if (!container) return;
    const rect = container.getBoundingClientRect();
    if (rect.width <= 0) return;
    const pct = Math.max(0, Math.min(100, ((clientX - rect.left) / rect.width) * 100));
    setSwipePercent(pct);
  }, []);

  useEffect(() => {
    if (!compareMode) return;
    const onPointerMove = (e: PointerEvent) => {
      if (isDraggingRef.current) {
        updateSwipeFromClientX(e.clientX);
      }
    };
    const onPointerUp = () => {
      isDraggingRef.current = false;
    };
    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);
    return () => {
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', onPointerUp);
    };
  }, [compareMode, updateSwipeFromClientX]);

  return (
    <div className="relative h-full w-full bg-slate-900">
      <div
        ref={mapContainerRef}
        className="h-full w-full bg-slate-900"
        style={{ minHeight: '300px', backgroundColor: hideBasemap ? '#0f172a' : undefined }}
      />
      {compareMode && (
        <div
          className="pointer-events-none absolute inset-y-0 z-[500]"
          style={{ left: `${swipePercent}%` }}
        >
          <div className="h-full w-0.5 -translate-x-1/2 bg-white/90 shadow-[0_0_8px_rgba(0,0,0,0.8)]" />
          <button
            type="button"
            aria-label="Geser pembanding prediksi dan label konsensus"
            onPointerDown={(e) => {
              e.stopPropagation();
              isDraggingRef.current = true;
              updateSwipeFromClientX(e.clientX);
            }}
            className="pointer-events-auto absolute top-1/2 -translate-x-1/2 -translate-y-1/2 flex items-center justify-center w-8 h-8 rounded-full bg-slate-900/95 border-2 border-white text-white shadow-lg cursor-ew-resize text-xs font-bold"
          >
            ⇄
          </button>
          <div className="absolute bottom-3 right-2 bg-red-900/90 text-red-100 text-[10px] font-semibold px-2 py-0.5 rounded border border-red-400/50 whitespace-nowrap">
            Prediksi
          </div>
          <div className="absolute bottom-3 left-2 bg-emerald-900/90 text-emerald-100 text-[10px] font-semibold px-2 py-0.5 rounded border border-emerald-400/50 whitespace-nowrap">
            Label Konsensus
          </div>
        </div>
      )}
    </div>
  );
};
