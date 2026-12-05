"""Delade hjälpfunktioner för byggskripten i bygg/.

skriv()     skriver ett lager till data/, men vägrar om antalet objekt rasat
            under 70 procent av förra versionen (om inte tvinga=True). Det
            skyddar mot en halv hämtning som tyst ersätter en hel.
overpass()  kör en Overpass-fråga mot flera servrar med ökande väntetid.

Samma mönster som i bygg_service.py.
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data"
IDAG = time.strftime("%Y-%m-%d")
GRANS = 0.7

OVERPASS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
OSM_KALLA = "© OpenStreetMap-bidragsgivare, ODbL"


def overpass(fraga: str) -> list[dict]:
    data = urllib.parse.urlencode({"data": fraga}).encode()
    vanta = 10
    for _ in range(3):
        for url in OVERPASS:
            try:
                req = urllib.request.Request(
                    url, data=data, headers={"User-Agent": "larsstromgren.github.io-bygg/1.0"})
                with urllib.request.urlopen(req, timeout=300) as r:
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


def skriv(namn: str, features: list[dict], kalla: str, tvinga: bool = False,
          extra: dict | None = None) -> bool:
    ut = DATA / f"{namn}.geojson"
    if ut.exists() and not tvinga:
        gammalt = len(json.loads(ut.read_text(encoding="utf-8")).get("features", []))
        if gammalt and len(features) < gammalt * GRANS:
            print(f"  !! {namn}: {len(features)} mot tidigare {gammalt}. Skriver INTE. "
                  f"Kör med --tvinga om minskningen är verklig.")
            return False
    huvud = {"type": "FeatureCollection", "name": namn, "kalla": kalla, "hamtad": IDAG}
    huvud.update(extra or {})
    huvud["features"] = features
    ut.write_text(json.dumps(huvud, ensure_ascii=False, separators=(",", ":")),
                  encoding="utf-8")
    print(f"  OK {namn}: {len(features)} objekt, {ut.stat().st_size/1e3:.0f} kB -> data/{ut.name}")
    return True


def runda(koord, dec: int = 6):
    """Rundar koordinater rekursivt och tar bort ett eventuellt höjdvärde."""
    if isinstance(koord[0], (int, float)):
        return [round(koord[0], dec), round(koord[1], dec)]
    return [runda(k, dec) for k in koord]
