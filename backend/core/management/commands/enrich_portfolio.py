from datetime import timedelta

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from zoneinfo import ZoneInfo

from core.models import Attachment, ChecklistItem, Comment, Plan, Task, TaskSupport


class Command(BaseCommand):
    help = 'Ajoute des jalons et des détails aux plans de démonstration existants.'

    def add_arguments(self, parser):
        parser.add_argument('username')

    def handle(self, *args, **options):
        owner = User.objects.get(username=options['username'])
        today = timezone.localdate(timezone=ZoneInfo('Europe/Paris'))
        created = 0
        for index, plan in enumerate(Plan.objects.filter(owner=owner).prefetch_related('buckets', 'members')):
            bucket = plan.buckets.order_by('-position', '-id').first()
            if not bucket:
                continue
            milestone, made = plan.tasks.get_or_create(
                title=f'Jalon · Validation {plan.name}',
                defaults={
                    'bucket': bucket,
                    'notes': 'Jalon de pilotage : valider les livrables et décider du passage à l’étape suivante.',
                    'status': 'done' if index % 5 == 0 else 'todo',
                    'priority': 'important',
                    'start_date': today + timedelta(days=index % 7 + 4),
                    'due_date': today + timedelta(days=index % 7 + 4),
                    'position': plan.tasks.count() + 1,
                },
            )
            if made:
                created += 1
                milestone.assignees.add(owner)
            first = plan.tasks.order_by('position', 'id').first()
            if first and not first.checklist.exists():
                for position, text in enumerate(['Préparer les éléments', 'Faire relire par l’équipe', 'Valider la décision'], 1):
                    ChecklistItem.objects.create(task=first, text=text, checked=position == 1, position=position)
            if first and not first.comments.exists():
                Comment.objects.create(task=first, author=owner, body='Point de suivi ajouté lors de la préparation du projet.')
            support_user = plan.members.exclude(pk=owner.pk).first()
            if first and support_user and not first.supports.exists() and support_user not in first.assignees.all():
                TaskSupport.objects.create(task=first, user=support_user, detail='Contribuer à la revue et signaler les points bloquants.')
            if milestone and not milestone.attachments.filter(name='fiche-jalon.txt').exists():
                attachment = Attachment(task=milestone, name='fiche-jalon.txt')
                attachment.file.save('fiche-jalon.txt', ContentFile(f'Jalon de démonstration pour {plan.name}.\n'.encode()), save=True)
        self.stdout.write(self.style.SUCCESS(f'{created} jalons créés et détails vérifiés pour les plans de {owner.username}.'))
