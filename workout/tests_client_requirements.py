from workout.models import WorkoutLog
from workout.models import WorkoutSession
from workout.models import Equipment
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient

from dashboard.models import ScanLog, Subscription, UserSubscription
from workout.models import (
    Category,
    Equipment,
    Workout,
    WorkoutPlan,
    WorkoutPlanExercise,
)

User = get_user_model()


def _make_test_image(name='equip.jpg'):
    buf = BytesIO()
    Image.new('RGB', (64, 64), color=(120, 120, 120)).save(buf, format='JPEG')
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type='image/jpeg')


class ClientRequirementsBackendTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.free_user = User.objects.create_user(
            email='free_client@example.com',
            password='password123',
            username='free_client',
        )
        self.pro_user = User.objects.create_user(
            email='pro_client@example.com',
            password='password123',
            username='pro_client',
        )
        UserSubscription.objects.create(
            user=self.pro_user,
            status='active',
            current_period_end=timezone.now() + timedelta(days=30),
        )

        self.cat_upper, _ = Category.objects.get_or_create(
            name='Chest',
            defaults={'slug': 'chest-test', 'body_region': 'upper_body'},
        )
        self.equipment, _ = Equipment.objects.get_or_create(
            title='Test Olympic Barbell',
            defaults={'description': 'Olympic Barbell'},
        )
        self.workout, _ = Workout.objects.get_or_create(
            title='Test Barbell Bench Press',
            defaults={
                'category': self.cat_upper,
                'target_muscles': ['Chest', 'Triceps'],
                'sets': '3',
                'reps': '8-12',
                'rest': '60s',
                'is_active': True,
            },
        )
        self.workout.equipment.add(self.equipment)

        self.gym_plan = WorkoutPlan.objects.create(
            title='Gym Workout Plan',
            description='Beginner gym programme',
            level='beginner',
            location='gym',
            is_active=True,
        )
        WorkoutPlanExercise.objects.create(
            plan=self.gym_plan,
            workout=self.workout,
            title=self.workout.title,
            order=1,
            day_number=1,
            day_name='Day 1: Push',
        )
        self.home_plan = WorkoutPlan.objects.create(
            title='Home Workout Plan',
            description='Beginner home programme',
            level='beginner',
            location='home',
            is_active=True,
        )

    def test_browse_workout_paywall_enforcement(self):
        detail_url = reverse('workout-detail', kwargs={'pk': self.workout.id})

        # Free user can view details from Browse Workouts
        self.client.force_authenticate(user=self.free_user)
        res = self.client.get(f'{detail_url}?access_source=browse')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        # Free user opening from free New to Fitness plan -> 200 OK
        res_plan = self.client.get(
            f'{detail_url}?access_source=plan&plan_id={self.gym_plan.id}'
        )
        self.assertEqual(res_plan.status_code, status.HTTP_200_OK)

        # Free user starting session from Browse Workouts -> 403 premium_required
        start_url = reverse('workout-session-start')
        res_start = self.client.post(
            start_url,
            {'workout_id': self.workout.id, 'access_source': 'browse', 'resume': False},
            format='json',
        )
        self.assertEqual(res_start.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_start.data.get('code'), 'premium_required')

        # HYKX Pro user opening from Browse Workouts -> 200 OK
        self.client.force_authenticate(user=self.pro_user)
        res_pro = self.client.get(f'{detail_url}?access_source=browse')
        self.assertEqual(res_pro.status_code, status.HTTP_200_OK)

    def test_save_and_resume_workout_session_and_progress_activities(self):
        self.client.force_authenticate(user=self.pro_user)

        # 1. Start session
        start_res = self.client.post(
            reverse('workout-session-start'),
            {'workout_id': self.workout.id, 'access_source': 'browse', 'resume': False},
            format='json',
        )
        self.assertEqual(start_res.status_code, status.HTTP_201_CREATED)

        # 2. Log a set
        set_res = self.client.post(
            reverse('workout-session-active-sets'),
            {
                'exercise_id': self.workout.id,
                'set_number': 1,
                'weight_kg': 60.0,
                'reps': 10,
                'is_completed': True,
            },
            format='json',
        )
        self.assertEqual(set_res.status_code, status.HTTP_201_CREATED)

        # 3. Save Workout (pauses session)
        save_res = self.client.post(reverse('workout-session-active-save'), {}, format='json')
        self.assertEqual(save_res.status_code, status.HTTP_200_OK)
        self.assertEqual(save_res.data['status'], 'paused')
        self.assertTrue(save_res.data['is_paused'])
        self.assertTrue(save_res.data['has_active_session'])

        # 4. Active endpoint still returns saved/paused session
        active_res = self.client.get(reverse('workout-session-active'))
        self.assertEqual(active_res.status_code, status.HTTP_200_OK)
        self.assertTrue(active_res.data['has_active_session'])
        self.assertTrue(active_res.data['is_paused'])

        # 5. Logging another set resumes the session
        set2_res = self.client.post(
            reverse('workout-session-active-sets'),
            {
                'exercise_id': self.workout.id,
                'set_number': 2,
                'weight_kg': 65.0,
                'reps': 8,
                'is_completed': True,
            },
            format='json',
        )
        self.assertEqual(set2_res.status_code, status.HTTP_201_CREATED)

        # 6. Finish Workout
        finish_res = self.client.post(reverse('workout-session-active-finish'), {}, format='json')
        self.assertEqual(finish_res.status_code, status.HTTP_200_OK)
        self.assertEqual(finish_res.data['status'], 'completed')

        # 7. Progress summary includes activities breakdown for Daily Activity & My Progress
        summary_res = self.client.get(f"{reverse('workout-progress-summary')}?period=today")
        self.assertEqual(summary_res.status_code, status.HTTP_200_OK)
        self.assertIn('activities', summary_res.data)
        self.assertEqual(len(summary_res.data['activities']), 1)
        activity = summary_res.data['activities'][0]
        self.assertEqual(activity['total_sets'], 2)
        self.assertEqual(len(activity['exercises']), 1)
        self.assertEqual(len(activity['exercises'][0]['sets']), 2)
        self.assertEqual(activity['exercises'][0]['sets'][0]['weight_kg'], 60.0)
        self.assertEqual(activity['exercises'][0]['sets'][1]['reps'], 8)
        self.assertTrue(activity['image'].startswith('https://'))
        self.assertEqual(activity['total_reps'], 18)
        self.assertIn('personal_records', summary_res.data)
        self.assertEqual(summary_res.data['personal_records']['max_weight']['weight_kg'], 65.0)
        self.assertEqual(summary_res.data['personal_records']['most_reps']['reps'], 10)
        self.assertEqual(summary_res.data['summary']['training_days'], 1)

        # Period aliases: daily, weekly, monthly
        for alias, expected_period in [('daily', 'today'), ('weekly', '1w'), ('monthly', '1m')]:
            r = self.client.get(f"{reverse('workout-progress-summary')}?period={alias}")
            self.assertEqual(r.status_code, status.HTTP_200_OK)
            self.assertEqual(r.data['period'], expected_period)

    @patch('cloudinary.models.CloudinaryField.pre_save', return_value='')
    @patch('workout.views.identify_equipment_with_gemini')
    def test_scan_quota_two_free_scans_and_ai_workout_plan(self, mock_identify, _mock_upload):
        mock_identify.return_value = ('Test Olympic Barbell', 0.95, ['Test Olympic Barbell'], None)
        self.client.force_authenticate(user=self.free_user)

        quota_url = reverse('equipment-scan-quota')
        scan_url = reverse('equipment-scan')

        # Initial quota: 2 remaining
        q0 = self.client.get(quota_url)
        self.assertEqual(q0.status_code, status.HTTP_200_OK)
        self.assertEqual(q0.data['remaining'], 2)
        self.assertTrue(q0.data['can_scan'])

        # 1st free scan -> 200 OK + ai_workout_plan + quota remaining=1
        s1 = self.client.post(scan_url, {'image': _make_test_image('s1.jpg')}, format='multipart')
        self.assertEqual(s1.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(s1.data.get('ai_workout_plan'))
        self.assertEqual(s1.data['scan_quota']['remaining'], 1)

        # 2nd free scan -> 200 OK + quota remaining=0, can_scan=False
        s2 = self.client.post(scan_url, {'image': _make_test_image('s2.jpg')}, format='multipart')
        self.assertEqual(s2.status_code, status.HTTP_200_OK)
        self.assertEqual(s2.data['scan_quota']['remaining'], 0)
        self.assertFalse(s2.data['scan_quota']['can_scan'])

        # 3rd scan by free user -> 403 scan_limit_reached
        s3 = self.client.post(scan_url, {'image': _make_test_image('s3.jpg')}, format='multipart')
        self.assertEqual(s3.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(s3.data.get('code'), 'scan_limit_reached')

        # Pro user has unlimited scans
        self.client.force_authenticate(user=self.pro_user)
        q_pro = self.client.get(quota_url)
        self.assertTrue(q_pro.data['is_pro'])
        self.assertIsNone(q_pro.data['remaining'])
        self.assertTrue(q_pro.data['can_scan'])

    def test_new_to_fitness_plans_free_for_all_users(self):
        # Even unauthenticated / free users can access Gym and Home plans
        url = reverse('new-to-fitness-plans')
        res = self.client.get(url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(res.data.get('gym'))
        self.assertIsNotNone(res.data.get('home'))
        self.assertEqual(res.data['gym']['location'], 'gym')
        self.assertEqual(res.data['home']['location'], 'home')
        self.assertTrue(str(res.data['gym']['image']).startswith('https://'))
        self.assertTrue(str(res.data['home']['image']).startswith('https://'))

    def test_new_to_fitness_uses_unified_catalog_and_explicit_program_key(self):
        from django.core.management import call_command
        from workout.models import WorkoutPlanExercise
        call_command('load_unified_dataset')
        call_command('load_new_to_fitness_plans')

        # Exactly one active free plan per location, found by the explicit key (not by title)
        for loc in ('gym', 'home'):
            self.assertEqual(
                WorkoutPlan.objects.filter(program='new_to_fitness', location=loc, is_active=True).count(), 1)

        res = self.client.get(reverse('new-to-fitness-plans'))  # anonymous: no Pro needed
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        from workout import unified_dataset as ud
        beginners = [r for r in ud.load_unified() if r['difficulty'] == 'beginner']
        home = [r for r in beginners if r['equipment'] in ('body weight', 'dumbbell', 'kettlebell')]
        for loc, expected in (('gym', len(beginners)), ('home', len(home))):
            plan = res.data[loc]
            self.assertEqual(plan['location'], loc)
            self.assertEqual(plan['exercise_count'], expected)
            self.assertEqual([d['split_name'] for d in plan['schedule']], ['Push', 'Pull', 'Legs', 'Rest'])
            for ex in plan['exercises']:
                self.assertIsNotNone(ex['workout_id'])          # linked to the one catalog
                self.assertTrue(ex['is_free'])
        # Every plan row points at a catalog item that carries an external HX id
        linked = WorkoutPlanExercise.objects.filter(plan__program='new_to_fitness')
        self.assertEqual(linked.filter(workout__isnull=True).count(), 0)
        self.assertEqual(linked.filter(workout__external_id__isnull=True).count(), 0)
        for ex in linked:
            self.assertEqual(ex.workout.level, 'beginner')
            self.assertIn('/vital-media/', ex.workout.video_url_hd)

    def test_session_start_loads_only_the_chosen_plan_day(self):
        from django.core.management import call_command
        call_command('load_unified_dataset')
        call_command('load_new_to_fitness_plans')
        plan = WorkoutPlan.objects.get(program='new_to_fitness', location='gym', is_active=True)
        self.client.force_authenticate(user=self.free_user)
        res = self.client.post('/api/workout-sessions/start/', {
            'plan_id': plan.id, 'day_number': 2, 'resume': False, 'access_source': 'plan'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        from workout.models import WorkoutSession
        session = WorkoutSession.objects.get(pk=res.data['id'])
        expected = list(plan.exercises.filter(day_number=2).order_by('order').values_list('workout_id', flat=True))
        self.assertEqual(list(session.session_exercises.order_by('order').values_list('exercise_id', flat=True)), expected)

    def test_unified_catalog_is_idempotent_and_sectioned(self):
        from django.core.management import call_command
        call_command('load_unified_dataset')
        total = Workout.objects.exclude(external_id__isnull=True).count()
        call_command('load_unified_dataset')
        self.assertEqual(Workout.objects.exclude(external_id__isnull=True).count(), total)
        self.assertEqual(Workout.objects.filter(external_id__isnull=False).values('title').distinct().count(),
                         Workout.objects.filter(external_id__isnull=False).count())
        # VA.json is the whole catalog: nothing else stays active
        active = Workout.objects.filter(is_active=True)
        self.assertEqual(active.count(), 200)
        self.assertFalse(active.exclude(image__isnull=True).exclude(image='').exists())
        self.assertEqual(active.filter(source='vital').count(), 200)
        self.assertFalse(Workout.objects.get(pk=self.workout.pk).is_active)
        for section in ('upper', 'lower', 'core'):
            self.assertTrue(active.filter(hykx_section=section).exists())

    def test_every_exercise_has_muscle_pictures(self):
        from django.core.management import call_command
        call_command('load_unified_dataset')
        active = Workout.objects.filter(is_active=True)
        for workout in active:
            self.assertEqual(workout.muscle_images[0]['role'], 'primary', workout.title)
        self.client.force_authenticate(user=self.free_user)
        res = self.client.get(reverse('workout-detail', kwargs={'pk': active.first().id}))
        images = res.data['muscles']['images']
        self.assertTrue(images[0]['image'].startswith('http://testserver/vital-media/muscles/'))
        picture = self.client.get(images[0]['image'])
        self.assertEqual(picture.status_code, status.HTTP_200_OK)

    def test_a_finished_session_is_counted_once_everywhere(self):
        self.client.force_authenticate(user=self.free_user)
        session = WorkoutSession.objects.create(user=self.free_user, title='Push Day', status='completed',
                                                completed_at=timezone.now(), duration_seconds=600, calories_burned=65)
        WorkoutLog.objects.create(user=self.free_user, workout=self.workout, note='Completed Push Day',
                                  duration_minutes=10, calories_burned=65)
        expected = {'workouts': 1, 'calories': 65, 'active_minutes': 10}
        for url in ('/api/dashboard/', '/api/home/'):
            data = self.client.get(url).data['daily_activity']
            self.assertEqual({k: data[k] for k in expected}, expected, url)
        data = self.client.get('/api/progress/summary/?period=today').data
        summary = data['summary']
        self.assertEqual((summary['workouts_count'], summary['calories_burned'], summary['total_duration_minutes']),
                         (1, 65, 10))
        self.assertEqual(len(data['activities']), 1)
        self.assertEqual(data['daily_breakdown'][0]['workouts_count'], 1)

    def test_equipment_uses_dataset_pictures(self):
        from django.core.management import call_command
        Equipment.objects.create(title='Dumbbell', image='equipment/old.png')
        call_command('load_unified_dataset')
        self.client.force_authenticate(user=self.free_user)
        images = {e['title']: e['image'] for e in self.client.get('/api/equipment/').data}
        for title in ('Barbell', 'Bodyweight', 'Cable', 'Dumbbell', 'Kettlebell', 'Leverage Machine', 'Sled Machine', 'Smith Machine', 'Weighted'):
            name = title.lower().replace(' ', '_')
            self.assertEqual(images[title], f'http://testserver/vital-media/equipments/{name}.png')
            self.assertEqual(self.client.get(images[title]).status_code, status.HTTP_200_OK)

    def test_admin_lists_show_only_the_dataset(self):
        from django.core.management import call_command
        old_equipment = Equipment.objects.create(title='Old Machine')
        self.workout.equipment.add(old_equipment)
        call_command('load_unified_dataset')
        call_command('load_new_to_fitness_plans')
        self.free_user.is_staff = self.free_user.is_superuser = self.free_user.is_active = True
        self.free_user.save()
        self.client.force_authenticate(user=self.free_user)

        workouts = self.client.get('/api/admin/workouts/').data
        self.assertEqual(len(workouts), 200)
        self.assertEqual(self.client.get('/api/admin-panel/workouts/').data['count'], 200)
        plans = self.client.get('/api/admin/plans/').data
        self.assertEqual(len(plans), 2)
        self.assertNotIn(old_equipment.id, [e['id'] for e in self.client.get('/api/equipment/').data])
        names = [e['equipment_name'] for e in self.client.get('/api/admin-panel/equipment/').data['results']]
        self.assertNotIn('Old Machine', names)

        # Unpublishing a dataset exercise keeps it in the admin list, so it can be published again
        Workout.objects.filter(pk=workouts[0]['id']).update(is_active=False)
        self.assertEqual(len(self.client.get('/api/admin/workouts/').data), 200)

    def test_viewing_is_free_but_logging_is_not(self):
        other = Workout.objects.create(title='Not In A Free Plan', is_active=True)
        self.client.force_authenticate(user=None)
        for name in ('workout-detail', 'fittrack-workout-detail-pk'):
            res = self.client.get(reverse(name, kwargs={'pk': other.id}))
            self.assertEqual(res.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=self.free_user)
        start = reverse('workout-session-start')
        attempts = [
            (start, {'workout_id': other.id}),
            (start, {'workout_id': other.id, 'access_source': 'plan', 'plan_id': self.gym_plan.id, 'exercise_ids': [other.id]}),
            (start, {'exercise_ids': [other.id], 'access_source': 'scan', 'scan_id': 1}),
            (f'{start}?access_source=plan&plan_id={self.gym_plan.id}', {'exercise_ids': [other.id]}),
            (reverse('fittrack-workout-complete', kwargs={'pk': other.id}), {}),
            (reverse('workout-session-record'), {'exercises': [{'workout_id': other.id}]}),
            (reverse('workout-log-list'), {'workout': other.id, 'sets': []}),
        ]
        for url, body in attempts:
            res = self.client.post(url, {**body, 'resume': False}, format='json')
            self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN, (url, body))
            self.assertEqual(res.data.get('code'), 'premium_required')

        # A failed scan unlocks nothing
        other.equipment.add(Equipment.objects.create(title='Cable Machine'))
        ScanLog.objects.create(user=self.free_user, result='failed')
        res = self.client.post(start, {'workout_id': other.id, 'resume': False}, format='json')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        # A successful scan unlocks that equipment's workouts
        ScanLog.objects.create(user=self.free_user, equipment=other.equipment.first(), result='matched')
        res = self.client.post(start, {'workout_id': other.id, 'resume': False}, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        res = self.client.post(reverse('workout-session-active-finish'), {}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_unauthenticated_fittrack_scan_is_rejected(self):
        res = self.client.post(reverse('fittrack-equipment-scan'), {})
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_dashboard_daily_activity_and_no_fake_recent_activity(self):
        self.client.force_authenticate(user=self.free_user)
        res = self.client.get(reverse('dashboard'))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('daily_activity', res.data)
        self.assertEqual(res.data['daily_activity']['calories'], 0)
        self.assertEqual(res.data['daily_activity']['active_minutes'], 0)
        self.assertEqual(res.data['daily_activity']['workouts'], 0)
        # No hardcoded fake recent_activity fallback
        self.assertEqual(res.data['recent_activity'], [])
