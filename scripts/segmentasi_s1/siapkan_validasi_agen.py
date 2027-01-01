# -*- coding: utf-8 -*-
"""Pembuat paket validasi QGIS bagi peninjau manusia atas usulan agen (bukan uji_TERSEGEL).

Aturan keselamatan:
- MENOLAK keras memasukkan berkas dari D:\\upwind_data\\anotasi_agen\\uji_TERSEGEL\\.
- Usulan agen asli TIDAK PERNAH diubah; salinan kerja diletakkan di folder peninjau.
- Setiap poligon usulan agen memuat atribut:
    kelas          : jelas | tidak_yakin
    status_poligon : diterima | diubah | dihapus | ditambah  (bawaan kosong / siap diisi peninjau)
    asal           : agen | manusia
    alasan_ubah    : teks singkat
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "pipeline"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "segmentasi_s1"))

from pipeline.config import get_data_dir  # noqa: E402
from siapkan_anotasi import PRJ_CONTENT  # noqa: E402
from siapkan_pilot_anotasi_v2b import _crs_xml, _potong_garis_pantai_geojson  # noqa: E402
from pembuat_dataset import KOTAK_GRID  # noqa: E402


def _tolak_uji_tersegel(path: Path) -> None:
    parts_low = {p.lower() for p in path.parts}
    if "uji_tersegel" in parts_low:
        raise PermissionError(f"DILARANG memasukkan data uji_TERSEGEL ke paket peninjau: {path}")


def _siapkan_geojson_kerja(src_geojson: Path, dst_geojson: Path, scene_id: str) -> int:
    _tolak_uji_tersegel(src_geojson)
    data = json.loads(src_geojson.read_text(encoding="utf-8"))
    out_feats: List[Dict[str, Any]] = []
    for idx, ft in enumerate(data.get("features", [])):
        props = dict(ft.get("properties") or {})
        props.setdefault("id_poligon", f"agen_{idx:03d}")
        props.setdefault("kelas", "tidak_yakin")
        props["status_poligon"] = ""  # wajib dipilih peninjau: diterima | diubah | dihapus
        props["asal"] = "agen"
        props.setdefault("alasan_ubah", "")
        out_feats.append({"type": "Feature", "properties": props, "geometry": ft.get("geometry")})
    fc = {
        "type": "FeatureCollection",
        "name": f"validasi_{scene_id}",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "features": out_feats,
    }
    dst_geojson.parent.mkdir(parents=True, exist_ok=True)
    dst_geojson.write_text(json.dumps(fc, indent=2, ensure_ascii=False), encoding="utf-8")
    return len(out_feats)


def _tambah_widget_validasi(ml: ET.Element) -> None:
    rn = ET.SubElement(ml, "renderer-v2", type="categorizedSymbol", attr="kelas")
    cats = ET.SubElement(rn, "categories")
    ET.SubElement(cats, "category", value="jelas", label="jelas", symbol="0", render="true")
    ET.SubElement(cats, "category", value="tidak_yakin", label="tidak_yakin", symbol="1", render="true")
    ET.SubElement(cats, "category", value="", label="belum diisi", symbol="2", render="true")
    syms = ET.SubElement(rn, "symbols")
    for idx, (cf, cl, st) in enumerate([
        ("255,40,40,45", "255,0,0,255", "solid"),
        ("255,180,0,45", "255,150,0,255", "dash"),
        ("160,160,160,30", "160,160,160,255", "solid"),
    ]):
        sym = ET.SubElement(syms, "symbol", type="fill", name=str(idx), alpha="1")
        ly = ET.SubElement(sym, "layer", {"class": "SimpleFill", "enabled": "1", "locked": "0"})
        opt = ET.SubElement(ly, "Option", type="Map")
        for k, v in {"color": cf, "outline_color": cl, "outline_width": "0.55", "outline_style": st}.items():
            ET.SubElement(opt, "Option", name=k, type="QString", value=v)

    fc = ET.SubElement(ml, "fieldConfiguration")
    for fname, vals in [
        ("kelas", ["jelas", "tidak_yakin"]),
        ("status_poligon", ["diterima", "diubah", "dihapus", "ditambah"]),
        ("asal", ["agen", "manusia"]),
    ]:
        fd = ET.SubElement(fc, "field", name=fname)
        ew = ET.SubElement(fd, "editWidget", type="ValueMap")
        cfg = ET.SubElement(ew, "config")
        om = ET.SubElement(cfg, "Option", type="Map")
        ol = ET.SubElement(om, "Option", name="map", type="List")
        for v in vals:
            item = ET.SubElement(ol, "Option", type="Map")
            ET.SubElement(item, "Option", name=v, type="QString", value=v)


def bangun_paket_validasi_peninjau(
    agen_split_dir: Path,
    out_root: Path,
    peninjau_list: Sequence[str],
    scene_ids: Sequence[str],
    region_map: Dict[str, str],
    raster_dir_map: Optional[Dict[str, Path]] = None,
) -> Dict[str, Any]:
    """Bangun folder paket validasi QGIS terpisah untuk tiap peninjau manusia."""
    _tolak_uji_tersegel(agen_split_dir)
    ringkasan: Dict[str, Any] = {"peninjau": {}}

    for pj in peninjau_list:
        pdir = out_root / f"peninjau_{pj}"
        pdir.mkdir(parents=True, exist_ok=True)
        root = ET.Element("qgis", version="3.34.0-Prizren", projectname=f"Validasi Usulan Agen — Peninjau {pj}")
        ET.SubElement(root, "title").text = f"Validasi Usulan Agen — Peninjau {pj}"
        props = ET.SubElement(root, "properties")
        paths = ET.SubElement(props, "Paths")
        ET.SubElement(paths, "Absolute", type="bool").text = "false"
        _crs_xml(root, "projectCrs")
        ltg = ET.SubElement(root, "layer-tree-group")
        ET.SubElement(ltg, "customproperties")
        proj_layers = ET.SubElement(root, "projectlayers")

        csv_rows = []
        for idx, sid in enumerate(scene_ids, 1):
            src_gj = agen_split_dir / sid / f"anotasi_agen_{sid}.geojson"
            if not src_gj.is_file():
                continue
            sdir = pdir / sid
            sdir.mkdir(parents=True, exist_ok=True)
            dst_gj = sdir / f"validasi_{pj}_{sid}.geojson"
            n_ft = _siapkan_geojson_kerja(src_gj, dst_gj, sid)
            reg = region_map[sid]
            bbox = KOTAK_GRID[reg]["bbox"]
            coast_p = sdir / "garis_pantai.geojson"
            coast_p.write_text(json.dumps(_potong_garis_pantai_geojson(bbox), ensure_ascii=False), encoding="utf-8")

            grp = ET.SubElement(ltg, "layer-tree-group", name=f"{idx}_{sid}", checked="Qt::Checked" if idx == 1 else "Qt::Unchecked", expanded="1" if idx == 1 else "0")

            # Lapisan kerja editable (teratas)
            lid_v = f"val_{pj}_{sid}"
            ET.SubElement(grp, "layer-tree-layer", id=lid_v, name=f"VALIDASI_{sid} (edit & isi status_poligon)", source=f"./{sid}/{dst_gj.name}", providerKey="ogr", checked="Qt::Checked")
            ml_v = ET.SubElement(proj_layers, "maplayer", type="vector")
            ET.SubElement(ml_v, "id").text = lid_v
            ET.SubElement(ml_v, "datasource").text = f"./{sid}/{dst_gj.name}"
            ET.SubElement(ml_v, "layername").text = f"VALIDASI_{sid}"
            ET.SubElement(ml_v, "provider").text = "ogr"
            _crs_xml(ml_v, "srs")
            _tambah_widget_validasi(ml_v)

            # Garis pantai
            lid_c = f"coast_{pj}_{sid}"
            ET.SubElement(grp, "layer-tree-layer", id=lid_c, name="Garis pantai", source=f"./{sid}/garis_pantai.geojson", providerKey="ogr", checked="Qt::Checked")
            ml_c = ET.SubElement(proj_layers, "maplayer", type="vector")
            ET.SubElement(ml_c, "id").text = lid_c
            ET.SubElement(ml_c, "datasource").text = f"./{sid}/garis_pantai.geojson"
            ET.SubElement(ml_c, "layername").text = "Garis pantai"
            ET.SubElement(ml_c, "provider").text = "ogr"
            _crs_xml(ml_c, "srs")

            # Salin tautan raster opsional bila tersedia (tanpa menyentuh uji_TERSEGEL)
            if raster_dir_map and sid in raster_dir_map:
                rdir = raster_dir_map[sid]
                for rp in sorted(rdir.glob("*.tif")):
                    lid_r = f"ras_{pj}_{sid}_{rp.stem}"
                    ET.SubElement(grp, "layer-tree-layer", id=lid_r, name=rp.stem, source=str(rp), providerKey="gdal", checked="Qt::Checked" if "rgb" in rp.stem else "Qt::Unchecked")
                    ml_r = ET.SubElement(proj_layers, "maplayer", type="raster")
                    ET.SubElement(ml_r, "id").text = lid_r
                    ET.SubElement(ml_r, "datasource").text = str(rp)
                    ET.SubElement(ml_r, "layername").text = rp.stem
                    ET.SubElement(ml_r, "provider").text = "gdal"
                    _crs_xml(ml_r, "srs")

            csv_rows.append([pj, sid, n_ft, "", "", "", "", ""])

        ET.indent(root, space="  ")
        qgs_p = pdir / f"proyek_validasi_{pj}.qgs"
        ET.ElementTree(root).write(qgs_p, encoding="utf-8", xml_declaration=True)

        csv_p = pdir / f"catatan_validasi_{pj}.csv"
        with csv_p.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["peninjau", "scene_id", "jumlah_poligon_agen", "jam_mulai_wib", "jam_selesai_wib", "status_adegan", "keyakinan_1_5", "catatan"])
            w.writerows(csv_rows)

        readme = (
            f"# Paket Validasi Usulan Agen — Peninjau {pj}\n\n"
            "**Peringatan keterbukaan:** Lapisan awal berisi usulan semi-otomatis agen.\n"
            "Periksa secara kritis; jangan menerima poligon tanpa memeriksa citra.\n\n"
            f"1. Buka `proyek_validasi_{pj}.qgs` di QGIS.\n"
            "2. Untuk tiap poligon agen pada `VALIDASI_<scene_id>`, isi `status_poligon`:\n"
            "   - `diterima`: poligon agen sudah tepat.\n"
            "   - `diubah`: bentuk/kelas diperbaiki peninjau.\n"
            "   - `dihapus`: bukan asap (jangan dihapus langsung dari tabel; tandai `dihapus` agar tercatat statistiknya!).\n"
            "3. Untuk asap yang terlewat agen, gambar poligon baru dengan `asal='manusia'`, `status_poligon='ditambah'`, dan `kelas='jelas'|'tidak_yakin'`.\n"
            f"4. Simpan editan GeoJSON dan lengkapi `catatan_validasi_{pj}.csv`.\n"
        )
        (pdir / "README_PENINJAU.md").write_text(readme, encoding="utf-8")
        ringkasan["peninjau"][pj] = {"folder": str(pdir), "proyek_qgs": str(qgs_p), "n_adegan": len(csv_rows)}

    return ringkasan


def main() -> int:
    parser = argparse.ArgumentParser(description="Bangun paket validasi QGIS bagi peninjau manusia (menolak uji_TERSEGEL).")
    parser.add_argument("--agen-dir", default=str(get_data_dir() / "anotasi_agen" / "latih_val"))
    parser.add_argument("--out", default=str(get_data_dir() / "validasi_agen_paket"))
    parser.add_argument("--peninjau", nargs="+", default=["R1", "R2"])
    parser.add_argument("--daftar-json", default=str(REPO_ROOT / "config" / "split_s1" / "latih_val_v1.json"))
    args = parser.parse_args()

    items = json.loads(Path(args.daftar_json).read_text(encoding="utf-8")).get("adegan", [])
    sids = [x["scene_id"] for x in items]
    rmap = {x["scene_id"]: x["region"] for x in items}
    res = bangun_paket_validasi_peninjau(Path(args.agen_dir), Path(args.out), args.peninjau, sids, rmap)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
