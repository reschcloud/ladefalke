# 0023 – EUPL-1.2 statt AGPL-3.0-or-later

- **Status:** angenommen
- **Entschieden:** 30.11.2026

## Kontext

Ladefalke war seit der Veröffentlichung ([0021](0021-oeffentliches-repo-ohne-echte-daten.md)) unter der
AGPL-3.0-or-later lizenziert. Die App richtet sich an Unternehmen in der EU (Oberfläche Deutsch, Spritpreise aus dem
EU Weekly Oil Bulletin, Länder Europas). Gewünscht ist eine Copyleft-Lizenz, die in allen EU-Amtssprachen gleich
verbindlich ist, auf europäisches Recht ausgerichtet ist und die Nutzung über das Netz ebenfalls erfasst.

Den Code hat ein einziger Urheber geschrieben (übrige Commits: Dependabot, nur Versionsnummern), daher ist ein
Wechsel ohne Zustimmung Dritter möglich.

## Entscheidung

Ab v1.18.0 steht Ladefalke unter der **EUPL-1.2** (SPDX `EUPL-1.2`, ohne „or later“ – die EUPL regelt spätere
Fassungen selbst). `LICENSE` enthält die offizielle englische Fassung der EU-Kommission; die übrigen Sprachfassungen
gelten gleichermaßen. Der Footer-Link „Quelltext“ (`QUELLTEXT_URL`) bleibt: Die EUPL zählt die Bereitstellung über das
Netz als Weitergabe und verlangt dabei die Angabe des Quelltexts (Art. 5).

Fremdbestandteile behalten ihre Lizenzen; ihre Lizenztexte liegen neben den Dateien (README „Lizenz“).

## Verworfene Alternativen

- Bei der AGPL-3.0-or-later bleiben – funktioniert, aber nur auf Englisch verbindlich und auf US-Recht hin formuliert.
- Freizügige Lizenz (MIT, Apache 2.0) – erlaubt geschlossene Ableger; Copyleft ist gewollt.

## Folgen

- Releases bis v1.17.2 bleiben unter der AGPL; wer sie bezogen hat, behält diese Rechte.
- Die EUPL ist mit GPL, AGPL, LGPL, MPL u. a. kompatibel (Anhang der EUPL): Abgeleitete Werke, die mit Code unter
  diesen Lizenzen verbunden werden, dürfen unter dieser Lizenz weitergegeben werden.
- Neue Fremdbestandteile nur mit EUPL-verträglicher Lizenz aufnehmen und ihren Lizenztext mitliefern.
