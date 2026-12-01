"""
Skrip kecil untuk mencetak tabel ukuran tensor per tahap (melalui forward hook)
dan jumlah parameter model U-Net ResNet18 yang dibuat oleh pilot/model.py.

Pemakaian:
    python -m pilot.cetak_tabel_unet
"""

import torch
from pilot.model import get_unet_model


def cetak_tabel_arsitektur_unet(in_channels: int = 3) -> dict:
    """Menjalankan forward pass 1x{in_channels}x256x256 dan mencetak bentuk tensor serta jumlah parameter."""
    model = get_unet_model(
        encoder_name="resnet18",
        in_channels=in_channels,
        classes=1,
        encoder_weights=None,
    )
    model.eval()

    catatan_tahap = []
    hooks = []

    def buat_hook(nama: str):
        def _hook(_mod, inp, out):
            if isinstance(out, (list, tuple)):
                bentuk = [tuple(t.shape) for t in out]
            else:
                bentuk = tuple(out.shape)
            catatan_tahap.append((nama, bentuk))
        return _hook

    if hasattr(model, "encoder") and hasattr(model, "decoder") and hasattr(model, "segmentation_head"):
        hooks.append(model.encoder.relu.register_forward_hook(buat_hook("Encoder Stem (conv1+bn1+relu, stride 2)")))
        hooks.append(model.encoder.layer1.register_forward_hook(buat_hook("Encoder Stage 1 (maxpool + layer1, stride 4)")))
        hooks.append(model.encoder.layer2.register_forward_hook(buat_hook("Encoder Stage 2 (layer2, stride 8)")))
        hooks.append(model.encoder.layer3.register_forward_hook(buat_hook("Encoder Stage 3 (layer3, stride 16)")))
        hooks.append(model.encoder.layer4.register_forward_hook(buat_hook("Encoder Stage 4 / Bottleneck (layer4, stride 32)")))
        for idx, blk in enumerate(model.decoder.blocks):
            hooks.append(blk.register_forward_hook(buat_hook(f"Decoder Block {idx} (upsample + skip + conv)")))
        hooks.append(model.segmentation_head.register_forward_hook(buat_hook("Segmentation Head (Conv2d 3x3)")))
    else:
        hooks.append(model.register_forward_hook(buat_hook("Model Output")))

    x = torch.zeros(1, in_channels, 256, 256)
    with torch.no_grad():
        y = model(x)

    for h in hooks:
        h.remove()

    n_total = sum(p.numel() for p in model.parameters())
    if hasattr(model, "encoder"):
        n_enc = sum(p.numel() for p in model.encoder.parameters())
        n_dec = sum(p.numel() for p in model.decoder.parameters())
        n_head = sum(p.numel() for p in model.segmentation_head.parameters())
        conv1_param = sum(p.numel() for p in model.encoder.conv1.parameters())
        conv1_shape = tuple(model.encoder.conv1.weight.shape)
        blok0 = repr(model.encoder.layer1[0])
    else:
        n_enc = n_dec = n_head = conv1_param = 0
        conv1_shape = ()
        blok0 = ""

    print(f"=== U-Net (in_channels={in_channels}, kelas=1, encoder_weights=None) ===")
    print(f"Masukan : {tuple(x.shape)}")
    for nama, bentuk in catatan_tahap:
        print(f"  {nama:<52} -> {bentuk}")
    print(f"Keluaran: {tuple(y.shape)}")
    print(f"Parameter Encoder : {n_enc:,}")
    print(f"Parameter Decoder : {n_dec:,}")
    print(f"Parameter Head    : {n_head:,} (Conv2d 16->1, 3x3)")
    print(f"Total Parameter   : {n_total:,}")
    print(f"conv1.weight shape: {conv1_shape} (param conv1: {conv1_param:,})")

    return {
        "in_channels": in_channels,
        "tahap": catatan_tahap,
        "n_enc": n_enc,
        "n_dec": n_dec,
        "n_head": n_head,
        "n_total": n_total,
        "conv1_shape": conv1_shape,
        "conv1_param": conv1_param,
        "blok0": blok0,
    }


def main():
    r3 = cetak_tabel_arsitektur_unet(in_channels=3)
    print("\nStruktur 1 blok ResNet18 (encoder.layer1[0]):")
    print(r3["blok0"])
    print()
    r15 = cetak_tabel_arsitektur_unet(in_channels=15)
    print(f"\nSelisih parameter 15 kanal vs 3 kanal: +{r15['n_total'] - r3['n_total']:,} "
          f"(selisih conv1 saja: +{r15['conv1_param'] - r3['conv1_param']:,})")


if __name__ == "__main__":
    main()
