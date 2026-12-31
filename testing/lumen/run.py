#!/usr/bin/env python3
"""End-to-end test of install, updates, rollback, power loss, service checks and the library folder, on a disposable Ubuntu with systemd.

Needs Docker, and libzim to make a small library. Builds the real image and a few altered ones, and serves them from a local registry
and a stand-in for GitHub.

    python testing/lumen/run.py [--keep]

MOTE_KIWIX_IMAGE uses another kiwix-serve image than the one in compose.yaml. Every sign-in is at the real login server.
"""

from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "testing"))
BRIDGE = "172.17.0.1"
REGISTRY, API = f"{BRIDGE}:5000", f"http://{BRIDGE}:5081"
BOX = "mote-lumen"
HOME = "/home/roben"
work = Path(tempfile.mkdtemp(prefix="mote-e2e-"))
releases: dict[str, Path] = {}
published: list[str] = []
zims: dict[str, bytes] = {}


def sh(*args: str, check: bool = True, **more: Any) -> str:
    done = subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False, **more)
    if check and done.returncode:
        raise SystemExit(f"FAILED ({done.returncode}): {' '.join(args)[:200]}\n{done.stdout[-3000:]}")
    return str(done.stdout)


def box(*args: str, check: bool = True, env: dict[str, str] | None = None) -> str:
    flags = [x for k, v in (env or {}).items() for x in ("-e", f"{k}={v}")]
    return sh("docker", "exec", *flags, BOX, *args, check=check)


def bash(script: str, check: bool = True) -> str:
    return box("bash", "-c", script, check=check)


class GitHub(http.server.BaseHTTPRequestHandler):
    """Mote's own releases, and a source for library files. Every other question is answered with 404."""

    def do_GET(self) -> None:
        parts = self.path.split("?")[0].strip("/").split("/")
        body: bytes | None = None
        if parts[0] == "asset":
            body = (releases[parts[1]] / parts[2]).read_bytes()
        elif parts[0] == "zim":
            name = parts[1] if len(parts) > 1 else ""
            if name.endswith(".sha256"):
                body = f"{hashlib.sha256(zims[name.removesuffix('.sha256')]).hexdigest()}  {name}".encode()
            else:
                body = zims.get(name) if name else "".join(f'<a href="{n}">{n}</a>' for n in zims).encode()
        elif parts[-1] == "releases" and parts[-2] == "mote":
            body = json.dumps([self.release(v) for v in published]).encode()
        elif "releases" in parts and "mote" in parts:
            body = json.dumps(self.release(published[0])).encode()
        if body is None:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(body)

    do_HEAD = do_GET

    def release(self, version: str) -> dict[str, Any]:
        assets = [{"name": n, "url": f"{API}/asset/{version}/{n}"} for n in ("release.json", "mote-host.tar.gz")]
        return {"tag_name": f"v{version}", "body": "", "draft": False, "prerelease": False, "assets": assets}

    def log_message(self, *_: object) -> None:
        pass


def make(version: str, patch: str = "", deploy: Callable[[Path], None] | None = None) -> None:
    """Builds a release, optionally with an altered image or altered host files."""
    local = f"127.0.0.1:5000/mote:{version}"
    sh("docker", "build", "-q", "-t", local, "-", input=f"FROM mote-e2e-base\nUSER 0\n{patch}\nENV MOTE_VERSION={version}\nUSER 10001\n")
    sh("docker", "push", "-q", local)
    digest = sh("docker", "inspect", "--format", "{{index .RepoDigests 0}}", local).strip().split("@")[1]
    source = work / f"deploy-{version}"
    sh("cp", "-r", str(REPO / "deploy"), str(source))
    if deploy:
        deploy(source)
    out = work / version
    sh(str(source / "make-release.sh"), version, f"{REGISTRY}/mote@{digest}", str(out))
    releases[version] = out


def api(method: str, path: str, body: Any = None) -> tuple[int, dict[str, Any]]:
    args = ["curl", "-s", "-m", "10", "-X", method, "-H", "X-Mote: 1", "-w", "\n%{http_code}", f"http://127.0.0.1:8430{path}"]
    if body is not None:
        args += ["-H", "Content-Type: application/json", "-d", json.dumps(body)]
    text, _, code = box(*args, check=False).rpartition("\n")
    return int(code or 0), json.loads(text) if text.startswith("{") else {}


def version() -> str:
    return str(api("GET", "/health")[1].get("version", "down"))


def wait(what: str, test: Callable[[], Any], seconds: int = 90) -> None:
    end = time.time() + seconds
    while time.time() < end:
        if test():
            return
        time.sleep(0.5)
    raise SystemExit(f"TIMEOUT waiting for {what}\n{bash('journalctl -u mote -n 60 --no-pager; docker ps -a; docker logs --tail 20 mote-librarian-1', False)}")


def ctl(*args: str, **more: Any) -> str:
    return box("motectl", *args, **more)


def status() -> dict[str, Any]:
    found: dict[str, Any] = json.loads(ctl("status"))
    return found


def tick() -> None:
    box("systemctl", "start", "mote.service")


def power_loss() -> None:
    sh("docker", "kill", BOX)
    sh("docker", "start", BOX)
    wait("Docker after boot", lambda: "Server Version" in box("docker", "info", check=False))


# What must survive everything: a dismissed suggestion in the database, a file in the mirror and the library.
kept: list[str] = []
LARGE = f"find {HOME}/mote/mirror -type f -exec sha256sum {{}} + | sort"


def remember(key: str) -> int:
    code, _ = api("POST", "/api/suggestions/dismiss", {"key": key})
    if code == 200:
        kept.append(key)
    return code


def intact() -> None:
    script = "import sqlite3; print(*[r[0] for r in sqlite3.connect('/var/lib/mote/db/mote.sqlite3').execute('SELECT key FROM dismissed')])"
    found = box("python3", "-c", script).split()
    assert sorted(found) == sorted(kept), f"the database differs: {found} != {kept}"
    assert bash(LARGE) == mirror, "the mirror was changed"


mirror = ""


def reads(edition: str | None = None) -> bool:
    """The library answers, with the right edition."""
    code, found = api("GET", "/api/suggest?q=wat")
    if code != 200 or not found.get("titles"):
        return False
    return edition is None or api("GET", "/health")[1]["library"][0]["edition"] == edition


def ok(message: str) -> None:
    print(f"ok  {time.time() - started:5.0f}s  {message}", flush=True)


def build_images() -> None:
    proxy = ["--build-arg", "HTTPS_PROXY"] if os.environ.get("HTTPS_PROXY") else []
    ca = os.environ.get("SSL_CERT_FILE")
    secret = ["--secret", f"id=ca,src={ca}"] if proxy and ca else []
    recipe = (REPO / "Dockerfile").read_text()
    if secret:  # The same image, with downloads that trust the certificate of the proxy here.
        mount = "RUN --mount=type=secret,id=ca,target=/run/ca.crt"
        recipe = recipe.replace("RUN npm ci", f"{mount} NODE_EXTRA_CA_CERTS=/run/ca.crt npm ci").replace("RUN pip", f"{mount} PIP_CERT=/run/ca.crt pip")
    (work / "Dockerfile").write_text(recipe)
    builds = [
        subprocess.Popen(["docker", "build", "-q", "--network", "host", *proxy, *secret, "-f", str(file), "-t", tag, str(path)], stdout=subprocess.DEVNULL)
        for tag, file, path in ((BOX, REPO / "testing/lumen/Dockerfile", REPO / "testing/lumen"), ("mote-e2e-base", work / "Dockerfile", REPO))
    ]
    if any([b.wait() for b in builds]):
        raise SystemExit("FAILED: docker build")
    if not sh("docker", "ps", "-q", "--filter", "publish=5000").strip():
        sh("docker", "run", "-d", "--rm", "--name", "mote-registry", "-p", "5000:5000", "registry:3")
    kiwix = os.environ.get("MOTE_KIWIX_IMAGE") or re.search(r"MOTE_KIWIX_IMAGE:-([^}]+)", (REPO / "deploy/compose.yaml").read_text())[1]  # type: ignore[index]
    if not os.environ.get("MOTE_KIWIX_IMAGE"):
        sh("docker", "pull", "-q", kiwix)
    login = re.search(r"MOTE_LOGIN_IMAGE:-([^}]+)", (REPO / "deploy/login.yaml").read_text())[1]  # type: ignore[index]
    sh("docker", "pull", "-q", login)
    for image, name in ((kiwix, "kiwix"), (login, "login")):
        sh("docker", "tag", image, f"127.0.0.1:5000/{name}:test")
        sh("docker", "push", "-q", f"127.0.0.1:5000/{name}:test")


def library_files() -> None:
    from library import make as make_zim

    for edition in ("2026-05", "2026-06"):
        path = make_zim(work / f"small_{edition}.zim")
        zims[path.name] = path.read_bytes()


def new_host_files(path: Path) -> None:
    tool = path / "motectl"
    tool.write_text(tool.read_text().replace('"""Mote\'s host tool', '"""NEW UPDATER. Mote\'s host tool', 1))
    compose = path / "compose.yaml"
    compose.write_text(compose.read_text().replace("    command: [serve]\n", "    command: [serve]\n    labels: { compose-change: applied }\n"))
    timer = path / "systemd/mote.timer"
    timer.write_text(timer.read_text().replace("OnBootSec=30s", "OnBootSec=20s"))
    (path / "systemd/mote-extra.timer").write_text(
        "[Unit]\nDescription=x\n[Timer]\nOnCalendar=yearly\nUnit=mote.service\n[Install]\nWantedBy=timers.target\n")


def broken_tool(path: Path) -> None:
    (path / "motectl").write_text("#!/usr/bin/env python3\nraise SystemExit('broken updater')\n")


SERVICES = """
[up]
name = Up
open = http://up.test
icon = http://127.0.0.1:9001/icon.svg
check = http://127.0.0.1:9001/
[login]
name = Needs a login
open = http://login.test
check = http://127.0.0.1:9001/login
[down]
name = Down
open = http://down.test
check = http://127.0.0.1:9002/
[broken]
name = Broken
open = http://broken.test
check = http://127.0.0.1:9001/broken
[unreachable]
name = Unreachable
open = http://unreachable.test
check = http://192.0.2.1/
[nameless]
name = Nameless
open = http://nameless.test
check = http://no-such-host.invalid/
[unchecked]
name = Unchecked
open = http://unchecked.test
"""
FAKE_SERVICE = """
import http.server, json, threading
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/icon.svg":
            self.send_response(200); self.end_headers(); self.wfile.write(b"<svg xmlns='http://www.w3.org/2000/svg'/>"); return
        if self.path == "/config/apps/http/servers":
            proxy = [{"handler": "reverse_proxy", "upstreams": [{"dial": "localhost:9003"}]}]
            self.send_response(200); self.end_headers()
            self.wfile.write(json.dumps({"s": {"routes": [{"match": [{"host": ["found.test"]}], "handle": proxy}]}}).encode()); return
        code = {"/login": 401, "/broken": 503}.get(self.path, 302)
        self.send_response(code); self.send_header("Location", "http://127.0.0.1:9002/"); self.end_headers()
threading.Thread(target=http.server.HTTPServer(("127.0.0.1", 9003), H).serve_forever).start()
http.server.HTTPServer(("127.0.0.1", 9001), H).serve_forever()
"""


def installing() -> None:
    global mirror
    published[:] = ["0.1.0"]
    install = ["/root/install.sh", "--api", API, "--user", "roben", "--library", "off"]
    bash("python3 -m http.server 8430 --bind 127.0.0.1 >/dev/null 2>&1 & echo $! > /tmp/pid; sleep 1")
    out = box(*install, "--yes", check=False)
    assert "already in use" in out, out
    bash("kill $(cat /tmp/pid)")
    out = box(*install, check=False)
    assert "no terminal to ask on" in out and "App files    /home/roben/mote/mirror" in out, out
    assert not bash("ls /etc/mote /opt/mote /var/lib/mote 2>/dev/null", False).strip()
    ok("the installer refuses a port that is taken, shows every folder, and changes nothing without a yes")

    bash("mkdir -p /etc/mote/libraries /etc/mote/private; echo sekret > /etc/mote/private/github-token")
    (work / "wikipedia-en.yaml").write_text(re.sub(
        r"(?m)^(source|file):.*$", lambda m: f"source: {API}/zim/" if m[1] == "source" else 'file: "small_{edition}.zim"',
        next((REPO / "catalogue/libraries").glob("wikipedia-en.yaml")).read_text()))
    sh("docker", "cp", str(work / "wikipedia-en.yaml"), f"{BOX}:/etc/mote/libraries/wikipedia-en.yaml")
    box(*install, "--yes")
    assert version() == "0.1.0"
    extra = {"GITHUB_API": API, "GITHUB_RAW": API, "KEEP_FREE_GB": 1, "CADDY": "http://127.0.0.1:9001",
             "KIWIX_IMAGE": f"{REGISTRY}/kiwix:test", "LOGIN_IMAGE": f"{REGISTRY}/login:test"}
    bash("cat >> /etc/mote/mote.env <<'E'\n" + "".join(f"MOTE_{k}={v}\n" for k, v in extra.items()) + "E")
    ctl("apply")
    listening = box("ss", "-Hltn")
    assert "127.0.0.1:8430" in listening and listening.count(":8430") == 1, listening
    box("/root/install.sh", "--api", API)
    assert version() == "0.1.0"
    ok("a clean install only listens on 127.0.0.1, and running the installer again changes nothing")

    owner = bash(f"stat -c '%U %a' {HOME} {HOME}/mote {HOME}/mote/mirror")
    assert owner.split("\n")[:3] == ["roben 750", "roben 755", "roben 755"], owner
    inside = "cat /etc/mote/private/github-token; id -u; touch /etc/mote/x /app/x; ls /var/run/docker.sock"
    seen = box("docker", "exec", "mote-app-1", "sh", "-c", inside, check=False)
    uid = box("id", "-u", "roben").strip()
    assert "sekret" not in seen and uid in seen.split() and seen.count("Read-only file system") == 2 and "docker.sock': No such file" in seen, seen
    assert "sekret" in box("docker", "exec", "mote-worker-1", "cat", "/etc/mote/private/github-token")
    ok("the home folder keeps its permissions, containers run as its owner, and only the worker sees the token")

    bash(f"mkdir -p {HOME}/mote/mirror/x/1.0.0; head -c 3000000 /dev/urandom > {HOME}/mote/mirror/x/1.0.0/app.bin; chown -R roben: {HOME}/mote")
    mirror = bash(LARGE)
    assert remember("before") == 200
    bash("echo off > /var/lib/mote/control/auto-update")
    wait("the first run", lambda: "inactive" in box("systemctl", "is-active", "mote.service", check=False))


def services() -> None:
    (work / "services.ini").write_text(SERVICES)
    (work / "service.py").write_text(FAKE_SERVICE)
    sh("docker", "cp", str(work / "service.py"), f"{BOX}:/root/service.py")
    bash("nohup python3 /root/service.py >/dev/null 2>&1 &")
    wait("the stand-in service", lambda: "9001" in box("ss", "-Hltn"))
    # Only now, because the timer may check at any moment.
    sh("docker", "cp", str(work / "services.ini"), f"{BOX}:/etc/mote/services.ini")
    box("systemctl", "start", "mote-probe.service")
    found = {s["id"]: s for s in api("GET", "/api/services")[1]["services"]}
    states = {k: s["state"] for k, s in found.items()}
    assert states == {
        "up": "up", "login": "up", "down": "down", "broken": "down", "unreachable": "down", "nameless": "unknown", "unchecked": "unknown",
        "found.test": "up",
    }, found
    assert found["down"]["why"] == "Connection refused" and "503" in found["broken"]["why"], found
    assert not any("127.0.0.1" in json.dumps(s) for s in found.values()), "the page shows a health-check address"
    icon = found["up"]["icon"]
    assert icon and "<svg" in bash(f"curl -sf http://127.0.0.1:8430{icon}"), found["up"]
    assert found["down"]["icon"] is None, found["down"]
    seen = json.loads(box("cat", "/var/lib/mote/status/services.json"))
    assert "missing" in seen["down"], f"the check couldn't ask Docker: {seen}"
    since = found["down"]["since"]
    time.sleep(1.1)
    box("systemctl", "start", "mote-probe.service")
    assert {s["id"]: s for s in api("GET", "/api/services")[1]["services"]}["down"]["since"] == since
    ok("service checks: up, login page, refused, error 503, unreachable, unknown name and no check, a website's icon, and one that Caddy serves")


def library() -> None:
    bash("truncate -s 64M /root/fat.img; mkfs.vfat /root/fat.img >/dev/null; mkdir -p /mnt/fat; mount -o loop /root/fat.img /mnt/fat", False)
    if "/mnt/fat" in bash("mount"):
        out = ctl("library", "on", "/mnt/fat/library", check=False)
        assert "FAT32" in out, out
    else:
        print("      (FAT32 is not supported by this kernel, so the FAT32 check is skipped)")
    out = ctl("library", "on", "/tmp/library", check=False)
    assert "tmpfs" in out and "off" == status()["library"], out
    first, second, third = f"{HOME}/mote/library", f"{HOME}/other/wiki", "/mnt/disk/wiki"
    held = zims.pop("small_2026-06.zim")
    out = ctl("library", "on", first)
    assert "nothing is downloaded yet" in out, out

    def offered() -> Any:
        return api("GET", "/api/settings")[1].get("libraries", [{}])[0].get("offer")
    wait("the offer", offered)
    time.sleep(2)
    assert not bash(f"ls {first}/*.zim 2>/dev/null", False) and offered()["size"] == len(zims["small_2026-05.zim"])
    assert api("POST", "/api/library/wikipedia-en/download")[0] == 202
    wait("the first download", lambda: reads("2026-05"), 60)
    assert "8080" not in box("ss", "-Hltn") and "mote_library" in box("docker", "inspect", "mote-kiwix-1")
    assert "Network unreachable" in box("docker", "exec", "mote-kiwix-1", "sh", "-c", f"wget -T 3 -O- {API}/ 2>&1 || echo Network unreachable", check=False)
    ok("the library: FAT32 and memory disks refused, the size is shown first, one download, no port and no way out")

    assert "The same search again" in ctl("library", "speed")
    out = ctl("library", "move", second)
    assert reads("2026-05") and status()["library"] == second, out
    assert not bash(f"ls -A {first} 2>/dev/null", False).strip() and bash(f"stat -c %U {second}/small_2026-05.zim").strip() == "roben"
    assert not bash(f"find {second} -perm /022").strip()
    ok("the library moves inside one disk")

    bash("mkdir -p /mnt/disk/mine; touch /mnt/disk/mine/photo.jpg")
    for bad, why in (("/mnt/disk/mine", "isn't an empty folder"), (f"{second}/deeper", "inside the other"), ("relative", "full path"), (second, "already")):
        out = ctl("library", "move", bad, check=False)
        assert why in out and reads(), (bad, out)
    ctl("library", "move", third, check=False, env={"MOTE_TEST_CRASH": "copied"})
    power_loss()
    tick()
    wait("the library after a crash", lambda: reads("2026-05"))
    assert status()["library"] == second and not bash(f"ls -A {third} 2>/dev/null", False).strip()
    ctl("library", "move", third, check=False, env={"MOTE_TEST_CRASH": "switched"})
    power_loss()
    tick()
    wait("the library in its new place", lambda: reads("2026-05"))
    assert status()["library"] == third and not bash(f"ls -A {second} 2>/dev/null", False).strip()
    assert api("GET", "/api/settings")[1]["library"]["folder"] == third
    assert "photo.jpg" in bash("ls /mnt/disk/mine")
    ok("it moves to another disk, refuses folders with other files, and survives a power cut before and after the switch")

    bash(f"mv {third} /mnt/disk/away; mkdir {third}; docker restart mote-librarian-1 mote-kiwix-1", False)
    wait("the missing disk to be noticed", lambda: api("GET", "/api/settings")[1].get("library", {}).get("available") is False, 200)
    assert version() == "0.1.0" and not bash(f"ls -A {third}").strip(), "something was written to an unmounted disk"
    bash(f"rmdir {third}; mv /mnt/disk/away {third}; docker restart mote-librarian-1 mote-kiwix-1", False)
    tick()
    wait("the library when the disk is back", lambda: reads("2026-05"))
    ok("a missing disk turns only the library off, nothing is written there, and it comes back by itself")
    zims["small_2026-06.zim"] = held


def updating() -> None:
    published[:] = ["0.1.1", "0.1.0"]
    assert api("POST", "/api/store/update")[0] == 202
    wait("update from the button", lambda: version() == "0.1.1")
    wait("the end of it", lambda: status().get("history", [{}])[0].get("result") == "updated")
    wait("the end of that run", lambda: "inactive" in box("systemctl", "is-active", "mote.service", check=False))
    assert "NEW UPDATER" in bash("head -3 /opt/mote/current/motectl")
    assert "compose-change" in box("docker", "inspect", "mote-app-1")
    assert "OnBootSec=20s" in box("cat", "/etc/systemd/system/mote.timer")
    assert box("systemctl", "is-enabled", "mote-extra.timer").strip() == "enabled"
    intact()
    wait("the library", reads)
    ok("Update on the Settings page: new image, Compose file, updater and systemd units, everything kept")

    bash("echo on > /var/lib/mote/control/auto-update; printf 'MOTE_CHECK_HOURS=0\\nMOTE_HEALTH_TIMEOUT=12\\n' >> /etc/mote/mote.env")
    for bad, what in (("0.1.2", "that never becomes healthy"), ("0.1.3", "that deleted things from the database"), ("0.1.4", "with a broken updater"),
                      ("0.1.5", "whose worker crashes")):
        published.insert(0, bad)
        tick()
        now = status()
        assert version() == "0.1.1" and now["history"][0]["result"] == "rolled back" and bad in now["broken"], now
        assert "NEW UPDATER" in bash("head -3 /opt/mote/current/motectl")
        intact()
        ok(f"a release {what} is rolled back")
    before = bash("journalctl -u mote --no-pager | grep -c 'updating 0.1.1 to 0.1.5'").strip()
    tick()
    assert before == bash("journalctl -u mote --no-pager | grep -c 'updating 0.1.1 to 0.1.5'").strip() == "1"
    assert api("GET", "/health")[1]["status"] == "degraded" and api("GET", "/api/settings")[1]["store"]["lastError"]
    wait("the library", reads)
    ok("a failed release is reported and not tried again by itself")


def power_cuts() -> None:
    bash("echo off > /var/lib/mote/control/auto-update; sed -i 's/HEALTH_TIMEOUT=12/HEALTH_TIMEOUT=60/' /etc/mote/mote.env")
    current = "0.1.1"
    published.insert(0, "0.2.0")
    for point in ("downloaded", "backed-up", "migrated", "activated", "healthy", "committed"):
        ctl("update", check=False, env={"MOTE_TEST_CRASH": point})
        power_loss()
        tick()
        if point == "committed":
            current = "0.2.0"
        wait(f"{current} after a crash at {point}", lambda: version() == current, 30)  # noqa: B023
        intact()
        assert remember(f"after-{point}") == 200
        ok(f"power loss after '{point}': runs {current}, everything kept")
        # Forget the interruption, so each step is tested on its own.
        bash("rm -f /var/lib/mote/updater/journal.json;"
             " python3 -c \"import json; p='/var/lib/mote/updater/state.json'; s=json.load(open(p)); s['broken']=[]; json.dump(s, open(p,'w'))\"")
    sh("docker", "restart", BOX)
    wait("everything after a normal reboot, without help", lambda: version() == "0.2.0" and reads(), 120)
    intact()
    ok("a reboot brings back Mote, its worker and the library by itself")


def signing_in() -> None:
    def setup(*names: str, password: str = "a long password") -> str:
        return bash(f"echo '{password}' | motectl login setup {' '.join(names)} --user roben", False)

    places = "ls -d /etc/mote-login /var/lib/mote-login 2>/dev/null"
    assert "same domain" in setup("login.example.com", "mote.example.org")
    assert "12 characters" in setup("login.example.com", "mote.example.com", password="short")
    assert not bash(places, False).strip()
    out = setup("login.example.com", "mote.example.com")
    subnet = box("docker", "network", "inspect", "mote_default", "--format", "{{(index .IPAM.Config 0).Subnet}}").strip()
    assert "sudo motectl login on" in out and subnet in out, out
    assert "already" in setup("login.example.com", "mote.example.com") and len(bash(places).split()) == 2
    listening = box("ss", "-Hltn")
    assert "127.0.0.1:9091" in listening and listening.count(":9091") == 1, listening
    modes = bash("stat -c '%U %G %a' /etc/mote-login /etc/mote-login/users.yml /etc/mote-login/configuration.yml /var/lib/mote-login")
    assert modes.splitlines() == ["root roben 750", "root roben 640", "root roben 640", "roben roben 700"], modes
    assert api("GET", "/api/settings")[0] == 200
    out = ctl("login", "on", check=False)
    assert "nothing was changed" in out and "MOTE_LOGIN=https" not in bash("cat /etc/mote/mote.env"), out
    ok("a login server is set up next to Mote, which doesn't use it before it can reach it")

    bash("mkdir -p /root/tls")
    for name in ("cert.pem", "key.pem"):
        sh("docker", "cp", str(work / name), f"{BOX}:/root/tls/{name}")
    sh("docker", "cp", str(REPO / "testing/lumen/browser.py"), f"{BOX}:/root/tls/browser.py")
    bash("chmod 644 /root/tls/*; . /opt/mote/current/image.env; docker create --name web --user 0 --network mote_default --network-alias login.example.com"
         " --network-alias mote.example.com -v /root/tls:/tls --entrypoint python $MOTE_IMAGE /tls/browser.py serve;"
         " docker network connect mote-login_default web; docker start web")
    ctl("login", "on")
    assert api("GET", "/api/settings") == (401, {"error": "sign_in"}) and api("POST", "/api/sync")[0] == 401
    assert api("GET", "/api/catalogue")[0] == 200
    out = box("docker", "exec", "web", "python", "/tls/browser.py", "sign-in", "a long password")
    assert "signed in as Roben" in out and "signed out: 401" in out, out
    bash("echo 'another password' | motectl login password roben")
    assert "401" in box("docker", "exec", "web", "python", "/tls/browser.py", "sign-in", "a long password", check=False)
    assert "signed in as Roben" in box("docker", "exec", "web", "python", "/tls/browser.py", "sign-in", "another password")
    saved = ctl("backup").strip().splitlines()[-1]
    assert not bash(f"grep -rl 'PRIVATE KEY' {saved}", False).strip()
    ctl("login", "off")
    assert api("GET", "/api/settings")[0] == 200
    box("docker", "rm", "-f", "web")
    ok("guests keep everything but Settings, the admin signs in and out at the real login server, and it can be turned off again")


def the_rest() -> None:
    saved = ctl("backup").strip().splitlines()[-1]
    assert "github-token" not in bash(f"find {saved}")
    now = list(kept)
    assert remember("later") == 200
    ctl("restore", saved)
    kept[:] = now
    intact()
    ok("a backup leaves the token out, and restores")

    box("docker", "network", "create", "caddy")
    bash("sed -i 's/^MOTE_PROXY_NETWORK=.*/MOTE_PROXY_NETWORK=caddy/' /etc/mote/mote.env")
    ctl("apply")
    image = bash(". /opt/mote/current/image.env; echo $MOTE_IMAGE").strip()
    asked = box("docker", "run", "--rm", "--network", "caddy", "--entrypoint", "python", image, "-c",
                "import urllib.request as u; print(u.urlopen('http://mote:8430/health').read().decode())")
    assert '"version":"0.2.0"' in asked.replace(" ", ""), asked
    ok("a proxy in a container reaches Mote on its own Docker network")

    sh("docker", "network", "disconnect", "bridge", BOX)
    assert "check failed" in ctl("check") and version() == "0.2.0"
    sh("docker", "network", "connect", "bridge", BOX)
    ids = {i for i in bash("docker image ls --no-trunc --format '{{.Repository}} {{.ID}}' | grep '/mote ' | sort -u").splitlines()}
    assert len(ids) <= 2, f"old images were left behind: {ids}"
    failed = [u for u in box("systemctl", "--failed", "--no-legend", "--plain").splitlines() if "mote" in u]
    assert not failed, failed
    ctl("library", "off")
    assert api("GET", "/api/settings")[1]["libraries"][0]["state"] == "off" and "small_" in bash("ls /mnt/disk/wiki")
    ok("without a network it keeps running, old images are gone, and turning the library off keeps its files")


def main() -> None:
    bad_health = "RUN sed -i 's/await asyncio.to_thread(read)$/&; code = 503/' /app/server/mote/app.py && grep -q 'code = 503' /app/server/mote/app.py"
    migration = "RUN sed -i 's/^SCHEMA = /MIGRATIONS.append(\"DELETE FROM dismissed\")\\nSCHEMA = /' /app/server/mote/db.py"
    bad_worker = "RUN echo 'def sync_forever(*_): raise SystemExit(1)' >> /app/server/mote/worker.py"
    with ThreadPoolExecutor(1) as pool:
        zim = pool.submit(library_files)
        build_images()
        zim.result()
    sh("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=example.com", "-addext",
       "subjectAltName=DNS:login.example.com,DNS:mote.example.com", "-keyout", str(work / "key.pem"), "-out", str(work / "cert.pem"))
    cert = base64.b64encode((work / "cert.pem").read_bytes()).decode()
    trusting = f"RUN echo {cert} | base64 -d > /etc/test-ca.pem\nENV SSL_CERT_FILE=/etc/test-ca.pem"
    plans: dict[str, tuple[str, Callable[[Path], None] | None]] = {
        "0.1.0": ("", None), "0.1.1": ("", new_host_files), "0.1.2": (bad_health, None), "0.1.3": (f"{migration}\n{bad_health}", None),
        "0.1.4": ("", broken_tool), "0.1.5": (bad_worker, None), "0.2.0": (trusting, None),
    }
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda item: make(item[0], *item[1]), plans.items()))
    ok(f"built {len(plans)} releases")
    server = http.server.ThreadingHTTPServer((BRIDGE, 5081), GitHub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    sh("docker", "rm", "-fv", BOX, check=False)
    # /home and /mnt/disk are volumes, so they are real file systems, and two different ones for a file that moves.
    sh("docker", "run", "-d", "--name", BOX, "--privileged", "--cgroupns=private", "--tmpfs", "/run", "--tmpfs", "/tmp",
       "-v", "/home", "-v", "/mnt/disk", BOX)
    wait("systemd", lambda: box("systemctl", "is-system-running", check=False).strip() in {"running", "degraded"})
    box("useradd", "--create-home", "roben")
    sh("docker", "cp", str(REPO / "deploy/install.sh"), f"{BOX}:/root/install.sh")
    wait("Docker", lambda: "Server Version" in box("docker", "info", check=False))
    installing()
    services()
    library()
    updating()
    power_cuts()
    signing_in()
    the_rest()


started = time.time()
try:
    main()
    print("all passed")
finally:
    if "--keep" not in sys.argv:
        sh("docker", "rm", "-fv", BOX, check=False)
