"""Every Indian PIN code and the localities (post offices) inside it.

Data: backend/data/pincodes_in.tsv.gz, built by backend/data/build_pincodes.py from GeoNames
(www.geonames.org, CC BY 4.0). 19,238 PIN codes, about 155,000 localities, each with a latitude/longitude.

- load_into_db() fills the `pincodes` table (one row per PIN code; `village` is its best-known locality).
  The demo PIN codes from db/seed.sql (999001-999004) are kept as they are.
- search() powers the employer's location picker: type "110030" or "Mehrauli" and pick the exact locality.
- ensure_pincode() adds a PIN code row on first use, so a database that was never bulk-loaded still works.
"""
import csv
import gzip
import re
import threading
import time
from pathlib import Path
from typing import NamedTuple

from sqlalchemy import text
from sqlalchemy.orm import Session

DATA = Path(__file__).resolve().parents[2] / "data" / "pincodes_in.tsv.gz"


class Place(NamedTuple):
    pincode: str
    place: str
    district: str
    state: str
    lat: float
    lng: float
    main: bool


_lock = threading.Lock()
_places: list[Place] | None = None
_main: dict[str, Place] = {}
_db_only: tuple[float, list[dict]] = (0.0, [])   # PIN codes that exist only in the database (the demo ones)


def places() -> list[Place]:
    global _places
    if _places is None:
        with _lock:
            if _places is None:
                rows: list[Place] = []
                with gzip.open(DATA, "rt", encoding="utf-8", newline="") as f:
                    r = csv.reader(f, delimiter="\t")
                    next(r)
                    for pin, place, district, state, lat, lng, main in r:
                        p = Place(pin, place, district, state, float(lat), float(lng), main == "1")
                        rows.append(p)
                        if p.main or pin not in _main:
                            _main[pin] = p
                _places = rows
    return _places


def main_place(pincode: str) -> Place | None:
    places()
    return _main.get(pincode)


def load_into_db(conn) -> int:
    """Insert one row per PIN code. Existing rows (the demo PIN codes) are left alone. One round trip."""
    places()
    mains = list(_main.values())
    conn.execute(text("""
        INSERT INTO pincodes (pincode, village, district, state, geo)
        SELECT p, v, d, s, ST_SetSRID(ST_MakePoint(lng, lat), 4326)::geography
        FROM unnest(CAST(:p AS text[]), CAST(:v AS text[]), CAST(:d AS text[]), CAST(:s AS text[]),
                    CAST(:lat AS float8[]), CAST(:lng AS float8[])) AS t(p, v, d, s, lat, lng)
        ON CONFLICT (pincode) DO NOTHING"""),
        {"p": [m.pincode for m in mains], "v": [m.place for m in mains], "d": [m.district for m in mains],
         "s": [m.state for m in mains], "lat": [m.lat for m in mains], "lng": [m.lng for m in mains]})
    return len(mains)


def ensure_pincode(db: Session, pincode: str) -> bool:
    """True if the PIN code is in the database, adding it from the data file if needed."""
    if db.execute(text("SELECT 1 FROM pincodes WHERE pincode = :p"), {"p": pincode}).first():
        return True
    m = main_place(pincode)
    if m is None:
        return False
    db.execute(text("INSERT INTO pincodes (pincode, village, district, state, geo) VALUES "
                    "(:p, :v, :d, :s, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography) ON CONFLICT DO NOTHING"),
               {"p": pincode, "v": m.place, "d": m.district, "s": m.state, "lat": m.lat, "lng": m.lng})
    db.commit()
    return True


def _demo_pins(db: Session) -> list[dict]:
    """PIN codes in the database that the data file does not know (the demo ones). Cached for 10 minutes."""
    global _db_only
    if time.monotonic() - _db_only[0] > 600:
        places()
        rows = db.execute(text("SELECT pincode, village, district, state, ST_Y(geo::geometry) AS lat, "
                               "ST_X(geo::geometry) AS lng FROM pincodes WHERE pincode LIKE '999%'")).mappings().all()
        _db_only = (time.monotonic(), [dict(r) for r in rows if r["pincode"] not in _main])
    return _db_only[1]


def _out(p: Place) -> dict:
    m = _main.get(p.pincode, p)
    return {"pincode": p.pincode, "place": p.place, "village": m.place, "district": p.district, "state": p.state,
            "lat": p.lat, "lng": p.lng}


def search(db: Session, q: str, limit: int = 12) -> list[dict]:
    """Digits: localities in PIN codes that start with them. Letters: localities whose name matches.
    Names that start with the text come first; inside a PIN code its best-known locality comes first."""
    q = re.sub(r"\s+", " ", q).strip()
    demo = [{**d, "place": d["village"]} for d in _demo_pins(db)]
    if q.isdigit():
        if len(q) < 3:
            return [d for d in demo if d["pincode"].startswith(q)][:limit] if q.startswith("9") else []
        hits = [p for p in places() if p.pincode.startswith(q)]
        hits.sort(key=lambda p: (p.pincode, not p.main, p.place))
        return ([d for d in demo if d["pincode"].startswith(q)] + [_out(p) for p in hits])[:limit]
    if len(q) < 2:
        return []
    ql = q.lower()
    starts, contains = [], []
    for p in places():
        name = p.place.lower()
        if name.startswith(ql):
            starts.append(p)
        elif ql in name or ql in p.district.lower():
            contains.append(p)
    starts.sort(key=lambda p: (not p.main, len(p.place), p.pincode))
    contains.sort(key=lambda p: (not p.main, p.pincode))
    found = [d for d in demo if ql in d["village"].lower() or ql in d["district"].lower()]
    return (found + [_out(p) for p in starts + contains])[:limit]


def warm_up() -> None:
    """Read the place list in the background when the API starts, so the first search after a wake-up is quick."""
    threading.Thread(target=places, name="pincode-places", daemon=True).start()
