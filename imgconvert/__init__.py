"""imgconvert — conversor de formatos de imagem extensível.

Arquitetura:
- `registry`: mapeia extensões -> readers (decode) e writers (encode).
- `formats`: registra os formatos suportados (RAW via rawpy, comuns via Pillow).
- `core`: descobre arquivos de entrada e executa a conversão em lote.

Para adicionar um novo formato, registre um reader e/ou writer em
`imgconvert/formats/` — o core e a CLI passam a suportá-lo automaticamente.
"""

from .registry import registry, register_reader, register_writer
from .core import convert_file, convert_paths, gather_inputs

# Importa para disparar o registro dos formatos embutidos.
from . import formats as _formats  # noqa: F401

__all__ = [
    "registry",
    "register_reader",
    "register_writer",
    "convert_file",
    "convert_paths",
    "gather_inputs",
]

__version__ = "0.1.0"
