# Personal Bear Blog

This deployment wraps a pinned revision of Bear Blog for a single owner. The public blog is at `jvillegasd.com` and the editor is at `edit.jvillegasd.com`. The image disables public registration and starts the owner account with no working password.

## Deploy in Coolify

Create an application using Dockerfile without Git and paste the Dockerfile. Set Domains to `https://jvillegasd.com,https://edit.jvillegasd.com`. After creating the application, verify Ports Exposes is saved as `8000`. Coolify 4.7.10 can default that field to `80` when creating the application through its API. Add a persistent named volume mounted at `/data` before the first deploy. The application refuses to start without that mount. Keep one replica and back up the volume before changes. It contains the SQLite database and Django signing key.

After the first deploy, open the application terminal or use SSH and Docker to run an interactive password change in the running container:

```sh
python manage.py changepassword owner@jvillegasd.com
```

Use that login at `https://edit.jvillegasd.com/accounts/login/`. The editor manages the homepage and posts. Outbound email and object storage are unconfigured. Repeat the interactive password change if the owner loses access.

## Database backups

`scripts/backup-bearblog.py` takes a consistent SQLite snapshot from the running container, checks its integrity, uploads a compressed copy to R2, and compares the SHA-256 hash of the downloaded object against the original. It requires Python 3.11 or later, Docker access, and rclone on the backup host.

Use a private R2 bucket and an S3 API token scoped to that bucket with Object Read & Write access. Store the rclone config in a private directory on the backup host with permissions `0600`. Configure the remote as `type = s3`, `provider = Cloudflare`, `region = auto`, and use the S3 API endpoint from Cloudflare.

On `targon`, the backup job uses `~/.local/share/personal-blog-backup/` for its script, credentials, and log. Schedule it daily at 03:15 in the server's time zone. The target is `r2:<bucket>/personal-blog/sqlite`.

To check a restore, download an object into a private directory, decompress it to a new file, and run SQLite's `PRAGMA integrity_check` on that copy. Stop application writes before replacing a production database. These backups cover the SQLite file. Keep the Django signing key and any future media storage recoverable separately.

## Local check

```sh
docker build --tag bearblog-personal:local - < Dockerfile
docker run --rm -p 127.0.0.1:8765:8000 \
  --mount type=volume,src=bearblog-personal-local,dst=/data bearblog-personal:local
```

In a second terminal, check the public homepage and Atom feed:

```sh
python3 - <<'PY'
from http.client import HTTPConnection
from xml.etree import ElementTree

def fetch(path):
    connection = HTTPConnection("127.0.0.1", 8765, timeout=5)
    try:
        connection.request("GET", path, headers={
            "Host": "jvillegasd.com",
            "X-Forwarded-Proto": "https",
        })
        response = connection.getresponse()
        assert response.status == 200, (path, response.status)
        return response.read()
    finally:
        connection.close()

assert b"<title>jvillegasd</title>" in fetch("/")
assert ElementTree.fromstring(fetch("/feed/")).tag == "{http://www.w3.org/2005/Atom}feed"
PY
```
