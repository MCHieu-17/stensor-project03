from django.core.management.base import BaseCommand

from org import registry


class Command(BaseCommand):
    help = "Register configured agent services and mirror their manifests."

    def handle(self, *args, **options):
        for slug, error in registry.sync_all().items():
            self.stdout.write(f"{slug}: {error or 'ok'}")
