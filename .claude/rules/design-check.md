# Design check (website repositories)

The owner's rule: CI checks every website against the owner's design rules, one checkable rule for each rule of the design skills, so a pull request that breaks one cannot pass.

## The rule list

- `tools/design-rules.json` is the one list: each rule has an `id`, the skill and section it comes from, the rule in one sentence, and how it is checked:
  - `design_check`: `tools/design_check.py` checks it on the built pages, stylesheets, scripts and SVG drawings, and on the repository's `.claude/`.
  - `site`: the website checks it with a check of its own (security policy, interface text in every language, components, one value in one place, the browser check), named in its `design-check.json`.
  - `none`: a machine cannot decide it; `why` says why. Reviewed by eye before a pull request.
- A new rule in a design skill gets an entry here in the same pull request that changes the skill's repository rules, and a check when one is possible. Never mark a checkable rule `none` to make a site pass.
- A check that a website already has for a `design_check` rule is removed from the website, so each rule is checked in one place.

## Each website

- `design-check.json` at the repository root: `hosts` (the site's own hosts; links elsewhere must open in a new tab), `palette` (`primary`, and `secondary` where the site has one; white, black and `#666666` are always allowed), `title_suffix` and `profile_ref` (`null` on the personal site), `font_source` (the stylesheet and custom property that hold the one font stack), `font_sizes` (the stylesheet and the three custom properties for large headings, small headings and paragraph text, the only font sizes the site uses), `line_widths` (the stylesheet and two custom properties: `border`, the width of every border and outline, and `focus`, the width of the keyboard focus outline), and `site_checks` (for every `site` rule, the file that checks it, or `{"why": "<reason>"}` when the site has no check for it: the rule does not apply there, or the check is still to be written).
- Optional: `data_colours` (colours that tell data values apart, with `why`; the owner approves each), `data_classes` (classes of elements whose text is quoted data, left out of the text rules), `skip` (globs of data files under the site directory that are not interface), `download_words`.
- `.github/workflows/design.yml`:

```yaml
name: design
on:
  pull_request:
  workflow_dispatch:
permissions:
  contents: read
jobs:
  design:
    uses: nguekwang/research-aide/.github/workflows/design-check.yml@main
    with:
      build: <commands that build the site>
      site-dir: <build output directory>
```

- Fix the page, style or script when the check fails. Never add a colour, class or skip pattern to `design-check.json` to make it pass without the owner's approval.
