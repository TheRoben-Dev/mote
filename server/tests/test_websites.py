"""How `motectl probe` finds websites and notices that one was removed, with stand-ins for Caddy and Docker."""

from __future__ import annotations

import http.server
import json
import socketserver
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

CLOSED = 1  # Nothing listens on it.


class Answers(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        answer = self.server.answers.get(self.path)  # type: ignore[attr-defined]
        code, body = (404, b"") if answer is None else (200, json.dumps(answer).encode())
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_: Any) -> None:
        pass


class UnixServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


class World:
    """A server with Caddy, Docker and one website that answers."""

    def __init__(self, ctl: Any, folder: Path) -> None:
        self.ctl, self.now = ctl, 1_000_000.0
        ctl.ETC, ctl.STATUS, ctl.ENV, ctl.DOCKER = folder, folder / "status", folder / "mote.env", folder / "docker.sock"
        ctl.time = type("Clock", (), {"time": lambda _: self.now, "monotonic": staticmethod(ctl.time.monotonic)})()
        self.caddy = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Answers)
        self.site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Answers)
        self.docker = UnixServer(str(ctl.DOCKER), Answers)
        for server in (self.caddy, self.site, self.docker):
            threading.Thread(target=server.serve_forever, daemon=True).start()
        self.site.answers = {"/": "hello"}  # type: ignore[attr-defined]
        self.port = self.site.server_port
        ctl.ENV.write_text(f"MOTE_CADDY=http://127.0.0.1:{self.caddy.server_port}\n")
        self.routes(), self.containers()

    def routes(self, *sites: tuple[list[str], str], **server: Any) -> None:
        """As `caddy adapt` writes one wildcard site with a `handle` for each name."""
        inside = [
            {"group": "g", "match": [{"host": hosts}], "handle": [{"handler": "subroute", "routes": [
                {"match": [{"path": ["/_relay/*"]}], "handle": [{"handler": "reverse_proxy", "upstreams": [{"dial": "localhost:9"}]}]},
                {"match": [{"not": [{"remote_ip": {"ranges": ["100.64.0.0/10"]}}]}], "handle": [{"handler": "static_response", "abort": True}]},
                {"handle": [{"handler": "reverse_proxy", "upstreams": [{"dial": dial}]}]},
            ]}]} for hosts, dial in sites
        ]
        outside = {"match": [{"host": ["*.x.test"]}], "handle": [{"handler": "subroute", "routes": inside}], "terminal": True}
        self.caddy.answers = {"/config/apps/http/servers": {"srv0": {"listen": [":443"], "routes": [outside], **server}}}  # type: ignore[attr-defined]

    def containers(self, *found: dict[str, Any]) -> None:
        self.docker.answers = {"/containers/json?all=1": [  # type: ignore[attr-defined]
            {"Id": c["name"], "Names": [f"/{c['name']}"], "State": c.get("state", "running"), "Labels": c.get("labels", {}),
             "HostConfig": {"NetworkMode": c.get("network", "bridge")},
             "Ports": [{"PublicPort": c["port"]}] if c.get("port") and c.get("state", "running") == "running" else []} for c in found
        ]} | {f"/containers/{c['name']}/json": {
            "HostConfig": {"NetworkMode": c.get("network", "bridge"), "PortBindings": {"80/tcp": [{"HostPort": str(c["port"])}]} if c.get("port") else {}},
            "Config": {"ExposedPorts": {f"{p}/tcp": {} for p in c.get("exposed", [])}},
        } for c in found}

    def probe(self, minutes: float = 1) -> dict[str, Any]:
        self.now += minutes * 60
        self.ctl.probe()
        return json.loads((self.ctl.STATUS / "services.json").read_text())

    def listed(self, text: str) -> None:
        (self.ctl.ETC / "services.ini").write_text(text)

    def detected(self) -> dict[str, Any]:
        return json.loads((self.ctl.STATUS / "detected.json").read_text())


@pytest.fixture
def world(ctl: Any, tmp_path: Path) -> Iterator[World]:
    world = World(ctl, tmp_path)
    yield world
    for server in (world.caddy, world.site, world.docker):
        server.shutdown()


CLIPS = f"[clips]\nname = Clips\nopen = https://clips.x.test\ncheck = http://127.0.0.1:{CLOSED}/\n"


def test_a_removed_website_goes_and_a_stopped_one_is_down(world: World) -> None:
    world.listed(CLIPS)
    world.containers({"name": "clips-web", "port": CLOSED, "state": "exited"})
    for _ in range(3):
        found = world.probe(20)["clips"]
        assert found["state"] == "down" and not found.get("gone"), "a stopped container still has its port"
    world.containers({"name": "clips", "state": "exited", "network": "host"})
    assert not world.probe(20)["clips"].get("gone"), "one on the host's network is known by its name"
    world.containers({"name": "other", "exposed": [CLOSED], "network": "host"})
    assert not world.probe(20)["clips"].get("gone"), "or by the port its image names"
    world.containers({"name": "other", "port": 8000})
    assert not world.probe(1)["clips"]["gone"] and not world.probe(5)["clips"]["gone"], "it may be about to be replaced"
    assert world.probe(6)["clips"]["gone"]
    world.docker.answers = {}  # type: ignore[attr-defined]
    assert world.probe(1)["clips"]["gone"], "Docker restarts, and that brings nothing back"
    world.containers({"name": "clips", "port": CLOSED, "state": "exited"})
    assert not world.probe(1)["clips"].get("gone")


def test_nothing_is_removed_without_an_answer_from_docker(world: World) -> None:
    world.listed(CLIPS)
    world.ctl.DOCKER = Path("/nonexistent")
    assert not world.probe(1)["clips"].get("gone") and not world.probe(60)["clips"].get("gone")


def test_a_program_outside_docker_stays_down(world: World) -> None:
    world.listed(CLIPS.replace(f":{CLOSED}/", f":{world.port}/"))
    assert world.probe()["clips"]["container"] == ""
    world.site.shutdown()
    world.site.server_close()
    assert world.probe(20)["clips"]["state"] == "down"
    assert not world.probe(20)["clips"].get("gone")


def test_finds_what_caddy_serves(world: World) -> None:
    site = f"localhost:{world.port}"
    world.containers({"name": "paper-less", "port": world.port})
    world.routes((["docs.x.test", "papers.x.test"], site), (["never.x.test"], f"localhost:{CLOSED}"), (["mote.x.test"], "127.0.0.1:8430"))
    assert world.probe()["docs.x.test"]["state"] == "up"
    found = world.detected()
    assert list(found) == ["docs.x.test"] and found["docs.x.test"]["name"] == "Paper Less" and found["docs.x.test"]["open"] == "https://docs.x.test"
    world.caddy.answers = {}  # type: ignore[attr-defined]
    world.probe()
    assert list(world.detected()) == ["docs.x.test"], "Caddy restarts, and that removes nothing"
    world.routes()
    assert "docs.x.test" not in world.probe(), "its route is gone"


def test_services_ini_wins(world: World) -> None:
    site = f"localhost:{world.port}"
    world.routes((["docs.x.test", "papers.x.test"], site))
    for text in (
        "[a]\nopen = https://papers.x.test\n",
        "[a]\nopen = https://docs.x.test/start\nhide = yes\n",
        f"[a]\nopen = http://elsewhere.test\ncheck = http://127.0.0.1:{world.port}/health\n",
    ):
        world.listed(text)
        assert "docs.x.test" not in world.probe(), text
        assert world.detected() == {}
    world.listed("")
    assert "docs.x.test" in world.probe()
    with world.ctl.ENV.open("a") as env:
        env.write("MOTE_CADDY=off\n")
    assert world.probe() == {}


def test_reads_other_ways_to_set_up_caddy(ctl: Any) -> None:
    proxy = {"handler": "reverse_proxy", "upstreams": [{"dial": "10.0.0.9:443"}], "transport": {"protocol": "http", "tls": {"insecure_skip_verify": True}}}

    def server(*handle: dict[str, Any], **more: Any) -> dict[str, Any]:
        return {"s": {"routes": [{"match": [{"host": ["a.test"]}], "handle": list(handle)}], **more}}

    assert ctl.routes(server({"handler": "headers"}, proxy, listen=[":8443"])) == [
        {"hosts": ["a.test"], "check": "https://10.0.0.9:443/", "insecure": "yes", "open": "https://a.test:8443"},
    ]
    assert ctl.routes(server(proxy, listen=[":80"]))[0]["open"] == "http://a.test"
    assert ctl.routes({"s": {"routes": [{"handle": [proxy]}]}}) == [], "no name, so no address"
    assert ctl.routes(server({**proxy, "upstreams": [{"dial": "{env.X}:80"}]})) == []
    assert ctl.routes(server({**proxy, "upstreams": [{"dial": "unix//run/x.sock"}]})) == []
    assert ctl.routes(None) == [], "Caddy without any website"


def test_knows_which_addresses_are_this_server(ctl: Any) -> None:
    assert ctl.local_port("http://localhost:8080/x") == 8080 and ctl.local_port("https://127.0.0.1/") == 443
    assert ctl.local_port("http://192.0.2.1:80/") is None and ctl.local_port("http://nas.test/") is None
    if Path("/proc/net/if_inet6").exists():
        assert ctl.local_port("http://[::1]:81/") == 81
