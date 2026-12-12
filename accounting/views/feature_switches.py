# accounting/views/feature_switches.py
"""
The platform owner's feature-switch page.

One page, one POST, every switch. The owner is the vendor: the person who
deploys this codebase to a shop and decides what that shop was sold. A
repair-only client gets repairs and contacts; a client that also sells
retail gets the shop; a client with no content team gets no blog. Nothing
is deleted, so switching a feature back on restores it whole.

Only the platform owner may open this page. A client administrator runs
the shop, not the product, and must not be able to hide the audit log
from themselves or from the vendor.
"""

import logging

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

from ..features import FEATURES, clear_cache, enabled_map, group_order, set_enabled
from ..permissions import is_platform_owner
from .utils import is_htmx, redirect_to_staff

logger = logging.getLogger(__name__)


def _require_platform_owner(request):
    """404 rather than 403: this page is not advertised to anybody else."""
    if not request.user.is_authenticated or not is_platform_owner(request.user):
        raise Http404


@csrf_protect
@require_http_methods(['GET', 'POST'])
def feature_switches(request):
    _require_platform_owner(request)

    if request.method == 'POST':
        changed = []
        for feature in FEATURES:
            # An unchecked checkbox posts nothing, so absence means "off".
            wanted = request.POST.get(f'feature_{feature.key}') == 'on'
            if enabled_map().get(feature.key) != wanted:
                set_enabled(feature.key, wanted)
                changed.append(f'{feature.label} {"on" if wanted else "off"}')

        clear_cache()
        if changed:
            logger.info(
                "Feature switches changed by %s | %s",
                request.user.username, '; '.join(changed),
            )
            messages.success(
                request, f'{len(changed)} feature(s) updated: ' + ', '.join(changed)
            )
        else:
            messages.info(request, 'No changes.')

        if is_htmx(request):
            return render(request, 'settings/feature_switches_form.html', _context())
        return redirect_to_staff('feature_switches')

    return render(request, 'settings/feature_switches.html', _context())


def _context():
    current = enabled_map()
    groups = []
    for name in group_order():
        groups.append({
            'name': name,
            'features': [
                {'feature': f, 'enabled': current.get(f.key, True)}
                for f in FEATURES if f.group == name
            ],
        })
    return {
        'groups': groups,
        'enabled_count': sum(1 for v in current.values() if v),
        'total_count': len(current),
        # Rendered inside settings/feature_switches.html and swapped by HTMX.
        'form_template': 'settings/feature_switches_form.html',
    }
