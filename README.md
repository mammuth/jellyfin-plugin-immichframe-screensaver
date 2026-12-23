# Jellyfin ImmichFrame Screensaver

Shows ImmichFrame photos in the screensaver of the unmodified Jellyfin Android TV / Fire TV app.

## How it works

The app has no plugin support and cannot show a URL. Its screensaver asks the server for random movie/series
backdrops. This server plugin answers exactly that query with ImmichFrame photos posing as movies, and serves their
images. If ImmichFrame is unreachable or empty, you get the normal movie screensaver.

- The ImmichFrame token stays on the server (plain text in the plugin's config XML, like other Jellyfin plugin settings).
- Only ticked Jellyfin users get photos. Default: nobody.
- Jellyfin's image URLs need no login, so photos use random ids that change on every Jellyfin restart.
- Portrait photos are shown whole on a blurred background; landscape photos fill the screen.

Limits: 30 s per photo, clock and slow zoom come from the app and cannot be changed here. Videos are skipped.
Needs app 0.20.0 or newer (older ones report another client name). Use 0.20.3+: before that, the app's in-app
screensaver stops starting after switching users or leaving the app (jellyfin-androidtv #6090).
The plugin depends on the app's query (same in 0.20.0 to 0.20.3); if an app update changes it, the normal
screensaver comes back and `IsScreensaverQuery` in `src/ScreensaverFilter.cs` needs an update.

## Build and test

    ./build.sh      # needs docker only; output in dist/
    test/e2e.py     # real Jellyfin 12.4 container + mock ImmichFrame, ~10 s

## Install

1. Copy `dist/ImmichFrame Screensaver_1.0.0.0/` to `/var/lib/jellyfin/plugins/`, owner `jellyfin:jellyfin`.
2. Restart Jellyfin.
3. Dashboard → Plugins → ImmichFrame Screensaver: enter the URL including `?authsecret=...`, tick users, save.
4. In the TV app: Settings → Screensaver → in-app screensaver on.

Built for Jellyfin 12.4 (`targetAbi` in `meta.json`). On a Jellyfin minor update: bump the package versions in the
`.csproj`, rebuild, rerun the test. Uninstall: delete the folder and restart Jellyfin.
# jellyfin-plugin-immichframe-screensaver
