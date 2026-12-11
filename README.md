# Weather station (v5)

An always-on weather, alerts and clock display for an old iPad (iOS 9 Safari),
using free National Weather Service data. Served by GitHub Pages from `index.html`:
https://tylerlyonsmusic.github.io/weather/

- Screens (swipe left/right, or tap the dots): clock, current conditions + outdoor score, next 36 hours, 7-day forecast, watches & warnings, radar
- Radar: built-in map with 25/50/100-mile rings, animated NEXRAD mosaic from the Iowa Environmental Mesonet (tap the map to zoom); falls back to http, then the NWS loop GIF
- Themes: Sleek, Cyberpunk, Home, White, Nighttime (auto at night)
- Updates itself: the page checks for a newer version every 15 minutes and reloads
- Address options: `?lat=40.9995&lon=-75.1813&name=Home&rotate=15&theme=cyber&autonight=0&screen=5&test=alert`
