from datetime import timedelta
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from zoneinfo import ZoneInfo
from core.models import Plan, Bucket, Label, Task, ChecklistItem, Dependency, Attachment


class Command(BaseCommand):
    help = 'Crée un plan de démonstration pour le compte indiqué.'
    def add_arguments(self, parser):
        parser.add_argument('username')
    def handle(self, *args, **options):
        owner = User.objects.get(username=options['username'])
        existing = Plan.objects.filter(owner=owner, name='Lancement d’une campagne').first()
        if existing:
            brief = existing.tasks.filter(title='Rédiger le brief').first()
            if brief and not brief.attachments.filter(name='brief-campagne.txt').exists():
                attachment = Attachment(task=brief, name='brief-campagne.txt')
                attachment.file.save('brief-campagne.txt', ContentFile(b'Document de demonstration Cap.\n'), save=True)
            self.stdout.write('La démo existe déjà ; pièce jointe vérifiée.')
            return
        colleagues = []
        for username, first in [('alice.demo', 'Alice'), ('ben.demo', 'Benoît')]:
            user, created = User.objects.get_or_create(username=username, defaults={'first_name': first})
            if created: user.set_unusable_password(); user.save()
            colleagues.append(user)
        plan = Plan.objects.create(name='Lancement d’une campagne', owner=owner)
        plan.members.add(owner, *colleagues)
        buckets = {name: Bucket.objects.create(plan=plan, name=name, position=i) for i, name in enumerate(['Cadrage', 'Rédaction', 'Validation', 'Diffusion'])}
        labels = {name: Label.objects.create(plan=plan, name=name, color=color) for name, color in [('Création', '#7c67de'), ('Web', '#19a596'), ('À arbitrer', '#ec9c42')]}
        today = timezone.localdate(timezone=ZoneInfo('Europe/Paris'))
        def task(title, bucket, status='todo', priority='medium', start=None, due=None, people=(), tags=(), position=0):
            obj = Task.objects.create(plan=plan, bucket=buckets[bucket], title=title, status=status, priority=priority, start_date=today + timedelta(days=start) if start is not None else None, due_date=today + timedelta(days=due) if due is not None else None, position=position)
            obj.assignees.add(*people)
            obj.labels.add(*(labels[x] for x in tags))
            return obj
        task('Définir les objectifs', 'Cadrage', 'done', 'important', -14, -10, [owner], position=1)
        task('Valider le budget', 'Cadrage', 'doing', 'important', -4, 2, [owner, colleagues[0]], tags=['À arbitrer'], position=2)
        brief = task('Rédiger le brief', 'Rédaction', 'doing', 'medium', -2, 3, [colleagues[0]], tags=['Création'], position=3)
        ChecklistItem.objects.create(task=brief, text='Structure', checked=True)
        ChecklistItem.objects.create(task=brief, text='Relecture', checked=False)
        attachment = Attachment(task=brief, name='brief-campagne.txt')
        attachment.file.save('brief-campagne.txt', ContentFile(b'Document de demonstration Cap.\n'), save=True)
        task('Relire le contenu', 'Validation', 'doing', 'urgent', -5, -1, [colleagues[0]], tags=['À arbitrer'], position=4)
        task('Préparer les visuels', 'Rédaction', 'todo', 'important', 1, 5, [colleagues[1]], tags=['Création'], position=5)
        task('Vérifier la landing page', 'Validation', 'todo', 'medium', 4, 7, [owner, colleagues[1]], tags=['Web'], position=6)
        publish = task('Publier la campagne', 'Diffusion', 'todo', 'urgent', 8, 8, [owner], tags=['Web'], position=7)
        task('Suivre les retombées', 'Diffusion', 'todo', 'low', None, None, [], position=8)
        Dependency.objects.create(predecessor=brief, successor=publish)
        self.stdout.write(self.style.SUCCESS(f'Démo créée : plan {plan.id}'))
