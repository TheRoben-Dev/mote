# Changelog

## 0.1.5 (2026-12-31)

- Websites that Caddy serves on your server show up by themselves, with a name and an icon.
- A website whose container was deleted leaves the page after ten minutes. One that is only stopped or crashed still shows as down.
- `hide = yes` in services.ini leaves a website off the page.

## 0.1.4 (2026-12-31)

- Bump the web group across 1 directory with 2 updates (#13)

## 0.1.3 (2026-12-25)

- Settings can ask for a sign-in. Everyone else is a guest, and search, websites, downloads and the library never ask.
- `motectl login` sets up a login server of your own (Authelia) for it, which your other websites can use later. Nothing changes until you turn it on.
- Article titles show up faster while you type, because Kiwix is asked once instead of twice.

## 0.1.2 (2026-12-23)

- The home page is now a start page: Mote, the search box, shortcuts to all your websites, and downloads for the device you're on.
- Services are now called websites. Each one shows its own icon, which your server fetches from the website itself, and opens with one click.
- Searching the full Wikipedia no longer fails when there are a thousand results or more.
- `icon` in services.ini sets another picture for a website.
- Everything is a size smaller on computers, handhelds and TVs, so more fits on the screen. Phones and tablets stay as they were.
- The dots around Mote that aren't lit are no longer drawn, so the square it lives in can't be seen.
- The deploy docs warn that Caddy and Tailscale Serve can't share port 443.

## 0.1.1 (2026-12-23)

- Filling the mirror for the first time no longer runs into GitHub's hourly limit. Checksum files now come from the same address as the downloads.
- New app: Dynamic Isle.
- The installer takes `y` as an answer for the library folder.

## 0.1.0 (2026-12-23)

The first version.

- A store for every app: downloads for the device you're on, older versions, one-line installs for Linux, and release notes.
- New releases on GitHub show up by themselves, and their files are kept on your server: the newest version and two older ones.
- A page for your services, with their status.
- One search for apps, services, your own documents and an offline Wikipedia, with a reader for its articles.
- Updates itself, and goes back to the old version when a new one doesn't work.
