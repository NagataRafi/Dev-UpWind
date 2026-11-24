import React, { useEffect, useRef } from 'react';
import L from 'leaflet';
import { ModelFrameBundle, ModelLayerVisibility, ModelRunMeta } from '../types';

interface ModelMapViewProps {
  bundle: ModelFrameBundle | null;
  runMeta: ModelRunMeta | null;
  layers: ModelLayerVisibility;
}

export const ModelMapView: React.FC<ModelMapViewProps> = ({
  bundle,
  runMeta,
  layers
}) => {
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapInstanceRef = useRef<L.Map | null>(null);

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

    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; Kontributor OpenStreetMap'
    }).addTo(map);

    L.control.zoom({ position: 'bottomright' }).addTo(map);

    mapInstanceRef.current = map;

    return () => {
      map.remove();
      mapInstanceRef.current = null;
    };
  }, []);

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

  return (
    <div
      ref={mapContainerRef}
      className="h-full w-full bg-slate-900"
      style={{ minHeight: '300px' }}
    />
  );
};
