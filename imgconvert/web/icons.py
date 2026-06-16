"""Geração dos ícones do PWA.

Para ser instalável, o manifesto precisa de ícones PNG (192 e 512 px). Como já
dependemos do Pillow, geramos os ícones na primeira execução, evitando guardar
binários no repositório.
"""

from __future__ import annotations

import os

from PIL import Image, ImageDraw


def _draw_icon(size: int) -> Image.Image:
    img = Image.new("RGB", (size, size), (24, 28, 38))
    d = ImageDraw.Draw(img)
    pad = size // 8
    # "lente" estilizada
    d.ellipse([pad, pad, size - pad, size - pad], fill=(40, 110, 200))
    inner = size // 5
    d.ellipse([inner, inner, size - inner, size - inner], fill=(24, 28, 38))
    d.ellipse([size * 0.33, size * 0.33, size * 0.67, size * 0.67],
              fill=(150, 200, 255))
    return img


def ensure_icons(static_dir: str) -> None:
    os.makedirs(static_dir, exist_ok=True)
    for size in (192, 512):
        path = os.path.join(static_dir, f"icon-{size}.png")
        if not os.path.exists(path):
            _draw_icon(size).save(path, format="PNG")
