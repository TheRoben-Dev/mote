#!/usr/bin/env bash
# Builds the files attached to a GitHub Release: release.json and mote-host.tar.gz.
#   deploy/make-release.sh VERSION IMAGE@sha256:DIGEST OUTPUT_DIR
set -euo pipefail
version=${1:?} image=${2:?}
mkdir -p "${3:?}"
out=$(cd "$3" && pwd)
cd "$(dirname "$0")"
tar --sort=name --owner=0 --group=0 --numeric-owner --mtime=@0 -cf - motectl compose.yaml proxy.yaml login.yaml services.example.ini systemd | gzip -n >"$out/mote-host.tar.gz"
python3 - "$version" "$image" "$out" <<'PY'
import hashlib, json, pathlib, sys
version, image, out = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
digest = hashlib.sha256((out / "mote-host.tar.gz").read_bytes()).hexdigest()
(out / "release.json").write_text(json.dumps({"version": version, "image": image, "hostSha256": digest}, indent=2) + "\n")
PY
