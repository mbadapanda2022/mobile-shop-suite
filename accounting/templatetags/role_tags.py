# accounting/templatetags/role_tags.py
"""Template helpers for the platform-owner / client-admin / staff split.

Templates cannot call Python predicates directly, and testing
`account.is_superuser` in a template answers the wrong question now that a
client administrator is a staff user in the Administrators group rather
than a superuser. These filters route the question through
accounting.permissions so the badge in a table and the rule in a view can
never disagree.
"""

from django import template

from ..permissions import (
    is_client_admin,
    is_platform_owner,
    role_label,
)

register = template.Library()


@register.filter
def role_of(user):
    """Human role label: Platform Owner / Administrator / Staff / Customer."""
    return role_label(user)


@register.filter
def is_owner(user):
    return is_platform_owner(user)


@register.filter
def is_admin(user):
    return is_client_admin(user)


@register.filter
def role_badge_class(user):
    """Bootstrap badge colour that matches the role."""
    if is_platform_owner(user):
        return 'bg-dark'
    if is_client_admin(user):
        return 'bg-primary'
    if getattr(user, 'is_staff', False):
        return 'bg-info'
    return 'bg-secondary'
