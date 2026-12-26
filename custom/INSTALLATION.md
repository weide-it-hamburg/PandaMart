# PandaMart Custom Edition für Windows

Die Custom Edition ergänzt die persönliche Abholung von Geschäftseinnahmen. Der Standardwert `auto_deposit = 1` entspricht dem bisherigen Spielverhalten. Für persönliche Abholung mit sieben Tagen Kapazität verwende die folgenden Werte in **`plugins\pandamart.ini`**.

```ini
[businesses]
auto_deposit = 0
takings_wait_days = 7
```

Bearbeite die vorhandene Sektion bei geschlossenem Spiel. Jede Zeile soll nur einmal vorkommen. Eine bestehende INI mit eigenen Preisen behältst du bei. Bei einer Neuinstallation kannst du die vollständige Datei `examples\manual\pandamart.ini` aus dem ZIP als `plugins\pandamart.ini` verwenden. Die Datei enthält die Standardpreise. Der Mod liest die Konfiguration beim nächsten Start.

## Installation

Für die Basis v8 brauchst du Windows x64, den Offline-Storymodus im Spiel-Build 1794606036, reguläres VODKA und VISE ab 0.9.8. Spiel, VODKA und VISE werden separat installiert. Die jeweilige Basisversion steht in `BUILD.json`. Prüfe bei einem späteren Upstream-Release dessen Voraussetzungen in `UPSTREAM-README.txt`. [VISE](https://github.com/letilav0/VISE) · [PandaMart v8](https://github.com/Leering/PandaMart/releases/tag/v8)

1. Schließe Spiel und VODKA. Sichere in einem datierten Ordner außerhalb der Installation die Spielstände, den gesamten zugehörigen Ordner `phonemod-saves` inklusive Grundstücksdateien, die INIs, den PandaMart-Katalog und die bisherige Mod-Datei. Der Speicherordner liegt üblicherweise in `plugins`, bei älteren Installationen oft in `mods`. Bei der früheren integrierten Fassung gehört auch `7952987A\larp-mod` im VODKA-Datenverzeichnis zur Sicherung.
2. Installiere VISE gemäß dessen Anleitung. Starte das Spiel damit einmal und schließe es wieder. Finde den Ordner mit `vise_core.dll`.
3. Vergleiche `Get-FileHash -Algorithm SHA256 .\PandaMart-v8-custom.1.zip` mit der beiliegenden `.sha256`-Datei. Passe den Dateinamen an die Version an. Entpacke das ZIP zuerst in einen leeren Ordner.
4. Lege unter dem Ordner mit `vise_core.dll` die Dateien `plugins\phonemod.asi`, `plugins\pandamart.ini` und den vollständigen Ordner `plugins\catalog\` aus dem Paket ab. Wähle die gewünschte INI wie oben beschrieben. VISE lädt genau eine PandaMart-Kopie. Deaktiviere ältere PandaMart-DLLs im VODKA-Mod-Menü und lagere alte Kopien nach der Sicherung außerhalb der Ladeordner.
5. Starte den Storymodus mit einem Testspielstand. Prüfe in `phonemod.log` beim genutzten Speicherordner die Zeilen mit `phonemod: on after` und `config:`. Abweichende Werte erscheinen dort mit ihrem Namen. Bei gesetztem `LARP_PANDAMART_INI` zählt der im Log genannte Pfad. Öffne PandaMart auf dem Telefon und prüfe unter Geschäfte das Guthaben.
6. Gehe zu Fuß zur angezeigten Stelle und halte **Y** gedrückt. Die Abholstelle liegt gewöhnlich an der Tür, bei Partnerschaften an der Gehwegmarkierung und bei Delights Cabaret an der Bar im Gebäude. Prüfe den bestätigten Betrag und den Restbestand.

## Auszahlung und Kapazität

| Einstellung | Wirkung |
| --- | --- |
| `auto_deposit = 1` oder Schlüssel fehlt | Volle Spieltage gehen bei verfügbarem BuckMe-Konto automatisch ein. Frühere Abholung vor Ort ist möglich. |
| `auto_deposit = 0` | Neue Einnahmen der 14 Geschäfte einschließlich Partnerschaften warten vor Ort. Eine persönliche Abholung nutzt den gewöhnlichen Zahlungsweg des Spiels. Auch dabei kann BuckMe eine Gutschrift zeigen. |
| `takings_wait_days = 7` | Bis zu sieben Tageserträge sammeln sich pro Geschäft. Die Einstellung ist eine Obergrenze. Abholen kannst du schon am ersten Tag. |
| `night_safe_wait_days` | Mit Nachttresor gilt der größere Wert beider Tagesgrenzen. Bei sieben Tagen und dem Standardwert vier bleibt die Grenze sieben. |

Schlaf zählt als Spielzeit. Ein voller Tresor pausiert den Zuwachs, bis wieder Platz frei ist. PandaMart selbst zahlt seine Dividenden in beiden Modi automatisch an BuckMe. Bei v8 gilt die allgemeine Tagesgrenze auch für zurückgehaltene Dividenden. Der neue Schalter verändert keine Beträge, Preise oder anderen Zahlungswege.

Eine vor dem Moduswechsel gesendete Überweisung kann noch bestätigt werden. Der gespeicherte Beleg bestimmt die Abrechnung. Bei einer Teilzahlung bleibt der Rest verfügbar. Während einer unklaren Bestätigung kann die Abholung gesperrt sein. Prüfe Kontostand und Log und bewahre den Spielstand mit seinem Mod-Ordner auf. Ein beschädigter oder doppelter Beleg löst die bestehende Auszahlungssperre aus. Bei dauerhafter Sperre nutze die zusammengehörige Sicherung. Bearbeite die Belegzeilen keinesfalls von Hand.

## Update

- **Von v8 zur passenden Custom-Version** – Sichere zuerst alle oben genannten Dateien. Bei vorhandenem vollständigem v8-Katalog genügt der Austausch von `plugins\phonemod.asi` und das Ergänzen der zwei INI-Werte. Übernimm eigene Preise aus der vorhandenen Datei.
- **Von v7 oder früher** – Richte VISE und das komplette neue Paket ein. Übernimm die gesicherten Einstellungen und gegebenenfalls `phonemod.ini` aus `mods` in `plugins`. Belasse `mods\phonemod-saves` am bisherigen Ort. Die Erkennung erfolgt beim Start.
- **Neue Upstream-Basis** – Prüfe die Versionshinweise, sichere die Installation und aktualisiere ASI und Katalog gemeinsam. Übertrage neue INI-Schlüssel in die eigene Datei. Nutze einen separaten Spielstand für die [Abnahme](TESTPLAN.md).

## Rückkehr zur vorherigen Version

1. Für automatische Auszahlung genügt `auto_deposit = 1` und ein Neustart. Dann können bereits angesammelte volle Tage beim nächsten geeigneten Bankvorgang ausgezahlt werden.
2. Für einen vollständigen Rollback schließe das Spiel. Sichere auch den jetzigen Stand, falls du später darauf zurückgreifen möchtest. Entferne die Custom-ASI aus dem Ladeordner und spiele die zuvor gesicherte Version mit ihrer INI, dem zugehörigen Katalog und dem damaligen Ladeverfahren ein.
3. Wenn du auch den Spielfortschritt zurücksetzen möchtest, stelle Spielstand und zugehörigen Mod-Ordner aus derselben Sicherung gemeinsam wieder her. Dadurch gehst du zum Zeitpunkt der Sicherung zurück. Prüfe nach dem Start Besitz, Guthaben und die Zahl der geladenen Plugins.

Die Spielabnahme steht aus. Die Liste der Prüfungen und erwarteten Beträge liegt im [Testplan](TESTPLAN.md).
