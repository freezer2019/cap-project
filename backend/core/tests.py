from datetime import timedelta
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.utils import timezone
from rest_framework.test import APIClient
from .models import Plan, Bucket, Task, Dependency


class WorkflowTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user('owner', password='pw')
        self.member = User.objects.create_user('member', password='pw')
        self.outsider = User.objects.create_user('outsider', password='pw')
        self.plan = Plan.objects.create(name='Campagne', owner=self.owner)
        self.plan.members.add(self.owner, self.member)
        self.writing = Bucket.objects.create(plan=self.plan, name='Rédaction')
        self.review = Bucket.objects.create(plan=self.plan, name='Validation', position=1)
        self.task = Task.objects.create(plan=self.plan, bucket=self.writing, title='Urgence', priority='urgent', status='doing', start_date=timezone.localdate()-timedelta(days=3), due_date=timezone.localdate()-timedelta(days=1))
        self.task.assignees.add(self.owner)
        self.client = APIClient()
        self.client.force_authenticate(self.owner)

    def test_move_updates_bucket_without_changing_status_and_statistics(self):
        response = self.client.post(f'/api/tasks/{self.task.id}/move/', {'bucket': self.review.id}, format='json')
        self.assertEqual(response.status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual((self.task.bucket_id, self.task.status), (self.review.id, 'doing'))
        stats = self.client.get(f'/api/plans/{self.plan.id}/statistics/').data
        self.assertEqual(stats['buckets'][1]['late'], 1)

    def test_reassign_then_complete_updates_exclusive_statistics(self):
        self.client.patch(f'/api/tasks/{self.task.id}/', {'assignees': [self.member.id]}, format='json')
        stats = self.client.get(f'/api/plans/{self.plan.id}/statistics/').data
        self.assertEqual(stats['status']['late'], 1)
        self.assertEqual(stats['members'][1]['late'], 1)
        self.client.patch(f'/api/tasks/{self.task.id}/', {'status': 'done'}, format='json')
        stats = self.client.get(f'/api/plans/{self.plan.id}/statistics/').data
        self.assertEqual((stats['late'], stats['completed'], stats['completion_rate']), (0, 1, 100))
        self.task.refresh_from_db()
        self.assertIsNotNone(self.task.completed_at)
        self.client.patch(f'/api/tasks/{self.task.id}/', {'status': 'todo'}, format='json')
        self.task.refresh_from_db()
        self.assertIsNone(self.task.completed_at)

    def test_dates_persist_and_invalid_range_rejected(self):
        start = timezone.localdate()+timedelta(days=1)
        due = start+timedelta(days=2)
        self.assertEqual(self.client.patch(f'/api/tasks/{self.task.id}/', {'start_date': str(start), 'due_date': str(due)}, format='json').status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual((self.task.start_date, self.task.due_date), (start, due))
        self.assertEqual(self.client.patch(f'/api/tasks/{self.task.id}/', {'due_date': str(start-timedelta(days=1))}, format='json').status_code, 400)

    def test_outsider_cannot_read_tasks_files_or_stats(self):
        attachment = self.client.post('/api/attachments/', {'task': self.task.id, 'name': 'secret.txt', 'file': SimpleUploadedFile('secret.txt', b'secret')}, format='multipart').data
        self.client.force_authenticate(self.outsider)
        for path in [f'/api/tasks/{self.task.id}/', f'/api/plans/{self.plan.id}/statistics/', f'/api/attachments/{attachment["id"]}/download/']:
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.post('/api/comments/', {'task': self.task.id, 'body': 'x'}, format='json').status_code, 400)

    def test_dependency_cycle_rejected(self):
        other = Task.objects.create(plan=self.plan, bucket=self.review, title='Suivante')
        self.assertEqual(self.client.post('/api/dependencies/', {'predecessor': self.task.id, 'successor': other.id}, format='json').status_code, 201)
        self.assertEqual(self.client.post('/api/dependencies/', {'predecessor': other.id, 'successor': self.task.id}, format='json').status_code, 400)

    def test_profile_invite_and_password_reset(self):
        self.owner.email = 'owner@example.com'; self.owner.save(update_fields=['email'])
        self.assertEqual(self.client.patch('/api/me/', {'first_name': 'Camille', 'last_name': 'Chef'}, format='json').status_code, 200)
        invited = self.client.post(f'/api/plans/{self.plan.id}/invite/', {'first_name': 'Zoé', 'last_name': 'Test', 'email': 'zoe@example.com'}, format='json')
        self.assertEqual(invited.status_code, 201)
        self.assertTrue(self.plan.members.filter(email='zoe@example.com').exists())
        self.assertEqual(self.client.post('/api/password-reset/', {'email': 'owner@example.com'}, format='json').status_code, 200)
        uid = urlsafe_base64_encode(force_bytes(self.owner.pk)); token = default_token_generator.make_token(self.owner)
        self.client.logout()
        reset = self.client.post('/api/password-reset/confirm/', {'uid': uid, 'token': token, 'password': 'new-password-123'}, format='json')
        self.assertEqual(reset.status_code, 200)

    def test_remove_member_revokes_access(self):
        response = self.client.post(f'/api/plans/{self.plan.id}/remove-member/', {'user': self.member.id}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.plan.members.filter(pk=self.member.id).exists())
        self.assertEqual(self.client.get(f'/api/plans/{self.plan.id}/').status_code, 200)
