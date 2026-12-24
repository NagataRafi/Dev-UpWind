import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import assert from 'node:assert/strict';

import { UpwindPanel } from '../src/components/UpwindPanel';
import { StatusBanner, cekSebaranTopengHulu, hitungJarakGeodesikKm } from '../src/components/StatusBanner';
import { FooterBar } from '../src/components/FooterBar';
import { Header } from '../src/components/Header';
import { Collapsible } from '../src/components/Collapsible';
import { ModelMetricCards } from '../src/components/ModelMetricCards';
import {
  KerawananLayerControl,
  buildKerawananPopupHtml
} from '../src/components/KerawananLayerControl';
import {
  hitungBalikTeksPanahDeg,
  formatKepercayaanHotspot,
  formatPenjelasanDeg
} from '../src/utils/formatters';
import {
  resolveInitialRoute,
  fetchHuluTerkiniDatasetForRegion,
  fetchKerawananDatasetForRegion,
  isKerawananDataStale,
  isValidKerawananDataset,
  cekKetidakcocokanWilayahTerkini,
  fetchJsonFriendly,
  probeTerkiniDataset,
  FRIENDLY_DATA_UNAVAILABLE_PREFIX
} from '../src/api';
import type {
  HuluSceneData,
  HuluDataset,
  Hotspot,
  RankedSource,
  KerawananDataset,
  KerawananCell
} from '../src/types';

const sampleHotspot: Hotspot = {
  id: 'hp_kalteng_2019-09-24_04580',
  time_utc: '2019-09-23T17:25:00Z',
  lat: -2.4,
  lon: 115.38,
  source: 'VIIRS_SNPP_SP (N)',
  confidence: 'n',
  frp: 7.26,
  is_peat: false,
  is_mock: false
};

const sampleRanked: RankedSource = {
  frame_timestamp_utc: '2019-09-24T03:00:00Z',
  hotspot_id: 'hp_kalteng_2019-09-24_04580',
  rank: 1,
  score: 0.690915,
  factors: {
    distance_to_upwind_edge_km: 2.11,
    angle_difference_deg: 39.8,
    bearing_deg: 35.2,
    frp: 7.26,
    hotspot_confidence: 0.7,
    peat_factor: 1.0
  },
  explanation: 'Kandidat eksperimental pada 2.1 km di hulu (bearing 35 deg, deviasi 39.8 deg terhadap angin dari 75 deg).',
  method_version: 'smoke_to_source_v0.1_eksperimental',
  is_mock: false
};

const sampleHuluScene: HuluSceneData = {
  scene_id: 'kalteng_2019-09-24',
  metadata: {
    scene_id: 'kalteng_2019-09-24',
    region_id: 'kalteng',
    bbox: [109.8, -4.8, 116.2, -0.2],
    waktu_citra_utc: '2019-09-24T03:00:00Z',
    status: 'ok',
    sentroid_asap: { lat: -2.06107, lon: 114.13627 },
    tepi_hulu: { lat: -2.415, lon: 115.375 },
    wind_speed_kmh: 10.0,
    wind_direction_from_deg: 75.0,
    arah_gerak_asap_deg: 255.0,
    d_maks_km: 120.0,
    smoke_pixels: 8428,
    smoke_area_km2: 10366.44,
    total_hotspot_masukan: 12516,
    hotspot_dalam_jendela_12j: 3402,
    jumlah_lolos: 22,
    parameter_terkunci: {
      delta_theta_deg: 45.0,
      durasi_transport_jam: 12.0,
      skala_jarak_km: 20.0,
      jendela_waktu_jam: 12.0,
      method_version: 'smoke_to_source_v0.1_eksperimental'
    },
    sumber: {
      citra: 'Himawari-8/9 (JMA/NOAA AWS Open Data)',
      hotspot: 'NASA FIRMS VIIRS_SNPP_SP',
      angin: 'Open-Meteo Archive (CC BY 4.0)'
    },
    label: 'eksperimental'
  },
  wind: [],
  hotspots: [sampleHotspot],
  ranked_sources: [sampleRanked]
};

// 1. UpwindPanel daftar kosong
const htmlKosong = renderToStaticMarkup(
  <UpwindPanel
    rankedSources={[]}
    hotspots={[]}
    selectedHotspotId={null}
    onSelectHotspot={() => {}}
    isOpenMobile={false}
    onToggleMobile={() => {}}
    scoreLabel="Skor eksperimental:"
  />
);
assert.ok(htmlKosong.includes('0 Kandidat'));
assert.ok(htmlKosong.includes('Tidak ada titik panas aktif di sektor hulu'));

// 2. UpwindPanel daftar terisi + perbaikan kecil 4(b) & 4(d)
const htmlTerisi = renderToStaticMarkup(
  <UpwindPanel
    rankedSources={[sampleRanked]}
    hotspots={[sampleHotspot]}
    selectedHotspotId={sampleHotspot.id}
    onSelectHotspot={() => {}}
    isOpenMobile={true}
    onToggleMobile={() => {}}
    scoreLabel="Skor eksperimental:"
  />
);
assert.ok(htmlTerisi.includes('1 Kandidat'));
assert.ok(htmlTerisi.includes('Skor eksperimental:'));
assert.ok(htmlTerisi.includes('0.691'));
assert.ok(htmlTerisi.includes('2.11 km'));
assert.ok(htmlTerisi.includes('7.26 MW'));
// 4(b): Kepercayaan 'n' -> '—' dengan penjelasan tidak dihitung dalam skor
assert.ok(!htmlTerisi.includes('Kepercayaan: <strong class="text-slate-200">n<'));
assert.ok(htmlTerisi.includes('tidak dihitung dalam skor'));
// 4(d): "deg" -> "°"
assert.ok(!htmlTerisi.includes('35 deg'));
assert.ok(htmlTerisi.includes('35°'));
assert.ok(htmlTerisi.includes('39.8°'));
assert.equal(formatPenjelasanDeg('bearing 35 deg, 10 deg'), 'bearing 35°, 10°');

// 4(a): Rotasi teks panah angin agar tidak terbalik
assert.equal(hitungBalikTeksPanahDeg(0), 0);
assert.equal(hitungBalikTeksPanahDeg(45), 0);
assert.equal(hitungBalikTeksPanahDeg(175), 180);
assert.equal(hitungBalikTeksPanahDeg(220), 180);
assert.equal(hitungBalikTeksPanahDeg(255), 180);
assert.equal(hitungBalikTeksPanahDeg(315), 0);
assert.equal(formatKepercayaanHotspot('n').tampil, '—');

// 3. StatusBanner mode hulu: (i) keadaan awal tertutup, chip tetap ada, pemisah ribuan 12.516
const htmlBannerClosed = renderToStaticMarkup(
  <StatusBanner status={null} currentFrame={null} mode="hulu" huluScene={sampleHuluScene} />
);
assert.ok(htmlBannerClosed.includes('aria-expanded="false"'));
assert.ok(htmlBannerClosed.includes('Rincian'));
assert.ok(htmlBannerClosed.includes('Kalteng'));
assert.ok(htmlBannerClosed.includes('12.516'));
assert.ok(!htmlBannerClosed.includes('>12516<'));
assert.ok(htmlBannerClosed.includes('Topeng belum tervalidasi'));
assert.ok(htmlBannerClosed.includes('Topeng tersebar'));
// Saat tertutup, kalimat lengkap peringatan & strip sumber tidak dirender
assert.ok(!htmlBannerClosed.includes('Open-Meteo Archive'));
assert.ok(!htmlBannerClosed.includes('titik acuan hulu tidak mewakili satu gumpalan asap'));

// 4. Header mode hulu & tab nonaktif jika data tidak tersedia
const htmlHeaderDisabled = renderToStaticMarkup(
  <Header
    regionId="kalteng"
    onRegionChange={() => {}}
    status={null}
    onOpenAbout={() => {}}
    mode="hulu"
    onModeChange={() => {}}
    modeAvailability={{ terkini: false, huluG2: true, model: false, mock: false }}
  />
);
assert.ok(htmlHeaderDisabled.includes('Hulu Asap (eksperimental)'));
assert.ok(htmlHeaderDisabled.includes('EKSPERIMENTAL, BUKAN OPERASIONAL, BUKAN ATRIBUSI KAUSAL'));
assert.ok(htmlHeaderDisabled.includes('disabled=""'));
assert.ok(htmlHeaderDisabled.includes('title="Data tidak tersedia pada instalasi ini"'));

// 5. FooterBar (iv): satu baris ringkas memuat nama semua sumber & tombol Atribusi lengkap tertutup bawaan
const htmlFooter = renderToStaticMarkup(
  <FooterBar status={null} onOpenAbout={() => {}} mode="hulu" />
);
assert.ok(htmlFooter.includes('Sumber: Himawari JMA/NOAA · NASA FIRMS · Open-Meteo (CC BY 4.0) · SmokeViz (CC BY 4.0)'));
assert.ok(htmlFooter.includes('Atribusi lengkap'));
assert.ok(htmlFooter.includes('aria-expanded="false"'));
assert.ok(!htmlFooter.includes('ESDIS'));

// Simulasikan localStorage terbuka untuk menguji isi FooterBar saat "Atribusi lengkap" dibuka
const origWindow = (globalThis as any).window;
(globalThis as any).window = {
  localStorage: {
    getItem: (k: string) => (k === 'upwind_footer_atribusi' ? 'true' : null),
    setItem: () => {}
  }
};
const htmlFooterOpen = renderToStaticMarkup(
  <FooterBar status={null} onOpenAbout={() => {}} mode="hulu" />
);
assert.ok(htmlFooterOpen.includes('aria-expanded="true"'));
assert.ok(htmlFooterOpen.includes('NASA LANCE FIRMS'));
assert.ok(htmlFooterOpen.includes('ESDIS'));
assert.ok(htmlFooterOpen.includes('Weather data by Open-Meteo.com'));

// 6. StatusBanner mode terkini terbuka (ii) & data usang tertutup (iii)
const sampleTerkiniScene: HuluSceneData = {
  ...sampleHuluScene,
  scene_id: 'riau_terkini_2026-12-16T03-10Z',
  metadata: {
    ...sampleHuluScene.metadata,
    scene_id: 'riau_terkini_2026-12-16T03-10Z',
    region_id: 'riau',
    waktu_citra_utc: '2026-12-16T03:10:00Z',
    waktu_scene_utc: '2026-12-16T03:10:00Z',
    waktu_proses_utc: '2026-12-16T03:30:30Z',
    status: 'data tidak lengkap',
    status_komponen: {
      himawari: 'ok',
      otsu_b01: 'ok',
      firms: 'tanpa_kunci',
      open_meteo: 'ok'
    },
    latensi_citra_menit: 20.5,
    fraksi_area_asap: 0.2814,
    total_hotspot_masukan: 0,
    hotspot_dalam_jendela_12j: 0,
    jumlah_lolos: 0,
    peringatan_kualitas:
      'topeng tidak tervalidasi; pada adegan berawan tanpa asap metode ini menandai 26–30% area',
    catatan_kelengkapan: ['FIRMS_MAP_KEY tidak tersedia di environment; hotspot dikosongkan.'],
    sumber: {
      citra: 'Himawari-9 AWS Open Data (2026-12-16T03:10:00Z)',
      hotspot: 'NASA FIRMS VIIRS NOAA-20 + NOAA-21 NRT (tanpa_kunci)',
      angin: 'Open-Meteo Forecast (/v1/forecast, CC BY 4.0) (ok)'
    }
  },
  hotspots: [],
  ranked_sources: []
};

// (iii) Tertutup & data usang > 24 jam -> chip merah "Data usang" tetap terlihat
(globalThis as any).window = {
  localStorage: { getItem: () => null, setItem: () => {} }
};
const usangNowMs = Date.parse('2026-12-17T06:10:00Z');
const htmlBannerTerkiniUsangClosed = renderToStaticMarkup(
  <StatusBanner
    status={null}
    currentFrame={null}
    mode="hulu"
    huluScene={sampleTerkiniScene}
    huluSource="terkini"
    nowUtcMs={usangNowMs}
  />
);
assert.ok(htmlBannerTerkiniUsangClosed.includes('aria-expanded="false"'));
assert.ok(htmlBannerTerkiniUsangClosed.includes('Data usang'));
assert.ok(htmlBannerTerkiniUsangClosed.includes('Topeng belum tervalidasi'));
assert.ok(htmlBannerTerkiniUsangClosed.includes('Topeng tersebar'));

// (ii) Simulasi membuka Rincian di localStorage -> kalimat lengkap muncul & tidak ada pengulangan Otsu
(globalThis as any).window = {
  localStorage: {
    getItem: (k: string) => (k === 'upwind_rincian_hulu_terkini' ? 'true' : null),
    setItem: () => {}
  }
};
const segarNowMs = Date.parse('2026-12-16T03:30:30Z');
const htmlBannerTerkiniOpen = renderToStaticMarkup(
  <StatusBanner
    status={null}
    currentFrame={null}
    mode="hulu"
    huluScene={sampleTerkiniScene}
    huluSource="terkini"
    nowUtcMs={segarNowMs}
  />
);
assert.ok(htmlBannerTerkiniOpen.includes('aria-expanded="true"'));
assert.ok(htmlBannerTerkiniOpen.includes('2026-12-16T03:10:00Z'));
assert.ok(htmlBannerTerkiniOpen.includes('16/12/2026 10:10 WIB'));
assert.ok(htmlBannerTerkiniOpen.includes('20.5 menit'));
assert.ok(htmlBannerTerkiniOpen.includes('fraksi 28.14%'));
assert.ok(
  htmlBannerTerkiniOpen.includes(
    'Peringatan topeng Otsu:</strong> kemungkinan besar awan; topeng belum tervalidasi. Pada adegan berawan tanpa asap metode ini menandai 26–30% area.'
  )
);
assert.ok(!htmlBannerTerkiniOpen.includes('topeng tidak tervalidasi'));
assert.ok(htmlBannerTerkiniOpen.includes('Hotspot masuk (24 jam):'));
assert.ok(!htmlBannerTerkiniOpen.includes('Hotspot masukan:'));
assert.ok(
  htmlBannerTerkiniOpen.includes('Lolos: 0 dari 0 hotspot dalam jendela ±12 j dari scene')
);
assert.ok(
  htmlBannerTerkiniOpen.includes(
    'Topeng tersebar: jarak sentroid–tepi hulu 143 km melebihi jangkauan asap d_maks 120 km; titik acuan hulu tidak mewakili satu gumpalan asap. Hasil peringkat tidak bermakna.'
  )
);
assert.ok(htmlBannerTerkiniOpen.includes('Himawari:'));
assert.ok(htmlBannerTerkiniOpen.includes('FIRMS:'));
assert.ok(htmlBannerTerkiniOpen.includes('Open-Meteo:'));

// Uji kasus sebaran (i) jarak < d_maks dan (iii) null tanpa error saat Rincian terbuka
const sceneDekat: HuluSceneData = {
  ...sampleHuluScene,
  metadata: {
    ...sampleHuluScene.metadata,
    sentroid_asap: { lat: -2.0, lon: 114.0 },
    tepi_hulu: { lat: -2.0, lon: 114.2 },
    d_maks_km: 120.0
  }
};
assert.ok(hitungJarakGeodesikKm(-2.0, 114.0, -2.0, 114.2) < 120);
assert.equal(cekSebaranTopengHulu(sceneDekat.metadata), null);

const sceneTanpaKoord: HuluSceneData = {
  ...sampleHuluScene,
  metadata: { ...sampleHuluScene.metadata, sentroid_asap: null, tepi_hulu: null }
};
assert.equal(cekSebaranTopengHulu(sceneTanpaKoord.metadata), null);
(globalThis as any).window = {
  localStorage: { getItem: () => 'true', setItem: () => {} }
};
const htmlBannerDekatOpen = renderToStaticMarkup(
  <StatusBanner status={null} currentFrame={null} mode="hulu" huluScene={sceneDekat} />
);
assert.ok(!htmlBannerDekatOpen.includes('Topeng tersebar:'));
const htmlBannerNullOpen = renderToStaticMarkup(
  <StatusBanner status={null} currentFrame={null} mode="hulu" huluScene={sceneTanpaKoord} />
);
assert.ok(!htmlBannerNullOpen.includes('Topeng tersebar:'));

// (v) Tanpa localStorage / getItem melempar error tidak gagal
(globalThis as any).window = {
  get localStorage() {
    throw new Error('Storage disabled');
  }
};
const htmlNoStorage = renderToStaticMarkup(
  <Collapsible storageKey="uji_tanpa_ls" summary={<span>Ringkas</span>}>
    <span>Isi Detail</span>
  </Collapsible>
);
assert.ok(htmlNoStorage.includes('Ringkas'));
assert.ok(htmlNoStorage.includes('aria-expanded="false"'));
assert.ok(!htmlNoStorage.includes('Isi Detail'));
(globalThis as any).window = origWindow;

// (d) Hotspot nol pada panel hulu terkini -> "Tidak ada kandidat sumber"
const htmlTerkiniNol = renderToStaticMarkup(
  <UpwindPanel
    rankedSources={[]}
    hotspots={[]}
    selectedHotspotId={null}
    onSelectHotspot={() => {}}
    isOpenMobile={true}
    onToggleMobile={() => {}}
    scoreLabel="Skor eksperimental:"
    emptyMessage="Tidak ada kandidat sumber"
  />
);
assert.ok(htmlTerkiniNol.includes('0 Kandidat'));
assert.ok(htmlTerkiniNol.includes('Tidak ada kandidat sumber'));

// Pemeriksaan ModelMetricCards tidak crash
const htmlModelCards = renderToStaticMarkup(
  <ModelMetricCards run={null} evaluasi={null} areaKm2={null} />
);
assert.ok(htmlModelCards.includes('IoU (i)'));

const sampleTerkiniDataset: HuluDataset = {
  label: 'EKSPERIMENTAL, bukan operasional, bukan atribusi kausal',
  is_mock: false,
  metadata_global: { sumber_mode: 'terkini' },
  scenes: [sampleTerkiniScene]
};

(async () => {
  // Uji 2: fetchJsonFriendly saat HTML atau 404 -> pesan ramah dengan nama berkas
  const origErr = console.error;
  console.error = () => {};
  try {
    await assert.rejects(
      () =>
        fetchJsonFriendly('/hasil-model/index.json', (async () =>
          new Response('<!doctype html><html></html>', {
            status: 200,
            headers: { 'content-type': 'text/html' }
          })) as any),
      (err: Error) =>
        err.message.includes(FRIENDLY_DATA_UNAVAILABLE_PREFIX) &&
        err.message.includes('/hasil-model/index.json') &&
        !err.message.includes('Unexpected token')
    );

    await assert.rejects(
      () =>
        fetchJsonFriendly('/data/status.json', (async () =>
          new Response('Not found', { status: 404, statusText: 'Not Found' })) as any),
      (err: Error) =>
        err.message.includes(FRIENDLY_DATA_UNAVAILABLE_PREFIX) &&
        err.message.includes('/data/status.json')
    );
  } finally {
    console.error = origErr;
  }

  // Uji 3: resolveInitialRoute urutan prioritas: Terkini -> Hulu G2 -> Model -> Mock
  const routeTerkini = await resolveInitialRoute('', async () => sampleTerkiniDataset);
  assert.equal(routeTerkini.mode, 'hulu');
  assert.equal(routeTerkini.huluSource, 'terkini');

  const routeFallbackG2 = await resolveInitialRoute('', {
    probeTerkini: async () => null,
    availability: { terkini: false, huluG2: true, model: true, mock: true }
  });
  assert.equal(routeFallbackG2.mode, 'hulu');
  assert.equal(routeFallbackG2.huluSource, 'g2');

  const routeFallbackModel = await resolveInitialRoute('', {
    probeTerkini: async () => null,
    availability: { terkini: false, huluG2: false, model: true, mock: true }
  });
  assert.equal(routeFallbackModel.mode, 'model');

  const routeFallbackMock = await resolveInitialRoute('', {
    probeTerkini: async () => null,
    availability: { terkini: false, huluG2: false, model: false, mock: true }
  });
  assert.equal(routeFallbackMock.mode, 'mock');

  // Regresi "/": saat /hulu/terkini.json HTML fallback, tetapi /hulu/terkini_riau.json valid -> buka Terkini
  const probed = await probeTerkiniDataset(undefined, async (p) =>
    p === '/hulu/terkini_riau.json' ? sampleTerkiniDataset : null
  );
  assert.ok(probed !== null);
  assert.equal(probed?.scenes[0].metadata.region_id, 'riau');

  // Uji per-wilayah & mismatch
  const kaltengScene: HuluSceneData = {
    ...sampleTerkiniScene,
    scene_id: 'kalteng_terkini_2026-12-16T07-10Z',
    metadata: { ...sampleTerkiniScene.metadata, region_id: 'kalteng' }
  };
  const kaltengDataset: HuluDataset = {
    ...sampleTerkiniDataset,
    scenes: [kaltengScene]
  };
  const resPerWilayah = await fetchHuluTerkiniDatasetForRegion('kalteng', async (path) => {
    if (path === '/hulu/terkini_kalteng.json') return kaltengDataset;
    if (path === '/hulu/terkini.json') return sampleTerkiniDataset;
    return null;
  });
  assert.equal(resPerWilayah.fromFallback, false);
  assert.equal(resPerWilayah.fetchedPath, '/hulu/terkini_kalteng.json');
  assert.equal(cekKetidakcocokanWilayahTerkini(resPerWilayah.dataset, 'kalteng'), null);

  // 7. Indeks Kerawanan Api (eksperimental): panel tertutup & default mati, legenda, horizon, chip usang, popup, error ramah
  const sampleOkCell: KerawananCell = {
    cell_id: 'r05_c08',
    lat: -2.0,
    lon: 113.5,
    status: 'ok',
    komponen_mentah: {
      hujan_14h_mm: 42.5,
      cdd_hari: 4,
      soil_moisture_0_7cm_m3m3: 0.2145,
      suhu_maks_c: 33.42,
      hotspot_30h_3x3: 12
    },
    komponen_norm: {
      defisit_hujan: 0.875,
      cdd: 0.571,
      kekeringan_tanah: 0.643,
      suhu_maks: 0.861,
      riwayat_hotspot: 0.371
    },
    indeks: 0.6642,
    kelas: 'tinggi',
    di_luar_rentang_kalibrasi: ['soil_moisture_0_7cm_m3m3']
  };
  const sampleNoDataCell: KerawananCell = {
    cell_id: 'r00_c01',
    lat: -1.0,
    lon: 100.25,
    status: 'tidak_ada_data',
    komponen_mentah: {
      hujan_14h_mm: 310.2,
      cdd_hari: 0,
      soil_moisture_0_7cm_m3m3: null,
      suhu_maks_c: 29.1,
      hotspot_30h_3x3: 0
    },
    komponen_norm: {
      defisit_hujan: 0.0,
      cdd: 0.0,
      kekeringan_tanah: null,
      suhu_maks: 0.367,
      riwayat_hotspot: 0.0
    },
    indeks: null,
    kelas: null,
    di_luar_rentang_kalibrasi: []
  };
  const sampleKerawanan: KerawananDataset = {
    schema_version: 'kerawanan_v1',
    config_version: '1.0.0',
    config_sha256: 'ef9d624002a58c7f529846102cab8e472710ea7ea47ac74e204207d826878d44',
    label: 'EKSPERIMENTAL',
    is_probability: false,
    is_official_warning: false,
    is_mock: false,
    region_id: 'kalteng',
    label_wilayah: 'Kotak wilayah Kalimantan Tengah',
    bbox: [109.875, -4.125, 115.125, 0.375],
    grid: { resolusi_deg: 0.25, n_lat: 18, n_lon: 21 },
    waktu_terbit_utc: '2026-12-24T00:00:00Z',
    waktu_ambil_data_utc: '2026-12-24T01:57:17Z',
    sumber: {
      cuaca_masa_lalu: 'Open-Meteo Forecast past_days=14 (model=ecmwf_ifs, CC BY 4.0)',
      cuaca_prakiraan: 'Open-Meteo Forecast forecast_days=4 (model=ecmwf_ifs, CC BY 4.0)',
      hotspot: 'NASA FIRMS VIIRS_NOAA20_NRT (confidence: nominal,high)'
    },
    model_operasional: 'ecmwf_ifs',
    status_kalibrasi_operasional: 'pemetaan_kuantil_2022_sementara',
    ringkasan_di_luar_rentang_kalibrasi: {
      per_komponen_sel_hari: { soil_moisture_0_7cm_m3m3: 24 },
      total_sel_horizon_terjepit: 24
    },
    ambang_kelas: { sedang_min: 0.352676, tinggi_min: 0.440945 },
    ambang_data_usang_jam: 36,
    status: 'ok',
    catatan_kelengkapan: [],
    horizons: [
      { horizon_hari: 0, tanggal_target_utc: '2026-12-24', sel: [sampleOkCell] },
      { horizon_hari: 1, tanggal_target_utc: '2026-12-25', sel: [sampleOkCell] },
      { horizon_hari: 2, tanggal_target_utc: '2026-12-26', sel: [sampleOkCell, sampleNoDataCell] },
      { horizon_hari: 3, tanggal_target_utc: '2026-12-27', sel: [sampleOkCell] }
    ]
  };

  assert.equal(isValidKerawananDataset(sampleKerawanan), true);
  assert.equal(isValidKerawananDataset({ schema_version: 'salah' }), false);

  // Chip data usang memakai ambang_data_usang_jam (36 jam)
  const freshMs = Date.parse('2026-12-24T12:00:00Z');
  const staleMs = Date.parse('2026-12-25T16:00:00Z'); // ~38 jam > 36 jam
  assert.equal(isKerawananDataStale(sampleKerawanan, freshMs).stale, false);
  assert.equal(isKerawananDataStale(sampleKerawanan, staleMs).stale, true);

  // (a) Tertutup bawaan & default mati + chip Data usang tetap tampak saat tertutup
  const htmlKerClosedStale = renderToStaticMarkup(
    <KerawananLayerControl
      dataset={sampleKerawanan}
      loading={false}
      error={null}
      enabled={false}
      onToggleEnabled={() => {}}
      horizon={0}
      onChangeHorizon={() => {}}
      nowUtcMs={staleMs}
    />
  );
  assert.ok(htmlKerClosedStale.includes('Indeks Kerawanan (eksperimental)'));
  assert.ok(htmlKerClosedStale.includes('aria-expanded="false"'));
  assert.ok(htmlKerClosedStale.includes('Data usang'));
  assert.ok(!htmlKerClosedStale.includes('Aktif ·'));

  // (b) Terbuka: toggle mati (unchecked), horizon Hari ini/+1/+2/+3, legenda tidak ada data berpola arsir, disclaimer
  const htmlKerOpen = renderToStaticMarkup(
    <KerawananLayerControl
      dataset={sampleKerawanan}
      loading={false}
      error={null}
      enabled={false}
      onToggleEnabled={() => {}}
      horizon={2}
      onChangeHorizon={() => {}}
      nowUtcMs={freshMs}
      controlledOpen={true}
    />
  );
  assert.ok(htmlKerOpen.includes('type="checkbox"'));
  assert.ok(!htmlKerOpen.includes('checked=""'));
  assert.ok(htmlKerOpen.includes('Hari ini'));
  assert.ok(htmlKerOpen.includes('>+1<'));
  assert.ok(htmlKerOpen.includes('>+2<'));
  assert.ok(htmlKerOpen.includes('>+3<'));
  assert.ok(htmlKerOpen.includes('kerawanan-no-data-swatch'));
  assert.ok(htmlKerOpen.includes('Tidak ada data'));
  assert.ok(htmlKerOpen.includes('24 sel-horizon terjepit'));
  assert.ok(htmlKerOpen.includes('BUKAN probabilitas kebakaran dan BUKAN peringatan resmi'));
  assert.ok(htmlKerOpen.includes('BMKG dan SiPongi+'));
  assert.ok(htmlKerOpen.includes('kurang andal pada musim basah (Nov–Mei)'));
  assert.ok(htmlKerOpen.includes('kalibrasi cuaca operasional lebih lemah di kotak Riau'));

  // (c) Nonaktif bila data tidak ada / error
  const htmlKerDisabled = renderToStaticMarkup(
    <KerawananLayerControl
      dataset={null}
      loading={false}
      error="Data untuk tampilan ini tidak tersedia pada instalasi ini (/hulu/kerawanan_kalteng.json)"
      enabled={false}
      onToggleEnabled={() => {}}
      horizon={0}
      onChangeHorizon={() => {}}
      controlledOpen={true}
    />
  );
  assert.ok(htmlKerDisabled.includes('disabled=""'));
  assert.ok(htmlKerDisabled.includes('Nonaktif'));
  assert.ok(htmlKerDisabled.includes('/hulu/kerawanan_kalteng.json'));

  // (d) Popup sel valid & sel tidak ada data
  const popupOk = buildKerawananPopupHtml(sampleOkCell, sampleKerawanan, sampleKerawanan.horizons[2]);
  assert.ok(popupOk.includes('Indeks Kerawanan (eksperimental)'));
  assert.ok(popupOk.includes('r05_c08'));
  assert.ok(popupOk.includes('0.6642'));
  assert.ok(popupOk.includes('Tinggi'));
  assert.ok(popupOk.includes('42.5 mm'));
  assert.ok(popupOk.includes('0.875'));
  assert.ok(popupOk.includes('0.2145 m³/m³'));
  assert.ok(popupOk.includes('0.643'));
  assert.ok(popupOk.includes('33.42 °C'));
  assert.ok(popupOk.includes('12 titik'));
  assert.ok(popupOk.includes('Di luar rentang kalibrasi 2022'));
  assert.ok(popupOk.includes('24/12/2026 08:57 WIB'));
  assert.ok(popupOk.includes('kurang andal pada musim basah (Nov–Mei)'));
  assert.ok(popupOk.includes('kalibrasi cuaca operasional lebih lemah di kotak Riau'));
  assert.ok(popupOk.includes('BUKAN probabilitas kebakaran dan BUKAN peringatan resmi (rujuk BMKG dan SiPongi+).'));

  const popupNoData = buildKerawananPopupHtml(
    sampleNoDataCell,
    sampleKerawanan,
    sampleKerawanan.horizons[2]
  );
  assert.ok(popupNoData.includes('Tidak ada data (bukan nol)'));
  assert.ok(popupNoData.includes('tidak ada data'));
  assert.ok(!popupNoData.includes('0.0000'));

  // (e) fetchKerawananDatasetForRegion menolak HTML fallback secara ramah
  const origErr2 = console.error;
  console.error = () => {};
  try {
    await assert.rejects(
      () =>
        fetchKerawananDatasetForRegion('riau', (async () =>
          new Response('<!doctype html><html></html>', {
            status: 200,
            headers: { 'content-type': 'text/html' }
          })) as any),
      (err: Error) =>
        err.message.includes(FRIENDLY_DATA_UNAVAILABLE_PREFIX) &&
        err.message.includes('/hulu/kerawanan_riau.json') &&
        !err.message.includes('Unexpected token')
    );
  } finally {
    console.error = origErr2;
  }

  // (f) FooterBar terbuka tetap memuat Open-Meteo & NASA FIRMS & menyebut Indeks Kerawanan
  assert.ok(htmlFooterOpen.includes('Indeks Kerawanan Api (eksperimental)'));

  console.log(
    'WEB_HULU_RENDER_TESTS_PASSED: 30 assertions groups (Collapsible + chips + error + routing + formatters + kerawanan) OK'
  );
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
