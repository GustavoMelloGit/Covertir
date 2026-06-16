"""Preservação de metadados (EXIF/GPS/data) do arquivo de origem no destino.

A conversão de RAW descarta o EXIF (o rawpy devolve apenas os pixels) e o Pillow
não copia metadados ao salvar. Esta camada copia os metadados do original para o
arquivo convertido, com duas estratégias em ordem de preferência:

1. **exiftool** (se instalado): copia praticamente todos os metadados, incluindo
   GPS, e funciona muito bem de RAW para JPEG. Recomendado.
2. **piexif** (puro-Python): fallback para destinos JPEG/TIFF/WebP.

Detalhe importante de orientação: ao converter um RAW, o rawpy já entrega a
imagem na orientação correta (aplica o "flip" da câmera). Por isso, ao copiar os
metadados de um RAW, a tag de Orientation é zerada (=1) — caso contrário o
visualizador giraria a imagem novamente.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from functools import lru_cache

_JPEG_EXTS = (".jpg", ".jpeg", ".jpe")
_PIEXIF_EXTS = _JPEG_EXTS + (".tif", ".tiff", ".webp")


@lru_cache(maxsize=1)
def exiftool_path():
    """Caminho do exiftool no PATH, ou None."""
    return shutil.which("exiftool")


def _copy_with_exiftool(src: str, dest: str, reset_orientation: bool) -> bool:
    tool = exiftool_path()
    if not tool:
        return False
    args = [tool, "-TagsFromFile", src, "-all:all"]
    if reset_orientation:
        args.append("-Orientation=1")
    args += ["-overwrite_original", "-q", "-m", dest]
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=120)
        return proc.returncode == 0
    except Exception:  # noqa: BLE001
        return False


def _copy_with_piexif(src: str, dest: str, reset_orientation: bool) -> bool:
    try:
        import piexif
    except ImportError:
        return False
    if os.path.splitext(dest)[1].lower() not in _PIEXIF_EXTS:
        return False
    try:
        exif_dict = piexif.load(src)
    except Exception:  # noqa: BLE001 — origem sem EXIF legível
        return False

    if reset_orientation:
        exif_dict.setdefault("0th", {})[piexif.ImageIFD.Orientation] = 1

    def _dump(d):
        try:
            return piexif.dump(d)
        except Exception:  # noqa: BLE001 — maker notes/thumb problemáticos
            d = dict(d)
            d["1st"] = {}
            d["thumbnail"] = None
            try:
                return piexif.dump(d)
            except Exception:  # noqa: BLE001
                return None

    exif_bytes = _dump(exif_dict)
    if exif_bytes is None:
        return False

    ext = os.path.splitext(dest)[1].lower()
    try:
        if ext == ".webp":
            from PIL import Image
            with Image.open(dest) as im:
                im.save(dest, exif=exif_bytes)
        else:  # jpeg/tiff
            piexif.insert(exif_bytes, dest)
        return True
    except Exception:  # noqa: BLE001
        return False


_ORIENTATION_TAG = 0x0112  # 274


def _copy_with_pillow(src: str, dest: str, reset_orientation: bool) -> bool:
    """Fallback sem dependências extras: copia o EXIF via Pillow.

    Só funciona quando o Pillow consegue abrir a origem (formatos comuns; NÃO
    abre RAW). Cobre, por exemplo, JPEG/TIFF/WebP -> JPEG sem exiftool/piexif.
    """
    if os.path.splitext(dest)[1].lower() not in _PIEXIF_EXTS:
        return False
    try:
        from PIL import Image
        with Image.open(src) as im:
            exif = im.getexif()
        if not exif:
            return False
        if reset_orientation:
            exif[_ORIENTATION_TAG] = 1
        data = exif.tobytes()
        with Image.open(dest) as out:
            out.save(dest, exif=data)
        return True
    except Exception:  # noqa: BLE001
        return False


def copy_metadata(src: str, dest: str, reset_orientation: bool = False) -> bool:
    """Copia metadados de `src` para `dest`. Retorna True se algo foi copiado.

    Ordem de preferência: exiftool (mais completo, lê RAW) -> piexif
    (JPEG/TIFF/WebP, também lê RAW) -> Pillow (sem deps, só origens comuns).
    Falhar aqui não invalida a conversão — a imagem já foi gravada.
    """
    if not os.path.exists(dest):
        return False
    if _copy_with_exiftool(src, dest, reset_orientation):
        return True
    if _copy_with_piexif(src, dest, reset_orientation):
        return True
    return _copy_with_pillow(src, dest, reset_orientation)
