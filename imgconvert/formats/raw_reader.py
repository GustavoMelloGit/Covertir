"""Reader para formatos RAW de câmera (NEF, CR2, ARW, DNG, ...), via rawpy.

rawpy faz o "demosaicing" do sensor e devolve um array RGB de 8 bits, que
convertemos para PIL.Image. Apenas reader: não faz sentido *gravar* RAW, então
o destino da conversão é sempre um formato comum (jpeg, png, ...).

Se rawpy não estiver instalado, o registro é ignorado silenciosamente — o
restante do programa continua funcionando para formatos comuns.
"""

from __future__ import annotations

from ..registry import register_reader

# Extensões RAW comuns por fabricante. Acrescente novas aqui se precisar.
_RAW_EXTENSIONS = {
    "nef": [],          # Nikon
    "nrw": [],          # Nikon (compactas)
    "cr2": [],          # Canon
    "cr3": [],          # Canon (mais recente)
    "crw": [],          # Canon (antigo)
    "arw": ["srf", "sr2"],  # Sony
    "raf": [],          # Fujifilm
    "rw2": [],          # Panasonic
    "orf": [],          # Olympus
    "pef": [],          # Pentax
    "dng": [],          # Adobe/genérico
    "raw": [],          # genérico
}

# Conjunto canônico de extensões RAW (inclui aliases). Usado para decidir, na
# cópia de metadados, se a orientação deve ser zerada (o rawpy já rotaciona).
RAW_FORMATS = frozenset(
    list(_RAW_EXTENSIONS) + [a for al in _RAW_EXTENSIONS.values() for a in al]
)


def is_raw(ext: str) -> bool:
    return ext.lower().lstrip(".") in RAW_FORMATS


try:
    import rawpy  # type: ignore
    from PIL import Image

    def read_raw(path: str) -> "Image.Image":
        with rawpy.imread(path) as raw:
            # use_camera_wb: respeita o balanço de branco da câmera;
            # output_bps=8: saída de 8 bits, adequada a JPEG/PNG.
            rgb = raw.postprocess(use_camera_wb=True, no_auto_bright=False,
                                  output_bps=8)
        return Image.fromarray(rgb)

    for _ext, _aliases in _RAW_EXTENSIONS.items():
        register_reader(_ext, aliases=_aliases)(read_raw)

    RAW_AVAILABLE = True

except ImportError:  # rawpy não instalado
    RAW_AVAILABLE = False
