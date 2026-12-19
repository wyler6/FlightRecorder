# FlightRecorder

A World of Warcraft **Forever** addon that records the exact path of every flight-path (taxi) trip, plus a web page that draws the recorded routes on Forever's continent maps. Built 2026-11-24 with Claude Code. The user plays characters of both factions on one account. **The repo is public: never write character names into it** (files, data or commit messages). Claude's local memory has them.

## Layout

The repo root is the addon folder, the same pattern as the user's `E:\Projects\HowFarHaveIBeen`.

| Path | What it is |
|---|---|
| `FlightRecorder.toc`, `FlightRecorder.lua` | The addon (interface 16001, no libraries, one file of Lua 5.1) |
| `README.md`, `CHANGELOG.md` | User docs; both ship with the addon |
| `tools/deploy.ps1` | Copies the addon into the game's AddOns folder |
| `tools/flightmap_export.py` | Reads the SavedVariables and writes `map/flights.json` + `map/flights-data.js` (stdlib only). Keys are sorted, because WoW reorders fields on every save, so data commits only show new flights |
| `map/flight_map.html` | The route map page (works from disk and on GitHub Pages) |
| `map/maps/kalimdor.jpg`, `map/maps/eastern_kingdoms.jpg` | Forever continent art, 2004x1336 |
| `map/maps/azeroth.jpg`, `tools/build_world_map.py` | Forever world map art (uiMap 947, both continents), 2004x1336, for the zoomed-out Azeroth view; the script builds it from OpenMap's `MapArt/947_*` |
| `map/Update Flight Map.bat` | What the user double-clicks: runs the exporter, commits and pushes only `map/flights-data.js` (the online map), then opens the local page |
| `.pkgmeta` | Packaging config in case it is ever published to CurseForge; map/ and tools/ don't ship |
| `index.html`, `.nojekyll` | GitHub Pages only: the root page forwards to the map; `.nojekyll` serves files as-is. Neither ships |

`map/flights.json` and `map/flights-data.js` are both generated. `flights.json` is git-ignored; `flights-data.js` is **committed** so the GitHub Pages map shows the flights. The exporter drops `char` and `class`, so the exported data has **no character names or classes**, only `faction`.

## Game environment

- Install: `F:\World of Warcraft\_forever_`. Client 1.60.x, a Classic Era based client, so use the Classic Era API. Addon interface number **16001**.
- AddOns: `F:\World of Warcraft\_forever_\Interface\AddOns\FlightRecorder`. This is a **deployed copy**: never edit it, run `pwsh tools/deploy.ps1` instead.
- Saved data: `F:\World of Warcraft\_forever_\WTF\Account\WYLER6\SavedVariables\FlightRecorder.lua` (account-wide `FlightRecorderDB`).
  - WoW writes it only on `/reload` or logout.
  - Editing it only sticks with WoW fully closed. The user prefers not to close WoW, so don't plan on editing it.
- A brand-new addon folder needs one full game restart. After that, `/reload` picks up changes.
- Never key anything by realm. The character name alone is the key.

## Data format (`FlightRecorderDB`)

`{ version = 1, settings = { enabled, interval = 0.5, quiet, skipRepeats = true }, flights = { ... } }` (plus a short-lived `skipping = { savedAt }` while a skipped flight spans a reload)

Each flight has these fields:
- `char`, `faction`, `class`
- `from`, `to`: node names like "Ratchet, The Barrens"
- `fromNode`, `toNode`: taxi node IDs
- `hops`: multi-stop routes only, `{ {fromName, toName, fromNode, toNode}, ... }` as positional arrays
- `taxiMap`, `continent`: uiMapID, 1414 = Kalimdor, 1415 = Eastern Kingdoms
- `started`: unix time
- `duration`: seconds
- `distance`: world yards, 2D
- `complete`: bool
- `note`: `landed`, `resumed`, `joined mid-flight`, `logout`, `timeout` or `canceled`
- `savedAt`: only on `logout` entries
- `zones`: `{ {t, uiMapID, zoneName}, ... }`
- `points`: `{ {t, y, x, cx, cy}, ... }`
  - `t`: seconds since takeoff
  - `y, x`: `UnitPosition` world coordinates in Blizzard's (posY, posX) order
  - `cx, cy`: 0–1 coordinates on the continent map; may be missing

## How the addon works, and why

- **Takeoff.**
  - `hooksecurefunc("TakeTaxiNode")` captures from/to names, node IDs and hops while the taxi map is open. Node IDs come from `C_TaxiMap.GetAllTaxiNodes(GetTaxiMapID())` via slotIndex → nodeID; hops come from `GetNumRoutes` / `TaxiGetNodeSlot`.
  - Recording starts when `UnitOnTaxi("player")` is true **and** the pick is at most 15 s old. It is checked on `PLAYER_CONTROL_LOST` and 0.5/1.5/3 s after the pick.
- **Sampling.** Every 0.5 s. A sample is skipped if the player moved under 0.5 yd. Continent coordinates come from walking `C_Map.GetMapInfo` parents up to mapType Continent (2), then calling `C_Map.GetPlayerMapPosition(continentID)`.
- **Landing.** This is the tricky part. On this client **`UnitOnTaxi` can stay true after landing** (first seen in the OneForAll addon's `Flights.lua`).
  - Landing is detected when `UnitOnTaxi` is false **or** the speed is below 20 yd/s for 3 s after it was at least 20 once. Taxis fly about 30 yd/s.
  - Speed is **measured from `UnitPosition` deltas** between ticks, with `GetUnitSpeed` only as a fallback. Either source can mark the flight as "fast".
- **Phantom guard.** If taxi speed is never reached within 10 s, the recording is discarded. This covers a stuck `UnitOnTaxi`, clicking a flight you can't afford, or a loading screen.
- **/reload mid-flight.**
  - `PLAYER_LOGOUT` saves the partial flight with `note = "logout"` and `savedAt`.
  - `PLAYER_ENTERING_WORLD` (immediately and again 2 s later) resumes it if `UnitOnTaxi` and `savedAt` was at most 120 s ago.
  - A resumed recording that never reaches speed is put back exactly as it was saved.
- **Safety.** There is a 30-minute timeout. All handlers run through one pcall wrapper that prints the first error once.
- **Repeats (1.1.0).** A taxi route always flies the same path, so repeats are skipped.
  - **Route key:** `routeKey()` is the node-ID chain: `fromNode>toNode`, or `hops[1][3]>hops[i][4]…` for multi-stop routes. Direction matters, and a nil ID means "never skip".
  - **At takeoff:** with `settings.skipRepeats` on (the default), `tryStart` silently doesn't record when a complete flight with the same key exists.
  - **After a flight:** `finish()` runs `keepBest()`, which keeps one flight per key: complete first, then most points, then newest. A complete flight therefore replaces a partial one. `onLogout`/`abortRecording` never prune, so the resume path stays intact.
  - **Reload during a skipped flight:** it persists `db.skipping = { savedAt }`, so `onEnteringWorld` doesn't start a "joined mid-flight" recording of it.
  - **On load:** `pruneRepeats()` runs in `ADDON_LOADED` and applies the same keep-best rule to the whole list (survivors keep their order, nil keys are untouched), so repeats saved before 1.1.0 disappear. It never touches a resumable `logout` entry (saved at most 120 s ago), which must stay last for the resume path.
- **Chat (1.1.1).** The user asked for chat output only for new flights: "recording X -> Y" at takeoff (not on a resume) and "saved ..." at landing. Skipped repeats, discarded phantom recordings, resumes and the load-time cleanup are silent. Slash-command replies (`say_always`) are unaffected.
- **Request Stop (1.1.2).** `hooksecurefunc("TaxiRequestEarlyLanding")` sets `flight.stopRequested` on the recorded flight; the taxi then lands at the next stop and the flight is partial. `landNote()` returns `canceled, false` for it, so the repeat-skip doesn't block the full route later, and `finish()` clears the flag and adds " (stopped early, partial)" to the saved line. The flag is on the flight, not on `rec`, so it survives a /reload and resume. `STOPPED_EARLY` (started time -> route key) plus `fixStoppedEarly()` run once per load before `pruneRepeats()` and mark the two flights saved as complete before 1.1.2 as `canceled`; silent and idempotent.
- **Slash commands:** `/frec` and `/flightrec`, with `status`, `list [n]`, `delete <i>`, `clear confirm`, `on`/`off`, `quiet`, `repeats`, `interval <s>`.
- **First real test, 2026-11-24:** a Horde character, Ratchet → Crossroads → Freewind Post, 4:13, 7,616 yd, 505 points, no gap over 0.6 s, correct hops and zones.

## The map page

- **File format.** It's a single file with **no `<!doctype>`, `<html>`, `<head>` or `<body>` on purpose**. It was made that way for the claude.ai Artifact publisher (no longer used), and browsers are fine with it. It starts with `<meta charset="utf-8">` (without it Chromium sometimes decodes the file:// page as Windows-1252 and "→" shows as "â†’"), then `<title>`, then `<meta name="claude:search">`, then `<meta name="viewport">`, then `<meta name="claude:viewport-fit-sides" content="cover">`, then `<style>`.
- **Layout (2026-12-13, user picked "full-screen map").** The map fills the window on a dark gradient (warm gray in the light theme). Everything floats over it as semi-opaque panels:
  - top left: continent tabs and faction chips;
  - top center: a pill search bar;
  - right: a 380px drawer with stats, the list and the key, which collapses to "Flights · N";
  - bottom right: zoom +, − and reset;
  - bottom left: the replay card.
  Under 900px the drawer is a bottom sheet, folded by default. Fonts: Marcellus (names, headings, figures), Alegreya Sans (UI), IBM Plex Mono (numbers).
  - **No `backdrop-filter`, SVG/CSS filters or blend modes**: the panels sit over a map that pans and zooms, so they'd jank it.
  - **Safe rect.** `measure()` computes the part of the view not covered by the drawer and top bars. `homeView()` fits the union of the drawn routes into it (1.4 margin, scale between minS and 3×minS; the whole map if no routes). Load, a continent switch, Reset, clearing the search and the drawer toggle all go there; `state.atFit` means "at homeView()". Zooming out still reaches the whole map.
- **Azeroth view (2026-12-19, user asked for "one more zoom out layer with both continents").** A third view, uiMap 947, shows both continents on `maps/azeroth.jpg` (no zoom tiles). Tabs: Azeroth · Kalimdor · Eastern Kingdoms. The default view on load is still the latest flight's continent.
  - **Coordinates.** The pure block `==WORLD-START==`/`==WORLD-END==` holds `CONT_RECT` (each continent canvas's l, r, t, b on the 947 map, from `continent_rect()` in `tools/build_hires_maps.py`), `ptsInView`, `contToWorldView` and `worldToContView`. A continent point goes to `(l + cx*(r-l), t + cy*(b-t))`. Everything that draws or measures routes goes through `vpts(f)` and `drawnIn(f)`. Alignment was checked by drawing Ratchet → Freewind Post and Tarren Mill → Undercity on azeroth.jpg; the world painting may sit ~3 canvas px off the continent art, but no offsets were added.
  - **Semantic zoom (`zoomSwitch`).** It works with the wheel, the +/− buttons, the keys and pinch (pinch untested).
    - Zooming out below a continent's minS switches to Azeroth with the continent kept where it was on screen, then eases for 260 ms to Azeroth's home view.
    - In Azeroth, zooming in switches into the continent under the focus point once its scale reaches the continent's minS × 1.05. The split is world x 480/1002 (`SPLIT_X`).
    - Input is ignored during a switch (`transitUntil`); there is no ping-pong.
    - All three base images are preloaded, so switches don't flash. The pin carries over, and the replay is rebuilt paused.
  - **In Azeroth:**
    - Town markers show; names only for the hovered or pinned route.
    - Faint "Kalimdor" and "Eastern Kingdoms" names on the art can be clicked to zoom in.
    - A search never switches away from Azeroth.
- **Glow and flyers.** Each route has a wide, faint faction-colored glow stroke under the halo. Light streaks loop along every drawn route at ×30, several per route: one every 75 s of recorded flight (`FLY_GAP`, at least 2; user asked for more on 2026-12-13), drawn on `canvas#flyers` **outside `.stage`, in screen coordinates**. That keeps the route SVG from repainting each frame and avoids `will-change` inside the stage. Flyers fade at the ends of the loop and within 14 screen px of town markers and label boxes, so they never cover town names. No flyers under reduced motion; the loop also stops when the tab is hidden or nothing is drawn.
- **Stats.** `statsOf(flights)` sits between `==STATS-START==`/`==STATS-END==` and shows flights, distance, time in the air, places and the longest flight, for the same set as the list. There's no "most flown": the addon skips repeat routes, so nearly every route appears once.
- **Town clicks.** Clicking a town label or marker (`data-town`) fills From, then To. When both are set, or the town equals From, the click restarts with From = town. Goes through the same press logic as route clicks; a town wins over a route.
- **Search.** From/To pill bar at the top (`searchFrom`, `searchTo`, a datalist of place names, swap, Clear). The pure functions `normQuery`, `stopsOf`, `matchStops` and `routeMatches` sit between `==SEARCH-START==`/`==SEARCH-END==`. A query matches full stop names ("barrens" works), ignoring case and punctuation, and stops along the way count: From matches any stop but the last, To any stop but the first, and with both, From must come before To. The search filters the list, the map and the continent counts, switches continent if only the other one has matches, and fits the view to the matches on `change` (`fitRoutes(ids)`).
- **Map clicks.** Each route has an invisible wide hit line. Hovering shows a tooltip. A press that moves under 5 px is a click: on a route it pins it, on empty map it unpins. Because the view captures the pointer, the route is read from `pointerdown`'s target, not from a `click` event.
- **Replay.** A pinned route gets a card at the bottom left with play/pause, a scrubber (`replayScrub`) and a ×10/×30/×100 speed button. A gold marker flies the recorded `t` and the flown part is revealed with dasharray. `posAt(pts, t, nw, nh)` sits between `==REPLAY-START==`/`==REPLAY-END==`. Under reduced motion only the scrubber shows.
- **Data loading.** `flights-data.js` sets `window.FLIGHT_DATA`. That makes it work from `file://`, where `fetch` is blocked. Otherwise it fetches `flights.json`.
- **No header, no file loading.** At the user's request the title, stats line and the "Load FlightRecorder.lua" loader were removed; the page starts with the continent, faction and zoom bar, and only shows the exported data. There's no drag-and-drop, no `parseLua` and no localStorage; at start-up it removes the old `flightmap.loaded.v1` key once. If the data can't load, the map note says so.
- **Drawing.**
  - Points are `[t, cx, cy]`, and pixel = (cx × naturalWidth, cy × naturalHeight).
  - **Faction only, no characters.** Routes are colored by faction: Alliance `#1b55a0`, Horde `#b3231a`, unknown faction ("Other") `#3a6a2c`. The legend has one toggle per faction, and list rows show the faction. No character name or class appears anywhere on the page or in the published data (the exporter drops `char` and `class`). The user asked for this; don't bring back per-character colors, filters or names.
  - Start (circle) and end (diamond) markers, labels and direction arrows keep a constant screen size through the `scaled` list and `applyScaled()`.
  - `arrowSpots()` places about one arrow per 80 map px, with the heading smoothed over 5% of the path. Arrows are drawn **only under reduced motion** (user, 2026-12-13): otherwise the flyers show the direction. The key's "the way you flew" entry shows only then too.
  - The hovered or pinned route gets marching dashes, which are turned off under `prefers-reduced-motion`.
- **Zoom.** Every view change goes through `setView`. Three rules keep zoomed views sharp, all confirmed with headless screenshots:
  - **`will-change`.** `.stage` must NOT have a permanent `will-change: transform`, or Chromium stretches a low-res raster and lines and labels turn blocky. `setView` sets it during changes and clears it 150 ms after the last one.
  - **Line widths.** `vector-effect: non-scaling-stroke` doesn't undo a CSS transform on an ancestor HTML element. Route stroke widths and dashes are therefore `calc(Npx * var(--k))`, with `--k = 1/s` set on the svg.
  - **Tiles.** `updateTiles` (debounced 120 ms) shows z=1 tiles when `s × devicePixelRatio` is over 1 and z=2 tiles when it's over 2, inside `#tiles` between the base img and the svg. Lower levels stay as a backdrop until the higher ones load, the DOM holds at most ~150 tiles, and missing tiles are ignored. Tiles carry a 2 px overlap gutter and are drawn at exact scale; stretching them causes seams.
  - Zoom is capped at `max(fit×4, 6)`.
- **Map art.** Built from the OpenMap addon's Forever tiles: https://github.com/openmap-world/openmap, `OpenMap/Media/Textures/Forever/MapArt/<1414|1415>_<1..12>.tga`.
  - The tiles form a 4x3 grid of 256 px (1024x768). Crop the top-left 1002x668 (the uiMap canvas), then Lanczos 2x to 2004x1336, JPEG quality 88.
  - Alignment was verified by drawing real flights on both maps: Ratchet → Freewind Post on Kalimdor, Tarren Mill → Undercity on Eastern Kingdoms.
- **Zoom tiles (sharp art).** `tools/build_hires_maps.py` (Python + Pillow, `py -I`) builds them from OpenMap's `Media/Textures/Forever/MapZones/<i>_<j>.blp`: every zone map composited at full detail, pinned to OpenMap commit `6c2299f6…`, downloaded to `.cache/` (git-ignored).
  - Output: `map/tiles/<kalimdor|eastern_kingdoms>/<z>/<col>_<row>.jpg`, 512 px tiles from the top-left with edge tiles cropped. z=1 is 4008x2672 (8x6 tiles) and z=2 is 8016x5344 (16x11), the same frame as the base jpgs. About 12 MB in all, committed for GitHub Pages.
  - Mapping: tile (i, j) covers world (uiMap 947 art units) x = i*31.875 + (p-1)/16; the continent rectangles on the world map come from UiMapAssignment (embedded in the script). Verified 2026-11-25 by drawing real flights on the 8016 px images (dots on Ironforge, Thelsamar, Menethil, Ratchet, Auberdine…) and by block-matching against the base (median shift 0).
  - The open sea and land no zone covers are still the soft base art; Orgrimmar and Undercity look smeared in OpenMap's art too.
  - The art is Blizzard's, not covered by OpenMap's MIT license; see OpenMap's `OpenMap/Media/Textures/Forever/NOTICE.md`. It has no rule against reposting, and OpenMap hosts the same tiles publicly.
- **GitHub.** https://github.com/wyler6/FlightRecorder (public since 2026-11-24).
  - GitHub Pages serves `main` from the root: https://wyler6.github.io/FlightRecorder/ forwards to `map/flight_map.html`.
  - `Update Flight Map.bat` updates the online flights by itself: after the export it commits only `map/flights-data.js` ("Update flight data", no Co-Authored-By) and pushes. If nothing changed it skips the commit; if git is missing it skips publishing; on a commit or push failure it pauses with a message. It always opens the local page at the end. To test it without opening the browser, run a copy without the last `start` line.
  - Never commit anything containing the user's Windows user folder path (it is their real name). Use `%LOCALAPPDATA%` or the `py` launcher instead.
  - Never commit character names either.
  - History was rewritten twice on 2026-11-24 to remove both, each time followed by deleting and recreating the GitHub repo, since a force-push leaves old commits reachable from the Activity page.
- **No claude.ai copy.** The user had the private claude.ai Artifact copy deleted on 2026-12-13. Don't republish the page to claude.ai; the local page and GitHub Pages are the only copies.
  - Page rules still kept (from its Artifact days):
    - fonts only from Google Fonts
    - no other external resources
    - colors as tokens with light and dark blocks
    - side gutter `max(16px, env(safe-area-inset-*))`
    - no alert/confirm/prompt or download links

## Checking work without the game or a browser

- **Lua.** `.venv/` (git-ignored) has `luaparser` and `lupa`.
  - **Syntax:** run `luaparser.ast.parse` on the file.
  - **Logic:** `.venv/Scripts/python tools/test_addon.py` loads the real `FlightRecorder.lua` into a mocked WoW API on real Lua 5.1 (`lupa.lua51`) and simulates flights, skips, reloads and resumes. Add a test for any logic change. Disabling the skip check makes 4 tests fail, so the tests do catch regressions.
  - The mock is a reading of the client API, so in-game behavior is still confirmed on the user's next flight.
- **JavaScript.** Deno is at `%LOCALAPPDATA%\Microsoft\WinGet\Packages\DenoLand.Deno_Microsoft.Winget.Source_8wekyb3d8bbwe\deno.exe`.
  - Extract the main inline `<script>` and run `deno check --no-config`.
  - For logic, eval `flights-data.js` with `globalThis.window = globalThis`, cut out the marked blocks (NORMALIZE, ARROWS, SEARCH, REPLAY, STATS, WORLD) and call the pure functions (`normFlight`, `arrowSpots`, `routeMatches`, `posAt`, `statsOf`).
  - **Headless screenshots of a scripted state:** copy the page to the scratch dir with `<base href="file:///E:/Projects/FlightRecorder/map/">` prepended, then append a `<script>` that fills the search boxes or clicks a row. `--disable-gpu` makes zoomed shots look blocky even when the page is fine, so shoot zoom checks without it (still headless). With the flyer animation running, `--virtual-time-budget` captures can show a stale, blurry stage; real-time capture through the DevTools protocol (headless, no window) gives the true picture. Headless windows can't be narrower than ~500px, so test 400px inside an iframe.
- **Python.** `%LOCALAPPDATA%\Programs\Python\Python310\python.exe`; the `py` launcher also works.
- **Map alignment.** Draw a flight's cx/cy onto the jpg with Pillow, in the venv, and look at it with the Read tool. Pillow (and numpy) live in `.venv` (installed 2026-12-19); the global `py` has no Pillow, so run the map scripts with `.venv/Scripts/python -I`.

## User preferences

- **Never open the user's browser.** No Chrome/browser tools, and no `start` on an .html, unless they ask. Tell subagents the same.
  - Exception (user OK'd 2026-11-24): **headless** Edge (`C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`, no visible window) may render the page to screenshots to check how it looks. Nothing may appear on the user's screen.
- The user's global CLAUDE.md (architect and delegate) applies here too.
- Keep answers short and plain. Say what was verified and what wasn't.
- **American spelling everywhere**: replies, docs, comments, UI text, commit messages (color, gray, license, -ize).

## Ideas not done yet

- Draw the recorded routes on the **in-game** world map as well (it was discussed; the user chose the web page first).
- Get **every** route exactly from the client's `TaxiPathNode` table. OneForAll's `Data/FlightPaths.lua` was generated from it, but that extraction tool isn't on this PC.
- Arrows follow the recorded path, so take-off hooks and landing circles can still tilt one.
- Release on CurseForge like HowFarHaveIBeen; `.pkgmeta` is ready and the GitHub repo exists; it would still need a LICENSE.

## Related code to read (read-only)

- `F:\World of Warcraft\_forever_\Interface\AddOns\OneForAll\Flights.lua`: flight times and the `UnitOnTaxi` landing workaround.
- `E:\Projects\HowFarHaveIBeen\Core.lua`: position reading (`UnitPosition`, C_Map fallback). `tools\deploy.ps1` there is the original deploy script.
