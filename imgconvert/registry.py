"""Registro central de formatos.

Um *reader* recebe um caminho de arquivo e devolve uma `PIL.Image.Image`.
Um *writer* recebe uma `PIL.Image.Image`, um caminho de destino e opções,
e grava o arquivo.

Os formatos são identificados pela extensão do arquivo, em minúsculas e sem
ponto (ex.: "nef", "jpeg"). Aliases permitem que extensões diferentes apontem
para o mesmo handler (ex.: "jpg" -> "jpeg").
"""

from __future__ import annotations

from typing import Callable, Dict, Optional

# Tipos (apenas para documentação/leitura):
# Reader = Callable[[str], "PIL.Image.Image"]
# Writer = Callable[["PIL.Image.Image", str, dict], None]


def _norm(ext: str) -> str:
    """Normaliza uma extensão: minúscula, sem ponto inicial."""
    return ext.lower().lstrip(".")


class ConverterRegistry:
    """Guarda readers e writers indexados por extensão."""

    def __init__(self) -> None:
        self._readers: Dict[str, Callable] = {}
        self._writers: Dict[str, Callable] = {}
        self._reader_aliases: Dict[str, str] = {}
        self._writer_aliases: Dict[str, str] = {}

    # ----- registro -----
    def add_reader(self, ext: str, fn: Callable, aliases=None) -> None:
        ext = _norm(ext)
        self._readers[ext] = fn
        for a in aliases or []:
            self._reader_aliases[_norm(a)] = ext

    def add_writer(self, ext: str, fn: Callable, aliases=None) -> None:
        ext = _norm(ext)
        self._writers[ext] = fn
        for a in aliases or []:
            self._writer_aliases[_norm(a)] = ext

    # ----- consulta -----
    def get_reader(self, ext: str) -> Optional[Callable]:
        ext = _norm(ext)
        ext = self._reader_aliases.get(ext, ext)
        return self._readers.get(ext)

    def get_writer(self, ext: str) -> Optional[Callable]:
        ext = _norm(ext)
        ext = self._writer_aliases.get(ext, ext)
        return self._writers.get(ext)

    def can_read(self, ext: str) -> bool:
        return self.get_reader(ext) is not None

    def can_write(self, ext: str) -> bool:
        return self.get_writer(ext) is not None

    def canonical(self, ext: str) -> str:
        """Resolve uma extensão para seu nome canônico (resolve aliases).

        Ex.: 'jpg' -> 'jpeg', 'tif' -> 'tiff'. Extensões desconhecidas voltam
        normalizadas (minúsculas, sem ponto).
        """
        ext = _norm(ext)
        return self._writer_aliases.get(
            ext, self._reader_aliases.get(ext, ext))

    def same_format(self, a: str, b: str) -> bool:
        """True se duas extensões representam o mesmo formato (ex.: jpg/jpeg)."""
        return self.canonical(a) == self.canonical(b)

    def readable_extensions(self):
        return sorted(set(self._readers) | set(self._reader_aliases))

    def writable_extensions(self):
        return sorted(set(self._writers) | set(self._writer_aliases))


# Instância global usada pela aplicação.
registry = ConverterRegistry()


# Decorators de conveniência para registrar formatos.
def register_reader(ext: str, aliases=None):
    def deco(fn):
        registry.add_reader(ext, fn, aliases=aliases)
        return fn
    return deco


def register_writer(ext: str, aliases=None):
    def deco(fn):
        registry.add_writer(ext, fn, aliases=aliases)
        return fn
    return deco
