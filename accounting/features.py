# accounting/features.py
"""
Deployable feature switches.

The same codebase ships to different shops. A shop that only does repairs
should not be shown a Shop nav item, a product catalogue, or a blog it will
never write. A shop that does not track vendor repairs should not see that
section either. Rather than fork the project per client, the platform owner
turns a feature off and it disappears completely:

  - the nav item is not rendered
  - the buttons and entry points are not rendered
  - the URL 404s, so typing the address by hand does not reach it either

That last part is the one people forget. Hiding a link is cosmetic; the
view still answers if you know the path. Every feature therefore declares
the URL prefixes it owns, and FeatureGateMiddleware turns those prefixes
into a 404 while the feature is off.

Defaults
--------
Every feature defaults to ON. A deployment that has never opened the
switches page behaves exactly as it did before this module existed, and a
missing row is read as ON rather than OFF -- a database that lost its rows
must not silently blank the site.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Cache key holding the set of enabled feature keys. Cleared by
# FeatureFlag.save()/delete() and by set_enabled().
ENABLED_CACHE_KEY = 'feature_flags_enabled'
ENABLED_CACHE_TTL = 300


@dataclass(frozen=True)
class Feature:
    """One switchable slice of the product.

    key         stable identifier, stored in the database
    label       what the owner sees on the switches page
    description one line explaining what disappears when it is off
    group       section on the switches page
    prefixes    URL prefixes this feature owns; 404'd while disabled
    """

    key: str
    label: str
    description: str
    group: str
    prefixes: tuple = field(default_factory=tuple)


# Order matters: this is the order the switches page renders in.
FEATURES = (
    Feature(
        key='blog',
        label='Blog',
        description='Public blog, article pages and the staff blog editor.',
        group='Public site',
        prefixes=('/blog/',),
    ),
    Feature(
        key='shop',
        label='Shop (public storefront)',
        description='The public /shop/ catalogue where customers browse products.',
        group='Public site',
        prefixes=('/shop/',),
    ),
    Feature(
        key='products',
        label='Product catalogue (staff)',
        description='Staff product and category management.',
        group='Catalogue',
        prefixes=('/products/', '/validate-category-field/'),
    ),
    Feature(
        key='repairs',
        label='Repairs',
        description='Repair jobs, estimates, status tracking and warranty cards.',
        group='Operations',
        prefixes=('/repairs/',),
    ),
    Feature(
        key='vendor_repairs',
        label='Vendor repairs',
        description='Jobs sent out to third-party repair vendors.',
        group='Operations',
        prefixes=('/vendor-repairs/',),
    ),
    Feature(
        key='sales',
        label='Sales and invoices',
        description='Invoices, credit notes and their print / WhatsApp actions.',
        group='Money',
        prefixes=('/sales/', '/credit-notes/'),
    ),
    Feature(
        key='purchases',
        label='Purchases',
        description='Purchase orders, supplier bills and their payments.',
        group='Money',
        prefixes=('/purchases/', '/purchase/'),
    ),
    Feature(
        key='payments',
        label='Payments and UPI claims',
        description='Payment records, reconciliation and customer UPI claims.',
        group='Money',
        prefixes=('/payments/', '/upi-claims/'),
    ),
    Feature(
        key='banking',
        label='Banking and cash book',
        description='Bank accounts, bank transactions and the cash book.',
        group='Money',
        prefixes=('/bank/', '/cash-book/'),
    ),
    Feature(
        key='journals',
        label='Journal entries',
        description='Manual double-entry journals.',
        group='Money',
        prefixes=('/journals/',),
    ),
    Feature(
        key='reports',
        label='Reports',
        description='Sales, purchase, GST, P&L, stock, aging, trial balance, balance sheet.',
        group='Money',
        prefixes=('/reports/',),
    ),
    Feature(
        key='stock',
        label='Stock',
        description='Stock dashboard, adjustments and stock export.',
        group='Catalogue',
        prefixes=('/stock/',),
    ),
    Feature(
        key='order_notes',
        label='Order notes',
        description='Order note slips taken at the counter.',
        group='Operations',
        prefixes=('/order-note/',),
    ),
    Feature(
        key='audit_log',
        label='Audit log',
        description='The change history and its purge controls.',
        group='Administration',
        prefixes=('/audit-log/', '/settings/audit-log/'),
    ),
    Feature(
        key='tool',
        label='Tools',
        description=(
            'Public engineering calculators, the IC marking finder, and the '
            'staff IC catalogue that feeds it.'
        ),
        group='Public site',
        # The IC catalogue is not a separate product: it is the data behind
        # the IC Finder, so it lives and dies with Tools. One switch, both
        # URLs -- /tools/ and the staff /ics/ screens.
        prefixes=('/tools/', '/ics/'),
    ),
)

FEATURES_BY_KEY = {f.key: f for f in FEATURES}


def feature_keys() -> tuple:
    return tuple(f.key for f in FEATURES)


def group_order() -> tuple:
    """Distinct group names, in registry order."""
    seen = []
    for f in FEATURES:
        if f.group not in seen:
            seen.append(f.group)
    return tuple(seen)


# ============================================================
# READING STATE
# ============================================================
def enabled_keys() -> frozenset:
    """The set of enabled keys, cached briefly.

    A key with no row counts as enabled: a fresh database, or one whose
    rows were wiped, must behave like a stock install, not like a site
    with every feature switched off.
    """
    from django.core.cache import cache

    cached = cache.get(ENABLED_CACHE_KEY)
    if cached is not None:
        return cached

    from django.db import DatabaseError

    from .models import FeatureFlag

    try:
        disabled = set(
            FeatureFlag.objects.filter(is_enabled=False).values_list('key', flat=True)
        )
    except DatabaseError:
        # Table not migrated yet (first boot, or a restore in progress).
        # Fail open: a site that shows everything beats a site that 500s.
        return frozenset(feature_keys())

    enabled = frozenset(k for k in feature_keys() if k not in disabled)
    cache.set(ENABLED_CACHE_KEY, enabled, ENABLED_CACHE_TTL)
    return enabled


def is_enabled(key: str) -> bool:
    """True unless the owner explicitly switched this feature off."""
    if key not in FEATURES_BY_KEY:
        # Unknown key: never let a typo hide something.
        return True
    return key in enabled_keys()


def enabled_map() -> dict:
    """{key: bool} for templates. Django resolves `features.blog` off this."""
    current = enabled_keys()
    return {k: (k in current) for k in feature_keys()}


def disabled_prefixes() -> tuple:
    """URL prefixes owned by features that are currently off."""
    current = enabled_keys()
    out = []
    for f in FEATURES:
        if f.key not in current:
            out.extend(f.prefixes)
    return tuple(out)


# ============================================================
# WRITING STATE
# ============================================================
def set_enabled(key: str, enabled: bool):
    """Flip one switch and drop the cache so the next request sees it."""
    from django.core.cache import cache
    from .models import FeatureFlag

    if key not in FEATURES_BY_KEY:
        raise KeyError(f'Unknown feature: {key}')

    flag, _created = FeatureFlag.objects.get_or_create(key=key)
    if flag.is_enabled != bool(enabled):
        flag.is_enabled = bool(enabled)
        flag.save()
    else:
        # Still clear: another process may hold a stale copy.
        clear_cache()


def clear_cache():
    from django.core.cache import cache

    cache.delete(ENABLED_CACHE_KEY)


def reset_all(enabled: bool = True):
    """Bulk set, used by tests and by the switches page's reset action."""
    from .models import FeatureFlag

    for key in feature_keys():
        FeatureFlag.objects.update_or_create(
            key=key, defaults={'is_enabled': bool(enabled)}
        )
    clear_cache()
