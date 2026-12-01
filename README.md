<div align="center">

# 🐻 Personal Blog

**A single-owner [Bear Blog](https://github.com/HermanMartinus/bearblog), packaged with Docker and deployed with Coolify.**

[![Website](https://img.shields.io/website?url=https%3A%2F%2Fjvillegasd.com&label=jvillegasd.com)](https://jvillegasd.com)
![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Coolify](https://img.shields.io/badge/Deployed_with-Coolify-6B16ED)
![Cloudflare R2](https://img.shields.io/badge/Backups-Cloudflare_R2-F38020?logo=cloudflare&logoColor=white)

[Live site](https://jvillegasd.com) · [Deploy](#-deploy-with-coolify) · [Backups](#-backups-and-restore) · [Run locally](#-run-locally)

</div>

---

## ✨ What you get

| | |
|---|---|
| ✍️ **Just a blog** | Bear Blog's lightweight pages, posts, editor and Atom feed |
| 🔒 **Single owner** | Signup and the payment webhook are blocked. The owner starts with no working password |
| 🚪 **Separate editor domain** | Login, dashboard and admin paths return 404 on the public domain |
| 💾 **Verified backups** | Consistent SQLite snapshots, uploaded to Cloudflare R2 and compared by SHA-256 after download |
| 🚀 **Push to deploy** | Coolify builds and deploys changes to `main` |
| 📌 **Pinned upstream** | Bear Blog is fetched at one fixed commit |

> [!NOTE]
> This is a personal, unofficial setup. The settings, request routing, first-start and backup code are custom and are not maintained or supported by Bear Blog.

## 🧭 How it works

```mermaid
flowchart LR
    PR[Pull request] -->|merge| Main[main branch]
    Main -->|GitHub App push event| Coolify
    Coolify -->|builds Dockerfile| App[Bear Blog container]
    Readers -->|public domain| App
    Owner -->|editor domain| App
    App <--> Volume[("/data volume<br/>SQLite and signing key")]
    Coolify -->|scheduled task| App
    App -->|database backup| R2[(Cloudflare R2)]
```

The [`Dockerfile`](Dockerfile) downloads the pinned Bear Blog source, copies the Python files from [`app/`](app) into the image, and defines the `start` script:

| File | Purpose |
|---|---|
| [`app/personal_settings.py`](app/personal_settings.py) | Domains, HTTPS, SQLite on `/data`, signing key, outgoing email turned off |
| [`app/personal_requests.py`](app/personal_requests.py) | Health check, blocked routes, public and editor domain separation |
| [`app/bootstrap_blog.py`](app/bootstrap_blog.py) | Creates the signing key, default style, owner and blog when missing |
| `start` (in the `Dockerfile`) | Requires a `/data` mount, runs migrations and starts Gunicorn |
| [`app/backup.py`](app/backup.py) | Snapshots the database and uploads it to R2 |

## 🚀 Deploy with Coolify

These steps are for Coolify 4.7.10.

1. Create an application from this repository (or your fork) through a **GitHub App** source. Choose branch `main` and the **Dockerfile** build pack.
2. Set **Ports Exposes** to `8000`, and **Domains** to your public and editor URLs, such as `https://example.com,https://edit.example.com`.
3. Set these runtime variables **before the first deploy**. The defaults point to `jvillegasd.com`.

   | Variable | Meaning |
   |---|---|
   | `BLOG_HOST` | Public hostname |
   | `EDITOR_HOST` | Editor hostname |
   | `BLOG_TITLE` | Initial blog title |

4. Add a persistent volume mounted at `/data`. Keep **one replica**.
5. Keep **Auto Deploy** on. Keep **Preview Deployments** off, so pull request code does not run on your server.
6. Turn off **Inject Build Args to Dockerfile**. The app needs no build-time variables.
7. Deploy, then set the owner password from the application terminal:

   ```sh
   python manage.py changepassword "owner@$BLOG_HOST"
   ```

8. Sign in at `https://<editor-host>/accounts/login/` as `owner@<public-host>`. Use a strong, unique password. Outbound email is not configured, so repeat step 7 if you lose access.

> [!IMPORTANT]
> Merging to `main` deploys, and so does a direct push, including a documentation-only change. This repository has no CI checks, so build and test a change before merging it.

## 💾 Backups and restore

### Configure

Create a private R2 bucket and an S3 API token limited to that bucket, with **Object Read & Write** access. Add these as **runtime-only** variables. Coolify shared variables such as `{{project.R2_ENDPOINT}}` work well.

| Variable | Meaning |
|---|---|
| `R2_ENDPOINT` | R2 S3 API endpoint |
| `R2_BUCKET` | Bucket name |
| `R2_ACCESS_KEY_ID` | Token access key ID |
| `R2_SECRET_ACCESS_KEY` | Token secret access key |

Then add a Coolify **Scheduled Task**:

| Setting | Value |
|---|---|
| Command | `timeout -k 5 300 python /app/backup.py --scheduled` |
| Frequency (UTC) | `15 1,2 * * *` |
| Timeout | `330` seconds |

The task runs in two UTC slots, and `--scheduled` uploads only during the 03:00 hour in `Europe/Berlin`. This keeps the backup at 03:15 across daylight saving changes. The time zone is set in `app/backup.py`.

To back up immediately:

```sh
timeout -k 5 300 python /app/backup.py
```

Backups are stored under `personal-blog/sqlite/`. The script does not delete old backups, so set a retention rule on the bucket if you need one.

> [!WARNING]
> Coolify skips scheduled tasks while the app is not running, and does not report the skip as a failure. Check now and then that recent backups exist.

### Restore

1. Download a backup into a private directory and decompress it to a new file.
2. Run `PRAGMA integrity_check;` on that copy with SQLite.
3. Stop application writes and keep a copy of the current database.
4. Replace `/data/bearblog.sqlite3` with the checked copy, owned by UID and GID `10001`, then start the app.

Backups contain **only the SQLite database**. Media uploads are not configured here.

### Signing key

On first start, a random Django signing key is written to `/data/django-secret`. A `SECRET` environment variable overrides it. The visitor hash salt is derived from the key unless `SALT` is set. The key is not in the backups. If it is replaced, you sign in again, old signed links stop working and visitor hashes change. Your content and password remain. Never commit it.

## 🧪 Run locally

```sh
docker build --tag personal-blog .
docker run --rm -p 127.0.0.1:8765:8000 \
  --mount type=volume,src=personal-blog-local,dst=/data personal-blog
```

In a second terminal, check the public homepage and Atom feed. The app expects HTTPS and a known hostname, so the check sends both headers.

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

## 🔄 Update Bear Blog

1. Back up the database. Startup applies database migrations automatically.
2. Change the commit hash in the `Dockerfile`.
3. Test the build, login, publishing, blocked routes and a backup locally.
4. Open a pull request, then merge it to deploy.

Rolling back the code does not undo database migrations. Base images use version tags rather than digests, so two builds of one commit can differ.

## 📜 Credits and license

[Bear Blog](https://github.com/HermanMartinus/bearblog) is created by [Herman Martinus](https://herman.bearblog.dev) and distributed under the [Bear Blog License 2.0](https://github.com/HermanMartinus/bearblog/blob/master/LICENSE.md). Among other terms, it does not allow providing the software to others as a hosted or managed service. Read it before reusing this setup.

This deployment **modifies** how Bear Blog runs, through the files listed above. The image keeps upstream's license and notices and adds `MODIFICATIONS.md`. This repository does not contain a copy of the Bear Blog source. No separate license has been chosen for this repository's own files.
