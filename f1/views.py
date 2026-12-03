from django.shortcuts import render
from django.http import Http404

from . import data, editorial


def _int(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _base(request, active, extra=None):
    context = {"active": active, "years": data.YEARS, "latest_season": data.LATEST_SEASON}
    if extra:
        context.update(extra)
    return context


def home(request):
    context = _base(request, "home", data.home_context())
    context["stories"] = editorial.drama_teasers(3)
    context["timeline"] = editorial.TIMELINE
    return render(request, "f1/home.html", context)


def races(request):
    requested = _int(request.GET.get("season"), data.LATEST_SEASON)
    year = requested if requested in data.RACES_BY_YEAR else data.LATEST_SEASON
    season = data.season_standings(year)
    calendar = data.race_display_list(data.RACES_BY_YEAR[year], newest_first=False)
    context = _base(request, "races", {
        "season": season,
        "season_year": year,
        "calendar": calendar,
        "selected_year": year,
    })
    return render(request, "f1/races.html", context)


def race_detail(request, race_id):
    context_data = data.race_context(race_id)
    if not context_data:
        raise Http404("Race not found")
    context = _base(request, "races", context_data)
    context["standings"] = data.season_standings(context_data["race"]["year"])
    return render(request, "f1/race_detail.html", context)


def drivers(request):
    rows = data.driver_index()
    latest = data.LATEST_SEASON
    grid = []
    for row in rows:
        item = dict(row)
        item["photo"] = data.DRIVER_PHOTOS.get(str(row["driver"]["id"]))
        item["debut"] = row["career"]["first"]
        item["active"] = row["career"]["last"]["year"] >= latest
        item["personal"] = editorial.PERSONAL_LINKS.get(row["driver"]["name"])
        grid.append(item)
    # Current drivers first, then the most recent retirements, so the grid opens
    # on the drivers still racing.
    grid.sort(key=lambda row: (
        not row["active"],
        -row["career"]["last"]["year"],
        -row["titles"],
        -row["career"]["wins"],
        row["driver"]["surname"],
    ))
    champions = [
        row for row in sorted(
            grid, key=lambda row: (-row["titles"], -row["career"]["wins"], row["driver"]["surname"])
        ) if row["titles"] > 0
    ][:8]
    context = _base(request, "drivers", {
        "rows": grid,
        "champions": champions,
        "total": len(grid),
        "title_count": sum(1 for row in grid if row["titles"] > 0),
        "active_count": sum(1 for row in grid if row["active"]),
        "personal_as_of": editorial.PERSONAL_AS_OF,
    })
    return render(request, "f1/drivers.html", context)


def driver_detail(request, driver_id):
    profile = data.driver_profile(driver_id)
    if not profile:
        raise Http404("Driver not found")
    profile["active"] = profile["career"]["last"]["year"] >= data.LATEST_SEASON
    profile["personal"] = editorial.PERSONAL_LINKS.get(profile["driver"]["name"])
    context = _base(request, "drivers", {
        "profile": profile,
        "personal_as_of": editorial.PERSONAL_AS_OF,
    })
    return render(request, "f1/driver_detail.html", context)


def _car_variant(career):
    last = max(career["seasons"], default=0)
    if last >= 2022:
        return "current"
    if last >= 2010:
        return "modern"
    return "classic"


def teams(request):
    rows = data.constructor_index()
    for row in rows:
        row["car"] = _car_variant(row["career"])
    context = _base(request, "teams", {
        "rows": rows,
        "total": len(rows),
        "champions": [row for row in rows if row["titles"] > 0][:8],
    })
    return render(request, "f1/teams.html", context)


def team_detail(request, constructor_id):
    profile = data.constructor_profile(constructor_id)
    if not profile:
        raise Http404("Constructor not found")
    context = _base(request, "teams", {"profile": profile})
    return render(request, "f1/team_detail.html", context)


def circuits(request):
    rows = data.circuit_index()
    countries = sorted({row["circuit"]["country"] for row in rows if row["circuit"]["country"]})
    context = _base(request, "circuits", {
        "rows": rows,
        "total": len(rows),
        "countries": countries,
    })
    return render(request, "f1/circuits.html", context)


def circuit_detail(request, circuit_id):
    profile = data.circuit_profile(circuit_id)
    if not profile:
        raise Http404("Circuit not found")
    context = _base(request, "circuits", {"profile": profile})
    return render(request, "f1/circuit_detail.html", context)


def _driver_metric_rows(profiles):
    first, second = profiles
    metrics = [
        ("World titles", first["career"]["titles"], second["career"]["titles"]),
        ("Race wins", first["career"]["wins"], second["career"]["wins"]),
        ("Podiums", first["career"]["podiums"], second["career"]["podiums"]),
        ("Pole positions", first["career"]["poles"], second["career"]["poles"]),
        ("Race starts", first["career"]["starts"], second["career"]["starts"]),
        ("Career points", first["career"]["points"], second["career"]["points"]),
        ("Win rate %", first["win_rate"], second["win_rate"]),
    ]
    return _metric_payload(metrics)


def _team_metric_rows(profiles):
    first, second = profiles
    metrics = [
        ("Constructors' titles", first["career"]["titles"], second["career"]["titles"]),
        ("Race wins", first["career"]["wins"], second["career"]["wins"]),
        ("Podiums", first["career"]["podiums"], second["career"]["podiums"]),
        ("Race starts", first["career"]["starts"], second["career"]["starts"]),
        ("Career points", first["career"]["points"], second["career"]["points"]),
        ("Win rate %", first["win_rate"], second["win_rate"]),
    ]
    return _metric_payload(metrics)


def _metric_payload(metrics):
    rows = []
    for label, left, right in metrics:
        top = max(left, right, 1)
        rows.append({
            "label": label,
            "left": left,
            "right": right,
            "left_pct": max(2, round(left / top * 100, 1)) if left else 0,
            "right_pct": max(2, round(right / top * 100, 1)) if right else 0,
            "left_leader": left > right,
            "right_leader": right > left,
        })
    return rows


def _scoreline(metric_rows):
    left = sum(1 for row in metric_rows if row["left_leader"])
    right = sum(1 for row in metric_rows if row["right_leader"])
    return {
        "left": left,
        "right": right,
        "drawn": len(metric_rows) - left - right,
        "left_leads": left > right,
        "right_leads": right > left,
    }


def _career_timeline(profiles):
    """Active years per entry, positioned on one shared axis."""
    if len(profiles) != 2:
        return None
    spans = []
    for profile in profiles:
        years = [season["year"] for season in profile["seasons"]]
        if years:
            spans.append((min(years), max(years)))
    if len(spans) != 2:
        return None
    low = min(span[0] for span in spans)
    high = max(span[1] for span in spans)
    width = max(high - low, 1)
    lanes = []
    for profile in profiles:
        years = [season["year"] for season in profile["seasons"]]
        start, end = min(years), max(years)
        lanes.append({
            "name": profile.get("driver", profile.get("constructor"))["name"],
            "color": profile["color"],
            "start": start,
            "end": end,
            "left": round((start - low) / width * 100, 2),
            "width": max(round((end - start) / width * 100, 2), 1.5),
            "titles": [
                {"year": year, "left": round((year - low) / width * 100, 2)}
                for year in profile["career"]["champion_years"]
            ],
        })
    return {"lanes": lanes, "low": low, "high": high}


def compare(request):
    mode = request.GET.get("type", "driver")
    if mode not in ("driver", "team"):
        mode = "driver"
    year = _int(request.GET.get("year"), data.LATEST_SEASON)
    if year not in data.RACES_BY_YEAR:
        year = data.LATEST_SEASON

    if mode == "team":
        default_a = data.constructor_by_ref("mclaren")
        default_b = data.constructor_by_ref("ferrari")
        id_a = _int(request.GET.get("a"), default_a["id"] if default_a else None)
        id_b = _int(request.GET.get("b"), default_b["id"] if default_b else None)
        if id_a == id_b:
            fallback = data.constructor_by_ref("mercedes")
            id_b = fallback["id"] if fallback and fallback["id"] != id_a else None
        first = data.constructor_profile(id_a) if id_a else None
        second = data.constructor_profile(id_b) if id_b else None
        profiles = [p for p in (first, second) if p]
        options = data.constructor_index()
        metric_rows = _team_metric_rows(profiles) if len(profiles) == 2 else []
        seasons_a = {s["year"] for s in first["seasons"]} if first else set()
        seasons_b = {s["year"] for s in second["seasons"]} if second else set()
        shared_years = sorted(seasons_a & seasons_b, reverse=True)
        snapshot = None
        if first and second:
            standings = data.season_standings(year)
            row_a = next((r for r in standings["teams"] if r["constructor"]["id"] == first["constructor"]["id"]), None)
            row_b = next((r for r in standings["teams"] if r["constructor"]["id"] == second["constructor"]["id"]), None)
            if row_a or row_b:
                snapshot = {"year": year, "a": row_a, "b": row_b}
        context = _base(request, "compare", {
            "mode": mode, "options": options, "profiles": profiles,
            "id_a": id_a, "id_b": id_b, "metric_rows": metric_rows,
            "shared_years": shared_years, "selected_year": year, "snapshot": snapshot,
            "scoreline": _scoreline(metric_rows),
            "timeline": _career_timeline(profiles),
            "season_strip": [],
            "h2h": None,
        })
        return render(request, "f1/compare.html", context)

    default_a = data.driver_by_name("Max Verstappen")
    default_b = data.driver_by_name("Lando Norris")
    id_a = _int(request.GET.get("a"), default_a["id"] if default_a else None)
    id_b = _int(request.GET.get("b"), default_b["id"] if default_b else None)
    if id_a == id_b:
        fallback = data.driver_by_name("Lewis Hamilton")
        id_b = fallback["id"] if fallback and fallback["id"] != id_a else None
    first = data.driver_profile(id_a) if id_a else None
    second = data.driver_profile(id_b) if id_b else None
    profiles = [p for p in (first, second) if p]
    options = data.driver_index()
    metric_rows = _driver_metric_rows(profiles) if len(profiles) == 2 else []
    seasons_a = {s["year"] for s in first["seasons"]} if first else set()
    seasons_b = {s["year"] for s in second["seasons"]} if second else set()
    shared_years = sorted(seasons_a & seasons_b, reverse=True)
    if year not in shared_years and shared_years:
        year = shared_years[0]
    h2h = data.head_to_head(year, id_a, id_b) if first and second and year in shared_years else None
    h2h_races = []
    if h2h:
        for race_row in data.RACES_BY_YEAR.get(year, []):
            ra = h2h["a"]["results"].get(race_row["id"])
            rb = h2h["b"]["results"].get(race_row["id"])
            if not ra and not rb:
                continue
            h2h_races.append({
                "race": race_row,
                "a": ra,
                "b": rb,
                "winner": "a" if ra and rb and (ra["positionOrder"] or 999) < (rb["positionOrder"] or 999) else (
                    "b" if ra and rb else (None if not ra or not rb else None)),
            })
    for index, item in enumerate(h2h_races, start=1):
        item["round"] = index
        item["winner"] = (
            "a" if item["a"] and item["b"] and item["a"]["positionOrder"] < item["b"]["positionOrder"]
            else "b" if item["a"] and item["b"] and item["b"]["positionOrder"] < item["a"]["positionOrder"]
            else None
        )
    context = _base(request, "compare", {
        "mode": mode, "options": options, "profiles": profiles,
        "id_a": id_a, "id_b": id_b, "metric_rows": metric_rows,
        "shared_years": shared_years, "selected_year": year, "h2h": h2h,
        "h2h_races": h2h_races,
        "scoreline": _scoreline(metric_rows),
        "timeline": _career_timeline(profiles),
    })
    return render(request, "f1/compare.html", context)


def records(request):
    rec = dict(data.records())
    constructor_wins = sorted(
        ({"constructor": c, "value": data.CONSTRUCTOR_CAREER[cid]["wins"]}
         for cid, c in data.CONSTRUCTORS.items() if data.CONSTRUCTOR_CAREER[cid]["wins"]),
        key=lambda r: -r["value"],
    )[:10]
    constructor_titles = sorted(
        ({"constructor": c, "value": data.CONSTRUCTOR_CAREER[cid]["titles"]}
         for cid, c in data.CONSTRUCTORS.items() if data.CONSTRUCTOR_CAREER[cid]["titles"]),
        key=lambda r: (-r["value"], r["constructor"]["name"]),
    )[:10]
    rec["constructor_wins"] = constructor_wins
    rec["constructor_titles"] = constructor_titles

    index = {row["driver"]["id"]: row for row in data.driver_index()}

    def rows_for(key, limit=None):
        items = rec[key][:limit] if limit else rec[key]
        top = max((item["value"] for item in items), default=0) or 1
        rows = []
        for position, item in enumerate(items, start=1):
            meta = index.get(item["driver"]["id"]) or {}
            rows.append({
                "rank": position,
                "driver": item["driver"],
                "value": item["value"],
                "color": meta.get("color", "#E10600"),
                "team": meta.get("team"),
                "nat": meta.get("nat"),
                "pct": max(2, round(item["value"] / top * 100, 1)),
            })
        return rows

    categories = [
        {"key": key, "label": label, "unit": unit, "rows": rows_for(key, 12)}
        for key, label, unit in (
            ("wins", "Race wins", "wins"),
            ("titles", "World titles", "titles"),
            ("podiums", "Podiums", "podiums"),
            ("poles", "Pole positions", "poles"),
            ("starts", "Race starts", "starts"),
            ("points", "Career points", "pts"),
            ("fastest_laps", "Fastest laps", "laps"),
        )
    ]

    league = categories[0]["rows"]
    spotlight = league[0] if league else None
    podium = league[:3]

    closing_in = []
    for key, label in (("wins", "Wins"), ("titles", "Titles"), ("podiums", "Podiums"), ("starts", "Starts")):
        bucket = categories[[c["key"] for c in categories].index(key)]["rows"]
        if len(bucket) < 2:
            continue
        leader, chaser = bucket[0], bucket[1]
        closing_in.append({
            "label": label,
            "leader": leader,
            "chaser": chaser,
            "gap": leader["value"] - chaser["value"],
        })

    age_points = []
    for lane, bucket in (("young", rec["youngest"][:6]), ("old", rec["oldest"][:6])):
        for item in bucket:
            age_points.append({
                "lane": lane,
                "driver": item["driver"],
                "value": item["value"],
                "race": item["race"],
            })
    if age_points:
        values = [point["value"] for point in age_points]
        low, high = min(values), max(values)
        span = max(high - low, 1)
        for point in age_points:
            point["pct"] = round((point["value"] - low) / span * 100, 2)

    climbs = rec["climbs"]
    climb_top = max((item["value"] for item in climbs), default=1) or 1
    for item in climbs:
        item["pct"] = max(6, round(item["value"] / climb_top * 100, 1))

    context = _base(request, "records", {
        "records": rec,
        "categories": categories,
        "spotlight": spotlight,
        "podium": podium,
        "closing_in": closing_in,
        "age_points": age_points,
        "age_low": min((p["value"] for p in age_points), default=0),
        "age_high": max((p["value"] for p in age_points), default=0),
        "climbs": climbs,
    })
    return render(request, "f1/records.html", context)


def drama(request):
    stories = []
    for story in editorial.DRAMA_STORIES:
        item = dict(story)
        item["driver_objects"] = [d for d in (data.driver_by_name(name) for name in story.get("drivers", [])) if d]
        if len(item["driver_objects"]) == 2:
            item["h2h"] = data.head_to_head(
                story["season"], item["driver_objects"][0]["id"], item["driver_objects"][1]["id"]
            )
        heat = int(story.get("heat", 3))
        item["heat_range"] = range(heat)
        item["heat_off"] = range(5 - heat)
        stories.append(item)

    featured = stories[0] if stories else None
    grid_stories = stories[1:]

    categories = []
    for story in grid_stories:
        existing = next((c for c in categories if c["name"] == story["category"]), None)
        if existing:
            existing["count"] += 1
        else:
            categories.append({"name": story["category"], "count": 1})

    context = _base(request, "drama", {
        "stories": stories,
        "featured": featured,
        "grid_stories": grid_stories,
        "categories": categories,
        "radio": editorial.RADIO_QUOTES,
        "betrayals": [
            dict(row, damage_range=range(row["damage"]), damage_off=range(5 - row["damage"]))
            for row in editorial.BETRAYALS
        ],
        "friendships": editorial.FRIENDSHIPS,
        "timeline": editorial.TIMELINE,
    })
    return render(request, "f1/drama.html", context)


def learn(request):
    context = _base(request, "learn", {
        "sections": editorial.LEARN_SECTIONS,
    })
    return render(request, "f1/learn.html", context)
