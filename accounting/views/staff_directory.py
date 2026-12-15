# accounting/views/staff_directory.py
"""
Staff screens that previously existed only inside the Django admin.

Why this module exists
----------------------
The staff dashboard sidebar covers the day-to-day work (repairs, sales,
purchases, payments, reports) but several models were reachable only by
logging into /admin/. That is a bad second door: it has its own look, its
own permissions surface, and staff have to be told about it.

This module gives those models the same HTMX treatment the rest of the
dashboard uses — a list partial that swaps in place, a modal form, and a
delete that returns the refreshed list. No page reloads.

Screens:
  - Chart of Accounts  (AccountGroup + Account)
  - IC catalogue       (IcChip)
  - Audit log          (AuditLog, read-only)
  - Notification prefs (NotificationPreference, per signed-in user)
"""

import json
import logging

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.views.decorators.http import require_http_methods, require_POST

from ..forms import (
    AccountForm,
    AccountGroupForm,
    IcChipForm,
    IcMarkingFormSet,
    IcPinFormSet,
    NotificationPreferenceForm,
)
from ..models import (
    Account,
    AccountGroup,
    AuditLog,
    IcChip,
    NotificationPreference,
)
from .utils import is_htmx

logger = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════
# SHARED HELPERS
# ════════════════════════════════════════════════════════════
def _trigger(payload):
    """Build an HX-Trigger header value."""
    return json.dumps(payload)


def _toast(level, message):
    return {'showToast': {'level': level, 'message': message}}


def _list_response(request, template, context, target, toast=None,
                   close_modal=False):
    """Render a list partial back into `target`, optionally with a toast
    and a modal close. This is the shape every create/edit/delete below
    returns, so the HTMX contract stays identical across screens."""
    html = render_to_string(template, context, request=request)
    response = HttpResponse(html)
    response['HX-Retarget'] = target
    response['HX-Reswap'] = 'outerHTML'

    payload = {}
    if toast:
        payload.update(_toast(*toast))
    if close_modal:
        payload['closeModal'] = ''
    if payload:
        response['HX-Trigger'] = _trigger(payload)
    return response


# ════════════════════════════════════════════════════════════
# CHART OF ACCOUNTS — Account Groups
# ════════════════════════════════════════════════════════════
def _group_list_context():
    groups = (
        AccountGroup.objects
        .annotate(account_count=Count('accounts'))
        .order_by('code')
    )
    return {'groups': groups}


@staff_member_required
def account_group_list_partial(request):
    return render(
        request, 'staff/partials/_account_group_list.html',
        _group_list_context(),
    )


@staff_member_required
def account_group_create(request):
    if request.method == 'POST':
        form = AccountGroupForm(request.POST)
        if form.is_valid():
            group = form.save()
            if is_htmx(request):
                return _list_response(
                    request, 'staff/partials/_account_group_list.html',
                    _group_list_context(), '#accountGroupList',
                    toast=('success', f'Group "{group.name}" added.'),
                    close_modal=True,
                )
            messages.success(request, f'Group "{group.name}" added.')
            return redirect('accounting:chart_of_accounts')
    else:
        form = AccountGroupForm()
    return render(request, 'staff/partials/_account_group_form.html', {
        'form': form, 'action': 'Add',
    })


@staff_member_required
def account_group_edit(request, pk):
    group = get_object_or_404(AccountGroup, pk=pk)
    if request.method == 'POST':
        form = AccountGroupForm(request.POST, instance=group)
        if form.is_valid():
            form.save()
            if is_htmx(request):
                return _list_response(
                    request, 'staff/partials/_account_group_list.html',
                    _group_list_context(), '#accountGroupList',
                    toast=('success', f'Group "{group.name}" updated.'),
                    close_modal=True,
                )
            messages.success(request, 'Group updated.')
            return redirect('accounting:chart_of_accounts')
    else:
        form = AccountGroupForm(instance=group)
    return render(request, 'staff/partials/_account_group_form.html', {
        'form': form, 'action': 'Edit', 'group': group,
    })


@staff_member_required
@require_http_methods(['DELETE'])
def account_group_delete(request, pk):
    group = get_object_or_404(AccountGroup, pk=pk)
    # Account.group is on_delete=PROTECT, so deleting a group with accounts
    # raises ProtectedError. Catch it and say something useful instead of
    # letting it 500.
    if group.accounts.exists():
        response = HttpResponse(status=204)
        response['HX-Reswap'] = 'none'
        response['HX-Trigger'] = _trigger(_toast(
            'danger',
            f'"{group.name}" still has {group.accounts.count()} account(s). '
            'Move or delete them first.',
        ))
        return response

    name = group.name
    group.delete()
    if is_htmx(request):
        return _list_response(
            request, 'staff/partials/_account_group_list.html',
            _group_list_context(), '#accountGroupList',
            toast=('success', f'Group "{name}" deleted.'),
        )
    messages.success(request, 'Group deleted.')
    return redirect('accounting:chart_of_accounts')


# ════════════════════════════════════════════════════════════
# CHART OF ACCOUNTS — Accounts
# ════════════════════════════════════════════════════════════
def _account_list_context(request):
    accounts = Account.objects.select_related('group', 'parent').order_by('code')

    q = (request.GET.get('q') or '').strip()
    if q:
        accounts = accounts.filter(Q(code__icontains=q) | Q(name__icontains=q))

    group_id = (request.GET.get('group') or '').strip()
    if group_id.isdigit():
        accounts = accounts.filter(group_id=int(group_id))

    account_type = (request.GET.get('type') or '').strip()
    if account_type:
        accounts = accounts.filter(account_type=account_type)

    return {
        'accounts': accounts,
        'groups': AccountGroup.objects.order_by('code'),
        'account_types': Account.ACCOUNT_TYPES,
        'q': q,
        'selected_group': group_id,
        'selected_type': account_type,
        'total': accounts.count(),
    }


@staff_member_required
def account_list_partial(request):
    return render(
        request, 'staff/partials/_account_list.html',
        _account_list_context(request),
    )


@staff_member_required
def account_create(request):
    if request.method == 'POST':
        form = AccountForm(request.POST)
        if form.is_valid():
            account = form.save()
            if is_htmx(request):
                return _list_response(
                    request, 'staff/partials/_account_list.html',
                    _account_list_context(request), '#accountList',
                    toast=('success', f'Account {account.code} added.'),
                    close_modal=True,
                )
            messages.success(request, f'Account {account.code} added.')
            return redirect('accounting:chart_of_accounts')
    else:
        form = AccountForm()
    return render(request, 'staff/partials/_account_form.html', {
        'form': form, 'action': 'Add',
    })


@staff_member_required
def account_edit(request, pk):
    account = get_object_or_404(Account, pk=pk)
    if request.method == 'POST':
        form = AccountForm(request.POST, instance=account)
        if form.is_valid():
            form.save()
            if is_htmx(request):
                return _list_response(
                    request, 'staff/partials/_account_list.html',
                    _account_list_context(request), '#accountList',
                    toast=('success', f'Account {account.code} updated.'),
                    close_modal=True,
                )
            messages.success(request, 'Account updated.')
            return redirect('accounting:chart_of_accounts')
    else:
        form = AccountForm(instance=account)
    return render(request, 'staff/partials/_account_form.html', {
        'form': form, 'action': 'Edit', 'account': account,
    })


@staff_member_required
@require_http_methods(['DELETE'])
def account_delete(request, pk):
    account = get_object_or_404(Account, pk=pk)

    # System accounts are referenced by the ledger sync; deleting one
    # breaks posting. Refuse, and say why.
    if account.is_system:
        response = HttpResponse(status=204)
        response['HX-Reswap'] = 'none'
        response['HX-Trigger'] = _trigger(_toast(
            'danger',
            f'{account.code} is a system account and cannot be deleted. '
            'Deactivate it instead.',
        ))
        return response

    try:
        label = f'{account.code} — {account.name}'
        account.delete()
    except Exception as exc:
        logger.warning('Account delete blocked: %s', exc)
        response = HttpResponse(status=204)
        response['HX-Reswap'] = 'none'
        response['HX-Trigger'] = _trigger(_toast(
            'danger',
            'This account has ledger entries against it and cannot be '
            'deleted. Deactivate it instead.',
        ))
        return response

    if is_htmx(request):
        return _list_response(
            request, 'staff/partials/_account_list.html',
            _account_list_context(request), '#accountList',
            toast=('success', f'Account {label} deleted.'),
        )
    messages.success(request, 'Account deleted.')
    return redirect('accounting:chart_of_accounts')


# ════════════════════════════════════════════════════════════
# IC CATALOGUE
# ════════════════════════════════════════════════════════════
def _ic_list_context(request):
    chips = IcChip.objects.all().order_by('part_number')

    q = (request.GET.get('q') or '').strip()
    if q:
        chips = chips.filter(
            Q(part_number__icontains=q)
            | Q(norm_part__icontains=q)
            | Q(manufacturer__icontains=q)
            | Q(summary__icontains=q)
        )

    category = (request.GET.get('category') or '').strip()
    if category:
        chips = chips.filter(category=category)

    return {
        'chips': chips,
        'categories': IcChip.CATEGORY_CHOICES,
        'q': q,
        'selected_category': category,
        'total': chips.count(),
    }


@staff_member_required
def ic_list_partial(request):
    return render(
        request, 'staff/partials/_ic_list.html', _ic_list_context(request),
    )


@staff_member_required
def ic_create(request):
    if request.method == 'POST':
        form = IcChipForm(request.POST)
        markings = IcMarkingFormSet(request.POST, prefix='markings')
        pins = IcPinFormSet(request.POST, prefix='pins')
        if form.is_valid() and markings.is_valid() and pins.is_valid():
            with transaction.atomic():
                chip = form.save()
                markings.instance = chip
                markings.save()
                pins.instance = chip
                pins.save()
            if is_htmx(request):
                return _list_response(
                    request, 'staff/partials/_ic_list.html',
                    _ic_list_context(request), '#icList',
                    toast=('success', f'{chip.part_number} added to the catalogue.'),
                    close_modal=True,
                )
            messages.success(request, f'{chip.part_number} added.')
            return redirect('accounting:ic_catalogue')
    else:
        form = IcChipForm()
        markings = IcMarkingFormSet(prefix='markings')
        pins = IcPinFormSet(prefix='pins')
    return render(request, 'staff/partials/_ic_form.html', {
        'form': form, 'markings': markings, 'pins': pins, 'action': 'Add',
    })


@staff_member_required
def ic_edit(request, pk):
    chip = get_object_or_404(IcChip, pk=pk)
    if request.method == 'POST':
        form = IcChipForm(request.POST, instance=chip)
        markings = IcMarkingFormSet(request.POST, instance=chip, prefix='markings')
        pins = IcPinFormSet(request.POST, instance=chip, prefix='pins')
        if form.is_valid() and markings.is_valid() and pins.is_valid():
            with transaction.atomic():
                chip = form.save()
                markings.instance = chip
                markings.save()
                pins.instance = chip
                pins.save()
            if is_htmx(request):
                return _list_response(
                    request, 'staff/partials/_ic_list.html',
                    _ic_list_context(request), '#icList',
                    toast=('success', f'{chip.part_number} updated.'),
                    close_modal=True,
                )
            messages.success(request, 'IC updated.')
            return redirect('accounting:ic_catalogue')
    else:
        form = IcChipForm(instance=chip)
        markings = IcMarkingFormSet(instance=chip, prefix='markings')
        pins = IcPinFormSet(instance=chip, prefix='pins')
    return render(request, 'staff/partials/_ic_form.html', {
        'form': form, 'markings': markings, 'pins': pins,
        'action': 'Edit', 'chip': chip,
    })


@staff_member_required
@require_http_methods(['DELETE'])
def ic_delete(request, pk):
    chip = get_object_or_404(IcChip, pk=pk)
    label = chip.part_number
    chip.delete()
    if is_htmx(request):
        return _list_response(
            request, 'staff/partials/_ic_list.html',
            _ic_list_context(request), '#icList',
            toast=('success', f'{label} removed from the catalogue.'),
        )
    messages.success(request, 'IC deleted.')
    return redirect('accounting:ic_catalogue')


# ════════════════════════════════════════════════════════════
# AUDIT LOG (read-only)
# ════════════════════════════════════════════════════════════
AUDIT_PAGE_SIZE = 50


def _audit_list_context(request):
    logs = AuditLog.objects.select_related('user', 'content_type')

    action = (request.GET.get('action') or '').strip()
    if action:
        logs = logs.filter(action=action)

    user_id = (request.GET.get('user') or '').strip()
    if user_id.isdigit():
        logs = logs.filter(user_id=int(user_id))

    q = (request.GET.get('q') or '').strip()
    if q:
        logs = logs.filter(
            Q(content_type__model__icontains=q)
            | Q(user__username__icontains=q)
            | Q(object_id__icontains=q)
        )

    paginator = Paginator(logs, AUDIT_PAGE_SIZE)
    page = paginator.get_page(request.GET.get('page'))

    return {
        'page_obj': page,
        'logs': page.object_list,
        'actions': AuditLog.ACTION_CHOICES,
        'selected_action': action,
        'selected_user': user_id,
        'q': q,
        'total': paginator.count,
    }


@staff_member_required
def audit_log_list_partial(request):
    return render(
        request, 'staff/partials/_audit_list.html',
        _audit_list_context(request),
    )


# ════════════════════════════════════════════════════════════
# NOTIFICATION PREFERENCES (per signed-in user)
# ════════════════════════════════════════════════════════════
@staff_member_required
def notification_preferences(request):
    prefs, _created = NotificationPreference.objects.get_or_create(
        user=request.user,
    )

    if request.method == 'POST':
        form = NotificationPreferenceForm(request.POST, instance=prefs)
        if form.is_valid():
            form.save()
            if is_htmx(request):
                response = HttpResponse(status=204)
                response['HX-Reswap'] = 'none'
                response['HX-Trigger'] = _trigger(
                    _toast('success', 'Notification preferences saved.')
                )
                return response
            messages.success(request, 'Notification preferences saved.')
            return redirect('accounting:notification_preferences')
    else:
        form = NotificationPreferenceForm(instance=prefs)

    return render(request, 'staff/notification_preferences.html', {
        'form': form,
        'prefs': prefs,
    })


# ============================================================
# FULL-PAGE WRAPPERS for the staff directory screens
# ------------------------------------------------------------
# Each page renders its list partial inside the standard base.html
# shell, so the HTMX swaps and a cold page load produce identical
# markup. Kept separate from the partial views above so the partial
# endpoints stay cheap (no full layout render on every swap).
# ============================================================

@staff_member_required
def chart_of_accounts(request):
    """Chart of Accounts: account groups on top, accounts below."""
    return render(request, 'staff/chart_of_accounts.html', {
        **_group_list_context(),
        **_account_list_context(request),
    })


@staff_member_required
def ic_catalogue(request):
    """IC catalogue used by technicians at the bench."""
    return render(request, 'staff/ic_catalogue.html', _ic_list_context(request))


@staff_member_required
def audit_log(request):
    """Read-only audit trail with filters and pagination."""
    return render(request, 'staff/audit_log.html', _audit_list_context(request))
