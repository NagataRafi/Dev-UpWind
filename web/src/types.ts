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
  iou_i?: number;
  iou_ii?: number;
  presisi?: number;
  recall?: number;
  f1?: number;
  tp?: number;
  fp?: number;
  fn?: number;
  tn?: number;
  n_pos_pred?: number;
  n_pos_label?: number;
  n_interseksi?: number;
  n_union?: number;
}

export interface ModelBaselineItem {
  iou_i?: number | null;
  iou_ii?: number | null;
  ambang?: number | null;
}

export interface ModelBaselineSet {
  otsu_b01?: ModelBaselineItem | null;
  otsu_b03?: ModelBaselineItem | null;
  konstan_semua_asap?: ModelBaselineItem | null;
  konstan_semua_bukan?: ModelBaselineItem | null;
}

export interface ModelEvaluasiData {
  skenario?: string;
  fold?: number;
  seed?: number;
  adegan_evaluasi?: string;
  protokol?: string;
  sumber_evaluasi?: string;
  sumber_manifest_pilot?: string;
  sumber_pembanding?: string;
  metrik?: EvaluasiMetrik;
  baseline?: ModelBaselineSet;
  iou_i?: number;
  iou_ii?: number;
  presisi?: number;
  recall?: number;
  f1?: number;
  pembanding_otsu_b01?: ModelBaselineItem | null;
  pembanding_otsu_b03?: ModelBaselineItem | null;
  prediktor_konstan_semua_1?: ModelBaselineItem | null;
  prediktor_konstan_semua_0?: ModelBaselineItem | null;
  catatan?: string;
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
  scenario?: string;
  skenario?: 'A' | 'B';
  fold: number;
  seed: number;
  scene_id?: string;
  adegan?: string;
  adegan_label?: string;
  waktu_utc?: string;
  timestamp_utc?: string;
  area_km2?: number;
  iou_i?: number;
  iou_ii?: number;
  bundle_file: string;
  evaluasi?: EvaluasiMetrik;
  baseline?: ModelBaselineSet;
  overlays?: {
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

// ----------------------------------------------------
// Mode Studi Kasus Hulu Asap Eksperimental (?mode=hulu)
// ----------------------------------------------------
export type DashboardMode = 'mock' | 'model' | 'hulu';

export interface HuluSceneMetadata {
  scene_id: string;
  region_id: RegionId;
  bbox: [number, number, number, number];
  waktu_citra_utc: string;
  status: string;
  sentroid_asap: { lat: number; lon: number } | null;
  tepi_hulu: { lat: number; lon: number } | null;
  wind_speed_kmh: number;
  wind_direction_from_deg: number;
  arah_gerak_asap_deg: number;
  d_maks_km: number;
  smoke_pixels: number;
  smoke_area_km2: number;
  total_hotspot_masukan: number;
  hotspot_dalam_jendela_12j: number;
  jumlah_lolos: number;
  ringkasan_penolakan?: Record<string, number>;
  parameter_terkunci: {
    delta_theta_deg: number;
    durasi_transport_jam: number;
    skala_jarak_km: number;
    jendela_waktu_jam: number;
    method_version: string;
  };
  sumber: {
    citra: string;
    hotspot: string;
    angin: string;
    topeng?: string;
  };
  label: string;
  waktu_scene_utc?: string | null;
  waktu_proses_utc?: string;
  latensi_citra_menit?: number | null;
  fraksi_area_asap?: number;
  peringatan_kualitas?: string;
  catatan_kelengkapan?: string[];
  status_komponen?: Record<string, string>;
}

export type HuluSourceMode = 'g2' | 'terkini';

export interface HuluSceneData {
  scene_id: string;
  metadata: HuluSceneMetadata;
  wind: WindSample[];
  hotspots: Hotspot[];
  ranked_sources: RankedSource[];
}

export interface HuluDataset {
  label: string;
  is_mock: boolean;
  metadata_global?: {
    maks_kandidat_ditampilkan_per_adegan?: number;
    catatan?: string;
    [key: string]: any;
  };
  scenes: HuluSceneData[];
}

// ----------------------------------------------------
// Lapisan Indeks Kerawanan Api (Eksperimental, skema kerawanan_v1)
// ----------------------------------------------------
export type KerawananClass = 'rendah' | 'sedang' | 'tinggi';

export interface KerawananKomponenMentah {
  hujan_14h_mm: number | null;
  cdd_hari: number | null;
  soil_moisture_0_7cm_m3m3: number | null;
  suhu_maks_c: number | null;
  hotspot_30h_3x3: number | null;
}

export interface KerawananKomponenNorm {
  defisit_hujan: number | null;
  cdd: number | null;
  kekeringan_tanah: number | null;
  suhu_maks: number | null;
  riwayat_hotspot: number | null;
}

export interface KerawananCell {
  cell_id: string;
  lat: number;
  lon: number;
  status: 'ok' | 'tidak_ada_data';
  komponen_mentah: KerawananKomponenMentah;
  komponen_norm: KerawananKomponenNorm | null;
  indeks: number | null;
  kelas: KerawananClass | null;
  di_luar_rentang_kalibrasi: string[];
}

export interface KerawananHorizon {
  horizon_hari: number;
  tanggal_target_utc: string;
  sel: KerawananCell[];
}

export interface KerawananDataset {
  schema_version: string;
  config_version: string;
  config_sha256: string;
  label: string;
  is_probability: boolean;
  is_official_warning: boolean;
  is_mock: boolean;
  region_id: RegionId;
  label_wilayah: string;
  bbox: [number, number, number, number];
  grid: {
    resolusi_deg: number;
    n_lat: number;
    n_lon: number;
  };
  waktu_terbit_utc: string;
  waktu_ambil_data_utc: string;
  sumber: {
    cuaca_masa_lalu?: string;
    cuaca_prakiraan?: string;
    hotspot?: string;
    [key: string]: string | undefined;
  };
  model_operasional?: string;
  status_kalibrasi_operasional?: string;
  ringkasan_di_luar_rentang_kalibrasi?: {
    per_komponen_sel_hari?: Record<string, number>;
    total_sel_horizon_terjepit?: number;
  };
  catatan_kelas?: string;
  catatan_resolusi_sumber?: string;
  catatan_data_hilang?: string;
  ambang_kelas: {
    sedang_min: number;
    tinggi_min: number;
  };
  ambang_data_usang_jam: number;
  status: string;
  catatan_kelengkapan: string[];
  horizons: KerawananHorizon[];
}
