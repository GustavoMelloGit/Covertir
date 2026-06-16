"""Camada web do imgconvert.

Servidor HTTP local + front-end PWA. Esta camada NÃO contém regra de negócio de
conversão: ela apenas traduz requisições HTTP em chamadas ao core
(`imgconvert.core`), exatamente como a CLI faz. Core compartilhado, múltiplas
formas de entrada (CLI e web).
"""

from .server import run, build_server

__all__ = ["run", "build_server"]
