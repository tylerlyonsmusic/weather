# Weather station (v8)

An always-on weather, alerts, radar and clock display. It works wherever it's opened (US): on first visit it asks for the device's location, or a ZIP code or city, and remembers it (Settings > Location to change). Built to run on an old iPad (iOS 9 Safari),
using free National Weather Service data. Served by GitHub Pages from `index.html`:
https://tylerlyonsmusic.github.io/weather/

- Screens (swipe left/right, or tap the dots): clock, current conditions + outdoor score, next 36 hours, 7-day forecast, watches & warnings, radar
- Radar: built-in map with 25/50/100-mile rings; crawls through the past hour of NEXRAD radar, then the HRRR model's forecast radar (rain/snow/ice colors) up to 18 hours ahead. Tap the map to zoom, tap the time to pause.
- Looks (Settings button): Sleek, Cyberpunk, Home, White, Poconos, Console, Phosphor, Nighttime (auto at night)
- Weather relay: `.github/workflows/weather-relay.yml` runs `relay/fetch.py` about every 10 minutes (one run does 30 refreshes over ~5 hours; the hourly schedule queues the next run) for East Stroudsburg, PA; devices within 40 km use it, everyone else connects directly and publishes the NWS data and pre-stitched radar frames next to the page (`data/`), for iPads too old to connect to NWS directly. Needs Settings > Pages > Source = GitHub Actions.
- Diagnostics: tap the "Updated" text in the footer
- Updates itself: the page checks for a newer version every 15 minutes and reloads
- Address options: `?lat=40.9995&lon=-75.1813&name=Home&rotate=15&theme=cyber&autonight=0&screen=5&test=alert`
