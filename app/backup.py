#!/usr/bin/env python3
"""Snapshot Bear Blog SQLite and verify the R2 copy from inside the app."""

import argparse
import fcntl
import gzip
import hashlib
import os
import shutil
import signal
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4
from zoneinfo import ZoneInfo

import boto3
from botocore.config import Config

DATA = Path("/data")
BACKUP = DATA / "backup"
R2_KEYS = ("R2_ENDPOINT", "R2_BUCKET", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY")


def r2_environment():
    values = {key: os.environ.get(key, "") for key in R2_KEYS}
    missing = [key for key, value in values.items() if not value or value.startswith("{{")]
    if missing:
        raise SystemExit("Missing or unresolved R2 runtime variables: " + ", ".join(missing))
    try:
        endpoint = urlsplit(values["R2_ENDPOINT"])
        secure_endpoint = endpoint.scheme == "https" and endpoint.hostname
    except ValueError:
        secure_endpoint = False
    if not secure_endpoint:
        raise SystemExit("R2_ENDPOINT must be an HTTPS URL with a hostname")
    return values


def write_snapshot(snapshot):
    with closing(sqlite3.connect(f"{(DATA / 'bearblog.sqlite3').as_uri()}?mode=ro", uri=True, timeout=15)) as source:
        with closing(sqlite3.connect(snapshot)) as target:
            source.backup(target, pages=128)
            if target.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise RuntimeError("SQLite snapshot failed integrity_check")


def upload_and_verify(archive, remote):
    client = boto3.client(
        "s3",
        endpoint_url=remote["R2_ENDPOINT"],
        aws_access_key_id=remote["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=remote["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
        config=Config(
            connect_timeout=15,
            read_timeout=60,
            retries={"total_max_attempts": 3},
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
            s3={"addressing_style": "path"},
        ),
    )
    bucket = remote["R2_BUCKET"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    key = f"personal-blog/sqlite/bearblog-{stamp}-{uuid4().hex[:8]}.sqlite3.gz"
    with archive.open("rb") as content:
        expected = hashlib.file_digest(content, "sha256").digest()
        content.seek(0)
        client.put_object(Bucket=bucket, Key=key, Body=content, ContentType="application/gzip")
    body = client.get_object(Bucket=bucket, Key=key)["Body"]
    with closing(body):
        actual = hashlib.file_digest(body, "sha256").digest()
    if expected != actual:
        raise RuntimeError("Downloaded R2 backup does not match the local snapshot")
    print(f"R2 backup verified: {key}", flush=True)


def stop_backup(signum, _frame):
    raise SystemExit(128 + signum)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scheduled", action="store_true")
    args = parser.parse_args()
    if args.scheduled and datetime.now(ZoneInfo("Europe/Berlin")).hour != 3:
        print("Skipped: this UTC slot is outside the 03:00 hour in Europe/Berlin.", flush=True)
        return
    remote = r2_environment()
    signal.signal(signal.SIGTERM, stop_backup)
    os.umask(0o077)
    BACKUP.mkdir(exist_ok=True)
    with (BACKUP / "backup.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with tempfile.TemporaryDirectory() as work:
            snapshot = Path(work) / "bearblog.sqlite3"
            archive = snapshot.with_suffix(".sqlite3.gz")
            write_snapshot(snapshot)
            with snapshot.open("rb") as source, gzip.open(archive, "wb") as compressed:
                shutil.copyfileobj(source, compressed)
            snapshot.unlink()
            upload_and_verify(archive, remote)


if __name__ == "__main__":
    main()
