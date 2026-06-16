"""Testes de fumaça: registro de formatos e conversão real entre comuns.

Rodar:  python -m pytest -q   (ou)   python tests/test_smoke.py
NEF não é testado aqui porque exige um arquivo RAW real + rawpy; o caminho de
leitura RAW é validado indiretamente verificando que '.nef' tem reader.
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image
import imgconvert
from imgconvert import convert_paths
from imgconvert.registry import registry


def test_registry_has_core_formats():
    # destinos comuns devem ter writer
    for ext in ("jpeg", "png", "webp"):
        assert registry.can_write(ext), f"writer faltando: {ext}"
    # entradas comuns devem ter reader
    for ext in ("jpeg", "png", "jpg"):
        assert registry.can_read(ext), f"reader faltando: {ext}"


def test_nef_is_registered_when_rawpy_available():
    from imgconvert.formats.raw_reader import RAW_AVAILABLE
    if RAW_AVAILABLE:
        assert registry.can_read("nef")
        assert registry.can_read("cr2")
    else:
        # ambiente sem rawpy: aceitável, apenas não há reader RAW
        assert not registry.can_read("nef")


def test_convert_png_to_jpeg():
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "amostra.png")
        out = os.path.join(d, "out")
        # imagem RGBA para exercitar o flatten -> JPEG
        Image.new("RGBA", (32, 24), (200, 50, 50, 128)).save(src)

        results = convert_paths([src], out_dir=out, target_ext="jpeg",
                                opts={"quality": 80})
        assert len(results) == 1 and results[0].ok, results[0].error
        dest = results[0].dest
        assert os.path.exists(dest)
        with Image.open(dest) as im:
            assert im.format == "JPEG" and im.size == (32, 24)


def test_skip_already_in_target_format():
    with tempfile.TemporaryDirectory() as d:
        # um .jpg de origem deve ser ignorado ao converter para jpeg
        jpg = os.path.join(d, "foto.jpg")
        Image.new("RGB", (8, 8), (1, 2, 3)).save(jpg, format="JPEG")
        out = os.path.join(d, "out")
        results = convert_paths([jpg], out_dir=out, target_ext="jpeg")
        assert len(results) == 1
        assert results[0].skipped and not results[0].ok
        assert "formato de destino" in results[0].reason


def test_skip_existing_destination():
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "DCIM_2.png")
        Image.new("RGB", (8, 8), (1, 2, 3)).save(src)
        out = os.path.join(d, "out")
        # primeira passada: converte
        r1 = convert_paths([src], out_dir=out, target_ext="jpeg")
        assert r1[0].ok
        # segunda passada: destino já existe -> ignorado
        r2 = convert_paths([src], out_dir=out, target_ext="jpeg")
        assert r2[0].skipped and "já existe" in r2[0].reason
        # com overwrite -> converte de novo
        r3 = convert_paths([src], out_dir=out, target_ext="jpeg",
                           overwrite=True)
        assert r3[0].ok


def test_ignores_hidden_appledouble_files():
    from imgconvert import gather_inputs
    with tempfile.TemporaryDirectory() as d:
        Image.new("RGB", (8, 8), (1, 2, 3)).save(os.path.join(d, "DSC_1.png"))
        # AppleDouble e .DS_Store — não são imagens reais
        with open(os.path.join(d, "._DSC_1.png"), "wb") as f:
            f.write(b"not an image")
        with open(os.path.join(d, ".DS_Store"), "wb") as f:
            f.write(b"junk")
        found = gather_inputs([d])
        assert len(found) == 1
        assert os.path.basename(found[0]) == "DSC_1.png"


def test_preserves_exif_datetime():
    # Usa o EXIF do próprio Pillow (sem deps externas) para validar a cópia.
    from PIL import Image as PILImage
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "foto.jpg")
        img = PILImage.new("RGB", (16, 16), (10, 20, 30))
        exif = img.getexif()
        exif[0x0132] = "2024:05:01 13:45:00"  # DateTime
        exif[0x010F] = "NIKON CORPORATION"     # Make
        img.save(src, format="JPEG", exif=exif.tobytes())

        out = os.path.join(d, "out")
        r = convert_paths([src], out_dir=out, target_ext="webp",
                          opts={"keep_metadata": True})
        assert r[0].ok, r[0].reason
        got = PILImage.open(r[0].dest).getexif()
        assert got.get(0x0132) == "2024:05:01 13:45:00"
        assert got.get(0x010F) == "NIKON CORPORATION"


def test_metadata_can_be_disabled():
    from PIL import Image as PILImage
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "f.jpg")
        img = PILImage.new("RGB", (16, 16), (1, 2, 3))
        exif = img.getexif()
        exif[0x0132] = "2024:05:01 13:45:00"
        img.save(src, format="JPEG", exif=exif.tobytes())
        out = os.path.join(d, "out")
        r = convert_paths([src], out_dir=out, target_ext="webp",
                          opts={"keep_metadata": False})
        assert r[0].ok
        got = PILImage.open(r[0].dest).getexif()
        assert got.get(0x0132) is None


def test_convert_folder_batch():
    with tempfile.TemporaryDirectory() as d:
        src_dir = os.path.join(d, "in")
        os.makedirs(src_dir)
        for i in range(3):
            Image.new("RGB", (10, 10), (i * 40, 0, 0)).save(
                os.path.join(src_dir, f"img{i}.png"))
        out = os.path.join(d, "out")
        results = convert_paths([src_dir], out_dir=out, target_ext="webp")
        assert len(results) == 3 and all(r.ok for r in results)
        assert len(os.listdir(out)) == 3


if __name__ == "__main__":
    test_registry_has_core_formats()
    test_nef_is_registered_when_rawpy_available()
    test_convert_png_to_jpeg()
    test_skip_already_in_target_format()
    test_skip_existing_destination()
    test_ignores_hidden_appledouble_files()
    test_preserves_exif_datetime()
    test_metadata_can_be_disabled()
    test_convert_folder_batch()
    print("Todos os testes de fumaça passaram.")
