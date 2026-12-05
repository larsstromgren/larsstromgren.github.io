#!/usr/bin/env python3
"""Bygger kollektivtrafiklagren ur OpenStreetMap: tunnelbana, pendeltåg,
spårväg och lokalbana samt stombussar.

    python3 bygg/bygg_kollektivtrafik.py            bygger alla fyra
    python3 bygg/bygg_kollektivtrafik.py --tvinga   skriver även om antalet rasat

Bara standardbiblioteket. En Overpass-fråga hämtar SL:s ruttrelationer
(network=SL) i Stockholms län (wikidata Q104231) och alla vägar som ingår i
dem, med geometri. Hela näten tas med, även utanför kommunen: tunnelbanan till
Norsborg och Mörby, pendeltåget till Uppsala och Gnesta.

    Lager                    Relationer                  Fält
    tunnelbana               route=subway, ref 10 till 19 linje, colour, railway, name
    pendeltag                route=train, ref 40 till 48  name, railway
    sparvag_lokalbana        route=tram och light_rail,  name, railway, typ
                             samt route=train ref 25 till 29
    stombuss                 route=bus, ref 1 2 3 4 6    linje, name, highway

Varje väg (OSM-way) blir ett objekt. Plattformar ingår, eftersom de är
medlemmar i relationerna. I spårvägslagret och stombusslagret blir en väg som
trafikeras av flera linjer ett objekt per linje, så att varje linje är hel.

Tunnelbanans linje och färg tas från relationens colour (red, green, blue),
inte från vägens namn. Relationen "Gul linje till Älvsjö" (network=SL utan ref)
tas inte med.

Rekonstruerat 2026-12-05. Lagren lades in i februari 2026 utan skript. En
jämförelse med OSM i dag visade att 81 till 86 procent av tunnelbane-,
pendeltågs- och stombussobjekten var exakt samma vägar som medlemmarna i
relationerna ovan, resten vägar som delats eller ritats om i OSM sedan dess.
Ett undantag mot februariversionen: där fick vägar utan namn linjen
"Tunnelbana" och grå färg, nu får de sin linjes färg.

OSM-data är ODbL: kartan måste ange "© OpenStreetMap-bidragsgivare".

Utdata (linjer, EPSG:4326): data/tunnelbana.geojson, data/pendeltag.geojson,
data/sparvag_lokalbana.geojson, data/stombuss.geojson
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gemensamt import OSM_KALLA, overpass, skriv  # noqa: E402

FRAGA = """[out:json][timeout:300];
area["wikidata"="Q104231"]->.lan;
(
  relation["type"="route"]["route"~"^(subway|train|tram|light_rail)$"]["network"="SL"](area.lan);
  relation["type"="route"]["route"="bus"]["network"="SL"]["ref"~"^(1|2|3|4|6)$"](area.lan);
)->.r;
.r out body;
way(r.r);
out geom tags;"""

TBANA = {"red": ("Röda linjen", "#e60000"),
         "green": ("Gröna linjen", "#00a651"),
         "blue": ("Blå linjen", "#0066cc")}
PENDEL = {"40", "41", "42", "42X", "43", "43X", "44", "48"}
SPAR = {"7": "Spårvagn 7", "12": "Nockebybanan 12", "21": "Lidingöbanan 21",
        "30": "Tvärbanan 30", "31": "Tvärbanan 31",
        "25": "Saltsjöbanan", "26": "Saltsjöbanan",
        "27": "Roslagsbanan", "28": "Roslagsbanan", "29": "Roslagsbanan"}
STOMBUSS = {"1", "2", "3", "4", "6"}


def linje(way: dict, props: dict) -> dict:
    return {"type": "Feature",
            "geometry": {"type": "LineString",
                         "coordinates": [[p["lon"], p["lat"]] for p in way["geometry"]]},
            "properties": props}


def bygg(element: list[dict]) -> dict[str, list[dict]]:
    vagar = {e["id"]: e for e in element if e["type"] == "way" and e.get("geometry")}
    relationer = sorted((e for e in element if e["type"] == "relation"), key=lambda r: r["id"])

    ut = {"tunnelbana": [], "pendeltag": [], "sparvag_lokalbana": [], "stombuss": []}
    sedda = set()  # (lager, linje, way-id)

    def lagg(lager, grupp, wid, props):
        if (lager, grupp, wid) in sedda or wid not in vagar:
            return
        sedda.add((lager, grupp, wid))
        ut[lager].append(linje(vagar[wid], props))

    for r in relationer:
        t = r["tags"]
        route, ref = t.get("route"), t.get("ref", "")
        medlemmar = [m["ref"] for m in r["members"] if m["type"] == "way"]
        for wid in medlemmar:
            w = vagar.get(wid)
            if not w:
                continue
            wt = w.get("tags", {})
            if route == "subway" and t.get("colour") in TBANA and ref:
                namn, farg = TBANA[t["colour"]]
                if not wt.get("railway"):
                    continue
                lagg("tunnelbana", "", wid, {"linje": namn, "colour": farg,
                                             "railway": wt["railway"], "name": wt.get("name", "")})
            elif route == "train" and ref in PENDEL:
                if not wt.get("railway"):
                    continue
                lagg("pendeltag", "", wid, {"name": wt.get("name") or "Pendeltåg",
                                            "railway": wt["railway"]})
            elif route in ("tram", "light_rail", "train") and ref in SPAR:
                typ = SPAR[ref]
                if not wt.get("railway"):
                    continue
                lagg("sparvag_lokalbana", typ, wid, {"name": wt.get("name") or typ,
                                                     "railway": wt["railway"], "typ": typ})
            elif route == "bus" and ref in STOMBUSS:
                hw = wt.get("highway")
                if not hw or hw == "platform":
                    continue
                namn = f"Stombuss {ref}"
                lagg("stombuss", namn, wid, {"linje": namn, "name": wt.get("name", ""),
                                             "highway": hw})
    return ut


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--tvinga", action="store_true",
                   help="skriv även om antalet sjunkit under 70 procent av förra")
    a = p.parse_args()

    print("Hämtar")
    element = overpass(FRAGA)
    rel = [e for e in element if e["type"] == "relation"]
    print(f"  {len(rel)} relationer")

    print("Bygger")
    lager = bygg(element)
    for namn, features in lager.items():
        if not features:
            sys.exit(f"{namn}: 0 objekt. Inget skrivet.")
    for namn, features in lager.items():
        skriv(namn, features, OSM_KALLA, a.tvinga)


if __name__ == "__main__":
    main()
