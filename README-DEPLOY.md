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
| `DJANGO_SECRET_KEY` | `<generate-a-new-one>` |
| `DJANGO_ALLOWED_HOSTS` | `srijagannathelectronics.onrender.com,.onrender.com` |
| `CSRF_TRUSTED_ORIGINS` | `https://srijagannathelectronics.onrender.com` |

`DJANGO_SECRET_KEY` Render dashboard me daalein, repo me nahi. Naya banane ke liye:

```powershell
python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"
```

Ek hi baar banayein aur usi ko rakhein — badalne se existing sessions invalid ho jaate hain.

### Database (Supabase — transaction pooler)

| Key | Value |
|---|---|
| `DATABASE_URL` | `postgresql://postgres.<project-ref>:<db-password>@aws-0-<region>.pooler.supabase.com:6543/postgres` |

**Pooler host, port 6543.** Direct host `db.<project-ref>.supabase.co`
IPv6-only hai aur Render pe resolve nahi hota — verified. Port 6543 transaction
pooler hai jo prepared statements support nahi karta; `settings.py` port 6543
dekh kar unhe khud disable kar deta hai.

### Cloudinary (image storage)

| Key | Value |
|---|---|
| `CLOUDINARY_CLOUD_NAME` | `srmthwd2` |
| `CLOUDINARY_API_KEY` | `<cloudinary-api-key>` |
| `CLOUDINARY_API_SECRET` | `<cloudinary-api-secret>` |

### Superuser (build ke waqt automatically banta hai)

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

> **Sabse pehle: `BREVO_API_KEY` set karein.**
>
> SMTP se OTP bhejne me **do alag deewarein** hain, aur dono Render pe hain:
>
> 1. Render ke **free** web services 26 Sept 2025 se outbound SMTP ports
>    **25, 465 aur 587 block** karte hain. Firewall packet reject nahi karta,
>    **drop** karta hai — Django `connect()` me timeout tak baitha rehta hai.
> 2. Brevo khud unknown IP ko reject karta hai:
>    `525 5.7.1 Unauthorized IP address`. Brevo account me sender IP
>    allowlist karna padta hai, aur Render ke egress IP badalte rehte hain —
>    isliye allowlist karna bandh-gali ka kaam hai.
>
> **HTTPS API (port 443) pe in dono me se koi problem nahi hai** — na SMTP
> port, na IP allowlist. `django-anymail` already installed hai. Jaise hi
> `BREVO_API_KEY` set hoga, `settings.py` khud HTTPS API pe switch ho jaayega
> aur SMTP ko chhuega bhi nahi. Key na ho to wo 2525 SMTP pe fallback karta hai.
>
> Key banane ka tarika: Brevo dashboard > **SMTP & API** > **API Keys** >
> **Generate a new API key** (v3). Wo `xkeysib-` se shuru hoti hai. Ye SMTP
> key (`bsk6...`) se **alag** cheez hai — SMTP key API pe 401 "Key not found"
> deti hai, aur API key SMTP pe 525 deti hai. Dono mix na karein.
>
> Verify karne ke liye Render shell me:
>
> ```
> python manage.py email_diagnose
> ```
>
> Ye backend, config aur transport batata hai. Agar SMTP pe hain to TCP
> reachability (2525/587/465) aur SMTP auth bhi check karta hai, bina mail
> bheje — aur `Unauthorized IP` milne pe seedha batata hai ki API key pe
> shift karna hai. Asli delivery test:
>
> ```
> python manage.py email_diagnose --send aap@email.com
> ```
>
> Paid instance pe SMTP port 587 wapas chalu ho jaayega (port 25 paid pe bhi
> blocked rehta hai) — par API key wala raasta phir bhi behtar hai, kyunki
> IP allowlist ka jhanjhat khatam.

### Rotation notice — ye secrets pehle commit ho chuke hain

Is file me pehle asli values likhi thi, aur wo `eb94301` aur `6e16f0c` commits
me chali gayi thi. Ab is file me sirf placeholders hain, par **git history me
purani values abhi bhi hain**. Repo private hai to risk kam hai, public hai to
turant rotate karein.

Rotate karne ki list, priority order me:

| Kya | Kahan se | Kyun |
|---|---|---|
| Supabase DB password | Supabase → Settings → Database → Reset password | Sabse critical — poora data |
| `DJANGO_SECRET_KEY` | Naya generate karein (upar command) | Isse session/CSRF tokens bante hain |
| Cloudinary API secret | Cloudinary → Settings → Security | Media delete/overwrite ho sakta hai |
| Superuser password | Render shell: `python manage.py changepassword Admin` | Purana password kamzor hai aur history me hai |
| Brevo SMTP key | Brevo → SMTP & API → delete + regenerate | Ab API key use ho rahi hai, iski zarurat nahi |

Har rotate ke baad Render dashboard me nayi value update karein aur service
redeploy karein. History se secrets nikalne ke liye `git filter-repo` chahiye
hota hai — wo alag kaam hai, aur rotate karna usse zyada zaroori hai.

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

`/health/` public hai aur asli `SELECT 1` chalata hai, to **ek request dono ko jaga deti hai**.

> **`/health/` pehle cursor bana ke chhod deta tha** (`connections['default'].cursor()`),
> jo `CONN_MAX_AGE=600` ke saath pooled connection reuse karta hai — koi query
> Postgres tak jaati hi nahi thi. Supabase **queries** count karta hai, open
> socket nahi. Isliye health check hara dikhta tha par database phir bhi pause
> ho jaata tha. Ab `SELECT 1` chalta hai, jo asli round trip force karta hai.

### GitHub Actions (recommended — repo me hi hai)

`.github/workflows/keep-alive.yml` har 10 minute me `/health/` ping karta hai.
Koi third-party account nahi, koi signup nahi — Actions tab me history dikhti hai.

Chalane ke liye:

1. Repo ko GitHub pe push karein (workflow file ke saath).
2. **Settings → Secrets and variables → Actions → Variables** me
   `APP_BASE_URL` add karein (ya workflow file me fallback URL edit kar dein).
3. **Actions** tab → *keep-alive* → **Run workflow** se ek baar manually test karein.

> **Private repo ho to dhyan dein:** 10-minute cron = ~4,320 runs/month, jo
> 2,000 free Actions minutes ko cross kar jaata hai. Us case me cron ko
> `*/14 * * * *` kar dein (Render ka sleep window 15 min hai, to 14 safe hai),
> ya repo public kar dein.

### cron-job.org (backup, free)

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

GitHub Actions already laga hua hai to ye do optional redundancy hain. Ek hi kaafi hai.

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
2. `/login/` pe `Admin` / `<your-superuser-password>` se login
3. **Products → New Product**, form bharein, photo attach karein, save
4. Product list me thumbnail dikhna chahiye
5. `/shop/` pe image render honi chahiye
6. Cloudinary console me asset `.webp` ho, `products/` ke neeche, ~150 KB se kam
7. Wahi product dobara edit karke **nayi image** daalein — 500 error nahi aana chahiye
8. **Staff sidebar** me naye entries dikhne chahiye: Content → Landing Page
   (Services / Testimonials / FAQs), aur System → Chart of Accounts, IC
   Catalogue, Notification Prefs, Audit Log
9. **Chart of Accounts** kholen — group add karein, account add karein,
   delete karein. Sab bina page reload ke hona chahiye (HTMX)
10. **OTP test**: logout karke `/register/` se ek naya email register karein —
    OTP mail aana chahiye. Na aaye to Render shell me
    `python manage.py email_diagnose` chalayein.
11. **Forgot password test**: `/password-reset-otp/` pe wahi email dalein —
    OTP aana chahiye, phir naya password set karke login karein.
    Dono OTP ek hi raaste se jaate hain, to ek chala to dusra bhi chalega.

---

## 7. Staff dashboard — ab admin panel ki zarurat nahi

Pehle ye cheezein sirf `/admin/` me thi. Ab inka apna staff screen hai,
usi HTMX pattern pe jaisa baaki dashboard hai (list swap, modal form,
toast, bina reload).

| Screen | URL | Kya kar sakte hain |
|---|---|---|
| Chart of Accounts | `/accounts/chart/` | Account groups + accounts add/edit/delete, search + filter |
| IC Catalogue | `/ics/` | Part number, package, bench note add/edit/delete, datasheet link |
| Audit Log | `/audit-log/` | Read-only trail, action/user/text filter, pagination |
| Notification Prefs | `/notification-preferences/` | Per-user email toggle + category checkboxes |
| Landing: Services | `/landing/manage/services/` | Pehle se tha, ab sidebar me entry hai |
| Landing: Testimonials | `/landing/manage/testimonials/` | Pehle se tha, ab sidebar me entry hai |
| Landing: FAQs | `/landing/manage/faqs/` | Pehle se tha, ab sidebar me entry hai |

Safety guards jo deliberately daale gaye hain:

- **System accounts delete nahi hote** — ledger sync inhe use karta hai.
  Delete button hi nahi dikhta, aur server side bhi refuse karta hai.
- **Group delete block** ho jaata hai agar usme accounts hain (`on_delete=PROTECT`),
  aur toast me batata hai kitne hain.
- **IC duplicate reject** — `norm_part` pe check, to `UC3842N` aur `uc 3842 n`
  ek hi maane jaate hain.
- **Account delete** ledger entries hone pe block hota hai, toast ke saath.
