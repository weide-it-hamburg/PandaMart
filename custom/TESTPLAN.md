# Spielabnahme für PandaMart Custom Edition

**Die Spielabnahme steht aus.** Die Rust-Tests prüfen die Abrechnung mit simulierten Zeitpunkten, Spielstandzeilen und Zahlungsantworten. Die folgenden Schritte prüfen die tatsächliche Mod in VISE.

## Vorbereitung

1. Verwende eine separate, gesicherte Testinstallation im Offline-Storymodus. Sichere Spielstände, passendes `phonemod-saves`, ASI, Katalog und INIs nach der [Installationsanleitung](INSTALLATION.md).
2. Wähle einen Spielstand mit entsperrtem BuckMe und ausreichend freiem Kontorahmen. Verwende für die ersten Prüfungen möglichst nur **Bump & Grind Coffee** ohne Upgrades. Bei v8 mit Standardpreisen kostet es 25.000 $ und erwirtschaftet 900 $ pro Spieltag. Deaktiviere für diesen Test Nebeneinkünfte, sofern sie die Messung stören, oder rechne sie separat ab.
3. Notiere je Prüfung Version aus `BUILD.json`, Spielslot, INI-Werte, Spieluhr, Kontostand, Bargeld und den im Telefon angezeigten Geschäftsbestand vor und nach der Aktion. Startmeldungen und die aktive INI stehen in `phonemod.log`. Sichere das Log vor einem Neustart.
4. Beginne jede Zeitmessung direkt nach Kauf oder vollständig bestätigter Abholung. Ein Tag sind 24 Spielstunden. Für die Beispiele gelten acht Stunden pro Schlaf. Nutze ein funktionierendes Bett in einer regulären Immobilie. Zwischen den Schlafvorgängen vergeht zusätzlich Spielzeit. Prüfe deshalb den erwarteten Betrag anhand der Uhr. Warte nach Missionen oder Zwischensequenzen auf die Freigabe der Auszahlung.

## Prüffälle

| Prüfung | Aktion | Erwartung mit v8-Standardpreisen |
| --- | --- | --- |
| Bestehender Spielstand | Einen gesicherten v8-Spielstand mit alter INI ohne `auto_deposit` laden. Besitz, Upgrades und Kassen prüfen. | Die vorhandenen Daten sind lesbar. Die Automatik verwendet den Wert 1. |
| Automatik | `auto_deposit = 1` setzen, neu starten und ab Kauf mindestens 24 Stunden verstreichen lassen. | Ein voller Tag ergibt einmal 900 $ auf BuckMe. Ein angebrochener weiterer Tag wartet in der Kasse. |
| Frühzeitige Abholung | Nach acht Stunden am Kaffeeladen zu Fuß Y gedrückt halten. | Rund 300 $ gehen ein. Die Kasse beginnt nach der Erfassung des abgeholten Betrags neu zu zählen. |
| Schlaf bei manueller Abholung | Mit `auto_deposit = 0` und `takings_wait_days = 7` neu starten. Dreimal acht Stunden schlafen. Speichern und neu laden. | Der Laden hält gut 900 $ bereit. Der Tageswechsel erzeugt keine Überweisung des Ladens. |
| Vor-Ort-Interaktion | Am richtigen Marker stehen, angezeigten Betrag notieren, Y halten. Nach Abschluss erneut prüfen, speichern und laden. | Die Zahlung entspricht der Anzeige. Nur seit dem erfassten Zeitpunkt hinzugekommene Erträge warten erneut. |
| Mehrere Standorte | Mit zwei Geschäften nur eines leeren. Zusätzlich eine Partnerschaft am Gehweg oder Delights Cabaret an der Innenbar testen. | Jede Stelle zahlt nur ihren eigenen Bestand aus. |
| Sieben-Tage-Grenze | Beim Kaffee ohne Upgrades acht Tage ohne Abholung verstreichen lassen. Abholen und einen Tag abwarten. | Höchstens 6.300 $ vor Abholung, danach wieder rund 900 $. Übergelaufene Tage werden nicht nachbezahlt. |
| Upgrades | Beide Ertragsstufen kaufen. Danach leeren und neu messen. Nachttresor mit den Tagesgrenzen 7 und 4 prüfen. | 1.125 $ bzw. 1.350 $ pro Tag. Mit beiden Stufen maximal 9.450 $. Die Tagesgrenze bleibt sieben. |
| Wechsel auf Automatik | Mit manueller Abholung rund 36 Stunden ansammeln, speichern und schließen. Mit Wert 1 denselben Slot laden. | Bei freiem BuckMe werden die aufgelaufenen vollen Tage einmal verrechnet. Der anteilige Rest bleibt abholbar. |
| Abgelehnt oder teilweise bezahlt | Einen bereits vorhandenen Teststand nahe dem Kontolimit verwenden, falls verfügbar. Erst nach Rückmeldung erneut prüfen. | Nur die tatsächlich bestätigte Summe wird verrechnet. Bei Ablehnung bleibt der Anspruch erhalten. Nach Schaffung von Platz kann der Rest abgeholt werden. |
| Ausstehender Beleg | Falls eine Kopie eines Spielstands mit echtem offenem Beleg vorliegt, diese im manuellen Modus laden. | Eine alte Bestätigung wird genau einmal verarbeitet. Bei ungeklärtem Status bleibt die Abholung gesperrt. Weder Belege noch Konten manuell bearbeiten. |
| Dividende | Bei Besitz von PandaMart mit `auto_deposit = 0` einen vollen Spieltag abwarten. | Die Standarddividende von 2.500.000 $ geht bei genügend Platz auf BuckMe. Die Ladenkassen behalten ihre Erträge. |
| Andere Systeme | Einen normalen Kauf tätigen, den Bestand eines weiteren Geschäfts und eine andere reguläre Zahlung kontrollieren. | Der Kauf kostet den angezeigten Preis. Die fremde Zahlung folgt ihrem bisherigen Ablauf. |
| Oberfläche | Mit `LARP_PANDAMART_LANG=de-DE` in `plugins\phonemod.ini` starten. Geschäft, Kaufhinweis und Pandakea öffnen. | Die Texte beschreiben den gewählten Modus, die Abholstelle stimmt und die Möbelbilder erscheinen. |

## Protokoll

Halte pro Fall Soll, Ist, bestanden oder offen und bei Abweichungen die passende Logstelle fest. Beende die Testreihe bei doppelter Gutschrift, verlorenen Restbeträgen oder beschädigtem Spielstand. Bewahre die Testkopie auf und stelle nur die zusammengehörige Sicherung wieder her. Nicht verfügbare Grenzfälle als offen vermerken.
