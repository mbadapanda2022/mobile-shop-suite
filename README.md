# Shree Jagannath Mobile & Electronics — Shop & Repair Management

A complete Django application for a mobile/electronics shop: public storefront,
customer portal, repair workflow, and full double-entry accounting — all in one
codebase.

---

## What's inside

| Area | What it does |
|------|--------------|
| **Public storefront** (`/shop/`) | Product catalogue with category sidebar, live HTMX search, stock badges, price sort, pagination, product detail pages, and an enquiry form that lands in staff Messages |
| **Landing site** (`/`) | Company site with services, testimonials, FAQs, blog, repair tracking, and a category-wise product carousel |
| **Repairs** (`/repairs/`) | Full job workflow: intake → estimate → approval → in-progress → completed, with parts, services, warranty cards and printable estimates |
| **Vendor repairs** (`/vendor-repairs/`) | Devices sent to third-party repair vendors, with part-level verification on return |
| **Sales** (`/sales/`) | GST invoices, credit notes, order notes, UPI payment claims, printable documents |
| **Purchases** (`/purchases/`) | Supplier bills with stock-in movements |
| **Payments** (`/payments/`) | Receipts and payments with invoice allocation and advance settlement |
| **Inventory** (`/products/`, `/stock/`) | Products, categories, stock movements, low-stock alerts, adjustments |
| **Accounting** (`/journals/`, `/bank/`, `/cash-book/`) | Double-entry journals, bank accounts, cash book |
| **Reports** (`/reports/`) | Trial balance, P&L, balance sheet, sales/purchase registers, GST, stock, aging |
| **Contacts** (`/contacts/`) | Customers and vendors, statements, portal accounts |
| **Customer portal** (`/customer/`) | Invoices, repairs, payments, statements, profile |
| **Blog** (`/blog/`) | Public blog with staff management screens |
| **System** (`/dashboard/users/`, `/settings/`, `/db-health/`) | Staff/user management, company settings, database health |

---

## Requirements

- Python 3.11+ (developed on 3.13)
- pip
- SQLite (bundled) for development, PostgreSQL for production

---

## Quick start (development)

```bash
# 1. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create your environment file
copy env.example .env          # Windows
# cp env.example .env          # macOS / Linux
# then edit .env and set DJANGO_SECRET_KEY

# 4. Apply migrations and create the cache table
python manage.py migrate
python manage.py createcachetable

# 5. Create an admin login
python manage.py createsuperuser

# 6. Run
python manage.py runserver
```

Open <http://127.0.0.1:8000/> for the public site and
<http://127.0.0.1:8000/dashboard/> for the staff portal.

---

## Environment variables

All configuration is read from `.env` (never committed). See `env.example`.

| Variable | Purpose |
|----------|---------|
| `DJANGO_SECRET_KEY` | **Required in production.** Long random string. |
| `DJANGO_DEBUG` | `True` for development, `False` for production. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hostnames. |
| `DATABASE_URL` | Postgres URL. Omit to use the local SQLite file. |
| `SUPERUSER_EMAIL_ID` / `SUPERUSER_PASSWORD` | Used by the setup script to seed an admin. |
| `CLOUDINARY_URL` | Optional. Media storage; falls back to local `/media/`. |

---

## Project layout

```
MOBILE_SHOP/
├── manage.py
├── requirements.txt
├── env.example              # template for .env
├── build.sh / Procfile      # deployment helpers
├── mobile_shop/             # Django project package (settings, urls, wsgi)
├── accounting/              # the single application
│   ├── models.py            # all domain models
│   ├── forms.py
│   ├── middleware.py        # access control (public / staff / customer)
│   ├── urls.py              # staff + public routes
│   ├── customer_urls.py     # customer portal routes
│   ├── blog_urls.py
│   ├── tracking_urls.py
│   ├── migrations/
│   ├── views/               # one module per feature area
│   ├── templatetags/
│   └── utils/
├── templates/               # all HTML (landing, storefront, staff, customer)
└── static/                  # css, js, vendor assets
```

### Where to find things

- **A page's view** → `accounting/views/<feature>.py`
- **A page's route** → `accounting/urls.py` (staff/public) or `customer_urls.py`
- **A page's HTML** → `templates/<area>/<name>.html`
- **A model** → `accounting/models.py` (grouped by numbered sections)
- **Access rules** → `accounting/middleware.py` (`PUBLIC_URL_NAMES`)

---

## Storefront notes

- Products appear in `/shop/` when `is_active=True` and `is_service=False`.
- Stock badges read `current_stock` live — no manual toggle needed.
- Categories come from **Inventory → Categories** in the staff portal.
- Enquiries create a `ProductEnquiry` row **and** a `ContactMessage`, so staff
  see them under **Messages** with an unread badge.
- Product images are optional (`Product.image`); a placeholder icon is shown
  when none is uploaded.

---

## Production checklist

1. `DJANGO_DEBUG=False` and a real `DJANGO_SECRET_KEY` in `.env`.
2. `DJANGO_ALLOWED_HOSTS` set to your domain(s).
3. `DATABASE_URL` pointing at PostgreSQL.
4. `python manage.py collectstatic --noinput`
5. Run behind Gunicorn (`Procfile`) with a reverse proxy (nginx/Caddy).
6. Serve `/media/` and `/staticfiles/` from the proxy or object storage.
7. Schedule `python manage.py createcachetable` once, and a periodic
   `/db-health/` check.

---

## Tests

```bash
python manage.py test accounting
```

---

## License

Proprietary — © Shree Jagannath Mobile & Electronics.
