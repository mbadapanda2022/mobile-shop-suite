# The IC catalogue is part of Tools now: one switch, not two.
#
# Any deployment that already has an `ic_catalogue` row keeps it as a
# harmless orphan, but the switches page would no longer show it and the
# row would sit in the table forever. Drop it here. The `tool` row is left
# exactly as it is: if Tools was on, it stays on; if it was off, it stays
# off, and the IC catalogue goes off with it.

from django.db import migrations


def remove_ic_catalogue_flag(apps, schema_editor):
    FeatureFlag = apps.get_model('accounting', 'FeatureFlag')
    FeatureFlag.objects.filter(key='ic_catalogue').delete()


def restore_ic_catalogue_flag(apps, schema_editor):
    # Reverse: put the row back as enabled, matching the old default.
    FeatureFlag = apps.get_model('accounting', 'FeatureFlag')
    FeatureFlag.objects.get_or_create(key='ic_catalogue', defaults={'is_enabled': True})


class Migration(migrations.Migration):

    dependencies = [
        ('accounting', '0035_feature_flags'),
    ]

    operations = [
        migrations.RunPython(remove_ic_catalogue_flag, restore_ic_catalogue_flag),
    ]
