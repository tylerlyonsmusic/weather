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
LAGS = [50, 40, 30, 20, 10, 0]      # minutes before now, oldest first (observed radar)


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


def fetch_tile(layer, z, x, y, stable=False):
    # /c/ = long cache for layers with a fixed timestamp, /cache/ = 5-minute cache for "latest" layers
    base = "https://mesonet.agron.iastate.edu/%s/tile.py/1.0.0/" % ("c" if stable else "cache")
    url = base + "%s/%d/%d/%d.png" % (layer, z, x, y) + ("" if stable else "?_=%d" % int(time.time() // 300))
    b = get(url, binary=True)
    if not b:
        return None
    try:
        return Image.open(io.BytesIO(b)).convert("RGBA")
    except Exception as e:  # noqa: BLE001 - a bad tile must never stop the run
        print("BAD TILE", url, e)
        return None


def stitch(layer, z, vx, vy, scale=1, stable=False):
    """One W x H frame for the view whose top-left is (vx, vy) at zoom z.
    scale=2 builds it from zoom z-1 tiles, enlarged (used for the 3 km HRRR model)."""
    tz = z - (1 if scale == 2 else 0)
    ox, oy = vx / scale, vy / scale
    w, h = W / scale, H / scale
    x0, y0 = int(math.floor(ox)), int(math.floor(oy))
    xs = range(x0 // 256, int(math.ceil(ox + w)) // 256 + 1)
    ys = range(y0 // 256, int(math.ceil(oy + h)) // 256 + 1)
    jobs = [(x, y) for x in xs for y in ys]
    with ThreadPoolExecutor(8) as ex:
        tiles = list(ex.map(lambda j: fetch_tile(layer, tz, j[0], j[1], stable), jobs))
    cw, ch = int(math.ceil(w)) + 2, int(math.ceil(h)) + 2
    canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    good = 0
    for (x, y), t in zip(jobs, tiles):
        if t is not None:
            canvas.paste(t, (x * 256 - x0, y * 256 - y0), t)
            good += 1
    if scale == 1:
        out = canvas.crop((vx - x0, vy - y0, vx - x0 + W, vy - y0 + H))
    else:
        out = canvas.resize((W, H), Image.BILINEAR, box=(ox - x0, oy - y0, ox - x0 + w, oy - y0 + h))
    return out, good


def save_png(img, path):
    """Palette PNG (much smaller, still with transparency) so the old iPad loads frames quickly."""
    try:
        img = img.quantize(colors=96, method=Image.Quantize.FASTOCTREE)
    except Exception as e:  # noqa: BLE001 - fall back to a full-colour PNG
        print("quantize skipped:", e)
    img.save(path, optimize=True)


def hrrr_init():
    """Latest HRRR run the IEM has processed (UTC ms), or None."""
    j = get("https://mesonet.agron.iastate.edu/data/gis/images/4326/hrrr/refd_1080.json")
    if not j or not j.get("model_init_utc"):
        return None
    from datetime import datetime, timezone
    s = j["model_init_utc"].replace("Z", "+00:00")
    try:
        return int(datetime.fromisoformat(s).astimezone(timezone.utc).timestamp() * 1000)
    except ValueError:
        return None


FORECAST_HOURS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 14, 16, 18]   # hours after now (kept only while the model run reaches them)


def radar():
    from datetime import datetime, timezone
    os.makedirs(os.path.join(DATA, "radar"), exist_ok=True)
    now = int(time.time() * 1000)
    base = (now // 300000) * 300000
    init = hrrr_init()
    print("HRRR init:", init and datetime.fromtimestamp(init / 1000, timezone.utc).isoformat())
    fc = []   # (valid_ms, forecast_minutes)
    if init:
        start = (now // 900000) * 900000
        for hrs in FORECAST_HOURS:
            valid = start + hrs * 3600000
            fmin = int(round((valid - init) / 60000 / 15.0)) * 15
            if 0 <= fmin <= 1080:
                fc.append((init + fmin * 60000, fmin))
    # "lags"/"base" and z{z}_{i}.png keep the v6 page working until it updates itself to v7
    info = {"t": now, "base": base, "lags": LAGS, "lat": LAT, "lon": LON, "init": init, "views": {}}
    stamp = init and datetime.fromtimestamp(init / 1000, timezone.utc).strftime("%Y%m%d%H%M")
    for z in ZOOMS:
        cx, cy = wpx(LON, LAT, z)
        vx, vy = js_round(cx - W / 2), js_round(cy - H / 2)
        frames, good_obs = [], 0
        for i, lag in enumerate(LAGS):
            layer = "nexrad-n0q-900913" + ("-m%02dm" % lag if lag else "")
            img, good = stitch(layer, z, vx, vy)
            good_obs += good
            name = "z%d_%d.png" % (z, i)
            save_png(img, os.path.join(DATA, "radar", name))
            frames.append({"k": "o", "v": base - lag * 60000, "f": name})
        hstamp = stamp
        for i, (valid, fmin) in enumerate(fc):
            img, good = stitch("hrrr::REFP-F%04d-%s" % (fmin, hstamp), z, vx, vy, scale=2)
            if not good and hstamp != "0":
                # explicit run name not served (yet): "0" = the latest run the IEM has, which is this same run
                print("HRRR: explicit run %s not served, trying latest-run name" % hstamp)
                hstamp = "0"
                img, good = stitch("hrrr::REFP-F%04d-0" % fmin, z, vx, vy, scale=2)
            if not good:
                continue
            name = "z%d_f%d.png" % (z, i)
            save_png(img, os.path.join(DATA, "radar", name))
            frames.append({"k": "f", "v": valid, "f": name})
        print("radar z%d: %d observed tiles, %d forecast frames" % (z, good_obs, sum(1 for f in frames if f["k"] == "f")))
        if good_obs:
            info["views"]["z%d" % z] = {"vx": vx, "vy": vy, "frames": frames}
    leg = get("https://mesonet.agron.iastate.edu/GIS/legends/REFP.png", binary=True)
    if leg:
        with open(os.path.join(DATA, "refp_legend.png"), "wb") as f:
            f.write(leg)
        info["legend"] = "data/refp_legend.png"
    if info["views"]:
        save("radar.json", info)


if __name__ == "__main__":
    import traceback
    os.makedirs(DATA, exist_ok=True)
    status = {"t": int(time.time() * 1000), "lat": LAT, "lon": LON}
    for name, fn in (("weather", weather), ("radar", radar)):
        try:
            fn()
            status[name] = "ok"
        except Exception:  # noqa: BLE001 - publish whatever we have
            traceback.print_exc()
            status[name] = "failed: " + traceback.format_exc().strip().splitlines()[-1]
    save("relay.json", status)
