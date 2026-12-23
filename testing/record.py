#!/usr/bin/env python3
"""Records what the tests know about GitHub: every public repo the store uses, its releases, and the documents and pictures the
manifests name. Run it when the real repos have changed in a way the tests should know about. Needs the GitHub CLI.

    testing/record.py [--clones DIR]    read files from local clones in DIR/<name> instead of raw.githubusercontent.com
"""

from __future__ import annotations

import io
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
from PIL import Image  # noqa: E402

from mote.manifest import load_apps  # noqa: E402

OUT = ROOT / "testing/recorded"
NOTES = 25  # Releases per repo that keep their full notes. Older ones keep the first lines.
OWNER = "TheRoben-Dev"
# Not used by a manifest, but part of the profile.
OTHERS = ["Shim"]


def api(path: str) -> object:
    done = subprocess.run(["gh", "api", path], capture_output=True, text=True, check=False)
    return json.loads(done.stdout) if done.returncode == 0 else None


def releases(repo: str) -> list[dict]:
    out: list[dict] = []
    for page in range(1, 20):
        found = api(f"repos/{repo}/releases?per_page=100&page={page}")
        if not isinstance(found, list):
            raise SystemExit(f"{repo}: no answer")
        out += found
        if len(found) < 100:
            break
    keep = ("id", "tag_name", "name", "prerelease", "draft", "published_at", "created_at", "html_url", "body")
    asset = ("id", "name", "size", "state", "digest", "browser_download_url", "url")
    return [
        {**{k: r[k] for k in keep}, "body": (r["body"] or "")[:None if n < NOTES else 200],
         "assets": [{k: a.get(k) for k in asset} for a in r["assets"]]}
        for n, r in enumerate(out)
    ]


def picture(raw: bytes, path: str) -> bytes:
    """Smaller than the original, but the same picture and format."""
    image = Image.open(io.BytesIO(raw))
    image.thumbnail((256, 256) if "icon" in path.lower() or "cnema-1024" in path else (1280, 1280))
    out = io.BytesIO()
    if path.endswith(".jpg"):
        image.convert("RGB").save(out, "JPEG", quality=80)
    else:
        (image if "icon" in path.lower() or "cnema-1024" in path else image.convert("RGB").quantize(128)).save(out, "PNG")
    return out.getvalue()


def main() -> None:
    clones = Path(sys.argv[2]) if sys.argv[1:2] == ["--clones"] else None
    apps, _ = load_apps(ROOT / "catalogue")
    repos = []
    for name in sorted({r for a in apps for r in a.repos} | {f"{OWNER}/{o}" for o in OTHERS}):
        repo = api(f"repos/{name}")
        if not isinstance(repo, dict) or repo["private"]:
            print("skipped", name)
            continue
        repos.append({k: repo[k] for k in ("full_name", "default_branch", "description", "archived", "fork", "pushed_at", "private", "html_url")})
        target = OUT / "releases" / f"{name.split('/')[1].lower()}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in releases(name)) + "\n]\n")
        print(target.name, target.stat().st_size // 1000, "KB")
    (OUT / "repos.json").write_text(json.dumps(repos, indent=1) + "\n")
    branches = {r["full_name"].lower(): r["default_branch"] for r in repos}
    for app in apps:
        for path in [*app.docs, *([app.icon] if app.icon else []), *(s for s, _ in app.screenshots)]:
            name = app.repo.split("/")[1].lower()
            if clones:
                raw = (clones / name / path).read_bytes()
            else:
                raw = urllib.request.urlopen(f"https://raw.githubusercontent.com/{app.repo}/{branches[app.repo.lower()]}/{path}").read()
            target = OUT / "files" / name / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw if path.endswith(".md") else picture(raw, path))


if __name__ == "__main__":
    main()
