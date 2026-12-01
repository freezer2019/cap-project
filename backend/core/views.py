import secrets

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMultiAlternatives, send_mail
from django.utils.html import escape
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.utils.encoding import force_bytes, force_str
from django.db.models import Q
from django.http import FileResponse, Http404
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.routers import DefaultRouter
from zoneinfo import ZoneInfo
from .models import Plan, Pin, Bucket, Label, Task, TaskSupport, ChecklistItem, Comment, Attachment, Dependency, DaySelection
from .serializers import UserSerializer, PlanSerializer, BucketSerializer, LabelSerializer, TaskSerializer, TaskSupportSerializer, ChecklistSerializer, CommentSerializer, AttachmentSerializer, DependencySerializer


def visible_plans(user):
    return Plan.objects.filter(Q(owner=user) | Q(members=user)).distinct()


def visible_tasks(user):
    return Task.objects.filter(Q(plan__in=visible_plans(user)) | Q(private_owner=user)).distinct()


@ensure_csrf_cookie
@api_view(['GET'])
@permission_classes([AllowAny])
def csrf_view(request):
    return Response({'ok': True})


@api_view(['POST'])
@permission_classes([AllowAny])
def login_view(request):
    identifier = str(request.data.get('username', '')).strip()
    login_name = User.objects.filter(email__iexact=identifier).values_list('username', flat=True).first() or identifier
    user = authenticate(request, username=login_name, password=request.data.get('password'))
    if not user: return Response({'detail': 'Identifiants invalides.'}, status=400)
    login(request, user)
    return Response(UserSerializer(user).data)


def _send_branded_email(subject, user, intro, action_label=None, action_url=None, closing='À bientôt dans Cap.'):
    safe_name = escape(user.first_name or user.username)
    button = f'<p style="margin:28px 0"><a href="{escape(action_url)}" style="background:#6657d8;color:#fff;text-decoration:none;padding:13px 20px;border-radius:8px;font-weight:700;display:inline-block">{escape(action_label)}</a></p>' if action_label and action_url else ''
    html = f'''<!doctype html><html lang="fr"><body style="margin:0;background:#f4f5fb;font-family:Arial,sans-serif;color:#26344b"><div style="max-width:620px;margin:32px auto;background:#fff;border-radius:16px;overflow:hidden;box-shadow:0 12px 35px rgba(37,49,80,.12)"><div style="background:linear-gradient(135deg,#6657d8,#8b75e8);padding:26px 32px;color:#fff"><div style="font-size:22px;font-weight:800">◆ Cap</div><div style="opacity:.85;font-size:12px;margin-top:5px">PROJETS D’ÉQUIPE</div></div><div style="padding:34px 32px;font-size:15px;line-height:1.65"><p>Bonjour {safe_name},</p><p>{intro}</p>{button}<p style="font-size:13px;color:#758197">{escape(closing)}</p></div><div style="padding:18px 32px;background:#fafaff;color:#9aa5b7;font-size:11px">Cap · Gestion collaborative de projets</div></div></body></html>'''
    text = f"Bonjour {user.first_name or user.username},\n\n{intro}\n\n{action_url or ''}\n\n{closing}"
    message = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [user.email])
    message.attach_alternative(html, 'text/html')
    message.send(fail_silently=False)


def _send_password_email(user, subject='Votre accès Cap'):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = f"{settings.FRONTEND_URL}/#reset-password/{uid}/{token}?username={urlsafe_base64_encode(force_bytes(user.username))}"
    _send_branded_email(subject, user, f"Votre identifiant Cap est <strong>{escape(user.username)}</strong>. Utilisez le bouton ci-dessous pour choisir votre mot de passe.", 'Choisir mon mot de passe', link, 'Ce lien est valable une seule fois.')
    return link


def _send_credentials_email(user, plan_name, temporary_password):
    """Send a fresh temporary password for a plan invitation.

    Existing passwords are hashed and cannot be recovered in plain text.
    """
    login_url = settings.FRONTEND_URL
    intro = (
        f"Votre accès au plan <strong>{escape(plan_name)}</strong> est prêt.<br><br>"
        f"<strong>Nom d’utilisateur :</strong> {escape(user.username)}<br>"
        f"<strong>Mot de passe temporaire :</strong> {escape(temporary_password)}<br><br>"
        "Connectez-vous avec ces informations puis modifiez votre mot de passe depuis votre profil."
    )
    _send_branded_email(
        f"Votre accès à {plan_name} sur Cap",
        user,
        intro,
        'Se connecter à Cap',
        login_url,
        'Pour votre sécurité, changez ce mot de passe après votre première connexion.',
    )


@api_view(['POST'])
def logout_view(request):
    logout(request)
    return Response({'ok': True})


@api_view(['GET', 'PATCH', 'DELETE'])
def me_view(request):
    if request.method == 'PATCH':
        user = request.user
        for field in ('first_name', 'last_name', 'email'):
            if field in request.data:
                setattr(user, field, str(request.data[field]).strip())
        if request.data.get('new_password'):
            if not user.check_password(request.data.get('current_password', '')):
                return Response({'detail': 'Le mot de passe actuel est incorrect.'}, status=400)
            if len(request.data['new_password']) < 8:
                return Response({'detail': 'Le nouveau mot de passe doit contenir au moins 8 caractères.'}, status=400)
            user.set_password(request.data['new_password'])
        user.save()
        return Response(UserSerializer(user).data)
    if request.method == 'DELETE':
        if request.data.get('confirmation') != 'SUPPRIMER':
            return Response({'detail': 'Saisissez SUPPRIMER pour confirmer.'}, status=400)
        user = request.user
        email = user.email
        send_mail('Votre compte Cap a été supprimé', 'Votre compte Cap et vos données personnelles ont été supprimés.', settings.DEFAULT_FROM_EMAIL, [email] if email else [], fail_silently=True)
        Plan.objects.filter(owner=user).delete()
        user.delete()
        logout(request)
        return Response({'ok': True})
    return Response(UserSerializer(request.user).data)


@api_view(['POST'])
@permission_classes([AllowAny])
def password_reset_view(request):
    email = str(request.data.get('email', '')).strip().lower()
    user = User.objects.filter(email__iexact=email).first()
    if user and user.email:
        _send_password_email(user, 'Réinitialisation de votre mot de passe Cap')
    return Response({'detail': 'Si cette adresse existe, un lien de réinitialisation vient d’être envoyé.'})


@api_view(['POST'])
@permission_classes([AllowAny])
def password_reset_confirm_view(request):
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(request.data.get('uid', ''))))
    except Exception:
        user = None
    token = request.data.get('token', '')
    password = request.data.get('password', '')
    if not user or not default_token_generator.check_token(user, token):
        return Response({'detail': 'Le lien de réinitialisation est invalide ou expiré.'}, status=400)
    if len(password) < 8:
        return Response({'detail': 'Le mot de passe doit contenir au moins 8 caractères.'}, status=400)
    user.set_password(password)
    user.save(update_fields=['password'])
    return Response({'ok': True})


@api_view(['GET', 'POST'])
def day_view(request):
    today = timezone.localdate(timezone=ZoneInfo('Europe/Paris'))
    if request.method == 'POST':
        task = visible_tasks(request.user).filter(pk=request.data.get('task')).first()
        if not task: return Response({'detail': 'Tâche introuvable.'}, status=404)
        if request.data.get('selected'):
            DaySelection.objects.get_or_create(user=request.user, task=task, day=today)
        else:
            DaySelection.objects.filter(user=request.user, task=task, day=today).delete()
    selected = list(DaySelection.objects.filter(user=request.user, day=today).values_list('task_id', flat=True))
    tasks = visible_tasks(request.user).filter(status__in=['todo', 'doing']).filter(Q(id__in=selected) | Q(due_date=today, assignees=request.user)).distinct()
    return Response({'tasks': TaskSerializer(tasks, many=True, context={'request': request}).data, 'selected': selected})


@api_view(['GET'])
def my_tasks_view(request):
    tasks = visible_tasks(request.user).filter(Q(assignees=request.user) | Q(private_owner=request.user)).distinct()
    return Response(TaskSerializer(tasks, many=True, context={'request': request}).data)


class UserViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = UserSerializer
    def get_queryset(self):
        return User.objects.all()


class PlanViewSet(viewsets.ModelViewSet):
    serializer_class = PlanSerializer
    def get_queryset(self): return visible_plans(self.request.user).order_by('-created_at')
    def perform_create(self, serializer):
        plan = serializer.save(owner=self.request.user)
        plan.members.add(self.request.user)
        Bucket.objects.create(plan=plan, name='À préparer')
    def perform_destroy(self, instance):
        if instance.owner_id != self.request.user.id: raise __import__('rest_framework').exceptions.PermissionDenied('Seul le propriétaire peut supprimer le plan.')
        instance.delete()
    @action(detail=True, methods=['post'])
    def pin(self, request, pk=None):
        plan = self.get_object()
        pin, created = Pin.objects.get_or_create(plan=plan, user=request.user)
        if not created: pin.delete()
        return Response({'pinned': created})

    @action(detail=True, methods=['post'])
    def invite(self, request, pk=None):
        plan = self.get_object()
        if plan.owner_id != request.user.id:
            return Response({'detail': 'Seul le propriétaire gère les accès.'}, status=403)
        email = str(request.data.get('email', '')).strip().lower()
        first_name = str(request.data.get('first_name', '')).strip()
        last_name = str(request.data.get('last_name', '')).strip()
        if not email or '@' not in email or not first_name:
            return Response({'detail': 'Nom, prénom et adresse e-mail sont requis.'}, status=400)
        user = User.objects.filter(email__iexact=email).first()
        temporary_password = secrets.token_urlsafe(10)
        if not user:
            username = email
            suffix = 2
            while User.objects.filter(username=username).exists():
                username = f"{email.split('@')[0]}{suffix}@{email.split('@', 1)[1]}"; suffix += 1
            user = User.objects.create(username=username, email=email, first_name=first_name, last_name=last_name)
            user.set_password(temporary_password)
            user.save(update_fields=['password'])
        else:
            user.first_name, user.last_name, user.email = first_name, last_name, email
            user.set_password(temporary_password)
            user.save(update_fields=['first_name', 'last_name', 'email', 'password'])
        user.is_active = True
        user.save(update_fields=['is_active'])
        plan.members.add(user)
        try:
            _send_credentials_email(user, plan.name, temporary_password)
            email_sent = True
        except Exception:
            email_sent = False
        payload = UserSerializer(user).data
        payload['email_sent'] = email_sent
        return Response(payload, status=201)

    @action(detail=True, methods=['post'], url_path='remove-member')
    def remove_member(self, request, pk=None):
        plan = self.get_object()
        if plan.owner_id != request.user.id:
            return Response({'detail': 'Seul le propriétaire gère les accès.'}, status=403)
        member = plan.members.filter(pk=request.data.get('user')).first()
        if not member or member.id == plan.owner_id:
            return Response({'detail': 'Membre introuvable ou propriétaire non retirable.'}, status=400)
        plan.members.remove(member)
        still_has_access = Plan.objects.filter(Q(owner=member) | Q(members=member)).exclude(pk=plan.id).exists()
        if not still_has_access:
            member.is_active = False
            member.save(update_fields=['is_active'])
        email_sent = False
        if member.email:
            try:
                _send_branded_email(f"Votre accès à {plan.name} a été retiré", member, f"Votre accès au plan <strong>{escape(plan.name)}</strong> a été retiré. Votre compte reste conservé et pourra être réactivé si vous êtes invité(e) sur un autre projet.", closing='Votre compte Cap n’est pas supprimé.')
                email_sent = True
            except Exception:
                email_sent = False
        return Response({'ok': True, 'email_sent': email_sent})
    @action(detail=True, methods=['get'])
    def statistics(self, request, pk=None):
        plan = self.get_object()
        tasks = list(plan.tasks.prefetch_related('assignees', 'labels'))
        q = request.query_params
        if q.get('search'): tasks = [t for t in tasks if q['search'].lower() in (t.title + ' ' + t.notes).lower()]
        for key in ['bucket', 'priority', 'status', 'label', 'assignee']:
            if q.get(key):
                val = q[key]
                tasks = [t for t in tasks if (str(t.bucket_id) == val if key == 'bucket' else t.priority == val if key == 'priority' else t.chart_status == val if key == 'status' else any(str(x.id) == val for x in t.labels.all()) if key == 'label' else (not t.assignees.exists() if val == 'none' else any(str(x.id) == val for x in t.assignees.all())))]
        if q.get('due_before'): tasks = [t for t in tasks if t.due_date and str(t.due_date) <= q['due_before']]
        if q.get('due_after'): tasks = [t for t in tasks if t.due_date and str(t.due_date) >= q['due_after']]
        statuses = ['todo', 'doing', 'late', 'done']
        count = lambda values: {s: sum(t.chart_status == s for t in values) for s in statuses}
        return Response({'total': len(tasks), 'completed': sum(t.status == 'done' for t in tasks), 'late': sum(t.chart_status == 'late' for t in tasks), 'completion_rate': round(100 * sum(t.status == 'done' for t in tasks) / len(tasks)) if tasks else 0, 'status': count(tasks), 'buckets': [{'id': b.id, 'name': b.name, **count([t for t in tasks if t.bucket_id == b.id])} for b in plan.buckets.all()], 'priorities': [{'key': p, **count([t for t in tasks if t.priority == p])} for p in ['urgent', 'important', 'medium', 'low']], 'members': [{'id': u.id, 'name': u.get_full_name() or u.username, **count([t for t in tasks if u in t.assignees.all()])} for u in plan.members.all()] + [{'id': 'none', 'name': 'Non assignées', **count([t for t in tasks if not t.assignees.exists()])}], 'task_ids': [t.id for t in tasks]})


class ScopedViewSet(viewsets.ModelViewSet):
    def get_plan(self, data):
        plan = visible_plans(self.request.user).filter(pk=data.get('plan')).first()
        if not plan: raise __import__('rest_framework').exceptions.ValidationError({'plan': 'Plan inaccessible.'})
        return plan


class BucketViewSet(ScopedViewSet):
    serializer_class = BucketSerializer
    def get_queryset(self): return Bucket.objects.filter(plan__in=visible_plans(self.request.user))
    def perform_create(self, serializer): serializer.save(plan=self.get_plan(self.request.data))


class LabelViewSet(ScopedViewSet):
    serializer_class = LabelSerializer
    def get_queryset(self): return Label.objects.filter(plan__in=visible_plans(self.request.user))
    def perform_create(self, serializer): serializer.save(plan=self.get_plan(self.request.data))


class TaskViewSet(viewsets.ModelViewSet):
    serializer_class = TaskSerializer
    def get_queryset(self):
        qs = visible_tasks(self.request.user).select_related('plan', 'bucket').prefetch_related('assignees', 'labels', 'checklist', 'comments__author', 'attachments')
        if self.request.query_params.get('plan'): qs = qs.filter(plan_id=self.request.query_params['plan'])
        return qs
    def perform_create(self, serializer):
        if not serializer.validated_data.get('plan'):
            serializer.save(private_owner=self.request.user)
        else: serializer.save()
    @action(detail=False, methods=['post'])
    def reorder(self, request):
        plan = visible_plans(request.user).filter(pk=request.data.get('plan')).first()
        if not plan: return Response({'detail': 'Plan inaccessible.'}, status=404)
        try: ids = [int(x) for x in request.data.get('ids', [])]
        except (TypeError, ValueError): return Response({'detail': 'Ordre invalide.'}, status=400)
        if len(ids) != len(set(ids)) or set(ids) != set(plan.tasks.values_list('id', flat=True)):
            return Response({'detail': 'La liste doit contenir toutes les tâches du plan.'}, status=400)
        from django.db import transaction
        with transaction.atomic():
            for position, task_id in enumerate(ids, 1):
                Task.objects.filter(pk=task_id, plan=plan).update(position=position)
        return Response({'ok': True})
    @action(detail=True, methods=['post'])
    def move(self, request, pk=None):
        task = self.get_object()
        data = {k: v for k, v in request.data.items() if k in ['bucket', 'status', 'priority', 'assignees', 'position', 'start_date', 'due_date']}
        serializer = self.get_serializer(task, data=data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class TaskChildViewSet(viewsets.ModelViewSet):
    def get_queryset(self): return self.model.objects.filter(task__in=visible_tasks(self.request.user))
    def perform_create(self, serializer):
        task = visible_tasks(self.request.user).filter(pk=self.request.data.get('task')).first()
        if not task: raise __import__('rest_framework').exceptions.ValidationError({'task': 'Tâche inaccessible.'})
        serializer.save(task=task)


class ChecklistViewSet(TaskChildViewSet):
    model = ChecklistItem
    serializer_class = ChecklistSerializer


class CommentViewSet(TaskChildViewSet):
    model = Comment
    serializer_class = CommentSerializer
    def perform_create(self, serializer):
        task = visible_tasks(self.request.user).filter(pk=self.request.data.get('task')).first()
        if not task: raise __import__('rest_framework').exceptions.ValidationError({'task': 'Tâche inaccessible.'})
        serializer.save(task=task, author=self.request.user)


class AttachmentViewSet(TaskChildViewSet):
    model = Attachment
    serializer_class = AttachmentSerializer
    @action(detail=True, methods=['get'])
    def download(self, request, pk=None):
        attachment = self.get_object()
        if not attachment.file: raise Http404
        return FileResponse(attachment.file.open('rb'), as_attachment=True, filename=attachment.name)


class DependencyViewSet(viewsets.ModelViewSet):
    serializer_class = DependencySerializer
    def get_queryset(self): return Dependency.objects.filter(predecessor__plan__in=visible_plans(self.request.user))


class TaskSupportViewSet(viewsets.ModelViewSet):
    serializer_class = TaskSupportSerializer
    def get_queryset(self): return TaskSupport.objects.filter(task__in=visible_tasks(self.request.user)).select_related('user', 'task')
    def perform_create(self, serializer):
        task = visible_tasks(self.request.user).filter(pk=self.request.data.get('task')).first()
        if not task: raise __import__('rest_framework').exceptions.ValidationError({'task': 'Tâche inaccessible.'})
        serializer.save(task=task)


router = DefaultRouter()
for name, cls in [('users', UserViewSet), ('plans', PlanViewSet), ('buckets', BucketViewSet), ('labels', LabelViewSet), ('tasks', TaskViewSet), ('supports', TaskSupportViewSet), ('checklist', ChecklistViewSet), ('comments', CommentViewSet), ('attachments', AttachmentViewSet), ('dependencies', DependencyViewSet)]:
    router.register(name, cls, basename=name)
