from django.apps import AppConfig


class AccountingConfig(AppConfig):
    name = 'accounting'

    def ready(self):
        import accounting.signals
        self._lock_django_admin()

    def _lock_django_admin(self):
        """Restrict /admin/ to platform owners at the AdminSite level.

        AccessControlMiddleware already blocks the URL, but that is one
        layer: a future middleware reorder, a new ASGI entrypoint or a
        direct `admin.site.urls` mount would silently reopen the door.
        Patching has_permission makes the admin site itself refuse, which
        is the layer Django cannot be talked out of.

        `is_staff` is deliberately NOT enough here. A client administrator
        is a staff user, and letting them into /admin/ would let them edit
        the vendor's own account and take the deployment over.
        """
        from django.contrib import admin

        if getattr(admin.site.has_permission, '_owner_only', False):
            return  # already patched (autoreload / double ready())

        def has_permission(request):
            user = getattr(request, 'user', None)
            return bool(user and user.is_authenticated and user.is_superuser)

        has_permission._owner_only = True
        admin.site.has_permission = has_permission
