"""Launcher da GUI web: `python -m imgconvert.web`.

Sobe o servidor local e abre o navegador. A partir do navegador (Chrome/Edge),
o app pode ser instalado como PWA no Mac.
"""

from __future__ import annotations

import argparse

from .server import run


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="imgconvert.web",
        description="Interface web (PWA) do imgconvert.",
    )
    p.add_argument("--host", default="127.0.0.1", help="host (padrão: 127.0.0.1)")
    p.add_argument("--port", type=int, default=8765, help="porta (padrão: 8765)")
    p.add_argument("--no-browser", action="store_true",
                   help="não abrir o navegador automaticamente")
    args = p.parse_args(argv)
    run(host=args.host, port=args.port, open_browser=not args.no_browser)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
