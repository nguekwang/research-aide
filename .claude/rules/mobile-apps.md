# Mobile apps

The owner's rules for the iOS and Android apps of any site of theirs (for Lang Log, the repositories `lang-log-ios` and `lang-log-android`).

## Made from the site

- The site is the one source. Developing the site makes the apps: a change merged into the site's `main` starts a workflow that builds both apps from that commit, with no step by hand.
- An app repository holds only what differs from the site (for example, the site's own `404.html` is left out, and the header is replaced as below) and the native code that wraps it. Never copy the site's pages, text, styles or scripts into an app repository; the build takes them from the site.
- A feature or a fix that is not about the app itself goes into the site, never into one app.

## Layout

- No header in the apps. Theme, language and every other setting go in a sidebar that opens from a menu button floating over the page.
