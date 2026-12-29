import json

from django.core.management.base import BaseCommand

from workout import unified_dataset as ud


class Command(BaseCommand):
    help = 'Build resources/unified/exercises.unified.json from resources/vitalanimations_4k/VA.json.'

    def handle(self, *args, **options):
        records, stats = ud.build()
        ud.write_outputs(records, stats)
        self.stdout.write(self.style.SUCCESS(f'Wrote {ud.UNIFIED_JSON}'))
        self.stdout.write(json.dumps(stats, indent=2))
