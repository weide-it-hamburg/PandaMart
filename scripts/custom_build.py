"""Build the tested Windows plugin and its complete, self-contained release ZIP."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import tomllib
import urllib.request
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from pengvin_package import ROOT, digest, verify_gallery

UPSTREAM = "Leering/PandaMart"
V8_HASHES = {
    "PandaMart-v8.zip": "2d94928f734d1322f9f81bba1fbfa65606c979722c25d1f4d044420919123a99",
    "PandaMart-v8-build-assets.zip": "2d1370ee50d5efaf471cb235e96ac42573802062934e30992f5cd3dd81d1d619",
}
PACKAGES = ["phonemod", "phonemod-hle", "phonemod-gpu", "phonemod-loader",
            "larp-i18n", "modsig", "larp-core"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True, encoding="utf-8").strip()


def hashes_for(release):
    version = release["tag_name"]
    require(re.fullmatch(r"v\d+(?:\.\d+)*", version), "unexpected upstream version")
    require(not release["draft"] and not release["prerelease"], "stable releases only")
    hashes = {}
    for name in (f"PandaMart-{version}.zip", f"PandaMart-{version}-build-assets.zip"):
        asset, = [a for a in release["assets"] if a["name"] == name]
        checksum = asset.get("digest") or ""
        require(re.fullmatch(r"sha256:[0-9a-f]{64}", checksum), f"missing SHA-256 for {name}")
        hashes[name] = checksum.removeprefix("sha256:")
    if version == "v8":
        require(hashes == V8_HASHES, "upstream v8 archives changed")
    return hashes


def download(cache, version, name, expected):
    archive = cache / name
    if not archive.exists():
        url = f"https://github.com/{UPSTREAM}/releases/download/{version}/{name}"
        print(f"Downloading {name}", flush=True)
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            part = Path(tmp) / name
            with urllib.request.urlopen(url, timeout=120) as response, part.open("wb") as out:
                shutil.copyfileobj(response, out)
            require(digest(part) == expected, f"invalid download {name}")
            part.rename(archive)
    require(digest(archive) == expected, f"bad cached archive, move it aside and retry: {archive}")
    return archive


def files(archive):
    entries = [item.filename for item in archive.infolist() if not item.is_dir()]
    for name in entries:
        require(not any(p in ("", ".", "..") for p in name.split("/"))
                and "\\" not in name and ":" not in name, f"unsafe archive name {name}")
    require(len(entries) == len({p.casefold() for p in entries}), "duplicate archive entry")
    return sorted(entries)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_manifest(archive):
    names = set(files(archive))
    names.remove("SHA256SUMS.txt")
    for line in archive.read("SHA256SUMS.txt").decode("utf-8-sig").splitlines():
        checksum, _, name = line.partition("  ")
        require(name in names and sha(archive.read(name)) == checksum.lower(), f"bad checksum for {name}")
        names.remove(name)
    require(not names, f"unverified entries {sorted(names)}")


def verify_release(official, source):
    verify_manifest(official)
    notice = official.read("NOTICE.txt").decode("utf-8-sig")
    require(f"Source commit {source}." in notice, "official ZIP points at another source revision")
    required = {"LICENSE-GPL-3.0.txt", "LICENSE-PandaMart-MIT.txt", "LICENSE-VODKA.txt",
                "licenses/VISE-LICENSE.txt", "README.txt", "plugins/phonemod.asi", "plugins/pandamart.ini"}
    require(required.issubset(files(official)), "official release layout changed")
    tracked = subprocess.check_output(["git", "archive", "--format=zip", source], cwd=ROOT)
    with ZipFile(io.BytesIO(tracked)) as tag, ZipFile(io.BytesIO(official.read("source.zip"))) as supplied:
        require(files(tag) == files(supplied), "source file list differs from official tag")
        for name in files(tag):
            require(tag.read(name) == supplied.read(name), f"source mismatch: {name}")
        require(tag.read("apps/larp/pandamart.ini") == official.read("plugins/pandamart.ini"),
                "packaged upstream INI differs from source")


def extract_gallery(assets, work):
    for name in files(assets):
        require(re.fullmatch(r"build-assets/pandakea/(?:manifest\.csv|\d+\.png)", name),
                f"unexpected build asset {name}")
        assets.extract(name, work)
    gallery = work / "build-assets/pandakea"
    verify_gallery(gallery)
    return gallery


def build_environment(gallery, target, rustc):
    # rust-src changes the standard library's panic locations. Use the same
    # virtual source root that the distributed compiler uses without it.
    sysroot = Path(subprocess.check_output(["rustc", "--print", "sysroot"], cwd=ROOT, text=True).strip())
    compiler = re.search(r"^commit-hash: ([a-f0-9]{40})$", rustc, re.M)
    require(compiler, "expected an official Rust compiler with a commit hash")
    source = sysroot / "lib/rustlib/src/rust/library"
    linker = sysroot / "lib/rustlib/x86_64-pc-windows-msvc/bin/rust-lld.exe"
    require(linker.is_file(), "Rust's bundled Windows linker is missing")
    env = os.environ.copy()
    env["PANDAKEA_PHOTOS"] = str(gallery)
    env["CARGO_TARGET_DIR"] = str(target)
    env["CARGO_PROFILE_RELEASE_DEBUG"] = "0"
    env["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join([
        f"--remap-path-prefix={ROOT}=/pandamart",
        f"--remap-path-prefix={env.get('CARGO_HOME', Path.home() / '.cargo')}=/cargo",
        f"--remap-path-prefix={env.get('RUSTUP_HOME', Path.home() / '.rustup')}=/rustup",
        "-Clink-arg=/Brepro",
        f"--remap-path-prefix={source}=/rustc/{compiler[1]}/library",
        f"-Clinker={linker}",
        "-Clinker-flavor=lld-link",
        # rustc also requests a PDB at debug=0 on MSVC. Its identifier
        # depends on the build path and would change the shipped ASI.
        "-Clink-arg=/DEBUG:NONE",
    ])
    return env


def run_tests(gallery, target):
    env = dict(os.environ, PANDAKEA_PHOTOS=str(gallery), CARGO_TARGET_DIR=str(target),
               RUST_MIN_STACK="16777216", RUST_TEST_THREADS="2",
               CARGO_PROFILE_TEST_OPT_LEVEL="2", CARGO_PROFILE_TEST_DEBUG="0",
               CARGO_PROFILE_TEST_INCREMENTAL="false")
    packages = [item for name in PACKAGES for item in ("-p", name)]
    command = ["cargo", "test", "--locked", "--no-fail-fast", *packages]
    log = target / "custom-tests.log"
    with subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True,
                          encoding="utf-8", errors="replace") as process, log.open("w", encoding="utf-8") as out:
        for line in process.stdout:
            out.write(line)
            if line.startswith(("running ", "test result:")) or "over 60 seconds" in line:
                print(line, end="", flush=True)
    report = log.read_text(encoding="utf-8")
    if process.returncode:
        print(report)
        raise subprocess.CalledProcessError(process.returncode, command)
    passed = sum(map(int, re.findall(r"^test result: ok\. (\d+) passed", report, re.M)))
    ignored = sum(map(int, re.findall(r"^test result: ok\..*? (\d+) ignored", report, re.M)))
    cases = re.findall(r"^test business::deposit_tests::(\w+) \.\.\. ok$", report, re.M)
    require(len(cases) >= 6 and "storefront_auto_deposit_is_opt_out_and_independent_of_capacity ... ok"
            in report, "custom payout tests missing")
    print(f"{passed} Rust tests passed, {ignored} ignored", flush=True)
    return passed, ignored


def exports(binary):
    installer = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
    vs = subprocess.check_output([installer, "-latest", "-products", "*", "-requires",
                                  "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                                  "-property", "installationPath"], text=True).strip()
    require(vs, "MSVC x64 build tools missing")
    dumpbin = sorted((Path(vs) / "VC/Tools/MSVC").glob("*/bin/Hostx64/x64/dumpbin.exe"))[-1]
    result = subprocess.check_output([dumpbin, "/nologo", "/exports", binary], text=True, errors="replace")
    names = re.findall(r"^\s+\d+\s+[\dA-F]+\s+[\dA-F]{8}\s+(\S+)", result, re.M)
    require({"DllMain", "vise_plugin_init", "vise_plugin_shutdown"}.issubset(names), "VISE exports missing")
    return sorted(names)


def verify_binary(plugin, reference, gallery):
    raw = plugin.read_bytes()
    pe = struct.unpack_from("<I", raw, 60)[0]
    require(raw[:2] == b"MZ" and raw[pe:pe + 6] == b"PE\0\0\x64\x86"
            and struct.unpack_from("<H", raw, pe + 22)[0] & 0x2000
            and struct.unpack_from("<H", raw, pe + 24)[0] == 0x20B, "expected a PE32+ x64 DLL")
    require(exports(plugin) == exports(reference), "export mismatch with official ASI")
    require(b"phonemod.pdb\0" not in raw, "path-dependent debug database reference in release ASI")
    with (gallery / "manifest.csv").open(encoding="utf-8-sig", newline="") as stream:
        images = {row["sha256"].lower() for row in csv.DictReader(stream)}
    images.add(digest(ROOT / "apps/larp/src/pandakea-icon.png"))
    for match in re.finditer(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", raw):
        start = match.start()
        end = raw.find(b"IEND\xaeB\x60\x82", start)
        if end > start:
            images.discard(sha(raw[start:end + 8]))
    require(not images, f"{len(images)} missing embedded images")
    print(f"Verified Windows x64, VISE exports, {len(list(gallery.glob('*.png')))} photos and icon")


def add(archive, name, data):
    # A fixed ZIP timestamp makes repackaging the same commit repeatable.
    info = ZipInfo(name)
    info.compress_type = ZIP_STORED if name.endswith((".png", ".zip")) else ZIP_DEFLATED
    archive.writestr(info, data)


def sources(commit, assets, destination):
    # ZIP records local time. Give the same commit the same timestamps on
    # the GitHub runner and on a workstation in another time zone.
    tracked = subprocess.check_output(["git", "archive", "--format=zip", commit], cwd=ROOT,
                                      env=dict(os.environ, TZ="UTC"))
    with ZipFile(io.BytesIO(tracked)) as tree, ZipFile(destination, "x") as source:
        for name in files(tree):
            source.writestr(tree.getinfo(name), tree.read(name))
        for name in files(assets):
            add(source, name, assets.read(name))
    with ZipFile(destination) as source:
        require(source.testzip() is None, "corrupt source archive")
        require({"Cargo.lock", "rust-toolchain.toml", "apps/larp/src/business.rs",
                 "build-assets/pandakea/manifest.csv"}.issubset(files(source)), "incomplete source archive")


def example(ini):
    manual = ini
    for key, value in [(b"auto_deposit", b"0"), (b"takings_wait_days", b"7")]:
        manual, count = re.subn(rb"(?m)^" + key + rb" = \d+", key + b" = " + value, manual)
        require(count == 1, f"missing or duplicate INI setting {key}")
    require(b"\nauto_deposit = 1\n" in ini.replace(b"\r\n", b"\n"), "unsafe INI default")
    return manual


def package(official, assets, plugin, metadata, work, destination):
    version = metadata["version"]
    source = work / "source.zip"
    sources(metadata["commit"], assets, source)
    ini = (ROOT / "apps/larp/pandamart.ini").read_bytes()
    contents = {
        "plugins/phonemod.asi": plugin,
        "plugins/pandamart.ini": ini,
        "examples/manual/pandamart.ini": example(ini),
        "source.zip": source,
        "INSTALLATION.md": ROOT / "custom/INSTALLATION.md",
        "TESTPLAN.md": ROOT / "custom/TESTPLAN.md",
        "CUSTOM-NOTICE.txt": ROOT / "custom/NOTICE.txt",
        "BUILD.json": (json.dumps(metadata, indent=2, sort_keys=True) + "\n").encode(),
    }
    for name in files(official):
        if name.startswith(("plugins/catalog/", "licenses/", "LICENSE-")) or name == "NOTICE.txt":
            contents[name] = official.read(name)
        elif name == "README.txt":
            contents["UPSTREAM-README.txt"] = official.read(name)
        elif name not in ("plugins/phonemod.asi", "plugins/pandamart.ini", "source.zip", "SHA256SUMS.txt"):
            raise ValueError(f"unrecognised release file {name}, review the new layout")
    require(any(name.startswith("plugins/catalog/") for name in contents), "no phone catalog")
    name = f"PandaMart-{version}.zip"
    with ZipFile(work / name, "x") as archive:
        checksums = []
        for entry, content in sorted(contents.items()):
            data = content.read_bytes() if isinstance(content, Path) else content
            add(archive, entry, data)
            checksums.append(f"{sha(data)}  {entry}\n")
        add(archive, "SHA256SUMS.txt", "".join(checksums).encode())
    with ZipFile(work / name) as archive:
        verify_manifest(archive)
        require(sha(archive.read("plugins/phonemod.asi")) == metadata["plugin_sha256"], "wrong ASI")
        require(files(archive) == sorted([*contents, "SHA256SUMS.txt"]), "unexpected ZIP contents")
    checksum = f"{digest(work / name)}  {name}\n"
    (work / f"{name}.sha256").write_text(checksum, encoding="ascii", newline="\n")
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        stage = Path(tmp) / version
        stage.mkdir()
        for filename in (name, f"{name}.sha256"):
            shutil.copyfile(work / filename, stage / filename)
        require(digest(stage / name) == checksum.split()[0], "copy failed")
        stage.rename(destination / version)
    print(checksum, end="")


def build(tag, revision, source, hashes, cache, out):
    require(re.fullmatch(r"v\d+(?:\.\d+)*", tag) and revision > 0, "invalid version")
    version = f"{tag}-custom.{revision}"
    require(not (out / version).exists(), f"existing package {out / version}, choose a new output directory")
    require(not git("status", "--porcelain"), "build a clean checkout")
    commit = git("rev-parse", "HEAD")
    require(re.fullmatch("[0-9a-f]{40}", source), "bad source commit")
    git("merge-base", "--is-ancestor", source, commit)
    toolchain = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    rustc = subprocess.check_output(["rustc", "-Vv"], cwd=ROOT, text=True)
    require(f"release: {toolchain}\n" in rustc and "host: x86_64-pc-windows-msvc" in rustc,
            "install the pinned Rust MSVC x64 toolchain")
    cache.mkdir(parents=True, exist_ok=True)
    for name, checksum in hashes.items():
        download(cache, tag, name, checksum)
    target = ROOT / "target"
    target.mkdir(exist_ok=True)
    with (tempfile.TemporaryDirectory(dir=target, prefix="package-") as tmp,
          ZipFile(cache / f"PandaMart-{tag}.zip") as official,
          ZipFile(cache / f"PandaMart-{tag}-build-assets.zip") as assets):
        work = Path(tmp)
        verify_release(official, source)
        gallery = extract_gallery(assets, work)
        print(f"Verified both upstream archives for {tag} at {source}", flush=True)
        passed, ignored = run_tests(gallery, target)
        env = build_environment(gallery, target / "custom", rustc)
        subprocess.run(["cargo", "build", "--locked", "--release", "-p", "phonemod"],
                       cwd=ROOT, env=env, check=True)
        plugin = target / "custom/release/phonemod.dll"
        reference = work / "official.asi"
        reference.write_bytes(official.read("plugins/phonemod.asi"))
        verify_binary(plugin, reference, gallery)
        require(commit == git("rev-parse", "HEAD") and not git("status", "--porcelain"),
                "working tree changed during the build")
        metadata = dict(version=version, commit=commit, upstream=tag, upstream_commit=source,
                        upstream_sha256=hashes, plugin_sha256=digest(plugin),
                        rust=toolchain, target="x86_64-pc-windows-msvc", tests_passed=passed,
                        tests_ignored=ignored, photos=len(list(gallery.glob("*.png"))), in_game="pending")
        package(official, assets, plugin, metadata, work, out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", default="v8")
    parser.add_argument("--revision", type=int, default=1)
    parser.add_argument("--cache", type=Path, default=ROOT / "target/upstream")
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--plan", type=Path, help="release metadata from the sync job")
    args = parser.parse_args()
    if args.plan:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        require(plan["commit"] == git("rev-parse", "HEAD"), "wrong build candidate")
        build(plan["tag"], plan["revision"], plan["source"], plan["hashes"], args.cache, args.out)
    else:
        require(re.fullmatch(r"v\d+(?:\.\d+)*", args.tag), "invalid tag")
        expected = V8_HASHES
        if args.tag != "v8":
            url = f"https://api.github.com/repos/{UPSTREAM}/releases/tags/{args.tag}"
            with urllib.request.urlopen(url, timeout=30) as response:
                release = json.load(response)
            require(release["tag_name"] == args.tag, "unexpected upstream release")
            expected = hashes_for(release)
        build(args.tag, args.revision, git("rev-parse", f"refs/tags/{args.tag}^{{commit}}"),
              expected, args.cache, args.out)
