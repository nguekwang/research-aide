# CLAUDE.md

Shared instructions for every repository of Matsuura Yoshihiro (the owner): the website, research tools and papers. Other repositories import them. Apart from shared GitHub Actions workflows (`.github/workflows/`) and the scripts they run (`tools/`), this repository holds no code.

## Principles

- **Only what was asked.** Do what the owner asked and nothing else: an explanation stops at the answer, and no text, placeholder or feature goes in that the owner did not ask for.
- **Security first.** When security and anything else pull apart, security wins; every protection the platform allows is on by default.
- **One rule, one place.** A rule that applies to more than one repository lives here, not in each repository. A repository keeps only its own rules.
- **The owner decides and reviews.** Every change, here too, goes through a pull request that the owner merges.
- **No specifications in README.** A `README.md` says only what the repository is and how to build, check and release it. How the product works (specifications, data model, pages, design) goes in `docs/`.
- **Nothing private.** These files are read in public repositories' sessions; write rules, never private facts.

## How other repositories use this

- Clone this repository next to the other one (same parent folder), and add one line to that repository's `CLAUDE.md`: `@../research-aide/.claude/common.md`.
- `templates/CLAUDE.md` is the starting `CLAUDE.md` for a new repository. Copy it as it is, including the fallback line that tells Claude to read the shared files itself if the import was skipped.
- In claude.ai cloud sessions, add `research-aide` to the project or environment so it is cloned next to the other repositories.

## Where the rules are

`.claude/common.md` imports every shared rule file in `.claude/rules/`:

- `instruction-files.md`: how CLAUDE.md and rule files are organized.
- `working-with-the-owner.md`: starting a task, asking questions, reporting.
- `only-what-was-asked.md`: do only what the owner asked; no unrequested pull requests, text, placeholders or features.
- `security-first.md`: security comes first in every repository; secrets, Actions permissions, dependencies.
- `git-and-prs.md`: branches, conflicts, checks, pull requests.
- `english-first.md`: which language each part of a repository is written in.
- `publishing.md`: what may be published.
- `titles.md`: the ` by yoshi` suffix on page titles.
- `profile-links.md`: the `?ref=` parameter on links to the personal site.
- `pr-previews.md`: a preview of the site on every pull request in website repositories, on Cloudflare Pages (`.github/workflows/cloudflare-previews.yml`) or on GitHub Pages under `/preview/` (`.github/workflows/pages-with-previews.yml`, which also publishes the live site).
- `languages.md`: every language shows the same thing; notation follows each language's official documents.
- `punctuation.md`: no punctuation in interface text that is not a sentence (footer lines, buttons, labels, headings).
- `web-browsers.md`: websites work in Chromium, Firefox and WebKit (Safari) on phones and computers.
- `no-guide.md`: every feature of a site or tool can be used from the first visit, without a guide, tour or help text.
- `browser-check.md`: the check every website runs for that in CI, and its setup (shared workflow `.github/workflows/browser-check.yml`).
- `design-check.md`: the owner's design rules as one checkable list (`tools/design-rules.json`), checked on every website by `tools/design_check.py` through the shared workflow `.github/workflows/design-check.yml`.
- `web-security.md`: escaping, no inline scripts or styles, links to other sites in a new tab, the policies every page carries, the headers to send where the host allows, no forms that send visitor data.
- `generated-values.md`: counts, lists and other values a rule can compute are built by CI, never written by hand.
- `readable-code.md`: one value, one place (no copies across files or languages), names by meaning, formatter, linter and a copy check in CI.
- `simple-structure.md`: keep every repository's structure as simple and loosely coupled as possible; parts depend on each other only through what they publish; no unused code.
- `mobile-apps.md`: iOS and Android apps are built from the site automatically, hold only what differs from it, and have no header (settings in a sidebar).

Shared skills, in `.claude/skills/` (each repository that uses one names its path in its own `CLAUDE.md`):

- `i18n/`: adding, changing or removing page or interface text in every language of a site.
