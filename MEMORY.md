# Memory, kartrepot

_Last updated: 2026-12-05._

Persistent minne för kartarbetet. Ändras bara på Lars begäran. Ligger i git,
vilket betyder att det följer med till varje dator som klonar repot. Det är
avsiktligt: projektminnet i Claude gör inte det, mappminnet gör.

---

## Detta repo är kartans hem

**`larsstromgren.github.io` är den enda giltiga källan för publicerade
kartlager.** Beslutat 2026-09-02 efter en genomgång av hela datorn.

Kartarbete låg spritt på nio platser: detta repo, `~/kartor-statistik`,
`~/Geopandas`, `~/ai/kartprojekt`, `~/data`, `~/koder`, samt fyra mappar i
Dropbox. Tjugofyra HTML-kartor totalt, varav två publicerade och resten döda.

Det gav namnkrockar med olika innehåll:

- `tunnelbana.geojson` fanns i två versioner. Den i Cowork OS hade **noll**
  objekt, en misslyckad nedladdning på 246 byte. Repots version har 571.
- Ett valdistriktslager fanns i två versioner. Den i `~/data` saknade
  tidsserien över tre val som den andra hade.

**Regeln som följer:** lager hämtas eller genereras hit, de kopieras inte hit.
`Cowork OS/AI och data/Geodata/` är inte längre datakälla.

Rollfördelning för de andra mapparna: `~/kartor-statistik` är analysbänken
(zondata, privat repo). `~/Geopandas` är kursmaterial. `~/ai/kartprojekt`
är avslutat, men geofabrik-extractet och Nolli-tekniken där är värda att
återanvända.

---

## Kör alltid `git pull` innan du börjar

Lars laddar ibland upp filer via **GitHubs webbgränssnitt**. Det skapar commits
med meddelandet "Add files via upload" som den lokala klonen inte känner till,
och nästa push från datorn vägras tills `git pull` körts.

Två sådana från 2026-08-12 upptäcktes först 2026-09-02, alltså tre veckor
senare. Den ena innehöll ett lager som inte borde ha publicerats.

**Regeln:** `git pull` först, alltid, innan något arbete påbörjas i repot.
Föredra att jobba från datorn framför webbgränssnittet, så att
commit-meddelandena säger vad som gjordes och varför. Lars egna äldre commits
är bra på det, webbgränssnittets är det inte.

---

## Trafikkontorets öppna data

**166 lager, gratis, bakom en API-nyckel.** Verifierat skarpt 2026-09-02.

- Nyckeln ligger i `.env` i repotroten, gitignorerad. Koordinatsystem
  SWEREF99 18 00, SRID 3011.
- **Nyckeln ligger i URL-sökvägen**, inte som parameter. Den kan alltså läcka
  via loggar och felmeddelanden, inte bara via git. `hamta_tk.py` maskerar den
  i sina felutskrifter.
- Hämtas med `python3 bygg/hamta_tk.py --lista` respektive
  `python3 bygg/hamta_tk.py <lager>`.

Fyra fynd som inte står i dokumentationen:

1. **Webbkatalogen visar 68 lager, API:t svarar med 166.** Det som saknas på
   webben är bland annat hela skyfallskarteringen, vinterväghållning per klass,
   sopsaltningsstråk, prioriterat gångnät, boendeparkering per område och
   parkeringstaxeområden. Lita på `/collections`, inte på webbsidan.
2. **Data levereras i WGS84 (EPSG:4326) trots att lagringen är EPSG:3011.**
   Svaren går rakt in i Leaflet utan omprojicering. Koordinaterna har tre
   värden, det tredje är höjd.
3. **Max 100 objekt per anrop.** Följer man inte `links[rel=next]` får man
   exakt 100 objekt, tyst, utan felmeddelande. `Cykelstrak_Linje` har 24 596.
4. **Hela `Trafikflode_Cykel` är märkt `Version 2017`.** Alla 1 020 sträckor.
   Får inte presenteras som nuläge. Toppvärden: Strömbron och Vasabron,
   12 000 cyklister per vardag.

Fullständig källkatalog, inklusive hackathonets femtio externa källor, finns i
`Cowork OS/statistik/KALLOR-geodata.md`.

---

## Servicelagren (publicerade 2026-12-04)

Toaletter, dricksfontäner och papperskorgar. Byggs om med
`python3 bygg/bygg_service.py`. Källvalet gjordes efter en täckningsgenomgång:

- **Toaletter:** bara TK:s lager `Toalett`, 92 st. Det är stadens egna
  offentliga toaletter. OSM har 222, men där ingår kaféer och toaletter som
  bara är för kunder.
- **Dricksfontäner:** OSM (34 st) och TK:s toaletter med Dricksfontän = Ja
  (12 st, varav 8 saknas i OSM). Punkter inom 40 m räknas som samma. 42 st.
- **Papperskorgar:** OSM, 2 339 st. **TK:s lager `skrapkorg` finns i
  katalogen men svarar med 0 objekt**, under alla namnvarianter. Det är oklart
  varför, och värt att fråga TK. OSM:s täckning är ojämn och visar var någon
  har kartlagt, inte var korgarna står.

OSM-data är ODbL och kräver källhänvisning. Overpass var överbelastad flera
gånger 2026-12-04. Skriptet försöker därför igen och vägrar skriva över ett
lager som krympt under 70 procent, om du inte kör med `--tvinga`.

---

## Grundlagren har byggskript (2026-12-05)

Sju lager lades in färdiga i februari 2026 utan att det skrevs ner hur. Nu
byggs alla om från källan med ett kommando:

| Lager | Skript | Källa |
|---|---|---|
| `cykelstrak_primara` | `bygg_cykelstrak.py` | TK:s lager `cykelstrak`, typerna Primärt stråk och Ungefärligt primärt stråk |
| `tunnelbana`, `pendeltag`, `sparvag_lokalbana`, `stombuss` | `bygg_kollektivtrafik.py` | OSM, SL:s ruttrelationer i Stockholms län via Overpass |
| `stadsdel_4326`, `stadsdel_befolkning` | `bygg_stadsdelar.py` (kör med `uv run`, se skriptets huvud) | Stadsbyggnadskontorets `Adm_area` på dataportalen, plus årsbokens tabell 2.4 |

Fyra fynd:

1. **TK har bytt namn på cykelstråkslagret** från `Cykelstrak_Linje` till
   `cykelstrak`, med fältnamn i gemener. Det gamla namnet ger 0 objekt utan
   felmeddelande. Lagret kräver `sortby`, och **varje sträcka levereras tio
   gånger**. Skriptet tar bort dubbletterna och kontrollerar att de är exakta.
   Andra TK-lager kan ha bytt namn på samma sätt.
2. **Dataportalens `Adm_area` har ett namnfel:** Vasastaden heter "HÄSSELBY
   GÅRD". Skriptet rättar det och kontrollerar läget.
3. **De 117 stadsdelarna har befolkning ur stadens egna siffror.** Varje värde
   är en summa av rader i tabell 2.4, enligt en kopplingstabell i skriptet som
   är kontrollerad mot ytan. Summan stämmer exakt, 991 937. Det rättade tre fel
   i februariversionen: Klara och Jakob låg i Gamla stan i stället för Norrmalm,
   Tekniska högskolan och Universitetet låg i Östermalm i stället för Norra
   Djurgården, och Roslagstull saknades (det hör till Östermalm). Reimersholme
   och Långholmen redovisas tillsammans. Detta kompletterar beslutet
   2026-10-02 i `CLAUDE.md`: de 117 går att använda för befolkning, bara inte
   med namnmatchning rakt av.

   **Samma namn är inte alltid samma område.** Skriptet kontrollerar därför
   varje körning mot SCB: RegSO 2025-gränserna (har statistikens namn) och
   folkmängd per DeSO 2024 fördelad på kvarter. 100 stadsdelar stämmer inom
   10 procent. Där statistiken drar gränsen annorlunda än kartan flyttas
   omkring 1 000 till 1 700 personer mellan grannar: Solhem och Lunda,
   Skarpnäcks gård och Skrubba/Orhem, Kungsholmen och Marieberg, Midsommarkransen
   och Liljeholmen, Hjorthagen och Ladugårdsgärdet. **Beslutat 2026-12-05:**
   de paren visas tillsammans på kartan, med gemensam befolkning och täthet,
   eftersom Lunda annars visade 19 invånare där omkring 1 600 bor. Listan
   (`POLYGONGRUPPER`) står i `bygg_stadsdelar.py`. Förteckning över alla indelningar:
   `Cowork OS/Trafiknämnden/Stadsdelsdatabas/INDELNINGAR.md`.
4. Tunnelbanans linjefärg tas nu från OSM-relationen. Februariversionen hade
   17 km grått "Tunnelbana" där vägarna saknade namn.

---

## Vad som inte får publiceras

Repot är **publikt**. GitHub Pages har ingen inloggning på gratisnivå. Allt som
läggs i `data/` blir nedladdningsbart av vem som helst.

Detta hör inte hemma här:

- **Data utan licens att publicera**, till exempel ur en kommersiell aktörs
  demo.
- **Underlag med embargo** eller som annars inte är offentligt än.
- **Partiarbete.** Valresultat är offentliga, men en karta över var ett parti
  är starkt, publicerad under Lars namn som sittande trafikborgarråd, är
  partiarbete och inte stadens.
- **Egna skattningar som kan förväxlas med källans**, om det inte framgår
  tydligt att de är egna.

Sådana lager ligger i det privata repot `kartor-statistik` och visas på en
**intern karta bakom inloggning** (Cloudflare Workers och Cloudflare Access).
Vilka lager det gäller, och varför, står där: `karta-intern/LASMIG.md` och
det privata repots minnesfiler. **Skriv inga detaljer om dem här**, eftersom
den här filen också är publik.

**Lås, använd dem:**

- `python3 bygg/kontrollera_publik.py` före varje commit.
- `.gitignore` spärrar de kända filnamnen.
- Byggskriptet för den interna kartan vägrar ladda upp om ett känsligt lager
  finns i detta repo.

**Beslutat 2026-12-05:** kartan delades i en publik och en intern sida med
samma kod. Den publika `index.html` har kroken `window.karta.laggTillLager`,
som den interna kartans tillägg använder. Repot återskapades med ren
historik, eftersom borttagna filer annars går att hämta ur gamla commits.

---

## Cykelpotentialsidan (byggd 2026-05-19)

`cykelpotential.html` visualiserar Strömgren m.fl. (2020), *Modeling commuter
modal shift from car trips to cycling*, J Transport Geography 86, 102740.
Plotly och Leaflet via CDN, inget byggsteg. Nås från huvudkartan via
pill-knappen "Cykelpotential" uppe till höger. Det är mönstret för länkar
till separata sidor.

`data/makroomraden_cykel.geojson` är studiens egen indelning i fem
makroområden (innerstad, norra och södra förorter, norra och södra länet),
inte SCB:s. Byggs av `~/kartor-statistik/scripts/build_makroomraden.py` ur
RegSO_2018_v2 och stadsdelsgeometrin. Validerad mot 18 kända platser.
Återanvänd den vid nya visualiseringar på samma indelning.

Källdatan har en rundningsdiff på 154 personer: Appendix A summerar till
111 333 i 30-minutersscenariot mot Tabell 3:s 111 487. Sankeyn visar därför
något färre än KPI-rutorna. Felet är studiens, inte vårt.

**Python:** ingen venv eller conda för geodata. Kör
`uv run --with geopandas --with pyogrio python3 <skript>`.

**`~/kartor-statistik`** flyttades ut ur Dropbox 2026-05-19, eftersom
Dropbox-synken kan korrumpera `.git/`. Speglas till det privata repot
`larsstromgren/kartor-statistik`.

---

Hackathonutmaningen "Framtidens hållbara och hälsosamma städer", där Lars satt
i juryn, är avklarad per 2026-09-02 och styr inget framåt.
