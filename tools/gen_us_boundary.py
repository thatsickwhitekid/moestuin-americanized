"""Regenerate the simplified U.S. auto-selection mask from Census 2024 state boundaries."""

import gzip
from io import BytesIO
import json
from pathlib import Path
from struct import unpack_from
from urllib.request import urlopen
from zipfile import ZipFile

URL = "https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_us_state_20m.zip"
OUTPUT = Path(__file__).resolve().parents[1] / "custom_components/moestuin/data/us_boundary.json.gz"


def main() -> None:
    """Package each record's rings with millidegree coordinates."""
    with urlopen(URL, timeout=60) as response:
        archive = ZipFile(BytesIO(response.read()))
    shape = archive.read("cb_2024_us_state_20m.shp")
    offset = 100  # shapefile file header
    states = []
    while offset < len(shape):
        size = unpack_from(">i", shape, offset + 4)[0] * 2
        record = shape[offset + 8 : offset + 8 + size]
        offset += 8 + size
        assert unpack_from("<i", record)[0] == 5  # polygon
        count, points = unpack_from("<2i", record, 36)
        parts = unpack_from(f"<{count}i", record, 44) + (points,)
        rings = []
        for start, end in zip(parts, parts[1:]):
            xy = [unpack_from("<2d", record, 44 + count * 4 + i * 16) for i in range(start, end)]
            rings.append([(round(x * 1000), round(y * 1000)) for x, y in xy])
        states.append(rings)
    OUTPUT.write_bytes(gzip.compress(json.dumps(states, separators=(",", ":")).encode(), mtime=0))


if __name__ == "__main__":
    main()
