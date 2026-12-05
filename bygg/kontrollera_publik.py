"""Kontrollerar att den publika kartan inte innehåller något som inte får publiceras.

Kör före varje commit:  python3 bygg/kontrollera_publik.py
Avslutar med kod 1 och en lista över fel om något hittas.
Se avsnittet "Vad som inte får publiceras" i MEMORY.md.
"""
import pathlib
import re
import sys

ROT = pathlib.Path(__file__).resolve().parent.parent
FORBJUDNA = ("movementanalytics", "valkretsar_mp")
SIDOR = ("index.html", "cykelpotential.html")
TANKSTRECK_KONTROLLERAS_I = ("index.html",)
TANKSTRECK = ("—", "–")


def kontrollera():
    fel = []
    for fil in sorted((ROT / "data").iterdir()):
        if fil.name.lower().startswith(FORBJUDNA):
            fel.append(f"Förbjuden fil i data/: {fil.name}")
    for sida in SIDOR:
        text = (ROT / sida).read_text(encoding="utf-8")
        for ord_ in FORBJUDNA:
            if ord_ in text.lower():
                fel.append(f"{sida} nämner {ord_}")
        for m in re.finditer(r"[\"'](data/[^\"']+\.geojson)[\"']", text):
            if not (ROT / m.group(1)).exists():
                fel.append(f"{sida} hämtar {m.group(1)}, som saknas")
        if sida in TANKSTRECK_KONTROLLERAS_I:
            for nr, rad in enumerate(text.splitlines(), 1):
                if any(t in rad for t in TANKSTRECK):
                    fel.append(f"{sida}:{nr} innehåller tankstreck")
    return fel


if __name__ == "__main__":
    fel = kontrollera()
    print("\n".join(fel) if fel else "OK: inget som inte får publiceras.")
    sys.exit(1 if fel else 0)
