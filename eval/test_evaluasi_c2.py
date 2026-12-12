# -*- coding: utf-8 -*-
"""Uji offline (model palsu, tanpa checkpoint asli) untuk eval/evaluasi_c2.py."""

import numpy as np
import torch
import torch.nn as nn

from eval.evaluasi_c2 import _sanitasi_adegan_negatif, konversi_logit_ke_varian_c2
from pilot.metrik import evaluasi_mosaik_dua_skenario


class _Dummy4ClassNet(nn.Module):
    def __init__(self, logits_pattern: torch.Tensor):
        super().__init__()
        self.register_buffer("pattern", logits_pattern)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        b, _, h, w = x.shape
        return self.pattern.view(1, 4, 1, 1).expand(b, 4, h, w)


def test_konversi_logit_argmax_dan_prob_asap():
    # Kasus 1: kelas 2 paling tinggi (logit=[0, 0, 5, 0]) -> argmax_biner=1, prob_asap > 0.5
    logits_smoke = np.zeros((4, 8, 8), dtype=np.float32)
    logits_smoke[2, :, :] = 5.0
    res1 = konversi_logit_ke_varian_c2(logits_smoke)
    assert res1["hist_kelas"] == {"0": 0, "1": 0, "2": 64, "3": 0}
    assert np.all(res1["argmax_biner"] == 1.0)
    assert np.all(res1["prob_asap"] > 0.5)

    # Kasus 2: argmax=0 (logit=[1.0, 0.8, 0.8, 0.8]), tapi P(1)+P(2)+P(3) > 0.5
    logits_split = np.zeros((4, 4, 4), dtype=np.float32)
    logits_split[0, :, :] = 1.0
    logits_split[1:, :, :] = 0.8
    res2 = konversi_logit_ke_varian_c2(logits_split)
    assert res2["hist_kelas"] == {"0": 16, "1": 0, "2": 0, "3": 0}
    assert np.all(res2["argmax_biner"] == 0.0)
    assert np.all(res2["prob_asap"] > 0.5)


def test_adegan_negatif_iou_none():
    pred = np.zeros((460, 640), dtype=np.float32)
    pred[10:20, 10:20] = 1.0
    lbl = np.zeros((460, 640), dtype=np.uint8)
    lb = np.zeros((460, 640), dtype=np.uint8)
    raw = evaluasi_mosaik_dua_skenario(pred, lbl, lb, threshold=0.5)
    san = _sanitasi_adegan_negatif(raw)
    assert san["skenario_i_ragu_bukan"]["adegan_negatif"] is True
    assert san["skenario_i_ragu_bukan"]["iou"] is None
    assert san["skenario_i_ragu_bukan"]["fp"] == 100


def test_dummy_model_forward_shape():
    net = _Dummy4ClassNet(torch.tensor([2.0, -1.0, -1.0, -1.0]))
    x = torch.rand(1, 3, 256, 256)
    with torch.no_grad():
        y = net(x).squeeze(0).numpy()
    res = konversi_logit_ke_varian_c2(y)
    assert res["hist_kelas"]["0"] == 256 * 256
    assert np.all(res["argmax_biner"] == 0.0)
