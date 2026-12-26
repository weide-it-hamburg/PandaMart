"""Prepare an unpushed upstream merge, then publish only its tested Windows ZIP."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

from custom_build import UPSTREAM, digest, git, hashes_for, require, sha, verify_manifest

FORK = "weide-it-hamburg/PandaMart"
BRANCH = "custom"
REMOTE = f"https://github.com/{UPSTREAM}.git"


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True, encoding="utf-8").strip()


def output(key, value):
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        print(f"{key}={value}", file=out)
    print(f"{key}={value}")


def latest():
    release = json.loads(gh("api", f"repos/{UPSTREAM}/releases/latest"))
    hashes = hashes_for(release)
    tag = release["tag_name"]
    git("fetch", "--no-tags", REMOTE, f"refs/tags/{tag}")
    return tag, git("rev-parse", "FETCH_HEAD^{commit}"), hashes


def merge_source(source):
    base = git("merge-base", "HEAD", source)
    if base == source:
        return
    workflows = git("diff", "--name-only", base, source, "--", ".github/workflows")
    require(not workflows, f"review changed upstream workflows before syncing:\n{workflows}")
    try:
        git("-c", "user.name=github-actions[bot]", "-c",
            "user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "merge", "--no-ff", "--no-edit", "-m", f"Merge PandaMart upstream {source}", source)
    except subprocess.CalledProcessError:
        conflicts = git("diff", "--name-only", "--diff-filter=U")
        raise RuntimeError(f"Merge failed. Resolve locally on {BRANCH} and rerun:\n{conflicts}") from None


def prepare(folder, mode, revision):
    require(revision > 0, "use a positive custom revision")
    tag, source, hashes = latest()
    version = f"{tag}-custom.{revision}"
    existing = git("tag", "--list", f"{tag}-custom.*")
    if mode == "auto" and existing:
        git("merge-base", "--is-ancestor", source, "HEAD")
        print(f"Already integrated {tag}. Existing tags:\n{existing}")
        output("skip", "true")
        return
    if mode != "verify":
        require(version not in existing.splitlines(), f"tag {version} exists, choose another revision")
    prior = git("tag", "--list", "v*-custom.*", "--merged", "HEAD", "--sort=-version:refname")
    if prior:
        previous = prior.splitlines()[0].split("-custom.")[0]
        require(re.fullmatch(r"v\d+(?:\.\d+)*", previous), "unexpected previous custom tag")
        git("fetch", "--no-tags", REMOTE, f"refs/tags/{previous}")
        git("merge-base", "--is-ancestor", "FETCH_HEAD", source)
    base = git("rev-parse", "HEAD")
    merge_source(source)
    commit = git("rev-parse", "HEAD")
    plan = dict(tag=tag, source=source, hashes=hashes, base=base, commit=commit, revision=revision)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    if commit != base:
        git("branch", "release-candidate", commit)
        git("bundle", "create", str(folder / "merge.bundle"), "refs/heads/release-candidate", f"^{base}")
    output("version", version)
    output("skip", "false")


def restore_candidate(folder):
    plan = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
    require(plan["base"] == git("rev-parse", "HEAD"), "base changed, rerun the workflow")
    if plan["commit"] != plan["base"]:
        bundle = str(folder / "merge.bundle")
        git("bundle", "verify", bundle)
        git("fetch", "--no-tags", bundle, "refs/heads/release-candidate")
        require(git("rev-parse", "FETCH_HEAD") == plan["commit"], "merge commit mismatch")
    git("merge-base", "--is-ancestor", plan["base"], plan["commit"])
    git("merge-base", "--is-ancestor", plan["source"], plan["commit"])
    return plan


def publish(folder, mode):
    plan = restore_candidate(folder)
    tag, source, hashes = latest()
    require((tag, source, hashes) == (plan["tag"], plan["source"], plan["hashes"]),
            "upstream changed while building, rerun")
    version = f"{tag}-custom.{plan['revision']}"
    commit = plan["commit"]
    branch = f"refs/heads/{BRANCH}"
    require(git("ls-remote", "origin", branch).split()[0] == plan["base"], "fork moved, rerun")
    archive = folder / f"PandaMart-{version}.zip"
    checksums = archive.with_suffix(".zip.sha256")
    require(checksums.read_text().strip() == f"{digest(archive)}  {archive.name}", "wrong artifact digest")
    with ZipFile(archive) as package:
        verify_manifest(package)
        meta = json.loads(package.read("BUILD.json"))
        require(meta["commit"] == commit and meta["version"] == version
                and meta["upstream_commit"] == source and meta["upstream_sha256"] == hashes
                and meta["tests_passed"] > 0, "wrong or untested artifact")
        require(meta["plugin_sha256"] == sha(package.read("plugins/phonemod.asi"))
                and {"source.zip", "plugins/pandamart.ini", "examples/manual/pandamart.ini",
                     "LICENSE-GPL-3.0.txt", "NOTICE.txt"}.issubset(package.namelist()),
                "release package incomplete")
    git("push", "--atomic", "origin", f"{commit}:{branch}", f"{commit}:refs/tags/{version}")
    notes = (f"Based on [Leering/PandaMart {tag}](https://github.com/{UPSTREAM}/releases/tag/{tag})"
             f" at {source}. Custom source {commit}.\n\n"
             f"{meta['tests_passed']} Windows tests passed, {meta['tests_ignored']} ignored. "
             "In-game verification pending.\n\n"
             "Back up your saves and settings first. See INSTALLATION.md inside the full ZIP. "
             "Use the manual example for on-site collection with seven days of storage. "
             "PandaMart dividends remain automatic. Includes corresponding source and build assets.")
    gh("release", "create", version, "--repo", FORK, "--draft", "--verify-tag",
       "--title", f"PandaMart Custom Edition {version}", "--notes", notes, str(archive), str(checksums))
    assets = json.loads(gh("release", "view", version, "--repo", FORK, "--json", "assets"))["assets"]
    uploaded = {a["name"]: a["digest"] for a in assets}
    require(uploaded == {a.name: f"sha256:{digest(a)}" for a in (archive, checksums)},
            "GitHub upload verification failed, inspect draft")
    if mode in ("auto", "publish"):
        gh("release", "edit", version, "--repo", FORK, "--draft=false")
    print(gh("release", "view", version, "--repo", FORK, "--json", "url", "--jq", ".url"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("prepare", "checkout", "publish"))
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--mode", choices=("auto", "verify", "draft", "publish"), default="verify")
    parser.add_argument("--revision", type=int, default=1)
    args = parser.parse_args()
    require(os.environ.get("GITHUB_REPOSITORY") == FORK and os.environ.get("GITHUB_REF") == f"refs/heads/{BRANCH}"
            and os.environ.get("GITHUB_SHA") == git("rev-parse", "HEAD"), "unexpected repository, branch or base")
    if args.step == "prepare":
        prepare(args.folder, args.mode, args.revision)
    elif args.step == "checkout":
        candidate = restore_candidate(args.folder)
        git("switch", "--detach", candidate["commit"])
    else:
        require(args.mode != "verify", "verification runs cannot publish")
        publish(args.folder, args.mode)
