/**
 * Utilitas pemformatan tampilan peta dan kandidat titik panas Upwind.
 */

export function hitungBalikTeksPanahDeg(dirDeg: number): number {
  const norm = ((Number(dirDeg) % 360) + 360) % 360;
  return norm > 90 && norm < 270 ? 180 : 0;
}

export interface ConfidenceFormatResult {
  tampil: string;
  catatan: string | null;
}

export function formatKepercayaanHotspot(
  confidence: number | string | null | undefined
): ConfidenceFormatResult {
  if (typeof confidence === 'number' && Number.isFinite(confidence)) {
    return { tampil: `${confidence}%`, catatan: null };
  }
  const raw = String(confidence ?? '').trim();
  if (!raw || raw.toLowerCase() === 'n' || raw.toLowerCase() === 'nominal') {
    return {
      tampil: '—',
      catatan: 'tidak dihitung dalam skor (kode FIRMS nominal)'
    };
  }
  const lower = raw.toLowerCase();
  if (lower === 'l' || lower === 'low') {
    return {
      tampil: 'Rendah (l)',
      catatan: 'tidak dihitung dalam skor'
    };
  }
  if (lower === 'h' || lower === 'high') {
    return {
      tampil: 'Tinggi (h)',
      catatan: 'tidak dihitung dalam skor'
    };
  }
  return {
    tampil: raw,
    catatan: 'tidak dihitung dalam skor'
  };
}

export function formatPenjelasanDeg(explanation: string): string {
  return explanation.replace(/\s*\bdeg\b/gi, '°');
}

export function formatRibuanId(value: number | null | undefined): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '—';
  return value.toLocaleString('id-ID');
}
