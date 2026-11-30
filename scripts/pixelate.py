"""Turn the Hokkaido elevation mosaic into pixel art at several pixel sizes.

Each pixel takes the mean elevation of the land inside it (a pixel is land when
at least half of it is land) and is coloured with one of 16 colours.
"""
import json
import warnings
import math
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "data" / "work"
OUT = ROOT / "site" / "data"
Z, TILE = 9, 256

# pixel sizes: base pixels per side (base pixel about 222 m at 43.5°N)
LEVELS = [(16, 72), (8, 36), (4, 18), (2, 9)]
BIG = 72

# 16 colours: sea + 15 elevation classes (lower bound in metres)
SEA = "1f2f4a"
CLASSES = [
    (0, "3f7d4e"), (20, "4e9152"), (50, "64a358"), (100, "82b35e"), (150, "a2bf63"),
    (200, "c0c66b"), (300, "d6bd68"), (400, "d4a35a"), (500, "c3874c"), (650, "a96d44"),
    (800, "8c5a43"), (1000, "6f4c46"), (1200, "6d6670"), (1500, "9a97a6"), (1800, "f1efe9"),
]

PLACES = [
    ("Sapporo", "札幌", 43.0642, 141.3469, "town"),
    ("Asahikawa", "旭川", 43.7706, 142.3650, "town"),
    ("Obihiro", "帯広", 42.9236, 143.1966, "town"),
    ("Hakodate", "函館", 41.7687, 140.7290, "town"),
    ("Kushiro", "釧路", 42.9849, 144.3820, "town"),
    ("Daisetsuzan", "大雪山", 43.6636, 142.8542, "peak"),
    ("Hidaka Mts", "日高山脈", 42.7186, 142.6828, "peak"),
    ("Mt Yotei", "羊蹄山", 42.8269, 140.8114, "peak"),
    ("Mt Rishiri", "利尻山", 45.1786, 141.2422, "peak"),
    ("Shiretoko", "知床", 44.0758, 145.1222, "peak"),
]


def px_to_lonlat(x, y, z=Z):
    n = TILE * 2 ** z
    return x / n * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))


def hexrgb(h):
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def keep_hokkaido(dem, ox, oy):
    """Drop land outside Hokkaido that the rectangle catches (Shimokita in Aomori,
    and islands cut by the eastern frame edge)."""
    land = ~np.isnan(dem)
    lab, n = ndimage.label(land)
    idx = np.arange(1, n + 1)
    cy, cx = np.array(ndimage.center_of_mass(land, lab, idx)).T
    drop = []
    for i, y, x in zip(idx, cy, cx):
        lon, lat = px_to_lonlat(ox + x, oy + y)
        if (lat < 41.6 and lon > 140.6) or lon > 145.4:
            drop.append(i)
    dem = dem.copy()
    dem[np.isin(lab, drop)] = np.nan
    return dem


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    dem = np.load(WORK / "dem.npy")
    ox, oy = np.load(WORK / "origin.npy")
    dem = keep_hokkaido(dem, ox, oy)
    H = math.ceil(dem.shape[0] / BIG) * BIG
    W = math.ceil(dem.shape[1] / BIG) * BIG
    pad = np.full((H, W), np.nan, np.float32)
    pad[:dem.shape[0], :dem.shape[1]] = dem
    dem = pad
    lw, ln = px_to_lonlat(ox, oy)
    le, ls = px_to_lonlat(ox + W, oy + H)

    bounds = np.array([c[0] for c in CLASSES])
    pal = np.array([hexrgb(SEA)] + [hexrgb(c[1]) for c in CLASSES], np.uint8)
    levels = []
    for km, b in LEVELS:
        blocks = dem.reshape(H // b, b, W // b, b)
        landfrac = (~np.isnan(blocks)).mean((1, 3))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            mean = np.nanmean(blocks, (1, 3))
        island = landfrac >= 0.5
        cls = np.where(island, np.digitize(np.nan_to_num(mean), bounds), 0)  # 0 = sea, 1..15
        img = Image.fromarray(pal[cls], "RGB")
        img.save(OUT / f"pixel_{km}km.png", optimize=True)
        counts = np.bincount(cls.ravel(), minlength=16).tolist()
        levels.append({"km": km, "cols": W // b, "rows": H // b, "file": f"data/pixel_{km}km.png",
                       "max": round(float(np.nanmax(np.where(island, mean, np.nan)))), "counts": counts})
        print(km, "km", (H // b, W // b), "max", levels[-1]["max"])

    # the original: continuous colours with hillshade at the base resolution
    land = ~np.isnan(dem)
    z = np.nan_to_num(dem)
    stops = np.array([c[0] for c in CLASSES] + [2300], float)
    cols = np.array([hexrgb(c[1]) for c in CLASSES] + [hexrgb(CLASSES[-1][1])], float)
    rgb = np.stack([np.interp(z, stops, cols[:, k]) for k in range(3)], -1)
    pix = 2 * math.pi * 6378137 / (TILE * 2 ** Z) * math.cos(math.radians(43.5))
    gy, gx = np.gradient(z, pix)
    slope = np.arctan(2.0 * np.hypot(gx, gy))
    aspect = np.arctan2(-gx, gy)
    az, alt = math.radians(315), math.radians(40)
    shade = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect + math.pi)
    shade = np.clip(shade / math.sin(alt), 0, 1.3)
    rgb = np.clip(rgb * (0.55 + 0.45 * shade[..., None]), 0, 255)
    rgb[~land] = hexrgb(SEA)
    Image.fromarray(rgb.astype(np.uint8), "RGB").save(OUT / "relief.jpg", quality=88)
    levels.append({"km": 0, "cols": W, "rows": H, "file": "data/relief.jpg",
                   "max": round(float(np.nanmax(dem))), "counts": None})
    print("relief", (H, W), "max", levels[-1]["max"])

    meta = {
        "bounds": {"west": lw, "north": ln, "east": le, "south": ls},
        "base_m": round(pix),
        "levels": levels,
        "sea": SEA,
        "classes": [{"min": lo, "max": (CLASSES[i + 1][0] if i + 1 < len(CLASSES) else None), "color": c}
                    for i, (lo, c) in enumerate(CLASSES)],
        "places": [{"en": en, "ja": ja, "lat": la, "lon": lo, "type": t} for en, ja, la, lo, t in PLACES],
    }
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
