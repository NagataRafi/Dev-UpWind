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
  hitungBalikTeksPanahDeg,
  formatKepercayaanHotspot,
  formatPenjelasanDeg
} from '../src/utils/formatters';
import {
  resolveInitialRoute,
  fetchHuluTerkiniDatasetForRegion,
  cekKetidakcocokanWilayahTerkini,
  fetchJsonFriendly,
  probeTerkiniDataset,
  FRIENDLY_DATA_UNAVAILABLE_PREFIX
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

  console.log(
    'WEB_HULU_RENDER_TESTS_PASSED: 24 assertions groups (Collapsible + chips + error + routing + formatters) OK'
  );
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
