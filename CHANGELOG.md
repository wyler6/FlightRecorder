## 1.1.2 - 2026-12-03

- A flight cut short with Request Stop is now saved as partial (`canceled`), so the full route is still recorded the next time you fly it
- On load, two earlier flights that were cut short this way are marked partial

## 1.1.1 - 2026-11-26

- Chat only shows messages for new flights: "recording" when a new flight starts and "saved" when it lands
- Skipped repeats, discarded phantom recordings, flights resumed after a /reload and the cleanup on load are now silent

## 1.1.0 - 2026-11-25

- Skips routes you already have: a repeat of a saved, complete route (same flight masters, same direction) is not recorded
- `/frec repeats` toggles this (default on); `status` shows it
- When a repeat is recorded anyway, or a complete flight replaces a partial one, only the best copy of that route is kept
- A /reload during a skipped flight no longer starts a "joined mid-flight" recording
- On load, repeat flights already saved (from before this version) are removed, keeping the best copy of each route; a flight waiting to resume after a /reload is left alone

## 1.0.0 - 2026-11-24

- Records every taxi flight: position every 0.5 s, world + continent-map coordinates, hops, zones
- Landing detection by UnitOnTaxi or measured speed
- Resumes after a /reload mid-flight
- Discards recordings that never reach taxi speed
- /frec commands
