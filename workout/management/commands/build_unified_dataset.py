import json

from django.core.management.base import BaseCommand

from workout import unified_dataset as ud


class Command(BaseCommand):
    help = (
        'Build resources/unified/exercises.unified.json from the old dataset, the new '
        'VitalAnimations dataset and the bespoke/planner spreadsheets (plus review CSVs).'
    )

    def handle(self, *args, **options):
        records, review, gaps, dropped, stats = ud.build()
        ud.write_outputs(records, review, gaps, dropped, stats)
        self.stdout.write(self.style.SUCCESS(f'Wrote {ud.UNIFIED_JSON}'))
        self.stdout.write(json.dumps(stats, indent=2))
        self.stdout.write(f'Review files in {ud.OUT_DIR}: match_review.csv, plan_gaps.csv, dropped_duplicates.csv')
