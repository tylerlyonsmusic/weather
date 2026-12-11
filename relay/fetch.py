#!/usr/bin/env python3
"""Weather relay for the iPad weather station.

Runs on GitHub Actions every 10 minutes. It downloads the National Weather Service
data the page needs and pre-stitches the radar frames, then saves everything into
the site folder next to index.html. Old iPads (iOS 9) often can't make modern HTTPS
connections to api.weather.gov or the radar servers, but they can load the
github.io page, so they read this copy instead.

Usage: python relay/fetch.py _site
"""
import io
import json
import math
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

LAT = float(os.environ.get("WX_LAT", "40.9995"))   # East Stroudsburg, PA 18302
LON = float(os.environ.get("WX_LON", "-75.1813"))
OUT = sys.argv[1] if len(sys.argv) > 1 else "_site"
DATA = os.path.join(OUT, "data")
UA = "tylerlyonsmusic-weather-station (github.com/tylerlyonsmusic/weather)"
W, H = 976, 612                     # radar view size used by the page
ZOOMS = (8, 7)                      # close and wide views
LAGS = [30, 25, 20, 15, 10, 5, 0]   # minutes before now, oldest first


def get(url, binary=False, tries=3):
    err = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*" if binary else "application/geo+json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                body = r.read()
            return body if binary else json.loads(body)
        except Exception as e:  # noqa: BLE001 - retry anything
            err = e
            time.sleep(2 * (i + 1))
    print("FAIL", url, err)
    return None


def save(name, obj):
    with open(os.path.join(DATA, name), "w") as f:
        json.dump(obj, f, separators=(",", ":"))
    print("saved", name)


def js_round(x):
    return math.floor(x + 0.5)       # same as JavaScript Math.round


def fmt(x):
    return ("%.4f" % x).rstrip("0").rstrip(".")   # same as String(parseFloat(x.toFixed(4)))


def weather():
    loc = fmt(LAT) + "," + fmt(LON)
    pts = get("https://api.weather.gov/points/" + loc)
    if not pts:
        return
    save("points.json", pts)
    p = pts["properties"]
    st = get(p["observationStations"])
    if st:
        save("stations.json", st)
        for f in st.get("features", [])[:3]:
            sid = f["properties"]["stationIdentifier"]
            ob = get("https://api.weather.gov/stations/%s/observations/latest" % sid)
            if ob:
                save("obs_%s.json" % sid, ob)
    for key, name in (("forecast", "forecast.json"), ("forecastHourly", "hourly.json"), ("county", "county.json")):
        if p.get(key):
            d = get(p[key])
            if d:
                save(name, d)
    al = get("https://api.weather.gov/alerts/active?point=" + loc)
    if al is not None:
        save("alerts.json", al)


def wpx(lon, lat, z):
    s = 256 * 2 ** z
    r = math.radians(lat)
    return (lon + 180) / 360 * s, (1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * s


def tile(lag, z, x, y):
    layer = "nexrad-n0q-900913" + ("-m%02dm" % lag if lag else "")
    url = "https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/%s/%d/%d/%d.png?_=%d" % (layer, z, x, y, int(time.time() // 300))
    b = get(url, binary=True)
    if not b:
        return None
    try:
        return Image.open(io.BytesIO(b)).convert("RGBA")
    except Exception as e:  # noqa: BLE001 - a bad tile must never stop the run
        print("BAD TILE", url, e)
        return None


def radar():
    os.makedirs(os.path.join(DATA, "radar"), exist_ok=True)
    now = int(time.time() * 1000)
    info = {"t": now, "base": (now // 300000) * 300000, "lags": LAGS, "lat": LAT, "lon": LON, "views": {}}
    ok_any = False
    for z in ZOOMS:
        cx, cy = wpx(LON, LAT, z)
        vx, vy = js_round(cx - W / 2), js_round(cy - H / 2)
        xs = range(vx // 256, (vx + W - 1) // 256 + 1)
        ys = range(vy // 256, (vy + H - 1) // 256 + 1)
        jobs = [(lag, x, y) for lag in LAGS for x in xs for y in ys]
        with ThreadPoolExecutor(8) as ex:
            tiles = dict(zip(jobs, ex.map(lambda j: tile(j[0], z, j[1], j[2]), jobs)))
        good = 0
        for fi, lag in enumerate(LAGS):
            canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            for x in xs:
                for y in ys:
                    t = tiles.get((lag, x, y))
                    if t is not None:
                        canvas.paste(t, (x * 256 - vx, y * 256 - vy), t)
                        good += 1
            canvas.save(os.path.join(DATA, "radar", "z%d_%d.png" % (z, fi)), optimize=True)
        print("radar z%d: %d tiles" % (z, good))
        if good:
            ok_any = True
            info["views"]["z%d" % z] = {"vx": vx, "vy": vy}
    if ok_any:
        save("radar.json", info)


if __name__ == "__main__":
    import traceback
    os.makedirs(DATA, exist_ok=True)
    status = {"t": int(time.time() * 1000)}
    for name, fn in (("weather", weather), ("radar", radar)):
        try:
            fn()
            status[name] = "ok"
        except Exception:  # noqa: BLE001 - publish whatever we have
            traceback.print_exc()
            status[name] = "failed: " + traceback.format_exc().strip().splitlines()[-1]
    save("relay.json", status)
