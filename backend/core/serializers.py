from django.contrib.auth.models import User
from rest_framework import serializers
from .models import Plan, Bucket, Label, Task, TaskSupport, ChecklistItem, Comment, Attachment, Dependency


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'email']


class BucketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bucket
        fields = ['id', 'plan', 'name', 'position']
    def validate_plan(self, value):
        if self.instance and value.id != self.instance.plan_id:
            raise serializers.ValidationError('Le plan ne peut pas changer.')
        return value


class LabelSerializer(serializers.ModelSerializer):
    class Meta:
        model = Label
        fields = ['id', 'plan', 'name', 'color']
    def validate_plan(self, value):
        if self.instance and value.id != self.instance.plan_id:
            raise serializers.ValidationError('Le plan ne peut pas changer.')
        return value


class PlanSerializer(serializers.ModelSerializer):
    owner_detail = UserSerializer(source='owner', read_only=True)
    member_details = UserSerializer(source='members', many=True, read_only=True)
    buckets = BucketSerializer(many=True, read_only=True)
    labels = LabelSerializer(many=True, read_only=True)
    pinned = serializers.SerializerMethodField()
    class Meta:
        model = Plan
        fields = ['id', 'name', 'owner', 'owner_detail', 'members', 'member_details', 'buckets', 'labels', 'pinned', 'created_at']
        read_only_fields = ['owner', 'created_at']
    def get_pinned(self, obj):
        return obj.pin_set.filter(user=self.context['request'].user).exists()
    def validate_members(self, members):
        if self.instance and self.instance.owner_id != self.context['request'].user.id:
            raise serializers.ValidationError('Seul le propriétaire gère les accès.')
        return members


class ChecklistSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChecklistItem
        fields = ['id', 'task', 'text', 'checked', 'position']
    def validate_task(self, value):
        if self.instance and value.id != self.instance.task_id:
            raise serializers.ValidationError('La tâche ne peut pas changer.')
        return value


class CommentSerializer(serializers.ModelSerializer):
    author_detail = UserSerializer(source='author', read_only=True)
    class Meta:
        model = Comment
        fields = ['id', 'task', 'author', 'author_detail', 'body', 'created_at']
        read_only_fields = ['author', 'created_at']
    def validate_task(self, value):
        if self.instance and value.id != self.instance.task_id:
            raise serializers.ValidationError('La tâche ne peut pas changer.')
        return value


class AttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attachment
        fields = ['id', 'task', 'name', 'file', 'url', 'created_at']
        read_only_fields = ['created_at']
    def validate(self, data):
        if not data.get('file') and not data.get('url'):
            raise serializers.ValidationError('Ajoutez un fichier ou un lien.')
        return data
    def validate_task(self, value):
        if self.instance and value.id != self.instance.task_id:
            raise serializers.ValidationError('La tâche ne peut pas changer.')
        return value


class TaskSerializer(serializers.ModelSerializer):
    assignee_details = UserSerializer(source='assignees', many=True, read_only=True)
    supports = serializers.SerializerMethodField()
    label_details = LabelSerializer(source='labels', many=True, read_only=True)
    checklist = ChecklistSerializer(many=True, read_only=True)
    comments = CommentSerializer(many=True, read_only=True)
    attachments = AttachmentSerializer(many=True, read_only=True)
    chart_status = serializers.CharField(read_only=True)
    plan_name = serializers.CharField(source='plan.name', read_only=True)
    class Meta:
        model = Task
        fields = ['id', 'plan', 'plan_name', 'private_owner', 'bucket', 'title', 'notes', 'status', 'chart_status', 'priority', 'assignees', 'assignee_details', 'supports', 'labels', 'label_details', 'start_date', 'due_date', 'completed_at', 'position', 'checklist', 'comments', 'attachments', 'created_at', 'updated_at']
        read_only_fields = ['private_owner', 'completed_at', 'created_at', 'updated_at']
    def validate(self, data):
        plan = data.get('plan', self.instance.plan if self.instance else None)
        owner = self.context['request'].user
        if self.instance and plan != self.instance.plan:
            raise serializers.ValidationError('Le plan d’une tâche ne peut pas changer.')
        if plan:
            if 'assignees' in data and len(data['assignees']) > 1:
                raise serializers.ValidationError('Une tâche ne peut avoir qu’un seul responsable. Ajoutez les autres personnes comme support.')
            if not (plan.owner_id == owner.id or plan.members.filter(id=owner.id).exists()):
                raise serializers.ValidationError('Accès au plan refusé.')
            if data.get('bucket') and data['bucket'].plan_id != plan.id:
                raise serializers.ValidationError('Compartiment hors du plan.')
            if any(user.id not in set(plan.members.values_list('id', flat=True)) | {plan.owner_id} for user in data.get('assignees', [])):
                raise serializers.ValidationError('Responsable hors du plan.')
            if any(label.plan_id != plan.id for label in data.get('labels', [])):
                raise serializers.ValidationError('Étiquette hors du plan.')
        elif self.instance and self.instance.private_owner_id != owner.id:
            raise serializers.ValidationError('Tâche privée inaccessible.')
        elif not plan:
            if data.get('bucket') or data.get('labels') or any(u.id != owner.id for u in data.get('assignees', [])):
                raise serializers.ValidationError('Une tâche privée ne peut utiliser les données d’un plan ni être affectée à autrui.')
        start = data.get('start_date', self.instance.start_date if self.instance else None)
        due = data.get('due_date', self.instance.due_date if self.instance else None)
        if start and due and due < start:
            raise serializers.ValidationError('L’échéance précède le début.')
        return data

    def get_supports(self, obj):
        return [{'id': support.id, 'user': support.user_id, 'user_detail': UserSerializer(support.user).data, 'detail': support.detail} for support in obj.supports.select_related('user').all()]


class TaskSupportSerializer(serializers.ModelSerializer):
    user_detail = UserSerializer(source='user', read_only=True)
    class Meta:
        model = TaskSupport
        fields = ['id', 'task', 'user', 'user_detail', 'detail', 'created_at']
        read_only_fields = ['task', 'created_at']
    def validate(self, data):
        task = self.instance.task if self.instance else self.context['request'].data.get('task')
        task_obj = task if isinstance(task, Task) else Task.objects.filter(pk=task).first()
        if not task_obj or not (task_obj.plan and (task_obj.plan.owner_id == self.context['request'].user.id or task_obj.plan.members.filter(id=self.context['request'].user.id).exists())):
            raise serializers.ValidationError('Tâche inaccessible.')
        if data.get('user') and (data['user'].id not in set(task_obj.plan.members.values_list('id', flat=True)) | {task_obj.plan.owner_id}):
            raise serializers.ValidationError('La personne doit être membre du plan.')
        if data.get('user') and task_obj.assignees.filter(pk=data['user'].id).exists():
            raise serializers.ValidationError('Le responsable ne peut pas être ajouté comme support.')
        return data


class DependencySerializer(serializers.ModelSerializer):
    class Meta:
        model = Dependency
        fields = ['id', 'predecessor', 'successor']
    def validate(self, data):
        before, after = data['predecessor'], data['successor']
        user = self.context['request'].user
        if not before.plan_id or before.plan_id != after.plan_id or not (before.plan.owner_id == user.id or before.plan.members.filter(id=user.id).exists()):
            raise serializers.ValidationError('Les deux tâches doivent appartenir à votre plan.')
        seen, stack = set(), [after.id]
        while stack:
            current = stack.pop()
            if current == before.id:
                raise serializers.ValidationError('Cette dépendance créerait un cycle.')
            if current not in seen:
                seen.add(current)
                stack += list(Dependency.objects.filter(predecessor_id=current).values_list('successor_id', flat=True))
        return data
