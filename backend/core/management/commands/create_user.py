from django.core.management.base import BaseCommand, CommandError

from core.models import Facility, User


class Command(BaseCommand):
    help = "Create a user inside an existing facility (e.g. extra regulator staff)."

    def add_arguments(self, parser):
        parser.add_argument("--facility", required=True)
        parser.add_argument("--username", required=True)
        parser.add_argument("--password", required=True)
        parser.add_argument("--role", required=True, choices=[r for r, _ in User.Role.choices])

    def handle(self, *args, **o):
        facility = Facility.objects.filter(name=o["facility"]).first()
        if not facility:
            raise CommandError("Facility not found.")
        if User.objects.filter(username=o["username"]).exists():
            raise CommandError("That username already exists.")
        User.objects.create_user(username=o["username"], password=o["password"],
                                 facility=facility, role=o["role"])
        self.stdout.write("User created.")
