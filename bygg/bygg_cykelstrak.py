#!/usr/bin/env python3
"""Bygger lagret med de primära cykelstråken ur Stockholms cykelplan 2022.

    python3 bygg/bygg_cykelstrak.py            bygger lagret
    python3 bygg/bygg_cykelstrak.py --tvinga   skriver även om antalet rasat

Källa: Trafikkontorets öppna data, lagret cykelstrak
(openstreetgs.stockholm.se, OGC API Features). Nyckeln läses ur .env.

Lagret har 24 596 sträckor i sex typer: Regionalt cykelstråk, Huvudnät,
Primärt stråk, Ungefärligt huvudnät, Ungefärligt primärt stråk och Strategisk
koppling. Alla har referens = "Stockholms Cykelplan 2022" och giltig_från
2022-09-05. Kartan visar bara de primära stråken:

    Primärt stråk               6 231
    Ungefärligt primärt stråk       8

Två saker i API:t, upptäckta 2026-12-05:

1. Lagret hette tidigare Cykelstrak_Linje med fälten Typ och Referens. Nu heter
   det cykelstrak med fälten typ och referens, och kräver sortby (annars felet
   "Cannot do natural order without a primary key"). Det gamla namnet ger 0.
2. **Varje sträcka levereras tio gånger**, med samma id och samma geometri
   (numberMatched 245 960 i stället för 24 596). Skriptet tar bort dubbletterna
   på id och geometri, och avbryter om de inte är exakta kopior.

Filtret görs på servern med CQL2 och sidstorlek 1 000. Höjdvärdet tas bort,
koordinaterna rundas till sex decimaler (omkring en decimeter). Fälten döps
tillbaka till Typ och Referens, som index.html läser.

Utdata: data/cykelstrak_primara.geojson (linjer, EPSG:4326),
fälten Typ och Referens.
"""
import argparse
import json
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hamta_tk  # noqa: E402
from gemensamt import runda, skriv  # noqa: E402

LAGER = "cykelstrak"
TYPER = ("Primärt stråk", "Ungefärligt primärt stråk")
KALLA = "Trafikkontoret, Stockholms stad, öppna data (cykelstrak)"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--tvinga", action="store_true")
    a = p.parse_args()

    nyckel = hamta_tk.las_nyckel()
    bas = hamta_tk.BAS.format(nyckel=nyckel)
    filt = urllib.parse.quote("typ IN (" + ",".join(f"'{t}'" for t in TYPER) + ")")
    url = (f"{bas}/collections/{LAGER}/items?f=application/json&limit=1000"
           f"&sortby=id&filter-lang=cql2-text&filter={filt}")
    print("Hämtar")
    rader, matchade = [], None
    try:
        while url:
            d = hamta_tk.hamta(url)
            if "features" not in d:
                sys.exit(f"TK svarade med fel: {hamta_tk.maskera(str(d)[:200], nyckel)}")
            matchade = matchade or d.get("numberMatched")
            rader.extend(d["features"])
            nasta = next((l["href"] for l in d.get("links", []) if l.get("rel") == "next"), None)
            url = None if nasta == url else nasta
            print(f"\r    {len(rader)} av {matchade}", end="", file=sys.stderr)
    except Exception as e:
        sys.exit(f"TK svarade inte: {hamta_tk.maskera(str(e), nyckel)}")
    print(file=sys.stderr)
    if matchade and len(rader) != matchade:
        sys.exit(f"Hämtade {len(rader)} men API:t uppgav {matchade}. Inget skrivet.")

    per_id = {}
    for f in rader:
        i = f["properties"]["id"]
        if i in per_id:
            if per_id[i]["geometry"] != f["geometry"] or per_id[i]["properties"] != f["properties"]:
                sys.exit(f"id {i} förekommer med olika innehåll. Dubbletterna är inte exakta. Inget skrivet.")
            continue
        per_id[i] = f
    print(f"  {len(rader)} rader, {len(per_id)} unika sträckor")

    ut = []
    for i in sorted(per_id):
        f = per_id[i]
        g = f["geometry"]
        ut.append({"type": "Feature",
                   "geometry": {"type": g["type"], "coordinates": runda(g["coordinates"])},
                   "properties": {"Referens": f["properties"].get("referens"),
                                  "Typ": f["properties"]["typ"]}})
    for t in TYPER:
        print(f"  {t}: {sum(1 for f in ut if f['properties']['Typ'] == t)}")
    print("Skriver")
    skriv("cykelstrak_primara", ut, KALLA, a.tvinga)


if __name__ == "__main__":
    main()
