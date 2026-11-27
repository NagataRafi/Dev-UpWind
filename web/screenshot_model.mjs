// Skrip screenshot dasbor model eksploratif (?mode=model) untuk 3 adegan dan galeri (adegan & patch).
import { chromium } from 'playwright';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const outDir = path.resolve(__dirname, '../docs/tangkapan');
const baseUrl = 'http://localhost:3005/?mode=model';

const browser = await chromium.launch();

const adeganList = [
  { fold: 0, id: 'asap_2019-09-05', name: 'dasbor_model_skenario_b_fold0_seed0.png' },
  { fold: 1, id: 'asap_2019-09-14', name: 'dasbor_model_skenario_b_fold1_seed0.png' },
  { fold: 2, id: 'terkini_2026-10-23', name: 'dasbor_model_skenario_b_fold2_seed0.png' }
];

for (const item of adeganList) {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(baseUrl, { waitUntil: 'networkidle' });
  await page.waitForTimeout(1000);

  // Pilih adegan jika bukan fold 0 default
  if (item.fold !== 0) {
    const select = page.locator('select').first();
    await select.selectOption(String(item.fold));
    await page.waitForTimeout(2000);
  } else {
    await page.waitForTimeout(1500);
  }

  const outPath = path.join(outDir, item.name);
  // Viewport screenshot (1440x900) agar kartu metrik dan peta tampak jelas tanpa scrolling
  await page.screenshot({ path: outPath, fullPage: false });
  console.log(`Berhasil mengambil screenshot adegan: ${item.name}`);
  await page.close();
}

// Ambil screenshot Galeri Tampilan Adegan
{
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(baseUrl, { waitUntil: 'networkidle' });
  await page.waitForTimeout(1500);
  // Scroll ke elemen galeri
  await page.locator('text=Galeri Anotasi dan Prediksi').scrollIntoViewIfNeeded();
  await page.waitForTimeout(1000);
  await page.screenshot({ path: path.join(outDir, 'dasbor_model_galeri_adegan.png'), fullPage: false });
  console.log('Berhasil mengambil screenshot: dasbor_model_galeri_adegan.png');
  await page.close();
}

// Ambil screenshot Galeri Grid 18 Patch
{
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(baseUrl, { waitUntil: 'networkidle' });
  await page.waitForTimeout(1500);
  // Klik tombol tab "Grid 18 Patch"
  const tabBtn = page.locator('button', { hasText: /Grid 18 Patch/i });
  await tabBtn.click();
  await page.waitForTimeout(1500);
  await page.locator('text=Galeri Anotasi dan Prediksi').scrollIntoViewIfNeeded();
  await page.waitForTimeout(1000);
  await page.screenshot({ path: path.join(outDir, 'dasbor_model_galeri_grid18.png'), fullPage: false });
  console.log('Berhasil mengambil screenshot: dasbor_model_galeri_grid18.png');
  await page.close();
}

await browser.close();
console.log('Semua screenshot model dan galeri selesai.');
