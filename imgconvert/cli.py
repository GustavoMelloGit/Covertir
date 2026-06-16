"""Interface de linha de comando do imgconvert.

Exemplos:
    # Converter uma pasta inteira de NEF para JPEG
    python -m imgconvert fotos/ --to jpeg --out convertidas/

    # Vários arquivos de uma vez
    python -m imgconvert a.nef b.nef c.cr2 --to png --out saida/

    # Recursivo, preservando subpastas, com qualidade 85
    python -m imgconvert fotos/ -r --to jpeg --out saida/ --quality 85

    # Listar formatos suportados
    python -m imgconvert --list-formats
"""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__
from .core import convert_paths
from .registry import registry


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="imgconvert",
        description="Conversor de formatos de imagem (RAW/NEF e comuns), em lote.",
    )
    p.add_argument("inputs", nargs="*",
                   help="arquivos e/ou pastas de entrada")
    p.add_argument("--to", "-t", dest="target",
                   help="formato de destino (ex.: jpeg, png, webp)")
    p.add_argument("--out", "-o", dest="out_dir", default="convertidas",
                   help="pasta de saída (padrão: ./convertidas)")
    p.add_argument("--recursive", "-r", action="store_true",
                   help="percorrer subpastas e preservar a estrutura")
    p.add_argument("--quality", "-q", type=int, default=90,
                   help="qualidade 1-100 para JPEG/WebP (padrão: 90)")
    p.add_argument("--jobs", "-j", type=int, default=0,
                   help="processos paralelos (0 = usar todos os núcleos; "
                        "1 = sequencial). Padrão: 0")
    p.add_argument("--overwrite", action="store_true",
                   help="sobrescrever arquivos já existentes no destino")
    p.add_argument("--no-metadata", dest="keep_metadata", action="store_false",
                   help="não preservar metadados EXIF/GPS/data do original")
    p.add_argument("--list-formats", action="store_true",
                   help="listar formatos de entrada/saída suportados e sair")
    p.add_argument("--version", action="version",
                   version=f"%(prog)s {__version__}")
    return p


def _print_formats() -> None:
    print("Formatos de ENTRADA (leitura):")
    print("  " + ", ".join(registry.readable_extensions()) or "  (nenhum)")
    print("Formatos de SAÍDA (escrita):")
    print("  " + ", ".join(registry.writable_extensions()) or "  (nenhum)")


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_formats:
        _print_formats()
        return 0

    if not args.inputs:
        print("erro: nenhum arquivo/pasta de entrada informado.", file=sys.stderr)
        return 2
    if not args.target:
        print("erro: informe o formato de destino com --to (ex.: --to jpeg).",
              file=sys.stderr)
        return 2
    if not registry.can_write(args.target):
        print(f"erro: formato de saída '.{args.target}' não suportado. "
              f"Veja --list-formats.", file=sys.stderr)
        return 2

    # Expande '~' e variáveis (ex.: $HOME) para evitar caminhos absolutos
    # incorretos quando o shell não expande (ex.: argumento entre aspas).
    args.out_dir = os.path.expanduser(os.path.expandvars(args.out_dir))
    args.inputs = [os.path.expanduser(os.path.expandvars(p)) for p in args.inputs]

    opts = {"quality": args.quality, "keep_metadata": args.keep_metadata}
    ok = skipped = fail = 0

    def report(res):
        nonlocal ok, skipped, fail
        done = ok + skipped + fail + 1
        if res.ok:
            ok += 1
            print(f"[{done}] ok      {os.path.basename(res.src)} -> {res.dest}")
        elif res.skipped:
            skipped += 1
            print(f"[{done}] ignorado {os.path.basename(res.src)} "
                  f"({res.reason})")
        else:
            fail += 1
            print(f"[{done}] FALHA   {res.src}: {res.reason}", file=sys.stderr)

    results = convert_paths(
        args.inputs, out_dir=args.out_dir, target_ext=args.target,
        recursive=args.recursive, opts=opts, overwrite=args.overwrite,
        workers=args.jobs, on_result=report,
    )

    if not results:
        print("Nenhum arquivo conversível encontrado nos caminhos informados.",
              file=sys.stderr)
        return 1

    print(f"\nConcluído: {ok} convertido(s), {skipped} ignorado(s), "
          f"{fail} falha(s). Saída em: {args.out_dir}")

    # Lista detalhada dos arquivos que falharam
    failed = [r for r in results if r.failed]
    if failed:
        print(f"\nArquivos que falharam ({len(failed)}):", file=sys.stderr)
        for r in failed:
            print(f"  - {r.src}: {r.reason}", file=sys.stderr)

    return 0 if fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
