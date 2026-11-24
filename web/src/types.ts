/**
 * Definisi Tipe Kontrak Data Upwind
 * Sesuai ARSITEKTUR.md Bagian 3 dan docs/KONTRAK_DATA.md
 */

export type RegionId = 'riau' | 'kalteng';

export interface MotionData {
  direction_deg: number | null;
  speed_kmh: number | null;
  quality: 'good' | 'moderate' | 'poor' | 'unavailable';
  status_text: string;
}

export interface SmokeFrame {
  timestamp_utc: string;
  processed_utc: string;
  region_id: RegionId;
  bbox: [number, number, number, number]; // [min_lon, min_lat, max_lon, max_lat]
  mask_overlay: string | null;
  probability_overlay: string | null;
  uncertainty_overlay: string | null;
  area_km2: number | null;
  motion: MotionData | null;
  source_frames: string[];
  daylight: boolean;
  cloud_cover_fraction: number;
  model_version: string;
  code_version: string;
  is_mock: boolean;
}

export interface Hotspot {
  id: string;
  time_utc: string;
  lat: number;
  lon: number;
  source: string;
  confidence: number | string;
  frp: number;
  is_peat: boolean;
  is_mock: boolean;
}

export interface WindSample {
  time_utc: string;
  lat: number;
  lon: number;
  u: number;
  v: number;
  height_m: number;
  source: string;
  is_mock: boolean;
}

export interface RankedSourceFactors {
  distance_to_upwind_edge_km?: number | null;
  angle_difference_deg?: number | null;
  hotspot_confidence?: number | null;
  peat_factor?: number | null;
  [key: string]: any;
}

export interface RankedSource {
  frame_timestamp_utc: string;
  hotspot_id: string;
  rank: number;
  score: number;
  factors: RankedSourceFactors;
  explanation: string;
  method_version: string;
  is_mock: boolean;
}

export interface FrameBundle {
  frame: SmokeFrame;
  hotspots: Hotspot[];
  wind: WindSample[];
  ranked_sources: RankedSource[];
}

export interface FrameIndexItem {
  timestamp_utc: string;
  timestamp_safe: string;
  daylight: boolean;
  cloud_cover_fraction: number;
  area_km2: number;
  has_smoke: boolean;
  motion_quality: string;
  scenario_type: string;
}

export interface SystemStatus {
  last_processed_utc: string;
  latest_frame_utc: string;
  data_age_minutes: number;
  sources_status: {
    himawari: 'ok' | 'delayed' | 'failed';
    hotspot: 'ok' | 'delayed' | 'failed';
    wind: 'ok' | 'delayed' | 'failed';
  };
  night_no_smoke_update: boolean;
  cloud_cover_high: boolean;
  is_mock: boolean;
  note?: string;
}

export interface LayerVisibility {
  smokeMask: boolean;
  smokeMaskOpacity: number;
  smokeProb: boolean;
  smokeProbOpacity: number;
  smokeUnc: boolean;
  smokeUncOpacity: number;
  hotspots: boolean;
  wind: boolean;
  motionArrow: boolean;
}

// ----------------------------------------------------
// Mode Hasil Model Terlatih (Eksploratif)
// ----------------------------------------------------
export interface EvaluasiMetrik {
  iou_i: number;
  iou_ii: number;
  presisi: number;
  recall: number;
  f1: number;
  n_pos_pred: number;
  n_pos_label: number;
  n_interseksi: number;
  n_union: number;
}

export interface ModelEvaluasiData {
  skenario: 'A' | 'B';
  fold: number;
  seed: number;
  adegan_evaluasi: string;
  protokol: string;
  metrik: EvaluasiMetrik;
  baseline: {
    otsu_b01: { iou_i: number; iou_ii: number } | null;
    otsu_b03: { iou_i: number; iou_ii: number } | null;
    konstan_semua_asap: { iou_i: number; iou_ii: number } | null;
    konstan_semua_bukan: { iou_i: number; iou_ii: number } | null;
  };
  catatan: string;
}

export interface ModelFrameBundle {
  frame: SmokeFrame & {
    catatan_area?: string;
    evaluasi?: ModelEvaluasiData;
  };
  hotspots: Hotspot[];
  wind: WindSample[];
  ranked_sources: RankedSource[];
}

export interface ModelRunMeta {
  run_id: string;
  skenario: 'A' | 'B';
  fold: number;
  seed: number;
  adegan: string;
  adegan_label: string;
  waktu_utc: string;
  bundle_file: string;
  evaluasi: EvaluasiMetrik;
  overlays: {
    pred_biner: string;
    probabilitas: string;
    label_konsensus: string;
    selisih: string;
  };
}

export interface ModelIndex {
  judul: string;
  catatan: string;
  disclaimer: string;
  lingkungan: {
    torch_version: string;
    smp_version: string;
  };
  runs: ModelRunMeta[];
}

export interface ModelLayerVisibility {
  predBiner: boolean;
  predBinerOpacity: number;
  probabilitas: boolean;
  probabilitasOpacity: number;
  labelKonsensus: boolean;
  labelKonsensusOpacity: number;
  selisih: boolean;
  selisihOpacity: number;
}
