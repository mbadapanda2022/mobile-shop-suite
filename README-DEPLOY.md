# Render Deployment — Shree Jagannath Mobile & Electronics

Service URL: **https://srijagannathelectronics.onrender.com**

Repo: `mbadapanda2022/mobile-shop-suite` · Branch: **`main`** · Region: **Oregon (US West)**

---

## 0. Deploy se pehle: branch check (ye sabse zaroori hai)

Render `main` branch se deploy karta hai. Aapka local checkout `clean-main` pe hai,
aur usme wo saare fixes hain jo abhi tak **commit nahi hue**:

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

Agar aap aise hi deploy karein, Render purana code chalayega jisme:

- `wsgi.py` me `computer_repair.settings` likha hai → **gunicorn boot hi nahi hoga**
- `ProductForm` me `image` field nahi hai → **staff image add nahi kar payega**
- `product_image` filter nahi hai → **storefront pe image nahi dikhegi**
- `build.sh` purana hai → migrations nahi chalenge

Isliye pehle commit + push:

```powershell
cd E:\MOBILE_SHOP
git add -A
git commit -m "Add product image upload with WebP compression, Cloudinary storage, Supabase pooler DB and Render deploy config"
git push origin clean-main:main
```

Ye `clean-main` ka content `main` pe bhej dega. Push ke baad Render
(Auto-Deploy = On Commit) khud build shuru kar dega.

> **Note:** local `main` branch purane `computer_repair` layout wali hai aur
> `clean-main` se divergent hai. Upar wala command `clean-main` ko seedha
> `main` pe push karta hai, isliye local `main` ko chhoona nahi padta.

---

## 1. Build Command — `./build.sh` nahi, `bash build.sh`

Aapne `./build.sh` rakha hai. Render pe ye `Permission denied` de sakta hai.
`build.sh` git me executable (`100755`) hai, par Render ka build shell isme
fail karta hai jab checkout permissions lose ho jaayein.

**Build Command ye rakhein:**

```
bash build.sh
```

`bash` explicitly likhne se execute-bit ki zarurat hi nahi padti.

---

## 2. Environment Variables

Render Dashboard → service → **Environment** → *Add Environment Variable*.
Neeche har row ek variable hai: **Key** aur **Value**.

### Django core

| Key | Value |
|---|---|
| `PYTHON_VERSION` | `3.13.5` |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_SECRET_KEY` | `Zs25t^_NVX%TP10!=ZYo@@iSYyB)Uk-WwA#QPn+A9iNZp*ytI8Bl%cJv+VU7i)FV` |
| `DJANGO_ALLOWED_HOSTS` | `srijagannathelectronics.onrender.com,.onrender.com` |
| `CSRF_TRUSTED_ORIGINS` | `https://srijagannathelectronics.onrender.com` |

`DJANGO_SECRET_KEY` upar wali freshly generated hai, is app ke liye ek hi baar
banayi gayi hai. Ise kahin commit na karein — sirf Render dashboard me daalein.

### Database (Supabase — transaction pooler)

| Key | Value |
|---|---|
| `DATABASE_URL` | `postgresql://postgres.kcexuewilnxnttcvpymd:fghx5MuQbYANCC5J@aws-0-ap-northeast-1.pooler.supabase.com:6543/postgres` |

**Pooler host, port 6543.** Direct host `db.kcexuewilnxnttcvpymd.supabase.co`
IPv6-only hai aur Render pe resolve nahi hota — verified. Port 6543 transaction
pooler hai jo prepared statements support nahi karta; `settings.py` port 6543
dekh kar unhe khud disable kar deta hai.

### Cloudinary (image storage)

| Key | Value |
|---|---|
| `CLOUDINARY_CLOUD_NAME` | `srmthwd2` |
| `CLOUDINARY_API_KEY` | `664763695513454` |
| `CLOUDINARY_API_SECRET` | `2-VhjAMPg_1mgq9Kk8otlOAa3xg` |

### Superuser (build ke waqt automatically banta hai)

| Key | Value |
|---|---|
| `DJANGO_SUPERUSER_USERNAME` | `Admin` |
| `DJANGO_SUPERUSER_EMAIL` | `admin@email.com` |
| `DJANGO_SUPERUSER_PASSWORD` | `admin@23456` |

### Email (Brevo SMTP)

| Key | Value |
|---|---|
| `BREVO_HOST_USER` | `c7262e001@smtp-brevo.com` |
| `BREVO_SMTP_KEY` | `bsk6L6laCqJkesJ` |
| `DEFAULT_FROM_EMAIL` | `srijagannathmobile2027@gmail.com` |

---

## 3. Start Command (aapne sahi rakha hai)

```
gunicorn mobile_shop.wsgi:application --threads 4 --timeout 120 --max-requests 500 --max-requests-jitter 100
```

`--max-requests 500` har worker ko 500 requests ke baad recycle karta hai —
free tier pe memory leak se OOM hone se bachata hai.

Health Check Path: `/health/`

---

## 4. Website band na ho (free tier)

Do alag cheezein soti hain, aur **dono app ke andar se fix nahi hoti** —
soya hua process khud ko jaga nahi sakta.

| Kya | Kab sota hai | Kaise jagta hai |
|---|---|---|
| Render free web service | 15 min bina traffic | koi bhi HTTP request |
| Supabase free project | ~7 din bina activity | koi bhi DB query |

`/health/` public hai aur asli `SELECT` chalata hai, to **ek request dono ko jaga deti hai**.

### cron-job.org (free)

1. https://cron-job.org pe signup (free, card nahi)
2. **Create cronjob**:
   - Title: `Mobile Shop keep-alive`
   - URL: `https://srijagannathelectronics.onrender.com/health/`
   - Schedule: **every 10 minutes**
   - *Save responses in job history* on
3. Save.

### UptimeRobot (free, downtime alert bhi deta hai)

1. https://uptimerobot.com → **Add New Monitor**
2. Type `HTTP(s)`, URL `https://srijagannathelectronics.onrender.com/health/`
3. Interval **5 minutes**, email alerts on.

Ek hi kaafi hai. Dono laga dein to redundancy.

### Free tier limits

- **750 instance-hours/month** — 24/7 chalane pe ~744 lagte hain. Dusra
  always-on service usi account pe na lagayein.
- **Sleep ke baad pehli request 30–60 s** leti hai. Pinger isse rok deta hai.
- **100 GB/month bandwidth** — is app ke liye kaafi.

---

## 5. Image storage budget (Cloudinary 500 MB free)

Har upload Cloudinary tak pahunchne se **pehle** compress hota hai:

| Stage | Typical size |
|---|---|
| Phone photo (4000×3000 JPEG) | 3–4 MB |
| Downscale 900 px + WebP ke baad | **5–120 KB** |
| Browser tak delivery (`f_auto,q_auto,w_800`) | 20–60 KB |

Yani 500 MB me **4,000–8,000 product photos**, ~150 raw photos ke bajaye.

Do cheezein quota bachati hain:

- **Metadata strip** (EXIF/GPS/ICC) — per photo 20–100 KB bachta hai.
- **Unique filenames** (content hash + uuid). Cloudinary `OVERWRITE=True` pe
  hai, to `IMG_1234.jpg` naam ki do uploads ek dusre ko mita deti; unique naam
  isse bachata hai.

---

## 6. Deploy ke baad smoke test

1. `https://srijagannathelectronics.onrender.com/health/` → expect
   `{"status": "ok", "database": "connected", "server": "active"}`
2. `/login/` pe `Admin` / `admin@23456` se login
3. **Products → New Product**, form bharein, photo attach karein, save
4. Product list me thumbnail dikhna chahiye
5. `/shop/` pe image render honi chahiye
6. Cloudinary console me asset `.webp` ho, `products/` ke neeche, ~150 KB se kam
7. Wahi product dobara edit karke **nayi image** daalein — 500 error nahi aana chahiye
