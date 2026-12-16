<p align="center">
  <img src="frontend/public/klm-logo.png" alt="Kodi Library Manager logo" width="160">
</p>

<h1 align="center">Kodi Library Manager</h1>

<p align="center">A browser-based catalog for a Kodi library on a home server or NAS.</p>

<p align="center"><a href="README.md">Документация на русском</a></p>

Kodi Library Manager (KLM) reads Kodi's video library from MariaDB and keeps a local snapshot in SQLite. Use it to compare media quality, find likely duplicate entries, and keep a catalog of dubbed audio tracks. You can browse the saved library while Kodi is unavailable. Audio edits in KLM are stored locally.

## What you can do

- Browse movies, TV shows, and collections as tables or a poster wall. Each section remembers its view and poster size.
- Search titles and filter by resolution, HDR format, video codec, year, and genre. Dedicated sections show in-progress titles, recent additions, anime, and animation.
- Find likely duplicates in the main movie and TV catalogs. KLM compares metadata such as Kodi identifiers, titles, release years, and available artwork, then groups likely matches for review.
- Review library totals, ratings, playback status, and video and audio formats. The replacement list highlights low resolution, obsolete video codecs, and missing technical metadata.
- Add, rename, and reorder dubs manually or review names found in media files. TV dubs are tracked per season, and film dubs per title.
- Switch between Russian and English, choose light, dark, or system appearance, and read the release history in either language.

## Screenshots

| Screen | Dark theme | Light theme |
| --- | --- | --- |
| Dashboard and library overview | ![Dashboard in dark theme](docs/screenshots/dashboard-dark.jpg) | ![Dashboard in light theme](docs/screenshots/dashboard-light.jpg) |
| Movie catalog in poster wall view | ![Poster wall in dark theme](docs/screenshots/poster-wall-dark.jpg) | ![Poster wall in light theme](docs/screenshots/poster-wall-light.jpg) |
| Collection with a table of movies | ![Collection in dark theme](docs/screenshots/collection-dark.jpg) | ![Collection in light theme](docs/screenshots/collection-light.jpg) |

## Install on a NAS or home server

You need Docker with Compose and network access to the MariaDB database used by Kodi. Use an account with read access to that database.

1. Download and unpack the LIGHT ZIP from [GitHub Releases](https://github.com/Saurjke/kodi-library-manager/releases). The ZIP includes the production frontend.
2. If you need to configure the KLM server, copy `.env.example` to `.env`. You can configure the Kodi database from the web interface after startup.
3. KLM binds to `127.0.0.1:8080` on the server by default. To use it from another device on a trusted LAN, set `KLM_BIND_IP` to the NAS's LAN address. Start the services from the project directory.

   ```sh
   docker compose up -d --build
   docker compose ps
   ```

4. Open port `8080` on the configured address and follow the setup guide. Choose **Sync** after connecting to populate the local catalog.

Keep this service on a trusted network. For remote use, put it behind a VPN or an authenticated HTTPS reverse proxy that protects both the site and `/api/`. When the proxy runs on the NAS, keep the loopback binding and forward the original `Host` and request scheme via `X-Forwarded-Proto`. For Docker Engine versions before 28.0.0, verify that other devices on the LAN cannot reach ports intended to remain local. See [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/).

KLM includes its standard badges and three light-theme FR Badges packs: Black & White, Pastel, and Light. Place any optional dark-theme FR Badges packs in `frontend/public/badges/`. The bundled assets are provided under the [MIT license](frontend/public/badge-packs/FR-BADGES-LICENSE.txt).

### Upgrade and roll back

1. Stop the old deployment with `docker compose stop`. Keep that directory as a backup, including `.env`, the complete `storage/` directory, and any optional badge assets.
2. Unpack the new release into a separate directory and copy the saved settings and data into it. If you use an additional Compose file for media mounts, carry over its configuration and keep using it when running Compose commands.
3. Run `docker compose down` from the old directory and `docker compose up -d --build` from the new one. Check `docker compose ps`, open the catalog, and confirm synchronization works.

To roll back, stop the new deployment and start the old one from the backup directory. Changes made after the upgrade stay in the new directory's data.

## Kodi connection

On first launch without Kodi database settings, the setup guide asks for the server address, port, database name, username, and password. You can set this up later in Settings → Kodi connection. KLM can start and browse its local catalog while Kodi is offline. Run Sync after connecting to import the library.

Settings saved in the browser interface apply to the KLM server and take precedence over Kodi settings in `.env`. KLM stores them beside its local SQLite database in `kodi-connection.json`. Include it in private backups of `storage`. Running without a `.env` file uses Docker Compose 2.24 or later.

## Russian and English titles

Use **Refresh data** on the dashboard to look up missing titles in [Wikidata](https://www.wikidata.org/) using TMDB or IMDb IDs from Kodi. Once the refresh finishes, media detail pages display the available Russian or English subtitle immediately.

The background request sends only identifiers, and results are stored locally. Set `KLM_WIKIDATA_ENABLED=false` in `.env` to disable external lookups while keeping saved titles. A TMDB token is unnecessary.

## Artwork cache

KLM saves posters, backdrops and episode thumbnails as WebP files in `storage/images/artwork` when you browse the catalog. The cache has a 512 MiB storage budget. Saved artwork works offline. After a sync, KLM checks a changed Kodi artwork URL the next time it is requested. If the URL stays the same, KLM serves the saved copy and checks for updates in the background on the first request after a day.

KLM requests smaller TMDB images for catalog cards. If the server has no saved copy and cannot fetch an image within one second, the browser may contact `image.tmdb.org` directly. Offline access requires at least one successful server download.

## Scan audio tracks

1. Sync the library, then open **Audio track scan** from the dashboard. KLM discovers NFS paths already present in Kodi's catalog.
2. Select the folders you want to scan. Use the edit action to narrow a source to a subfolder, or import the `video` section from Kodi's `sources.xml` to use your defined source names and paths. You can also add a catalog path manually.
3. Start the scan and open a folder to see progress and elapsed time.
4. KLM saves confirmed dubbings automatically when the scan finishes. Open each folder to review its saved dubbings and problem files. An incomplete season keeps its earlier dubbings, and stopping a scan leaves the catalog unchanged.

KLM uses `ffprobe` to read audio metadata. The scanner compares file metadata to reuse cached results for unchanged files. A file that is missing on disk but still listed by Kodi appears in the report. Clean the Kodi library and sync KLM to refresh the catalog. Back up `storage/` to retain the reports, imported dubs, and manual entries.

### NFS and local media mounts

Direct NFS reads use the standard Compose setup. The NAS must allow the KLM container to read the relevant NFS exports. A read-only local mount is also available for SMB paths, hostname-based paths, supported Blu-ray playlists, and files that hit the direct NFS read limit.

If the host directory `/volume1/media` contains `series` and `movies`, the corresponding configuration looks like this:

```dotenv
KLM_MEDIA_DIR=/volume1/media
KLM_AUDIO_SOURCES='[{"name":"TV shows","kodi":"nfs://nas.local/series/","folder":"series"},{"name":"Movies","kodi":"smb://nas.local/movies/","folder":"movies"}]'
```

Use the Compose override when starting or upgrading the mount-based setup.

```sh
docker compose -f docker-compose.yml -f docker-compose.audio-scan.yml up -d --build
```

For media on separate volumes, use separate read-only mounts under `/media/klm`. The `folder` values in `KLM_AUDIO_SOURCES` are relative to that directory.

```yaml
services:
  backend:
    volumes:
      - /volume1/video/series:/media/klm/series:ro
      - /volume2/video/movies:/media/klm/movies:ro
```

For Blu-ray, use a selected `BDMV/PLAYLIST/*.mpls` file from an unpacked disc with Blu-ray support in `ffprobe`. ISO files and BDMV paths without a selected playlist appear in the report for manual review.

## Build from source

Use Node.js 22.12 or later in the 22.x series. Prepare `.env` as described above, then build the frontend before starting Compose.

```sh
cd frontend
npm ci
npm run typecheck
npm run build
cd ..
docker compose up -d --build
```

The backend targets Python 3.13. Its tests use temporary SQLite data. Run from `backend/`:

```sh
python -m pip install -r requirements.txt pytest httpx2
KODI_DB_HOST=localhost KODI_DB_USER=test KODI_DB_PASSWORD=test SQLITE_DATABASE=:memory: python -m pytest -q
```

| Path | Contents |
| --- | --- |
| `frontend/` | Vue 3, TypeScript, Vite, and Nginx configuration |
| `backend/` | FastAPI, MariaDB and SQLite access, scanner, and backend tests |
| `storage/` | Persistent local library, reports, and cache |
| `docs/` | Project development notes |

`/api/health` checks the local SQLite store. `/api/system/status` reports Kodi connectivity. If a sync fails, inspect `docker compose logs backend`.

## History and feedback

Read the changelog in [English](CHANGELOG.en.md) or [Russian](CHANGELOG.md). The repository includes the [Lucide](frontend/LUCIDE-LICENSE.txt) and [Inter](frontend/public/INTER-LICENSE.txt) license notices.

When reporting a problem, include your KLM and Kodi versions, what you expected, and the steps to reproduce it. For a visual issue, include the screen size, theme, and a screenshot. Remove credentials, private server addresses, and personal media paths from logs before sharing them.
