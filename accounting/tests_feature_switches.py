# accounting/tests_feature_switches.py
"""
Feature switches: off must mean off.

The point of the feature is not that a nav link disappears. It is that a
shop sold without a blog cannot reach the blog, cannot post to it, and
cannot find it by typing the address. These tests hold that line, and
they hold the other one too: a switch that was never touched must leave
the site exactly as it was.
"""

from django.core.cache import cache
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .features import (
    FEATURES,
    clear_cache,
    enabled_map,
    feature_keys,
    is_enabled,
    reset_all,
    set_enabled,
)
from .models import FeatureFlag
from .tests_user_management import make_client_admin

User = get_user_model()


def make_platform_owner(username='owner', email=None, password='OwnerPass123!'):
    """The vendor account: superuser, so it holds both /admin/ and the
    dashboard. Feature switches are its alone."""
    return User.objects.create_superuser(
        username=username, email=email or f'{username}@example.com',
        password=password)


class FeatureRegistryTests(TestCase):
    def test_every_feature_has_a_key_label_and_prefixes(self):
        for feature in FEATURES:
            self.assertTrue(feature.key)
            self.assertTrue(feature.label)
            self.assertTrue(feature.description)
            self.assertTrue(feature.prefixes, f'{feature.key} owns no URL prefix')

    def test_keys_are_unique(self):
        keys = feature_keys()
        self.assertEqual(len(keys), len(set(keys)))

    def test_prefixes_are_unique_across_features(self):
        seen = {}
        for feature in FEATURES:
            for prefix in feature.prefixes:
                self.assertNotIn(
                    prefix, seen,
                    f'{prefix} claimed by both {seen.get(prefix)} and {feature.key}',
                )
                seen[prefix] = feature.key

    def test_prefixes_are_absolute_and_end_with_a_slash(self):
        for feature in FEATURES:
            for prefix in feature.prefixes:
                self.assertTrue(prefix.startswith('/'), prefix)
                self.assertTrue(prefix.endswith('/'), prefix)


class DefaultStateTests(TestCase):
    def setUp(self):
        # These tests assert on the absence of rows, so they must start
        # from a genuinely empty table and a cold cache.
        FeatureFlag.objects.all().delete()
        cache.clear()

    def tearDown(self):
        FeatureFlag.objects.all().delete()
        cache.clear()

    def test_everything_is_on_with_an_empty_table(self):
        self.assertEqual(FeatureFlag.objects.count(), 0)
        self.assertTrue(all(enabled_map().values()))

    def test_unknown_key_is_treated_as_enabled(self):
        # A typo in a template must not hide a working page.
        self.assertTrue(is_enabled('does_not_exist'))

    def test_a_missing_row_does_not_mean_off(self):
        FeatureFlag.objects.create(key='blog', is_enabled=False)
        clear_cache()
        self.assertFalse(is_enabled('blog'))
        self.assertTrue(is_enabled('shop'))


class ToggleTests(TestCase):
    def setUp(self):
        reset_all(True)
        self.owner = make_platform_owner()

    def test_owner_can_open_the_switches_page(self):
        self.client.force_login(self.owner)
        resp = self.client.get(reverse('accounting:feature_switches'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Feature Switches')

    def test_client_admin_cannot_open_the_switches_page(self):
        admin = make_client_admin('shopadmin')
        self.client.force_login(admin)
        resp = self.client.get(reverse('accounting:feature_switches'))
        self.assertEqual(resp.status_code, 404)

    def test_anonymous_cannot_open_the_switches_page(self):
        resp = self.client.get(reverse('accounting:feature_switches'))
        self.assertIn(resp.status_code, (302, 404))

    def test_owner_can_switch_a_feature_off(self):
        self.client.force_login(self.owner)
        self.client.post(reverse('accounting:feature_switches'), {})
        self.assertFalse(is_enabled('blog'))
        self.assertFalse(is_enabled('shop'))

    def test_owner_can_switch_one_feature_back_on(self):
        self.client.force_login(self.owner)
        self.client.post(reverse('accounting:feature_switches'), {})
        self.client.post(
            reverse('accounting:feature_switches'),
            {'feature_blog': 'on'},
        )
        self.assertTrue(is_enabled('blog'))
        self.assertFalse(is_enabled('shop'))

    def test_switch_survives_a_cache_clear(self):
        set_enabled('blog', False)
        clear_cache()
        self.assertFalse(is_enabled('blog'))
        self.assertTrue(FeatureFlag.objects.get(key='blog').is_enabled is False)


class DisabledFeatureIsUnreachableTests(TestCase):
    """The part that makes 'off' mean off."""

    def setUp(self):
        reset_all(True)
        cache.clear()
        self.owner = make_platform_owner()

    def test_blog_url_404s_for_the_public_when_off(self):
        set_enabled('blog', False)
        resp = self.client.get('/blog/')
        self.assertEqual(resp.status_code, 404)

    def test_blog_url_404s_for_the_owner_too(self):
        set_enabled('blog', False)
        self.client.force_login(self.owner)
        resp = self.client.get('/blog/')
        self.assertEqual(resp.status_code, 404)

    def test_shop_url_404s_when_off(self):
        set_enabled('shop', False)
        self.assertEqual(self.client.get('/shop/').status_code, 404)

    def test_ic_catalogue_404s_when_tools_are_off(self):
        # The IC catalogue is part of Tools, not a switch of its own.
        set_enabled('tool', False)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get('/ics/').status_code, 404)

    def test_tools_404_when_tools_are_off(self):
        set_enabled('tool', False)
        self.assertEqual(self.client.get('/tools/').status_code, 404)

    def test_audit_log_404s_when_off(self):
        set_enabled('audit_log', False)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get('/audit-log/').status_code, 404)

    def test_repairs_404_when_off(self):
        set_enabled('repairs', False)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get('/repairs/').status_code, 404)

    def test_switching_back_on_restores_the_page(self):
        set_enabled('blog', False)
        self.assertEqual(self.client.get('/blog/').status_code, 404)
        set_enabled('blog', True)
        self.assertEqual(self.client.get('/blog/').status_code, 200)

    def test_a_disabled_feature_does_not_break_other_pages(self):
        set_enabled('blog', False)
        self.assertEqual(self.client.get('/').status_code, 200)


class NavigationTests(TestCase):
    def setUp(self):
        reset_all(True)
        cache.clear()
        self.owner = make_platform_owner()

    def test_blog_nav_link_is_hidden_when_off(self):
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(reverse('accounting:dashboard')), 'Blog')
        set_enabled('blog', False)
        body = self.client.get(reverse('accounting:dashboard')).content.decode()
        self.assertNotIn('/blog/staff/manage/', body)

    def test_ic_catalogue_nav_link_is_hidden_when_tools_are_off(self):
        self.client.force_login(self.owner)
        set_enabled('tool', False)
        body = self.client.get(reverse('accounting:dashboard')).content.decode()
        self.assertNotIn('/ics/', body)

    def test_public_header_hides_shop_when_off(self):
        set_enabled('shop', False)
        body = self.client.get('/').content.decode()
        self.assertNotIn('href="/shop/"', body)

    def test_switches_link_is_owner_only(self):
        self.client.force_login(self.owner)
        body = self.client.get(reverse('accounting:dashboard')).content.decode()
        self.assertIn(reverse('accounting:feature_switches'), body)

        admin = make_client_admin('shopadmin2')
        self.client.force_login(admin)
        body = self.client.get(reverse('accounting:dashboard')).content.decode()
        self.assertNotIn(reverse('accounting:feature_switches'), body)
