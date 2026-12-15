"""IC Catalogue staff CRUD: chip + inline markings + inline pins.

Regression guard for the bug where the edit form did not render the hidden
`id` field for existing formset rows. Without it Django treated every
existing marking/pin as a brand-new row, the formset failed validation on
the untouched blank extra row, and the edit silently saved nothing.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import IcChip, IcMarking, IcPin


class IcCatalogueCrudTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        U = get_user_model()
        cls.owner = U.objects.create_superuser(
            username='ic_owner', email='ic_owner@example.com',
            password='IcTest#2026',
        )

    def setUp(self):
        self.client.force_login(self.owner)

    def _post_data(self, part_number, markings, pins, chip=None):
        """Build a POST payload the way the browser form actually submits it.

        `markings` / `pins` are lists of dicts; a dict with `id` means an
        existing row, without `id` means a new row.
        """
        data = {
            'part_number': part_number,
            'manufacturer': 'TestCo',
            'category': 'other',
            'package': 'DIP-8',
            'pin_count': '8',
            'summary': '',
            'bench_note': '',
            'datasheet_url': '',
        }
        for prefix, rows in (('markings', markings), ('pins', pins)):
            data[f'{prefix}-TOTAL_FORMS'] = str(len(rows))
            data[f'{prefix}-INITIAL_FORMS'] = str(
                sum(1 for r in rows if r.get('id')))
            data[f'{prefix}-MIN_NUM_FORMS'] = '0'
            data[f'{prefix}-MAX_NUM_FORMS'] = '1000'
            for i, row in enumerate(rows):
                for key, value in row.items():
                    data[f'{prefix}-{i}-{key}'] = str(value)
        return data

    def test_create_saves_chip_with_markings_and_pins(self):
        data = self._post_data(
            'ZZTEST1',
            markings=[{'code': 'ZZ1'}],
            pins=[{'number': '1', 'name': 'VCC', 'function': 'vcc', 'note': 'supply'}],
        )
        resp = self.client.post(reverse('accounting:ic_create'), data)
        self.assertEqual(resp.status_code, 302)

        chip = IcChip.objects.get(norm_part='ZZTEST1')
        self.assertEqual(list(chip.markings.values_list('code', flat=True)), ['ZZ1'])
        self.assertEqual(
            list(chip.pins.values_list('number', 'name', 'function')),
            [(1, 'VCC', 'vcc')],
        )

    def test_edit_form_renders_hidden_id_for_existing_rows(self):
        """The edit form must carry the row's pk so Django updates in place."""
        chip = IcChip.objects.create(part_number='ZZTEST2', pin_count=8)
        marking = IcMarking.objects.create(chip=chip, code='ZZ2')
        pin = IcPin.objects.create(chip=chip, number=1, name='VCC', function='vcc')

        resp = self.client.get(reverse('accounting:ic_edit', args=[chip.pk]))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode('utf-8')
        self.assertIn(f'name="markings-0-id" value="{marking.pk}"', html)
        self.assertIn(f'name="pins-0-id" value="{pin.pk}"', html)

    def test_edit_updates_existing_row_in_place(self):
        chip = IcChip.objects.create(part_number='ZZTEST3', pin_count=8)
        marking = IcMarking.objects.create(chip=chip, code='ZZ3')
        pin = IcPin.objects.create(chip=chip, number=1, name='VCC', function='vcc')

        data = self._post_data(
            'ZZTEST3',
            markings=[{'id': marking.pk, 'code': 'ZZ3X'}],
            pins=[{'id': pin.pk, 'number': '1', 'name': 'VCC',
                   'function': 'vcc', 'note': 'supply'}],
        )
        resp = self.client.post(
            reverse('accounting:ic_edit', args=[chip.pk]), data)
        self.assertEqual(resp.status_code, 302)

        self.assertEqual(
            list(chip.markings.values_list('code', flat=True)), ['ZZ3X'])
        self.assertEqual(chip.markings.count(), 1)
        self.assertEqual(chip.pins.count(), 1)
        self.assertEqual(chip.pins.get().note, 'supply')

    def test_edit_deletes_row_marked_for_deletion(self):
        chip = IcChip.objects.create(part_number='ZZTEST4', pin_count=8)
        keep = IcPin.objects.create(chip=chip, number=1, name='VCC', function='vcc')
        drop = IcPin.objects.create(chip=chip, number=2, name='FB', function='fb')

        data = self._post_data(
            'ZZTEST4',
            markings=[],
            pins=[
                {'id': keep.pk, 'number': '1', 'name': 'VCC', 'function': 'vcc'},
                {'id': drop.pk, 'number': '2', 'name': 'FB', 'function': 'fb',
                 'DELETE': 'on'},
            ],
        )
        resp = self.client.post(
            reverse('accounting:ic_edit', args=[chip.pk]), data)
        self.assertEqual(resp.status_code, 302)

        self.assertEqual(list(chip.pins.values_list('number', flat=True)), [1])

    def test_untouched_blank_extra_row_does_not_block_save(self):
        """The form always renders one blank extra row; leaving it alone is fine."""
        chip = IcChip.objects.create(part_number='ZZTEST5', pin_count=8)
        pin = IcPin.objects.create(chip=chip, number=1, name='VCC', function='vcc')

        data = self._post_data(
            'ZZTEST5',
            markings=[{'code': ''}],
            pins=[
                {'id': pin.pk, 'number': '1', 'name': 'VCC', 'function': 'vcc'},
                {'number': '', 'name': '', 'function': '', 'note': ''},
            ],
        )
        resp = self.client.post(
            reverse('accounting:ic_edit', args=[chip.pk]), data)
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(chip.pins.count(), 1)
