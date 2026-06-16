"""Readers e writers para formatos comuns, via Pillow.

Cada formato comum ganha um reader (abrir) e um writer (salvar). Isso significa
que converter entre quaisquer dois formatos comuns funciona automaticamente,
além de servir de destino para os formatos RAW (que só têm reader).
"""

from __future__ import annotations

from PIL import Image

from ..registry import register_reader, register_writer


# --------------------------------------------------------------------------
# Readers — abrem o arquivo e devolvem uma PIL.Image.
# --------------------------------------------------------------------------
def _pillow_reader(path: str) -> Image.Image:
    img = Image.open(path)
    img.load()
    return img


for _ext, _aliases in [
    ("jpeg", ["jpg", "jpe"]),
    ("png", None),
    ("webp", None),
    ("tiff", ["tif"]),
    ("bmp", None),
    ("gif", None),
]:
    register_reader(_ext, aliases=_aliases)(_pillow_reader)


# --------------------------------------------------------------------------
# Writers — gravam uma PIL.Image no caminho de destino.
# --------------------------------------------------------------------------
def _flatten_to_rgb(img: Image.Image, background=(255, 255, 255)) -> Image.Image:
    """Remove canal alfa/paleta, compondo sobre fundo (necessário p/ JPEG)."""
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, background)
        bg.paste(rgba, mask=rgba.split()[-1])
        return bg
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


@register_writer("jpeg", aliases=["jpg", "jpe"])
def write_jpeg(img: Image.Image, dest: str, opts: dict) -> None:
    quality = int(opts.get("quality", 90))
    img = _flatten_to_rgb(img)
    img.save(dest, format="JPEG", quality=quality, optimize=True,
             progressive=opts.get("progressive", True))


@register_writer("png")
def write_png(img: Image.Image, dest: str, opts: dict) -> None:
    if img.mode == "P":
        img = img.convert("RGBA")
    img.save(dest, format="PNG", optimize=True)


@register_writer("webp")
def write_webp(img: Image.Image, dest: str, opts: dict) -> None:
    quality = int(opts.get("quality", 90))
    img.save(dest, format="WEBP", quality=quality)


@register_writer("tiff", aliases=["tif"])
def write_tiff(img: Image.Image, dest: str, opts: dict) -> None:
    img.save(dest, format="TIFF")


@register_writer("bmp")
def write_bmp(img: Image.Image, dest: str, opts: dict) -> None:
    _flatten_to_rgb(img).save(dest, format="BMP")
