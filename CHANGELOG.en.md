# Kodi Library Manager changelog

All project changes, with the newest release first.

## v1.19.12 — Choosing a Kodi video database

- The setup guide always shows the database name field. Select a detected database to fill it in or type a custom name.

## v1.19.11 — First-time Kodi setup

- The three-step guide finds available video databases and lets you start a sync after connecting.

## v1.19.10 — Kodi connection and NFS scanning

- Sync handles differences in HDR and season descriptions across Kodi 20, 21 and 22 databases.
- Leave the database name blank to find available MyVideos databases. Once verified, the new connection takes effect without a restart.
- The scanner tries NFSv4 if NFSv3 fails. The report distinguishes permission, network and file path errors.

## v1.19.9 — One filter for duplicates

- The Duplicates filter shows Kodi versions and likely duplicate entries. Open a movie to view its versions.

## v1.19.8 — Animation chart and movie tables

- The Animation / anime chart is hidden when both sections are disabled.
- Movie tables no longer show version badges or duplicate filenames.

## v1.19.7 — Disabled buttons

- Disabled buttons have an outline along the outer edge. Button height stays the same when availability changes.

## v1.19.6 — Button height

- Scan header buttons, scan report tabs and the Sync button now share a height of 40 pixels.

## v1.19.5 — Scan modes and release year navigation

- Quick check and Full scan are available at the top of the folder list and of each folder page. Problem files appear under Needs attention.
- When smart filters are off, the two remaining rating charts fill the section.
- Selecting a decade in the Release years chart opens the movie catalog filtered to that period.

## v1.19.4 — Audio scans by folder

- The audio scan page now lists folders only. Open a folder to see progress, detected dubbings and skipped files.
- After a multi-folder scan, the change counts reflect only the folder you open.

## v1.19.3 — Audio scan history

- The local build separated results and history into tabs and grouped scans by date.

## v1.19.2 — Poster loading

- KLM requests smaller TMDB posters and shows saved images during background updates.
- When the server is slow, the browser can fetch a poster directly from TMDB. Temporary failures trigger automatic retries.

## v1.19.1 — Local artwork and audio scan reports

- KLM stores catalog artwork on the server and refreshes it when the image changes in Kodi.
- Tabs switch between folders and scan history. Results appear directly on the page.
- Sidebar utility icons use the main accent color, and dropdown options show a pointer cursor.
- Removed the divider between the database name and username in Kodi settings.

## v1.19.0 — Dashboard and catalog performance

- The dashboard reuses statistics until the local database changes. Kodi connection status is checked separately.
- Movie and series lists load faster, including searches by primary and alternate titles.
- Audio statistics, season quality and replacement candidates are calculated faster.

## v1.18.2 — Settings layout

- A divider separates server settings from the database account fields.
- The Scan for dubs toggle moved to the Home settings.

## v1.18.1 — Connection form and tooltips

- Username and password share one row on wide screens. A mask indicates a saved password.
- Settings and history icons match the sidebar. Tooltips use their rendered width to stay inside the window.

## v1.18.0 — Kodi connection settings

- Check and save the Kodi database connection in Settings. A setup guide opens on first launch without connection details.
- Hide dub scanning independently of viewing and editing dubs.
- Settings and release history now open from two icon buttons in the sidebar.

## v1.17.1 — Updated dialogs

- All dialogs keep the heading and footer in view as you scroll. The primary action is on the right.
- Filters now have a Cancel button. Page controls and Close appear in the footer of audio scan reports.

## v1.17.0 — KLM settings

- Open Settings in the sidebar to choose a theme, language and badge style, and customize the dashboard and smart filters.
- In Catalog, turn off dubs or automatic movie grouping. Preferences are saved in this browser.
- Icon credits moved to About.

## v1.16.17 — Collection sorting and season quality

- In wall and table views, sort collections by title, movie count or most recent addition. Collection navigation follows the selected order.
- The season picker shows the dub count and video quality. For mixed resolutions, the badge shows the available format closest to the average episode height.
- Shows with different season resolutions now display MIXED in the header just like in the catalog.

## v1.16.16 — Movie editions and duplicates

- Different files with matching IMDb or TMDB IDs can now appear as versions of one movie. Duplicates still lists each file separately.
- Version labels reflect resolution, HDR and edition details. The versions button is below the poster and container badges match the other format badges.
- In wall view, clear Duplicates beside the sort controls without resetting other filters.

## v1.16.15 — Movie versions in newer Kodi databases

- KLM now handles the version codes introduced in Kodi database schema 134. Select Sync after updating to import missing files.
- The Versions filter shows movies with multiple editions. Open a poster or table row to compare files.
- Watching and New use the most recently played or added version. Duplicates opens each file separately.

## v1.16.14 — Kodi movie versions

- Sync now imports additional movie versions with their file paths, video formats and audio tracks. Select Sync after updating.
- A badge on posters and in tables shows how many versions are available. Open a movie to compare editions and choose a file.
- The Duplicates filter lists each version separately. Collections count the movie once.

## v1.16.13 — Library reliability and performance

- Movie and TV show details now open when only Kodi supplies the original title.
- Sync writes data in batches. The catalog loads dub counts and episode details for a whole page at once.
- The overview uses the newer snapshot when one of the requests fails.
- Release history loads on demand. Nginx compresses scripts and styles and allows browsers to cache hashed assets.
- The poster processing library has been updated. The audio scanner receives only the system settings it needs.

## v1.16.12 — Counters, tooltips, and alternate titles

- All eight overview counters load from SQLite independently of the charts and the Kodi connection.
- The last sync date and time now roll into place with Odometer.
- The donut chart uses translucent gradients and outlines. Tooltips share the same style across the app.
- A detail page can show the Kodi original title when a Russian main title has no English match in Wikidata.

## v1.16.11 — Faster dashboard loading

- Counters and charts load from local SQLite. The Kodi connection and live counts are fetched in parallel.
- Movie, TV show, and collection lists load when the corresponding section or detail is opened.

## v1.16.10 — Three rating charts

- Movies, TV shows, and animation have separate rating charts. Each starts at its first populated range and has its own count scale.

## v1.16.9 — Audio and video codec charts

- Four charts show the most frequent values. The Other button lists the remaining entries, including rare video codecs.
- Translucent tooltips show the full label and count.

## v1.16.8 — New library charts

- Dashboard charts use Apache ECharts, one of the engines behind EvilCharts. Bars grow from the axis, the ring sweeps into view, and calendar cells appear in sequence.
- Ratings are grouped into one comparison chart with a shared scale and category toggles.

## v1.16.7 — Animated summary and filter counts

- Odometer now animates the Kodi and local movie counts and the counts on Replacement Candidates filters.

## v1.16.6 — Animated library counters

- Library Overview counters roll into place when the cards first come into view and when values update.

## v1.16.5 — Backend startup on NAS

- Restoring file stamps from scan history is faster during startup.
- Docker allows more time for backend startup and still verifies catalog readiness before starting the frontend.

## v1.16.4 — Posters and audio scan reports

- Catalog posters appear after decoding. Loaded posters no longer keep transforms that could leave their images blank during scrolling.
- Select or clear all available scan folders and view the result of a scan from the folders page.
- Scan history shows the date, status, and processed file count. Folder paths link to matching folders.

## v1.16.3 — Collection list scrolling

- The collection list table scrolls with the page. Row animations no longer introduce an inner vertical scrollbar.

## v1.16.2 — Dashboard scroll animations

- Dashboard summaries, server cards, replacement candidates, and charts fade and slide into view when scrolling in either direction.

## v1.16.1 — Search by alternate titles

- Movie and TV searches match primary and original Kodi titles as well as saved translations.
- The poster wall sort menu uses the same button style as Filters.

## v1.16.0 — Dubbing controls and light-theme badge packs

- The dubbing edit button sits next to the tabs. A help icon explains how to reorder dubbings.
- Controls and media metadata use KLM's styled tooltips.
- The light theme includes the Black & White, Pastel, and Light FR Badges packs. Each theme remembers its own choice.

## v1.15.0 — Automatic dubbing updates and dashboard navigation

- Scans save confirmed dubbings automatically. Problem files remain in the report.
- Back returns directly to the dashboard section from media details and filters opened there.
- Scan guides explain automatic updates, and dubbing editing uses a compact icon button.

## v1.14.1 — Dashboard layout and quick WALL filter reset

- The candidate count sits beside the heading. The media switch is on the right and reason filters stay on the left.
- The library composition ring has touching segments and a wider legend.
- WALL view can clear applied filters with a button next to Filters.
- Resolution and HDR charts show a pointer cursor. Clicking an HDR segment opens the corresponding catalog filter.

## v1.14.0 — Replacement candidates for movies and shows

- The replacement queue now includes movies and shows using Blu-ray BDMV folders, MP4, or legacy containers.
- The list shows the number of affected episodes and can be filtered by media type and reason.
- Audio scanning uses higher-contrast counters and dates. Keyboard focus has a shared blue outline.
- Catalogs share a view switch, and dialogs and secondary buttons use consistent styles.

## v1.13.0 — Library composition and responsive dashboard

- Library composition uses a doughnut chart with a legend, count, and share for each category.
- HDR and Dolby Vision segments use colored outlines and translucent fills to match the resolution chart.
- Technology and infrastructure cards rearrange their details to fit. The toolbar caption uses the same color as the overview subtitle.
- WALL sorting is labeled “By dub count.” The dropdown chevron matches the text color and rotates when opened.

## v1.12.9 — Collection navigation, sorting, and series runtimes

- Browse previous and next collections in list order, including search results.
- Each catalog section remembers its own sort field and direction.
- Series headers show the combined episode runtime. Movie headers separate the runtime from the container format.
- Audio scan guides are brighter in both themes. File counts and scan dates have new colors in the light theme.
- Disabled buttons use a shared neutral palette in both themes.
- Release history uses the Change badge for updates to existing behavior.

## v1.12.8 — Audio scan guidance

- Suggested audio track name comparisons appear in an icon tooltip.
- The audio scan and folder pages explain scanning, caching, and applying results.

## v1.12.7 — Episode synchronization fix

- Episode runtimes are read from Kodi metadata without extra video-stream subqueries.
- Missing or invalid runtimes no longer interrupt library synchronization.

## v1.12.6 — Age ratings and episode details

- RUS uses KLM’s numeric age scale, including PG → 6+. ENG displays Kodi’s original rating code.
- Collection backdrops use the same 8 px blur as movie and series details.
- The Seasons tab uses the same icon as the header. Each episode displays its premiere date and runtime next to the rating.

## v1.12.5 — Collection scrolling and age ratings

- Collection movie tables scroll with the page. Horizontal scrolling remains available on narrow screens.
- Refresh data completes the title check immediately when all lookup results are already cached.
- Age ratings appear as a number with a plus sign between the rating and the release year.

## v1.12.4 — Media details and clearing search

- Media detail backdrop blur increased to 8 px. Synopses return to 14 px, with additional space below alternate titles.
- Media details add dividers after the rating and before the container format. Season counts precede episode counts.
- Catalog and collection search fields now include a clear button.

## v1.12.3 — Media details and alternate title refresh

- Refresh data fetches alternate titles in batches. Media details display the saved subtitle immediately.
- Media artwork is softly blurred. Genres are muted, and age ratings and counts sit with the main metadata.
- WALL rating badges use the same palette in both themes. Light-theme table ratings keep their palette.
- Dialog heading spacing and close-button corners are consistent. The WALL sort dropdown uses a pointer cursor.

## v1.12.2 — Rating and sidebar colors

- Updated rating text and icon colors in the light theme, with a dedicated color for a score of 10.
- Updated the icon colors for eight sidebar sections in the light theme.

## v1.12.1 — Bilingual titles and media detail layout

- When the main title is English, the Russian title from Wikidata appears below it when available. Manual title editing was removed.
- Genres appear above the title. Spacing around the episode, season, and dubbing counts increased to 20 px.
- Rating text and icons are darker on light backgrounds. WALL poster ratings keep their colors.

## v1.12.0 — English titles and updated media details

- KLM fills in missing English titles through Wikidata using IDs from Kodi. No token is required, and results are stored locally.
- English titles can be edited in media details. Manual edits take precedence and survive synchronization.
- Movie and series synopses fill the available width of the details panel.

## v1.11.11 — Calendar and media detail metadata

- The calendar grid and legend are separated by 16 px.
- The age rating follows the release year and matches the height of the quality badges.
- The original title uses a muted color, and genres are separated by slashes.
- Episode, season, and dubbing counts use icons with tooltips.

## v1.11.10 — Chart alignment and plain ratings

- The calendar grid and its decade labels are centered as a single unit.
- Horizontal charts use the same label column width. Long labels are truncated and shown in full on hover.
- Ratings in tables and media details have no fill or border. Text and icon colors match the WALL poster badges.
- The Year and Genre dropdowns in WALL filters are now 40 px tall.

## v1.11.9 — Media details and WALL catalog controls

- Media details start with the media type, followed by the rating and year, title, technical badges, synopsis, genres, counts, and file path.
- WALL can sort by release date, title, rating, and dub count in either direction.
- WALL filters open in a dialog with year, genre, resolution, HDR, video codec, and duplicate filters.
- Ratings share a palette across posters, tables, and details. Light-theme segmented controls share a hover state.
- Calendar squares and the legend are centered. The resolution chart bars are twice as thick.

## v1.11.8 — Interactive calendar and media details

- Vertical spacing is consistent across the dashboard.
- The calendar is centered. Selecting a year opens the movie catalog with its year filter and year sorting enabled.
- Media details show the rating, year, age classification, and dubbing above the title. Genres follow the synopsis, and episode and season counts sit side by side.
- Synchronization imports original movie and TV show titles when Kodi supplies them.
- Synchronization handles shows that have no episodes.

## v1.11.7 — Dub editor and library overview

- File-detected dubs can be edited and removed in movie and TV details. Matching names are merged, and rescans preserve manual edits.
- Outdated scan reports remain viewable. Applying changes requires a new scan, and the warning is styled for both themes.
- Added top 10 dub charts for TV and movies. Resolution and release-year charts fill the available panel height.
- Posters show the exact dub count. Tables display counts above 10 as “9+”.
- Media detail titles are 40 px and plot summaries are 12 px. Removed arrow-key commands for dub reordering, media tabs, and the calendar.

## v1.11.6 — Library overview charts

- All 11 dashboard charts have been redesigned with translucent colors for light and dark themes.
- The movie release calendar is compact again, with more room for the neighboring Library composition panel.
- Top 10 genres and release decades use horizontal bars, with each label, bar, and count on a single row.
- Movie, TV, and animation rating distributions share a scale. Categories can be toggled and compared by rating range.
- HDR and library composition charts show each category’s count and share.

## v1.11.5 — Dashboard consistency and documentation

- Replacement candidates now uses the same panel background as the dashboard charts.
- Audio track scan now matches the neighboring dashboard actions in both themes.
- Added a complete English guide covering installation, upgrades, and audio track scanning.

## v1.11.4 — Library overview and version history

- The overview now includes the movie count and eight metrics with distinct accent colors. Metric cards are read-only.
- Technology and infrastructure follow the sync panel. Actions and their explanation sit in the overview header.
- The release dialog locks background scrolling and preserves the position in version history when closed.

## v1.11.3 — Dashboard, WALL, and dubbing badges

- Technology and infrastructure are back near the top of the dashboard. Counts for dubs, ratings, and collections now share the overview card design below it.
- Tables and posters again show a dub count with a plus sign when some seasons have more dubs.
- WALL cards once again reveal individually when loading and scrolling.
- The light theme has stronger tab hover states and a brighter green success state when data refreshes.

## v1.11.2 — Navigation, library quality, and reports

- In short windows, sidebar scrolling keeps every destination accessible. Collection tables stay inside their panels and hide secondary columns on narrow screens.
- Scan reports show tab counts and keep pagination visible. File retries are available for issues that a new attempt can resolve.
- Replacement candidates and quality charts are higher on the dashboard. Duplicate metrics are removed, and the refresh action explains what it updates separately from sync.
- Filter groups wrap without detached dividers. WALL fades in the entire poster grid together.
- The TV catalog shows the range of dub counts across seasons. Season details show the count above the episode list.
- Text remains legible over bright backdrops in dark mode. Flarrow Films and FlarrowFilms are flagged for checking against the source.

## v1.11.1 — Audio scan actions

- The scan action is in the HDD list header. Remove actions use a warning color on hover or focus.
- History offers to apply changes below the selected scan when its results can still be added to the catalog.

## v1.11.0 — Audio scans and HDD history

- Scan progress and applying changes are available on the folder page. Found dubs and manual review open in a single paginated dialog.
- The shared history provides access to every saved HDD scan report.
- Collections show dub count badges on posters and expandable dubbing lists in tables.
- Modal dialogs lock page scrolling, checkboxes use light-theme colors, and successful refreshes share the same green across both themes.
- Dubs can be reordered while editing movies and TV shows. Each movie and show keeps its own order.
- Shared dubs follow the same order across seasons. Dubbing chip tooltips are disabled while editing.
- Movie and animated movie posters show a dub count badge.
- Unapplied results are retained. Reopening a folder restores the relevant report and its apply action.
- Folders are ordered by last scan time. Folder counts reflect the types of media in the Kodi catalog.
- The folder heading keeps its height during loading. Scan and details actions use the standard button styles.
- The folder list, folder overview, and report share the movie and TV catalog background, border, and corner radius.
- HDD rows use the catalog row highlight on hover and selection.
- A regular scan shows fingerprint checks. File names appear only while reading audio tracks.
- A problem file can be read again on its own. If a track was missed without a warning, the folder can be read again without the cache.
- Chinese-language tracks are excluded from scans, reports, and visible catalog dubs.
- Updated the folder background, date colors, result hover, pagination button widths, and dub tooltip sizing.
- Russian audio is recognized by its language tag even when no dubbing studio is named.
- The first scan shows the current result. The comparison appears when a previously scanned file and its dubs change.
- The progress bar stays on the folder page. Folder selections clear automatically when scanning ends.
- The report separates dubs and problem files, and file counts and dates have distinct colors.
- Original and Commentary tracks are excluded from new scans, reports and visible catalog dubs.
- Movie dubs are ordered by type, which can be set when adding or editing a dub.
- The HDD list uses icons for file count and date. Clearing a checkbox clears the selection highlight.
- Folder pages separate the overview from scan controls and reuse the synchronization animation.
- Each folder has a page with movie and episode counts, scan progress and access to results.
- The folder list shows the last scan date and animates active scans. Folder pages show elapsed time and duration.
- ENG and JAP tracks are excluded from new scan results. Manual entries are preserved.
- The scanner uses up to four workers with a limit of two reads per volume.

## v1.10.8 — Folder counts and audio scan dialog

- Folder counts include movies and episodes from the local database by Kodi path. Scans cover both types in the selected folders.
- Scan progress and reports open in a wide dialog. Close it with the close button or Escape, then reopen it from the scan page.
- The progress bar animates during a scan, and the page header shows the current status.

## v1.10.7 — Hover feedback and loading for audio scan folders

- Audio track scan now has the same hover feedback as the neighboring dashboard buttons.
- HDD addresses use #8aa5bd. Rows share the edit button hover colors, and checkboxes have their own hover feedback.
- Animated row placeholders appear while the folder list loads.

## v1.10.6 — Inter typography and data refresh

- Inter is bundled with Cyrillic and Latin support and used throughout the interface, including fields and buttons.
- Refresh data now uses the same horizontal padding as Audio track scan.

## v1.10.5 — Badge previews and dashboard actions

- Badge style opens a dialog with five examples. Confirm the choice to apply it to media details.
- Refresh overview is now first in the dashboard toolbar. It reloads counters and charts.
- Audio track scan highlights on hover in both light and dark themes.

## v1.10.4 — Scan source controls and consistent dialogs

- File path tooltips appear over the address and icon. Language and theme switches use the view switch hover styles.
- Refresh, badge style and Audio track scan now share one toolbar on the dashboard.
- The source list has larger checkboxes and 56 × 56 px edit and remove buttons.
- Removing a source discovered by Kodi shows a warning. A removed folder can be added manually or through sources.xml.
- Dialog headings are now 22 px and vertically centered with the close button.

## v1.10.3 — Consistent controls for audio scan sources

- Scan reports use the shared KLM select with keyboard navigation.
- Adding and editing sources use the same dialog, with validation errors shown in the form.
- The edit button matches the source row’s height and corner radius in both themes.

## v1.10.2 — Exact Kodi folders and a single scan action

- One button scans the selected folders and probes only new or changed files.
- Import video sources from sources.xml and edit folder names and addresses in KLM.
- Folders on the same volume are listed separately, with numbers and source labels aligned on the right.

## v1.10.1 — Kodi folders without manual setup

- Audio scanning automatically lists NFS folders from the synced Kodi library.
- Add other folders on a known NAS from the portal. Direct NFS access needs no .env path mappings.
- KLM reads media over NFS for metadata scans and reuses cached results for unchanged files.

## v1.10.0 — Audio track scanning

- Added Audio track scan to Home for movies and shows, with stop and resume.
- Repeat scans skip unchanged files and show how many results came from the cache.
- Before updating, KLM previews changes for each movie or season and lists errors and unnamed tracks.
- Dubs are combined by season. Manual entries are preserved during repeat imports and incomplete scans.

## v1.9.1 — Safer access and reliable synchronization

- By default, the KLM port is reachable only from the host. Set the NAS address in .env to enable access from a trusted network.
- Movies, TV shows and collections are saved in one transaction. If a sync fails, the previous catalog and last successful sync time are preserved.
- Overlapping sync requests are rejected. Error details stay in the log, and the interface shows a message in the selected language.
- The API blocks writes from other sites. Nginx adds security headers and prevents API responses from being cached.
- The readiness check reads local SQLite. Kodi connection status is reported separately so the saved catalog remains available when Kodi is offline.

## v1.9.0 — Russian and English interface

- Added a RUS / ENG switch in the header. The browser remembers the selected language.
- Translated pages, tooltips, interface messages and the complete release history.
- Aligned shared movie and TV show columns. Container and Seasons / eps. share a slot and disappear at the same width.
- Both catalogs now share video filter rules and resolution sorting.

## v1.8.1 — Movie dubs in the catalog and editor

- Expanded movie and TV show rows display dubs as matching chips that wrap to fit.
- Renaming a movie dub opens a KLM dialog with a name field and inline save errors.

## v1.8.0 — Library charts, system theme and release history

- Kodi rating ranges use grouped bars. Inspect the values with a mouse, touch or keyboard.
- HDR, SDR and Dolby Vision appear in a proportional bar with counts and shares. Select a row to open the corresponding catalog filter.
- Use the arrow keys, Home and End to switch tabs in movie and TV show details. Season dub name fields have accessible labels.
- Connecting to MariaDB correctly handles special characters in the username and password.
- The sync cleanup test uses an isolated SQLite database and closes it after the check.
- Version history is compiled in the order of releases, starting with the first version. Five changes are immediately visible on the release page, the rest are available via the Show More button.
- The Sync button has no shadow while syncing in either theme.
- Menu and view toggle highlights stay stable during fast pointer movements.
- The new system theme follows the device appearance automatically.

## v1.7.1 — Responsive catalog tables

- The Duplicates toggle moved next to Reset Filters, with a divider on each side.
- The table hides columns as space runs out, starting with Genre, Container and Dubs.

## v1.7.0 — Duplicate detection in the catalog

- The Duplicates filter compares IDs, titles, years and posters. Matching movies and shows appear next to each other in poster and table views.
- When no duplicates match, the catalog shows an icon, a brief explanation and a Reset Filters button.
- In the light theme, the colors of the sidebar icons and ratings in the tables are enhanced.

## v1.6.0 — Stable

- Movie cards remove the divider between soundtracks and similar movies in both viewing and editing modes.
- The numbers in the Pulse Media Library block use the font weight of 700 in both themes.
- The S/M/XL and WALL/Table switches are designed as segmented groups with the same height across all sections, including collections. The line between search and poster size is removed.
- The chip version is moved to the top edge of the logo, and in the compact sidebar, it stays in the center.
- Poster sizes are saved separately for each section and the contents of the collections.
- The logo and chip version are raised in the sidebar.

## v1.5.22 — Dialogs, dubs and header

- When you open the release hirelease history dialog, the focus is on the dialogue itself, and the buttons are illuminated when you navigate the Tab keys.
- The top load bar reaches the right edge and remains visible even with a quick catalog response.
- Dubbing actions has interface cues and deletion confirmation dialog, and season buttons are aligned in the center of the Change column.
- The height and rounding of the Kodi connection chip coincides with the theme switch.

## v1.5.21 — Stable transitions and dubbing tables

- The directory and cards show a thin strip of loading at the top of the window, and when you open the card, the scroll changes after you load and draw.
- When dub editing is enabled, existing lines and columns retain sizes, including in the season table.
- The weight of the numbers in the media library review cards has been changed by 700 in both themes.

## v1.5.20 — Dubbing actions and release history

- In movie and cartoon cards, the "Actions" column is centered. The edit and delete buttons use icons and states of both themes.
- Removed line under the open form of adding dub.
- In a brief window of version 1.5.19, changes appear. For releases without a short list, the window shows a description of the story.
- The “Kodi Connected” chip shows a simple tick in the color of the text.

## v1.5.19 — Build and deployment on NAS

- Docker uses a ready-made production assembly from LIGHT. For reassembly from source added `package-lock.json` And the WebAssembly version of Rollup was recorded.
- Compose launches Nginx after successful FastAPI response `/api/health`.
- Nginx Rechecks HTML Relevance When Downloading and Returns `404` for missing build files and badges.

## v1.5.18 — Consistent elevation, posters and loading states

- Shadows of cards, popovers, and dialogues use common levels for light and dark themes, with keyboard focus and WALL frames decorated separately.
- The posters use a single background and a single stub for loading, missing image and error. Long titles are available from the keyboard.
- Search and open the card show the indicator, the contrast of empty results in the light theme is improved.
- The dialogue of history is located above the drop-down lists and hints.

## v1.5.17 — Menu hover states and thumbnail loading

- The version history closure button uses round-lighting in both themes.
- Removed the emphasis of the side navigation points and the square frame when hovering on the link “Open 4K in the directory”.
- The light theme uses WALL boot colors and for replacement candidates thumbnails.

## v1.5.16 — Theme, responsive layout and catalog API audit

- The colors of the interface and the graphs are put into a common palette, and the main one is placed in the mobile window.
- The sidebar and the release history dialog are available from the keyboard, and the directory shows download and empty states.
- Added catalog response diagrams and dubs, saved movie dubs are displayed by actual API fields.
- When the loading fails, the page number is restored, outdated responses of the cards and dubs are ignored.

## v1.5.15 - Add dub button and menu highlighting

- The dub button turns blue when you type in the title. The signature is centered.
- In a compact sidebar, the points lighting is 43 × 43 pixels in size. The side bar is removed in both themes when hovering.

## v1.5.14 - Color of the text of the light theme and form of adding dub

- The main text and headings of the light theme sections use the color #3c5471.
- The field of adding dub is decorated in the style of the editor, and the gray button in both themes uses a regular cursor with an empty field.

## v1.5.13 - Animation of collections and dub editor

- When moving from WALL to the collection table, the same animation is used as in the catalog.
- Blue frame #3478e5 when hovered is drawn over the image of the poster.
- The dub columns retain the width when entering the editing.
- The editor table uses the background of the panel, and the deletion button and standard badges in the card are adapted to the light theme.

## v1.5.12 – Making cards, tables and compact menus

- In the light theme, the color of the labels “Collection Kodi” and “Film” is aligned, the substrates under the characteristics, rating and description are removed.
- The directory lines no longer cast shadow when hovering. The expanded dubbing area uses a conventional cursor on non-clickable areas.
- The dub tab appears with the same animation as the other card tabs.
- In the compact menu, the version icon, logo and section icons are aligned in the center.
- In WALL, when hovering over the poster, the blue frame #3478e5 is displayed.

## v1.5.11 – Collections, posters and dubs

- The cap of the collection uses the gradient of the current theme, and the list of films again has a common substrate with a cap.
- Removed colored trimming, lighting and shadows when hovering on posters in WALL, collections and similar films and TV series.
- In the open dubbing tables, the backlight, shadow and separator after the last line are removed.
- In the light theme, the shadow of the synchronization panel has been restored, hovering over the version history block no longer adds shadow.

## v1.5.10 - Corrections to visual effects and light themes

- **Collections:** In the table light backlit lines, removed the remains of the white background around the cap and the content of the open collection.
- **Selection of FR-Badges:** corrected colors, frame, backlight and shadow of the drop-down menu in a light theme.
- **WALL:** When hovering, the extra white rectangle under the poster disappears; quality, HDR and ratings are not repainted.
- **Voices:** In catalog tables and detailed cards there is no separator after the last line and a unwanted shadow at the open list.
- ** Version history:** Removed the hover shadow from All Version Changes regardless of the state of disclosure.
- **Dashboard:** added a soft shadow to the top block; the update icon is readable in a light theme; the ratings chart markers have a light stroke.
- **Graphics:** The Top 10 Genres and Years of Release columns use the same cursor with help.
- ** Quick transition to 4K:** link without substrate in light theme.
- **Light theme:** Improved manual voice directory hint contrast and repainted vertical search bar divider.
- **Both topics:** Removed visual poster size and TABLE/WALL switching buttons; available `aria-label` preserved.

## v1.5.9 - Improvements to the light theme and graphs

- The state of synchronization in a light theme: the correct background of the button, the color of the text and the animated band.
- Dashboard: A Single Basic Text Color `#3c5471`Transparent areas of graphs of genres and years, light lines of the base of columns, neutral legend HDR without fills.
- The dark/drenched states of hover in graphs and legends are removed; the shadows of the light theme are softened.
- In the tables of a light theme: the titles of films `#3c5471`Sort icons and filters without frames/substrates to hover or active filter.
- Separators of the revealed dub lists and chips of quality / dub episodes are adapted to a light theme.
- Age rating in the header of the content cards received a light background and readable color of the text.
- Returned the dividing line before "Similar Movies" and "Similar Series" after the block of actors in both themes.
- WALL: light skeletons / loaders of posters without dark casting, the palette of badge quality on the cards is saved.

## v1.5.8 - Unified Poppers and Light Palette

- After the "Collection" in the side menu, a indentation was added to the header "Smart Filters" for both topics, without returning the separators.
- In the light theme, the backlight of the “Release history” button is restored when hovering and focusing.
- The shadows of the light theme are softened on cards, pop-up tips, tables, and controls.
- Passive clues in tables, WALL, seasons, dubs and graphs are now positioned relative to the cursor and follow it; the focus from a mouse click does not make them jump.
- The interactive audio path bar follows the cursor when hovering, but remains available for clicks and scrolls after opening.
- On Dashboard, the main dark text of a light theme is used `#3c5471`.
- In the light theme, the links “All audio codecs”, “All audio channels”, “All track languages” are displayed without background substrates.

## v1.5.7 - Light theme: surfaces, badges and navigation

- The background of the film and series cap is decorated with a light gradient on top of the image to preserve readability; the old dark gradient is left in the dark theme.
- The light palette of navigation above the card, separators and block of similar films has been corrected.
- Removed background fillers at table headings, including dub tables and nested tables.
- Film titles in tables: `#172e48`Corrected tips, text of genres and icons in the absence of dubs.
- In WALL, the original colors of technical chips and ratings are restored, regardless of the topic of the page.
- Chips of seasons, dubs, episode quality, statuses of release history and background substrates of statistics icons in a light theme are adapted.
- In the side menu, the separators after "Serial" and "Collection" in both themes are removed; a separate filler under the story block is removed.

## v1.5.6 – Adaptation of a light theme and modal release window

- The status of Kodi is displayed only on the Main, to the left of the theme switch; the switch remains on the far right.
- The light surfaces of Dashboard, ratings analysts, calendar, media library composition, quality control, replacement candidates and related statistical blocks have been reworked.
- The contrast of rating colors, side panel icons, texts and chips has been increased; heritable dark fills in tables, dub editor and actors’ stubs have been removed.
- A separate design of the modal release window for a light and dark theme was made so that the color of the text does not inherit from the general theme.
- The version number in the release history has become clickable and opens the window of changes to the selected version.
- The dark theme retains the basic palette; the base cells affected are without forced dark backgrounds.

## v1.5.5 - Light theme, localization and sorting of views

- New: KLM’s light theme with the Sun/Moon segment switch to the left of Kodi status is saved locally.
- Correction: Correct declinations of the number of films in collections (film/film/films).
- Change: filter `HEVC / H.265` sign up `HEVC`The search for both technical forms remains.
- Modification: in "See" sorting by `files.lastPlayed` From Kodi, from recent launch to early; TV series by maximum play date; missing dates at the end; synchronization required.
- Improvement: The types of changes in 103 historical records are unified. Categories: New, Improve, Correct, Change.
- Local SQLite Expands by Column `last_played` without deleting user metadata.

## v1.5.4 History recesses and collection switches

- On the version history page, the distance from the button to the disclosed details is set at 15 px, as the distance from the separator to the button; the excess lower indentation of the wrapper is removed.
- In the details of the collection, the S/M/XL and WALL/TABLE switches are aligned next to the right edge; the inherited auto-margin and extra separator between text and sizes are removed.
- Sizes and save poster settings remain independent of the general directory.

## v1.5.3 – MIXED signature and interface alignment

- In Tables and WALL, the mixed-resolution series chip is now signed `MIXED` in capital letters.
- On the version history page at the detail block, all four corners are rounded; a lower indent equal to the top is added.
- The width of the Sez column in the TV series table is fixed at 7.5%, like the Container in the movie tables, in order to avoid bias when switching sections.
- Changes have been made to version history 1.5.3; the data composition and logic of Kodi have not been changed.

## v1.5.2 - Mixed for series and simplified features

- Series with different season resolutions in tables and WALL now show a separate chip `Mixed` Instead of a long line.
- In the series card, the "Resolution" section lists only the unique values that occur in seasonal order: for example, `1080p / 4K`.
- It has been confirmed that H.264 and HEVC can simultaneously appear on the same series if Kodi reports different codecs in episodes or seasons.
- The current release in history no longer has the `FIXED` badge. The `FULL` label is now Full Build.
- In the open dub editor, the line illumination is disabled when hovering.

## v1.5.1 - Display of the technical characteristics of series

- Seasonal resolutions are now reduced to Kodi episodes (e.g., `4K / 1080p+5`), and do not show only the maximum resolution of the series. `+N` It means the number of seasons of appropriate quality, not the number of episodes, and for a season of mixed quality, its maximum resolution is used.
- Confirmed: Kodi Library Manager's list of video codecs is aggregated across all series, so H.264 and HEVC are not necessarily a mistake on one series.
- Removed the effect of hovering on the open line editing dubs.
- Corrected version history signatures: removed FIXED marks, full delivery called "Full Assembly".

## v1.5.0 stable delivery of LIGHT / Complete assembly

- In all major tables, the width of the Year column has been reduced from 7% to 5.2%; in the film collection table, the year is 6%.
- : Inside the collection, a custom S/M/XL switch appeared in front of the WALL/TABLE switch. It saves the setting separately from the collection directory.`klm_collection_detail_wall_size`).

- : dub chips in TABLE are decorated as in WALL (turquoise colors, border, radius), disclosure is saved.
- : Update history by default shows the 10 most recent releases. "Show All" and "Turn History" buttons control the full list.
- : Final changes made directly to record 1.5.0 in the history of the project; no new version 1.5.1 is being created.
- LIGHT: source and application without FR-Badges graphics files Full build: same source plus three badge styles `Badges-Icon-Dark`, `Badges-Split`, `Badges-Minimal` into `frontend/public/badges/`.

## v1.4.9 TEST - width of catalog columns

- In all tables of the catalog, the allocated share of the column “Voice” is reduced from 8% to 6.8% – a chip with a number and a plus retains space, the excess reserve is reduced.
- In the tables of films, cartoons, novelties and "See" for the "Container" allocated an independent width of 7.5% instead of the residual share (previously about 5.82%).
- The “Container” header is limited to its cell and is not superimposed on the adjacent name when the window is narrowed.
- Only the geometry of the tables has been changed; Kodi data, filters, sorting, WALL and chip behavior are not affected.
- Verifications: syntax TypeScript - OK, Python compileall - OK, 7 backend tests - OK. Complete Vite production-assembly can not be carried out: frontend / node_modules dependencies are absent.`vite: not found`).

## v1.4.8 TEST – Genre prompt and signature of the collection’s data source

- The genre hint in the table is centered right above the cursor on the same principle as the working NFS path hint in the film/series card.
- Pressing the left mouse button does not tolerate overhead: coordinates from the keyboard focus are used only for `:focus-visible`.
- To the right of “In the collection: N from N” is added the signature “according to Kodi data”, a size 11 px, a secondary color.
- The source and meaning of the number of films have not been changed; manual control of the counter has not been returned.

## v1.4.7 TEST - collections and genres

- From the collection card removed the button “Indicate everything / Change everything”, the editing form and the message about the unknown full composition.
- It shows "In the Collection: N of N," where N is the number of films actually present in Kodi. It's not an estimate of the overall makeup of the franchise: Kodi doesn't store all the missing movies.
- The hint of genres in the catalog table follows the cursor when the mouse moves, is located above it, is limited by the boundaries of the screen; for the keyboard focus, the location near the cell is provided.
- The manual expected_count server API is left for compatibility with the old local base, but is no longer used in the interface.
- To reliably identify the missing films will require separate integration of the TMDb catalog and matching by identifiers rather than by collection cover.
- Verification: Python compileall successful; 7 backend tests passed; syntactic parsing of modified TypeScript blocks successful; full Vite production assembly failed due to unavailability of the npm registry (EAI_AGAIN).

## v1.4.6 TEST - 4K chip color in tables

- Fixed the general resolution class selection function: 4K is now used `quality-4k`Not blue. `quality-normal`.
- Added a 4K purple style for the catalog table, collection tables and movie tables inside the collection.The color matches WALL.
- Colors 1080p (blue) and LC (coral), Kodi data, sorting and other interface elements are not changed.

## v1.4.5 TEST
- WALL: 1080p badge instead of FULL HD; 4K/1080p/LC color schemes
- Collections: grouping by quality, one chip per level, +N additional films.
- Added a manual expected number of films collection with the count of missing; stored separately and undergoes synchronization.
- Without a manual number, the full composition is indicated as unknown, without guessing on the poster.

## v1.4.4 Stable
- The color of rating chips in WALL is now set for each range as a whole: text and icon, translucent background, frame.
- Six color schemes: gold, green, blue, lavender, coral, gray.
- Extended to catalog, collections and similar films/series, 26 px size and the logic of ratings did not change.

## v1.4.3 Stable
- The S/M/XL poster size buttons are strictly 50 × 50 px.
- Native title tips for size and appearance switches have been replaced with proprietary CSS prompts available when hovering and focusing from the keyboard.
- Corrections are applied in all catalogues and collections; search, mode selection and loading logic are not changed.

## v1.4.2 Stable
- Kodi rating 5.0–5.9: AlertTriangle’s warning icon has been replaced with a neutral Meh (face with a straight mouth).
- Color, range limits and other rating levels are retained.
- A single icon is used in tables, posters, collections, cards and episodes.

## v1.4.1 Stable
- Release history: normalized types `feature` and `improvement`returned color markers in all versions and modal release window.
- Kodi rating: 9–10 – gold diamond Gem, 8–8.9 – green crown Crown, 7–7.9 – blue star Star, 6–6.9 – lavender ThumbsUp, 5–5.9 – coral AlertTriangle, below 5 – light gray CircleMinus.
- Rankings are similarly arranged in tables, posters, collections, details and episodes; Kodi data is unchanged.
- The logo of the side menu is 142 px, the chip below it is 12 px with no gap.
- Subheadings in “Media Library Quality Control” and “Replacement Candidates” are 12 px.

## v1.4.0 Stable
- Kodi ratings: 8–10 crown (green), 7–7.9 star (blue), 6–6.9 finger up (amber), 5–5.9 warning (coral), below 5 circle minus (light gray).
- Shared icons and colors for tables, posters, cards and episodes.
- The S/M/XL poster size switch is 50 px high, with no dark substrate.
- All fixes of v1.3.10 and previous versions are saved.
- The missing Kodi score is displayed in a dash.

## v1.3.10 TEST
- A single height of 50 px at the search and switch table/posters.
- Color scale rating Kodi (8+ green, 7+ blue, 6+ amber, below 6 red), star and the same design tables/cards.
- Server-side resolution sorting in movies and TV series with saving in URL and correct pagination.
- Until user verification, the version remains TEST; 1.4 stable has not been announced.

## v1.3.9
- Collections: Illuminating the entire row of the table, not just the title.
- The chips in the table of collections are reduced to a height of 26 px, font 800.
- The location does not shift when you click the mouse: pointer-focus does not overwrite the coordinates of the cursor; the keyboard focus is saved.
- When navigating the keyboard, the file location prompt appears above the element. FR-Badges sets are used with the NAS.

## v1.3.8
- Low resolution combines 720p and other/unknown, with the transition to the LC filter.
- The statistics update shows the download status, success and error without changing the size of the button.
- Manual pagination has been removed from the catalog and collections; the number of records remains.
- Details of each release are available through drop-down panels.
- Side menu navigation icons have been stabilized.
- The permissions chart explains that the LC category includes videos below Full HD and files with unknown resolution.

## v1.3.7
- The height of the statistics update button and the tag selector is 38px; the short “Update” signature.
- The transitions between sections through the menu reset the vertical scroll to the beginning.
- Restored scrolling when returning from the card to the catalog.

## v1.3.6
- Synchronization progress is centered between the title and the explanation.
- The statistical update action is aligned with the general synchronization button.
- Fixed width statistics update button with RefreshCw animation at boot time.
- The resolution column is fixed at 9.5% in all major tables, including the anime.

## v1.3.5
- Open Matte: read Kodi tags and video version types when synchronized; separate SQLite field `open_matte`.
- The definition of name and path is reserved; the aspect ratio is not used as proof of Open Matte.
- PNG's not on.
- Tables are used to detect an explicit Open Matte label `tag` and `tag_link`; user types are read from `videoversion` and `videoversiontype`.

## v1.3.4
- HDR: 14% width is fixed and transfer of chips in tables is prohibited.
- Sorting headers and icons are aligned; chip font in tables 800.
- LC is displayed via res-720p.png in custom styles.
- Open Matte is displayed via edit-open-matte.png only when explicitly mentioned in Kodi title/file_path.
- FR-Badges PNG is not included in the archive.

## v1.3.3
- The widths of No, Titles, Years, Genres, Ratings and Dubs in all major tables are fixed.
- In anime and cartoons, the Genre column is restored; in series and anime, the Container is hidden.
- "Videocodec" is renamed "Codec" in the header of the catalog.
- Corrected indentations and trimming of sorting icons in the table header.
- The layout of the tables of collections in this issue is saved.

## v1.3.2
- Uniform width of the number (4%), titles (24%) and dubs (8.5%) for movies, series, anime and cartoons.
- The remaining columns distribute the free space without changing the position of the name and the right edge.
- Cell retreats are unified; collection tables are unchanged.

## v1.3.1
- Corrected colgroup tables: all columns are counted, including seasons/series and dubs.
- Column widths are normalized to 100%, old min-width restrictions are removed.
- Names are neatly trimmed with an ellipsis, the table does not go beyond the boundaries of the catalog.

## v1.3.0
- BDVM/BDMV cards use local `src-bluray.png`.
- M2TS and TS containers are used `src-remux.png`.
- PNGs are not included in the supply: previously installed packets on the NAS are used.

## v1.2.9
- The synchronization animation band is limited to 215px and no longer goes into the text area.
- The height of FR-Badges is 28px; standard chips are unchanged.
- Metadata and MKV in the card are not transferred to the new line.

## v1.2.8
- The badge switch is moved to the main page to the left of the “Update Statistics” button.
- FR-Badges sets are not included in the archive and Docker image; the container reads files from `./frontend/public/badges` on the NAS.
- Selected for the main style of badges is still used in content cards.

## v1.2.7
- FR-Badges: Icon Dark, Split, Minimal are ported to frontend/public/badges and are available offline.
- Removed external access to raw.githubusercontent.com; added MIT-license.

## v1.2.6 – Catalog dubs and badge styles

- In the disclosure of dubs without records, a full stub and a transition button to edit the desired card are shown.
- In the content cards, a choice of the style of badges appeared: Standard, Icon Dark, Split, Minimal.
- Setup is saved locally, tables and WALL remain unchanged.

## v1.2.5 TEST - Smooth backgrounds, video codecs, tables and structure
- Fanart in the cards of films and TV series is preloaded and smoothly appears; the delay in drawing the background of the collections has been fixed.
- Video codec chips are built on a local Kodi image, including rare values. HEVC/H.265 are combined as one standard.
- Movies and TV series use the same width and order of the catalog columns.
- Outdated UPDATE-v0.2.1.txt and UPDATE-v0.3.0.txt files have been removed from delivery.

## v1.2.4
- Removed internal scroll tables in all sections of the catalog.
- A long table is scrolled along with the browser page.

## v1.2.3
- Return from the film to the collection without an intermediate catalog.
- Restore URLs without overwriting history and without the background loading of the first page.
- Moving from collection to film creates exactly one entry in the history of the browser.

## v1.2.2
- Restoration of the scroll collection after returning from the film.
- Bilateral appearance of rows of tables when scrolling.

## v1.2.1 TEST - fix Dashboard and return to the directory

- The already visible Dashboard blocks are shown without additional scrolling.
- Smooth animation when scrolling in both directions.
- Protection of the saved directory position when opening cards, page recovery and scrollY.

## v1.2.0 - Stable release
- Smooth appearance of Dashboard blocks when scrolling, like WALL cards.
- Three equal pulse cards with icons, gradients and stripes on the left.
- Removed icon to the left of the title, pulse indicator on the right saved.

## v1.1.8 TEST
- Full-height clipped dashboard accent stripes.
- Media pulse heading icon and animated activity indicator.

## v1.1.7 - Accents of Dashboard cards

- The accent stripes in the bottom three cards now with 10px internal indentations do not touch the rounded edges.
- Containers of cards cut decorative elements in their own rounds.
- The eight indicators of the review of the media library are assigned separate muted shades, different from the upper technological and lower quick cards.
- Functionality, metrics and navigation of v1.1.6 are unchanged.

## v1.1.6 – Navigation and return to directory position

- Movies and TV series are aligned with the item "Main"; removed the left line of the nested group.
- When you open the card, loaded pages, filters and the vertical position of the list are saved.
- The back button in the browser and inside the card restores the original place in the WALL / table, without reloading the first pages.
- The “Previous/Next” transitions inside the card do not create unnecessary history records.
- The position saving is valid in the current tab until the application is restarted.

## v1.1.5 Collections as a separate section

- Collections are removed from smart filters to a separate navigation point.
- Separators above and below the item "Collections" are added.
- The navigation and illumination of the active section are saved.

## v1.1.4 - Dashboard and collections

- Smooth return of the synchronization button to blue.
- Accent stripes and icons of fast indicators, compact statistics.
- The collections show the number of films according to Kodi; the entire global cast of the Kodi franchise does not report.
- Smooth loading of the background of the collection with a backup selection of a random phanart of the film.

## v1.1.3 – Dashboard Platform and Alignment

- Three indicators of the upper panel are aligned on the general grid.
- Two information blocks have been added: frontend/backend technologies and container hardware platform data.
- The charts “Top 10 genres” and “Years of release” have the same baseline level.
- Hardware information is only displayed if available inside Docker.

## v1.1.2 - search by substring and polishing dashboard
- Unicode casefold-search from three characters at any place of the name (including Cyrillic).
- On the main removed the hint of the last synchronization at rest; after a successful operation, green text.
- The HDR legend is +3px vertical interval. The synchronization date is larger.

## v1.1.1 Search and synchronization

- A title search begins with three characters; when the request is shortened, the list is reset.
- Sync button on the right; captions and animated bar on the left.
- After success, the band is filled with green, then hidden; the button returns to blue.

## v1.1.0 – Stable 2 · Synchronization and WALL

- Synchronization indicator: rotation, activity band, successful completion and error.
- Kodi Connection Status: Database icon on the left, tick on the right when connecting.
- WALL titles: Hint only when cropping a two-line title, in all sections, including collections and similar movies/series.
- Uniform number v1.1.0 in the interface, change history and package.json.

## v1.0.23 TEST - Synchronization of versions and appearance of actors

- Corrected version number in the side menu and release history.
- Added missed releases v1.0.21 and v1.0.22 to the story.
- Before downloading the card of the film or series, the scroll is reset so that the reveal does not play at the old position of the page.
- For actors’ cards, a separate IntersectionObserver is used: a threshold of 22% and a lower indentation of 80px, an effect of 860 ms and a sequential delay.

## v1.0.22 TEST – Search within sections

- Search by name, without matching only by genre.
- Movie/series/collection sections and smart filters limit the output to your own dataset.
- Removed "Find" buttons from the catalog and collections; the search is performed automatically 320 ms after typing.
- When switching to a regular directory, hidden filters “New” / “Watch” are not transferred.

## v1.0.21 TEST - registration of revealed dubs

- Removed numbering, left the columns “Season” and “voices”.
- The height of each line of the season is 58 px, the internal indentations at the edges are 16 px.
- Removed header illumination, saved the usual background of the catalog.
- Stored chips in one line, +N and popover; the last line does not have a lower separator.

## v1.0.20 TEST - compact dubs in the catalog

- Chips dubs in the catalog opener are shown in one line; the remaining ones are available via +N and popover.
- The bright background of the open table is removed, the standard background of the catalog is used.

KLM v1.0.19 TEST — expanded dubbings: numbered seasons, full chip list, no last divider.

## v1.0.19 – Dubs without hidden chips

- Disclosed table of series is designed on the model of the main section: No, season, all dubs.
- The chips do not fold into +N, but are transferred to the next line if necessary.
- The last season does not have a lower divider.

## v1.0.18 – Alignment of collection table and graph of years

- The column in the collection table is now compact, with a fixed width of 52 px.
- Under the columns of the “Years of Release” chart, a thin baseline is added, as in the “Top 10 Genres”.

## v1.0.17 TEST
- Removed the title and numbering column in the open table dubs.
- Increased indentations under the headings of columns and between seasons.
- Styles are applied only to the disclosed directory table.

## v1.0.16 TEST – dub table and two-way scroll
- The revealing table of series now groupes dubs by season; the design and chips match the Soundtrack tab.
- The page number in the URL changes when you scroll up and down without re-querying the already loaded pages.
- Separately, the last page loaded and the page visible to the user are tracked; normal pagination is retained.
- Corrected end-to-end entries numbering when loading pages.

## v1.0.15 TEST – Chrome Out of Memory fix and Dashboard polish
- Fixed jet loop in function-ref `setAutoPageElement`This led to uncontrolled re-updates of Vue.
- Continuous scrolling no longer triggers chain autoboot without the user moving down.
- Compact release calendar, narrow columns of decades, updated quality icons.
- Zero categories of replacement candidates are hidden.

## v1.0.14 TEST - Kodi 22 RC2 and catalog
- Updated default base MyVideos150 (for existing installations change) `.env` manually).
- Update: The last 35 items on the date of addition of Kodi for each type of media, with no limit of 30 days.
- Disclosing table of dubs in the catalog.
- Autoload pages when scrolling, update URLs, and auto-search.

## v1.0.13 – Chart and SDR fixes in WALL

- The correct height of the columns of the Years of Release graph was restored: an empty line of the grid was removed after hiding the numbers.
- Movie Release Calendar: Square cells scale proportionally to the available width without being cut.
- A green SDR chip is added to WALL posters and movie posters within collections; SDR collections show if there is no HDR.
- The order of tabs of the detailed card: Characteristics → Seasons → Sound tracks.
- Quality icons updated: SignalLow, Sun, SunMedium.

## v1.0.12 - Smart name tips in tables

- The full name is shown only if it is trimmed with an ellipse.
- Recalculation when changing the width of the table, the name and loading the font.
- Uniform behavior for films, series, cartoons, anime and collections.

## v1.0.11 TEST
- Return from Novelty saves smart=new and restores the original category.
- The cursory clue of the path is taken outside the animated block.
- Chart of Decades: Values only in popover, with no numbers above columns.
- Calendar: adaptive squares and a larger legend.
- Quality control: individual SDR/HDR and thematic icons.
- Indicator cards: thematic icons.
- Actors: Animated photo upload via PosterImage.
- Ring diagrams are constructed from precise SVG sectors without overlapping.
- Genre hints follow the cursor, the columns of decades do not expand.
- Added statistics of films in collections and outside collections.

## v1.0.10 TEST – Compilation, graphics and collections

- The central calendar is extended while keeping the 16x16 px squares; the subheading is reduced to a single color scheme.
- HDR/DV and the composition of the media library: accurate SVG sectors instead of overlapping circles with stroke-dasharray; backlighting of the legend and segments is preserved.
- Top 10 Genres: The pop-up prompt follows the cursor via Teleport, not cut by the block boundaries.
- Release years: only changing the brightness of the scale without transform and horizontal scrolling on the desktop.
- Two additional "In Collections" and "Out of Collections" cards are based on the set_id films from Kodi's latest snapshot.

## v1.0.9 TEST – Interactive Analytics and Popover Fix

- Dashboard: two new counters – films with and without manual dubs, according to the local table dubbings.
- Audio codecs, canality, languages: popover made through Teleport in the body, without cropping adjacent panels; interaction with mouse, scroll and keyboard.
- HDR and Dolby Vision: synchronous highlighting of ring segment and legend during hovering/focus.
- The composition of the media library: interactive segments and a legend with lighting.
- Quality Control: Dolby Vision counts the sum of all profiles, not a non-existent single key.
- Genres and Decades: removed rectangular highlighting of the entire column, signatures with ellipsis, animation only column, numbers raised.
- Preserve keyboard availability and prefers-reduced-motion.

## v1.0.8 TEST - Dashboard thumbnail correction

- Fixed the stretching of posters in the “Replacement Candidates” block to the entire Dashboard page.
- Miniatures have their own 46×65 px container; WALL posters and animations are not affected.

## v1.0.7 - SDRs and smooth posters

- The SDR filter excludes HDR, HDR10, HDR10+ and Dolby Vision.
- Tables without HDR show a green SDR badge.
- WALL: Animated indicator before image loading and smooth poster display.
- Media cards: a smooth cascading appearance of actors and blocks.
- The Popover path to the file follows the mouse cursor.

## v1.0.6 TEST — Dashboard polish
- Calendar of years: fixed squares 16×16 px, more space for rankings distribution.
- Top 10 Genres: Interactive column chart with captions under columns.
- Audio channel: four lines and a scrollable full list.
- HDR: Separate categories of HDR10, HDR10+, HLG and detected Dolby Vision profiles.

## v1.0.5 Compact analytics and smooth appearances

- Three Dashboard graphics in one line on a wide screen, adaptive layout on a narrow one.
- Calendar squares, legends and ring diagrams are reduced.
- Tooltip calendar through Teleport in body – is not cut by scrolling and containers.
- General IntersectionObserver, cascading appearance of cards without blur; duration 860 ms.
- According to the attached video Anibaza reproduced the principle of the appearance of cards when scrolling.

## v1.0.4 - Years of release and correct statistics of series

- **Correction: * All series, including anime, are included in the number of series in the charts.
- **New:** Thermal map of the number of films by year of release.
- ** Improvement:** smooth appearance of cards and blocks when scrolling with IntersectionObserver and respecting prefers-reduced-motion.
- **Change:** Counters of movies and TV series in headlines, duplicate viewing block removed.
- **Correction:** Guide to the path to the file in KLM corporate style.

## v1.0.3 – Ratings and catalog polishing

- New interactive charts of movie, series and animation ratings on Dashboard.
- Fixed unwanted rectangular highlighting of links and added a smooth appearance of tables.
- In the anime table, HDR is removed, the seasons and series are made in separate columns.
- The width of the technical column of collections has been optimized.

## v1.0.2 - Improvements to collections and Dashboard

- Correction: An independent view of the collection list and the contents of the collection.
- Correction: scrolling through full lists of audio codecs and languages, lower bound of the table, duplication of the episode path.
- Improvement: animation of the transition between films, the size of the posters in the form of icons.
- New: the counter of dubs of series on posters, interactive indicators on the main and transitions from genres.

## v1.0.1 – More room for names in smart filters

- **Improving:** In the tabular mode of the Anime and Cartoon sections, the Genre column (and its filter) has been removed, since the genre has already been defined by the selected section.
- **Change:** Exempt width is used for titles; in normal movie and TV series tables genres are retained.

## v1.0.0 - Stable release and accurate synchronization with Kodi

- **Correction:** When re-synchronized after cleaning the Kodi library, deleted movies and TV series disappear from the local directory.
- **Correction:** local SQLite removes dubs, audio tracks, and scans associated with missing movies/episodes, as well as deleted series/season data.
- **Improving:** Manual dubs and scan data for surviving objects are not affected; clearing is performed in a transaction after receiving Kodi data.
- ** Release:** Kodi Library Manager 1.0 Stable. To confirm the work in a particular installation, a NAS check is required.

## v0.20.7 - Final polishing of history and tables

- **Improving:** The current version has a colored marker with smooth animation of divergent circles (reduced animation mode is taken into account).
- **Change:** Individual colors of navigation icons without background substrates; preserved colors of collections, novelties, "Watch" and anime.
- **Improving:** The filter of the year and the sorting by year are combined into one compact drop-down menu.

## v0.20.6 - Unified system of Lucide icons

- All basic navigation elements, table buttons, sorting and card tabs are translated into Lucide components for Vue.
- Removed old SVG masks, CSS classes and files of the previous icon package; external CDNs are not used.
- The ISC license and Lucide authorship details are included in the project.

## v0.20.5 – Self-contained icons without CDNs

- **Correction:** External CSS connection removed `cdn-uicons.flaticon.com`.
- **New:** 18 local SVG icons, designed in a consistent bold, rounded style, without downloading fonts or external resources.
- **Change:** These are the original KLM SVG icons, **not** the original full Flaticon Uicons Bold Rounded.To use Flaticon, you need a rightholder-provided package with a suitable license; Flaticon's historical indication is retained.

## v0.20.4 - Collections in smart filters and single icons

- **Change:** The "Collections" section has been moved to the "Smart Filters" block of the sidebar.
- **New:** S/M/XL card size switch in the WALL collections and inside the collection.
- **Improving:** Sidebar icons, view switches, sorts and filters translated to Flaticon Uicons Bold Rounded.
- **Correction:** Filter of the year and genre opens only in the corresponding column.
- **Note:** Flaticon Uicons connect via CDN; display requires Internet access from a client browser.Icons provided by Flaticon (Freepik Company).

## v0.20.3 - Sorting and interactive filtering of tables

- **Improving:** Filters of the year and genre open on the button with the funnel icon, with a clear state and reset.
- Correction:** Sorting series by rating, year and title now changes the order of the data, not just the direction of the arrow.
- **Correction:** Sorting is done by the server prior to pagination, so it works on all pages of the directory.
- **Improving:** The direction of sorting is saved in the address bar for movies and TV series; available markup of the sorting direction has been added.

## v0.20.2 Interactive analytics and build fix

- **Correction:** Closed HTML audio codec graphics container on Dashboard; fixes Vue build error `Element is missing end tag` into `App.vue`.
- **New:** Interactive block "Pulse of media library" and filtering of candidates for replacement.
- ** Improvement: ** Grouping of badge formats in collections and navigating the media library.
- Audio codecs and languages show four main meanings and a complete list in a pop-up prompt.
- Simplified catalog filters, added sorting by table headings.
- Fixed return from the film to the original collection, updated navigation icons and empty states.

## v0.20.1 - Unified interface style and extended media library control

- **Correction:** Stylized tips for cropped names in the table and secondary modal window button.
- **Change:** DV and DV FEL/8.1 shorts, correct grouping of formats on collection posters.
- **Improving:** Page-by-page queue of replacement candidates and color separation of causes.
- **New:** interactive Dashboard metrics for a quick transition to library analysis.

## v0.20.0 – Interactive quality control and release notifications

- The new Dashboard: video quality metrics and interactive diagrams with the transition to the relevant movies in the catalog.
- Added a queue of candidates for replacement with the reasons: low resolution, old codec or lack of technical data.
- The badges on the collection posters are divided into three lines: resolution, HDR and additional Dolby Vision profiles; all remain inside the poster.
- The "Seasons/Series" hint is taken over the table and filters without cropping.
- In the history of versions, each change is marked with a color standard badge: new, improvement, correction or change.
- When you first open the updated version, a window is shown with three major changes and a transition to the full story.

## v0.19.9 - Issues history and precise catalog configuration

- In the history of updates, each version is assigned its own name according to the content of the release; detailed descriptions and a single CHANGELOG.md file are saved.
- The signature with the test version number at the bottom of the side menu is removed; the version number remains above the logo.
- In the series table, the title "Seasons/Series" is shortened to "Sez./Ser."; the full signature opens in the corporate prompt.
- In the empty directory, a 164×164 px thematic SVG illustration is added above the message.
- The duplicate icon of the collection has been removed from the collection posters; the aggregate permission badges remain in one line.
- Illumination of the poster boundary when hovering is increased to 2 px.

## v0.19.8 - Navigation without jumps and fixed menu

- The side menu is fixed by the height of the window: the logo remains at the top, the link to the release history is at the bottom; a long list of sections is scrolled separately.
- The logo became a link to the main page of Dashboard.
- When you open a direct link to a movie, series or collection, the page is waiting for the route to be restored and does not show an intermediate Dashboard.
- Timeline markers and version number chips on the change history page have been reduced.
- All records of the release history have been translated into Russian.

## v0.19.7 - History of updates and uniform style of collections

- New page of the release history /changelog: chronology of issues from new to old, cards on the timeline and a link at the bottom of the sidebar.
- Collections: a hat with a poster and background is decorated in the style of film and TV series cards, with a lower dividing boundary.
- Navigation on long lists of seasons: the arrow buttons are enlarged to the full height of the segmented switch, the icons are centered.

## v0.19.6 Unified interface style and independent viewing modes

- The titles of films and TV series in the table are displayed in one line with an ellipsis.
- The genre column is shortened to 125 px; the full list is available in a pop-up prompt.
- The Blu-ray container designation has been changed from Blu-ray Disk to BDVM.
- The system list of dub types is replaced by a proprietary drop-down list; field indentations are aligned.
- Season page switching buttons are aligned relative to the segmented switch.
- Posters and Table modes are saved separately for movies, TV series, collections and smart sections.
- The height of badges in tables and posters, including collections, is reduced to 26 px.

## v0.19.5 – Dub management and improved navigation by season

- Animated indication of saving dubs with process states and successful completion is added.
- For seasonal dubs, the type has been added: dubbing, multi-voice, two-voice, single-voice or author single-voice; SQLite is updated automatically.
- For dub names and +N indicator, branded pop-up prompts are used instead of system ones.
- The logo of the side menu is increased to 164 × 164 px, the signature is decorated with a chip of 14 px, the version is green chip.
- The long lists of seasons are broken down into pages of eight seasons; specials are available separately.
- In the card of the series, similar series based on the general genres of Kodi are added.
- The format of the film container is determined by the file path; a separate badge and table column are added for Blu-ray.
- Genres in the table are shortened by a standard ellipsis; the full list is available when hovering.

## v0.19.4 – Navigation of collections and table design

- The logo in the side menu is located in the center, height 64 px; Kodi Library Manager signature below it.
- The button “All Collections” is placed outside the body-card of the collection, on the level of navigation of the film/series cards.
- Series titles in the table are limited to one line with an ellipsis; the full title is available via title.
- The HDR column is extended to two chips in one line.
- In the table of genres, the ellipsis is left interactive, but without emphasis.
- The selection of seasons is decorated with a segmented switch in the style of card tabs.

## v0.19.3 – Unified catalog address and corporate logo

- Uniform section addresses `/catalog?media=movies`, `/catalog?media=series`, `/catalog?media=collection`.
- Detailed cards `/catalog?media=movies&id=N`, `/catalog?media=series&id=N`, `/catalog?media=collection&id=N`.
- Smart filters are stored in the parameter `smart` It opens with the same catalog route.
- Fixed transitions between categories through filters and side menu buttons, supported back/forward browser and old addresses.
- Added brand logo in the navigation header.
- WALL pages show 48 cards instead of 50: for a grid with six columns, there are no four empty cells at the end of the page.

## v0.19.2 – Editor of dubs and tables of collections

- The buttons of the seasonal dub editor are unified: add, save, cancel.
- After a successful save, a confirmation appears and the editor closes smoothly; if an error is made, the editor remains open.
- Collections and films within collections: fixed size WALL M, WALL switch / Table saved.
- From the table of films inside the collection removed the column of genres.
- A trio of hidden genres has become the usual underlined text in genre size; a pop-up clue remains on top of the filters.
- In the table of the series, the number of dubs shows the list when hovering; by click, the dub tab opens.
- The filter reset button is now text: Reset.

## v0.19.1 — Interface Assembly Correction

- Fixed the missing closing tag `</section>` into `frontend/src/App.vue`which caused Vite to complete the assembly with `Element is missing end tag` on line 201.
- The changes affect only the frontend pattern; the database scheme and dubs do not change.

## v0.19.0 - Seasonal dubs and viewing collections

- Inside the collection, movies can be viewed in WALL or table. The table uses the structure of the general directory of films (number, title, year, genres, resolution, HDR, video codec, rating), without filters.
- In the WALL film collection, resolution/HDR badges and ratings are added, both in the main catalog.
- Filter reset button: SVG dimensions, centering and line thickness are corrected.
- "Similar films" are moved inside the main container of the film page, under the characteristics/voices.
- If the dubs of the film are not added, the table with the empty title is hidden.
- Table: No, season, dubs. Lists are displayed in chips 26 px high, strictly in one line, excess in +N on the right with a hint.
- To transition from the previous version, a single automatic migration for each series is added: for the season, the most common list of episode dubs is selected (with equality - the first). Old episode recordings ** are saved in SQLite for rollback ** and are not shown in the new interface. Before updating, be sure to save a backup of SQLite.
- The number of dubs for episodes and in the table of series is calculated from seasonal records.
- The resolution chips and the number of dubs in the series card are reduced to a height of 26 px.
- Change history continues to be stored in a single file.

## v0.18.0 Dynamic codec filters and updated navigation

- The list of available video codecs in the filters is formed by really synchronized movies or TV series, the missing codecs are hidden.
- HEVC and H.265 are shown as separate symbols without a combined badge; H.264 is also shown separately.
- Genres in the table: a maximum of three on one line, overflow - text "..." with dotted emphasis; the hint is brought to the document level and is not cut by filters.
- Native select years, genres and sorts are replaced by custom dark drop-down lists.
- Filter reset is a compact icon button.
- Navigation: Dashboard, Collections, Movies, Series, then smart filters Watch, Novelty, Anime, Cartoons.
- In the anime, only resolution filters and video codecs are left, plus a reset.
- Empty and service HDR values are not displayed in the characteristics.

## v0.17.0 – Separation of video formats, HDR and video codecs

- Three independent categories of technical data: resolution, HDR, and video codec. The tables have separate columns.
- Codecs on the film and series page are displayed with chips next to quality; normalized HEVC/H.265, H.264, VC-1, AV1, VP9, MPEG-2, MPEG-4.
- Genres of films and TV series: one line, text ellipsis with a hint of other genres.
- Episode dubs: maximum 8 titles, then a +N chip with a hint.
- Navigation: Tree Catalog → Films, Series → Anime, Cartoons, Collections; Anime is animated series, not any series.
- The history of previous editions is saved below.

## v0.16.0 - HDR10+ and specifications of series

- The height of the filters (32px), the radius of rounding and the reset button are unified.
- Added HDR10+ as a separate technical filter for movies and TV series; HDR10 does not include HDR10+.
- In the table of series genres in one line, overflow through +N and a hint.
- HDR and video codec are shown in the characteristics only when data are available.
- In the header of the series, technical tags for synchronized Kodi streamdetails are added.
- The path of the series is calculated from the general episode directory with the exception of the Season N folder.
- Voices of the series are displayed in compact text with vertical separators.
- Retained table/WALL for collections and remember the view from the previous version; in the WALL collections added aggregate quality badges/HDR.

## v0.15.0 - Advanced filters, actors and age ratings

- Catalog: three filter groups (content type/resolution/HDR and video codec). LC is below 1080p.
- Filtering on HDR10, Dolby Vision, HEVC, H.264, H.265 and VC-1 based on Kodi streamdetails.
- WALL mode / table is saved in localStorage during transitions and reboots.
- Dolby Vision: A profile from strHdrDetail is displayed in a chip if data is available.
- Features: actors and roles from Kodi actor_link and actor; age rating from Kodi.
- “Related Movies” has been renamed “Similar Movies”: the algorithm uses the coincidence of genres, giving priority to one collection.
- For new fields, Kodi synchronization is required.

## v0.14.0 – Polishing the interface and pop-up prompts

- Genres in the table of series are stacked in one row according to the actual width of the column; the remaining ones are available through the chip "····" when hovering / focusing.
- Single hover, active, focus-visible effects for buttons, links, fields and directory elements; dark color scheme for select/option and scrollbars.
- The main filters of the catalog have been increased to the height of the drop-down lists of series; WALL cards and tables are not affected.
- Improved effects of cards and the order of overlaying popover when hovering.
- Segmented card tabs have the same top and side indentation; the last line of characteristics without a bottom line.
- The location of the Kodi file is decoded from percent-encoding, including nested bluray:// paths.
- The film's header, after duration, shows the available resolution, HDR, Dolby Vision, and release source chips when determined from metadata or file name.
- Duration is displayed as hours and minutes. When synchronized, the actual duration of the video from Kodi streamdetails.iVideoDuration is preferred for movies; the previous recordings will be updated after synchronization.
- For films without manually entered dubs, an empty state with an add button is added.
- The resolution chips and number of dubs in the series list are unified.

## v0.13.0 – Collection catalog and video quality formats

- "Cartoons" remain in smart filters and, like "See" and "News", do not show the filter panel (search and switch views are saved).
- The collections use a common directory structure: search, separator, S/M/XL dimensions for WALL, WALL/Table switch and basic Movies/Series/Collections chips without additional filters.
- Collections: Repeated title above the cards is removed, the number of collections is shown under the page title.
- Collection table: No, title, number of films, aggregated by film resolution collection and HDR/Dolby Vision.
- In the tables of films and TV series, the resolution is shown by chips “4K”, “1080p”, “LC” (all values below 1080p are red LC).
- In the film card, the NAS path is moved from the characteristics to the description in the cap and supplemented with the folder icon.
- A boundary was added between the card cap and the content; the tabs became a single segmented switch with icons.
- No changes to user dubs or SQLite structure.

## v0.12.0 - Seasonal recording of dubs and improving tables

- “Collections” moved to the third place of the main menu: Dashboard → Catalog → Collections.
- Smart filters are divided into two groups: “New”, “Watch” and, after the separator, “Films”, “Serials”, “Cartoons”.
- There's a line of categories and additional filters hidden on the "News" and "See" pages, and the WALL/table search and switch remain; the "news" and "see" criteria themselves continue to apply.
- The Columns button has been removed from the table mode; dragging column headers is left.
- In the cards of films and series, tabs are represented by buttons with SVG icons and an active state; the lower divider is removed.
- The table of characteristics and the container of tabs are stretched to the full available width.
- The previous individual README-v*.md are combined into this CHANGELOG.md.

## v0.11.0 – Flexible filtering of movies and TV series

- WALL/Table Switch: Two compact icon buttons in a common group, with title and aria-label.
- Table of series: genres are displayed by individual chips.
- Filters of the series: removed the signatures "Year", "Genre", "Sort" (tips are saved in title/aria-label), as well as individual chips "Anime" and "Cartoon", the choice of genre remains on the drop-down list.
- Pages of series: duplicate titles “Characteristics”, “Seasons and episodes”, “Soundtracks · Dubs” are removed inside tabs.
- Dub editor: "Apply to All Series" moves the list from an open editor to ALL episodes of the series. The action rewrites existing voice lists, requires explicit confirmation, and is executed by a single SQLite transaction. Empty lists do not apply.
- New API: POST /api/dubbings/shows/{show_id}/apply-all, JSON {"source_episode_id":123,"names":["Title 1,""Title 2"]}.

## v0.10.0 - New card design and dub catalog

- Main types: Films, Series, Collections.
- Movies: 1080p, 4K, HDR, Dolby Vision.
- Series: drop-down filters year/genre, sorting by name/date of addition/rating/year, anime/cartoon genre chips.
- The list of years and genres is taken from the local copy of Kodi; API /api/shows supports year, genre, sort.
- Exact season/episode counters: actual imported series with season number > 0. Special materials are not included in the main number.
- Film/Series Page: One Characteristics tab instead of two with repeated descriptions.
- Dubs of series: in editing mode, the sub-table under the desired series is revealed, several lines are added, deleted, renamed, saved to SQLite.
- In the series list, dubs are displayed next to rating and quality, like a tag.
- Table of TV series: the Video/HDR column is removed, the number and title are the first, the dubs are the last; the titles are not transferred, the table is scrolled horizontally on narrow screens.
- WALL/Table: Switches are supplemented with icons.

## v0.9.0 Unified navigation and routes

- The poster on the film/series page is fixed at the top edge.
- The list of episodes is expanded, the footage is larger.
- Dubs are stored manually in SQLite in a table `dubbings` separately from Kodi `audio_tracks`.
- Tab "Sound tracks" - table, view / edit, add / rename / remove dubs.
- For TV series, dubs are tied to specific episodes.
- In the table of series, the number of dubs is a whole part of the average for episodes; `+` It means that part of the series has more dubs.
- Manual dubs are saved when Kodi synchronizes. FFprobe scanning is removed from the API and interface.
- The anime and cartoon genres are additional filters within the selected media type.
- HDR badges of series are hidden; the main entities are films, series, collections.

## v0.8.0 – Content Categories and Smart Filters

- The directory separates the main categories of content and additional technical filters.
- Choosing anime disables the film filter and switches the catalog to series; the category can be changed manually.
- For collection posters, sizes S, M and XL have been added.
- The synchronization unit is displayed only on the main panel.
- The series has been added to the smart filter menu.
- When opening the season tab, season 1, if any, is selected, otherwise the first numbered season available.

## v0.7.0 – Series Catalog and Media Library Filters

- Added page addresses and browser history for catalog, smart filters, movies, TV series and collections.
- The content type is selected by the directory switches; individual side menu items are removed at this stage.
- The size of the posters is selected in the directory bar; the cards show resolution, HDR, Dolby Vision and rating.
- The cards received sections of description, technical data, soundtracks and seasons; related films were added.
- Season zero is shown as "Special Materials" only in the presence of episodes.
- Collections are shown only if they contain at least two films.
- Anime filtering is extended to Kodi animated genres.

## v0.6.0 - Smart media library: novelties, viewing and collections

- Menu: Movies and TV series on the same level, color icon of TV series.
- In the WALL title, a maximum of two lines; when hovering a mouse or focusing a keyboard, the full name pops up.
- Sidebar smart filters: Recently Added (added to Kodi in the last 30 days), Continue Watching (saved playback positions), Animated Movies (Kodi animation genres), and Collections (Kodi movie sets).
- For Novelty, Watch and Cartoons, you can switch between movies and TV series.
- Collections: posters from `art` type `set`The cover of the film as a reserve, review, list of films in chronological order and transition to a detailed card.
- SQLite migration without deleting the base: movie `set_id` and `resume_seconds`, the data of the series about addition / incomplete viewing and the table of collections.
- Python: `compileall` successfully.
- Local SQLite: checked migrations, filters for movies and TV series, the issuance of collections and their contents.
- TypeScript block Vue: checked for syntax.
- **Full Vite production build and work with the real MyVideos149 is untested** as npm failed to establish dependencies in the build environment; check for NAS. Backup is recommended before replacing the working version.

## v0.5.0 – Full-screen cards and WALL management

- Full screen cards of movies and TV series instead of a modal window.
- Tabs of seasons and episodes, navigation to the previous and the next element.
- Switching S/M/XL poster sizes, appearance animation and quality filters.

## v0.4.0 - Import of TV series and soundtracks

- Import Kodi series, seasons and episodes to the local catalog.
- Information about audio tracks and technical specifications; the initial version of file analysis.

## v0.3.0 - Analytical panel of the media library

- Dashboard with statistics of the Kodi media library and local directory.
- Graphs of permissions, codecs, genres and viewing status.

## v0.2.1 Improve synchronization and display

- Fix integration with Kodi and directory interface.

## v0.2.0 – First directory with posters and table

- Table catalog and WALL with posters, filters and column settings.
- Manual synchronization with MariaDB Kodi, film card and Premiered year adjustment.

## v0.1.0 – Application Basis and Kodi Connection

- Initial prototype of Kodi Library Manager: FastAPI, Vue, Docker and connection to the Kodi database.
