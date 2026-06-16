# imgconvert

Conversor de formatos de imagem em lote, com foco inicial em **NEF → JPEG**, mas
projetado para suportar novos formatos sem alterar o núcleo do programa.

## Instalação

```bash
pip install -r requirements.txt
```

- **Pillow** cobre os formatos comuns (JPEG, PNG, WebP, TIFF, BMP, GIF).
- **rawpy** cobre os RAW de câmera (NEF, CR2, ARW, DNG, ...). É opcional: sem ele,
  o programa continua funcionando para os formatos comuns, apenas sem ler RAW.

## Uso

```bash
# Uma pasta inteira de NEF para JPEG
python -m imgconvert fotos/ --to jpeg --out convertidas/

# Vários arquivos de uma vez
python -m imgconvert a.nef b.nef c.cr2 --to png --out saida/

# Recursivo (preserva subpastas), qualidade 85
python -m imgconvert fotos/ -r --to jpeg --out saida/ --quality 85

# Ver formatos suportados
python -m imgconvert --list-formats
```

### Opções

| Opção                | Descrição                                              |
|----------------------|--------------------------------------------------------|
| `inputs`             | Um ou mais arquivos e/ou pastas                        |
| `--to`, `-t`         | Formato de destino (ex.: `jpeg`, `png`, `webp`)        |
| `--out`, `-o`        | Pasta de saída (padrão: `./convertidas`)               |
| `--recursive`, `-r`  | Percorre subpastas e preserva a estrutura na saída     |
| `--quality`, `-q`    | Qualidade 1–100 para JPEG/WebP (padrão: 90)            |
| `--jobs`, `-j`       | Processos paralelos (0 = todos os núcleos; 1 = sequencial) |
| `--overwrite`        | Sobrescreve arquivos já existentes no destino          |
| `--list-formats`     | Lista formatos de entrada/saída e sai                  |

Os arquivos originais nunca são alterados: tudo é gravado na pasta de saída.

### Arquivos ignorados (skip)

O programa **ignora** automaticamente, sem falhar, dois casos:

- A imagem já está no formato de destino (ex.: um `.jpg` ao converter para `jpeg`).
- Já existe um arquivo com o mesmo nome na pasta de saída (ex.: `DCIM_2.jpg` já
  convertido numa execução anterior). Use `--overwrite` para reconverter.

Ao final, o resumo mostra quantos foram **convertidos**, **ignorados** e
**falharam**, e lista detalhadamente os arquivos que falharam.

## Metadados (EXIF / GPS / data e hora)

Por padrão, os metadados do original (data/hora da foto, GPS, câmera, etc.) são
**preservados** no arquivo convertido. A conversão usa, em ordem de preferência:

1. **exiftool**, se instalado — o mais completo e confiável, inclusive de NEF/RAW
   para JPEG (copia GPS e todos os campos). Recomendado para fotos RAW.
2. **piexif** — fallback puro-Python para destinos JPEG/TIFF/WebP.
3. **Pillow** — fallback final, sem dependências, para origens em formatos comuns.

Para a melhor preservação a partir de NEF, instale o exiftool:

```bash
brew install exiftool
```

Detalhe: ao converter RAW, o `rawpy` já entrega a imagem na orientação correta,
então a tag de orientação é normalizada para evitar que o visualizador gire a
foto duas vezes.

Para **não** copiar metadados, use `--no-metadata` na CLI (ou desmarque a opção
na interface gráfica).

## Interface gráfica (PWA)

Além da CLI, há uma interface web que usa **exatamente o mesmo core** de
conversão. Para iniciar:

```bash
python -m imgconvert.web
```

Isso sobe um servidor local em `http://127.0.0.1:8765` e abre o navegador. A tela
tem campos para a(s) pasta(s) de entrada, pasta de saída, formato, qualidade,
subpastas, sobrescrever e processos paralelos, com progresso ao vivo.

Os botões **“Pasta…”** e **“Arquivos…”** abrem o **Finder nativo** (via
AppleScript no macOS) para escolher os caminhos — o campo é preenchido com o
caminho real escolhido. Em outros sistemas, o seletor usa tkinter; se nenhum
estiver disponível, basta colar o caminho no campo.

### Instalar como app no Mac

Abra o endereço no **Chrome** ou **Edge** e clique no ícone de instalar na barra
de endereço (ou menu → “Instalar imgconvert…”). O app passa a abrir em janela
própria, como um aplicativo nativo. Importante: o app instalado continua
precisando do servidor local rodando (`python -m imgconvert.web`), pois a
conversão de RAW acontece em Python — o PWA é a interface, não o motor.

> Como tudo é local, o navegador envia apenas os **caminhos** das pastas e as
> opções; nenhuma imagem é enviada pela rede.

## Arquitetura (camadas)

```
            imgconvert/core.py   ← regra de negócio (conversão em lote)
                 ▲          ▲
                 │          │
        imgconvert/cli.py   imgconvert/web/   ← formas de entrada (CLI e web)
                            (server.py + PWA)
```

O `core` não conhece CLI nem HTTP. Tanto a CLI quanto o servidor web apenas
coletam parâmetros e chamam `convert_paths`. Adicionar uma nova forma de entrada
(ex.: integração com outro app) é escrever mais uma camada fina sobre o core.

## Arquitetura (como adicionar formatos)

O programa separa **readers** (decodificam um arquivo → `PIL.Image`) de
**writers** (codificam `PIL.Image` → arquivo). Como qualquer reader se combina com
qualquer writer, dá para converter entre quaisquer formatos registrados.

```
imgconvert/
  registry.py          # registro central: extensão -> reader / writer
  core.py              # descoberta de arquivos + conversão em lote
  cli.py               # interface de linha de comando
  formats/
    __init__.py        # importa e registra os formatos embutidos
    pillow_io.py       # formatos comuns (reader + writer)
    raw_reader.py      # RAW de câmera (somente reader)
  web/                 # camada web (não contém regra de negócio)
    __main__.py        # launcher: python -m imgconvert.web
    server.py          # API HTTP local que chama o core
    icons.py           # gera ícones do PWA
    static/            # index.html, manifest, service worker
```

Para **adicionar um novo formato**, crie um módulo em `imgconvert/formats/` e use
os decorators:

```python
from ..registry import register_reader, register_writer
from PIL import Image

@register_reader("xyz", aliases=["xy"])
def read_xyz(path: str) -> Image.Image:
    ...
    return imagem

@register_writer("xyz")
def write_xyz(img: Image.Image, dest: str, opts: dict) -> None:
    img.save(dest, format="XYZ")
```

Depois importe o módulo em `formats/__init__.py`. O core e a CLI passam a
reconhecer o formato automaticamente — nenhuma outra mudança é necessária.

## Testes

```bash
python tests/test_smoke.py        # ou: python -m pytest -q
```

Os testes validam o registro de formatos e a conversão real entre formatos
comuns. O caminho RAW é validado verificando que `.nef` ganha um reader quando o
`rawpy` está instalado.
