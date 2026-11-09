"""
Modul arsitektur model U-Net untuk pilot Colab Upwind:
Mendukung segmentation_models_pytorch (MIT) dengan encoder kecil (mis. resnet18/resnet34),
serta fallback SimpleUNet mandiri PyTorch untuk pengujian lokal tanpa GPU/dependensi eksternal.
"""

from typing import Optional
import torch
import torch.nn as nn
import torch.nn.functional as F


class DoubleConv(nn.Module):
    """Blok (Conv2d -> BatchNorm -> ReLU) * 2."""

    def __init__(self, in_channels: int, out_channels: int):
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv2d(in_channels, out_channels, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=True),
            nn.Conv2d(out_channels, out_channels, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=True),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.conv(x)


class SimpleUNet(nn.Module):
    """
    Arsitektur U-Net mandiri berbasis PyTorch murni untuk pengujian lokal
    dan fallback tanpa pustaka segmentation_models_pytorch.
    """

    def __init__(self, in_channels: int = 3, classes: int = 1, base_filters: int = 16):
        super().__init__()
        self.inc = DoubleConv(in_channels, base_filters)
        self.down1 = nn.Sequential(nn.MaxPool2d(2), DoubleConv(base_filters, base_filters * 2))
        self.down2 = nn.Sequential(nn.MaxPool2d(2), DoubleConv(base_filters * 2, base_filters * 4))
        self.down3 = nn.Sequential(nn.MaxPool2d(2), DoubleConv(base_filters * 4, base_filters * 8))

        self.up1 = nn.ConvTranspose2d(base_filters * 8, base_filters * 4, kernel_size=2, stride=2)
        self.conv_up1 = DoubleConv(base_filters * 8, base_filters * 4)

        self.up2 = nn.ConvTranspose2d(base_filters * 4, base_filters * 2, kernel_size=2, stride=2)
        self.conv_up2 = DoubleConv(base_filters * 4, base_filters * 2)

        self.up3 = nn.ConvTranspose2d(base_filters * 2, base_filters, kernel_size=2, stride=2)
        self.conv_up3 = DoubleConv(base_filters * 2, base_filters)

        self.outc = nn.Conv2d(base_filters, classes, kernel_size=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x1 = self.inc(x)
        x2 = self.down1(x1)
        x3 = self.down2(x2)
        x4 = self.down3(x3)

        x = self.up1(x4)
        x = torch.cat([x3, x], dim=1)
        x = self.conv_up1(x)

        x = self.up2(x)
        x = torch.cat([x2, x], dim=1)
        x = self.conv_up2(x)

        x = self.up3(x)
        x = torch.cat([x1, x], dim=1)
        x = self.conv_up3(x)

        logits = self.outc(x)
        return logits


def get_unet_model(
    encoder_name: str = "resnet18",
    in_channels: int = 3,
    classes: int = 1,
    encoder_weights: Optional[str] = None,
    force_simple: bool = False
) -> nn.Module:
    """
    Inisialisasi model U-Net.
    PENTING: encoder_weights default adalah None untuk SEMUA skenario (tanpa bobot ImageNet),
    sehingga skenario A benar-benar dilatih dari nol (from scratch), dan selisih A vs B
    murni mengukur transfer representasi pralatih SmokeViz, bukan representasi ImageNet.
    Bila segmentation_models_pytorch tersedia dan tidak force_simple, memakai SMP Unet.
    Bila tidak, menggunakan SimpleUNet (fallback murni PyTorch).
    """
    if not force_simple:
        try:
            import segmentation_models_pytorch as smp
            return smp.Unet(
                encoder_name=encoder_name,
                encoder_weights=encoder_weights,  # Wajib None untuk skenario A, B, C
                in_channels=in_channels,
                classes=classes,
            )
        except ImportError:
            pass
    return SimpleUNet(in_channels=in_channels, classes=classes)
