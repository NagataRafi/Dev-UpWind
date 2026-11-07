# -*- coding: utf-8 -*-
"""Unit test untuk eval/registrasi_label.py."""

import unittest
import numpy as np
from eval.registrasi_label import (
    uji_sintetis_4c,
    ncc_window,
    warp_affine_nearest,
    warp_affine_bilinear,
    H_GRID,
    W_GRID,
)


class TestRegistrasiLabel(unittest.TestCase):
    """Pengujian unit modul registrasi, transformasi affine, dan konsistensi arah warp."""

    def test_ncc_window_identik(self):
        """NCC pada jendela identik harus bernilai 1,0."""
        np.random.seed(123)
        w = np.random.rand(30, 30)
        self.assertAlmostEqual(ncc_window(w, w), 1.0, places=5)

    def test_uji_sintetis_affine_4c(self):
        """Uji sintetis pemulihan parameter affine (skala 1,02, geser (5, -7)) harus lulus < 0,3 px."""
        res = uji_sintetis_4c()
        self.assertEqual(res["status"], "LULUS")
        self.assertLess(res["max_point_error"], 0.3)

    def test_arah_warp_label_dan_citra_konsisten(self):
        """Uji arah warp untuk label dan citra:
        Buat gambar sintetis P' dengan 1 kotak terang di posisi diketahui dan masker yang melingkupinya.
        Warp keduanya dengan transformasi dan arah yang sama:
          c_p = sx * c_n + tx
          r_p = sy * r_n + ty
        Pastikan masker hasil warp berimpit dengan kotak terang pada citra hasil warp (IoU > 0,9).
        """
        H, W = H_GRID, W_GRID
        # 1. Citra sintetis P' dengan latar 0.0 dan kotak terang nilai 255.0
        P_syn = np.zeros((H, W), dtype=np.float32)
        r0, r1 = 120, 220
        c0, c1 = 180, 320
        P_syn[r0:r1, c0:c1] = 255.0

        # 2. Masker biner M yang melingkupi kotak terang persis
        M_syn = np.zeros((H, W), dtype=np.uint8)
        M_syn[r0:r1, c0:c1] = 1

        # 3. Parameter transformasi affine (mirip dengan hasil estimasi P vs N)
        sx, tx = 0.980, 1.5
        sy, ty = 1.022, 2.0

        # 4. Warp citra dengan warp_affine_bilinear
        img_warped, valid_img = warp_affine_bilinear(P_syn, sx, tx, sy, ty, H=H, W=W)

        # 5. Warp masker dengan warp_affine_nearest
        mask_warped, valid_mask = warp_affine_nearest(M_syn, sx, tx, sy, ty, H=H, W=W, cval=0)

        # 6. Verifikasi binerisasi kotak terang vs masker hasil warp
        box_warped = img_warped > 127.5
        mask_active = mask_warped == 1

        intersection = np.logical_and(box_warped, mask_active).sum()
        union = np.logical_or(box_warped, mask_active).sum()
        iou = float(intersection) / float(union) if union > 0 else 0.0

        print(f"\n[TEST_WARP_IOU] IoU kotak terang vs masker warp = {iou:.4f} (intersection={intersection}, union={union})")
        self.assertGreater(
            iou,
            0.90,
            f"Arah warp label dan citra tidak konsisten! IoU = {iou:.4f} <= 0.90",
        )


if __name__ == "__main__":
    unittest.main()
