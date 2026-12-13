#!/usr/bin/env python3
"""Check a built website against the owner's design rules (tools/design-rules.json).

Run by the shared workflow .github/workflows/design-check.yml; rules: .claude/rules/design-check.md.

Reads every rule in tools/design-rules.json and the website's own design-check.json, then:
  - checks every rule marked "design_check" on the built site (pages, stylesheets, scripts,
    drawings) and on the repository's .claude/ folder;
  - for every rule marked "site", checks that design-check.json names the site's own check for it
    (a file that exists in the repository) or says why the site has none ({"why": ...}).
Rules marked "none" are listed with their reason.

Writes summary.md (every rule, how it is checked and its result) and problems.txt (every
problem) to --out and exits 1 when any
rule fails.

Usage:
  python3 design_check.py --repo . --config design-check.json --site dist --out design-check
"""

import argparse
import fnmatch
import html.parser
import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

RULES_FILE = Path(__file__).with_name("design-rules.json")

# The monotone part of every palette (the account skill design): white, black and one grey.
MONOTONE = {"white": "#ffffff", "black": "#000000", "grey": "#666666"}

# Font sizes a site may use (the account skill web-design): large headings, small headings and
# paragraph text.
FONT_SIZE_COUNT = 3

# Properties that set a line's width: the border and outline shorthands and their -width parts.
BORDER_PROP = re.compile(
    r"(border(-(top|right|bottom|left|inline|block)(-(start|end))?)?|outline)(-width)?"
)
# A line style keyword: a border or outline with a style but no width is drawn "medium" (3px).
LINE_STYLE = re.compile(
    r"(?<![\w-])(solid|dashed|dotted|double|groove|ridge|inset|outset|auto)(?![\w-])"
)
# A width written as a number or keyword instead of the border width property.
LINE_WIDTH = re.compile(r"(?<![\w#-])(\d*\.?\d+[a-z%]*|thin|medium|thick)(?![\w-])", re.I)
BORDER_SCRIPT = re.compile(r"\.style\.(border\w*|outline(?:Width)?)\s*=\s*([^;\n]+)")

# Problems listed per rule in summary.md; the rest are counted.
SHOWN_PER_RULE = 30

# Full stops and commas of the site languages (Latin, CJK, Arabic script, Devanagari, Urdu).
FULL_STOPS = ".。．।۔"
COMMAS = ",、،，"

# Elements whose text is not a sentence (shared rule punctuation.md).
LABEL_TAGS = {
    "title",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "button",
    "th",
    "label",
    "option",
    "legend",
    "summary",
    "caption",
    "figcaption",
    "nav",
    "footer",
}
# Titles and headings often hold quoted names (languoids, works) with commas of their own, so only
# a full stop at their end is checked.
TITLE_TAGS = {"title", "h1", "h2", "h3", "h4", "h5", "h6", "caption", "figcaption"}
# Elements whose text is a sentence or not interface text.
SENTENCE_TAGS = {"p", "li", "dd", "blockquote", "td"}
SKIPPED_TEXT_TAGS = {"script", "style", "code", "pre", "kbd", "samp", "math"}
VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "source",
    "track",
    "wbr",
}

# Symbols that must be SVG drawings, not characters (look-symbols-svg): arrows, mathematical
# arrows, geometric shapes, dingbats and miscellaneous symbols, and the multiplication sign
# used as a close button.
SYMBOL_RANGES = [
    (0x2190, 0x21FF),
    (0x25A0, 0x25FF),
    (0x2700, 0x27BF),
    (0x27F0, 0x27FF),
    (0x2900, 0x297F),
    (0x2B00, 0x2BFF),
    (0x2600, 0x26FF),
    (0x00D7, 0x00D7),
]
# Emoji (look-no-emoji): the pictographic planes and the emoji variation selector.
EMOJI_RANGES = [(0x1F000, 0x1FAFF), (0xFE0F, 0xFE0F)]

HEX = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b")
FUNC_COLOUR = re.compile(r"\b(rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(([^()]*)\)", re.I)
# CSS named colours other than the keywords that are not colours of their own.
NAMED = set(
    """aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue
blueviolet brown burlywood cadetblue chartreuse chocolate coral cornflowerblue cornsilk crimson
cyan darkblue darkcyan darkgoldenrod darkgray darkgreen darkgrey darkkhaki darkmagenta
darkolivegreen darkorange darkorchid darkred darksalmon darkseagreen darkslateblue darkslategray
darkslategrey darkturquoise darkviolet deeppink deepskyblue dimgray dimgrey dodgerblue firebrick
floralwhite forestgreen fuchsia gainsboro ghostwhite gold goldenrod gray green greenyellow grey
honeydew hotpink indianred indigo ivory khaki lavender lavenderblush lawngreen lemonchiffon
lightblue lightcoral lightcyan lightgoldenrodyellow lightgray lightgreen lightgrey lightpink
lightsalmon lightseagreen lightskyblue lightslategray lightslategrey lightsteelblue lightyellow
lime limegreen linen magenta maroon mediumaquamarine mediumblue mediumorchid mediumpurple
mediumseagreen mediumslateblue mediumspringgreen mediumturquoise mediumvioletred midnightblue
mintcream mistyrose moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid
palegoldenrod palegreen paleturquoise palevioletred papayawhip peachpuff peru pink plum
powderblue purple rebeccapurple red rosybrown royalblue saddlebrown salmon sandybrown seagreen
seashell sienna silver skyblue slateblue slategray slategrey snow springgreen steelblue tan teal
thistle tomato turquoise violet wheat white whitesmoke yellow yellowgreen""".split()
)
NAMED_RE = re.compile(r"(?<![\w-])(" + "|".join(sorted(NAMED)) + r")(?![\w-])", re.I)
# The few named colours whose value the check needs (others are never in a palette).
NAMED_VALUES = {"white": "#ffffff", "black": "#000000"}
COLOUR_ATTRS = {"fill", "stroke", "color", "stop-color", "flood-color", "lighting-color", "bgcolor"}

SHADOW = re.compile(r"box-?shadow|text-?shadow|drop-?shadow|feDropShadow", re.I)
GRADIENT = re.compile(r"(?:linear|radial|conic)-gradient\s*\(|<(?:linear|radial)Gradient\b", re.I)
FONT_DECL = re.compile(r"(?<![\w-])font(-family)?\s*:\s*([^;}]+)", re.I)
# A size in a font shorthand: a length, a percentage or a size keyword.
FONT_SHORTHAND_SIZE = re.compile(
    r"(^|\s)([\d.]+(px|r?em|pt|%|vw|vh|ch|ex)|(xx?-|x?x?)?(small|large)|medium|smaller|larger"
    r"|clamp\(|min\(|max\(|calc\()",
    re.I,
)
FONT_SIZE_SCRIPT = re.compile(r"\.fontSize\s*=\s*([^;\n]+)")
FONT_SCRIPT = re.compile(r"\.(?:fontFamily|font)\s*=\s*([^;\n]+)|font-family=[\"'][^\"'v$]")
DATE = re.compile(
    r"\b(?:19|20)\d\d-[01]\d-[0-3]\d\b|\b(?:19|20)\d\d/[01]?\d/[0-3]?\d\b"
    r"|\b(?:19|20)\d\d年\d{1,2}月"
)


def in_ranges(ch, ranges):
    code = ord(ch)
    return any(lo <= code <= hi for lo, hi in ranges)


def rgb(colour):
    """#rgb, #rgba, #rrggbb, #rrggbbaa or a named colour -> "#rrggbb" (alpha dropped)."""
    colour = NAMED_VALUES.get(colour.lower(), colour).lower()
    digits = colour[1:]
    if len(digits) in (3, 4):
        digits = "".join(c * 2 for c in digits[:3])
    return "#" + digits[:6]


def func_rgb(name, args):
    """rgb()/rgba() with numbers -> "#rrggbb"; other colour functions -> None (always a problem)."""
    if name.lower() not in ("rgb", "rgba"):
        return None
    parts = re.split(r"[\s,/]+", args.strip())
    try:
        values = [
            round(float(p[:-1]) * 2.55) if p.endswith("%") else int(float(p)) for p in parts[:3]
        ]
    except ValueError:
        return None
    return "#" + "".join(f"{v:02x}" for v in values)


class Site:
    """The built site and the website's design-check.json."""

    def __init__(self, repo, config, site_dir):
        self.repo = repo
        self.config = config
        self.root = site_dir
        self.skip = config.get("skip", [])
        self.allowed = {rgb(c) for c in MONOTONE.values()}
        self.allowed |= {rgb(c) for c in config["palette"].values()}
        self.data_colours = {rgb(c) for c in config.get("data_colours", {}).get("colours", [])}
        self.hosts = set(config["hosts"])
        self.data_classes = set(config.get("data_classes", []))
        self.download_words = [w.lower() for w in config.get("download_words", ["Download"])]
        self.problems = {}

    def files(self, *suffixes):
        for path in sorted(self.root.rglob("*")):
            rel = path.relative_to(self.root).as_posix()
            if (
                path.suffix in suffixes
                and path.is_file()
                and not any(fnmatch.fnmatch(rel, g) for g in self.skip)
            ):
                yield rel, path

    def problem(self, rule, where, what):
        self.problems.setdefault(rule, []).append(f"{where}: {what}")

    # Colours, shadows, gradients and fonts in any text the site sends.

    def check_colours(self, where, text):
        for m in HEX.finditer(text):
            self.check_colour(where, m.group(0), rgb(m.group(0)))
        for m in FUNC_COLOUR.finditer(text):
            self.check_colour(where, m.group(0), func_rgb(m.group(1), m.group(2)))

    def check_named(self, where, text):
        for m in NAMED_RE.finditer(text):
            self.check_colour(
                where, m.group(0), rgb(NAMED_VALUES.get(m.group(0).lower(), "#000001"))
            )

    def check_colour(self, where, literal, value):
        if value not in self.allowed and value not in self.data_colours:
            self.problem("look-palette", where, f"colour {literal}")

    def check_decoration(self, where, text):
        for m in SHADOW.finditer(text):
            self.problem("look-no-shadow", where, m.group(0))
        for m in GRADIENT.finditer(text):
            self.problem("look-no-gradient", where, m.group(0).rstrip("( "))

    def check_characters(self, where, text, context=""):
        for ch in set(text):
            if in_ranges(ch, EMOJI_RANGES):
                self.problem("look-no-emoji", where, f"{ch!r} in {context or text.strip()[:60]!r}")
            elif in_ranges(ch, SYMBOL_RANGES):
                self.problem(
                    "look-symbols-svg",
                    where,
                    f"{ch} (U+{ord(ch):04X} {unicodedata.name(ch, '')}) in "
                    f"{context or text.strip()[:60]!r}",
                )

    # Stylesheets.

    def check_css(self, where, css):
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        self.check_decoration(where, css)
        font = self.config.get("font_source", {})
        sizes = self.config.get("font_sizes", {})
        for at_rules, selector, body in css_blocks(css):
            self.check_colours(where, body)
            for decl in body.split(";"):
                prop, _, value = decl.partition(":")
                prop = prop.strip().lower()
                if not prop.startswith("--"):
                    self.check_named(where, re.sub(r"url\([^)]*\)|[\"'][^\"']*[\"']", "", value))
                if prop in ("font", "font-family"):
                    v = value.strip().lower()
                    if not ("var(" in v or v.startswith(("inherit", "initial", "unset"))):
                        self.problem("look-one-font", where, f"{selector} {{{decl.strip()}}}")
                self.check_font_size(where, selector, prop, value, sizes)
                self.check_line_width(where, selector, prop, value)
                if prop == font.get("property") and not (where == font.get("file")):
                    self.problem(
                        "look-one-font", where, f"{prop} defined outside {font.get('file')}"
                    )
                if prop.startswith(("transition", "animation")) and value.strip().lower() not in (
                    "none",
                    "0s",
                    "0",
                ):
                    if not any(
                        "prefers-reduced-motion" in a and "no-preference" in a for a in at_rules
                    ):
                        self.problem(
                            "browser-motion-media",
                            where,
                            f"{selector} {{{decl.strip()}}} outside @media "
                            f"(prefers-reduced-motion: no-preference)",
                        )
                if (
                    prop == "overflow-wrap"
                    and re.search(r"(^|,)\s*(body|html|:root)\s*($|,)", selector)
                    and value.strip() in ("anywhere", "break-word")
                ):
                    self.wraps = True
            if ":hover" in selector and not any(
                re.search(r"hover\s*:\s*hover", a) for a in at_rules
            ):
                self.problem(
                    "browser-hover-media",
                    where,
                    f"{selector.strip()} outside @media (hover: hover)",
                )

    def check_font_size(self, where, selector, prop, value, sizes):
        """Every font size is one of the three size properties (font_sizes)."""
        tokens = sizes.get("properties", [])
        v = value.strip().lower()
        allowed = tuple(f"var({t})" for t in tokens)
        if prop == "font-size":
            if not (v.startswith(allowed) or v in ("inherit", "initial", "unset")):
                self.problem(
                    "look-three-sizes", where, f"{selector} {{font-size: {value.strip()}}}"
                )
        elif prop == "font":
            rest = v
            for a in allowed:
                rest = rest.replace(a, "")
            if FONT_SHORTHAND_SIZE.search(re.sub(r"var\([^)]*\)", "", rest)):
                self.problem("look-three-sizes", where, f"{selector} {{font: {value.strip()}}}")
        elif prop in tokens:
            if where != sizes.get("file"):
                self.problem(
                    "look-three-sizes", where, f"{prop} defined outside {sizes.get('file')}"
                )
            else:
                self.sizes_defined.add(prop)

    def check_line_width(self, where, selector, prop, value):
        """Every border and outline width is one of the two line width properties (line_widths):
        the border width, and the focus width for outlines in :focus rules."""
        widths = self.config.get("line_widths", {})
        tokens = {widths.get("border"), widths.get("focus")} - {None}
        if prop in tokens:
            if where != widths.get("file"):
                self.problem(
                    "look-line-widths", where, f"{prop} defined outside {widths.get('file')}"
                )
            else:
                self.line_widths_defined.add(prop)
            return
        if not BORDER_PROP.fullmatch(prop):
            return
        v = value.strip().lower()
        if v in ("0", "none", "inherit", "initial", "unset"):
            return
        focus = ":focus" in selector and prop.startswith("outline")
        token = widths.get("focus") if focus else widths.get("border")
        has_token = f"var({token})" in v
        rest = HEX.sub("", FUNC_COLOUR.sub("", v.replace(f"var({token})", "")))
        other = [t for t in tokens if f"var({t})" in rest]
        rest = re.sub(r"var\([^)]*\)", "", rest)
        numbers = [w for w in LINE_WIDTH.findall(rest) if not re.fullmatch(r"0+(\.0+)?[a-z%]*", w)]
        if prop.endswith("-width"):
            wrong = numbers or other or not has_token
        else:
            wrong = numbers or other or (LINE_STYLE.search(rest) and not has_token)
        if wrong:
            self.problem("look-line-widths", where, f"{selector} {{{prop}: {value.strip()}}}")

    # Scripts and drawings.

    def check_js(self, where, js):
        self.check_decoration(where, js)
        for m in re.finditer(r"([\"'`])((?:\\.|(?!\1).)*)\1", js):
            s = m.group(2)
            self.check_colours(where, s)
            self.check_characters(where, s)
        for m in FONT_SIZE_SCRIPT.finditer(js):
            if "var(--" not in m.group(1) and "inherit" not in m.group(1):
                self.problem("look-three-sizes", where, m.group(0).strip())
        for m in BORDER_SCRIPT.finditer(js):
            rest = re.sub(r"var\(--[\w-]+\)", "", m.group(2))
            if any(not re.fullmatch(r"0+", w) for w in LINE_WIDTH.findall(rest)):
                self.problem("look-line-widths", where, m.group(0).strip())
        for m in FONT_SCRIPT.finditer(js):
            value = (m.group(1) or "").strip()
            if not value or not re.match(r"[\w.]*(siteFont|getPropertyValue|font\b)", value):
                if "var(" not in value and "inherit" not in value:
                    self.problem("look-one-font", where, m.group(0).strip())

    def check_svg(self, where, svg):
        self.check_decoration(where, svg)
        parser = PageParser(self, where, svg_only=True)
        parser.feed(svg)

    # Pages.

    def check_page(self, where, page):
        self.check_decoration(where, page)
        parser = PageParser(self, where)
        parser.feed(page)
        parser.close()
        suffix = self.config.get("title_suffix")
        if suffix and not parser.title.rstrip().endswith(suffix):
            self.problem("text-title-suffix", where, f"title {parser.title.strip()!r}")

    def check_link(self, where, attrs):
        href = attrs.get("href", "")
        target = attrs.get("target")
        rel = set((attrs.get("rel") or "").split())
        parts = urlsplit(href)
        external = parts.scheme in ("http", "https") and parts.hostname not in self.hosts
        if external and not (target == "_blank" and {"noopener", "noreferrer"} <= rel):
            self.problem(
                "safe-external-links",
                where,
                f'{href} without target="_blank" rel="noopener noreferrer"',
            )
        if not external and target == "_blank":
            self.problem(
                "safe-external-links", where, f"{href} (inside the site or mailto) opens a new tab"
            )
        ref = self.config.get("profile_ref")
        if (
            ref
            and parts.hostname == "nguekwang.github.io"
            and parse_qs(parts.query).get("ref") != [ref]
        ):
            self.problem("text-profile-ref", where, f"{href} without ref={ref}")

    def check_label_text(self, where, tag, text):
        text = text.strip()
        if not text:
            return
        last_word = text.split()[-1]
        # An abbreviation of up to three lowercase letters ("г." for year, "et al.") is not a
        # full stop.
        abbreviation = re.fullmatch(r"[^\W\d_A-Z]{1,3}\.", last_word) and last_word[0].islower()
        if text[-1] in FULL_STOPS and not text.endswith("..") and not abbreviation:
            self.problem("text-no-punctuation", where, f"<{tag}> ends with a full stop: {text!r}")
        if tag not in TITLE_TAGS and any(c in COMMAS for c in text):
            self.problem("text-no-punctuation", where, f"<{tag}> holds a comma: {text!r}")

    # The repository's own rule files.

    def check_claude(self):
        claude = self.repo / ".claude"
        for path in sorted(claude.rglob("*")) if claude.is_dir() else []:
            if path.is_file() and path.suffix in (".md", ".json"):
                for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                    for m in DATE.finditer(line):
                        self.problem(
                            "claude-no-dates", f"{path.relative_to(self.repo)}:{n}", m.group(0)
                        )

    def run(self):
        self.wraps = False
        self.sizes_defined = set()
        self.line_widths_defined = set()
        for rel, path in self.files(".css"):
            self.check_css(rel, path.read_text(encoding="utf-8"))
        sizes = self.config.get("font_sizes", {})
        if len(sizes.get("properties", [])) != FONT_SIZE_COUNT:
            self.problem(
                "look-three-sizes",
                "design-check.json",
                f"font_sizes must name {FONT_SIZE_COUNT} properties (large headings, small "
                "headings, paragraph text)",
            )
        for prop in sorted(set(sizes.get("properties", [])) - self.sizes_defined):
            self.problem(
                "look-three-sizes", sizes.get("file", "stylesheets"), f"{prop} not defined"
            )
        widths = self.config.get("line_widths", {})
        if not (widths.get("border") and widths.get("focus")):
            self.problem(
                "look-line-widths",
                "design-check.json",
                "line_widths must name the stylesheet, the border width and the focus width",
            )
        for prop in sorted(
            {widths.get("border"), widths.get("focus")} - {None} - self.line_widths_defined
        ):
            self.problem(
                "look-line-widths", widths.get("file", "stylesheets"), f"{prop} not defined"
            )
        if not self.wraps:
            self.problem(
                "browser-wrap", "stylesheets", "no overflow-wrap: anywhere or break-word on body"
            )
        for rel, path in self.files(".js", ".mjs"):
            self.check_js(rel, path.read_text(encoding="utf-8"))
        for rel, path in self.files(".svg"):
            self.check_svg(rel, path.read_text(encoding="utf-8"))
        for rel, path in self.files(".html"):
            self.check_page(rel, path.read_text(encoding="utf-8"))
        self.check_claude()


def css_blocks(css):
    """Yield (enclosing at-rules, selector, declarations) for every block of a stylesheet."""
    stack, buffer = [], ""
    quote = None
    for ch in css:
        if quote:
            buffer += ch
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
            buffer += ch
        elif ch == "{":
            decls, _, prelude = buffer.rpartition(";")
            if decls.strip() and stack and not stack[-1].startswith("@"):
                yield [p for p in stack if p.startswith("@")], stack[-1], decls
            stack.append(prelude.strip())
            buffer = ""
        elif ch == "}":
            if stack:
                selector = stack.pop()
                if buffer.strip() and not selector.startswith("@"):
                    at_rules = [p for p in stack if p.startswith("@")]
                    # A nested rule (CSS nesting) sits under its parent's selector.
                    parents = [p for p in stack if not p.startswith("@")]
                    yield at_rules, " ".join(parents + [selector]), buffer
            buffer = ""
        else:
            buffer += ch


class PageParser(html.parser.HTMLParser):
    """Walks one page (or SVG drawing) and checks its elements and text."""

    def __init__(self, site, where, svg_only=False):
        super().__init__(convert_charrefs=True)
        self.site, self.where, self.svg_only = site, where, svg_only
        self.stack = []  # [tag, attrs, is_data, text parts, named by a descendant]
        self.title = ""

    def in_data(self):
        return any(entry[2] for entry in self.stack)

    def handle_starttag(self, tag, attr_list):
        attrs = {k: v or "" for k, v in attr_list}
        site, where = self.site, self.where
        for name, value in attrs.items():
            if name in COLOUR_ATTRS:
                site.check_colours(where, value)
                site.check_named(where, value)
            if name == "style":
                site.check_css(where, "x{" + value + "}")
            if name in ("font-family",) and "inherit" not in value:
                site.problem("look-one-font", where, f"<{tag} font-family={value!r}>")
        if self.svg_only:
            return
        if tag == "a" and "href" in attrs:
            site.check_link(where, attrs)
        is_data = bool(site.data_classes & set(attrs.get("class", "").split())) or self.in_data()
        if not is_data:
            for name in ("title", "aria-label", "placeholder", "alt"):
                if attrs.get(name):
                    site.check_characters(where, attrs[name], f"{tag} {name}={attrs[name]!r}")
            if attrs.get("placeholder"):
                site.check_label_text(where, f"{tag} placeholder", attrs["placeholder"])
        if attrs.get("aria-label") or attrs.get("alt"):
            for entry in self.stack:
                entry[4] = True
        if tag not in VOID_TAGS:
            self.stack.append([tag, attrs, is_data, [], False])

    def handle_startendtag(self, tag, attr_list):
        self.handle_starttag(tag, attr_list)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if not any(entry[0] == tag for entry in self.stack):
            return
        while self.stack:
            entry = self.stack.pop()
            text = "".join(entry[3])
            if self.stack:
                self.stack[-1][3].append(text)
            self.close_element(entry, text)
            if entry[0] == tag:
                break

    def close_element(self, entry, text):
        tag, attrs, is_data, _, named = entry
        site, where = self.site, self.where
        if self.svg_only:
            return
        if tag == "title" and not self.in_svg():
            self.title = text
        if tag == "style":
            site.check_css(where, text)
        if (
            tag in ("button", "a")
            and not text.strip()
            and not named
            and not (attrs.get("aria-label") or attrs.get("aria-labelledby"))
            and (tag == "button" or "href" in attrs)
            and "hidden" not in attrs  # a hidden control gets its text from a script
        ):
            site.problem(
                "use-icon-label",
                where,
                f"<{tag}> with no text and no aria-label"
                f" ({attrs.get('class') or attrs.get('id') or attrs.get('href', '')})",
            )
        if tag in ("button", "a"):
            words = site.download_words
            if any(w in text.lower() for w in words):
                site.problem(
                    "look-download-symbol", where, f"<{tag}> shows the text {text.strip()!r}"
                )

    def in_svg(self):
        return any(entry[0] == "svg" for entry in self.stack)

    def handle_data(self, data):
        if not self.stack:
            return
        self.stack[-1][3].append(data)
        if self.svg_only:
            return
        tags = [entry[0] for entry in self.stack]
        if any(t in SKIPPED_TEXT_TAGS for t in tags) or self.in_data() or not data.strip():
            return
        self.site.check_characters(self.where, data)
        # The innermost element that says whether this text is a label or a sentence.
        for tag in reversed(tags):
            if tag in SENTENCE_TAGS:
                return
            if tag in LABEL_TAGS:
                self.site.check_label_text(self.where, tag, data)
                return


def site_checks(repo, config, rules):
    """Each rule marked "site" names a check that exists, or says why the site has none."""
    failures, notes = {}, {}
    for rule in rules:
        if rule["check"] != "site":
            continue
        entry = config.get("site_checks", {}).get(rule["id"])
        if entry is None:
            failures[rule["id"]] = ["design-check.json names no check for it (site_checks)"]
        elif isinstance(entry, dict):
            notes[rule["id"]] = f"no check: {entry['why']}"
        else:
            paths = re.findall(r"[\w.-]+(?:/[\w.-]+)+", entry)
            missing = [p for p in paths if not (repo / p).exists()]
            if missing:
                failures[rule["id"]] = [f"{p} does not exist" for p in missing]
            notes[rule["id"]] = entry
    return failures, notes


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--site", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    rules = json.loads(RULES_FILE.read_text(encoding="utf-8"))["rules"]
    config = json.loads(args.config.read_text(encoding="utf-8"))
    site = Site(args.repo, config, args.site)
    site.run()
    failures, notes = site_checks(args.repo, config, rules)
    known = {r["id"] for r in rules}
    unknown = set(site.problems) - known
    if unknown:
        sys.exit(f"problems under rules that are not in design-rules.json: {sorted(unknown)}")

    lines = ["| Rule | Checked by | Result |", "| --- | --- | --- |"]
    details = []
    failed = 0
    for rule in rules:
        rid = rule["id"]
        problems = site.problems.get(rid, []) + failures.get(rid, [])
        if rule["check"] == "design_check":
            how = "design_check.py"
        elif rule["check"] == "site":
            how = notes.get(rid, "")
        else:
            how = f"not checked: {rule['why']}"
        result = (
            f"{len(problems)} problems" if problems else ("-" if rule["check"] == "none" else "ok")
        )
        lines.append(f"| `{rid}` {rule['rule']} | {how} | {result} |")
        if problems:
            failed += 1
            details.append(f"\n### {rid} ({len(problems)})\n")
            details += [f"- {p}" for p in problems[:SHOWN_PER_RULE]]
            if len(problems) > SHOWN_PER_RULE:
                details.append(f"- and {len(problems) - SHOWN_PER_RULE} more")
    summary = "## Design check\n\n" + "\n".join(lines) + "\n" + "\n".join(details) + "\n"
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "summary.md").write_text(summary, encoding="utf-8")
    (args.out / "problems.txt").write_text(
        "".join(f"{rid}: {p}\n" for rid in sorted(site.problems) for p in site.problems[rid]),
        encoding="utf-8",
    )
    for rid in sorted(site.problems) + sorted(failures):
        for p in (site.problems.get(rid, []) + failures.get(rid, []))[:SHOWN_PER_RULE]:
            print(f"{rid}: {p}")
    print(f"{failed} of {len(rules)} rules fail" if failed else "every checked rule passes")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
