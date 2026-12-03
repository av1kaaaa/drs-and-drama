"""Data access layer for DRS & DRAMA.

Everything is derived from the Ergast-style CSVs in /data. The files are
loaded once at import time and aggregates are cached, which keeps the
read-only frontend fast without needing a populated database.
"""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from datetime import date
from functools import lru_cache
from pathlib import Path

from django.conf import settings

DATA_DIR = Path(settings.BASE_DIR) / "data"
PHOTO_MANIFEST = DATA_DIR / "driver_photos.json"


def _json_file(path: Path) -> dict:
    import json

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


DRIVER_PHOTOS = _json_file(PHOTO_MANIFEST)


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------

def _rows(filename: str) -> list[dict]:
    with open(DATA_DIR / filename, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _clean(value):
    if value is None:
        return None
    value = value.strip()
    if value in ("", "\\N", "N/A"):
        return None
    return value


def _int(value, default=None):
    value = _clean(value)
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _float(value, default=None):
    value = _clean(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _date(value):
    value = _clean(value)
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Core entities
# ---------------------------------------------------------------------------

TEAM_COLORS = {
    "red_bull": "#3671C6",
    "ferrari": "#E8002D",
    "mercedes": "#27F4D2",
    "mclaren": "#FF8000",
    "aston_martin": "#229971",
    "alpine": "#FF87BC",
    "williams": "#64C4FF",
    "rb": "#6692FF",
    "racing_bulls": "#6692FF",
    "sauber": "#52E252",
    "kick_sauber": "#52E252",
    "haas": "#B6BABD",
    "audi": "#BB0A30",
    "cadillac": "#C8A45C",
    "racing_point": "#F596C8",
    "renault": "#FFD800",
    "toro_rosso": "#C00000",
    "alphatauri": "#5E8FAA",
    "lotus_f1": "#FFB800",
    "brawn": "#B8FD6C",
    "toyota": "#CC0000",
    "bmw_sauber": "#293E8C",
    "benetton": "#00A551",
    "jordan": "#F7C600",
    "minardi": "#F5D400",
    "jaguar": "#0B6E4F",
    "bar": "#E4002B",
    "force_india": "#F596C8",
    "marussia": "#6E6E6E",
    "caterham": "#007A33",
    "lotus_racing": "#C5A000",
}

_FALLBACK_COLORS = ["#E10600", "#00D2BE", "#FF8700", "#3671C6", "#B6BABD", "#9B59B6", "#F1C40F"]

NATIONALITY_CODES = {
    "British": "GBR", "German": "GER", "Italian": "ITA", "French": "FRA",
    "Spanish": "ESP", "Dutch": "NED", "Brazilian": "BRA", "Finnish": "FIN",
    "Australian": "AUS", "Mexican": "MEX", "Canadian": "CAN", "Japanese": "JPN",
    "Monegasque": "MON", "Austrian": "AUT", "Swiss": "SUI", "Belgian": "BEL",
    "American": "USA", "Argentine": "ARG", "Argentinian": "ARG", "Swedish": "SWE",
    "Danish": "DEN", "Russian": "RUS", "Polish": "POL", "Thai": "THA",
    "Chinese": "CHN", "New Zealander": "NZL", "South African": "RSA",
    "Portuguese": "POR", "Colombian": "COL", "Venezuelan": "VEN",
    "Malaysian": "MAS", "Indonesian": "INA", "Irish": "IRL", "Hungarian": "HUN",
    "Czech": "CZE", "Indian": "IND", "Turkish": "TUR", "Chilean": "CHI",
    "Uruguayan": "URU", "Rhodesian": "RHO", "East German": "GDR",
    "Finnish": "FIN", "Swiss": "SUI", "Liechtensteiner": "LIE",
}


def team_color(color_ref: str, seed: int = 0) -> str:
    if color_ref in TEAM_COLORS:
        return TEAM_COLORS[color_ref]
    return _FALLBACK_COLORS[seed % len(_FALLBACK_COLORS)]


def nat_code(nationality: str | None) -> str:
    if not nationality:
        return "---"
    return NATIONALITY_CODES.get(nationality, nationality[:3].upper())


# ---------------------------------------------------------------------------
# Raw tables
# ---------------------------------------------------------------------------

DRIVERS: dict[int, dict] = {}
for row in _rows("drivers.csv"):
    did = _int(row["driverId"])
    if did is None:
        continue
    forename = _clean(row["forename"]) or ""
    surname = _clean(row["surname"]) or ""
    DRIVERS[did] = {
        "id": did,
        "ref": _clean(row["driverRef"]),
        "number": _int(row.get("number")),
        "code": _clean(row.get("code")) or (surname[:3].upper() if surname else "???"),
        "forename": forename,
        "surname": surname,
        "name": f"{forename} {surname}".strip(),
        "dob": _date(row.get("dob")),
        "nationality": _clean(row.get("nationality")),
        "url": _clean(row.get("url")),
    }

CONSTRUCTORS: dict[int, dict] = {}
for row in _rows("constructors.csv"):
    cid = _int(row["constructorId"])
    if cid is None:
        continue
    ref = _clean(row["constructorRef"])
    CONSTRUCTORS[cid] = {
        "id": cid,
        "ref": ref,
        "name": _clean(row["name"]),
        "nationality": _clean(row.get("nationality")),
        "url": _clean(row.get("url")),
        "color": team_color(ref, cid),
    }

CIRCUITS: dict[int, dict] = {}
for row in _rows("circuits.csv"):
    cid = _int(row["circuitId"])
    if cid is None:
        continue
    CIRCUITS[cid] = {
        "id": cid,
        "ref": _clean(row["circuitRef"]),
        "name": _clean(row["name"]),
        "location": _clean(row.get("location")),
        "country": _clean(row.get("country")),
        "lat": _float(row.get("lat")),
        "lng": _float(row.get("lng")),
        "alt": _int(row.get("alt")),
        "url": _clean(row.get("url")),
    }

RACES: dict[int, dict] = {}
for row in _rows("races.csv"):
    rid = _int(row["raceId"])
    if rid is None:
        continue
    RACES[rid] = {
        "id": rid,
        "year": _int(row["year"]),
        "round": _int(row["round"]),
        "circuitId": _int(row["circuitId"]),
        "name": _clean(row["name"]),
        "date": _date(row.get("date")),
        "time": _clean(row.get("time")),
        "url": _clean(row.get("url")),
        "has_sprint": bool(_clean(row.get("sprint_date"))),
    }

RESULTS: list[dict] = []
for row in _rows("results.csv"):
    result = {
        "id": _int(row["resultId"]),
        "raceId": _int(row["raceId"]),
        "driverId": _int(row["driverId"]),
        "constructorId": _int(row["constructorId"]),
        "number": _int(row.get("number")),
        "grid": _int(row.get("grid")),
        "position": _int(row.get("position")),
        "positionText": _clean(row.get("positionText")),
        "positionOrder": _int(row.get("positionOrder")),
        "points": _float(row.get("points"), 0.0) or 0.0,
        "laps": _int(row.get("laps")),
        "time": _clean(row.get("time")),
        "milliseconds": _int(row.get("milliseconds")),
        "fastestLap": _int(row.get("fastestLap")),
        "rank": _int(row.get("rank")),
        "fastestLapTime": _clean(row.get("fastestLapTime")),
        "fastestLapSpeed": _float(row.get("fastestLapSpeed")),
        "statusId": _int(row.get("statusId")),
    }
    RESULTS.append(result)

QUALIFYING: list[dict] = []
for row in _rows("qualifying.csv"):
    QUALIFYING.append({
        "id": _int(row["qualifyId"]),
        "raceId": _int(row["raceId"]),
        "driverId": _int(row["driverId"]),
        "constructorId": _int(row["constructorId"]),
        "position": _int(row.get("position")),
        "q1": _clean(row.get("q1")),
        "q2": _clean(row.get("q2")),
        "q3": _clean(row.get("q3")),
    })


# ---------------------------------------------------------------------------
# Indexes
# ---------------------------------------------------------------------------

RESULTS_BY_RACE: dict[int, list[dict]] = defaultdict(list)
RESULTS_BY_DRIVER: dict[int, list[dict]] = defaultdict(list)
RESULTS_BY_CONSTRUCTOR: dict[int, list[dict]] = defaultdict(list)
RESULTS_BY_CIRCUIT: dict[int, list[dict]] = defaultdict(list)
for _r in RESULTS:
    RESULTS_BY_RACE[_r["raceId"]].append(_r)
    RESULTS_BY_DRIVER[_r["driverId"]].append(_r)
    RESULTS_BY_CONSTRUCTOR[_r["constructorId"]].append(_r)
    _race = RACES.get(_r["raceId"])
    if _race:
        RESULTS_BY_CIRCUIT[_race["circuitId"]].append(_r)

for _list in RESULTS_BY_RACE.values():
    _list.sort(key=lambda x: x["positionOrder"] or 999)
for _list in RESULTS_BY_DRIVER.values():
    _list.sort(key=lambda x: (RACES[x["raceId"]]["year"], RACES[x["raceId"]]["round"]))
for _list in RESULTS_BY_CONSTRUCTOR.values():
    _list.sort(key=lambda x: (RACES[x["raceId"]]["year"], RACES[x["raceId"]]["round"]))
for _list in RESULTS_BY_CIRCUIT.values():
    _list.sort(key=lambda x: (RACES[x["raceId"]]["year"], RACES[x["raceId"]]["round"]))

QUALI_BY_RACE: dict[int, list[dict]] = defaultdict(list)
for _q in QUALIFYING:
    QUALI_BY_RACE[_q["raceId"]].append(_q)
for _list in QUALI_BY_RACE.values():
    _list.sort(key=lambda x: x["position"] or 999)

RACES_BY_YEAR: dict[int, list[dict]] = defaultdict(list)
for _race in RACES.values():
    RACES_BY_YEAR[_race["year"]].append(_race)
for _list in RACES_BY_YEAR.values():
    _list.sort(key=lambda x: x["round"])

RACES_BY_CIRCUIT: dict[int, list[dict]] = defaultdict(list)
for _race in RACES.values():
    RACES_BY_CIRCUIT[_race["circuitId"]].append(_race)
for _list in RACES_BY_CIRCUIT.values():
    _list.sort(key=lambda x: (x["year"], x["round"]))

COMPLETED_RACES: set[int] = set(RESULTS_BY_RACE)
SEASONS = sorted(RACES_BY_YEAR)
LATEST_SEASON = max(year for year in SEASONS if any(r["id"] in COMPLETED_RACES for r in RACES_BY_YEAR[year]))

_ordered_results = sorted(
    RESULTS, key=lambda r: (RACES[r["raceId"]]["year"], RACES[r["raceId"]]["round"], r["positionOrder"] or 999)
)
LATEST_RACE = RACES[_ordered_results[-1]["raceId"]]


# ---------------------------------------------------------------------------
# Championship rolls (points alone are not the title winner in every era)
# ---------------------------------------------------------------------------

DRIVER_CHAMPIONS = {
    1950: "Nino Farina", 1951: "Juan Manuel Fangio", 1952: "Alberto Ascari", 1953: "Alberto Ascari",
    1954: "Juan Manuel Fangio", 1955: "Juan Manuel Fangio", 1956: "Juan Manuel Fangio",
    1957: "Juan Manuel Fangio", 1958: "Mike Hawthorn", 1959: "Jack Brabham", 1960: "Jack Brabham",
    1961: "Phil Hill", 1962: "Graham Hill", 1963: "Jim Clark", 1964: "John Surtees",
    1965: "Jim Clark", 1966: "Jack Brabham", 1967: "Denny Hulme", 1968: "Graham Hill",
    1969: "Jackie Stewart", 1970: "Jochen Rindt", 1971: "Jackie Stewart", 1972: "Emerson Fittipaldi",
    1973: "Jackie Stewart", 1974: "Emerson Fittipaldi", 1975: "Niki Lauda", 1976: "James Hunt",
    1977: "Niki Lauda", 1978: "Mario Andretti", 1979: "Jody Scheckter", 1980: "Alan Jones",
    1981: "Nelson Piquet", 1982: "Keke Rosberg", 1983: "Nelson Piquet", 1984: "Niki Lauda",
    1985: "Alain Prost", 1986: "Alain Prost", 1987: "Ayrton Senna", 1988: "Ayrton Senna",
    1989: "Alain Prost", 1990: "Ayrton Senna", 1991: "Ayrton Senna", 1992: "Nigel Mansell",
    1993: "Alain Prost", 1994: "Michael Schumacher", 1995: "Michael Schumacher",
    1996: "Damon Hill", 1997: "Jacques Villeneuve", 1998: "Mika Hakkinen", 1999: "Mika Hakkinen",
    2000: "Michael Schumacher", 2001: "Michael Schumacher", 2002: "Michael Schumacher",
    2003: "Michael Schumacher", 2004: "Michael Schumacher", 2005: "Fernando Alonso",
    2006: "Fernando Alonso", 2007: "Kimi Raikkonen", 2008: "Lewis Hamilton", 2009: "Jenson Button",
    2010: "Sebastian Vettel", 2011: "Sebastian Vettel", 2012: "Sebastian Vettel",
    2013: "Sebastian Vettel", 2014: "Lewis Hamilton", 2015: "Lewis Hamilton",
    2016: "Nico Rosberg", 2017: "Lewis Hamilton", 2018: "Lewis Hamilton",
    2019: "Lewis Hamilton", 2020: "Lewis Hamilton", 2021: "Max Verstappen",
    2022: "Max Verstappen", 2023: "Max Verstappen", 2024: "Max Verstappen",
    2025: "Lando Norris",
}

CONSTRUCTOR_CHAMPIONS = {
    1958: "Vanwall", 1959: "Cooper", 1960: "Cooper", 1961: "Ferrari", 1962: "BRM",
    1963: "Lotus", 1964: "Ferrari", 1965: "Lotus", 1966: "Brabham", 1967: "Brabham",
    1968: "Lotus", 1969: "Matra", 1970: "Lotus", 1971: "Tyrrell", 1972: "Lotus",
    1973: "Lotus", 1974: "McLaren", 1975: "Ferrari", 1976: "Ferrari", 1977: "Ferrari",
    1978: "Lotus", 1979: "Ferrari", 1980: "Williams", 1981: "Williams", 1982: "Ferrari",
    1983: "Ferrari", 1984: "McLaren", 1985: "McLaren", 1986: "Williams", 1987: "Williams",
    1988: "McLaren", 1989: "McLaren", 1990: "McLaren", 1991: "Williams", 1992: "Williams",
    1993: "Williams", 1994: "Williams", 1995: "Benetton", 1996: "Williams", 1997: "Williams",
    1998: "McLaren", 1999: "Ferrari", 2000: "Ferrari", 2001: "Ferrari", 2002: "Ferrari",
    2003: "Ferrari", 2004: "Ferrari", 2005: "Renault", 2006: "Renault", 2007: "Ferrari",
    2008: "Ferrari", 2009: "Brawn", 2010: "Red Bull", 2011: "Red Bull", 2012: "Red Bull",
    2013: "Red Bull", 2014: "Mercedes", 2015: "Mercedes", 2016: "Mercedes", 2017: "Mercedes",
    2018: "Mercedes", 2019: "Mercedes", 2020: "Mercedes", 2021: "Mercedes", 2022: "Red Bull",
    2023: "Red Bull", 2024: "McLaren", 2025: "McLaren",
}

_DRIVER_BY_NAME = {d["name"]: d["id"] for d in DRIVERS.values()}
_DRIVER_TITLES = Counter()
for _year, _name in DRIVER_CHAMPIONS.items():
    _did = _DRIVER_BY_NAME.get(_name)
    if _did:
        _DRIVER_TITLES[_did] += 1

_CONSTRUCTOR_TITLES = Counter()
for _year, _name in CONSTRUCTOR_CHAMPIONS.items():
    for _c in CONSTRUCTORS.values():
        if _c["name"] == _name:
            _CONSTRUCTOR_TITLES[_c["id"]] += 1
            break


# ---------------------------------------------------------------------------
# Career aggregates
# ---------------------------------------------------------------------------

DRIVER_CAREER: dict[int, dict] = {}
for did, driver in DRIVERS.items():
    DRIVER_CAREER[did] = {
        "starts": 0, "wins": 0, "podiums": 0, "poles": 0, "fastestLaps": 0,
        "points": 0.0, "dnfs": 0, "best": None, "seasons": set(), "teams": defaultdict(set),
        "first": None, "last": None, "results": [],
    }

for result in RESULTS:
    career = DRIVER_CAREER.get(result["driverId"])
    if career is None:
        continue
    race = RACES.get(result["raceId"])
    if race is None:
        continue
    career["starts"] += 1
    career["points"] += result["points"]
    career["results"].append(result)
    if result["positionOrder"] == 1:
        career["wins"] += 1
    if result["positionOrder"] and result["positionOrder"] <= 3:
        career["podiums"] += 1
    if result["rank"] == 1:
        career["fastestLaps"] += 1
    if (result["positionText"] or "") in {"R", "D", "E", "W", "F", "N"}:
        career["dnfs"] += 1
    if result["positionOrder"]:
        if career["best"] is None or result["positionOrder"] < career["best"]:
            career["best"] = result["positionOrder"]
    career["seasons"].add(race["year"])
    career["teams"][result["constructorId"]].add(race["year"])
    race_key = (race["year"], race["round"])
    if career["first"] is None or race_key < (career["first"]["year"], career["first"]["round"]):
        career["first"] = race
    if career["last"] is None or race_key > (career["last"]["year"], career["last"]["round"]):
        career["last"] = race

for quali in QUALIFYING:
    if quali["position"] == 1:
        career = DRIVER_CAREER.get(quali["driverId"])
        if career:
            career["poles"] += 1

for did, career in DRIVER_CAREER.items():
    career["titles"] = _DRIVER_TITLES.get(did, 0)
    career["champion_years"] = sorted(y for y, n in DRIVER_CHAMPIONS.items() if _DRIVER_BY_NAME.get(n) == did)

CONSTRUCTOR_CAREER: dict[int, dict] = {}
for cid, constructor in CONSTRUCTORS.items():
    CONSTRUCTOR_CAREER[cid] = {
        "starts": 0, "wins": 0, "podiums": 0, "points": 0.0, "seasons": set(),
        "drivers": defaultdict(int), "first": None, "last": None,
        "titles": _CONSTRUCTOR_TITLES.get(cid, 0),
        "champion_years": sorted(y for y, n in CONSTRUCTOR_CHAMPIONS.items() if n == constructor["name"]),
    }

for result in RESULTS:
    career = CONSTRUCTOR_CAREER.get(result["constructorId"])
    race = RACES.get(result["raceId"])
    if career is None or race is None:
        continue
    career["starts"] += 1
    career["points"] += result["points"]
    career["seasons"].add(race["year"])
    career["drivers"][result["driverId"]] += 1
    if result["positionOrder"] == 1:
        career["wins"] += 1
    if result["positionOrder"] and result["positionOrder"] <= 3:
        career["podiums"] += 1
    if career["first"] is None:
        career["first"] = race
    career["last"] = race


def driver(driver_id: int) -> dict | None:
    return DRIVERS.get(driver_id)


def constructor(constructor_id: int) -> dict | None:
    return CONSTRUCTORS.get(constructor_id)


def circuit(circuit_id: int) -> dict | None:
    return CIRCUITS.get(circuit_id)


def race(race_id: int) -> dict | None:
    return RACES.get(race_id)


# ---------------------------------------------------------------------------
# Season standings
# ---------------------------------------------------------------------------

@lru_cache(maxsize=256)
def season_standings(year: int) -> dict:
    races = [r for r in RACES_BY_YEAR.get(year, []) if r["id"] in COMPLETED_RACES]
    driver_rows: dict[int, dict] = {}
    team_rows: dict[int, dict] = {}
    team_by_driver: dict[int, Counter] = defaultdict(Counter)

    for race_row in races:
        for result in RESULTS_BY_RACE[race_row["id"]]:
            did = result["driverId"]
            cid = result["constructorId"]
            d = DRIVERS.get(did)
            c = CONSTRUCTORS.get(cid)
            if not d or not c:
                continue
            row = driver_rows.setdefault(did, {
                "driver": d, "year": year, "points": 0.0, "wins": 0, "podiums": 0, "races": 0,
                "team": c, "best": None,
            })
            row["points"] += result["points"]
            row["races"] += 1
            row["team"] = c
            if result["positionOrder"] == 1:
                row["wins"] += 1
            if result["positionOrder"] and result["positionOrder"] <= 3:
                row["podiums"] += 1
            if result["positionOrder"] and (row["best"] is None or result["positionOrder"] < row["best"]):
                row["best"] = result["positionOrder"]
            team_by_driver[did][cid] += 1

            team = team_rows.setdefault(cid, {
                "constructor": c, "year": year, "points": 0.0, "wins": 0, "podiums": 0, "races": 0,
                "drivers": set(),
            })
            team["points"] += result["points"]
            team["races"] += 1
            if result["positionOrder"] == 1:
                team["wins"] += 1
            if result["positionOrder"] and result["positionOrder"] <= 3:
                team["podiums"] += 1
            team["drivers"].add(did)

    # Driver's season team = constructor they started the most races with
    for did, row in driver_rows.items():
        counts = team_by_driver[did]
        if counts:
            row["team"] = CONSTRUCTORS[counts.most_common(1)[0][0]]

    drivers = sorted(
        driver_rows.values(),
        key=lambda x: (-x["points"], -x["wins"], -x["podiums"], x["driver"]["surname"]),
    )
    for index, row in enumerate(drivers, start=1):
        row["position"] = index

    teams = sorted(
        team_rows.values(),
        key=lambda x: (-x["points"], -x["wins"], -x["podiums"], x["constructor"]["name"]),
    )
    for index, row in enumerate(teams, start=1):
        row["position"] = index
        row["drivers"] = [DRIVERS[d] for d in row["drivers"] if d in DRIVERS]

    champion = None
    champion_name = DRIVER_CHAMPIONS.get(year)
    if not champion_name and year == LATEST_SEASON and drivers:
        champion = drivers[0]["driver"]
    elif champion_name:
        champion = DRIVERS.get(_DRIVER_BY_NAME.get(champion_name))
    if champion is None and drivers:
        champion = drivers[0]["driver"]

    constructor_champion = None
    cc_name = CONSTRUCTOR_CHAMPIONS.get(year)
    if cc_name:
        constructor_champion = next((c for c in CONSTRUCTORS.values() if c["name"] == cc_name), None)
    elif teams:
        constructor_champion = teams[0]["constructor"]

    champion_team = None
    if champion:
        champion_row = next((r for r in drivers if r["driver"]["id"] == champion["id"]), None)
        champion_team = champion_row["team"] if champion_row else None

    return {
        "year": year,
        "races": races,
        "total_races": len(RACES_BY_YEAR.get(year, [])),
        "drivers": drivers,
        "teams": teams,
        "champion": champion,
        "constructor_champion": constructor_champion,
        "winner_drivers": len({r["driverId"] for race_row in races for r in RESULTS_BY_RACE[race_row["id"]] if r["positionOrder"] == 1}),
        "winner_teams": len({r["constructorId"] for race_row in races for r in RESULTS_BY_RACE[race_row["id"]] if r["positionOrder"] == 1}),
        "points_leader": drivers[0] if drivers else None,
        "champion_team": champion_team,
        "official": year in DRIVER_CHAMPIONS,
    }


def latest_season() -> dict:
    return season_standings(LATEST_SEASON)


def season_calendar(year: int) -> dict:
    return season_standings(year)


# ---------------------------------------------------------------------------
# Race detail
# ---------------------------------------------------------------------------

def race_winner(race_id: int) -> dict | None:
    for result in RESULTS_BY_RACE.get(race_id, []):
        if result["positionOrder"] == 1:
            return result
    return None


def race_podium(race_id: int) -> list[dict]:
    out = []
    for result in RESULTS_BY_RACE.get(race_id, []):
        if result["positionOrder"] and result["positionOrder"] <= 3:
            out.append({
                "result": result,
                "driver": DRIVERS.get(result["driverId"]),
                "constructor": CONSTRUCTORS.get(result["constructorId"]),
            })
    return out


def race_pole(race_id: int) -> dict | None:
    entries = QUALI_BY_RACE.get(race_id, [])
    if not entries:
        return None
    best = entries[0]
    return {"driver": DRIVERS.get(best["driverId"]), "constructor": CONSTRUCTORS.get(best["constructorId"]), "quali": best}


def fastest_lap(race_id: int) -> dict | None:
    for result in RESULTS_BY_RACE.get(race_id, []):
        if result["rank"] == 1 and result["fastestLapTime"]:
            return {"result": result, "driver": DRIVERS.get(result["driverId"]), "constructor": CONSTRUCTORS.get(result["constructorId"])}
    return None


def race_context(race_id: int) -> dict:
    current = RACES.get(race_id)
    if not current:
        return {}
    calendar = RACES_BY_YEAR.get(current["year"], [])
    index = next((i for i, r in enumerate(calendar) if r["id"] == race_id), None)
    previous_race = calendar[index - 1] if index not in (None, 0) else None
    next_race = calendar[index + 1] if index is not None and index + 1 < len(calendar) else None

    previous_editions = []
    for edition in reversed(RACES_BY_CIRCUIT.get(current["circuitId"], [])):
        if edition["id"] >= current["id"]:
            continue
        winner = race_winner(edition["id"])
        if winner:
            previous_editions.append({
                "race": edition,
                "driver": DRIVERS.get(winner["driverId"]),
                "constructor": CONSTRUCTORS.get(winner["constructorId"]),
            })
        if len(previous_editions) >= 5:
            break

    results_display = []
    for result in RESULTS_BY_RACE.get(race_id, []):
        position_text = result["positionText"]
        if result["time"]:
            status = result["time"]
        elif position_text == "R":
            status = "DNF"
        elif position_text == "D":
            status = "DSQ"
        elif position_text == "E":
            status = "EXC"
        elif position_text == "W":
            status = "WD"
        elif position_text == "F":
            status = "DNQ"
        elif position_text == "N":
            status = "NC"
        else:
            status = position_text or "—"
        results_display.append({
            "result": result,
            "driver": DRIVERS.get(result["driverId"]),
            "constructor": CONSTRUCTORS.get(result["constructorId"]),
            "status": status,
        })

    return {
        "race": current,
        "circuit": CIRCUITS.get(current["circuitId"]),
        "results": RESULTS_BY_RACE.get(race_id, []),
        "results_display": results_display,
        "podium": race_podium(race_id),
        "pole": race_pole(race_id),
        "fastest": fastest_lap(race_id),
        "previous_races": previous_race,
        "next_race": next_race,
        "previous_editions": previous_editions,
        "completed": race_id in COMPLETED_RACES,
        "season": season_standings(current["year"]),
    }


# ---------------------------------------------------------------------------
# Driver / team / circuit profiles
# ---------------------------------------------------------------------------

def driver_profile(driver_id: int) -> dict | None:
    d = DRIVERS.get(driver_id)
    career = DRIVER_CAREER.get(driver_id)
    if not d or not career:
        return None

    teams = []
    for cid, years in sorted(career["teams"].items(), key=lambda item: min(item[1])):
        c = CONSTRUCTORS.get(cid)
        if c:
            teams.append({"constructor": c, "years": sorted(years)})

    seasons = []
    for year in sorted(career["seasons"], reverse=True):
        standings = season_standings(year)
        row = next((r for r in standings["drivers"] if r["driver"]["id"] == driver_id), None)
        if row:
            seasons.append(row)

    ordered = sorted(
        career["results"],
        key=lambda r: (RACES[r["raceId"]]["year"], RACES[r["raceId"]]["round"]),
    )
    recent = []
    for result in ordered[-12:][::-1]:
        race_row = RACES[result["raceId"]]
        recent.append({
            "result": result,
            "race": race_row,
            "circuit": CIRCUITS.get(race_row["circuitId"]),
            "constructor": CONSTRUCTORS.get(result["constructorId"]),
        })

    latest_team = teams[-1]["constructor"] if teams else None
    age = None
    if d["dob"]:
        today = date.today()
        age = today.year - d["dob"].year - ((today.month, today.day) < (d["dob"].month, d["dob"].day))

    return {
        "driver": d,
        "career": career,
        "teams": teams,
        "seasons": seasons,
        "recent": recent,
        "age": age,
        "color": latest_team["color"] if latest_team else "#E10600",
        "latest_team": latest_team,
        "nat": nat_code(d["nationality"]),
        "photo": DRIVER_PHOTOS.get(str(driver_id)),
        "podium_rate": round(100 * career["podiums"] / career["starts"], 1) if career["starts"] else 0,
        "win_rate": round(100 * career["wins"] / career["starts"], 1) if career["starts"] else 0,
    }


def constructor_profile(constructor_id: int) -> dict | None:
    c = CONSTRUCTORS.get(constructor_id)
    career = CONSTRUCTOR_CAREER.get(constructor_id)
    if not c or not career:
        return None

    seasons = []
    for year in sorted(career["seasons"], reverse=True):
        standings = season_standings(year)
        row = next((r for r in standings["teams"] if r["constructor"]["id"] == constructor_id), None)
        if row:
            seasons.append(row)

    top_drivers = []
    for did, count in sorted(career["drivers"].items(), key=lambda item: -item[1])[:8]:
        driver_row = DRIVERS.get(did)
        if driver_row:
            wins = sum(1 for r in RESULTS_BY_CONSTRUCTOR[constructor_id] if r["driverId"] == did and r["positionOrder"] == 1)
            top_drivers.append({"driver": driver_row, "races": count, "wins": wins})

    recent_races = []
    for result in RESULTS_BY_CONSTRUCTOR[constructor_id][-10:][::-1]:
        recent_races.append({
            "result": result,
            "race": RACES[result["raceId"]],
            "driver": DRIVERS.get(result["driverId"]),
            "circuit": CIRCUITS.get(RACES[result["raceId"]]["circuitId"]),
        })

    return {
        "constructor": c,
        "career": career,
        "seasons": seasons,
        "top_drivers": top_drivers,
        "recent": recent_races,
        "nat": nat_code(c["nationality"]),
        "color": c["color"],
        "win_rate": round(100 * career["wins"] / career["starts"], 1) if career["starts"] else 0,
    }


def circuit_profile(circuit_id: int) -> dict | None:
    c = CIRCUITS.get(circuit_id)
    if not c:
        return None
    races = RACES_BY_CIRCUIT.get(circuit_id, [])
    completed = [r for r in races if r["id"] in COMPLETED_RACES]

    winner_counts = Counter()
    team_counts = Counter()
    editions = []
    for race_row in reversed(completed):
        winner = race_winner(race_row["id"])
        if not winner:
            continue
        winner_counts[winner["driverId"]] += 1
        team_counts[winner["constructorId"]] += 1
        editions.append({
            "race": race_row,
            "driver": DRIVERS.get(winner["driverId"]),
            "constructor": CONSTRUCTORS.get(winner["constructorId"]),
            "pole": race_pole(race_row["id"]),
        })

    top_driver_id, top_driver_wins = winner_counts.most_common(1)[0] if winner_counts else (None, 0)
    top_team_id, top_team_wins = team_counts.most_common(1)[0] if team_counts else (None, 0)

    fastest = None
    for result in RESULTS_BY_CIRCUIT.get(circuit_id, []):
        if result["fastestLapSpeed"]:
            if fastest is None or result["fastestLapSpeed"] > fastest["result"]["fastestLapSpeed"]:
                fastest = {
                    "result": result,
                    "driver": DRIVERS.get(result["driverId"]),
                    "constructor": CONSTRUCTORS.get(result["constructorId"]),
                    "race": RACES[result["raceId"]],
                }

    return {
        "circuit": c,
        "races": race_display_list(races),
        "editions": editions[:12],
        "total_races": len(completed),
        "first_year": races[0]["year"] if races else None,
        "last_year": completed[-1]["year"] if completed else None,
        "top_driver": DRIVERS.get(top_driver_id),
        "top_driver_wins": top_driver_wins,
        "top_team": CONSTRUCTORS.get(top_team_id),
        "top_team_wins": top_team_wins,
        "latest": editions[0] if editions else None,
        "fastest": fastest,
        "nat": nat_code(c["country"]),
    }


# ---------------------------------------------------------------------------
# Records and lists
# ---------------------------------------------------------------------------

def _driver_rows_for(attribute: str, limit: int = 12, minimum: int = 1) -> list[dict]:
    rows = []
    for did, career in DRIVER_CAREER.items():
        value = career.get(attribute)
        if value and value >= minimum:
            d = DRIVERS.get(did)
            if d:
                rows.append({"driver": d, "value": value, "career": career})
    rows.sort(key=lambda r: (-r["value"], r["driver"]["surname"]))
    return rows[:limit]


def _age_on(dob: date | None, when: date | None) -> int | None:
    if not dob or not when:
        return None
    return when.year - dob.year - ((when.month, when.day) < (dob.month, dob.day))


@lru_cache(maxsize=1)
def records() -> dict:
    # Youngest / oldest race winners
    youngest = []
    oldest = []
    for did, career in DRIVER_CAREER.items():
        if career["wins"] == 0:
            continue
        wins = [r for r in career["results"] if r["positionOrder"] == 1]
        if not wins:
            continue
        d = DRIVERS[did]
        first_win = min(wins, key=lambda r: (RACES[r["raceId"]]["year"], RACES[r["raceId"]]["round"]))
        last_win = max(wins, key=lambda r: (RACES[r["raceId"]]["year"], RACES[r["raceId"]]["round"]))
        age_first = _age_on(d["dob"], RACES[first_win["raceId"]]["date"])
        age_last = _age_on(d["dob"], RACES[last_win["raceId"]]["date"])
        if age_first is not None:
            youngest.append({"driver": d, "value": age_first, "race": RACES[first_win["raceId"]]})
        if age_last is not None:
            oldest.append({"driver": d, "value": age_last, "race": RACES[last_win["raceId"]]})
    youngest.sort(key=lambda r: r["value"])
    oldest.sort(key=lambda r: -r["value"])

    # Biggest grid-to-flag climbs
    climbs = []
    for result in RESULTS:
        if not result["grid"] or result["grid"] < 2 or not result["positionOrder"]:
            continue
        gained = result["grid"] - result["positionOrder"]
        if gained >= 8:
            climbs.append({
                "driver": DRIVERS.get(result["driverId"]),
                "race": RACES.get(result["raceId"]),
                "constructor": CONSTRUCTORS.get(result["constructorId"]),
                "value": gained, "grid": result["grid"], "finish": result["positionOrder"],
            })
    climbs.sort(key=lambda r: (-r["value"], r["race"]["year"]))
    climbs = climbs[:10]

    # Wins in one season
    season_wins: Counter = Counter()
    for result in RESULTS:
        if result["positionOrder"] == 1:
            season_wins[(result["driverId"], RACES[result["raceId"]]["year"])] += 1
    best_seasons = [
        {"driver": DRIVERS[did], "year": year, "value": wins}
        for (did, year), wins in season_wins.items()
    ]
    best_seasons.sort(key=lambda r: (-r["value"], r["year"]))
    best_seasons = best_seasons[:10]

    # Most races at a single circuit
    circuit_counts = Counter(result["driverId"] for result in RESULTS)
    del circuit_counts

    driver_race_counts = [(did, len({r["raceId"] for r in career["results"]}))
                          for did, career in DRIVER_CAREER.items()]
    driver_race_counts.sort(key=lambda item: -item[1])
    most_starts = [{"driver": DRIVERS[did], "value": count} for did, count in driver_race_counts[:10]]

    return {
        "wins": _driver_rows_for("wins"),
        "podiums": _driver_rows_for("podiums"),
        "poles": _driver_rows_for("poles"),
        "fastest_laps": _driver_rows_for("fastestLaps"),
        "points": _driver_rows_for("points"),
        "titles": sorted(
            [{"driver": DRIVERS[did], "value": titles} for did, titles in _DRIVER_TITLES.items()],
            key=lambda r: (-r["value"], r["driver"]["surname"]),
        )[:10],
        "starts": most_starts,
        "youngest": youngest[:8],
        "oldest": oldest[:8],
        "best_seasons": best_seasons,
        "climbs": climbs,
    }


def race_display_list(races: list[dict], newest_first: bool = True) -> list[dict]:
    out = []
    for race_row in sorted(races, key=lambda r: (r["year"], r["round"]), reverse=newest_first):
        winner = race_winner(race_row["id"])
        out.append({
            "race": race_row,
            "circuit": CIRCUITS.get(race_row["circuitId"]),
            "winner": DRIVERS.get(winner["driverId"]) if winner else None,
            "winner_team": CONSTRUCTORS.get(winner["constructorId"]) if winner else None,
            "completed": race_row["id"] in COMPLETED_RACES,
        })
    return out


def driver_index() -> list[dict]:
    rows = []
    for did, d in DRIVERS.items():
        career = DRIVER_CAREER[did]
        if career["starts"] == 0:
            continue
        latest_team = None
        for cid, years in sorted(career["teams"].items(), key=lambda item: max(item[1])):
            latest_team = CONSTRUCTORS.get(cid)
        rows.append({
            "driver": d,
            "career": career,
            "team": latest_team,
            "color": latest_team["color"] if latest_team else "#E10600",
            "nat": nat_code(d["nationality"]),
            "titles": career["titles"],
        })
    rows.sort(key=lambda r: (-r["titles"], -r["career"]["wins"], -r["career"]["starts"], r["driver"]["surname"]))
    return rows


def constructor_index() -> list[dict]:
    rows = []
    for cid, c in CONSTRUCTORS.items():
        career = CONSTRUCTOR_CAREER[cid]
        if career["starts"] == 0:
            continue
        rows.append({
            "constructor": c,
            "career": career,
            "titles": career["titles"],
            "nat": nat_code(c["nationality"]),
            "color": c["color"],
        })
    rows.sort(key=lambda r: (-r["titles"], -r["career"]["wins"], -r["career"]["starts"], r["constructor"]["name"]))
    return rows


def driver_by_name(name: str) -> dict | None:
    did = _DRIVER_BY_NAME.get(name)
    return DRIVERS.get(did) if did else None


def constructor_by_ref(ref: str) -> dict | None:
    for c in CONSTRUCTORS.values():
        if c["ref"] == ref:
            return c
    return None


def circuit_index() -> list[dict]:
    rows = []
    for cid, c in CIRCUITS.items():
        races = [r for r in RACES_BY_CIRCUIT.get(cid, []) if r["id"] in COMPLETED_RACES]
        if not races:
            continue
        latest = races[-1]
        winner = race_winner(latest["id"])
        rows.append({
            "circuit": c,
            "races": len(races),
            "last_year": latest["year"],
            "last_race": latest,
            "last_winner": DRIVERS.get(winner["driverId"]) if winner else None,
            "nat": nat_code(c["country"]),
        })
    rows.sort(key=lambda r: (-r["races"], r["circuit"]["name"]))
    return rows


# ---------------------------------------------------------------------------
# Compare + head to head
# ---------------------------------------------------------------------------

@lru_cache(maxsize=400)
def head_to_head(year: int, driver_a: int, driver_b: int) -> dict:
    a = {"points": 0.0, "wins": 0, "podiums": 0, "ahead": 0, "best": None, "dnfs": 0, "results": {}}
    b = {"points": 0.0, "wins": 0, "podiums": 0, "ahead": 0, "best": None, "dnfs": 0, "results": {}}
    races = [r for r in RACES_BY_YEAR.get(year, []) if r["id"] in COMPLETED_RACES]
    for race_row in races:
        for result in RESULTS_BY_RACE[race_row["id"]]:
            target = a if result["driverId"] == driver_a else b if result["driverId"] == driver_b else None
            if not target:
                continue
            target["points"] += result["points"]
            target["results"][race_row["id"]] = result
            if result["positionOrder"] == 1:
                target["wins"] += 1
            if result["positionOrder"] and result["positionOrder"] <= 3:
                target["podiums"] += 1
            if (result["positionText"] or "") in {"R", "D", "E", "F", "N", "W"}:
                target["dnfs"] += 1
            if result["positionOrder"] and (target["best"] is None or result["positionOrder"] < target["best"]):
                target["best"] = result["positionOrder"]
        ra, rb = a["results"].get(race_row["id"]), b["results"].get(race_row["id"])
        if ra and rb and ra["positionOrder"] and rb["positionOrder"]:
            if ra["positionOrder"] < rb["positionOrder"]:
                a["ahead"] += 1
            else:
                b["ahead"] += 1
    return {"year": year, "a": a, "b": b, "races": len(races)}


def driver_compare(ids: list[int]) -> list[dict]:
    out = []
    for did in ids:
        profile = driver_profile(did)
        if profile:
            out.append(profile)
    return out


# ---------------------------------------------------------------------------
# Home page + search helpers
# ---------------------------------------------------------------------------

def upcoming_race() -> dict | None:
    for race_row in RACES_BY_YEAR.get(LATEST_SEASON, []):
        if race_row["id"] not in COMPLETED_RACES:
            return race_row
    return None


def home_context() -> dict:
    season = latest_season()
    latest = None
    for race_row in reversed(RACES_BY_YEAR[LATEST_SEASON]):
        if race_row["id"] in COMPLETED_RACES:
            latest = race_row
            break
    if latest is None:
        latest = LATEST_RACE
    context = race_context(latest["id"])
    context.update({
        "season": season,
        "next_race": upcoming_race(),
        "featured_drivers": [row for row in season["drivers"][:4]],
        "record_teaser": records()["wins"][:5],
        "total_seasons": len(SEASONS),
        "total_races": len(COMPLETED_RACES),
        "total_drivers": sum(1 for c in DRIVER_CAREER.values() if c["starts"]),
        "total_teams": sum(1 for c in CONSTRUCTOR_CAREER.values() if c["starts"]),
        "total_circuits": len({r["circuitId"] for r in RACES.values()}),
    })
    return context


def _sorted_drivers_for_search():
    return sorted((d for d in DRIVERS.values()), key=lambda d: (-DRIVER_CAREER[d["id"]]["starts"], d["surname"]))


ALL_DRIVERS = _sorted_drivers_for_search()
ALL_CONSTRUCTORS = sorted(CONSTRUCTORS.values(), key=lambda c: (-CONSTRUCTOR_CAREER[c["id"]]["starts"], c["name"]))
ALL_CIRCUITS = sorted(CIRCUITS.values(), key=lambda c: c["name"])

YEARS = list(range(SEASONS[-1], SEASONS[0] - 1, -1))
