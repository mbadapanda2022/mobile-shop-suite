# accounting/management/commands/split_roles.py
"""Inspect and finish the platform-owner / client-admin split.

The role model changed: "Administrator" used to mean is_superuser=True, and
now means "staff user in the Administrators group". is_superuser is the
platform owner (the vendor) and is deliberately locked out of the shop
dashboard.

Existing databases cannot be converted automatically, because the old code
stored the vendor and the shop owner identically. This command shows you
who is who so you can make that call once, by name.

    python manage.py split_roles --report
    python manage.py split_roles --demote shopowner
    python manage.py split_roles --promote counter1
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from accounting.permissions import (
    ADMIN_GROUP_NAME,
    ensure_admin_group,
    is_client_admin,
    role_label,
    set_client_admin,
)

User = get_user_model()


class Command(BaseCommand):
    help = 'Report and adjust platform-owner / administrator / staff roles.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--report', action='store_true',
            help='List every account with its resolved role (default).')
        parser.add_argument(
            '--demote', metavar='USERNAME',
            help='Turn a superuser into a client administrator: clears '
                 'is_superuser/is_staff and adds the Administrators group.')
        parser.add_argument(
            '--promote', metavar='USERNAME',
            help='Add an existing staff user to the Administrators group.')

    def handle(self, *args, **options):
        ensure_admin_group()

        if options['demote']:
            return self._demote(options['demote'])
        if options['promote']:
            return self._promote(options['promote'])
        return self._report()

    # ── report ────────────────────────────────────────────────
    def _report(self):
        superusers = User.objects.filter(is_superuser=True).order_by('username')
        admins = User.objects.filter(
            is_staff=True, is_superuser=False,
            groups__name=ADMIN_GROUP_NAME).distinct().order_by('username')
        staff = User.objects.filter(
            is_staff=True, is_superuser=False,
        ).exclude(groups__name=ADMIN_GROUP_NAME).order_by('username')

        self.stdout.write(self.style.MIGRATE_HEADING(
            'PLATFORM OWNERS  (/admin/ only, no shop dashboard)'))
        if not superusers:
            self.stdout.write('  (none — nobody can open /admin/)')
        for u in superusers:
            self.stdout.write(f'  {u.username:<24} {u.email or "-"}')

        self.stdout.write('')
        self.stdout.write(self.style.MIGRATE_HEADING(
            'CLIENT ADMINISTRATORS  (full dashboard, no /admin/)'))
        if not admins:
            self.stdout.write('  (none — nobody can manage users or settings)')
        for u in admins:
            self.stdout.write(f'  {u.username:<24} {u.email or "-"}')

        self.stdout.write('')
        self.stdout.write(self.style.MIGRATE_HEADING('STAFF  (dashboard only)'))
        if not staff:
            self.stdout.write('  (none)')
        for u in staff:
            self.stdout.write(f'  {u.username:<24} {u.email or "-"}')

        if superusers.count() > 1:
            self.stdout.write('')
            self.stdout.write(self.style.WARNING(
                f'{superusers.count()} platform owners found. If more than '
                'one of these is really a shop owner rather than the vendor, '
                'convert it with:  python manage.py split_roles '
                '--demote <username>'))

    # ── mutations ─────────────────────────────────────────────
    def _demote(self, username):
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            raise CommandError(f'No user named "{username}".')

        if not user.is_superuser:
            raise CommandError(
                f'"{username}" is not a platform owner '
                f'(role: {role_label(user)}). Nothing to demote.')

        # Refuse to remove the last owner: that would leave nobody able to
        # open /admin/ or run deployment-level maintenance.
        remaining = User.objects.filter(
            is_superuser=True, is_active=True).exclude(pk=user.pk).count()
        if remaining == 0:
            raise CommandError(
                'That is the only platform owner. Create another superuser '
                'first, or you will lock yourself out of /admin/.')

        user.is_superuser = False
        user.is_staff = True
        user.save(update_fields=['is_superuser', 'is_staff'])
        set_client_admin(user, True)

        self.stdout.write(self.style.SUCCESS(
            f'"{username}" is now a client administrator: full dashboard, '
            f'no /admin/. Role: {role_label(user)}.'))

    def _promote(self, username):
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            raise CommandError(f'No user named "{username}".')

        if user.is_superuser:
            raise CommandError(
                f'"{username}" is a platform owner, which already outranks '
                'an administrator.')

        if not user.is_staff:
            user.is_staff = True
            user.save(update_fields=['is_staff'])

        set_client_admin(user, True)
        self.stdout.write(self.style.SUCCESS(
            f'"{username}" is now a client administrator. '
            f'Role: {role_label(user)}.'))
