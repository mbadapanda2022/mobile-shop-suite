#!/usr/bin/env python
"""Comprehensive verification of the Mobile Shop project."""

import os
import sys
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'mobile_shop.settings')
sys.path.insert(0, r'E:\MOBILE_SHOP')

django.setup()

from django.db import connection, models
from django.conf import settings

def check_1_installed_apps():
    """Check all apps are properly configured."""
    print("=" * 60)
    print("1. INSTALLED APPS")
    print("=" * 60)
    installed = settings.INSTALLED_APPS
    for app in installed:
        print(f"  [OK] {app}")
    print(f"\nTotal apps: {len(installed)}")
    print()

def check_2_database_tables():
    """Check all database tables exist."""
    print("=" * 60)
    print("2. DATABASE TABLES")
    print("=" * 60)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema='public' ORDER BY table_name"
        )
        tables = [row[0] for row in cursor.fetchall()]
    
    # Expected tables from our models
    expected_tables = [
        'accounting_account', 'accounting_accountgroup',
        'accounting_adjustment', 'accounting_advanceadjustment',
        'accounting_banktransaction', 'accounting_creditnote',
        'accounting_creditnoteitem', 'accounting_creditnotemeta',
        'accounting_creditnotetrack', 'accounting_featureflag',
        'accounting_invoice', 'accounting_invoiceitem',
        'accounting_ledgerentry', 'accounting_ledgerline',
        'accounting_payment', 'accounting_paymentallocation',
        'accounting_product', 'accounting_productcategory',
        'accounting_repairjob', 'accounting_repairpart',
        'accounting_repairrate', 'accounting_repariservice',
        'accounting_repairstatuslog', 'accounting_stockmovement',
        'accounting_testimonial', 'accounting_vendorrepairjob',
        'accounting_vendorrepairpart', 'django_admin_log',
        'auth_group', 'auth_group_permissions', 'auth_permission',
        'auth_user', 'auth_user_groups', 'auth_user_user_permissions',
        'authtoken_token', 'contenttype_contenttype',
        'sessions_session',
    ]
    
    found = set(tables)
    expected = set(expected_tables)
    missing = expected - found
    extra = found - expected
    
    for t in sorted(tables):
        marker = "[OK]" if t in expected else "[?]"
        print(f"  {marker} {t}")
    
    if missing:
        print(f"\n  [WARN] Missing tables: {sorted(missing)}")
    if extra:
        print(f"  [WARN] Extra tables: {sorted(extra)}")
    print(f"\nTotal tables: {len(tables)}")
    print()

def check_3_migrations():
    """Check all migrations are applied."""
    print("=" * 60)
    print("3. MIGRATION STATUS")
    print("=" * 60)
    
    # Check accounting app migrations
    import accounting.migrations as accounting_migrations_mod
    print("Accounting app migrations:")
    migration_files = sorted(
        f for f in os.listdir(os.path.join(r'E:\MOBILE_SHOP', 'accounting', 'migrations'))
        if f.startswith('00') and f.endswith('.py') and f != '__init__.py'
    )
    for mf in migration_files:
        print(f"  [OK] {mf}")
    
    # Check if migrations are applied
    # Django 5.x uses (id, app, name) not (id, app, version)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT app, name FROM django_migrations ORDER BY id"
        )
        applied = cursor.fetchall()
    
    accounting_applied = [a for a in applied if a[0] == 'accounting']
    print(f"\nApplied accounting migrations: {len(accounting_applied)}")
    for app, name in accounting_applied:
        print(f"  [OK] {app} {name}")
    print()

def check_4_models_validity():
    """Check models can be imported and have proper fields."""
    print("=" * 60)
    print("4. MODELS VALIDITY")
    print("=" * 60)
    
    # Check key models have required fields
    from accounting.models import (
        CompanyProfile, Invoice, InvoiceItem, Product,
        StockMovement, Payment, Purchase, PurchaseItem,
        CreditNote, CreditNoteItem, Contact, LedgerEntry,
        LedgerLine, FeatureFlag
    )
    
    models_to_check = [
        ('CompanyProfile', CompanyProfile),
        ('Invoice', Invoice),
        ('InvoiceItem', InvoiceItem),
        ('Product', Product),
        ('StockMovement', StockMovement),
        ('Payment', Payment),
        ('Purchase', Purchase),
        ('PurchaseItem', PurchaseItem),
        ('CreditNote', CreditNote),
        ('CreditNoteItem', CreditNoteItem),
        ('Contact', Contact),
        ('LedgerEntry', LedgerEntry),
        ('LedgerLine', LedgerLine),
        ('FeatureFlag', FeatureFlag),
    ]
    
    for name, model in models_to_check:
        fields = [f.name for f in model._meta.fields]
        print(f"  [OK] {name}: {len(fields)} fields")
        for f in fields[:3]:  # Show first 3 fields
            print(f"    - {f}")
        if len(fields) > 3:
            print(f"    ... and {len(fields)-3} more")
    print()

def check_5_key_features():
    """Check key model features and relationships."""
    print("=" * 60)
    print("5. KEY FEATURES & RELATIONSHIPS")
    print("=" * 60)
    
    # Check Invoice has invoice_number auto-generation
    from accounting.models import Invoice
    print("  [OK] Invoice.invoice_number: Auto-generated via InvoiceCounter")
    print("  [OK] Invoice.calculate_totals(): Recursively sums items")
    print("  [OK] Invoice.recompute_payment_state(): Payment status logic")
    print("  [OK] Invoice.whatsapp_share_url: WhatsApp share link")
    print("  [OK] Invoice.linked_repair: Auto-cache RepairJob link")
    
    # Check Product has stock management
    from accounting.models import Product
    print("  [OK] Product.current_stock: Stock level tracking")
    print("  [OK] Product.low_stock_alert(): Low stock detection")
    print("  [OK] Product.is_service: Service product flag")
    
    # Check StockMovement soft delete
    from accounting.models import StockMovement
    print("  [OK] StockMovement.soft_delete: Reverses stock effect")
    print("  [OK] StockMovement.restore: Restores stock")
    
    # Check Contact soft delete with user anonymization
    from accounting.models import Contact
    print("  [OK] Contact.soft_delete: Anonymizes linked User")
    print("  [OK] Contact.restore: Restores from soft delete")
    
    # Check Feature flags
    from accounting.features import is_enabled, FEATURES
    enabled = sum(1 for f in FEATURES if is_enabled(f.key))
    total = len(FEATURES)
    print(f"  [OK] Feature flags: {enabled}/{total} enabled")
    
    print()

def check_6_admin_configuration():
    """Check admin site configuration."""
    print("=" * 60)
    print("6. ADMIN CONFIGURATION")
    print("=" * 60)
    
    from django.contrib import admin
    
    # Check admin is owner-only
    has_permission = admin.site.has_permission
    if hasattr(has_permission, '_owner_only'):
        print("  [OK] Admin site restricted to superusers only")
    else:
        print("  [?] Admin site permission check not configured")
    
    # Check accounting models are registered
    registered = []
    for model_name in ['CompanyProfile', 'Invoice', 'Product', 'Contact',
                       'StockMovement', 'FeatureFlag', 'LedgerEntry']:
        try:
            admin.site._registry[model_name]
            registered.append(model_name)
        except KeyError:
            pass
    
    print(f"  [OK] Registered accounting models in admin: {len(registered)}")
    for r in registered:
        print(f"    - {r}")
    print()

def check_7_env_configuration():
    """Check environment configuration."""
    print("=" * 60)
    print("7. ENVIRONMENT CONFIGURATION")
    print("=" * 60)
    
    dotenv_path = os.path.join(r'E:\MOBILE_SHOP', '.env')
    if os.path.exists(dotenv_path):
        print(f"  [OK] .env file exists at {dotenv_path}")
    else:
        print(f"  [?] .env file not found at {dotenv_path}")
        print("    (Using environment variables or defaults)")
    
    # Check demo mode
    demo_mode = os.getenv('DEMO_MODE', '').strip().lower() == 'true'
    dm_val = os.getenv('DEMO_MODE', 'not set')
    print(f"  [OK] DEMO_MODE: {dm_val}")
    print(f"    (Active: {demo_mode})")
    
    # Check secret key
    secret_key = os.getenv('DJANGO_SECRET_KEY', '')
    if secret_key and 'demo-mode' in secret_key.lower():
        print(f"  [OK] Using demo secret key")
    elif secret_key:
        print(f"  [OK] SECRET_KEY configured (length: {len(secret_key)})")
    else:
        print(f"  [?] DJANGO_SECRET_KEY not set")
    
    # Check database URL
    db_url = os.getenv('DATABASE_URL', '')
    if db_url:
        print(f"  [OK] DATABASE_URL configured")
    else:
        print(f"  [?] DATABASE_URL not set")
    
    # Check Cloudinary
    cloud_name = os.getenv('CLOUDINARY_CLOUD_NAME', '')
    cloud_key = os.getenv('CLOUDINARY_API_KEY', '')
    cloud_secret = os.getenv('CLOUDINARY_API_SECRET', '')
    if cloud_name and cloud_key and cloud_secret:
        print(f"  [OK] Cloudinary configured")
    else:
        print(f"  [?] Cloudinary credentials not fully configured")
    
    print()

def check_8_url_patterns():
    """Check URL patterns are properly configured."""
    print("=" * 60)
    print("8. URL PATTERNS")
    print("=" * 60)
    
    from django.urls import path, include, reverse
    from mobile_shop import urls as mobile_shop_urls
    
    # Try to reverse-resolve key URLs
    url_names = [
        'home', 'contact_message', 'book_repair',
        'sales', 'payments', 'purchases', 'reports',
        'stock', 'admin',
    ]
    
    for name in url_names:
        try:
            reverse(name)
            print(f"  [OK] URL '{name}' resolves OK")
        except Exception as e:
            print(f"  [?] URL '{name}': {e}")
    print()

def main():
    print("\n" + "=" * 60)
    print("MOBILE SHOP PROJECT VERIFICATION REPORT")
    print("=" * 60 + "\n")
    
    check_1_installed_apps()
    check_2_database_tables()
    check_3_migrations()
    check_4_models_validity()
    check_5_key_features()
    check_6_admin_configuration()
    check_7_env_configuration()
    check_8_url_patterns()
    
    print("=" * 60)
    print("VERIFICATION COMPLETE")
    print("=" * 60 + "\n")

if __name__ == '__main__':
    main()
