# Render Deployment — Shree Jagannath Mobile & Electronics

Service URL: **https://srijagannathelectronics.onrender.com**

Repo: `mbadapanda2022/mobile-shop-suite` · Branch: **`main`** · Region: **Oregon (US West)**

---

## 0. Before deploying: branch check (this is important)

Render deploys from the `main` branch. Your local checkout is on `clean-main`,
and it contains all the fixes that have not yet been **committed**:

```
 M Procfile
 M accounting/forms.py
 M accounting/image_processor.py
 M accounting/templatetags/math_filters.py
 M accounting/views/products.py
 M build.sh
 M mobile_shop/settings.py
 M mobile_shop/wsgi.py
 ... (18 files)
?? render.yaml
?? keepalive.py
?? README-DEPLOY.md
```

If you deploy as-is, Render will run the old code in which:

- `wsgi.py` has `computer_repair.settings` written in it → **gunicorn will not boot at all**
- `ProductForm` has no `image` field → **staff will not be able to add images**
- There is no `product_image` filter → **the image will not appear on the storefront**
- `build.sh` is old → migrations will not run

So first commit and push:

```powershell
cd E:\MOBILE_SHOP
git add -A
git commit -m "Add product image upload with WebP compression, Cloudinary storage, Supabase pooler DB and Render deploy config"
git push origin clean-main:main
```

This sends the content of `clean-main` to `main`. After the push, Render
(Auto-Deploy = On Commit) will start the build automatically.

> **Note:** The local `main` branch is the old `computer_repair` layout and
> is divergent from `clean-main`. The command above pushes `clean-main` directly
> to `main`, so you do not need to touch the local `main`.

---

## 1. Build Command — not `./build.sh`, use `bash build.sh`

You have set `./build.sh`. On Render this can give `Permission denied`.
`build.sh` is executable in git (`100755`), but Render's build shell
fails on it when the checkout loses permissions.

**Set the Build Command to:**

```
bash build.sh
```

Writing `bash` explicitly means you do not need the execute-bit at all.

---

## 2. Environment Variables

Render Dashboard → service → **Environment** → *Add Environment Variable*.
Each row below is one variable: **Key** and **Value**.

### Django core

| Key | Value |
|---|---|
| `PYTHON_VERSION` | `3.13.5` |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_SECRET_KEY` | `<generate-a-new-one>` |
| `DJANGO_ALLOWED_HOSTS` | `srijagannathelectronics.onrender.com,.onrender.com` |
| `CSRF_TRUSTED_ORIGINS` | `https://srijagannathelectronics.onrender.com` |

Put `DJANGO_SECRET_KEY` in the Render dashboard, not in the repo. To generate a new one:

```powershell
python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"
```

Generate it once and keep using the same one — changing it invalidates existing sessions.

### Database (Supabase — transaction pooler)

| Key | Value |
|---|---|
| `DATABASE_URL` | `postgresql://postgres.<project-ref>:<db-password>@aws-0-<region>.pooler.supabase.com:6543/postgres` |

**Pooler host, port 6543.** The direct host `db.<project-ref>.supabase.co`
is IPv6-only and does not resolve on Render — verified. Port 6543 is the
transaction pooler, which does not support prepared statements; `settings.py`
detects port 6543 and disables them itself.

### Cloudinary (image storage)

| Key | Value |
|---|---|
| `CLOUDINARY_CLOUD_NAME` | `srmthwd2` |
| `CLOUDINARY_API_KEY` | `<cloudinary-api-key>` |
| `CLOUDINARY_API_SECRET` | `<cloudinary-api-secret>` |

### Superuser (created automatically at build time)

| Key | Value |
|---|---|
| `DJANGO_SUPERUSER_USERNAME` | `Admin` |
| `DJANGO_SUPERUSER_EMAIL` | `admin@email.com` |
| `DJANGO_SUPERUSER_PASSWORD` | `<your-superuser-password>` |

### Email (Brevo) — HTTPS API recommended

| Key | Value | Notes |
|---|---|---|
| `BREVO_API_KEY` | `xkeysib-...` | **Recommended.** Brevo > SMTP & API > API Keys |
| `BREVO_HOST_USER` | `<brevo-smtp-login>` | SMTP fallback only |
| `BREVO_SMTP_KEY` | `<brevo-smtp-key>` | SMTP fallback only |
| `DEFAULT_FROM_EMAIL` | `srijagannathmobile2027@gmail.com` | Verified sender in Brevo |
| `EMAIL_PORT` | `2525` | SMTP fallback only |

> **First and foremost: set `BREVO_API_KEY`.**
>
> There are **two separate walls** in the way of sending OTPs via SMTP, and both are on Render:
>
> 1. Render's **free** web services have blocked outbound SMTP ports **25, 465, and 587** since 26 Sept 2025. The firewall does not reject packets, it **drops** them — Django sits in `connect()` until timeout.
> 2. Brevo itself rejects unknown IPs: `525 5.7.1 Unauthorized IP address`. You have to allowlist the sender IP in the Brevo account, and Render's egress IPs keep changing — so allowlisting is a cat-and-mouse game.
>
> **HTTPS API (port 443) has neither of these problems** — no SMTP port issue, no IP allowlist. `django-anymail` is already installed. As soon as `BREVO_API_KEY` is set, `settings.py` switches to the HTTPS API on its own and will not touch SMTP at all. If the key is not present, it falls back to SMTP on 2525.
>
> How to create the key: Brevo dashboard > **SMTP & API** > **API Keys** > **Generate a new API key** (v3). It starts with `xkeysib-`. This is **different** from the SMTP key (`bsk6...`) — the SMTP key gives 401 "Key not found" on the API, and the API key gives 525 on SMTP. Do not mix the two.
>
> To verify, in the Render shell:
>
> ```
> python manage.py email_diagnose
> ```
>
> This reports the backend, config, and transport. If you are on SMTP, it also checks TCP reachability (2525/587/465) and SMTP auth without sending mail — and if it sees `Unauthorized IP`, it tells you directly to switch to the API key. Real delivery test:
>
> ```
> python manage.py email_diagnose --send you@email.com
> ```
>
> On a paid instance, SMTP port 587 becomes available again (port 25 remains blocked even on paid) — but the API key route is still better, because the IP allowlist headache is gone.

### Rotation notice — these secrets have already been committed before

This file previously had real values in it, and they went out in commits
`eb94301` and `6e16f0c`. The file now has only placeholders, but **the old
values are still in the git history**. If the repo is private the risk is
low; if it is public, rotate immediately.

List to rotate, in priority order:

| What | From where | Why |
|---|---|---|
| Supabase DB password | Supabase → Settings → Database → Reset password | Most critical — all the data |
| `DJANGO_SECRET_KEY` | Generate a new one (command above) | Session/CSRF tokens are derived from it |
| Cloudinary API secret | Cloudinary → Settings → Security | Media could be deleted/overwritten |
| Superuser password | Render shell: `python manage.py changepassword Admin` | The old password is weak and is in history |
| Brevo SMTP key | Brevo → SMTP & API → delete + regenerate | You are using the API key now, this is not needed |

After each rotation, update the new value in the Render dashboard and
redeploy the service. Extracting secrets from history requires
`git filter-repo` — that is a separate job, and rotating is more important than that.

---

## 3. Start Command (you have set this correctly)

```
gunicorn mobile_shop.wsgi:application --threads 4 --timeout 120 --max-requests 500 --max-requests-jitter 100
```

`--max-requests 500` recycles each worker after 500 requests — it protects
against OOM from memory leaks on the free tier.

Health Check Path: `/health/`

---

## 4. Keeping the website from going down (free tier)

Two different things sleep, and **neither can be fixed from inside the app** —
a sleeping process cannot wake itself up.

| What | When it sleeps | How it wakes |
|---|---|---|
| Render free web service | 15 min without traffic | any HTTP request |
| Supabase free project | ~7 days without activity | any DB query |

`/health/` is public and runs a real `SELECT 1`, so **one request wakes both**.

> **`/health/` used to just create a cursor and let it go** (`connections['default'].cursor()`), which with `CONN_MAX_AGE=600` reuses a pooled connection — no query ever reached Postgres. Supabase counts **queries**, not open sockets. So the health check showed green but the database still went to pause. Now it runs `SELECT 1`, which forces a real round trip.

### GitHub Actions (recommended — already in the repo)

`.github/workflows/keep-alive.yml` pings `/health/` every 10 minutes.
No third-party account, no signup — history shows up in the Actions tab.

To run it:

1. Push the repo to GitHub (along with the workflow file).
2. Under **Settings → Secrets and variables → Actions → Variables**, add
   `APP_BASE_URL` (or edit the fallback URL in the workflow file).
3. In the **Actions** tab → *keep-alive* → **Run workflow** to test it manually once.

> **If the repo is private, note:** 10-minute cron = ~4,320 runs/month, which
> exceeds the 2,000 free Actions minutes. In that case set the cron to
> `*/14 * * * *` (Render's sleep window is 15 min, so 14 is safe),
> or make the repo public.

### cron-job.org (backup, free)

1. Sign up at https://cron-job.org (free, no card)
2. **Create cronjob**:
   - Title: `Mobile Shop keep-alive`
   - URL: `https://srijagannathelectronics.onrender.com/health/`
   - Schedule: **every 10 minutes**
   - *Save responses in job history* on
3. Save.

### UptimeRobot (free, also gives downtime alerts)

1. https://uptimerobot.com → **Add New Monitor**
2. Type `HTTP(s)`, URL `https://srijagannathelectronics.onrender.com/health/`
3. Interval **5 minutes**, email alerts on.

If GitHub Actions is already set up, these two are optional redundancy. One is enough.

### Free tier limits

- **750 instance-hours/month** — running 24/7 uses ~744. Do not put a second
  always-on service on the same account.
- **First request after sleep takes 30–60 s.** The pinger prevents that.
- **100 GB/month bandwidth** — plenty for this app.

---

## 5. Image storage budget (Cloudinary 500 MB free)

Every upload is compressed **before** reaching Cloudinary:

| Stage | Typical size |
|---|---|
| Phone photo (4000×3000 JPEG) | 3–4 MB |
| After downscale 900 px + WebP | **5–120 KB** |
| Delivery to browser (`f_auto,q_auto,w_800`) | 20–60 KB |

So 500 MB holds **4,000–8,000 product photos**, instead of ~150 raw photos.

Two things save quota:

- **Metadata strip** (EXIF/GPS/ICC) — saves 20–100 KB per photo.
- **Unique filenames** (content hash + uuid). Cloudinary has `OVERWRITE=True`
  on, so two uploads named `IMG_1234.jpg` overwrite each other; unique names prevent that.

---

## 6. Post-deploy smoke test

1. `https://srijagannathelectronics.onrender.com/health/` → expect
   `{"status": "ok", "database": "connected", "server": "active"}`
2. Log in at `/login/` with `Admin` / `<your-superuser-password>`
3. **Products → New Product**, fill the form, attach a photo, save
4. The thumbnail should appear in the product list
5. The image should render at `/shop/`
6. In the Cloudinary console, the asset should be `.webp`, under `products/`, under ~150 KB
7. Edit the same product and add a **new image** — there should be no 500 error
8. New entries should appear in the **staff sidebar**: Content → Landing Page
   (Services / Testimonials / FAQs), and System → Chart of Accounts, IC
   Catalogue, Notification Prefs, Audit Log
9. Open **Chart of Accounts** — add a group, add an account,
   delete them. All without a page reload (HTMX)
10. **OTP test**: log out and register a new email at `/register/` —
    an OTP mail should arrive. If it does not, in the Render shell run
    `python manage.py email_diagnose`.
11. **Forgot password test**: at `/password-reset-otp/`, enter the same email —
    an OTP should arrive, then set a new password and log in.
    Both OTPs go through the same path, so if one works, the other will too.

---

## 7. Staff dashboard — no need for the admin panel anymore

These things used to be available only in `/admin/`. They now have their own
staff screens, on the same HTMX pattern as the rest of the dashboard
(list swap, modal form, toast, no reload).

| Screen | URL | What you can do |
|---|---|---|
| Chart of Accounts | `/accounts/chart/` | Add/edit/delete account groups + accounts, search + filter |
| IC Catalogue | `/ics/` | Add/edit/delete part number, package, bench note, datasheet link |
| Audit Log | `/audit-log/` | Read-only trail, filter by action/user/text, pagination |
| Notification Prefs | `/notification-preferences/` | Per-user email toggle + category checkboxes |
| Landing: Services | `/landing/manage/services/` | Was already there, now has a sidebar entry |
| Landing: Testimonials | `/landing/manage/testimonials/` | Was already there, now has a sidebar entry |
| Landing: FAQs | `/landing/manage/faqs/` | Was already there, now has a sidebar entry |

Safety guards that were deliberately added:

- **System accounts cannot be deleted** — ledger sync uses them.
  The delete button is not even shown, and the server refuses it too.
- **Group delete is blocked** if it contains accounts (`on_delete=PROTECT`),
  and the toast tells you how many there are.
- **IC duplicates are rejected** — checked on `norm_part`, so `UC3842N` and `uc 3842 n`
  are treated as the same.
- **Account delete is blocked** if there are ledger entries, with a toast.