# ZoneRunner

## Zweck und Funktionsumfang

ZoneRunner ermittelt für eine Liste von Personen die benötigten ZVV-Tarifzonen je Zielort
und schreibt das Ergebnis als Excel-Datei.

Der Ablauf ist:

1. Die Anwendung liest Personen mit Wohnadresse und einem oder mehreren Zielorten aus einer
   Excel-Arbeitsmappe.
2. Wohnadresse und Zielorte werden über die Swisstopo-Suche geokodiert. Gibt es mehrere
   Treffer, wird die Adresse im Konsolenfenster ausgewählt.
3. Für jeden Zielort werden bis zu 10 öffentliche Verkehrsverbindungen über die
   Open-Data-Schnittstelle abgefragt.
4. Die Haltestellen der Verbindungen werden anhand ihrer Koordinaten den Zonen des
   ZVV-Tarifzonen-Geopackages zugeordnet.
5. Pro Zielort wird die Verbindung mit den meisten unterschiedlichen Zonen gewählt. Die
   Zonen werden anschließend je Zielort in die Ausgabedatei geschrieben.

Die Anwendung arbeitet über die Konsole und ist kein grafisches Programm. Für einen
vollständigen Lauf ist Netzwerkzugang zu den beiden externen Schnittstellen erforderlich.

## Voraussetzungen

- Python `>= 3.10` (deklariert in `pyproject.toml`, Paketname `zone-runner`, Version `0.1.0`).
- Die in `requirements.txt` aufgeführten Python-Pakete, insbesondere `openpyxl`, `pandas`,
  `geopandas`, `pyogrio`, `shapely`, `pyproj` und `requests`.
- Die Tarifzonen-Datei `gps_data/tarifzonen.gpkg`. Sie wird standardmäßig verwendet und
  enthält die Zonen als Spalte `zone` sowie Geometrien im Koordinatensystem `EPSG:2056`.
- Für einen vollständigen Programmlauf: Netzwerkzugriff auf
  `https://api3.geo.admin.ch` und `https://transport.opendata.ch`.
- Für eine Installation im editierbaren Modus: `setuptools>=61` gemäß Build-System in
  `pyproject.toml`.
- Für den optionalen Windows-Build über `build_win.bat`: eine Build-Umgebung `.env-build`
  mit den Projektabhängigkeiten und PyInstaller.

## Installation und Programmstart

Alle Befehle werden aus dem Repository-Stammverzeichnis ausgeführt. Abhängigkeiten können
zum Beispiel in einer virtuellen Umgebung installiert werden:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

In einer Offline-Umgebung kann aus einem lokalen Wheelhouse installiert werden:

```bash
python -m pip install --no-index --find-links <wheelhouse> -r requirements.txt
```

Anschließend kann das Projekt entweder editierbar installiert oder direkt über `PYTHONPATH`
gestartet werden:

```bash
python -m pip install -e .
python -m main
```

Ohne Installation:

```bash
PYTHONPATH=src python -m main
```

Das Modul heißt `main` und liegt unter `src/main.py`. Der Start über
`PYTHONPATH=src python -m main` wurde im Checkout geprüft.

Die Standardpfade werden relativ zum Repository-Stammverzeichnis aufgelöst:

- Eingabe: `Input.xlsx`
- Ausgabe: `Output.xlsx`
- Tarifzonen: `gps_data/tarifzonen.gpkg`

Beide Arbeitsmappen sind in `.gitignore` eingetragen. Die Anwendung öffnet die Eingabe- und
Ausgabedatei nicht über Kommandozeilenargumente, sondern verwendet diese Standardpfade.

Optional kann unter Windows die Anwendung mit `build_win.bat` als Konsolenanwendung gebaut
werden. Das Skript erwartet `.env-build\Scripts\python.exe`, ruft PyInstaller auf und kopiert
`gps_data\tarifzonen.gpkg` nach `dist\ZoneRunner\gps_data\`.

## Eingabe- und Ausgabeformat

### Eingabe

Die Eingabedatei ist `Input.xlsx` mit einem Arbeitsblatt namens `Eingabe`. Zeile 1 enthält
die Überschrift und wird nicht ausgewertet; die Daten beginnen in Zeile 2. Die Spalten sind:

| Spalte | Inhalt | Pflicht |
| --- | --- | --- |
| A | Name | ja |
| B | Adresse | ja |
| C, D, … | Zielorte | mindestens ein Zielort |

Die Anzahl der Zielorte darf je Person unterschiedlich sein. Vollständig leere Zeilen
werden übersprungen. Innerhalb einer Datenzeile müssen Name, Adresse und mindestens ein
Zielort gefüllt sein; leere Zellen am Ende einer Zeile sind erlaubt. Texte werden vor der
Verarbeitung von Leerzeichen am Rand bereinigt.

Ein vollständiges Beispiel liegt unter
[examples/ZoneRunner_Eingabe_Beispiel_v2.xlsx](examples/ZoneRunner_Eingabe_Beispiel_v2.xlsx).

### Ausgabe

Die Ausgabedatei ist `Output.xlsx` mit dem Arbeitsblatt `Auswertung`. Die Kopfzeile lautet:

`Name`, `Adresse`, `Zielort 1` … `Zielort n`, `Zonen 1` … `Zonen n`

Dabei ist `n` die größte Anzahl an Zielorten über alle eingelesenen Personen. Die
Zielort-Spalten werden mit den Zielorten der jeweiligen Person gefüllt, die Zonen-Spalten
mit den zugehörigen Zonen. Jede Zonenzelle enthält die Zonennummern als kommagetrennte
Liste, zum Beispiel `110, 120`. Die Zonenliste wird pro Zielort aus der gewählten
Verbindung gebildet.

Die Ausgabedatei wird ausschließlich neu angelegt. Existiert `Output.xlsx` bereits, bricht
das Speichern mit einem `FileExistsError` ab, statt die Datei zu überschreiben. Vor einem
neuen Lauf muss eine vorhandene Ausgabedatei daher entfernt oder umbenannt werden.

Die Struktur der Ausgabedatei zeigt
[examples/ZoneRunner_Auswertung_Beispiel_v2.xlsx](examples/ZoneRunner_Auswertung_Beispiel_v2.xlsx);
in diesem Beispiel sind die Zonenspalten leer.

## Ausführung der Unit-Tests

Die Unit-Tests verwenden `unittest`. Die VS-Code-Konfiguration in `.vscode/settings.json`
aktiviert die Testausführung mit `-s ./tests -p test_*.py` und deaktiviert pytest; über
`.vscode/python.env` wird `PYTHONPATH=src` gesetzt.

Der Testbefehl lautet:

```bash
PYTHONPATH=src python -m unittest discover -v -s ./tests -p "test_*.py"
```

Die Tests arbeiten mit Mocks und benötigen keine Netzwerkverbindung.

## Architekturdokumentation

Die Komponenten und ihre Abhängigkeiten sind in
[doc/PROJECT_MAP.md](doc/PROJECT_MAP.md) dokumentiert.
