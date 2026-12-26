# Wartung und Windows-Build

Der Fork verwendet `custom` als Arbeits- und Standardbranch. Die offizielle Website liegt auf `main`, der Quellcode auf `source`. Release-Basis ist der jeweilige stabile GitHub-Release-Tag. Für v8 zeigt der Tag auf `af48aff021f71889ff8535d84545e0e5782e5920`. Das Versionsschema ist `<Upstream-Tag>-custom.<Revision>`, beginnend mit `v8-custom.1`.

## Lokaler Build

Verwende Windows x64, Git, Python 3.11 oder neuer und rustup. Die getestete Umgebung nutzt Rust 1.98.1 für MSVC x64, Visual Studio Build Tools mit dem x64-C++-Workload und Windows SDK 10.0.26100.0. Die Rust-Version und Komponenten legt `rust-toolchain.toml` fest. Für erste Downloads ist Internetzugriff erforderlich.

```powershell
git -c core.autocrlf=false clone --branch custom https://github.com/weide-it-hamburg/PandaMart.git
Set-Location PandaMart
git config --local core.autocrlf false
git remote add upstream https://github.com/Leering/PandaMart.git
git config --local remote.pushDefault origin
git fetch upstream --tags
rustup toolchain install 1.98.1-x86_64-pc-windows-msvc --profile minimal --component rustfmt,clippy
python -B -X utf8 scripts/custom_build.py --tag v8 --revision 2
```

Um eine ausgelieferte Version exakt zu wählen, wechsle vor dem Build mit `git switch --detach v8-custom.2` auf deren Tag. Anschließend führt `git switch custom` zum Entwicklungsbranch zurück. Für andere Versionen ersetze Tag, Revision und bei Bedarf die Rust-Version.

Das Skript prüft einen sauberen Git-Arbeitsbaum, die Übereinstimmung von Quellcode und Originalpaket sowie beide Archiv-Prüfsummen. Es gleicht jede Möbel-ID, den Modellnamen und die SHA-256-Prüfsumme mit dem Manifest ab. Die sieben Rust-Pakete laufen mit optimiertem Testprofil, aktiven Testprüfungen, 16 MiB Thread-Stack und zwei Testthreads. Die in v8 ausdrücklich ignorierten Spezialtests bleiben separat. Danach entsteht die ASI aus dem Release-Build von `phonemod`. Der Paketprüfer vergleicht Exporte und Bilddaten, erstellt eine vollständige Dateiliste mit SHA-256 und liest die Archive zur Kontrolle erneut ein.

- Ausgabe unter `dist\v8-custom.2\` mit Installations-ZIP und Prüfsummendatei. Ein existierendes Verzeichnis bleibt erhalten. Wähle zum Wiederholen z. B. `--out dist\repeat`.
- Vorgehaltene ZIPs können mit `--cache <Ordner>` genutzt werden. Die v8-Dateinamen und SHA-256-Werte stehen in `scripts/custom_build.py`. Bei einem fehlerhaften Cache verschiebe die genannte Datei zur Seite und starte neu.
- Ab v8-custom.2 verwendet die Release-ASI den mit Rust ausgelieferten [LLVM-Linker im Windows-Modus](https://doc.rust-lang.org/rustc/codegen-options/index.html#linker-flavor) und `/Brepro`. Das Skript vereinheitlicht die Pfade der Standardbibliothek unabhängig von der optionalen Komponente `rust-src` und verwendet UTC für die Git-Zeitstempel. Visual Studio Build Tools und das Windows SDK liefern weiter die benötigten Bibliotheken und Prüfwerkzeuge. Vergleiche für denselben Tag die SHA-256-Werte von ZIP und ASI. Das Runner-Image `windows-2025` erhält regelmäßig Aktualisierungen.
- Die Release-ASI wird ohne pfadabhängige PDB-Kennung gebaut. Für die Fehlersuche kannst du einen getrennten direkten Cargo-Build mit Debug-Informationen erstellen.
- Das ZIP enthält eine vollständige Standard-INI, eine Beispiel-INI, den Katalog und die Lizenzdateien. `BUILD.json` nennt die beiden Commits, die Paketbasis, die Testzahl und den ASI-Hash. `source.zip` enthält den Quellbaum und die zum Kompilieren benötigte Galerie.

### Direkter Referenz-Build

Für die unveränderte Referenz verwende einen separaten Checkout des Upstream-Tags. Lade den dazugehörigen Build-Asset-Download und prüfe die in der [Originaldokumentation](https://github.com/Leering/PandaMart#download-checksums) genannte SHA-256. Entpacke die Galerie unter `build-assets\pandakea`. Für einen direkten Nachbau der Custom-ASI aus dem mitgelieferten `source.zip` ist die Galerie bereits vorhanden.

```powershell
$env:PANDAKEA_PHOTOS = (Resolve-Path .\build-assets\pandakea).Path
python -B -X utf8 -c "from pathlib import Path; from scripts.pengvin_package import verify_gallery; verify_gallery(Path('build-assets/pandakea'))"
cargo build --locked --release -p phonemod
```

Das direkte Upstream-Kommando erzeugt `target\release\phonemod.dll`. Für den Nachbau der Custom-ASI ab v8-custom.2 im entpackten Quellbaum mit integrierter Galerie verwendet der folgende Aufruf dieselben Build-Optionen wie der Workflow. Er läuft ohne Git und schreibt nach `target\custom\release\phonemod.dll`.

```powershell
@'
from pathlib import Path
import subprocess, sys
sys.path.insert(0, "scripts")
from custom_build import build_environment, verify_gallery
photos = Path("build-assets/pandakea").resolve()
verify_gallery(photos)
rustc = subprocess.check_output(["rustc", "-Vv"], text=True)
env = build_environment(photos, Path("target/custom").resolve(), rustc)
subprocess.run(["cargo", "build", "--locked", "--release", "-p", "phonemod"], env=env, check=True)
'@ | python -B -X utf8 -
Get-FileHash -Algorithm SHA256 .\target\custom\release\phonemod.dll
```

Die DLL wird im Installationspaket als `plugins\phonemod.asi` ausgeliefert. Die Installations- und Spieltests stehen in [INSTALLATION.md](INSTALLATION.md) und [TESTPLAN.md](TESTPLAN.md).

## Upstream und Releases

Der [Workflow](../.github/workflows/custom-release.yml) prüft täglich um 05:27 UTC den neuesten stabilen Release von [Leering/PandaMart](https://github.com/Leering/PandaMart/releases/latest). GitHub führt Zeitpläne auf dem Standardbranch aus und kann sie bei 60 Tagen Inaktivität eines öffentlichen Repositories deaktivieren. Den Status zeigt die Actions-Seite. [GitHub-Dokumentation](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows)

1. `prepare` prüft Version, Release-Assets, Quelldateien des Merge-Kandidaten und gemeinsame Historie. Der Merge läuft lokal im Runner. Ein bereits integrierter Release mit Custom-Tag wird beim Zeitplan übersprungen.
2. `windows` übernimmt den exakten Commit aus dem Git-Bundle bzw. den vorhandenen Commit. Nur ein erfolgreicher Prüf- und Build-Lauf liefert ein Installationspaket.
3. `release` arbeitet mit den Skripten des Ausgangscommits. Der Job prüft Quellstand, Release-Digests, Branch und Build-Metadaten erneut, schiebt Branch und neuen Tag atomar und lädt das ZIP mit SHA-256 als Entwurf hoch. Erst wenn die bei GitHub gespeicherten Dateihashes stimmen, wird eine geplante neue Version veröffentlicht.

Bei manueller Ausführung auf `custom` ist `verify` voreingestellt. Dabei bleibt das Ergebnis ein Actions-Artefakt. `draft` erstellt den Git-Tag und einen Release-Entwurf, `publish` veröffentlicht nach den Prüfungen. Für eine neue Revision derselben Basis erhöhe den Eingabewert `revision`. Der Zeitplan beginnt bei einer neuen Basis mit 1. Ein vorhandener Entwurf mit Tag zählt für den Zeitplan als bearbeitete Version. GitHub-Entwürfe sind für Personen mit Schreibrechten sichtbar.

### Fehler beheben

- **Merge-Konflikt oder geänderte Upstream-Workflows** – Prüfe die im Job genannten Dateien. Erzeuge in einem sauberen Checkout von `custom` mit `git switch -c review-v9` einen Prüfbranch. Hole den genauen Tag mit `git fetch upstream --tags` und führe z. B. `git merge --no-ff v9` aus. Prüfe beide Seiten und die Workflow-Berechtigungen. Löse Konflikte, nutze `git add` nur für die bereinigten Dateien und schließe den Merge ab. Ein Abbruch ist mit `git merge --abort` möglich, solange dieser Merge offen ist.
- **Test-, Format- oder Buildfehler** – Lies zuerst die fehlgeschlagene Prüfung im Actions-Log. Prüfe bei geänderten Formaten insbesondere `deposit_due`, `balance`, `spot_line`, `Payday`, `shopdaily`, `pandamart.ini`, die Lizenzdateien und das Bildmanifest. Passe Code und Tests an. Committe auf dem Prüfbranch, baue dort mit `--tag v9 --revision 1` und übernimm den geprüften Stand anschließend per Fast-forward auf `custom`. Starte auf GitHub zuerst `verify`.
- **Branch oder Upstream während des Builds geändert** – Starte eine neue Prüfung vom aktuellen `custom`-Commit. Führt der Upstream eine neue Historie oder ein abweichendes Tag-Format ein, überprüfe die Zuordnung vor einer Anpassung von `scripts/custom_sync.py`.
- **Fehler beim Hochladen** – Prüfe, ob der Tag bereits auf den getesteten Commit zeigt, und kontrolliere den Entwurf. Nutze das Actions-Artefakt desselben Laufs, ergänze fehlende Dateien und überprüfe beide SHA-256-Werte. Bei einem korrigierten Build verwende die nächste freie Revision. Veröffentlichte Tags und Assets bleiben versioniert.

Der Gameplay-Commit ist von der Build-Infrastruktur getrennt. Für einen späteren Beitrag an das Originalprojekt dient er als Ausgangspunkt für einen Branch auf der passenden Quellhistorie. Die öffentliche Website des Upstreams hat eine eigene Historie.
