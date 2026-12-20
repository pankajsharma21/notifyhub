from django.core.management.base import BaseCommand

from notifications.services import check_inactive_users


class Command(BaseCommand):
    help = "Evaluate inactive users and fire 1-day / 7-day notification triggers."

    def handle(self, *args, **options):
        summary = check_inactive_users()
        self.stdout.write(
            self.style.SUCCESS(
                f"Inactivity check complete: {summary['inactive_1d']} user(s) for 1-day, "
                f"{summary['inactive_7d']} user(s) for 7-day."
            )
        )
