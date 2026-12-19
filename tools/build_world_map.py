"""Build the Azeroth world map art (uiMap 947) for the map page's zoomed-out view.

Run:  .venv/Scripts/python -I tools/build_world_map.py

Art source: the OpenMap addon (https://github.com/openmap-world/openmap, MIT code; the art is
Blizzard's, see its OpenMap/Media/Textures/Forever/NOTICE.md), MapArt/947_1..12.tga at the pinned
commit below: the same 12-tile set the continent jpgs were built from.

Recipe (as for map/maps/kalimdor.jpg and eastern_kingdoms.jpg): the tiles form a 4x3 grid of 256 px
(1024x768, tile k at column (k-1)%4, row (k-1)//4). Crop the top-left 1002x668 (the uiMap canvas),
Lanczos 2x to 2004x1336, JPEG quality 88, written to map/maps/azeroth.jpg.

It also prints each continent's rectangle on this map (l, r, t, b as fractions), from
build_hires_maps.continent_rect(): the page's CONT_RECT. A continent point (cx, cy) in 0..1 sits at
(l + cx*(r - l), t + cy*(b - t)) on the world map.
Downloads are cached in .cache/openmap/<sha>/MapArt/ (git-ignored). Safe to re-run.
"""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_hires_maps import CONTINENTS, RAW, ROOT, SHA, continent_rect, fetch  # noqa: E402

ART_URL = RAW + "Media/Textures/Forever/MapArt/947_%d.tga"
CACHE = os.path.join(ROOT, ".cache", "openmap", SHA, "MapArt")
OUT = os.path.join(ROOT, "map", "maps", "azeroth.jpg")


def main():
    sheet = Image.new("RGB", (1024, 768))
    for k in range(1, 13):
        p = os.path.join(CACHE, "947_%d.tga" % k)
        fetch(ART_URL % k, p)
        tile = Image.open(p)
        tile.load()
        if tile.size != (256, 256):
            raise SystemExit("unexpected tile size %s for %s" % (tile.size, p))
        sheet.paste(tile.convert("RGB"), (((k - 1) % 4) * 256, ((k - 1) // 4) * 256))
    img = sheet.crop((0, 0, 1002, 668)).resize((2004, 1336), Image.LANCZOS)
    img.save(OUT, "JPEG", quality=88, optimize=True)
    print("wrote %s (%dx%d, %.0f KB)" % (OUT, img.size[0], img.size[1], os.path.getsize(OUT) / 1024))
    for name, c in CONTINENTS.items():
        l, r, t, b = continent_rect(c)
        print("%d %s: l=%.9f r=%.9f t=%.9f b=%.9f" % (c["uimap"], name, l, r, t, b))


if __name__ == "__main__":
    main()
