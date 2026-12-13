"""Tests for tools/design_check.py: python3 -m unittest discover -s tools -p 'test_design*.py'."""

import json
import tempfile
import unittest
from pathlib import Path

import design_check

CONFIG = {
    "hosts": ["example.org"],
    "palette": {"primary": "#386e6d"},
    "title_suffix": " by yoshi",
    "profile_ref": "test",
    "font_source": {"file": "style.css", "property": "--font"},
    "font_sizes": {"file": "style.css", "properties": ["--size-l", "--size-m", "--size-s"]},
    "line_widths": {"file": "style.css", "border": "--line", "focus": "--ring"},
}


def check(files):
    """Run every design_check rule on a site made of files {path: text}; return the problems."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text, encoding="utf-8")
        site = design_check.Site(root, json.loads(json.dumps(CONFIG)), root)
        site.run()
        return site.problems


BASE_CSS = (
    ":root { --font: Arial; --size-l: 32px; --size-m: 20px; --size-s: 16px; --line: 1px; "
    "--ring: 2px; } "
    "body { overflow-wrap: anywhere; color: #000; font-size: var(--size-s); }"
)


class DesignCheck(unittest.TestCase):
    def test_clean_site_passes(self):
        page = (
            '<title>Home · Site by yoshi</title><a href="https://nguekwang.github.io/?ref=test" '
            'target="_blank" rel="noopener noreferrer">yoshi</a><a href="about/">About</a>'
            '<button aria-label="Close"><svg></svg></button>'
        )
        css = BASE_CSS + "@media (hover: hover) { a:hover { color: #386e6d80; } }"
        self.assertEqual(check({"style.css": css, "index.html": page}), {})

    def test_css_rules(self):
        css = BASE_CSS + (
            "a:hover { color: #123456; box-shadow: 0 0 1px #000; }"
            "p { transition: color 1s; background: linear-gradient(#fff, #000); }"
            "h1 { font-family: Georgia; }"
        )
        problems = check({"style.css": css})
        for rule in (
            "browser-hover-media",
            "look-palette",
            "look-no-shadow",
            "browser-motion-media",
            "look-no-gradient",
            "look-one-font",
        ):
            self.assertIn(rule, problems)

    def test_page_rules(self):
        page = (
            "<title>Home.</title><footer>All rights reserved.</footer>"
            '<input placeholder="Name, code">'
            '<a href="https://other.example/">Other ↗</a><a href="/x" target="_blank">x</a>'
            '<a href="https://nguekwang.github.io/" target="_blank" rel="noopener noreferrer">y</a>'
            "<button></button><a href=data.xml download>Download</a><h2>🤗 Models</h2>"
        )
        problems = check({"style.css": BASE_CSS, "index.html": page})
        for rule in (
            "text-title-suffix",
            "text-no-punctuation",
            "safe-external-links",
            "look-symbols-svg",
            "text-profile-ref",
            "use-icon-label",
            "look-download-symbol",
            "look-no-emoji",
        ):
            self.assertIn(rule, problems)
        self.assertEqual(len(problems["text-no-punctuation"]), 3)

    def test_abbreviation_and_quoted_names(self):
        page = "<title>Chol, Chontal · Site by yoshi</title><footer>декабрь 2026 г</footer>"
        page += "<footer>Обновлено: декабрь 2026 г.</footer>"
        problems = check({"style.css": BASE_CSS, "index.html": page})
        self.assertNotIn("text-no-punctuation", problems)

    def test_missing_wrap(self):
        self.assertIn("browser-wrap", check({"style.css": ":root { --font: Arial; }"}))

    def test_three_font_sizes(self):
        css = BASE_CSS + (
            "h1 { font-size: var(--size-l); } p { font-size: inherit; } h2 { font-size: 18px; } "
            "h3 { font: 700 1.2em/1 var(--font); } h4 { font: var(--size-m)/1.1 var(--font); } "
            "@media (max-width: 700px) { h1 { font-size: clamp(20px, 4vw, 30px); } }"
        )
        js = "el.style.fontSize = '12px'; other.style.fontSize = 'var(--size-s)';"
        problems = check({"style.css": css, "a.css": ":root { --size-s: 14px; }", "a.js": js})
        found = problems["look-three-sizes"]
        self.assertEqual(len(found), 5, found)
        self.assertTrue(any("--size-s defined outside" in p for p in found))

    def test_line_widths(self):
        css = BASE_CSS + (
            "a { border: var(--line) solid #000; outline: var(--line) solid #000; } "
            "b { border: 0; border-top: none; outline: none; "
            "border-inline-start-width: var(--line); } "
            "i { border: calc(var(--line) * var(--grow)) dashed var(--muted); "
            "outline-offset: 2px; } "
            "u { border-radius: 5px; border-top-style: dashed; border-color: #000; } "
            "a:focus-visible { outline: var(--ring) solid #000; border: var(--line) solid; } "
            "p { border: 1px solid #000; } q { outline: 3px solid #000; } "
            "s { border-bottom: solid #000; } em { border-width: thin; } "
            "dl { border-inline-start: 2px solid var(--line-colour); } "
            "dt { outline: var(--ring) solid #000; } "
            "dd:focus-visible { outline: var(--line) solid; }"
        )
        js = "el.style.border = 'var(--line) solid'; other.style.outlineWidth = '2px';"
        problems = check({"style.css": css, "a.css": ":root { --line: 2px; }", "a.js": js})
        found = problems["look-line-widths"]
        self.assertEqual(len(found), 9, found)
        self.assertTrue(any("--line defined outside" in p for p in found))

    def test_line_widths_must_be_defined(self):
        site_css = (
            ":root { --font: Arial; --size-l: 32px; --size-m: 20px; --size-s: 16px; "
            "--line: 1px; } "
            "body { overflow-wrap: anywhere; }"
        )
        self.assertEqual(
            check({"style.css": site_css})["look-line-widths"], ["style.css: --ring not defined"]
        )

    def test_font_sizes_must_be_three_and_defined(self):
        site_css = (
            ":root { --font: Arial; --size-l: 32px; --line: 1px; --ring: 2px; } "
            "body { overflow-wrap: anywhere; }"
        )
        found = check({"style.css": site_css})["look-three-sizes"]
        self.assertEqual(
            sorted(found), ["style.css: --size-m not defined", "style.css: --size-s not defined"]
        )


if __name__ == "__main__":
    unittest.main()
