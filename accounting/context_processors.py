# accounting/context_processors.py
import re

from django.core.cache import cache
from django.utils import timezone

from .models import CompanyProfile


def _landing_stats(company):
    """Hero/stat-band numbers, derived once per request.

    Years of experience comes from the company name (no model field for it),
    repairs done from the actual RepairJob count, satisfaction/rating from the
    active testimonials. Everything falls back to the previous static numbers
    when the data is missing, so a fresh install looks unchanged.
    Cached 5 min per user to keep the landing page query-light.
    """
    from django.db.models import Avg

    from .models import RepairJob, Testimonial

    cache_key = 'landing_public_stats'
    stats = cache.get(cache_key)
    if stats is not None:
        return stats

    repairs_done = RepairJob.objects.count()

    # Years experience: use a real founding year if the name has one
    # (e.g. "Since 2015"); otherwise keep the historic default of 19+.
    years = 19
    m = re.search(r'(?:since|est\.?|from)\s+(20\d{2}|19\d{2})',
                  (company.name or '').lower())
    if m:
        years = max(1, timezone.localdate().year - int(m.group(1)))

    satisfaction = 99
    rating = 4.9
    t = Testimonial.objects.filter(is_active=True, rating__gt=0).aggregate(
        avg=Avg('rating'))
    if t['avg'] is not None:
        rating = round(float(t['avg']), 1)
        # Map average rating to a percentage for the "satisfaction" chip.
        satisfaction = max(80, min(100, int(round(rating / 5 * 100))))

    stats = {
        'years_experience': f"{years}+",
        'repairs_done': f"{repairs_done:,}+" if repairs_done >= 100 else "9000+",
        'satisfaction': f"{satisfaction}%",
        'avg_rating': f"{rating}",
    }
    cache.set(cache_key, stats, 300)
    return stats


def fix_url(url):
    """Repair malformed Cloudinary URLs (https:/ -> https://).

    Idempotent: only adds the missing slash — already-correct URLs are
    left untouched (the old pattern matched `https://` too and produced
    `https:///`, which browsers cannot resolve).
    """
    if not url:
        return url
    return re.sub(r'^(https?):/([^/])', r'\1://\2', url)


def company_profile(request):
    """
    Expose CompanyProfile to all templates.

    Cached for 5 minutes to avoid a DB hit on every request.
    Cache is invalidated automatically when CompanyProfile is saved
    (see CompanyProfile.save override below if added later).
    """
    company = cache.get('company_profile_singleton')
    if company is None:
        company = CompanyProfile.get_instance()
        cache.set('company_profile_singleton', company, 300)  # 5 min

    logo_url = fix_url(company.logo.url) if company.logo else None
    hero_url = fix_url(company.hero_image.url) if company.hero_image else None
    og_image_url = fix_url(company.og_image.url) if company.og_image else None

    return {
        'company': company,
        'logo_url': logo_url,
        'hero_url': hero_url,
        'og_image_url': og_image_url,
        'landing_stats': _landing_stats(company),
    }


def navigation_counts(request):
    """
    Sidebar/header badge counts, computed once per request (cached 30 s).

    Previously the templates called the filters twice each, adding five
    COUNT queries to every staff page and two more on the 30-second poll.
    """
    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated or not user.is_staff:
        return {}

    cache_key = f'nav_counts_{user.pk}'
    counts = cache.get(cache_key)
    if counts is None:
        from .models import ContactMessage
        counts = {
            'unread_notifications': user.notifications.filter(
                is_read=False).count(),
            'unread_messages': ContactMessage.objects.filter(
                status='new').count(),
        }
        cache.set(cache_key, counts, 30)
    return counts

def role_flags(request):
    """Expose the role predicates to every template.

    Templates used to test `user.is_superuser` directly, which after the
    platform-owner / client-admin split answers the wrong question: a
    client administrator is NOT a superuser, so every `is_superuser` block
    hid the tools they now own, and the vendor's own label still read
    "Admin" in a dashboard they cannot enter.

    One dict, computed once per request, so templates ask the same
    questions the views and middleware ask.
    """
    from .permissions import (
        can_manage_settings,
        can_manage_users,
        is_client_admin,
        is_platform_owner,
        is_staff_member,
        role_label,
    )

    user = getattr(request, 'user', None)
    if not user or not getattr(user, 'is_authenticated', False):
        return {
            'is_platform_owner': False,
            'is_client_admin': False,
            'is_operator': False,
            'can_manage_users': False,
            'can_manage_settings': False,
            'role_label': '',
        }

    return {
        'is_platform_owner': is_platform_owner(user),
        'is_client_admin': is_client_admin(user),
        # Templates used `user.is_staff` to decide "is this an operator?".
        # A superuser created without the staff flag answers False there,
        # which hid the whole dashboard from the deployment account.
        'is_operator': is_staff_member(user),
        'can_manage_users': can_manage_users(user),
        'can_manage_settings': can_manage_settings(user),
        'role_label': role_label(user),
    }


def feature_flags(request):
    """Expose the feature switches to every template as `features`.

    Templates ask `{% if features.blog %}` rather than checking a setting,
    so a nav item, a button and the URL gate all read the same decision.
    Anonymous visitors get the same map: a public page must not advertise
    a feature the owner switched off.
    """
    from .features import enabled_map

    return {'features': enabled_map()}
