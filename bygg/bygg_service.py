#!/usr/bin/env python3
"""Bygger servicelagren: papperskorgar, offentliga toaletter och dricksfontäner.

    python3 bygg/bygg_service.py            bygger alla tre
    python3 bygg/bygg_service.py --tvinga   skriver även om antalet rasat

Bara standardbiblioteket. Körs var som helst: sökvägarna utgår från skriptets
plats. Trafikkontorets nyckel läses ur .env, precis som i hamta_tk.py.

Källval, beslutat 2026-12-04 efter en täckningsgenomgång:

  Toaletter       Trafikkontorets lager Toalett (92 st 2026-12-04). Det är
                  stadens egna offentliga toaletter, Danfo och TK. OSM har 222
                  men där ingår kaféer och toaletter bara för kunder.
  Dricksfontäner  OSM amenity=drinking_water och man_made=drinking_fountain
                  (34 st) slås ihop med de toaletter hos TK som har
                  Dricksfontän = Ja (12 st, varav 8 saknas i OSM). En
                  TK-fontän inom 40 m från en OSM-punkt räknas som samma.
  Papperskorgar   OSM amenity=waste_basket (2 339 st). TK:s lager skrapkorg
                  finns i katalogen men svarar med 0 objekt. OSM:s täckning är
                  ojämn och speglar var någon kartlagt, inte var korgarna står.

OSM-data är ODbL: kartan måste ange "© OpenStreetMap-bidragsgivare".

Overpass är ofta överbelastad (502 två gånger 2026-12-04). Skriptet provar
flera servrar med ökande väntetid. Ett lager skrivs inte över om det nya
antalet är under 70 procent av det gamla, om inte --tvinga anges. Det skyddar
mot en halv hämtning som tyst ersätter en hel.

Utdata (punkter, EPSG:4326):
    data/toaletter.geojson
    data/dricksfontaner.geojson
    data/papperskorgar.geojson
"""

import argparse
import json
import math
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bygg"))
import hamta_tk  # noqa: E402

DATA = REPO / "data"
IDAG = time.strftime("%Y-%m-%d")
GRANS = 0.7          # lägsta andel av förra antalet innan vi vägrar skriva
SAMMA_METER = 40     # TK-fontän så här nära en OSM-punkt räknas som samma

OVERPASS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
# Stockholms kommun, wikidata Q506250
FRAGA = """[out:json][timeout:180];
area["wikidata"="Q506250"]->.a;
(
  nwr["amenity"="waste_basket"](area.a);
  nwr["amenity"="drinking_water"](area.a);
  nwr["man_made"="drinking_fountain"](area.a);
);
out center tags;"""

OSM_KALLA = "© OpenStreetMap-bidragsgivare, ODbL"
TK_KALLA = "Trafikkontoret, Stockholms stad, öppna data"


# ---------- hämtning ----------

def hamta_osm() -> list[dict]:
    data = urllib.parse.urlencode({"data": FRAGA}).encode()
    vanta = 10
    for runda in range(3):
        for url in OVERPASS:
            try:
                req = urllib.request.Request(url, data=data,
                                             headers={"User-Agent": "larsstromgren.github.io-bygg/1.0"})
                with urllib.request.urlopen(req, timeout=240) as r:
                    d = json.loads(r.read().decode("utf-8"))
                if d.get("remark"):
                    raise RuntimeError(d["remark"][:120])
                el = d.get("elements") or []
                print(f"  OSM: {len(el)} objekt från {url}")
                return el
            except Exception as e:
                print(f"    {url}: {str(e)[:100]}", file=sys.stderr)
        print(f"    väntar {vanta} s och provar igen", file=sys.stderr)
        time.sleep(vanta)
        vanta *= 2
    sys.exit("Ingen Overpass-server svarade. Inget skrivet. Prova senare.")


def hamta_tk_toaletter() -> list[dict]:
    nyckel = hamta_tk.las_nyckel()
    bas = hamta_tk.BAS.format(nyckel=nyckel)
    url = f"{bas}/collections/Toalett/items?f=application/json&limit=100"
    feats = []
    try:
        while url:
            d = hamta_tk.hamta(url)
            feats.extend(d.get("features") or [])
            nasta = next((l["href"] for l in d.get("links", []) if l.get("rel") == "next"), None)
            url = None if nasta == url else nasta
    except Exception as e:
        sys.exit(f"TK svarade inte: {hamta_tk.maskera(str(e), nyckel)}")
    print(f"  TK Toalett: {len(feats)} objekt")
    return feats


# ---------- hjälp ----------

def latlon(el: dict) -> tuple[float, float]:
    if "lat" in el:
        return el["lat"], el["lon"]
    return el["center"]["lat"], el["center"]["lon"]


def meter(a, b) -> float:
    dy = (a[0] - b[0]) * 111_320
    dx = (a[1] - b[1]) * 111_320 * math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot(dx, dy)


def janej(v):
    """TK skriver Ja, Nej, nej och ibland inget. Normalisera."""
    if v is None:
        return None
    v = str(v).strip().lower()
    return {"ja": "Ja", "nej": "Nej"}.get(v)


def tvatt(v):
    """Trimma text, tomt blir None."""
    if v is None:
        return None
    v = str(v).strip()
    return v or None


def punkt(lat, lon, props) -> dict:
    props = {k: v for k, v in props.items() if v is not None}
    return {"type": "Feature",
            "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
            "properties": props}


def skriv(namn: str, features: list[dict], kalla: str, tvinga: bool) -> None:
    ut = DATA / f"{namn}.geojson"
    if ut.exists() and not tvinga:
        gammalt = len(json.loads(ut.read_text(encoding="utf-8")).get("features", []))
        if gammalt and len(features) < gammalt * GRANS:
            print(f"  !! {namn}: {len(features)} mot tidigare {gammalt}. Skriver INTE. "
                  f"Kör med --tvinga om minskningen är verklig.")
            return
    ut.write_text(json.dumps(
        {"type": "FeatureCollection", "name": namn, "kalla": kalla, "hamtad": IDAG,
         "features": features},
        ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  OK {namn}: {len(features)} punkter, {ut.stat().st_size/1e3:.0f} kB -> data/{ut.name}")


# ---------- lagren ----------

def bygg_toaletter(tk: list[dict]) -> list[dict]:
    ut = []
    for f in tk:
        g = f.get("geometry") or {}
        if g.get("type") != "Point":
            continue
        lon, lat = g["coordinates"][:2]
        p = f["properties"]
        ut.append(punkt(lat, lon, {
            "placering": tvatt(p.get("Placering")),
            "typ": tvatt(p.get("Typ")),
            "huvudman": (tvatt(p.get("Huvudman")) or "").upper().replace("DANFO", "Danfo") or None,
            "stadsdel": tvatt(p.get("Stadsdelsnämnder")),
            "dricksfontan": janej(p.get("Dricksfontän")),
            "cykelpump": janej(p.get("Cykelpump")),
            "nr": tvatt(p.get("Anläggningsnummer")),
        }))
    return ut


def bygg_dricksfontaner(osm: list[dict], toaletter: list[dict]) -> list[dict]:
    ut = []
    for el in osm:
        t = el.get("tags", {})
        if t.get("amenity") != "drinking_water" and t.get("man_made") != "drinking_fountain":
            continue
        lat, lon = latlon(el)
        ut.append(punkt(lat, lon, {
            "namn": t.get("name") or t.get("description"),
            "flaska": {"yes": "Ja", "no": "Nej"}.get(t.get("bottle")),
            "avgift": {"yes": "Ja", "no": "Nej"}.get(t.get("fee")),
            "sasong": t.get("seasonal"),
            "oppet": t.get("opening_hours"),
            "inomhus": "Ja" if t.get("indoor") == "yes" else None,
            "kalla": "OSM",
            "osm": f"{el['type']}/{el['id']}",
        }))
    osm_lages = [(f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0]) for f in ut]
    nya = 0
    for f in toaletter:
        if f["properties"].get("dricksfontan") != "Ja":
            continue
        lon, lat = f["geometry"]["coordinates"]
        nara = [i for i, o in enumerate(osm_lages) if meter((lat, lon), o) < SAMMA_METER]
        if nara:
            ut[nara[0]]["properties"]["kalla"] = "OSM och TK"
            ut[nara[0]]["properties"].setdefault("namn", f["properties"].get("placering"))
            continue
        nya += 1
        ut.append(punkt(lat, lon, {
            "namn": f["properties"].get("placering"),
            "vid_toalett": "Ja",
            "kalla": "TK",
        }))
    print(f"  dricksfontäner: {len(osm_lages)} ur OSM, {nya} tillagda ur TK:s toaletter")
    return ut


def bygg_papperskorgar(osm: list[dict]) -> list[dict]:
    ut = []
    for el in osm:
        t = el.get("tags", {})
        if t.get("amenity") != "waste_basket":
            continue
        lat, lon = latlon(el)
        ut.append(punkt(lat, lon, {
            "sortering": t.get("waste"),
            "kontrollerad": t.get("check_date") or t.get("survey:date"),
            "osm": f"{el['type']}/{el['id']}",
        }))
    return ut


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--tvinga", action="store_true",
                   help="skriv även om antalet sjunkit under 70 procent av förra")
    a = p.parse_args()

    print("Hämtar")
    tk = hamta_tk_toaletter()
    osm = hamta_osm()

    print("Bygger")
    toaletter = bygg_toaletter(tk)
    skriv("toaletter", toaletter, TK_KALLA, a.tvinga)
    skriv("dricksfontaner", bygg_dricksfontaner(osm, toaletter),
          f"{OSM_KALLA}; {TK_KALLA}", a.tvinga)
    skriv("papperskorgar", bygg_papperskorgar(osm), OSM_KALLA, a.tvinga)


if __name__ == "__main__":
    main()
