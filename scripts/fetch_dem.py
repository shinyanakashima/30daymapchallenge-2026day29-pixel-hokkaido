"""Download GSI elevation tiles (dem_png) for Hokkaido and build one mosaic.

Source: Geospatial Information Authority of Japan (GSI), elevation tiles (DEM10B).
"""
import math
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "cache"
WORK = ROOT / "data" / "work"

Z = 9            # about 220 m per pixel at 43.5°N
TILE = 256
BOUNDS = (139.3, 41.3, 146.0, 45.6)   # W, S, E, N
URL = "https://cyberjapandata.gsi.go.jp/xyz/dem_png/{z}/{x}/{y}.png"


def lonlat_to_px(lon, lat, z=Z):
    n = TILE * 2 ** z
    s = math.sin(math.radians(lat))
    return (lon + 180.0) / 360.0 * n, (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n


def fetch(tx, ty):
    path = CACHE / f"{Z}_{tx}_{ty}.png"
    if path.exists():
        return path
    for i in range(5):
        try:
            req = urllib.request.Request(URL.format(z=Z, x=tx, y=ty), headers={"User-Agent": "pixel-hokkaido/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                path.write_bytes(r.read())
            return path
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(2 ** i)
        except Exception:
            time.sleep(2 ** i)
    raise RuntimeError(f"failed {tx},{ty}")


def decode(path):
    a = np.asarray(Image.open(path).convert("RGB")).astype(np.int64)
    v = (a[..., 0] << 16) + (a[..., 1] << 8) + a[..., 2]
    h = np.where(v < 2 ** 23, v, v - 2 ** 24).astype(np.float32) * 0.01
    h[v == 2 ** 23] = np.nan     # no data = sea
    return h


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    w, s, e, n = BOUNDS
    x0, y0 = lonlat_to_px(w, n)
    x1, y1 = lonlat_to_px(e, s)
    tx0, ty0, tx1, ty1 = int(x0 // TILE), int(y0 // TILE), int(x1 // TILE), int(y1 // TILE)
    tiles = [(tx, ty) for ty in range(ty0, ty1 + 1) for tx in range(tx0, tx1 + 1)]
    with ThreadPoolExecutor(6) as ex:
        paths = list(ex.map(lambda t: fetch(*t), tiles))
    dem = np.full(((ty1 - ty0 + 1) * TILE, (tx1 - tx0 + 1) * TILE), np.nan, np.float32)
    for (tx, ty), p in zip(tiles, paths):
        if p is not None:
            dem[(ty - ty0) * TILE:(ty - ty0 + 1) * TILE, (tx - tx0) * TILE:(tx - tx0 + 1) * TILE] = decode(p)
    # crop to the bounds
    c0, r0 = int(x0) - tx0 * TILE, int(y0) - ty0 * TILE
    c1, r1 = int(x1) - tx0 * TILE, int(y1) - ty0 * TILE
    dem = dem[r0:r1, c0:c1]
    np.save(WORK / "dem.npy", dem)
    np.save(WORK / "origin.npy", np.array([int(x0), int(y0)], np.int64))
    print(len(tiles), "tiles; mosaic", dem.shape, "max", np.nanmax(dem))


if __name__ == "__main__":
    main()
