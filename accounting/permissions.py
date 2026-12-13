# accounting/permissions.py
"""
Role separation: platform owner vs client administrator vs staff.

This module is the single source of truth for "who is allowed to do what".
Every other place that needs to answer that question must call these
helpers instead of testing `is_superuser` / `is_staff` directly, because
the raw flags no longer mean what they used to.

The four kinds of account
-------------------------
Platform owner      is_superuser=True
    The developer/vendor who built and ships this site. Owns the Django
    admin at /admin/ and also keeps full run of the staff dashboard, so
    the deployment account is never locked out of the shop it runs.

Client administrator    in the "Administrators" group, is_staff=True,
                        is_superuser=False
    The shop owner. Full control of the staff dashboard: every module,
    every setting, every user account except platform owners.

Staff               is_staff=True, is_superuser=False, not an administrator
    Day-to-day operator. Dashboard only, no user management, no settings.

Customer            neither flag
    Portal only.

Why the split exists
--------------------
If the client administrator were a superuser, they could open /admin/,
edit the platform owner's account, reset its password, and take the
account over. From there they could grant themselves the owner's
identity, or delete it and lock the vendor out of their own deployment.

Handing a client the keys to the account that controls the deployment is
not a professional handover. The client gets full control of *their
business data*; the vendor keeps control of *the deployment*. That is the
line this module draws.
"""

ADMIN_GROUP_NAME = 'Administrators'


# ============================================================
# ROLE PREDICATES
# ============================================================
def is_platform_owner(user):
    """The developer/vendor account. Django admin plus the whole dashboard."""
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    return bool(user.is_superuser)


def is_client_admin(user):
    """Shop owner: full staff dashboard, explicitly no Django admin.

    Deliberately NOT cached on the user instance. An earlier version did,
    and it went stale the moment the group changed through another
    instance -- which is exactly what `refresh_from_db()` leaves behind:
    the row says administrator, the cached attribute still says no. The
    cost of asking is one indexed EXISTS on a tiny join table, and the
    middleware plus the role_flags context processor are the only callers
    on a normal page, so correctness is worth more than the query.
    """
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    if user.is_superuser:
        return False
    return user.groups.filter(name=ADMIN_GROUP_NAME).exists()


def is_staff_member(user):
    """Any account allowed into the staff dashboard.

    The platform owner is included on purpose: the deployment account was
    locked out of the dashboard by the first cut of this split, which left
    the vendor unable to reach their own shop without impersonating the
    client. /admin/ is the extra door the owner has, not the only one.
    """
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    return bool(user.is_staff or user.is_superuser)


def can_use_staff_dashboard(user):
    """The dashboard is for staff, client admins and the platform owner."""
    return is_staff_member(user)


def can_use_django_admin(user):
    """/admin/ is the vendor's tool. Nobody else gets in."""
    return is_platform_owner(user)


def can_manage_users(user):
    """Who may open Users & Staff at all."""
    return is_platform_owner(user) or is_client_admin(user)


def can_manage_account(user, target):
    """Who may edit or delete this particular account.

    Platform owners are invisible and untouchable to everyone but
    themselves. This is the guard that stops a client admin from taking
    over the deployment: even if they somehow reach a user-management
    view, a superuser row is not a legal target.
    """
    if is_platform_owner(user):
        return True
    if is_platform_owner(target):
        return False
    return is_client_admin(user)


def can_manage_settings(user):
    """Company settings, numbering, tax config: client admin and above."""
    return is_platform_owner(user) or is_client_admin(user)


# ============================================================
# SINGLE ADMIN ENFORCEMENT
# ============================================================
def get_existing_admin():
    """Return the current admin user if one exists, else None."""
    from django.contrib.auth import get_user_model
    User = get_user_model()
    return User.objects.filter(
        groups__name=ADMIN_GROUP_NAME,
        is_superuser=False
    ).first()


def admin_already_exists():
    """Check if an admin already exists in the system."""
    return get_existing_admin() is not None


def can_become_admin(user):
    """Check if a user can be promoted to admin.
    
    Only allowed if no admin exists yet. Platform owner is excluded.
    """
    if is_platform_owner(user):
        return False
    if is_client_admin(user):
        return True  # Already admin, can stay admin
    return not admin_already_exists()


def can_self_change_role(user):
    """Check if user can change their own role.
    
    Admins cannot demote themselves (shop would lose admin access).
    Platform owners cannot change role through dashboard.
    """
    if is_platform_owner(user):
        return False
    if is_client_admin(user):
        return False  # Admin cannot demote themselves
    return True


def can_self_change_status(user):
    """Check if user can change their own active status.
    
    Users cannot deactivate themselves.
    """
    return False


# ============================================================
# GROUP MAINTENANCE
# ============================================================
def ensure_admin_group():
    """Idempotent: return the Administrators group, creating it if needed."""
    from django.contrib.auth.models import Group
    group, _created = Group.objects.get_or_create(name=ADMIN_GROUP_NAME)
    return group


def set_client_admin(user, enabled=True):
    """Add/remove the Administrators group. Never touches is_superuser."""
    group = ensure_admin_group()
    if enabled:
        user.groups.add(group)
    else:
        user.groups.remove(group)
    # A related manager can hold a prefetched copy of the groups, which
    # would keep answering from the old set. Clearing it makes the next
    # is_client_admin() hit the database instead of a stale copy.
    if 'groups' in getattr(user, '_prefetched_objects_cache', {}):
        del user._prefetched_objects_cache['groups']


def role_label(user):
    """Human label for templates and toasts."""
    if is_platform_owner(user):
        return 'Platform Owner'
    if is_client_admin(user):
        return 'Administrator'
    if getattr(user, 'is_staff', False):
        return 'Staff'
    return 'Customer'


def is_dashboard_user(user):
    """True for anyone the staff dashboard should treat as an operator.

    Templates and the nav use this instead of `user.is_staff`, which is
    False for a superuser created without the staff flag and would hide
    the whole dashboard from the deployment account.
    """
    return is_staff_member(user)
