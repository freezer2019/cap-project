from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Envoie un e-mail de test avec la configuration Django actuelle.'

    def add_arguments(self, parser):
        parser.add_argument('recipient')

    def handle(self, *args, **options):
        recipient = options['recipient'].strip()
        if '@' not in recipient:
            raise CommandError('Adresse e-mail invalide.')
        send_mail(
            'Test e-mail Cap',
            'La configuration e-mail de Cap fonctionne.',
            settings.DEFAULT_FROM_EMAIL,
            [recipient],
            fail_silently=False,
        )
        self.stdout.write(self.style.SUCCESS(f'E-mail envoyé à {recipient} depuis {settings.DEFAULT_FROM_EMAIL}.'))
