# mobile_shop/settings.py
import os
from pathlib import Path
from django.contrib.messages import constants as messages
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent.parent
if getattr(__import__('sys'), 'frozen', False):
    # PyInstaller bundle: templates/static/migrations data-dir
    import sys as _sys
    BASE_DIR = Path(_sys._MEIPASS)

# DEMO_MODE: for the Windows demo exe (6-month trial, local sqlite, no
# secrets/production config). Never ON in production — only the launcher
# sets this env var.
DEMO_MODE = os.getenv('DEMO_MODE', '').strip().lower() == 'true'

SECRET_KEY = os.getenv('DJANGO_SECRET_KEY')
if not SECRET_KEY:
    if DEMO_MODE:
        SECRET_KEY = 'demo-mode-insecure-local-key-do-not-use-in-production'
    else:
        from django.core.exceptions import ImproperlyConfigured
        raise ImproperlyConfigured("DJANGO_SECRET_KEY environment variable is missing!")

DEBUG = os.getenv('DJANGO_DEBUG', 'False').strip().lower() == 'true'

ALLOWED_HOSTS = [
    h.strip()
    for h in os.getenv('DJANGO_ALLOWED_HOSTS', '127.0.0.1,localhost').split(',')
    if h.strip()
]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',
    'cloudinary_storage',
    'cloudinary',
    'django.contrib.sites',
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'honeypot',
    'django_htmx',
    'django_eventstream',
    'django_cleanup.apps.CleanupConfig',
    'anymail',
    'django_ckeditor_5',
    'accounting.apps.AccountingConfig',
]

SITE_ID = 1

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'allauth.account.middleware.AccountMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'django_htmx.middleware.HtmxMiddleware',
    'accounting.middleware.AccessControlMiddleware',
    'accounting.middleware.CustomerPortalGateMiddleware',
]
# Visitors analytics intentionally excluded (user requested): no
# AnalyticsRecordingMiddleware, no visitors URL, no Tech Tools include.

AUTHENTICATION_BACKENDS = [
    'accounting.auth_backends.EmailOrPhoneBackend',
    'allauth.account.auth_backends.AuthenticationBackend',
    'django.contrib.auth.backends.ModelBackend',
]

SESSION_COOKIE_AGE = 1209600
SESSION_COOKIE_HTTPONLY = True
SESSION_SAVE_EVERY_REQUEST = False
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG

# ============================================================
# CACHES — Database-backed (Render free tier + multi-worker safe)
# ============================================================
# LocMemCache is per-process. Gunicorn 2 workers on the Render free tier.
# ...runs it, so to share login rate limiting across workers...
# We are using DatabaseCache (on Supabase Postgres).
# Running `createcachetable` in Build.sh is mandatory.
# ============================================================
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.db.DatabaseCache',
        'LOCATION': 'django_cache_table',
        'TIMEOUT': 300,
        'OPTIONS': {
            'MAX_ENTRIES': 5000,   # Free tier: bounded rows
            'CULL_FREQUENCY': 3,   # Delete 1/3 rows when full
        },
    }
}

ROOT_URLCONF = 'mobile_shop.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'accounting.context_processors.company_profile',
                'accounting.context_processors.navigation_counts',
                'accounting.context_processors.role_flags',
                'accounting.context_processors.feature_flags',
            ],
            'builtins': [
                'accounting.templatetags.math_filters',
            ],
        },
    },
]

WSGI_APPLICATION = 'mobile_shop.wsgi.application'


# ============================================================
# DATABASE CONFIGURATION (Secure – Using Environment Variables)
# ============================================================

import dj_database_url

DATABASE_URL = os.getenv("DATABASE_URL")

# A sqlite:// URL is a local-dev convenience, not a Postgres target. Treat it
# as "no Postgres URL" so it falls through to the sqlite branch below, which
# also applies the WAL/PRAGMA options. Parsing it through dj_database_url with
# ssl_require=True crashed with "unexpected keyword argument 'sslmode'".
if DATABASE_URL and DATABASE_URL.strip().lower().startswith('sqlite'):
    DATABASE_URL = ''

if DATABASE_URL:
    _db_config = dj_database_url.parse(
        DATABASE_URL,
        conn_max_age=600,
        conn_health_checks=True,
        ssl_require=True,
    )

    # Supabase shared transaction pooler (port 6543) does not support
    # prepared statements and cannot safely use PostgreSQL server-side
    # cursors across pooled transactions.
    if str(_db_config.get("PORT")) == "6543":
        _db_config.setdefault("OPTIONS", {})
        _db_config["OPTIONS"]["prepare_threshold"] = None
        _db_config["DISABLE_SERVER_SIDE_CURSORS"] = True

    DATABASES = {"default": _db_config}
else:
    if not DEBUG and not DEMO_MODE:
        # Render sets DATABASE_URL; if it's missing/typo'd we must NOT
        # silently boot on ephemeral SQLite — every write would be lost
        # on restart while the site looks healthy.
        from django.core.exceptions import ImproperlyConfigured
        raise ImproperlyConfigured(
            "DATABASE_URL is not set but DEBUG=False. Refusing to run "
            "production against throwaway SQLite."
        )
    # Local development (and DEMO_MODE: NAME is overridden in the demo
    # block at the bottom of this file to the per-user data dir)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            # With DatabaseCache (CACHES) + concurrent requests,
            # journal_mode=delete gives transient "unable to open database
            # file" errors (Windows journal-file race). WAL + IMMEDIATE
            # eliminates this — Django 5.1 documented config.
            "OPTIONS": {
                "transaction_mode": "IMMEDIATE",
                # temp_store=MEMORY: when the TEMP dir is unusable (git-bash's
                # POSIX-style TEMP causes CANTOPEN in Windows SQLite),
                # statements needing statement-journal/temp files fail
                # deterministically with "unable to open database file".
                # In-memory temp store eliminates this (data volume is small).
                "init_command": (
                    "PRAGMA journal_mode=WAL;"
                    "PRAGMA synchronous=NORMAL;"
                    "PRAGMA temp_store=MEMORY;"
                ),
            },
        }
    }


AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-in'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = 'django.db.models.AutoField'

STATIC_URL = 'static/'
STATICFILES_DIRS = [os.path.join(BASE_DIR, 'static')]
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

# Always define MEDIA_ROOT/MEDIA_URL. Cloudinary ignores them, but any code
# (or template filter) that reads them must not blow up with AttributeError
# when the Cloudinary backend is active — that is what blanked product images.
MEDIA_ROOT = BASE_DIR / 'media'
MEDIA_URL = '/media/'

import cloudinary
cloudinary.config(
    cloud_name=os.getenv('CLOUDINARY_CLOUD_NAME'),
    api_key=os.getenv('CLOUDINARY_API_KEY'),
    api_secret=os.getenv('CLOUDINARY_API_SECRET'),
    secure=True,
)

# ============================================================
# CLOUDINARY STORAGE — allow overwrite of the same filename
# ============================================================
# OVERWRITE=True means two uploads sharing a public_id silently replace each
# other, so accounting/image_processor.py always generates a unique name.
# Uploads are already compressed locally (WebP, ~100 KB) before they reach
# Cloudinary, which is what keeps the 500 MB free tier from filling up.
CLOUDINARY_STORAGE = {
    'CLOUD_NAME': os.getenv('CLOUDINARY_CLOUD_NAME'),
    'API_KEY': os.getenv('CLOUDINARY_API_KEY'),
    'API_SECRET': os.getenv('CLOUDINARY_API_SECRET'),
    'SECURE': True,
    'OVERWRITE': True,
}

if not DEBUG:
    STORAGES = {
        "default": {
            "BACKEND": "cloudinary_storage.storage.MediaCloudinaryStorage",
        },
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"
        },
    }
    MEDIA_URL = ''
else:
    # Development: use Cloudinary when credentials are available so that
    # images restored from production work immediately (production images
    # are stored on Cloudinary, not in the local media/ folder).
    _has_cloudinary = bool(
        os.getenv('CLOUDINARY_CLOUD_NAME')
        and os.getenv('CLOUDINARY_API_KEY')
        and os.getenv('CLOUDINARY_API_SECRET')
    )
    if _has_cloudinary:
        STORAGES = {
            "default": {
                "BACKEND": "cloudinary_storage.storage.MediaCloudinaryStorage",
            },
            "staticfiles": {
                "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
            },
        }
        MEDIA_URL = ''
    else:
        STORAGES = {
            "default": {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
            },
            "staticfiles": {
                "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
            },
        }
        MEDIA_URL = '/media/'
        MEDIA_ROOT = BASE_DIR / 'media'
        
        
# Editor config — sane defaults
CKEDITOR_5_CONFIGS = {
    'default': {
        'toolbar': ['heading', '|', 'bold', 'italic', 'link',
                    'bulletedList', 'numberedList', 'blockQuote', 'imageUpload'],
    },
    'extends': {
        'blockToolbar': ['paragraph', 'heading1', 'heading2', 'heading3',
                         '|', 'bulletedList', 'numberedList'],
        'toolbar': [
            'heading', '|', 'outdent', 'indent', '|',
            'bold', 'italic', 'underline', 'strikethrough', 'code', '|',
            'link', 'bulletedList', 'numberedList', 'todoList',
            'insertTable', 'blockQuote', 'codeBlock', '|',
            'imageUpload', 'mediaEmbed', '|',
            'undo', 'redo', 'sourceEditing',
        ],
        'image': {
            'toolbar': ['imageTextAlternative', 'imageStyle:inline',
                        'imageStyle:block', 'imageStyle:side'],
        },
        'table': {
            'contentToolbar': ['tableColumn', 'tableRow', 'mergeTableCells'],
        },
        'height': '500px',
    },
}
CKEDITOR_5_FILE_STORAGE = "django.core.files.storage.default_storage"
CKEDITOR_5_UPLOAD_FILE_TYPES = ['jpg', 'jpeg', 'png', 'gif', 'webp']

WHITENOISE_MANIFEST_STRICT = False

LOGIN_URL = 'accounting:login'
LOGIN_REDIRECT_URL = 'home'
LOGOUT_REDIRECT_URL = 'home'

ACCOUNT_LOGIN_METHODS = {'username', 'email'}
ACCOUNT_SIGNUP_FIELDS = ['email*', 'password1*', 'password2*']
ACCOUNT_EMAIL_VERIFICATION = 'none'
ACCOUNT_LOGOUT_ON_GET = False
# The ONLY registration entry point is our custom /register/ flow
# (OTP verified). allauth's /accounts/signup/ is 404'd via a shadow route
# in urls.py (this allauth version has no ACCOUNT_ALLOW_SIGN_UP setting).


if not DEBUG:
    # ── TRANSPORT: Brevo HTTPS API if a key is present, else SMTP ──
    # Two separate walls block SMTP from Render:
    #   1. Free web services block ports 25/465/587 (since 2025-09-26).
    #   2. Brevo itself rejects unknown IPs with
    #      "525 5.7.1 Unauthorized IP address" unless the sender IP is
    #      allowlisted in the Brevo account.
    # The HTTPS API on 443 has neither problem: no SMTP port, no IP
    # allowlist. django-anymail is already installed, so when
    # BREVO_API_KEY is set we use it and SMTP is never touched.
    _brevo_api_key = os.getenv('BREVO_API_KEY', '').strip()

    if _brevo_api_key:
        EMAIL_BACKEND = 'anymail.backends.brevo.EmailBackend'
        ANYMAIL = {
            'BREVO_API_KEY': _brevo_api_key,
            # Anymail goes through requests; without this a hung API call
            # blocks a Gunicorn worker indefinitely.
            'REQUESTS_TIMEOUT': int(os.getenv('EMAIL_TIMEOUT', '15')),
        }
    else:
        EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
        EMAIL_HOST = 'smtp-relay.brevo.com'

        # ── PORT 2525, NOT 587 ──────────────────────────────────
        # Render's FREE web services block outbound traffic to SMTP ports
        # 25, 465 and 587. The firewall DROPS the SYN rather than
        # rejecting it, so Django sits in connect() until the socket
        # times out and the OTP silently never leaves the building.
        # Brevo's relay also listens on 2525 with STARTTLS, and 2525 is
        # NOT on Render's block list. Override with EMAIL_PORT if you
        # move to a paid instance type.
        EMAIL_PORT = int(os.getenv('EMAIL_PORT', '2525'))
        EMAIL_USE_TLS = EMAIL_PORT != 465
        EMAIL_USE_SSL = EMAIL_PORT == 465

        # Without a timeout a blocked port hangs a Gunicorn worker for
        # the full TCP timeout on every signup. Fail fast instead.
        EMAIL_TIMEOUT = int(os.getenv('EMAIL_TIMEOUT', '15'))

        EMAIL_HOST_USER = os.getenv('BREVO_HOST_USER', '')
        EMAIL_HOST_PASSWORD = os.getenv('BREVO_SMTP_KEY', '')

    # Sender: if DEFAULT_FROM_EMAIL is set in env, use it; otherwise the
    # Staff Settings company email is used (accounting/utils/company_email.py).
    DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', '')
else:
    # ── LOCAL DEVELOPMENT ──────────────────────────────────────────
    # EMAIL_HOST_PASSWORD is empty in the local .env, so the Gmail
    # backend could never authenticate and every OTP silently failed.
    # If no real local credentials are configured, fall back to the
    # console backend: OTPs are printed to the runserver output, so the
    # register / forgot-password flow is fully testable offline.
    if os.getenv('EMAIL_HOST_USER', '') and os.getenv('EMAIL_HOST_PASSWORD', ''):
        EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
        EMAIL_HOST = 'smtp.gmail.com'
        EMAIL_PORT = 587
        EMAIL_USE_TLS = True
        EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '')
        EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
        DEFAULT_FROM_EMAIL = os.getenv('EMAIL_HOST_USER', '')
    else:
        EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
        DEFAULT_FROM_EMAIL = 'no-reply@localhost'

MESSAGE_TAGS = {
    messages.DEBUG: 'secondary',
    messages.INFO: 'info',
    messages.SUCCESS: 'success',
    messages.WARNING: 'warning',
    messages.ERROR: 'danger',
}

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'simple': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
    'loggers': {
        'django.request': {'handlers': ['console'], 'level': 'ERROR', 'propagate': False},
        'accounting': {'handlers': ['console'], 'level': 'INFO', 'propagate': False},
        'django_eventstream': {'handlers': ['console'], 'level': 'WARNING', 'propagate': False},
        'django.server': {'handlers': ['console'], 'level': 'WARNING', 'propagate': False},
    },
}

if not DEBUG:
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_SSL_REDIRECT = True
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    # Cookies must not travel over plain HTTP in production. Without these
    # two, a session cookie can leak on any http:// request (check --deploy
    # raises security.W004 / W016 for exactly this).
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    X_FRAME_OPTIONS = 'DENY'
    REFERRER_POLICY = 'same-origin'
else:
    X_FRAME_OPTIONS = 'SAMEORIGIN'


HONEYPOT_FIELD_NAME = 'website'
HONEYPOT_VALUE = ''
HONEYPOT_VERIFY = True

DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024   # 10 MB
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
SESSION_EXPIRE_AT_BROWSER_CLOSE = False

CSRF_FAILURE_VIEW = 'accounting.views.error_handlers.csrf_failure'


# If handing this project to someone else: add their domain's origins here,
# or without touching code set the env var
# CSRF_TRUSTED_ORIGINS="https://site1,https://site2" (merged below).
CSRF_TRUSTED_ORIGINS = [
    'https://srijagannathelectronics.onrender.com',
    'https://srijagannathelectronics.in',
    'https://www.srijagannathelectronics.in',
]

# Also allow origins from ENV — future proof
_extra = os.getenv('CSRF_TRUSTED_ORIGINS', '')
if _extra:
    CSRF_TRUSTED_ORIGINS += [o.strip() for o in _extra.split(',') if o.strip()]


# ============================================================
# DEMO_MODE overrides (Windows demo/trial package) — LAST WORD.
# Activated only via the demo launcher's env; DEMO_MODE is never true in
# production. No secrets/SMTP/Cloudinary are used in this mode; all data
# stays under %LOCALAPPDATA%.
# ============================================================
if DEMO_MODE:
    DEMO_PORT = int(os.getenv('DEMO_PORT', '8777'))
    _demo_dir = Path(os.getenv('DEMO_DATA_DIR') or
                     (Path(os.getenv('LOCALAPPDATA', str(Path.home())))
                      / 'A1RepairDemo'))
    _demo_dir.mkdir(parents=True, exist_ok=True)
    DEMO_DATA_DIR = str(_demo_dir)

    DEBUG = False
    ALLOWED_HOSTS = ['127.0.0.1', 'localhost', '[::1]']

    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": str(_demo_dir / 'demo.sqlite3'),
            "OPTIONS": {
                "transaction_mode": "IMMEDIATE",
                "init_command": (
                    "PRAGMA journal_mode=WAL;"
                    "PRAGMA synchronous=NORMAL;"
                    "PRAGMA temp_store=MEMORY;"
                ),
            },
        }
    }

    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        # Local demo: no gzip/manifest compression needed — plain storage keeps
        # collectstatic dependency-light (whitenoise.middleware still serves it).
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
    MEDIA_URL = '/media/'
    MEDIA_ROOT = str(_demo_dir / 'media')
    STATIC_ROOT = str(_demo_dir / 'static')

    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
    SECURE_SSL_REDIRECT = False
    SECURE_HSTS_SECONDS = 0
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_HSTS_PRELOAD = False
    X_FRAME_OPTIONS = 'SAMEORIGIN'

    CSRF_TRUSTED_ORIGINS = [
        f'http://127.0.0.1:{DEMO_PORT}',
        f'http://localhost:{DEMO_PORT}',
    ]

    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
    DEFAULT_FROM_EMAIL = 'demo@localhost'

    # 6-month trial (accounting/demo_trial.py)
    DEMO_TRIAL_DAYS = int(os.getenv('DEMO_TRIAL_DAYS', '180'))
    DEMO_TRIAL_WARN_DAYS = 30
    # Build date + trial + buffer: old builds always expire too
    # (basic guard against clock rollback/bypass).
    DEMO_TRIAL_HARD_DEADLINE = os.getenv(
        'DEMO_TRIAL_HARD_DEADLINE',
        '')  # embedded by the launcher at build time; empty = skip

    MIDDLEWARE.append('accounting.middleware.DemoTrialMiddleware')
