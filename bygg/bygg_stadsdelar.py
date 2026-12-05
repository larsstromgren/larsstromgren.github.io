#!/usr/bin/env python3
"""Bygger de 117 stadsdelarna och befolkningstätheten per stadsdel.

    uv run --with geopandas --with pyogrio --with openpyxl python3 bygg/bygg_stadsdelar.py
    ... bygg/bygg_stadsdelar.py --hamta     laddar ner geometrin på nytt

Två lager med samma geometri:

    data/stadsdel_4326.geojson        NAMN, KATEGORI
    data/stadsdel_befolkning.geojson  dessutom befolkning_2024, area_km2,
                                      tathet och, där det behövs,
                                      befolkning_avser

GEOMETRI

Stadsbyggnadskontorets "SHP_utanfastigheter_nya_granser" på Stockholms
dataportal, filen Adm_area, rader med KATEGORI = Stadsdel. SWEREF99 18 00
(EPSG:3011), omprojiceras till EPSG:4326.
https://dataportalen.stockholm.se/dataportalen/Data/Stadsbyggnadskontoret/SHP_utanfastigheter_nya_granser.zip
Zip-filen sparas i bygg/cache/sbk/ (gitignorerad) och hämtas bara om den
saknas, eller med --hamta.

**Namnfel i källan** (zip daterad 2025-11-14, shapefilen 2020-12-10): Vasastaden
heter "HÄSSELBY GÅRD", så att Hässelby gård förekommer två gånger och
Vasastaden saknas. Polygonen med RAMKLIPP = yes är Vasastaden (3,09 km² mitt i
innerstaden). Skriptet döper om den och kontrollerar läget.

BEFOLKNING

Stockholms statistiska årsbok, tabell 2.4, folkmängd 2024-12-31 per
statistisk stadsdel (135 rader). Ligger i Cowork OS/statistik/.

Statistikens stadsdelar och kartans 117 är inte samma indelning. Utanför
innerstaden matchar de på namn. I innerstaden räknar statistiken
församlingsbaserade områden (Klara, Jakob, Gustav Vasa). Kopplingen nedan,
KOPPLING, säger vilka statistikrader som ligger i vilken stadsdel. Varje
befolkningssiffra är därmed en summa av stadens egna rader, ingen skattning.

Kopplingen är kontrollerad mot ytan: statistikradernas areal ska stämma med
polygonens. Skriptet skriver ut alla avvikelser över 15 procent. Det var så
felen i den tidigare, handgjorda versionen (april 2026) hittades: Klara och
Jakob låg i Gamla stan i stället för Norrmalm, Tekniska högskolan och
Universitetet låg i Östermalm i stället för Norra Djurgården, och Roslagstull
saknades.

KONTROLL MOT SCB (körs efter skrivningen, --utan-kontroll hoppar över)

Ytan visar inte om en gräns har flyttats. Därför två oberoende kontroller med
SCB:s öppna data, cachade i bygg/cache/scb/:

1. Gränser: SCB:s RegSO 2025 har samma namn som 117 av statistikens 135
   stadsdelar. För varje sådan mäts hur stor del som ligger i den stadsdel
   kopplingen anger. Det var så Roslagstull hittades: RegSO Engelbrekts kyrka
   (Roslagstull och Stureplan-Lärkstaden) ligger till 99 procent i Östermalm.
2. Befolkning: SCB:s folkmängd per DeSO 2024 (summan blir exakt 995 574)
   fördelas på stadsdelarna efter kvartersyta och jämförs med tabellens siffror.

Kända skillnader 2026-12-05, där statistiken drar gränsen på ett annat ställe
än kartan. Siffrorna är SCB minus stadens, ungefärliga:

    Lunda +1 600, Solhem -1 400        folk i kartans Lunda räknas i Solhem
    Skrubba +1 200, Orhem +350,        folk i kartans Skrubba och Orhem
      Skarpnäcks gård -1 700             räknas i Skarpnäcks gård
    Marieberg +1 300, Kungsholmen -1 500   Östra S:t Göran går in i Marieberg
    Liljeholmen +1 400, Midsommarkransen -1 000   17 procent av RegSO
                                       Midsommarkransen ligger i Liljeholmen
    Hjorthagen och Ladugårdsgärdet     se ovan, gränsen går olika
    Farstanäset +500                   räknas i Farsta strand
    Riddarholmen, Skeppsholmen         räknas i Gamla stan respektive Norrmalm

Summan över varje sådant par stämmer, så kopplingen är rätt men gränserna är
olika. Övriga 100 stadsdelar stämmer inom 10 procent eller 200 personer.

Beslut 2026-12-05 (Lars): de fem första paren ovan visas tillsammans på kartan
(POLYGONGRUPPER), på samma sätt som Reimersholme och Långholmen. Alla i
gruppen får gruppens befolkning och täthet, och popupen säger det. Annars
skulle till exempel Lunda visa 19 invånare där omkring 1 600 bor.

Fyra stadsdelar saknar egen rad (UTAN_RAD): Skeppsholmen räknas i Jakobs
församling, alltså i Norrmalm, och Riddarholmen i Storkyrkan, alltså i Gamla
stan. Ytkontrollen bekräftar båda. Farstanäset redovisas inte separat och
Hansta är naturreservat. De fyra får ingen siffra, bara en förklaring i
befolkning_avser.

Kvarstående avvikelser i ytkontrollen, granskade 2026-12-05: Akalla (polygonen
är mindre än statistikens område, men alla invånare ligger i huvuddelen),
Gamla stan (Storkyrkan omfattar även Riddarholmen) samt Hjorthagen och
Ladugårdsgärdet, som tillsammans stämmer (885 mot 896 ha) men där gränsen
mellan dem går olika i kartan och statistiken. Hjorthagens siffra omfattar
därför även Värtahamnen.

En statistikrad, Reimersholme - Långholmen, täcker två polygoner. Den delas
inte upp. Båda polygonerna får hela siffran, tätheten räknas på deras
sammanlagda yta och fältet befolkning_avser säger att siffran gäller båda.

Summan kontrolleras mot tabellens rad "Hela staden" minus "På kommunen
skrivna": 995 574 minus 3 637 blir 991 937.
"""
import argparse
import re
import sys
import unicodedata
import urllib.request
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gemensamt import IDAG, REPO  # noqa: E402

URL = ("https://dataportalen.stockholm.se/dataportalen/Data/Stadsbyggnadskontoret/"
       "SHP_utanfastigheter_nya_granser.zip")
CACHE = REPO / "bygg/cache/sbk"
ZIP = CACHE / "SHP_utanfastigheter_nya_granser.zip"
VALV = Path("/Users/larsstromgren/Dropbox (Personlig)/Cowork OS")
STAT = VALV / ("statistik/2.4-areal-och-befolkningstathet-i-stadsdelsomraden-"
               "sdn-delar-och-stadsdelar-2024-12-31.xlsx")

GEO_KALLA = "Stadsbyggnadskontoret, Stockholms stad, dataportalen (Adm_area)"
STAT_KALLA = "Stockholms statistiska årsbok tabell 2.4, folkmängd 2024-12-31"
HELA_STADEN = 991_937  # 995 574 minus 3 637 på kommunen skrivna

# SCB, för kontrollerna. Öppna data.
SCB_WFS = ("https://geodata.scb.se/geoserver/stat/wfs?service=WFS&version=2.0.0"
           "&request=GetFeature&typeNames=stat:{lager}&outputFormat=application/json"
           "&CQL_FILTER=kommunkod='0180'")
SCB_API = "https://api.scb.se/OV0104/v1/doris/sv/ssd/BE/BE0101/BE0101Y/FolkmDesoAldKon"
SCB_CACHE = REPO / "bygg/cache/scb"
# RegSO som slår ihop flera av statistikens rader.
REGSO_RADER = {
    "KLARA-JACOB": ["KLARA", "JAKOB"],
    "ENGELBREKTS KYRKA": ["ROSLAGSTULL", "STUREPLAN-LÄRKSTADEN"],
    "ÖSTRA SANKT GÖRAN": ["ÖSTRA S:T GÖRAN"],
    "OSCARS KYRKA": ["OSCARS K:A"],
    "SOLHEM-LUNDA": ["SOLHEM", "LUNDA"],
    "RIKSBY-ÅKESHOV": ["RIKSBY", "ÅKESHOV"],
    "NOCKEBYHOV-OLOVSLUND": ["NOCKEBYHOV", "OLOVSLUND"],
}

# Statistikrader (normaliserade namn) per kartstadsdel, där namnen inte räcker.
# Alla andra rader kopplas till polygonen med samma namn.
KOPPLING = {
    "NORRMALM": ["KLARA", "JAKOB", "SÖDRA ADOLF FREDRIK", "SÖDRA JOHANNES"],
    "GAMLA STAN": ["STORKYRKAN"],          # Storkyrkan omfattar även Riddarholmen
    "VASASTADEN": ["GUSTAV VASA", "NORRA ADOLF FREDRIK", "NORRA JOHANNES",
                   "VÄSTRA MATTEUS", "ÖSTRA MATTEUS"],
    # Roslagstull ligger i Östermalm: SCB:s RegSO Engelbrekts kyrka (Roslagstull
    # och Stureplan-Lärkstaden) ligger till 99 procent i kartans Östermalm.
    "ÖSTERMALM": ["HEDVIG ELEONORA", "OSCARS K:A", "STUREPLAN-LÄRKSTADEN", "ROSLAGSTULL"],
    "NORRA DJURGÅRDEN": ["TEKNISKA HÖGSKOLAN", "UNIVERSITETET"],
    "LADUGÅRDSGÄRDET": ["GÄRDET"],
    "HJORTHAGEN": ["HJORTHAGEN-VÄRTAHAMNEN"],
    "KUNGSHOLMEN": ["KUNGSHOLM", "ÖSTRA S:T GÖRAN"],
    "SÖDERMALM": ["MARIATORGET", "MELLERSTA HÖGALID", "NORRA HÖGALID",
                  "SÖDRA HÖGALID", "SÖDRA STATION", "VÄSTRA KATARINA",
                  "ÖSTRA KATARINA", "NORRA SOFIA", "SÖDRA SOFIA"],
    "HAMMARBYHÖJDEN": ["HAMMARBYHÖJDEN", "BLÅSUT"],
    "HÄGERSTEN": ["HÄGERSTEN", "ÖRNSBERG SV"],
    "ULVSUNDA INDUSTRIOMR": ["ULVSUNDA INDUSTRIOMRÅDE"],
}
# Statistikrader som täcker flera polygoner och inte delas upp.
# Stadsdelar där statistikens gräns går annorlunda än kartans. Alla rader som
# hamnar i någon av dem räknas för hela gruppen. Se KONTROLL MOT SCB ovan.
POLYGONGRUPPER = [
    ("SOLHEM", "LUNDA"),
    ("SKARPNÄCKS GÅRD", "SKRUBBA", "ORHEM"),
    ("KUNGSHOLMEN", "MARIEBERG"),
    ("MIDSOMMARKRANSEN", "LILJEHOLMEN"),
    ("HJORTHAGEN", "LADUGÅRDSGÄRDET"),
]
GRUPPER = {
    "REIMERSHOLME-LÅNGHOLMEN": ["REIMERSHOLME", "LÅNGHOLMEN"],
}
# Stadsdelar utan egen statistikrad. Deras invånare räknas i grannen, eller
# finns inte. Visas i popupen i stället för en nolla.
UTAN_RAD = {
    "SKEPPSHOLMEN": "räknas i Norrmalm (Jakobs församling)",
    "RIDDARHOLMEN": "räknas i Gamla stan (Storkyrkoförsamlingen)",
    "FARSTANÄSET": "redovisas inte separat, räknas troligen i Farsta strand",
    "HANSTA": "naturreservat, ingen redovisad befolkning",
}
REGIONER = {"VÄSTERORT", "SÖDERORT", "INNERSTADEN", "INRE STADEN", "YTTRE STADEN",
            "HELA STADEN", "PÅ KOMMUNEN SKRIVNA"}


def nyckel(s: str) -> str:
    s = unicodedata.normalize("NFC", str(s))
    s = re.sub(r"\((huvuddelen|del av|exkl[^)]*)\)\s*\d*", "", s)
    s = re.sub(r"\d+$", "", s.strip())
    s = re.sub(r"\s*-\s*", "-", s)
    return re.sub(r"\s+", " ", s).strip().upper()


def tal(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0  # tankstreck och punkt i källan betyder inget


# ---------- geometri ----------

def las_geometri(hamta: bool) -> gpd.GeoDataFrame:
    if hamta or not ZIP.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        print(f"  laddar ner {URL}")
        urllib.request.urlretrieve(URL, ZIP)
    # Mappnamnet i zip-filen har ett å som unzip på macOS inte klarar.
    with zipfile.ZipFile(ZIP) as z:
        for n in z.namelist():
            b = Path(n).name
            if b.startswith("Adm_area."):
                (CACHE / b).write_bytes(z.read(n))
    g = gpd.read_file(CACHE / "Adm_area.shp")
    g = g[g["KATEGORI"] == "Stadsdel"].copy()
    g["NAMN"] = g["NAMN"].map(lambda s: unicodedata.normalize("NFC", s))

    fel = (g["NAMN"] == "HÄSSELBY GÅRD") & (g["RAMKLIPP"] == "yes")
    if fel.sum() == 1 and "VASASTADEN" not in set(g["NAMN"]):
        c = g[fel].geometry.iloc[0].centroid
        if not (152_000 < c.x < 154_000 and 6_580_000 < c.y < 6_583_000):
            sys.exit(f"Polygonen som borde vara Vasastaden ligger fel ({c.x:.0f}, {c.y:.0f}). Inget skrivet.")
        g.loc[fel, "NAMN"] = "VASASTADEN"
        print("  rättade namnfelet i källan: HÄSSELBY GÅRD (RAMKLIPP=yes) -> VASASTADEN")
    if len(g) != 117 or g["NAMN"].nunique() != 117:
        sys.exit(f"Väntade 117 unika stadsdelar, fick {len(g)} rader och {g['NAMN'].nunique()} namn.")
    g = g[["NAMN", "KATEGORI", "geometry"]].sort_values("NAMN").reset_index(drop=True)
    g["area_m2"] = g.geometry.area
    return g


# ---------- statistik ----------

def las_statistik() -> pd.DataFrame:
    raw = pd.read_excel(STAT, header=None)
    rader = []
    for _, r in raw.iterrows():
        if not pd.isna(r[0]) or not isinstance(r[1], str):
            continue  # SDN-delar och områden har kod i första kolumnen
        k = nyckel(r[1])
        if k in REGIONER or not k:
            continue
        if not isinstance(r[2], (int, float)) and not isinstance(r[5], (int, float)):
            continue  # rubrikrader
        rader.append({"nyckel": k, "rad": r[1].strip(), "folk": tal(r[5]),
                      "land_ha": tal(r[2]), "totalt_ha": tal(r[4])})
    return pd.DataFrame(rader)


def koppla(geo: gpd.GeoDataFrame, stat: pd.DataFrame) -> pd.DataFrame:
    polygoner = set(geo["NAMN"])
    mal = {}
    for poly, rader in KOPPLING.items():
        if poly not in polygoner:
            sys.exit(f"KOPPLING nämner {poly}, som inte finns i geometrin.")
        for r in rader:
            mal[r] = (poly,)
    for rad, polys in GRUPPER.items():
        mal[rad] = tuple(polys)

    stat = stat.copy()
    def utvidga(m):
        if m is None:
            return None
        for g in POLYGONGRUPPER:
            if set(m) & set(g):
                m = tuple(dict.fromkeys(list(g) + [x for x in m if x not in g]))
        return m

    for g in POLYGONGRUPPER:
        if not set(g) <= polygoner:
            sys.exit(f"POLYGONGRUPPER nämner {sorted(set(g) - polygoner)}, som inte finns i geometrin.")
    stat["mal"] = [utvidga(mal.get(k) or ((k,) if k in polygoner else None))
                   for k in stat["nyckel"]]
    okopplade = stat[stat["mal"].isna()]
    if len(okopplade):
        sys.exit("Statistikrader utan stadsdel:\n" + okopplade.to_string())
    for k in set(mal) - set(stat["nyckel"]):
        sys.exit(f"KOPPLING eller GRUPPER nämner raden {k}, som inte finns i statistiken.")
    return stat


# ---------- kontroll mot SCB ----------

def hamta_scb(hamta: bool) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame, dict]:
    """RegSO 2025, DeSO 2025 och folkmängd per DeSO 2024-12-31. Cachas."""
    import json
    SCB_CACHE.mkdir(parents=True, exist_ok=True)
    lager = {}
    for namn in ("RegSO_2025", "DeSO_2025"):
        fil = SCB_CACHE / f"{namn}.geojson"
        if hamta or not fil.exists():
            print(f"  hämtar {namn} från SCB")
            urllib.request.urlretrieve(SCB_WFS.format(lager=namn), fil)
        lager[namn] = gpd.read_file(fil).set_crs(3006, allow_override=True).to_crs(3011)
    fil = SCB_CACHE / "folkmangd_deso2025_2024.json"
    if hamta or not fil.exists():
        print("  hämtar folkmängd per DeSO 2024 från SCB")
        koder = sorted(lager["DeSO_2025"]["desokod"].map(lambda k: f"{k}_DeSO2025"))
        fraga = {"query": [
            {"code": "Region", "selection": {"filter": "item", "values": koder}},
            {"code": "Alder", "selection": {"filter": "item", "values": ["totalt"]}},
            {"code": "Kon", "selection": {"filter": "item", "values": ["1+2"]}},
            {"code": "Tid", "selection": {"filter": "item", "values": ["2024"]}}],
            "response": {"format": "json"}}
        req = urllib.request.Request(SCB_API, data=json.dumps(fraga).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.loads(r.read().decode("utf-8"))
        folk = {x["key"][0].split("_")[0]: int(x["values"][0]) for x in d["data"]}
        fil.write_text(json.dumps(folk), encoding="utf-8")
    folk = json.loads(fil.read_text(encoding="utf-8"))
    return lager["RegSO_2025"], lager["DeSO_2025"], folk


def kontrollera_granser(geo, stat, regso) -> None:
    """Ligger statistikens område där kopplingen säger? RegSO 2025 har samma
    namn och i praktiken samma gränser som statistikens stadsdelar."""
    mal = dict(zip(stat["nyckel"], stat["mal"]))
    poly = dict(zip(geo["NAMN"], geo.geometry))
    print("Kontroll 1: ligger SCB:s RegSO i den stadsdel kopplingen anger? Under 90 procent:")
    utan, avvik = [], 0
    for r in regso.itertuples():
        k = nyckel(r.regsonamn)
        rader = REGSO_RADER.get(k, [k])
        if not all(x in mal for x in rader):
            utan.append(r.regsonamn)
            continue
        malpoly = {p for x in rader for p in mal[x]}
        inne = r.geometry.intersection(gpd.GeoSeries([poly[p] for p in malpoly]).union_all()).area
        andel = inne / r.geometry.area
        if andel < 0.9:
            avvik += 1
            resten = sorted(((r.geometry.intersection(g).area / r.geometry.area, n)
                             for n, g in poly.items() if n not in malpoly), reverse=True)[:2]
            print(f"    {r.regsonamn:<28} {andel:4.0%} i {', '.join(sorted(malpoly)).title()}; "
                  + ", ".join(f"{a:.0%} i {n.title()}" for a, n in resten if a > 0.02))
    if not avvik:
        print("    inga")
    print(f"    ({len(utan)} RegSO är indelade på annat sätt och jämförs inte: {', '.join(utan)})")


def kontrollera_befolkning(geo, deso, folk, befolkning) -> None:
    """Fördela SCB:s befolkning per DeSO på stadsdelarna, viktat efter
    kvartersyta (så att parker och naturreservat inte får invånare), och jämför
    med siffrorna ur stadens tabell."""
    adm = gpd.read_file(CACHE / "Adm_area.shp")
    kv = adm[adm["KATEGORI"].str.startswith("Kvarter")][["geometry"]].copy()
    kv["geometry"] = kv.geometry.make_valid()
    deso = deso[["desokod", "geometry"]].copy()
    deso["folk"] = deso["desokod"].map(folk)
    bit = gpd.overlay(kv, deso, how="intersection", keep_geom_type=True)
    bit = gpd.overlay(bit, geo[["NAMN", "geometry"]], how="intersection", keep_geom_type=True)
    bit["yta"] = bit.area
    bit["folk_del"] = bit["folk"] * bit["yta"] / bit.groupby("desokod")["yta"].transform("sum")
    scb = bit.groupby("NAMN")["folk_del"].sum().to_dict()
    totalt = f"{sum(folk.values()):,}".replace(",", " ")
    print(f"Kontroll 2: befolkning ur SCB:s DeSO 2024 ({totalt} personer), fördelad på "
          "kvarter. Skillnad över 10 procent och 200 personer:")
    avvik = 0
    for namn, grupp in sorted(befolkning.items()):
        stadens = grupp[0]
        delar = grupp[1]
        s = sum(scb.get(n, 0) for n in delar)
        if abs(s - stadens) > max(200, 0.1 * stadens):
            avvik += 1
            print(f"    {' + '.join(d.title() for d in delar):<30} stadens {stadens:>7}  "
                  f"SCB {s:>7.0f}  ({s - stadens:+.0f})")
    if not avvik:
        print("    inga")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--hamta", action="store_true", help="ladda ner geometrin och SCB:s data på nytt")
    p.add_argument("--utan-kontroll", action="store_true", help="hoppa över kontrollerna mot SCB")
    a = p.parse_args()

    print("Läser geometri")
    geo = las_geometri(a.hamta)
    print("Läser statistik")
    stat = koppla(geo, las_statistik())
    total = stat["folk"].sum()
    print(f"  {len(stat)} rader, {total:,} personer".replace(",", " "))
    if total != HELA_STADEN:
        print(f"  !! summan är {total}, väntade {HELA_STADEN}")
        return 1

    # befolkning och statistikareal per mål (en polygon eller en grupp)
    per_mal = stat.groupby("mal").agg(folk=("folk", "sum"), land_ha=("land_ha", "sum"),
                                      totalt_ha=("totalt_ha", "sum"),
                                      rader=("rad", lambda s: ", ".join(s))).reset_index()
    yta = dict(zip(geo["NAMN"], geo["area_m2"]))
    tackta = {pl for m in per_mal["mal"] for pl in m if per_mal.loc[per_mal["mal"] == m, "folk"].sum()}
    otackta = set(geo["NAMN"]) - tackta
    if otackta != set(UTAN_RAD):
        sys.exit(f"Stadsdelar utan befolkning: {sorted(otackta)}, UTAN_RAD har {sorted(UTAN_RAD)}.")
    print(f"  {len(tackta)} av 117 stadsdelar har befolkning, övriga förklaras i UTAN_RAD")

    print("Kontrollerar ytan, avvikelse över 15 procent:")
    avvik = 0
    for r in per_mal.itertuples():
        poly_ha = sum(yta[pl] for pl in r.mal) / 1e4
        diff = min(abs(poly_ha - r.land_ha), abs(poly_ha - r.totalt_ha)) / poly_ha
        if diff > 0.15:
            avvik += 1
            print(f"    {' + '.join(r.mal):<28} polygon {poly_ha:7.0f} ha, "
                  f"statistik land {r.land_ha} / totalt {r.totalt_ha} ha  ({r.rader})")
    if not avvik:
        print("    inga")

    befolkning, avser, tathet = {}, {}, {}
    for r in per_mal.itertuples():
        km2 = sum(yta[pl] for pl in r.mal) / 1e6
        for pl in r.mal:
            befolkning[pl] = int(r.folk)
            tathet[pl] = int(round(r.folk / km2)) if r.folk else None
            if len(r.mal) > 1:
                namn = [x.title() for x in r.mal]
                avser[pl] = ", ".join(namn[:-1]) + " och " + namn[-1] + " tillsammans"

    ut = geo.to_crs(4326)
    ut["geometry"] = ut.geometry.set_precision(1e-6)

    bas = ut[["NAMN", "KATEGORI", "geometry"]]
    skriv(bas, "stadsdel_4326", GEO_KALLA)

    bef = bas.copy()
    bef["befolkning_2024"] = [befolkning.get(n) or None for n in bef["NAMN"]]
    bef["area_km2"] = [round(yta[n] / 1e6, 3) for n in bef["NAMN"]]
    bef["tathet"] = [tathet.get(n) for n in bef["NAMN"]]
    bef["befolkning_avser"] = [avser.get(n) or UTAN_RAD.get(n) for n in bef["NAMN"]]
    skriv(bef, "stadsdel_befolkning", f"{GEO_KALLA}; {STAT_KALLA}")

    if not a.utan_kontroll:
        print("Kontrollerar mot SCB")
        regso, deso, folk = hamta_scb(a.hamta)
        kontrollera_granser(geo, stat, regso)
        grupper = {}
        for n in geo["NAMN"]:
            if n in befolkning:
                malet = next(m for m in per_mal["mal"] if n in m)
                grupper[malet] = (befolkning[n], list(malet))
            else:
                grupper[(n,)] = (0, [n])
        kontrollera_befolkning(geo, deso, folk, {" ".join(k): v for k, v in grupper.items()})
    return 0


def skriv(df: gpd.GeoDataFrame, namn: str, kalla: str) -> None:
    import json
    d = json.loads(df.to_json(drop_id=True, na="drop"))
    for f in d["features"]:  # pandas gör heltal med luckor till flyttal
        for k in ("befolkning_2024", "tathet"):
            if isinstance(f["properties"].get(k), float):
                f["properties"][k] = int(f["properties"][k])
    ut = REPO / "data" / f"{namn}.geojson"
    gammalt = json.loads(ut.read_text(encoding="utf-8")) if ut.exists() else {"features": []}
    if gammalt["features"] and len(d["features"]) < 0.7 * len(gammalt["features"]):
        sys.exit(f"{namn}: {len(d['features'])} mot tidigare {len(gammalt['features'])}. Inget skrivet.")
    d = {"type": "FeatureCollection", "name": namn, "kalla": kalla, "hamtad": IDAG,
         "features": d["features"]}
    ut.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  OK {namn}: {len(d['features'])} objekt, {ut.stat().st_size/1e3:.0f} kB -> data/{ut.name}")


if __name__ == "__main__":
    sys.exit(main())
