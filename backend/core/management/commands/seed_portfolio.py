from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone
from zoneinfo import ZoneInfo

from core.models import Bucket, Dependency, Label, Plan, Task, ChecklistItem


class Command(BaseCommand):
    help = 'Crée dix plans de démonstration réalistes pour un propriétaire.'

    projects = [
        ('Refonte du site web', ['Cadrage', 'UX/UI', 'Développement', 'Mise en ligne']),
        ('Lancement campagne Q1', ['Stratégie', 'Création', 'Validation', 'Diffusion']),
        ('Onboarding nouveaux clients', ['Préparation', 'Formation', 'Suivi', 'Bilan']),
        ('Migration CRM', ['Audit', 'Paramétrage', 'Import', 'Adoption']),
        ('Préparation salon professionnel', ['Logistique', 'Communication', 'Stand', 'Post-événement']),
        ('Roadmap produit 2027', ['Recherche', 'Priorisation', 'Planification', 'Communication']),
        ('Audit sécurité interne', ['Périmètre', 'Contrôles', 'Remédiation', 'Rapport']),
        ('Newsletter mensuelle', ['Sujet', 'Rédaction', 'Relecture', 'Envoi']),
        ('Programme qualité', ['Diagnostic', 'Actions', 'Mesure', 'Amélioration']),
        ('Budget prévisionnel', ['Hypothèses', 'Consolidation', 'Arbitrage', 'Présentation']),
        ('Plan de recrutement', ['Besoins', 'Sourcing', 'Entretiens', 'Intégration']),
        ('Refonte de l’espace client', ['Analyse', 'Conception', 'Développement', 'Déploiement']),
        ('Application mobile interne', ['Cadrage', 'Prototype', 'Tests', 'Publication']),
        ('Déploiement CRM commercial', ['Préparation', 'Configuration', 'Formation', 'Bilan']),
        ('Plan de communication annuel', ['Objectifs', 'Messages', 'Canaux', 'Mesure']),
        ('Lancement offre premium', ['Étude', 'Tarification', 'Production', 'Commercialisation']),
        ('Amélioration support client', ['Diagnostic', 'Processus', 'Outils', 'Suivi']),
        ('Mise en conformité RGPD', ['Cartographie', 'Analyse', 'Actions', 'Contrôle']),
        ('Réduction des coûts cloud', ['Mesure', 'Optimisation', 'Automatisation', 'Validation']),
        ('Refonte identité visuelle', ['Positionnement', 'Direction artistique', 'Déclinaisons', 'Livraison']),
        ('Programme partenaires', ['Ciblage', 'Prospection', 'Accords', 'Animation']),
        ('Académie interne', ['Programme', 'Contenus', 'Sessions', 'Évaluation']),
        ('Migration messagerie', ['Inventaire', 'Préparation', 'Migration', 'Accompagnement']),
        ('Plan de continuité', ['Risques', 'Scénarios', 'Exercices', 'Mise à jour']),
        ('Automatisation facturation', ['Besoins', 'Règles', 'Intégration', 'Recette']),
        ('Baromètre satisfaction', ['Questionnaire', 'Collecte', 'Analyse', 'Restitution']),
        ('Optimisation SEO', ['Audit', 'Technique', 'Contenus', 'Suivi']),
        ('Refonte espace documentaire', ['Arborescence', 'Nettoyage', 'Migration', 'Adoption']),
        ('Préparation comité stratégique', ['Données', 'Scénarios', 'Arbitrages', 'Présentation']),
        ('Ouverture nouveau marché', ['Recherche', 'Réglementation', 'Pilote', 'Développement']),
        ('Modernisation infrastructure', ['Architecture', 'Capacité', 'Travaux', 'Bascule']),
        ('Programme accessibilité', ['Audit', 'Priorités', 'Corrections', 'Certification']),
        ('Refonte processus achats', ['Cartographie', 'Consultation', 'Sélection', 'Déploiement']),
        ('Événement clients annuel', ['Concept', 'Invitations', 'Logistique', 'Bilan']),
        ('Catalogue de services', ['Inventaire', 'Offres', 'Tarifs', 'Publication']),
        ('Qualité des données', ['Diagnostic', 'Règles', 'Nettoyage', 'Gouvernance']),
        ('Plan de tests produit', ['Périmètre', 'Scénarios', 'Exécution', 'Rapport']),
        ('Veille concurrentielle', ['Sources', 'Collecte', 'Synthèse', 'Diffusion']),
        ('Programme sobriété numérique', ['Mesure', 'Sensibilisation', 'Actions', 'Bilan']),
        ('Refonte onboarding utilisateur', ['Parcours', 'Contenus', 'Expérimentation', 'Optimisation']),
    ]

    def handle(self, *args, **options):
        owner_name = options['username']
        owner = User.objects.get(username=owner_name)
        colleagues = []
        for username, first, last, email in [
            ('alice.cap', 'Alice', 'Martin', 'alice.cap@example.com'),
            ('benoit.cap', 'Benoît', 'Durand', 'benoit.cap@example.com'),
            ('claire.cap', 'Claire', 'Robert', 'claire.cap@example.com'),
        ]:
            user, created = User.objects.get_or_create(username=username, defaults={'first_name': first, 'last_name': last, 'email': email})
            if created:
                user.set_unusable_password(); user.save()
            colleagues.append(user)

        today = timezone.localdate(timezone=ZoneInfo('Europe/Paris'))
        created_count = 0
        for project_index, (name, bucket_names) in enumerate(self.projects):
            plan, created = Plan.objects.get_or_create(name=name, owner=owner)
            if not created:
                continue
            created_count += 1
            plan.members.add(owner, *colleagues)
            buckets = [Bucket.objects.create(plan=plan, name=bucket_name, position=i) for i, bucket_name in enumerate(bucket_names)]
            labels = [Label.objects.create(plan=plan, name=label_name, color=color) for label_name, color in [('Client', '#4b84de'), ('Interne', '#7c67de'), ('À risque', '#e35f67')]]
            tasks = []
            for task_index in range(8):
                status = 'done' if task_index in (0, 6) else 'doing' if task_index in (2, 4) else 'todo'
                priority = 'urgent' if task_index == 3 else 'important' if task_index in (1, 5) else 'medium'
                start_offset = task_index * 2 - 5
                due_offset = start_offset + (2 if task_index % 3 else 1)
                task = Task.objects.create(
                    plan=plan,
                    bucket=buckets[task_index % len(buckets)],
                    title=f'{name} · {("Cadrer le besoin", "Préparer les livrables", "Réaliser la tâche", "Valider le résultat", "Coordonner les parties prenantes", "Documenter l’avancement", "Partager le bilan", "Planifier la suite")[task_index]}',
                    status=status,
                    priority=priority,
                    start_date=today + timedelta(days=start_offset),
                    due_date=today + timedelta(days=due_offset),
                    position=task_index + 1,
                )
                task.assignees.add(owner if task_index % 4 == 0 else colleagues[(task_index + project_index) % len(colleagues)])
                if task_index == 5:
                    task.assignees.add(colleagues[(project_index + 1) % len(colleagues)])
                task.labels.add(labels[task_index % len(labels)])
                if task_index == 2:
                    ChecklistItem.objects.create(task=task, text='Préparer les éléments', checked=True, position=1)
                    ChecklistItem.objects.create(task=task, text='Faire valider', checked=False, position=2)
                tasks.append(task)
            Dependency.objects.create(predecessor=tasks[1], successor=tasks[3])
            Dependency.objects.create(predecessor=tasks[3], successor=tasks[6])
        self.stdout.write(self.style.SUCCESS(f'{created_count} plans créés, avec 8 tâches par plan.'))

    def add_arguments(self, parser):
        parser.add_argument('username')
