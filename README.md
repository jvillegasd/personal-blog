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

The backup script is embedded in the `Dockerfile` and installed in the image as `/app/backup.py`, so every deployment includes it. To change it, edit the `Dockerfile`, paste it into Coolify, and redeploy. It takes a consistent SQLite snapshot, checks its integrity, uploads a compressed copy to R2, and compares the SHA-256 hash of the downloaded object against the original.

It reads `R2_ENDPOINT`, `R2_BUCKET`, `R2_ACCESS_KEY_ID`, and `R2_SECRET_ACCESS_KEY` from its container environment. In Coolify, set each app variable to the corresponding project-wide reference, such as `{{project.R2_ENDPOINT}}`, and enable it for runtime only. Lock both credential values at the project level and use a private bucket with a bucket-scoped S3 API token with Object Read & Write access.

In Coolify, open the `personal-blog` application and select **Scheduled Tasks → Back up Bear Blog SQLite to R2**. Coolify runs the task at 01:15 and 02:15 UTC and the script uploads only in the 03:00 Europe/Berlin hour, preserving 03:15 through daylight saving. The other slot records a skip message in its output. For an immediate upload at any time, run `timeout -k 5 300 python /app/backup.py` in the application terminal. The target is `personal-blog/sqlite/` in the R2 bucket. The scheduled task command is `timeout -k 5 300 python /app/backup.py --scheduled`.

The previous host cron entry is disabled. Its script and private rclone config on `targon` are available for rollback.

To check a restore, download an object into a private directory, decompress it to a new file, and run SQLite's `PRAGMA integrity_check` on that copy. Stop application writes before replacing a production database. These backups cover the SQLite file. Keep any future media storage recoverable separately.

## Django signing key

The first start writes a random signing key to `/data/django-secret`. Django uses it to sign sessions and password reset tokens, and by default this deployment also derives the visitor hash salt from it. A `SECRET` environment variable, if set, takes precedence over the file. The R2 backups do not include the key, so keep a copy as a secure note in a password manager. To restore it, write the saved value to `/data/django-secret` owned by `bear` with mode `0600`, then restart the app. Never commit it.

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
