#!/usr/bin/env python3
"""
pdf_to_md.py — Convert a PDF (handwritten or printed) to Markdown using Claude vision.

USAGE:
    python pdf_to_md.py --pdf <path> --output <path> [options]

OPTIONS:
    --pdf       Path to input PDF (required)
    --output    Path to output .md file (required)
    --start     First page to process (default: 1)
    --end       Last page to process  (default: all pages)
    --batch     Pages per Claude API call (default: 20)
    --dpi       Image DPI for PDF→JPEG conversion (default: 150)
    --model     Claude model ID (default: claude-sonnet-4-6)
    --keep-tmp  Keep temp images & batch files after completion

REQUIREMENTS:
    pip install anthropic pymupdf
    ANTHROPIC_API_KEY environment variable must be set
    (or place it in a .env file in the same directory)

EXAMPLES:
    python pdf_to_md.py --pdf notes.pdf --output notes.md
    python pdf_to_md.py --pdf notes.pdf --output notes.md --start 10 --end 50
    python pdf_to_md.py --pdf notes.pdf --output notes.md --model claude-haiku-4-5-20251001
"""

import os
import sys
import argparse
import base64
import shutil
from pathlib import Path

# ── load .env if present (no external dependency needed) ─────────────────────

def _load_dotenv():
    """Minimal .env loader — reads KEY=value lines into os.environ."""
    env_candidates = [
        Path(__file__).parent / ".env",
        Path.cwd() / ".env",
    ]
    for env_file in env_candidates:
        if env_file.exists():
            with open(env_file, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, _, val = line.partition("=")
                    key = key.strip()
                    val = val.strip()
                    if (val.startswith('"') and val.endswith('"')) or \
                       (val.startswith("'") and val.endswith("'")):
                        val = val[1:-1]
                    os.environ.setdefault(key, val)
            break

_load_dotenv()

# ── dependency checks ─────────────────────────────────────────────────────────

try:
    import fitz  # PyMuPDF
except ImportError:
    sys.exit("ERROR: PyMuPDF not installed.\n  Run: pip install pymupdf")

try:
    import anthropic
except ImportError:
    sys.exit("ERROR: anthropic SDK not installed.\n  Run: pip install anthropic")

# ── prompt ────────────────────────────────────────────────────────────────────

TRANSCRIPTION_PROMPT = """\
Transcribe these handwritten/printed notes page by page into clean Markdown.

Rules:
- Start each page with  ## Page {N}  using the actual page number shown in the label above each image
- Preserve structure: headings, bullet points, numbered lists, tables, diagrams
- Use markdown formatting:
    **bold** for underlined or boxed terms
    Tables with | pipe syntax where content is tabular
- For diagrams or flowcharts: describe them briefly in *italics*
- If a page is blank or has no readable content, write exactly: *(blank — no content)*
- Output only the Markdown transcription — no commentary or preamble"""

# ── PDF utilities ─────────────────────────────────────────────────────────────

def get_page_count(pdf_path: str) -> int:
    doc = fitz.open(pdf_path)
    n = doc.page_count
    doc.close()
    return n


def convert_pages_to_images(
    pdf_path: str, start: int, end: int, img_dir: str, dpi: int
) -> list[tuple[int, str]]:
    """Convert 1-indexed pages start..end to JPEG. Returns [(page_num, path), ...]."""
    os.makedirs(img_dir, exist_ok=True)
    doc = fitz.open(pdf_path)
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    result = []
    for page_num in range(start, end + 1):
        page = doc[page_num - 1]          # fitz is 0-indexed
        pix = page.get_pixmap(matrix=mat, alpha=False)
        out_path = os.path.join(img_dir, f"page_{page_num:04d}.jpg")
        pix.save(out_path)
        result.append((page_num, out_path))
    doc.close()
    return result


def ensure_images(
    pdf_path: str, b_start: int, b_end: int, img_dir: str, dpi: int
) -> list[tuple[int, str]]:
    """Return (page_num, path) for all pages, converting any that are missing."""
    missing = [
        p for p in range(b_start, b_end + 1)
        if not os.path.exists(os.path.join(img_dir, f"page_{p:04d}.jpg"))
    ]
    if missing:
        # Convert the whole batch range in one fitz pass (efficient)
        convert_pages_to_images(pdf_path, b_start, b_end, img_dir, dpi)
    return [(p, os.path.join(img_dir, f"page_{p:04d}.jpg")) for p in range(b_start, b_end + 1)]


# ── Claude API ────────────────────────────────────────────────────────────────

def _encode_image(path: str) -> str:
    with open(path, "rb") as f:
        return base64.standard_b64encode(f.read()).decode()


def transcribe_batch(
    client: anthropic.Anthropic, model: str, pages: list[tuple[int, str]]
) -> str:
    """Send (page_num, image_path) list to Claude. Returns markdown text."""
    content = []
    for page_num, img_path in pages:
        content.append({"type": "text", "text": f"[Page {page_num}]"})
        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": _encode_image(img_path),
            },
        })
    content.append({"type": "text", "text": TRANSCRIPTION_PROMPT})

    response = client.messages.create(
        model=model,
        max_tokens=8192,
        messages=[{"role": "user", "content": content}],
    )
    return response.content[0].text


# ── helpers ───────────────────────────────────────────────────────────────────

def build_batches(start: int, end: int, batch_size: int) -> list[tuple[int, int]]:
    batches, s = [], start
    while s <= end:
        batches.append((s, min(s + batch_size - 1, end)))
        s += batch_size
    return batches


def batch_md_path(md_dir: Path, start: int, end: int) -> Path:
    return md_dir / f"pages_{start:04d}_{end:04d}.md"


def merge_batches(md_dir: Path, output_path: Path, title: str) -> int:
    batch_files = sorted(
        md_dir.glob("pages_*.md"),
        key=lambda f: int(f.stem.split("_")[1]),
    )
    if not batch_files:
        print("WARNING: No batch files found to merge.")
        return 0
    with open(output_path, "w", encoding="utf-8") as out:
        out.write(f"# {title}\n\n")
        for bf in batch_files:
            out.write(bf.read_text(encoding="utf-8"))
            out.write("\n")
    return len(batch_files)


# ── main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Convert a PDF to Markdown using Claude vision",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--pdf",      required=True,               help="Input PDF path")
    parser.add_argument("--output",   required=True,               help="Output .md path")
    parser.add_argument("--start",    type=int, default=1,         help="First page (default: 1)")
    parser.add_argument("--end",      type=int, default=0,         help="Last page  (default: all)")
    parser.add_argument("--batch",    type=int, default=20,        help="Pages per API call (default: 20)")
    parser.add_argument("--dpi",      type=int, default=150,       help="Image DPI (default: 150)")
    parser.add_argument("--model",    default="claude-sonnet-4-6", help="Claude model ID")
    parser.add_argument("--keep-tmp", action="store_true",         help="Keep temp files after completion")
    args = parser.parse_args()

    # ── validate ──────────────────────────────────────────────────────────────
    pdf_path    = Path(args.pdf).resolve()
    output_path = Path(args.output).resolve()

    if not pdf_path.exists():
        sys.exit(f"ERROR: PDF not found: {pdf_path}")

    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        sys.exit(
            "ERROR: ANTHROPIC_API_KEY is not set.\n"
            "  Option 1 — environment variable:  set ANTHROPIC_API_KEY=sk-ant-...\n"
            "  Option 2 — create a .env file with: ANTHROPIC_API_KEY=sk-ant-..."
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)

    # ── temp dirs ─────────────────────────────────────────────────────────────
    # Sanitise pdf stem to prevent path traversal (e.g. "../../evil" filenames)
    safe_stem = "".join(c if c.isalnum() or c in "-_." else "_" for c in pdf_path.stem)
    tmp_dir = output_path.parent / f"tmp_{safe_stem}"
    img_dir = tmp_dir / "images"
    md_dir  = tmp_dir / "batches"
    img_dir.mkdir(parents=True, exist_ok=True)
    md_dir.mkdir(parents=True, exist_ok=True)

    # ── page range ────────────────────────────────────────────────────────────
    print(f"PDF:    {pdf_path.name}")
    total = get_page_count(str(pdf_path))
    start = max(1, args.start)
    end   = min(args.end if args.end > 0 else total, total)
    print(f"Pages:  {start}–{end}  (total in PDF: {total})")

    batches = build_batches(start, end, args.batch)
    print(f"Batches: {len(batches)}  |  {args.batch} pages each  |  model: {args.model}\n")

    # ── Claude client ─────────────────────────────────────────────────────────
    client = anthropic.Anthropic(api_key=api_key)

    # ── process ───────────────────────────────────────────────────────────────
    failed = []
    for idx, (b_start, b_end) in enumerate(batches):
        label    = f"[{idx+1}/{len(batches)}] pages {b_start}–{b_end}"
        out_file = batch_md_path(md_dir, b_start, b_end)

        if out_file.exists():
            print(f"{label}  — skipped (already done)")
            continue

        print(f"{label}  converting images...", end=" ", flush=True)
        try:
            pages = ensure_images(str(pdf_path), b_start, b_end, str(img_dir), args.dpi)
            print("done", end="  ", flush=True)
        except Exception as e:
            print(f"\n  ERROR during image conversion: {e}")
            failed.append((b_start, b_end))
            continue

        print("transcribing...", end=" ", flush=True)
        try:
            md_text = transcribe_batch(client, args.model, pages)
            out_file.write_text(
                f"<!-- pages {b_start}–{b_end} -->\n\n{md_text}\n\n",
                encoding="utf-8",
            )
            print("done")
        except anthropic.APIStatusError as e:
            print(f"\n  API ERROR ({e.status_code}): {e.message}")
            failed.append((b_start, b_end))
        except Exception as e:
            print(f"\n  ERROR: {e}")
            failed.append((b_start, b_end))

    # ── merge ─────────────────────────────────────────────────────────────────
    print(f"\nMerging → {output_path}")
    n = merge_batches(md_dir, output_path, pdf_path.stem)
    print(f"Merged {n} batch file(s).")

    # ── cleanup ───────────────────────────────────────────────────────────────
    if not args.keep_tmp:
        shutil.rmtree(tmp_dir)
        print(f"Temp dir removed.")
    else:
        print(f"Temp dir kept: {tmp_dir}")

    # ── summary ───────────────────────────────────────────────────────────────
    sep = "=" * 52
    print(f"\n{sep}")
    print(f"  Output : {output_path}")
    print(f"  Pages  : {start}–{end}  ({end - start + 1} total)")
    if failed:
        print(f"  FAILED : {len(failed)} batch(es) — re-run to retry")
        for b in failed:
            print(f"           pages {b[0]}–{b[1]}")
    else:
        print(f"  Status : all batches completed successfully")
    print(sep)


if __name__ == "__main__":
    main()
