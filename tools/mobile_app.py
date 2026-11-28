"""Turn a built site into the pages a mobile app ships (.claude/rules/mobile-apps.md).

Run by .github/workflows/mobile-apps.yml after the site is built:

    python3 tools/mobile_app.py SITE_DIR --drop 404.html --drop sw.js \
        --header "body > header" --settings "body > header .tools" --menu-label "Menu"

It changes SITE_DIR in place:
- deletes every file given with --drop, and every <script src> or <link href> in the pages
  that points to one of them;
- copies tools/mobile-app/app.css and app.js to the site root and loads them in every page
  (app.js turns the header into a sidebar behind a floating menu button),
  with the selectors and the menu label as data-* attributes that app.js reads.
"""

import argparse
import html
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent / "mobile-app"
FILES = ("app.css", "app.js")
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


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("site", type=Path)
    p.add_argument("--drop", action="append", default=[], help="file to leave out, relative to the site root")
    p.add_argument("--header", required=True, help="CSS selector of the page header, hidden in the app")
    p.add_argument("--settings", required=True, help="CSS selector of the settings moved into the sidebar")
    p.add_argument("--menu-label", required=True, help="accessible name of the menu button")
    a = p.parse_args()
    convert(a.site, a.drop, a.header, a.settings, a.menu_label)


if __name__ == "__main__":
    main()
