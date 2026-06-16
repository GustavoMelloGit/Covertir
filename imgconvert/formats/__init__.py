"""Registro dos formatos embutidos.

Importar este pacote registra todos os readers/writers padrão. Para adicionar
um novo formato, crie um módulo aqui que use os decorators
`register_reader` / `register_writer` e importe-o abaixo.
"""

from . import pillow_io  # noqa: F401  (formatos comuns: jpeg, png, webp, ...)
from . import raw_reader  # noqa: F401  (RAW de câmera: nef, cr2, arw, dng, ...)
