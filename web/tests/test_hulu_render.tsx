import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import assert from 'node:assert/strict';

import { UpwindPanel } from '../src/components/UpwindPanel';
import { StatusBanner, cekSebaranTopengHulu, hitungJarakGeodesikKm } from '../src/components/StatusBanner';
import { FooterBar } from '../src/components/FooterBar';
import { Header } from '../src/components/Header';
import {
  resolveInitialRoute,
  fetchHuluTerkiniDatasetForRegion,
  cekKetidakcocokanWilayahTerkini
} from '../src/api';
import type { HuluSceneData, HuluDataset, Hotspot, RankedSource } from '../src/types';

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
  explanation: 'Kandidat eksperimental pada 2.1 km di hulu.',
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

// 2. UpwindPanel daftar terisi (hulu)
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

// 3. StatusBanner mode hulu + label eksperimental wajib
const htmlBanner = renderToStaticMarkup(
  <StatusBanner
    status={null}
    currentFrame={null}
    mode="hulu"
    huluScene={sampleHuluScene}
  />
);
assert.ok(htmlBanner.includes('EKSPERIMENTAL, bukan operasional, bukan atribusi kausal'));
assert.ok(htmlBanner.includes('75°'));
assert.ok(htmlBanner.includes('10 km/h'));
assert.ok(htmlBanner.includes('NASA FIRMS'));
assert.ok(htmlBanner.includes('Open-Meteo Archive'));

// 4. Header mode hulu & mock banner tetap terpisah
const htmlHeaderHulu = renderToStaticMarkup(
  <Header
    regionId="kalteng"
    onRegionChange={() => {}}
    status={null}
    onOpenAbout={() => {}}
    mode="hulu"
    onModeChange={() => {}}
  />
);
assert.ok(htmlHeaderHulu.includes('Hulu Asap (eksperimental)'));
assert.ok(htmlHeaderHulu.includes('EKSPERIMENTAL, BUKAN OPERASIONAL, BUKAN ATRIBUSI KAUSAL'));

// 5. FooterBar atribusi keempat sumber
const htmlFooter = renderToStaticMarkup(
  <FooterBar status={null} onOpenAbout={() => {}} mode="hulu" />
);
assert.ok(htmlFooter.includes('Himawari-8/9 JMA/NOAA'));
assert.ok(htmlFooter.includes('NASA LANCE FIRMS'));
assert.ok(htmlFooter.includes('Weather data by Open-Meteo.com'));
assert.ok(htmlFooter.includes('SmokeViz (CC BY 4.0)'));
assert.ok(htmlFooter.includes('DOI: belum diverifikasi'));

// 6. StatusBanner & Header & UpwindPanel untuk kasus terkini (a) segar, (b) usang > 24j, (c) fraksi > 10%, (d) hotspot nol, (e) rute awal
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

const segarNowMs = Date.parse('2026-12-16T03:30:30Z'); // 20.5 menit setelah scene -> segar
const htmlBannerTerkiniSegar = renderToStaticMarkup(
  <StatusBanner
    status={null}
    currentFrame={null}
    mode="hulu"
    huluScene={sampleTerkiniScene}
    huluSource="terkini"
    nowUtcMs={segarNowMs}
  />
);
assert.ok(htmlBannerTerkiniSegar.includes('2026-12-16T03:10:00Z'));
assert.ok(htmlBannerTerkiniSegar.includes('16/12/2026 10:10 WIB'));
assert.ok(htmlBannerTerkiniSegar.includes('20.5 menit'));
assert.ok(!htmlBannerTerkiniSegar.includes('data usang'));
// (c) fraksi > 10% dan satu kalimat Otsu bersih tanpa pengulangan
assert.ok(htmlBannerTerkiniSegar.includes('fraksi 28.14%'));
assert.ok(
  htmlBannerTerkiniSegar.includes(
    'Peringatan topeng Otsu:</strong> kemungkinan besar awan; topeng belum tervalidasi. Pada adegan berawan tanpa asap metode ini menandai 26–30% area.'
  )
);
assert.ok(!htmlBannerTerkiniSegar.includes('topeng tidak tervalidasi'));
// komponen & label jelas hotspot masuk (24 jam) & lolos +-12 j
assert.ok(htmlBannerTerkiniSegar.includes('Hotspot masuk (24 jam):'));
assert.ok(!htmlBannerTerkiniSegar.includes('Hotspot masukan:'));
assert.ok(
  htmlBannerTerkiniSegar.includes('Lolos: 0 dari 0 hotspot dalam jendela ±12 j dari scene')
);
assert.ok(htmlBannerTerkiniSegar.includes('Himawari:'));
assert.ok(htmlBannerTerkiniSegar.includes('FIRMS:'));
assert.ok(htmlBannerTerkiniSegar.includes('Open-Meteo:'));
assert.ok(htmlBannerTerkiniSegar.includes('Data tidak lengkap (data tidak lengkap)'));
// Panel mobile Rincian tertutup secara bawaan dan peringatan tidak ikut dilipat
assert.ok(htmlBannerTerkiniSegar.includes('<details '));
assert.ok(!htmlBannerTerkiniSegar.includes('<details open'));
assert.ok(htmlBannerTerkiniSegar.includes('Rincian: RIAU'));
const detailsIdx = htmlBannerTerkiniSegar.indexOf('<details ');
const expIdx = htmlBannerTerkiniSegar.indexOf('EKSPERIMENTAL, bukan operasional');
assert.ok(expIdx >= 0 && expIdx < detailsIdx);

// Peringatan sebaran topeng: (i) jarak < d_maks -> tanpa peringatan; (ii) jarak > d_maks -> peringatan; (iii) null -> tanpa peringatan/error
const sceneDekat: HuluSceneData = {
  ...sampleHuluScene,
  metadata: {
    ...sampleHuluScene.metadata,
    sentroid_asap: { lat: -2.0, lon: 114.0 },
    tepi_hulu: { lat: -2.0, lon: 114.2 }, // ~22 km < d_maks 120 km
    d_maks_km: 120.0
  }
};
assert.ok(hitungJarakGeodesikKm(-2.0, 114.0, -2.0, 114.2) < 120);
assert.equal(cekSebaranTopengHulu(sceneDekat.metadata), null);
const htmlBannerDekat = renderToStaticMarkup(
  <StatusBanner status={null} currentFrame={null} mode="hulu" huluScene={sceneDekat} />
);
assert.ok(!htmlBannerDekat.includes('Topeng tersebar:'));

// (ii) sampleHuluScene: sentroid (-2.06107, 114.13627) ke tepi_hulu (-2.415, 115.375) ~143 km > d_maks 120 km
const spreadInfo = cekSebaranTopengHulu(sampleHuluScene.metadata);
assert.ok(spreadInfo !== null && Math.round(spreadInfo.jarakKm) === 143);
assert.ok(
  htmlBanner.includes(
    'Topeng tersebar: jarak sentroid–tepi hulu 143 km melebihi jangkauan asap d_maks 120 km; titik acuan hulu tidak mewakili satu gumpalan asap. Hasil peringkat tidak bermakna.'
  )
);

// (iii) JSON tanpa sentroid atau tepi hulu -> tanpa peringatan dan tanpa error
const sceneTanpaKoordinat: HuluSceneData = {
  ...sampleHuluScene,
  metadata: {
    ...sampleHuluScene.metadata,
    sentroid_asap: null,
    tepi_hulu: null
  }
};
assert.equal(cekSebaranTopengHulu(sceneTanpaKoordinat.metadata), null);
const htmlBannerTanpaKoord = renderToStaticMarkup(
  <StatusBanner status={null} currentFrame={null} mode="hulu" huluScene={sceneTanpaKoordinat} />
);
assert.ok(!htmlBannerTanpaKoord.includes('Topeng tersebar:'));

// (b) Usang > 24 jam -> peringatan merah "data usang"
const usangNowMs = Date.parse('2026-12-17T06:10:00Z'); // 27 jam setelah scene
const htmlBannerTerkiniUsang = renderToStaticMarkup(
  <StatusBanner
    status={null}
    currentFrame={null}
    mode="hulu"
    huluScene={sampleTerkiniScene}
    huluSource="terkini"
    nowUtcMs={usangNowMs}
  />
);
assert.ok(htmlBannerTerkiniUsang.includes('data usang'));

// Header dengan tab baru "Hulu Asap Terkini (eksperimental)" & tidak menyebut mock data nyata
const htmlHeaderTerkini = renderToStaticMarkup(
  <Header
    regionId="riau"
    onRegionChange={() => {}}
    status={null}
    onOpenAbout={() => {}}
    mode="hulu"
    huluSource="terkini"
    onModeChange={() => {}}
    onSelectTerkini={() => {}}
    onSelectHuluG2={() => {}}
  />
);
assert.ok(htmlHeaderTerkini.includes('Hulu Asap Terkini (eksperimental)'));
assert.ok(htmlHeaderTerkini.includes('Rancangan Operasional (data contoh)'));
assert.ok(!htmlHeaderTerkini.includes('DATA CONTOH'));
assert.ok(htmlHeaderTerkini.includes('>Riau<'));
assert.ok(htmlHeaderTerkini.includes('>Kalteng<'));

// Peringatan ketidakcocokan wilayah saat cadangan terkini.json berisi wilayah lain
const mismatchObj = cekKetidakcocokanWilayahTerkini(
  {
    label: 'EKSPERIMENTAL, bukan operasional, bukan atribusi kausal',
    is_mock: false,
    scenes: [sampleTerkiniScene] // region_id: 'riau'
  },
  'kalteng'
);
assert.deepEqual(mismatchObj, { diminta: 'kalteng', tersedia: 'riau' });
const htmlBannerMismatch = renderToStaticMarkup(
  <StatusBanner
    status={null}
    currentFrame={null}
    mode="hulu"
    huluScene={sampleTerkiniScene}
    huluSource="terkini"
    nowUtcMs={segarNowMs}
    terkiniRegionMismatch={mismatchObj}
  />
);
assert.ok(htmlBannerMismatch.includes('Peringatan wilayah: diminta'));
assert.ok(htmlBannerMismatch.includes('kalteng'));
assert.ok(htmlBannerMismatch.includes('riau'));

// (d) Hotspot nol pada panel hulu terkini -> "Tidak ada kandidat sumber" tanpa grafik kosong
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

// (a) & (e) Resolusi rute awal tanpa parameter ?mode=
const sampleTerkiniDataset: HuluDataset = {
  label: 'EKSPERIMENTAL, bukan operasional, bukan atribusi kausal',
  is_mock: false,
  metadata_global: { sumber_mode: 'terkini' },
  scenes: [sampleTerkiniScene]
};

(async () => {
  // (a) terkini.json ada dan valid -> buka mode hulu sumber=terkini
  const routeAda = await resolveInitialRoute('', async () => sampleTerkiniDataset);
  assert.equal(routeAda.mode, 'hulu');
  assert.equal(routeAda.huluSource, 'terkini');
  assert.ok(routeAda.preloadedTerkini !== null);

  // (e) terkini.json tidak ada -> jatuh ke mode model (hasil historis nyata), BUKAN mock
  const routeKosong = await resolveInitialRoute('', async () => null);
  assert.equal(routeKosong.mode, 'model');
  assert.equal(routeKosong.preloadedTerkini, null);

  // Mock tetap hanya lewat ?mode=mock
  const routeMock = await resolveInitialRoute('?mode=mock', async () => sampleTerkiniDataset);
  assert.equal(routeMock.mode, 'mock');

  // (i) Berkas per-wilayah ada -> dimuat langsung tanpa fallback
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

  // (ii) Hanya cadangan terkini.json yang berisi wilayah lain (riau) saat kalteng diminta
  const resFallbackBeda = await fetchHuluTerkiniDatasetForRegion('kalteng', async (path) => {
    if (path === '/hulu/terkini.json') return sampleTerkiniDataset; // region_id = 'riau'
    return null;
  });
  assert.equal(resFallbackBeda.fromFallback, true);
  assert.equal(resFallbackBeda.fetchedPath, '/hulu/terkini.json');
  assert.deepEqual(cekKetidakcocokanWilayahTerkini(resFallbackBeda.dataset, 'kalteng'), {
    diminta: 'kalteng',
    tersedia: 'riau'
  });

  console.log('WEB_HULU_RENDER_TESTS_PASSED: 16 assertions groups (a-e + wilayah + G2 + sebaran + label + mobile) OK');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
