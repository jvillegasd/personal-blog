#!/usr/bin/env python3
"""Back up the live Bear Blog SQLite database and verify the uploaded copy."""

import argparse
import fcntl
import gzip
import hashlib
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SNAPSHOT = """
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

snapshot = Path(sys.argv[1])
with closing(sqlite3.connect("file:/data/bearblog.sqlite3?mode=ro", uri=True, timeout=15)) as source:
    with closing(sqlite3.connect(snapshot)) as target:
        source.backup(target, pages=128)
        if target.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise SystemExit("SQLite snapshot failed integrity_check")
with snapshot.open("rb") as data:
    shutil.copyfileobj(data, sys.stdout.buffer)
"""

SNAPSHOT_WRAPPER = """
set -eu
umask 077
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
timeout -k 5 180 python -c "$1" "$work/bearblog.sqlite3"
"""


def upload_backup(app_id, config, destination, directory):
    output = subprocess.check_output(
        [
            "docker", "ps", "--filter", f"name={app_id}-",
            "--filter", "health=healthy", "--format", "{{.ID}}",
        ],
        text=True,
        timeout=20,
    )
    containers = output.split()
    if len(containers) != 1:
        raise RuntimeError("Expected exactly one healthy Bear Blog container")

    with tempfile.TemporaryDirectory(dir=directory) as scratch:
        work = Path(scratch)
        snapshot = work / "bearblog.sqlite3"
        archive = work / "bearblog.sqlite3.gz"
        with snapshot.open("wb") as raw:
            subprocess.run(
                ["docker", "exec", containers[0], "sh", "-c", SNAPSHOT_WRAPPER, "snapshot", SNAPSHOT],
                stdout=raw,
                check=True,
                timeout=200,
            )
        with snapshot.open("rb") as raw, gzip.open(archive, "wb") as compressed:
            shutil.copyfileobj(raw, compressed)
        snapshot.unlink()

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        object_path = f"{destination.rstrip('/')}/bearblog-{timestamp}.sqlite3.gz"
        rclone = ["rclone", "--config", config, "--contimeout", "15s", "--timeout", "60s"]
        subprocess.run(
            [*rclone, "copyto", "--immutable", "--s3-no-check-bucket", str(archive), object_path],
            check=True,
            timeout=300,
        )

        downloaded = work / "downloaded.sqlite3.gz"
        with downloaded.open("wb") as data:
            subprocess.run([*rclone, "cat", object_path], stdout=data, check=True, timeout=300)
        with archive.open("rb") as original, downloaded.open("rb") as copy:
            if hashlib.file_digest(original, "sha256").digest() != hashlib.file_digest(copy, "sha256").digest():
                raise RuntimeError("Downloaded backup does not match the SQLite snapshot")
        print(f"{timestamp}: uploaded and verified {object_path}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-id", required=True)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--destination", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    with (args.config.parent / "backup.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        upload_backup(args.app_id, str(args.config), args.destination, args.config.parent)


if __name__ == "__main__":
    main()
