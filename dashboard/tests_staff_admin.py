from unittest.mock import patch

import cloudinary

from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from dashboard.models import SupportTicket, UserSubscription
from workout.models import Category, Equipment, WorkoutPlan, WorkoutPlanDay, WorkoutPlanExercise


class StaffAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.member = User.objects.create_user(email='member@example.com', is_active=True)
        cls.support = User.objects.create_user(email='support@example.com', is_staff=True, is_active=True)
        cls.support.groups.add(Group.objects.get(name='HYKX Support'))
        cls.editor = User.objects.create_user(email='editor@example.com', is_staff=True, is_active=True)
        cls.editor.groups.add(Group.objects.get(name='HYKX Content'))
        cls.billing = User.objects.create_user(email='billing@example.com', is_staff=True, is_active=True)
        cls.billing.groups.add(Group.objects.get(name='HYKX Billing'))
        cls.subscription = UserSubscription.objects.create(
            user=cls.member, status='past_due', google_purchase_token='private-receipt',
        )
        cls.ticket = SupportTicket.objects.create(
            member=cls.member, ticket_number='TK-001', subject='Cannot open workout',
            message='Original message', priority='high',
        )
        cls.plan = WorkoutPlan.objects.create(title='Strength programme', is_active=False)
        cls.day = WorkoutPlanDay.objects.create(plan=cls.plan, title='Push', day_name='Day 1', split_name='Push')
        other_plan = WorkoutPlan.objects.create(title='Another programme', is_active=False)
        cls.other_day = WorkoutPlanDay.objects.create(
            plan=other_plan, title='Legs', day_name='Day 1', split_name='Legs',
        )
        cls.exercise = WorkoutPlanExercise.objects.create(
            plan=cls.plan, plan_day=cls.day, title='Push-up',
        )

    def test_superuser_can_open_member_list_and_password_change(self):
        owner = get_user_model().objects.create_superuser(
            email='owner@example.com', username='owner', password='test-only-password',
        )
        self.client.force_login(owner)
        listing = self.client.get(reverse('admin:authentication_user_changelist'))
        password_url = reverse('admin:auth_user_password_change', args=[self.member.pk])
        self.assertContains(listing, password_url)
        self.assertEqual(self.client.get(password_url).status_code, 200)

    def test_support_can_find_member_and_resolve_ticket(self):
        self.client.force_login(self.support)
        overview = self.client.get(reverse('admin:index'))
        self.assertContains(overview, 'Open tickets')
        self.assertNotContains(overview, 'Past-due subscriptions')
        listing = self.client.get(reverse('admin:authentication_user_changelist'), {'q': self.member.email})
        self.assertContains(listing, self.member.email)
        member_url = reverse('admin:authentication_user_change', args=[self.member.pk])
        detail = self.client.get(member_url)
        self.assertContains(detail, 'Past Due')
        self.assertContains(detail, self.ticket.subject)
        self.assertNotContains(detail, 'private-receipt')
        self.assertEqual(self.client.post(member_url, {'is_staff': True}).status_code, 403)
        self.assertFalse(get_user_model().objects.get(pk=self.member.pk).is_staff)
        ticket_url = reverse('admin:dashboard_supportticket_change', args=[self.ticket.pk])
        self.assertContains(self.client.get(ticket_url), member_url)
        result = self.client.post(ticket_url, {
            'status': 'resolved', 'priority': 'high', 'message': 'Tampered', '_save': 'Save',
        })
        self.assertRedirects(result, reverse('admin:dashboard_supportticket_changelist'))
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, 'resolved')
        self.assertEqual(self.ticket.message, 'Original message')
        self.assertTrue(LogEntry.objects.filter(user=self.support, object_id=str(self.ticket.pk)).exists())
        self.assertEqual(self.client.get(reverse('admin:dashboard_usersubscription_changelist')).status_code, 403)
        self.assertEqual(self.client.get(reverse('admin:auth_group_changelist')).status_code, 403)
        api = APIClient()
        api.force_authenticate(self.support)
        self.assertEqual(api.get('/api/admin-panel/subscriptions/').status_code, 403)
        self.assertEqual(api.get('/api/admin/workouts/').status_code, 403)

    def test_catalog_previews_load_without_cloudinary_configuration(self):
        category = Category.objects.create(name='Preview equipment')
        equipment = Equipment.objects.create(
            title='Preview machine', category=category,
            image='image/upload/equipment/example', image_url='https://example.com/equipment.jpg',
        )
        self.plan.image = 'image/upload/plans/example'
        self.plan.image_url = 'https://example.com/plan.jpg'
        self.plan.save(update_fields=['image', 'image_url'])
        self.client.force_login(self.editor)
        with patch.object(cloudinary.config(), 'cloud_name', None):
            listing = self.client.get(reverse('admin:workout_equipment_changelist'), {'q': equipment.title})
            self.assertContains(listing, 'workout/admin/equipment.css')
            self.assertContains(listing, 'class="equipment-thumbnail"')
            self.assertContains(listing, 'width="44" height="44"')
            self.assertNotContains(listing, 'class="equipment-preview"')
            for route, args, image_url in (
                ('admin:workout_equipment_changelist', [], equipment.image_url),
                ('admin:workout_equipment_change', [equipment.pk], equipment.image_url),
                ('admin:workout_workoutplan_change', [self.plan.pk], self.plan.image_url),
            ):
                with self.subTest(route=route):
                    self.assertContains(self.client.get(reverse(route, args=args)), image_url)

    def test_content_can_edit_and_publish_a_plan(self):
        self.client.force_login(self.editor)
        detail = reverse('admin:workout_workoutplan_change', args=[self.plan.pk])
        add = self.client.get(reverse('admin:workout_workoutplan_add'))
        self.assertEqual(add.status_code, 200)
        self.assertFalse(add.context['adminform'].form.initial['is_active'])
        response = self.client.get(detail)
        self.assertContains(response, 'Strength programme')
        formsets = response.context['inline_admin_formsets']
        exercise_form = next(inline.formset.forms[0] for inline in formsets if inline.formset.model is WorkoutPlanExercise)
        self.assertEqual(list(exercise_form.fields['plan_day'].queryset), [self.day])

        data = {
            'title': 'Updated strength programme', 'goal': 'strength', 'level': 'beginner',
            'location': 'gym', 'min_days_per_week': '1', 'max_days_per_week': '3',
            'min_session_duration': '30', 'max_session_duration': '60',
            'total_time_seconds': '0', 'estimated_calories': '0',
            'plan_days-TOTAL_FORMS': '1', 'plan_days-INITIAL_FORMS': '1',
            'plan_days-0-id': str(self.day.pk), 'plan_days-0-day_number': '1',
            'plan_days-0-day_name': 'Day 1', 'plan_days-0-split_name': 'Push',
            'plan_days-0-title': 'Upper body', 'plan_days-0-order': '1',
            'exercises-TOTAL_FORMS': '1', 'exercises-INITIAL_FORMS': '1',
            'exercises-0-id': str(self.exercise.pk), 'exercises-0-title': 'Push-up',
            'exercises-0-plan_day': str(self.other_day.pk), 'exercises-0-order': '2',
            'exercises-0-time_seconds': '30', '_save': 'Save',
        }
        invalid = self.client.post(detail, data)
        self.assertContains(invalid, 'Select a valid choice')
        self.exercise.refresh_from_db()
        self.assertEqual(self.exercise.plan_day, self.day)
        data['exercises-0-plan_day'] = str(self.day.pk)
        valid = self.client.post(detail, data)
        self.assertEqual(valid.status_code, 302)
        self.exercise.refresh_from_db()
        self.day.refresh_from_db()
        self.assertEqual(self.exercise.order, 2)
        self.assertEqual(self.day.title, 'Upper body')

        plans = reverse('admin:workout_workoutplan_changelist')
        self.client.post(plans, {'action': 'publish_plans', '_selected_action': [self.plan.pk], 'index': 0})
        self.plan.refresh_from_db()
        self.assertTrue(self.plan.is_active)
        self.assertTrue(LogEntry.objects.filter(user=self.editor, object_id=str(self.plan.pk), change_message='Published workout plan').exists())
        self.assertEqual(self.client.get(reverse('admin:authentication_user_changelist')).status_code, 403)

    def test_billing_can_review_but_cannot_modify_provider_records(self):
        self.client.force_login(self.billing)
        url = reverse('admin:dashboard_usersubscription_change', args=[self.subscription.pk])
        response = self.client.get(url)
        self.assertContains(response, 'Past Due')
        self.assertNotContains(response, 'private-receipt')
        self.assertEqual(self.client.post(url, {'status': 'active'}).status_code, 403)
