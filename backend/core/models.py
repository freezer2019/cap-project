from django.conf import settings
from django.db import models
from django.utils import timezone


class Plan(models.Model):
    name = models.CharField(max_length=180)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='owned_plans')
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='shared_plans', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Pin(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'plan'], name='unique_pin')]


class Bucket(models.Model):
    plan = models.ForeignKey(Plan, related_name='buckets', on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    position = models.PositiveIntegerField(default=0)
    class Meta:
        ordering = ['position', 'id']


class Label(models.Model):
    plan = models.ForeignKey(Plan, related_name='labels', on_delete=models.CASCADE)
    name = models.CharField(max_length=60)
    color = models.CharField(max_length=16, default='#4f72d9')


class Task(models.Model):
    STATUS = [('todo', 'À faire'), ('doing', 'En cours'), ('done', 'Terminée')]
    PRIORITY = [('urgent', 'Urgente'), ('important', 'Importante'), ('medium', 'Moyenne'), ('low', 'Faible')]
    plan = models.ForeignKey(Plan, related_name='tasks', on_delete=models.CASCADE, null=True, blank=True)
    private_owner = models.ForeignKey(settings.AUTH_USER_MODEL, related_name='private_tasks', on_delete=models.CASCADE, null=True, blank=True)
    bucket = models.ForeignKey(Bucket, related_name='tasks', on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=255)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default='todo')
    priority = models.CharField(max_length=10, choices=PRIORITY, default='medium')
    assignees = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='assigned_tasks', blank=True)
    labels = models.ManyToManyField(Label, related_name='tasks', blank=True)
    start_date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    position = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['position', 'id']
    @property
    def chart_status(self):
        if self.status == 'done': return 'done'
        if self.due_date and self.due_date < timezone.localdate(timezone=__import__('zoneinfo').ZoneInfo('Europe/Paris')): return 'late'
        return self.status
    def save(self, *args, **kwargs):
        if self.status == 'done' and self.completed_at is None: self.completed_at = timezone.now()
        if self.status != 'done': self.completed_at = None
        super().save(*args, **kwargs)


class TaskSupport(models.Model):
    task = models.ForeignKey(Task, related_name='supports', on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name='supported_tasks', on_delete=models.CASCADE)
    detail = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['task', 'user'], name='unique_task_support')]


class ChecklistItem(models.Model):
    task = models.ForeignKey(Task, related_name='checklist', on_delete=models.CASCADE)
    text = models.CharField(max_length=255)
    checked = models.BooleanField(default=False)
    position = models.PositiveIntegerField(default=0)


class Comment(models.Model):
    task = models.ForeignKey(Task, related_name='comments', on_delete=models.CASCADE)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class Attachment(models.Model):
    task = models.ForeignKey(Task, related_name='attachments', on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    file = models.FileField(upload_to='attachments/%Y/%m/', blank=True)
    url = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Dependency(models.Model):
    predecessor = models.ForeignKey(Task, related_name='successors', on_delete=models.CASCADE)
    successor = models.ForeignKey(Task, related_name='predecessors', on_delete=models.CASCADE)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['predecessor', 'successor'], name='unique_dependency')]


class DaySelection(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    task = models.ForeignKey(Task, on_delete=models.CASCADE)
    day = models.DateField()
    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'task', 'day'], name='unique_day_selection')]
