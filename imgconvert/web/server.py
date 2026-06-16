"""Servidor HTTP local que expõe o core de conversão para o front-end PWA.

Camadas:
    imgconvert.core   <- regra de negócio (compartilhada)
        ^        ^
        |        |
    cli.py    web/server.py   <- formas de entrada

O servidor só roda em localhost. Como toda a operação é local (a pasta de
fotos está no próprio Mac/cartão SD), não há upload: o navegador envia apenas
os caminhos e as opções, e o servidor executa o mesmo `convert_paths` da CLI.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from ..core import convert_paths
from ..registry import registry
from . import icons


# --------------------------------------------------------------------------
# Seletor de arquivos/pastas NATIVO.
#
# O navegador não revela o caminho absoluto de um <input type=file> (por
# segurança). Como este servidor roda na máquina do usuário, abrimos o seletor
# nativo do SO no lado do servidor e devolvemos o caminho real escolhido.
# No macOS usamos AppleScript (osascript); outras plataformas: tkinter.
# --------------------------------------------------------------------------
_AS_FOLDER = 'set p to choose folder with prompt "Selecione a pasta"\nPOSIX path of p\n'
_AS_FILES = (
    'set fs to choose file with prompt "Selecione os arquivos" '
    'with multiple selections allowed\n'
    "set AppleScript's text item delimiters to linefeed\n"
    'set acc to {}\n'
    'repeat with f in fs\n'
    '  set end of acc to POSIX path of f\n'
    'end repeat\n'
    'return acc as text\n'
)


def native_pick(kind: str) -> dict:
    """Abre o seletor nativo. kind: 'folder' | 'files' | 'out_folder'.

    Retorna {"paths": [...]} ou {"cancelled": True} ou {"unsupported": True}.
    """
    want_files = (kind == "files")
    if sys.platform == "darwin":
        script = _AS_FILES if want_files else _AS_FOLDER
        try:
            proc = subprocess.run(["osascript", "-"], input=script,
                                  capture_output=True, text=True, timeout=300)
        except Exception as e:  # noqa: BLE001
            return {"error": str(e)}
        if proc.returncode != 0:
            # cancelar retorna código de erro -128
            return {"cancelled": True}
        out = proc.stdout.strip()
        paths = [p for p in out.split("\n") if p.strip()] if out else []
        return {"paths": paths}

    # Fallback multiplataforma com tkinter.
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        if want_files:
            sel = filedialog.askopenfilenames(parent=root)
            paths = list(sel)
        else:
            sel = filedialog.askdirectory(parent=root)
            paths = [sel] if sel else []
        root.destroy()
        return {"paths": paths} if paths else {"cancelled": True}
    except Exception:  # noqa: BLE001 — sem GUI disponível
        return {"unsupported": True}

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

_CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".webmanifest": "application/manifest+json; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
}


class Handler(BaseHTTPRequestHandler):
    server_version = "imgconvert-web"

    # ----- utilidades -----
    def _send_json(self, obj, status=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path):
        if not os.path.isfile(path):
            self.send_error(404, "arquivo não encontrado")
            return
        ext = os.path.splitext(path)[1].lower()
        ctype = _CONTENT_TYPES.get(ext, "application/octet-stream")
        with open(path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        # service worker precisa de cabeçalho permissivo de escopo
        if os.path.basename(path) == "sw.js":
            self.send_header("Service-Worker-Allowed", "/")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):  # silencia o log padrão ruidoso
        pass

    # ----- rotas -----
    def do_GET(self):
        parsed = urlparse(self.path)
        route = parsed.path
        if route == "/" or route == "/index.html":
            return self._send_file(os.path.join(STATIC_DIR, "index.html"))
        if route == "/api/formats":
            return self._send_json({
                "readable": registry.readable_extensions(),
                "writable": registry.writable_extensions(),
            })
        if route == "/api/pick":
            kind = (parse_qs(parsed.query).get("kind", ["folder"])[0])
            return self._send_json(native_pick(kind))
        # arquivos estáticos (manifest, sw.js, ícones, etc.)
        safe = os.path.normpath(route).lstrip("/\\")
        candidate = os.path.join(STATIC_DIR, safe)
        if os.path.commonpath([STATIC_DIR, os.path.abspath(candidate)]) == STATIC_DIR:
            return self._send_file(candidate)
        self.send_error(404, "não encontrado")

    def do_POST(self):
        route = urlparse(self.path).path
        if route != "/api/convert":
            self.send_error(404, "não encontrado")
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._send_json({"error": "JSON inválido"}, status=400)

        inputs = payload.get("inputs") or []
        if isinstance(inputs, str):
            inputs = [inputs]
        inputs = [os.path.expanduser(os.path.expandvars(p)) for p in inputs]
        out_dir = os.path.expanduser(os.path.expandvars(
            payload.get("out_dir", "")))
        target = (payload.get("target") or "").strip()

        if not inputs or not target or not out_dir:
            return self._send_json(
                {"error": "informe entradas, formato de destino e pasta de saída"},
                status=400)
        if not registry.can_write(target):
            return self._send_json(
                {"error": f"formato de saída '.{target}' não suportado"},
                status=400)

        opts = {
            "quality": int(payload.get("quality", 90)),
            "keep_metadata": bool(payload.get("keep_metadata", True)),
        }
        recursive = bool(payload.get("recursive", False))
        overwrite = bool(payload.get("overwrite", False))
        jobs = int(payload.get("jobs", 0))

        # Resposta em streaming NDJSON: uma linha por arquivo + linha de resumo.
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()

        counters = {"ok": 0, "skipped": 0, "failed": 0}

        def emit(res):
            counters[res.status] = counters.get(res.status, 0) + 1
            line = json.dumps({
                "type": "result",
                "src": res.src,
                "dest": res.dest,
                "status": res.status,
                "reason": res.reason,
            }) + "\n"
            try:
                self.wfile.write(line.encode("utf-8"))
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass

        try:
            results = convert_paths(
                inputs, out_dir=out_dir, target_ext=target,
                recursive=recursive, opts=opts, overwrite=overwrite,
                workers=jobs, on_result=emit,
            )
            summary = {
                "type": "summary",
                "total": len(results),
                "ok": counters["ok"],
                "skipped": counters["skipped"],
                "failed": counters["failed"],
                "out_dir": out_dir,
            }
        except Exception as e:  # noqa: BLE001
            summary = {"type": "summary", "error": str(e)}
        try:
            self.wfile.write((json.dumps(summary) + "\n").encode("utf-8"))
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass


def build_server(host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    icons.ensure_icons(STATIC_DIR)  # gera ícones do PWA se faltarem
    return ThreadingHTTPServer((host, port), Handler)


def run(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True):
    httpd = build_server(host, port)
    url = f"http://{host}:{port}/"
    print(f"imgconvert web rodando em {url}")
    print("Feche com Ctrl+C.")
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:  # noqa: BLE001
            pass
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando...")
    finally:
        httpd.server_close()
