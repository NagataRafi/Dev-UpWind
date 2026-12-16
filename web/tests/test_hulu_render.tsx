import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import assert from 'node:assert/strict';

import { UpwindPanel } from '../src/components/UpwindPanel';
import { StatusBanner } from '../src/components/StatusBanner';
import { FooterBar } from '../src/components/FooterBar';
import { Header } from '../src/components/Header';
import type { HuluSceneData, Hotspot, RankedSource } from '../src/types';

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

// 6. StatusBanner mode hulu sumber=terkini (peringatan Otsu + data tidak lengkap + latensi)
const sampleTerkiniScene: HuluSceneData = {
  ...sampleHuluScene,
  scene_id: 'kalteng_terkini_2026-12-16T03-10Z',
  metadata: {
    ...sampleHuluScene.metadata,
    scene_id: 'kalteng_terkini_2026-12-16T03-10Z',
    waktu_citra_utc: '2026-12-16T03:10:00Z',
    status: 'data tidak lengkap',
    latensi_citra_menit: 20.5,
    fraksi_area_asap: 0.2814,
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
const htmlBannerTerkini = renderToStaticMarkup(
  <StatusBanner
    status={null}
    currentFrame={null}
    mode="hulu"
    huluScene={sampleTerkiniScene}
  />
);
assert.ok(htmlBannerTerkini.includes('20.5 menit'));
assert.ok(htmlBannerTerkini.includes('28.14% area'));
assert.ok(htmlBannerTerkini.includes('topeng tidak tervalidasi; pada adegan berawan tanpa asap metode ini menandai 26–30% area'));
assert.ok(htmlBannerTerkini.includes('Data tidak lengkap (data tidak lengkap)'));

console.log('WEB_HULU_RENDER_TESTS_PASSED: 6 assertions groups OK');
