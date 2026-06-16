"""Lógica central: descoberta de arquivos e conversão em lote."""

from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Iterable, List, Optional

from .registry import registry


def _convert_job(args):
    """Wrapper picklável para uso com ProcessPoolExecutor."""
    src, dest, target_ext, opts, overwrite = args
    return convert_file(src, dest, target_ext, opts=opts, overwrite=overwrite)


@dataclass
class ConvertResult:
    """Resultado da conversão de um único arquivo.

    status: "ok" (convertido), "skipped" (ignorado de propósito) ou
    "failed" (erro). `reason` explica skipped/failed.
    """
    src: str
    dest: Optional[str]
    status: str  # "ok" | "skipped" | "failed"
    reason: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.status == "ok"

    @property
    def skipped(self) -> bool:
        return self.status == "skipped"

    @property
    def failed(self) -> bool:
        return self.status == "failed"


def _ext_of(path: str) -> str:
    return os.path.splitext(path)[1].lower().lstrip(".")


def _is_hidden(name: str) -> bool:
    """Arquivo oculto: começa com '.'.

    Cobre os AppleDouble do macOS ('._DSC_0001.NEF', metadados sem RAW dentro)
    e '.DS_Store'. Esses arquivos não são imagens e devem ser ignorados.
    """
    return os.path.basename(name).startswith(".")


def gather_inputs(paths: Iterable[str], recursive: bool = False) -> List[str]:
    """Expande caminhos (arquivos e/ou pastas) em uma lista de arquivos.

    Mantém apenas arquivos cuja extensão tenha um reader registrado e ignora
    arquivos ocultos (ex.: '._*' do macOS). Um arquivo passado explicitamente
    pelo usuário não é filtrado por estar oculto.
    """
    files: List[str] = []
    for p in paths:
        if os.path.isdir(p):
            if recursive:
                for root, _dirs, names in os.walk(p):
                    for n in names:
                        if not _is_hidden(n):
                            files.append(os.path.join(root, n))
            else:
                for n in sorted(os.listdir(p)):
                    fp = os.path.join(p, n)
                    if os.path.isfile(fp) and not _is_hidden(n):
                        files.append(fp)
        elif os.path.isfile(p):
            # caminho dado explicitamente: respeita mesmo se "oculto"
            files.append(p)
        # caminhos inexistentes são ignorados aqui; tratados na conversão

    # filtra para formatos que sabemos ler
    return [f for f in files if registry.can_read(_ext_of(f))]


def _dest_path(src: str, out_dir: str, target_ext: str,
               input_root: Optional[str] = None) -> str:
    """Calcula o caminho de destino na pasta de saída.

    Se `input_root` for fornecido (conversão recursiva de uma pasta), preserva
    a estrutura de subpastas relativa a essa raiz.
    """
    base = os.path.splitext(os.path.basename(src))[0]
    filename = f"{base}.{target_ext.lstrip('.')}"
    if input_root and os.path.commonpath([os.path.abspath(src),
                                          os.path.abspath(input_root)]) == \
            os.path.abspath(input_root):
        rel = os.path.relpath(os.path.dirname(os.path.abspath(src)),
                              os.path.abspath(input_root))
        return os.path.join(out_dir, rel, filename) if rel != "." \
            else os.path.join(out_dir, filename)
    return os.path.join(out_dir, filename)


def convert_file(src: str, dest: str, target_ext: str,
                 opts: Optional[dict] = None,
                 overwrite: bool = False) -> ConvertResult:
    """Converte um único arquivo para `target_ext`, gravando em `dest`."""
    opts = opts or {}

    # 1) Já está no formato de destino (ex.: .jpg ao converter para jpeg) -> ignora
    if registry.same_format(_ext_of(src), target_ext):
        return ConvertResult(src, dest, "skipped",
                             "já está no formato de destino")

    reader = registry.get_reader(_ext_of(src))
    writer = registry.get_writer(target_ext)
    if reader is None:
        return ConvertResult(src, None, "failed",
                             f"sem reader para '.{_ext_of(src)}'")
    if writer is None:
        return ConvertResult(src, None, "failed",
                             f"sem writer para '.{target_ext}'")

    # 2) Destino já existe -> ignora (a menos que --overwrite)
    if os.path.exists(dest) and not overwrite:
        return ConvertResult(src, dest, "skipped",
                             "destino já existe (use --overwrite)")
    try:
        os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
        img = reader(src)
        writer(img, dest, opts)
        # Preserva metadados (EXIF/GPS/data) do original, se solicitado.
        if opts.get("keep_metadata", True):
            from .metadata import copy_metadata
            from .formats.raw_reader import is_raw
            # RAW já vem rotacionado pelo rawpy -> zera Orientation ao copiar.
            copy_metadata(src, dest, reset_orientation=is_raw(_ext_of(src)))
        return ConvertResult(src, dest, "ok")
    except Exception as e:  # noqa: BLE001 — reportamos o erro por arquivo
        return ConvertResult(src, dest, "failed", str(e))


def convert_paths(paths: Iterable[str], out_dir: str, target_ext: str,
                  recursive: bool = False, opts: Optional[dict] = None,
                  overwrite: bool = False, workers: Optional[int] = None,
                  on_result=None) -> List[ConvertResult]:
    """Converte múltiplos arquivos/pastas, salvando tudo em `out_dir`.

    `workers`: nº de processos paralelos. None ou <=0 usa todos os núcleos;
    1 força execução sequencial (útil para depurar). A decodificação RAW é
    intensiva em CPU, então paralelizar por processo acelera bastante.

    `on_result(result)` é chamado após cada arquivo (útil para progresso).
    """
    paths = list(paths)
    files = gather_inputs(paths, recursive=recursive)

    # raiz para preservar estrutura quando uma pasta é convertida recursivamente
    input_root = None
    if recursive and len(paths) == 1 and os.path.isdir(paths[0]):
        input_root = paths[0]

    # monta os trabalhos (src -> dest)
    jobs = []
    for f in files:
        dest = _dest_path(f, out_dir, target_ext, input_root=input_root)
        jobs.append((f, dest, target_ext, opts or {}, overwrite))

    if not jobs:
        return []

    if workers is None or workers <= 0:
        workers = os.cpu_count() or 1
    workers = min(workers, len(jobs))

    results: List[ConvertResult] = []

    # 1 worker: sequencial (evita custo de spawn e facilita depuração)
    if workers == 1:
        for job in jobs:
            res = _convert_job(job)
            results.append(res)
            if on_result:
                on_result(res)
        return results

    # vários workers: um processo por núcleo
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futures = {ex.submit(_convert_job, job): job for job in jobs}
        for fut in as_completed(futures):
            res = fut.result()
            results.append(res)
            if on_result:
                on_result(res)
    return results
