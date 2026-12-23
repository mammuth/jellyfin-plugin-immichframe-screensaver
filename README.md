# ImmichFrame Screensaver for Jellyfin

A Jellyfin server plugin that shows your [Immich](https://immich.app) photos, served by
[ImmichFrame](https://github.com/immichFrame/ImmichFrame), as the screensaver of the Jellyfin app on Android TV and
Fire TV. The app itself stays unmodified.

- Your photos instead of movie posters, optionally with date and city
- You choose which Jellyfin users see them; everyone else keeps the normal screensaver
- The ImmichFrame token stays on your server and is never sent to the TV
- Portrait photos are shown whole on a blurred background instead of being cropped
- If ImmichFrame is down, the normal screensaver comes back

> [!NOTE]
> **AI disclaimer:** this plugin is vibe coded with Claude Opus 5.6. It has an automated test against a real Jellyfin
> server and runs on my own setup, but have a look at the code before you trust it with your photos.

## Requirements

| | Version |
|---|---|
| Jellyfin server | 12.4 |
| Jellyfin app for Android TV / Fire TV | 0.20.3 or newer recommended, 0.20.0 minimum |
| ImmichFrame | tested with v1.0.40 |

App versions before 0.20.3 have a bug where the in-app screensaver
[stops starting after switching users](https://github.com/jellyfin/jellyfin-androidtv/pull/6090).

The Jellyfin **server** must be able to reach ImmichFrame. The TV doesn't need to.

## Installation

1. In Jellyfin, open **Dashboard → Plugins** and go to the plugin repositories (**Manage Repositories**).
2. Add a repository with any name and this URL:

   ```
   https://raw.githubusercontent.com/mammuth/jellyfin-plugin-immichframe-screensaver/main/manifest.json
   ```

3. Back in **Plugins**, open **ImmichFrame Screensaver** and install it.
4. Restart Jellyfin, then continue with the [setup](#setup).

Jellyfin installs new versions of the plugin automatically; they take effect after the next restart. To stay on your
version, set `autoUpdate` to `false` in the `meta.json` in the plugin's folder and restart Jellyfin.

To uninstall, use the uninstall button on the plugin's page and restart Jellyfin.

<details>
<summary>Manual installation</summary>

Download the zip from the [latest release](https://github.com/mammuth/jellyfin-plugin-immichframe-screensaver/releases/latest),
or run `./build.sh` (needs Docker and Python 3) and use the zip in `dist/`. Unpack it into its own folder in Jellyfin's
plugin folder and restart Jellyfin. Plugins installed this way don't update automatically.

Linux package (Debian, Ubuntu), run on the server:

```sh
sudo unzip immichframe-screensaver_*.zip -d "/var/lib/jellyfin/plugins/ImmichFrame Screensaver"
sudo chown -R jellyfin:jellyfin "/var/lib/jellyfin/plugins/ImmichFrame Screensaver"
sudo systemctl restart jellyfin
```

Docker, if your container is called `jellyfin`:

```sh
unzip immichframe-screensaver_*.zip -d "ImmichFrame Screensaver"
docker cp "ImmichFrame Screensaver" jellyfin:/config/plugins/
docker restart jellyfin
```

If the container runs as a non-root user, make sure that user owns the copied folder.

To uninstall, delete the folder and restart Jellyfin.

</details>

## Setup

1. In Jellyfin, open **Dashboard → Plugins → ImmichFrame Screensaver**.
2. Enter your ImmichFrame URL as you would in a browser. If you set an `AuthenticationSecret`, include it:
   `https://frame.example.com/?authsecret=YOUR_SECRET`
3. Tick the users who should see the photos, and save. **By default nobody does.**
4. On the TV, turn on the in-app screensaver in the Jellyfin app's screensaver settings.

Which photos are shown (albums, people, favorites, ...) is configured in ImmichFrame.

## How it works

The Android TV app has no plugin support and can't display a web page as screensaver. But its screensaver asks the
server for random movies and series with a backdrop image. The plugin recognizes exactly that request and answers it
with photos that look like movies to the app. When the app loads such a "backdrop", the plugin fetches the photo from
ImmichFrame and scales it for the TV. All other requests are left alone.

## Limitations

- 30 seconds per photo, the clock and the slow zoom are built into the app and can't be changed here.
- Videos are skipped.
- ImmichFrame's own look (weather, calendar, split view, ...) isn't shown, only the photos.
- The plugin relies on the exact request the app sends (checked for 0.20.0 to 0.20.3). If an app update changes it,
  the normal screensaver returns until the plugin is adapted.
- Other Jellyfin clients aren't supported.

## Privacy

- Everyone using a TV that is logged in as a ticked user sees the photos.
- Jellyfin serves images without a login. Photos therefore get random, unguessable IDs that change with every server
  restart. Anyone who has such an image URL can open it until then.
- The ImmichFrame URL, including the token, is stored in plain text in the plugin's configuration file on the server.

## Troubleshooting

**The screensaver doesn't start at all.** That's the app, not the plugin: update it to 0.20.3 or newer, or force-stop
and reopen it.

**Movie posters instead of photos.** Check that the TV is logged in as a ticked user, and that the Jellyfin server
itself can open the ImmichFrame URL. The plugin logs a warning when ImmichFrame isn't usable; Jellyfin's log level must
be `Warning` or lower to see it. The app loads its list in batches, so restart the app after changing settings.

## Development

```sh
./build.sh          # build into dist/
test/e2e.py         # about 10 seconds
test/e2e.py --keep  # keep the test server running to try the settings page (admin / test)
```

Both need Docker and Python 3. The test starts a real Jellyfin with the plugin and a mock ImmichFrame, then replays the
requests the TV app sends. It uses ports 8096 and 18099 on the host.

To release a version, set `version` in `meta.json` (`1.1.0.0`), commit, and push a matching tag (`v1.1.0`). The release
workflow runs the test, publishes the zip and adds the version to `manifest.json`.

For a new Jellyfin version, update the package versions in `src/Jellyfin.Plugin.ImmichFrame.csproj`, `targetAbi` in
`meta.json` and the image tag in `test/e2e.py`, then rebuild and run the test. If the app's request changed, adapt
`IsScreensaverQuery` in `src/ScreensaverFilter.cs`.

## License

The source code is [MIT](LICENSE) licensed. Compiled builds link against Jellyfin's GPLv3 libraries, so binaries are
covered by the [GPLv3](https://www.gnu.org/licenses/gpl-3.0.html).

This is an unofficial project, not affiliated with Jellyfin, Immich or ImmichFrame.
