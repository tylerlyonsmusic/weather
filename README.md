# Weather station (v7)

An always-on weather, alerts and clock display for an old iPad (iOS 9 Safari),
using free National Weather Service data. Served by GitHub Pages from `index.html`:
https://tylerlyonsmusic.github.io/weather/

- Screens (swipe left/right, or tap the dots): clock, current conditions + outdoor score, next 36 hours, 7-day forecast, watches & warnings, radar
- Radar: built-in map with 25/50/100-mile rings; crawls through the past hour of NEXRAD radar, then the HRRR model's forecast radar (rain/snow/ice colors) up to 18 hours ahead. Tap the map to zoom, tap the time to pause.
- Looks (Settings button): Sleek, Cyberpunk, Home, White, Poconos, Console, Phosphor, Nighttime (auto at night)
- Weather relay: `.github/workflows/weather-relay.yml` runs `relay/fetch.py` about every 10 minutes (each run starts the next; the schedule only restarts the chain) and publishes the NWS data and pre-stitched radar frames next to the page (`data/`), for iPads too old to connect to NWS directly. Needs Settings > Pages > Source = GitHub Actions.
- Diagnostics: tap the "Updated" text in the footer
- Updates itself: the page checks for a newer version every 15 minutes and reloads
- Address options: `?lat=40.9995&lon=-75.1813&name=Home&rotate=15&theme=cyber&autonight=0&screen=5&test=alert`
