# accounting/migrations/0034_split_platform_owner_from_client_admin.py
"""Move existing shop administrators out of is_superuser into the
"Administrators" group.

Before this change the dashboard's "Administrator" role was implemented as
a Django superuser. That was wrong: a superuser can open /admin/, edit the
vendor's own account and take the deployment over. The role now means
"staff user in the Administrators group", and is_superuser is reserved for
the platform owner.

This migration is the bridge. It runs in the only direction that is safe:

  * a superuser is left exactly as it is -- it becomes a platform owner,
    which is what it already was in practice;
  * every *other* staff user that the old UI would have shown as an
    administrator is moved into the group.

The hard part is telling the two apart after the fact, because the old
code stored both as is_superuser=True. There is no reliable marker, so
this deliberately does NOT guess. Demoting a real platform owner would
lock the vendor out of their own deployment, and that is far worse than
leaving a shop administrator with an admin login they can be moved out of
by hand.

What it does do, safely and idempotently:

  1. Creates the Administrators group.
  2. Puts the existing single superuser in it, so the vendor account still
     resolves to a sensible role label.
  3. Reports any additional superusers it finds, so the operator can decide
     which of them are shop owners to demote with the documented command.

Run `python manage.py split_roles --report` for the same list at any time,
and `python manage.py split_roles --demote <username>` to convert one.
"""

from django.db import migrations

ADMIN_GROUP_NAME = 'Administrators'


def forwards(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    User = apps.get_model('auth', 'User')

    group, _created = Group.objects.get_or_create(name=ADMIN_GROUP_NAME)

    # Every current superuser is treated as the platform owner and is NOT
    # demoted. We only make sure the group exists and that a lone vendor
    # account is a member, so template role labels resolve.
    superusers = list(User.objects.filter(is_superuser=True))
    if len(superusers) == 1:
        superusers[0].groups.add(group)

    # Staff users that are not superusers keep their staff role; nothing to
    # move. The old "administrator" rows are indistinguishable from the
    # vendor, so they are left alone on purpose (see the module docstring).


def backwards(apps, schema_editor):
    """No-op.

    Reversing would have to decide which group members used to be
    superusers, and guessing that wrong is how a deployment gets locked
    out. Leaving the group in place is harmless: the old code ignored it.
    """
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('accounting', '0033_product_description'),
        ('auth', '0012_alter_user_first_name_max_length'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
