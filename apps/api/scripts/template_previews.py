"""Compile every template with the sample profile and check the PDFs; optionally write previews.

For each template and each of its presets: render the sample profile, compile it in the
LaTeX sandbox, fail if it has more pages than the manifest's page_limit, and fail if the PDF's
text layer does not hold the name, email, every section title and a bullet in reading order
(what an ATS parses). Previews are drawn from the default preset.

    uv run python scripts/template_previews.py [--write-previews] [template-id ...]

The sandbox URL comes from --sandbox-url or TEST_LATEX_SANDBOX_URL (default localhost:8080).
"""

import argparse
import os
import struct
import sys
import unicodedata
import urllib.error
import urllib.request
import zlib
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pypdfium2 as pdfium

from hiremotion_api.templates import (
    RenderOptions,
    Template,
    TemplateLibrary,
    build_context,
    render_template,
)
from hiremotion_api.templates.context import TemplateContext
from hiremotion_api.templates.sample import load_sample_profile

REPO = Path(__file__).resolve().parents[3]
TEMPLATES_DIR = REPO / "packages" / "templates"
SAMPLE = TEMPLATES_DIR / "_sample" / "profile.json"
PREVIEW_WIDTH = 900
# Well under the 500 KB pre-commit file limit.
PREVIEW_MAX_BYTES = 300 * 1024
TIMEOUT_SECONDS = 120


class CheckError(Exception):
    pass


def compile_pdf(sandbox_url: str, body: bytes) -> bytes:
    request = urllib.request.Request(
        f"{sandbox_url.rstrip('/')}/compile",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return bytes(response.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise CheckError(f"compile failed ({exc.code}): {detail[-3000:]}") from exc


def normalize(text: str) -> str:
    """Casefold and drop whitespace and hyphens, so line breaks and hyphenation don't matter."""
    text = unicodedata.normalize("NFKC", text).casefold()
    return "".join(c for c in text if not c.isspace() and c not in "-\u00ad\u2010\u2011")


def expected_in_order(context: TemplateContext) -> list[str]:
    needles = [context.profile.full_name]
    if context.profile.email:
        needles.append(context.profile.email)
    bullet_added = False
    for section in context.sections:
        needles.append(section.title)
        if not bullet_added:
            bullet = next((b for e in section.entries for b in e.bullets), None)
            if bullet:
                needles.append(bullet)
                bullet_added = True
    if not bullet_added:
        raise CheckError("the sample profile has no bullets to check")
    return needles


def check_reading_order(text: str, needles: list[str]) -> None:
    haystack = normalize(text)
    position = 0
    for needle in needles:
        found = haystack.find(normalize(needle), position)
        if found < 0:
            where = "at all" if normalize(needle) not in haystack else "in reading order"
            raise CheckError(f"text layer is missing {needle!r} {where}")
        position = found + len(normalize(needle))


@contextmanager
def open_pdf(data: bytes) -> Iterator[pdfium.PdfDocument]:
    pdf = pdfium.PdfDocument(data)
    try:
        yield pdf
    finally:
        pdf.close()


def pdf_text(pdf: pdfium.PdfDocument) -> str:
    pages = []
    for page in pdf:
        textpage = page.get_textpage()
        pages.append(textpage.get_text_bounded())
        textpage.close()
        page.close()
    return "\n".join(pages)


def png(width: int, height: int, stride: int, rgb: bytes) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    # Filter type 0 per row; rows are cut out of the bitmap's padded stride.
    rows = b"".join(b"\x00" + rgb[y * stride : y * stride + width * 3] for y in range(height))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows, 9))
        + chunk(b"IEND", b"")
    )


def first_page_png(pdf: pdfium.PdfDocument) -> bytes:
    page = pdf[0]
    scale = PREVIEW_WIDTH / page.get_width()
    bitmap = page.render(scale=scale, rev_byteorder=True)
    try:
        if bitmap.n_channels != 3:
            raise CheckError(f"expected an RGB bitmap, got {bitmap.n_channels} channels")
        return png(bitmap.width, bitmap.height, bitmap.stride, bytes(bitmap.buffer))
    finally:
        bitmap.close()
        page.close()


def check_preset(
    template: Template, preset: str | None, sandbox_url: str, write_preview: bool
) -> str:
    manifest = template.manifest
    context = build_context(load_sample_profile(SAMPLE), manifest, RenderOptions(preset=preset))
    request = render_template(template, context)
    pdf_bytes = compile_pdf(sandbox_url, request.model_dump_json().encode())
    with open_pdf(pdf_bytes) as pdf:
        pages = len(pdf)
        if manifest.page_limit is not None and pages > manifest.page_limit:
            raise CheckError(f"{pages} pages, over the page limit of {manifest.page_limit}")
        check_reading_order(pdf_text(pdf), expected_in_order(context))
        note = f"{pages} page(s), text layer ok"
        if write_preview:
            image = first_page_png(pdf)
            if len(image) > PREVIEW_MAX_BYTES:
                raise CheckError(f"preview.png is {len(image) // 1024} KB, over 300 KB")
            (template.folder / "preview.png").write_bytes(image)
            note += f", preview.png {len(image) // 1024} KB"
    return note


def check_template(template: Template, sandbox_url: str, write_previews: bool) -> list[str]:
    """One line per preset, the default first; the preview comes from the default."""
    manifest = template.manifest
    default = manifest.default_preset
    presets: list[str | None] = [default, *(p for p in manifest.presets if p != default)]
    lines = []
    for preset in presets:
        label = f"{manifest.id}[{preset}]" if preset else manifest.id
        try:
            note = check_preset(template, preset, sandbox_url, write_previews and preset == default)
        except Exception as exc:
            raise CheckError(f"{label}: {exc}") from exc
        lines.append(f"{label}: {note}")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("ids", nargs="*", help="template ids (default: all)")
    parser.add_argument(
        "--sandbox-url",
        default=os.environ.get("TEST_LATEX_SANDBOX_URL", "http://localhost:8080"),
    )
    parser.add_argument("--write-previews", action="store_true", help="write preview.png files")
    args = parser.parse_args()

    library = TemplateLibrary(TEMPLATES_DIR)
    found, errors = library.scan()
    templates = list(found.values())
    failed = False
    for error in errors:
        print(f"FAIL {error.folder}: {error.message}")
        failed = True
    wanted = set(args.ids)
    unknown = wanted - found.keys()
    for template_id in sorted(unknown):
        print(f"FAIL {template_id}: no such template")
        failed = True
    for template in templates:
        if wanted and template.manifest.id not in wanted:
            continue
        try:
            for line in check_template(template, args.sandbox_url, args.write_previews):
                print(f"ok   {line}")
        except CheckError as exc:
            print(f"FAIL {exc}")
            failed = True
        except Exception as exc:
            print(f"FAIL {template.manifest.id}: {exc}")
            failed = True
    if not templates and not errors:
        print("FAIL no templates found")
        failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
