# Fremdbestandteile

Ladefalke selbst steht unter der EUPL-1.2 (siehe [LICENSE](LICENSE)). Mitgeliefert werden diese Fremdbestandteile;
sie behalten ihre Lizenzen. Die Lizenztexte liegen neben den Dateien und in [LICENSES/](LICENSES/); maschinenlesbar
in [REUSE.toml](REUSE.toml).

| Bestandteil | Version | Lizenz | Dateien | Lizenztext |
|---|---|---|---|---|
| Leaflet | 1.9.4 | BSD-2-Clause | `app/static/leaflet/leaflet.*` | `app/static/leaflet/LICENSE-leaflet.txt` |
| Leaflet.heat mit simpleheat | – | BSD-2-Clause | `app/static/leaflet/leaflet-heat.js` | `app/static/leaflet/LICENSE-leaflet-heat.txt`, `LICENSE-simpleheat.txt` |
| htmx | 2.0.11 | 0BSD | `app/static/htmx.min.js` | `LICENSES/0BSD.txt` |
| Pico CSS | 2.1.1 | MIT | `app/static/pico.min.css` | `app/static/LICENSE-pico.txt` |
| Material Design Icons (Pictogrammers), ausgewählte Icons | 7.4.47 | Apache-2.0 | `app/icons_mdi.py` (erzeugt von `werkzeuge/mdi_icons.py`) | `app/static/mdi/` |
| Natural Earth (Basiskarte, Straßen, Gewässer, Relief) | – | gemeinfrei | `app/static/geo/` | `LICENSES/LicenseRef-PublicDomain-NaturalEarth.txt` |
| GeoNames, kleinere Orte der Basiskarte (cities5000) | – | CC-BY-4.0, © GeoNames, www.geonames.org | `app/static/geo/basiskarte.js` (erzeugt von `werkzeuge/basiskarte.py`) | `LICENSES/CC-BY-4.0.txt` |

Nicht mitgeliefert, sondern im Betrieb von der App geladen: die GeoNames-Postleitzahlen (CC-BY-4.0, © GeoNames; die
Nennung steht unter Einstellungen → System).

Das Docker-Image enthält außerdem Python-Pakete (alle unter freizügigen Lizenzen, psycopg unter LGPL-3.0, Pyphen
wahlweise unter MPL 1.1/LGPL/GPL; feste Versionen in `requirements-lock.txt`) und Debian-Pakete mit eigenen Lizenzen;
sie werden unverändert mitgeliefert, die Lizenztexte liegen im Image (`/usr/share/doc`, Python-Paketdaten).
