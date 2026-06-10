# pdf-to-md

Convert any PDF — especially **handwritten notes** — to clean Markdown using Claude vision AI.

Processes pages in batches, is resumable after interruption, and produces a single `.md` output file.

---

## Features

- **No Poppler required** — uses PyMuPDF, fully self-contained
- **Resumable** — skips batches already done; safe to re-run after a crash
- **Page range support** — convert the whole PDF or any slice
- **`.exe` distribution** — build a standalone Windows executable with one command

---

## Quick start

### 1. Clone & install

```bash
git clone https://github.com/your-username/pdf-to-md.git
cd pdf-to-md
pip install -r requirements.txt
```

### 2. Set your API key

Copy `.env.example` to `.env` and add your [Anthropic API key](https://console.anthropic.com/):

```
ANTHROPIC_API_KEY=sk-ant-your-key-here
```

Or export it as an environment variable:

```bash
# Windows
set ANTHROPIC_API_KEY=sk-ant-your-key-here

# macOS / Linux
export ANTHROPIC_API_KEY=sk-ant-your-key-here
```

### 3. Run

```bash
# Convert entire PDF
python pdf_to_md.py --pdf notes.pdf --output notes.md

# Convert pages 50–150 only
python pdf_to_md.py --pdf notes.pdf --output notes.md --start 50 --end 150

# Use a faster / cheaper model
python pdf_to_md.py --pdf notes.pdf --output notes.md --model claude-haiku-4-5-20251001

# Keep temp images & batch files for inspection
python pdf_to_md.py --pdf notes.pdf --output notes.md --keep-tmp
```

---

## Options

| Flag | Default | Description |
|------|---------|-------------|
| `--pdf` | *(required)* | Path to input PDF |
| `--output` | *(required)* | Path to output `.md` file |
| `--start` | `1` | First page to process |
| `--end` | all | Last page to process |
| `--batch` | `20` | Pages per Claude API call |
| `--dpi` | `150` | Image resolution for conversion |
| `--model` | `claude-sonnet-4-6` | Claude model ID |
| `--keep-tmp` | off | Keep temp images & batch files |

---

## Build a standalone `.exe` (Windows)

```bat
build.bat
```

Output: `dist\pdf_to_md.exe` — no Python installation needed on the target machine.

```bat
dist\pdf_to_md.exe --pdf notes.pdf --output notes.md
```

The `.env` file (or environment variable) for the API key is still required at runtime.

---

## How it works

```
PDF
 │
 ├─ PyMuPDF converts pages to JPEG images  (tmp_<name>/images/)
 │
 ├─ Claude vision API transcribes each 20-page batch
 │   └─ batch files written to  tmp_<name>/batches/pages_XXXX_YYYY.md
 │
 └─ All batches merged into  output.md
```

Temp files are deleted automatically unless `--keep-tmp` is passed.

---

## Models

| Model | Speed | Cost | Best for |
|-------|-------|------|----------|
| `claude-sonnet-4-6` | Medium | Medium | Default — good balance |
| `claude-opus-4-8` | Slow | High | Complex / dense handwriting |
| `claude-haiku-4-5-20251001` | Fast | Low | Clean printed text |

---

## Requirements

- Python 3.10+
- `anthropic` — Claude API SDK
- `pymupdf` — PDF rendering (no Poppler needed)

---

## License

MIT
