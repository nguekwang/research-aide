# Mobile apps

The owner's rules for the iOS and Android apps of any site of theirs (for Lang Log, the repositories `lang-log/lang-log-ios` and `lang-log/lang-log-android`).

## Made from the site

- The site is the one source. Developing the site makes the apps: a change merged into the site's `main` starts a workflow that builds both apps from that commit, with no step by hand.
- The conversion is the shared workflow `.github/workflows/mobile-apps.yml` here, with `tools/mobile_app.py` and the files in `tools/mobile-app/`. The site's own workflow calls it and passes only what differs for that site (files to leave out, such as the site's own `404.html`; where its header and settings are).
- An app repository is public, so its builds run free on GitHub Actions, and holds only the native code that wraps the site (Kotlin for Android, Swift for iOS). Never copy the site's pages, text, styles or scripts into it; the build takes them from the site.
- A feature or a fix that is not about the app itself goes into the site, never into one app.

## Layout

- No header in the apps. Theme, language and every other setting go in a sidebar that opens from a menu button floating over the page.
