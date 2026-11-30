"""Turn a built site into the pages a mobile app ships (.claude/rules/mobile-apps.md).

Run by .github/workflows/mobile-apps.yml after the site is built:

    python3 tools/mobile_app.py SITE_DIR --drop 404.html --drop sw.js \
        --header "body > header" --settings "body > header .tools" --menu-label "Menu" \
        --pack site.pack

It changes SITE_DIR in place:
- deletes every file given with --drop, and every <script src> or <link href> in the pages
  that points to one of them;
- copies tools/mobile-app/app.css and app.js to the site root and loads them in every page
  (app.js turns the header into a sidebar behind a floating menu button),
  with the selectors and the menu label as data-* attributes that app.js reads.
Then it writes every file of SITE_DIR into one pack file, because an app cannot ship the site as
files: an APK holds at most 65,535 entries, and Xcode cannot copy paths longer than macOS allows.

The pack (read by SitePack in each app repository, which repeats these sizes):
- header: MAGIC, then the number of files (unsigned 32-bit);
- one ENTRY per file, sorted by key: the key (the first 8 bytes of the SHA-256 of the file's
  UTF-8 path relative to SITE_DIR, such as "index.html" or "family/index.html"), the offset of
  its data from the start of the pack, the length of that data and the file's own length;
- the data: each file compressed as raw DEFLATE (RFC 1951).
All numbers are big-endian.
"""

import argparse
import hashlib
import html
import re
import shutil
import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent / "mobile-app"
FILES = ("app.css", "app.js")
MAGIC = b"SITEPAK1"
HEADER = struct.Struct(">8sI")
ENTRY = struct.Struct(">QQII")
KEY_BYTES = 8
# zlib's wbits for raw DEFLATE, with no zlib header or checksum (what both apps decode).
RAW_DEFLATE = -15
# A <script ...></script> or <link ...> tag whose src or href is captured as "url".
ASSET_TAG = re.compile(
    r"<script\b[^>]*\bsrc=\"(?P<url>[^\"]*)\"[^>]*>\s*</script>|<link\b[^>]*\bhref=\"(?P<url2>[^\"]*)\"[^>]*>"
)


def target(page, url, root):
    """The file a relative or root-relative URL in `page` points to, or None for other sites."""
    url = html.unescape(url).split("#", 1)[0].split("?", 1)[0]
    if not url or re.match(r"^[a-z][a-z0-9+.-]*:|^//", url, re.I):
        return None
    base = root if url.startswith("/") else page.parent
    return (base / url.lstrip("/")).resolve()


def convert(root, drop, header, settings, menu_label):
    root = root.resolve()
    dropped = set()
    for name in drop:
        path = (root / name).resolve()
        if root not in path.parents:
            sys.exit(f"--drop {name} is outside the site")
        if path.is_file():
            path.unlink()
            dropped.add(path)
    for name in FILES:
        if (root / name).exists():
            sys.exit(f"the site already has {name}; the app files would replace it")
        shutil.copyfile(HERE / name, root / name)

    attrs = (
        f'data-header="{html.escape(header)}" data-settings="{html.escape(settings)}" '
        f'data-menu-label="{html.escape(menu_label)}"'
    )
    pages = 0
    for page in root.rglob("*.html"):
        text = page.read_text(encoding="utf-8")

        def keep(m):
            url = m.group("url") or m.group("url2")
            return "" if target(page, url, root) in dropped else m.group(0)

        text = ASSET_TAG.sub(keep, text)
        up = "../" * (len(page.relative_to(root).parts) - 1)
        tags = f'<link rel="stylesheet" href="{up}app.css"><script src="{up}app.js" {attrs} defer></script>'
        if "</head>" not in text:
            sys.exit(f"{page.relative_to(root)} has no </head>")
        text = text.replace("</head>", tags + "</head>", 1)
        page.write_text(text, encoding="utf-8")
        pages += 1
    print(f"{pages} pages converted, {len(dropped)} files left out")


def key(path):
    return int.from_bytes(hashlib.sha256(path.encode("utf-8")).digest()[:KEY_BYTES], "big")


def pack(root, out):
    """Write every file under `root` into the pack file `out` (format in the docstring)."""
    files = {}
    for path in root.rglob("*"):
        if path.is_file():
            name = path.relative_to(root).as_posix()
            k = key(name)
            if k in files:
                sys.exit(f"{name} and {files[k][0]} have the same key; lengthen KEY_BYTES")
            files[k] = (name, path)
    entries = []
    offset = HEADER.size + ENTRY.size * len(files)
    with open(out, "wb") as f:
        f.seek(offset)
        for k in sorted(files):
            data = files[k][1].read_bytes()
            z = zlib.compressobj(zlib.Z_BEST_COMPRESSION, zlib.DEFLATED, RAW_DEFLATE)
            stored = z.compress(data) + z.flush()
            f.write(stored)
            entries.append(ENTRY.pack(k, offset, len(stored), len(data)))
            offset += len(stored)
        f.seek(0)
        f.write(HEADER.pack(MAGIC, len(entries)))
        f.write(b"".join(entries))
    print(f"{len(entries)} files packed into {out} ({offset} bytes)")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("site", type=Path)
    p.add_argument("--drop", action="append", default=[], help="file to leave out, relative to the site root")
    p.add_argument("--header", required=True, help="CSS selector of the page header, hidden in the app")
    p.add_argument("--settings", required=True, help="CSS selector of the settings moved into the sidebar")
    p.add_argument("--menu-label", required=True, help="accessible name of the menu button")
    p.add_argument("--pack", required=True, type=Path, help="pack file to write, outside the site")
    a = p.parse_args()
    if a.site.resolve() in a.pack.resolve().parents:
        sys.exit("--pack must be outside the site")
    convert(a.site, a.drop, a.header, a.settings, a.menu_label)
    pack(a.site.resolve(), a.pack)


if __name__ == "__main__":
    main()
