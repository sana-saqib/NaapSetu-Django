"""Isolated test database for unmanaged application tables."""

from django.core.management.utils import get_random_secret_key
from django.test.runner import DiscoverRunner

from .settings import *  # noqa: F403
from .settings import BASE_DIR

SECRET_KEY = get_random_secret_key()
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}

TEST_RUNNER = "config.test_settings.LegacyRunner"


class LegacyRunner(DiscoverRunner):
    def setup_databases(self, **kwargs):
        from django.apps import apps
        from django.db import connection

        config = super().setup_databases(**kwargs)
        assert connection.vendor == "sqlite" and connection.creation.is_in_memory_db(
            connection.settings_dict["NAME"]
        )
        with connection.schema_editor() as editor:
            for model in apps.get_app_config("legacy").get_models():
                editor.create_model(model)
            editor.execute((BASE_DIR / "accounts/fixtures/activity.sql").read_text())
        return config
