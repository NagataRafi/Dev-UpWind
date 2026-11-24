// Skrip screenshot dasbor model eksploratif (?mode=model) untuk 3 adegan (Fold 0, Fold 1, Fold 2) skenario B seed 0.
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
    await page.waitForTimeout(1500);
  }

  const outPath = path.join(outDir, item.name);
  await page.screenshot({ path: outPath, fullPage: true });
  console.log(`Berhasil mengambil screenshot: ${item.name}`);
  await page.close();
}

await browser.close();
console.log('Semua screenshot model selesai.');
