<div align="center">

# Personal Blog

**Your own [Bear Blog](https://github.com/HermanMartinus/bearblog), deployed with Docker and Coolify.**

![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Coolify](https://img.shields.io/badge/Coolify-6B16ED)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Cloudflare R2](https://img.shields.io/badge/Cloudflare_R2-F38020?logo=cloudflare&logoColor=white)

[Deploy](#deploy-with-coolify) · [Back up](#set-up-backups) · [Run locally](#run-locally)

</div>

---

This setup runs a single-owner blog with a public domain and a separate editor domain. You need a Coolify server and two domains or subdomains that point to it.

## Deploy with Coolify

1. Fork this repository. In Coolify, create an application from your fork through a **GitHub App** source. Select branch `main` and the **Dockerfile** build pack.
2. Set **Ports Exposes** to `8000`.
3. Set **Domains** to both URLs, for example `https://example.com,https://edit.example.com`.
4. Add these variables as **runtime only**:

	| Variable | Required | Value |
	|---|---|---|
	| `BLOG_HOST` | Yes | Public hostname, such as `example.com` |
	| `EDITOR_HOST` | Yes | Editor hostname, such as `edit.example.com` |
	| `BLOG_TITLE` | No | Blog title on the first start. The default is `My blog` |

	Choose `BLOG_HOST` before the first deploy. The setup does not move an existing blog to a new hostname.

5. Add a persistent volume at `/data`, and keep **one replica**. The volume holds your database and signing key.
6. Turn on **Auto Deploy**. Turn off **Preview Deployments** and **Inject Build Args to Dockerfile**.
7. Deploy the application.
8. Open the application terminal and set the owner password. Use a strong, unique password.

	```sh
	python manage.py changepassword "owner@$BLOG_HOST"
	```

9. Sign in at `https://<EDITOR_HOST>/accounts/login/` as `owner@<BLOG_HOST>`.

> [!IMPORTANT]
> Every push to `main` deploys, including merged pull requests. The repository has no CI checks, so test a change before you merge it.

## Set up backups

The app uploads a copy of the SQLite database to Cloudflare R2. The backup does not include the signing key in `/data/django-secret`.

1. Create a private R2 bucket.
2. Create an S3 API token with **Object Read & Write** access to only that bucket.
3. In Coolify, add these variables as **runtime only**:

	| Variable | Value |
	|---|---|
	| `R2_ENDPOINT` | HTTPS S3 API endpoint, such as `https://<ACCOUNT_ID>.r2.cloudflarestorage.com` |
	| `R2_BUCKET` | Bucket name |
	| `R2_ACCESS_KEY_ID` | Access key ID |
	| `R2_SECRET_ACCESS_KEY` | Secret access key |

4. Redeploy the application.
5. Add a **Scheduled Task** with these settings:

	| Setting | Value |
	|---|---|
	| Command | `timeout -k 5 300 python /app/backup.py --scheduled` |
	| Frequency | `15 1,2 * * *` (UTC) |
	| Timeout | `330` seconds |

	The task uploads one backup a day at 03:15 in `Europe/Berlin`. To use another time zone, change [`app/backup.py`](app/backup.py) and the frequency.

6. Test a backup from the application terminal. The output starts with `R2 backup verified`.

	```sh
	timeout -k 5 300 python /app/backup.py
	```

> [!WARNING]
> Coolify skips the task while the app is stopped, and it does not report a failure. Check your bucket for recent backups. The script never deletes old ones.

## Run locally

1. Build and start the app:

	```sh
	docker build --tag personal-blog .
	docker run --rm -p 127.0.0.1:8765:8000 \
		-e BLOG_HOST=blog.example.com -e EDITOR_HOST=edit.example.com \
		--mount type=volume,src=personal-blog-local,dst=/data personal-blog
	```

2. In a second terminal, request the homepage. The command prints `200`. The app expects HTTPS and a known hostname, so the request sends both headers.

	```sh
	curl -sS -o /dev/null -w '%{http_code}\n' \
		-H 'Host: blog.example.com' -H 'X-Forwarded-Proto: https' \
		http://127.0.0.1:8765/
	```

---

<sub>Built on <a href="https://github.com/HermanMartinus/bearblog">Bear Blog</a> by Herman Martinus, under the <a href="https://github.com/HermanMartinus/bearblog/blob/master/LICENSE.md">Bear Blog License 2.0</a>. Read the license before you reuse this setup. The files in <code>app/</code> and the <code>Dockerfile</code> modify how Bear Blog runs. This is an unofficial setup.</sub>
