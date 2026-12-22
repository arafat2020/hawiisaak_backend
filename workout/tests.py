from datetime import timedelta
from unittest.mock import patch
import io
import json
from PIL import Image

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from workout.models import (
    Category, Equipment, Workout, WorkoutStep,
    WorkoutBookmark, WorkoutLog, WorkoutSet, CardioLog, UserStreak,
    EducationalContent, WorkoutSession, WorkoutSessionExercise,
    WorkoutSessionSet, WorkoutSessionCardio,
    WorkoutPlan, WorkoutPlanExercise, WorkoutPlanLog,
)
import cloudinary
from dashboard.models import ScanLog, UserSubscription

User = get_user_model()


def create_dummy_image():
    file = io.BytesIO()
    image = Image.new('RGB', (100, 100), color='blue')
    image.save(file, 'jpeg')
    file.name = 'test_equipment.jpg'
    file.seek(0)
    return file


class HawiisaacFlowTests(APITestCase):

    def setUp(self):
        # Users
        self.user1 = User.objects.create_user(
            email='user1@example.com',
            username='user1',
            password='TestPassword123!',
            is_active=True,
            is_verified=True,
        )
        self.user2 = User.objects.create_user(
            email='user2@example.com',
            username='user2',
            password='TestPassword123!',
            is_active=True,
            is_verified=True,
        )

        # user1 is a HYKX Pro subscriber so the flow tests are not blocked by the paywall
        # (paywall behaviour itself is covered by dedicated tests).
        UserSubscription.objects.create(user=self.user1, status='active', payment_source='manual')

        # Cloudinary is not configured in the test environment: use dummy credentials and stub uploads.
        cloudinary.config(cloud_name='test-cloud', api_key='test-key', api_secret='test-secret')
        upload_patcher = patch(
            'cloudinary.uploader.upload',
            side_effect=lambda *a, **k: {
                'public_id': 'test/image', 'version': 1, 'type': 'upload',
                'resource_type': 'image', 'format': 'jpg',
                'secure_url': 'https://res.cloudinary.com/test-cloud/image/upload/v1/test/image.jpg',
            },
        )
        upload_patcher.start()
        self.addCleanup(upload_patcher.stop)

        # JWT tokens
        token1 = RefreshToken.for_user(self.user1)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token1.access_token}')

        # Base Data
        self.category, _ = Category.objects.get_or_create(name='Free Weights')

        self.barbell = Equipment.objects.create(
            category=self.category,
            title='Barbell',
            description='Standard Olympic barbell',
        )
        self.dumbbell = Equipment.objects.create(
            category=self.category,
            title='Dumbbell',
            description='Adjustable dumbbells',
        )

        self.exercise1 = Workout.objects.create(
            title='Barbell Bench Press',
            level='beginner',
            flag='gym',
            duration_minutes=30,
            sets='3',
            reps='10',
            rest='60s',
            target_muscles=['Chest', 'Triceps', 'Shoulders'],
            category=self.category,
            is_active=True,
        )
        self.exercise1.equipment.add(self.barbell)

        self.step1 = WorkoutStep.objects.create(
            workout=self.exercise1,
            order=1,
            description='Lie on a flat bench and unrack the barbell.',
        )
        self.step2 = WorkoutStep.objects.create(
            workout=self.exercise1,
            order=2,
            description='Lower bar to mid chest and press up.',
        )

        self.exercise2 = Workout.objects.create(
            title='Barbell Curl',
            level='intermediate',
            flag='gym',
            duration_minutes=25,
            sets='3',
            reps='12',
            rest='60s',
            target_muscles=['Biceps', 'Forearms'],
            category=self.category,
            is_active=True,
        )
        self.exercise2.equipment.add(self.barbell)

        self.content1 = EducationalContent.objects.create(
            title='Barbell Safety Guide',
            content_type='guide',
            description='How to safely unrack and rack a barbell.',
        )
        self.content1.equipment.add(self.barbell)

    # 1. User Authentication
    def test_01_user_authentication(self):
        url = '/api/auth/login/'
        resp = self.client.post(url, {'email': 'user1@example.com', 'password': 'TestPassword123!'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('access', resp.data)
        self.assertIn('refresh', resp.data)

    # 2. Equipment list and detail
    def test_02_equipment_list_and_detail(self):
        resp = self.client.get('/api/equipment/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(resp.data), 2)

        resp_detail = self.client.get(f'/api/equipment/{self.barbell.id}/')
        self.assertEqual(resp_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_detail.data['title'], 'Barbell')

    # 3. Exercise list with filtering
    def test_03_exercise_list_with_filtering(self):
        resp = self.client.get('/api/workouts/?flag=gym')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(resp.data), 2)

        resp_eq = self.client.get(f'/api/workouts/?equipment={self.barbell.id}')
        self.assertEqual(resp_eq.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(resp_eq.data), 2)

        # Alias /api/exercises/
        resp_alias = self.client.get('/api/exercises/')
        self.assertEqual(resp_alias.status_code, status.HTTP_200_OK)

    # 4. Exercise detail with recommendation & instructions
    def test_04_exercise_detail_flow(self):
        resp = self.client.get(f'/api/workouts/{self.exercise1.id}/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.data
        self.assertEqual(data['title'], 'Barbell Bench Press')
        self.assertEqual(data['name'], 'Barbell Bench Press')
        self.assertEqual(data['difficulty'], 'beginner')
        self.assertIn('recommendation', data)
        self.assertEqual(data['recommendation']['sets'], 3)
        self.assertEqual(data['recommendation']['rest_seconds'], 60)
        self.assertIn('instructions', data)
        self.assertEqual(len(data['instructions']), 2)
        self.assertIn('muscles', data)
        self.assertEqual(data['muscles']['primary'], 'Chest')

    # 5. Equipment scan - Gemini Success flow
    @patch('workout.views.identify_equipment_with_gemini')
    def test_05_gemini_scan_success(self, mock_gemini):
        mock_gemini.return_value = ('Barbell', 0.94, ['Olympic Barbell'], None)
        image = create_dummy_image()

        resp = self.client.post('/api/equipment-scans/', {'image': image}, format='multipart')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['status'], 'completed')
        self.assertIn('scan_id', resp.data)
        self.assertIsNotNone(resp.data['match'])
        self.assertEqual(resp.data['match']['equipment']['name'], 'Barbell')
        self.assertGreaterEqual(len(resp.data['recommended_exercises']), 2)
        self.assertGreaterEqual(len(resp.data['recommended_content']), 1)

        # Backward compatibility with /api/scan/
        image2 = create_dummy_image()
        resp_legacy = self.client.post('/api/scan/', {'upload_image': image2}, format='multipart')
        self.assertEqual(resp_legacy.status_code, status.HTTP_200_OK)
        self.assertIn('recommended_workouts', resp_legacy.data)

    # 6. Equipment scan - Gemini Low Confidence flow ("Not the right match?")
    @patch('workout.views.identify_equipment_with_gemini')
    def test_06_gemini_scan_low_confidence(self, mock_gemini):
        mock_gemini.return_value = ('Barbell', 0.45, [], None)
        image = create_dummy_image()

        resp = self.client.post('/api/equipment-scans/', {'image': image}, format='multipart')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['status'], 'low_confidence')
        self.assertIn('scan_id', resp.data)
        self.assertIsNone(resp.data['match'])
        self.assertIn('Select manually', resp.data['message'])

    # 7. Equipment scan - Gemini failure / error handling
    @patch('workout.views.identify_equipment_with_gemini')
    def test_07_gemini_scan_failure(self, mock_gemini):
        mock_gemini.return_value = (None, 0.0, [], 'AI service connection error: Timeout')
        image = create_dummy_image()

        resp = self.client.post('/api/equipment-scans/', {'image': image}, format='multipart')
        self.assertEqual(resp.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertEqual(resp.data['status'], 'failed')

    # 8. Manual Equipment Selection flow
    def test_08_manual_equipment_selection(self):
        scan_log = ScanLog.objects.create(
            user=self.user1,
            detected_name='unclear',
            confidence=30,
            result='low_confidence',
        )

        url = f'/api/equipment-scans/{scan_log.id}/select/'
        resp = self.client.post(url, {'equipment_id': self.barbell.id})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['status'], 'completed')
        self.assertEqual(resp.data['match']['equipment']['name'], 'Barbell')
        self.assertGreaterEqual(len(resp.data['recommended_exercises']), 2)

        # Verify ScanLog updated
        scan_log.refresh_from_db()
        self.assertEqual(scan_log.result, 'manually_selected')
        self.assertEqual(scan_log.selected_equipment, self.barbell)

    # 9. Database-backed exercise recommendations
    def test_09_equipment_exercise_relationship(self):
        exercises = Workout.objects.filter(equipment=self.barbell, is_active=True)
        self.assertIn(self.exercise1, exercises)
        self.assertIn(self.exercise2, exercises)

    # 10. Start Workout Session
    def test_10_start_workout_session(self):
        resp = self.client.post('/api/workout-sessions/start/', {'workout_id': self.exercise1.id, 'resume': False})
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        session_data = resp.data
        self.assertEqual(session_data['status'], 'in_progress')
        self.assertIn('session_id', session_data)
        self.assertEqual(session_data['current_exercise']['id'], self.exercise1.id)
        self.assertEqual(len(session_data['exercises']), 1)

    # 11. Active Workout Session retrieval
    def test_11_active_workout_session(self):
        session = WorkoutSession.objects.create(
            user=self.user1,
            workout=self.exercise1,
            title='Active Test Session',
            status='in_progress',
        )
        WorkoutSessionExercise.objects.create(session=session, exercise=self.exercise1, order=1, status='in_progress')
        session.current_exercise = self.exercise1
        session.save()

        resp = self.client.get('/api/workout-sessions/active/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['session_id'], session.id)

    # 12. Add exercise to session ("Add to workout")
    def test_12_add_exercise_to_workout(self):
        session = WorkoutSession.objects.create(
            user=self.user1,
            title='Testing Add Exercise',
            status='in_progress',
        )
        WorkoutSessionExercise.objects.create(session=session, exercise=self.exercise1, order=1, status='in_progress')
        session.current_exercise = self.exercise1
        session.save()

        resp = self.client.post(f'/api/workout-sessions/{session.id}/add-exercise/', {'exercise_id': self.exercise2.id})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data['exercises']), 2)
        self.assertEqual(resp.data['exercises'][1]['exercise_id'], self.exercise2.id)

    # 13. Strength Logging (Set logging with validation)
    def test_13_add_strength_set(self):
        session = WorkoutSession.objects.create(user=self.user1, title='Sets Session', status='in_progress')
        s_ex = WorkoutSessionExercise.objects.create(session=session, exercise=self.exercise1, order=1, status='in_progress')

        # Successful set
        resp = self.client.post(f'/api/workout-sessions/{session.id}/sets/', {
            'exercise_id': self.exercise1.id,
            'set_number': 1,
            'weight_kg': 80.0,
            'reps': 9,
        })
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['set_number'], 1)
        self.assertEqual(float(resp.data['weight_kg']), 80.0)
        self.assertEqual(resp.data['reps'], 9)

        # Validation error: exercise not in session
        resp_invalid = self.client.post(f'/api/workout-sessions/{session.id}/sets/', {
            'exercise_id': 99999,
            'set_number': 1,
            'weight_kg': 50,
            'reps': 10,
        })
        self.assertEqual(resp_invalid.status_code, status.HTTP_400_BAD_REQUEST)

    # 14. Cardio / Treadmill Logging
    def test_14_add_cardio_metrics(self):
        session = WorkoutSession.objects.create(user=self.user1, title='Cardio Session', status='in_progress')
        s_ex = WorkoutSessionExercise.objects.create(session=session, exercise=self.exercise1, order=1)

        resp = self.client.post(f'/api/workout-sessions/{session.id}/cardio/', {
            'exercise_id': self.exercise1.id,
            'duration_seconds': 600,
            'distance_km': 4.0,
            'speed_kmh': 24.0,
            'incline_percent': 9.0,
        })
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['duration_seconds'], 600)
        self.assertEqual(float(resp.data['distance_km']), 4.0)

    # 15. Exercise Notes
    def test_15_add_exercise_notes(self):
        session = WorkoutSession.objects.create(user=self.user1, title='Notes Session', status='in_progress')
        s_ex = WorkoutSessionExercise.objects.create(session=session, exercise=self.exercise1, order=1)

        resp = self.client.post(f'/api/workout-sessions/{session.id}/notes/', {
            'exercise_id': self.exercise1.id,
            'note': 'Pushed for an extra rep on the last set.',
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        s_ex.refresh_from_db()
        self.assertEqual(s_ex.note, 'Pushed for an extra rep on the last set.')

    # 16. Complete Exercise and Advance
    def test_16_complete_exercise(self):
        session = WorkoutSession.objects.create(user=self.user1, title='Progress Session', status='in_progress')
        s1 = WorkoutSessionExercise.objects.create(session=session, exercise=self.exercise1, order=1, status='in_progress')
        s2 = WorkoutSessionExercise.objects.create(session=session, exercise=self.exercise2, order=2, status='pending')
        session.current_exercise = self.exercise1
        session.save()

        resp = self.client.post(f'/api/workout-sessions/{session.id}/exercises/{self.exercise1.id}/complete/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        s1.refresh_from_db()
        s2.refresh_from_db()
        self.assertEqual(s1.status, 'completed')
        self.assertEqual(s2.status, 'in_progress')
        self.assertEqual(resp.data['current_exercise']['id'], self.exercise2.id)

    # 17. Finish Workout (authoritative calculation)
    def test_17_finish_workout(self):
        session = WorkoutSession.objects.create(
            user=self.user1,
            workout=self.exercise1,
            title='Finish Test',
            status='in_progress',
            started_at=timezone.now() - timedelta(minutes=45),
        )
        s_ex = WorkoutSessionExercise.objects.create(session=session, exercise=self.exercise1, order=1, status='in_progress')
        WorkoutSessionSet.objects.create(session_exercise=s_ex, set_number=1, weight_kg=80, reps=10, is_completed=True)
        WorkoutSessionSet.objects.create(session_exercise=s_ex, set_number=2, weight_kg=85, reps=8, is_completed=True)

        resp = self.client.post(f'/api/workout-sessions/{session.id}/finish/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        session.refresh_from_db()
        self.assertEqual(session.status, 'completed')
        self.assertIsNotNone(session.completed_at)
        self.assertGreater(session.calories_burned, 0)
        self.assertGreater(session.duration_seconds, 0)

        # Verify historical WorkoutLog was created
        log = WorkoutLog.objects.filter(user=self.user1).first()
        self.assertIsNotNone(log)
        self.assertEqual(log.sets.count(), 2)

    # 18. Workout History
    def test_18_workout_history(self):
        session = WorkoutSession.objects.create(
            user=self.user1,
            workout=self.exercise1,
            title='Completed History Session',
            status='completed',
            started_at=timezone.now() - timedelta(hours=2),
            completed_at=timezone.now() - timedelta(hours=1),
            duration_seconds=3600,
            calories_burned=400,
        )

        resp = self.client.get('/api/workout-sessions/history/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]['session_id'], session.id)

    # 19. Dashboard & Streak Logic (with missed-day reset)
    def test_19_dashboard_and_streak_logic(self):
        # Set streak with old date (missed 3 days)
        streak, _ = UserStreak.objects.get_or_create(user=self.user1)
        streak.current_streak = 10
        streak.last_logged_date = timezone.now().date() - timedelta(days=3)
        streak.save()

        resp = self.client.get('/api/dashboard/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # Streak should be reset to 0 since user missed 3 days
        self.assertEqual(resp.data['streak_days'], 0)

    # 20. Security: Unauthorized session access
    def test_20_unauthorized_session_access(self):
        session_user1 = WorkoutSession.objects.create(
            user=self.user1,
            workout=self.exercise1,
            title="User 1's Private Session",
            status='in_progress',
        )

        # Switch client to user2
        token2 = RefreshToken.for_user(self.user2)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token2.access_token}')

        # User 2 attempts to view User 1's session
        resp = self.client.get(f'/api/workout-sessions/{session_user1.id}/')
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    # 21. Security: Cross-user modification rejected
    def test_21_cross_user_modification_prevention(self):
        session_user1 = WorkoutSession.objects.create(
            user=self.user1,
            workout=self.exercise1,
            title="User 1's Private Session",
            status='in_progress',
        )

        token2 = RefreshToken.for_user(self.user2)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token2.access_token}')

        # User 2 attempts to log sets on User 1's session
        resp_sets = self.client.post(f'/api/workout-sessions/{session_user1.id}/sets/', {
            'exercise_id': self.exercise1.id,
            'set_number': 1,
            'weight_kg': 100,
            'reps': 5,
        })
        self.assertEqual(resp_sets.status_code, status.HTTP_404_NOT_FOUND)

        # User 2 attempts to finish User 1's session
        resp_finish = self.client.post(f'/api/workout-sessions/{session_user1.id}/finish/')
        self.assertEqual(resp_finish.status_code, status.HTTP_404_NOT_FOUND)

    # 22. Active session convenience endpoints (no dynamic ID required)
    def test_22_active_session_convenience_endpoints(self):
        # Create active session for user1
        session = WorkoutSession.objects.create(
            user=self.user1,
            title='Convenience Active Session',
            status='in_progress',
        )
        WorkoutSessionExercise.objects.create(session=session, exercise=self.exercise1, order=1, status='in_progress')
        session.current_exercise = self.exercise1
        session.save()

        # Add exercise using /active/add-exercise/
        resp_add = self.client.post('/api/workout-sessions/active/add-exercise/', {'exercise_id': self.exercise2.id})
        self.assertEqual(resp_add.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_add.data['exercises']), 2)

        # Log set using /active/sets/
        resp_set = self.client.post('/api/workout-sessions/active/sets/', {
            'exercise_id': self.exercise1.id,
            'set_number': 1,
            'weight_kg': 60.0,
            'reps': 12,
        })
        self.assertEqual(resp_set.status_code, status.HTTP_201_CREATED)

        # Complete exercise using /active/exercises/<id>/complete/
        resp_comp = self.client.post(f'/api/workout-sessions/active/exercises/{self.exercise1.id}/complete/')
        self.assertEqual(resp_comp.status_code, status.HTTP_200_OK)

        # Finish using /active/finish/
        resp_finish = self.client.post('/api/workout-sessions/active/finish/')
        self.assertEqual(resp_finish.status_code, status.HTTP_200_OK)
        session.refresh_from_db()
        self.assertEqual(session.status, 'completed')

    # 23. Guided Workout Plan Flow across the 4 Wireframe Pages
    def test_23_workout_plan_guided_flow_pages(self):
        # Setup: Create Category and Bodyweight Burn Plan with 5 exercises
        cat, _ = Category.objects.get_or_create(name='Body warm-up')
        plan = WorkoutPlan.objects.create(
            title='Bodyweight Burn',
            description='A high-intensity bodyweight circuit',
            level='beginner',
            estimated_calories=60,
            equipment_note='No equipment',
            category=cat,
            total_time_seconds=720,
            is_active=True,
        )
        plan_exercises_data = [
            {'order': 1, 'title': 'Squat Jump', 'subtitle': 'Legs • Power', 'time_seconds': 45},
            {'order': 2, 'title': 'Push-Up', 'subtitle': 'Chest • Triceps', 'time_seconds': 45},
            {'order': 3, 'title': 'Mountain Climber', 'subtitle': 'Core • Cardio', 'time_seconds': 45},
            {'order': 4, 'title': 'Glute Bridge', 'subtitle': 'Glutes • Hamstrings', 'time_seconds': 45},
            {'order': 5, 'title': 'Plank Hold', 'subtitle': 'Core • Abs', 'time_seconds': 45},
        ]
        for ex in plan_exercises_data:
            WorkoutPlanExercise.objects.create(plan=plan, **ex)

        # ----------------------------------------------------
        # PAGE 4 TEST: Empty State when no active session exists
        # ----------------------------------------------------
        resp_empty = self.client.get('/api/workout-sessions/active/')
        self.assertEqual(resp_empty.status_code, status.HTTP_200_OK)
        self.assertIsNone(resp_empty.data['active_session'])
        self.assertFalse(resp_empty.data['has_active_session'])
        self.assertIn('Add any workout to show your log', resp_empty.data['message'])

        # ----------------------------------------------------
        # PAGE 1 TEST: Workout Plan Detail (Bodyweight Burn)
        # ----------------------------------------------------
        resp_plan = self.client.get(f'/api/plans/{plan.id}/')
        self.assertEqual(resp_plan.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_plan.data['title'], 'Bodyweight Burn')
        self.assertEqual(resp_plan.data['estimated_calories'], 60)
        self.assertEqual(resp_plan.data['calories_burn'], 60)
        self.assertEqual(resp_plan.data['equipment_note'], 'No equipment')
        self.assertEqual(resp_plan.data['category_name'], 'Body warm-up')
        self.assertEqual(resp_plan.data['level_display'], 'BGN')
        self.assertEqual(resp_plan.data['exercise_count'], 5)
        self.assertEqual(len(resp_plan.data['exercises']), 5)
        self.assertEqual(resp_plan.data['exercises'][0]['title'], 'Squat Jump')
        self.assertEqual(resp_plan.data['exercises'][0]['subtitle'], 'Legs • Power')
        self.assertEqual(resp_plan.data['exercises'][0]['time_display'], '45s')

        # ----------------------------------------------------
        # PAGE 2 TEST: Start Guided Session (Step 1 Active)
        # ----------------------------------------------------
        resp_start = self.client.post('/api/workout-sessions/start/', {'plan_id': plan.id, 'resume': False})
        self.assertEqual(resp_start.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_start.data['status'], 'in_progress')
        self.assertTrue(resp_start.data['has_active_session'])
        self.assertEqual(len(resp_start.data['exercises']), 5)

        # Step 1 should be in_progress
        step1 = resp_start.data['exercises'][0]
        self.assertEqual(step1['title'], 'Squat Jump')
        self.assertEqual(step1['subtitle'], 'Legs • Power')
        self.assertEqual(step1['status'], 'in_progress')
        self.assertFalse(step1['is_done'])
        self.assertEqual(step1['target_minutes'], '00')
        self.assertEqual(step1['target_seconds'], '45')
        self.assertEqual(step1['timer_presets'], ['00', '45'])

        # Step 2 should be pending
        step2 = resp_start.data['exercises'][1]
        self.assertEqual(step2['title'], 'Push-Up')
        self.assertEqual(step2['subtitle'], 'Chest • Triceps')
        self.assertEqual(step2['status'], 'pending')
        self.assertFalse(step2['is_done'])

        # ----------------------------------------------------
        # PAGE 3 TEST: Tap 'Next' -> Step 1 Done, Step 2 Active
        # ----------------------------------------------------
        step1_id = step1['id']
        resp_next = self.client.post(f'/api/workout-sessions/active/exercises/{step1_id}/complete/')
        self.assertEqual(resp_next.status_code, status.HTTP_200_OK)

        # Verify step 1 is marked completed / is_done: True
        updated_step1 = resp_next.data['exercises'][0]
        self.assertEqual(updated_step1['status'], 'completed')
        self.assertTrue(updated_step1['is_done'])

        # Verify step 2 is now in_progress
        updated_step2 = resp_next.data['exercises'][1]
        self.assertEqual(updated_step2['status'], 'in_progress')
        self.assertFalse(updated_step2['is_done'])
        self.assertEqual(updated_step2['timer_presets'], ['00', '45'])

        # Verify step 3 remains pending
        updated_step3 = resp_next.data['exercises'][2]
        self.assertEqual(updated_step3['status'], 'pending')

    def test_24_progress_screen_endpoint(self):
        """Verify the Progress screen analytics, volume calculation, metrics, and PRs."""
        self.client.force_authenticate(user=self.user1)

        # 1. Default request (1m)
        resp = self.client.get('/api/progress/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['period'], '1m')
        self.assertIn('date_range_display', resp.data)
        self.assertIn('total_volume_lifted', resp.data)
        self.assertIn('total_volume_display', resp.data)
        self.assertIsInstance(resp.data['volume_chart'], list)
        self.assertGreater(len(resp.data['volume_chart']), 0)

        # Check 4 metrics
        metrics = resp.data['metrics']
        self.assertIn('workouts', metrics)
        self.assertIn('avg_duration', metrics)
        self.assertIn('total_sets', metrics)
        self.assertIn('best_streak', metrics)
        self.assertGreaterEqual(metrics['workouts']['value'], 0)
        self.assertGreaterEqual(metrics['best_streak']['value_days'], 0)

        # Check personal records (Your Best)
        prs = resp.data['personal_records']
        self.assertGreaterEqual(len(prs), 3)
        pr_names = [p['title'] for p in prs]
        self.assertTrue(any('Bench Press' in name for name in pr_names))
        self.assertTrue(any('Squat' in name for name in pr_names))
        self.assertTrue(any('Deadlift' in name for name in pr_names))

        # 2. Test periods: 1w, 3m, all
        for p in ['1w', '3m', 'all']:
            resp_p = self.client.get(f'/api/progress/?period={p}')
            self.assertEqual(resp_p.status_code, status.HTTP_200_OK)
            self.assertEqual(resp_p.data['period'], p)

        # 3. Test alias route /api/workout-sessions/progress/
        resp_alias = self.client.get('/api/workout-sessions/progress/?period=1m')
        self.assertEqual(resp_alias.status_code, status.HTTP_200_OK)

        # 4. Log live completed session and sets, verify volume calculation
        session = WorkoutSession.objects.create(
            user=self.user1,
            title='Heavy Chest Day',
            status='completed',
            duration_seconds=3600,
            completed_at=timezone.now()
        )
        s_ex = WorkoutSessionExercise.objects.create(
            session=session,
            exercise=self.exercise1,
            order=1,
            status='completed'
        )
        WorkoutSessionSet.objects.create(
            session_exercise=s_ex,
            set_number=1,
            weight_kg=100.0,
            reps=10,
            is_completed=True
        )
        WorkoutSessionSet.objects.create(
            session_exercise=s_ex,
            set_number=2,
            weight_kg=100.0,
            reps=5,
            is_completed=True
        )

        resp_updated = self.client.get('/api/progress/?period=1m')
        self.assertEqual(resp_updated.status_code, status.HTTP_200_OK)
        # 100*10 + 100*5 = 1500 kg volume from this session
        self.assertGreaterEqual(resp_updated.data['total_volume_lifted'], 1500.0)
        self.assertGreaterEqual(resp_updated.data['metrics']['total_sets']['value'], 2)

    # 25. Dashboard all four tabs (For You, Browse, Expert Tips, Trending)
    def test_25_dashboard_all_four_tabs_and_expert_tips(self):
        # Create an educational tip
        EducationalContent.objects.create(
            title='Proper Core Bracing',
            content_type='guide',
            description='Learn how to brace core for squats and deadlifts.'
        )

        resp = self.client.get('/api/dashboard/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.data

        # 1. Tabs array includes all 4 wireframe tabs
        self.assertIn('tabs', data)
        self.assertEqual(data['tabs'], ['For You', 'Browse', 'Expert Tips', 'Trending'])

        # 2. Figma User Header & Stat card formatted displays
        self.assertIn('initials', data)
        self.assertIn('streak_display', data)
        self.assertIn('this_week_display', data)
        self.assertIn('calories_burned_display', data)

        # 3. For You tab data with cards formatted for Figma
        self.assertIn('for_you', data)
        self.assertIn('warm_up', data)
        self.assertIn('perfect_for_home', data)
        if data['warm_up']:
            card = data['warm_up'][0]
            self.assertIn('subtitle', card)
            self.assertIn('is_bookmarked', card)
            self.assertIn('duration_display', card)

        # 4. Browse tab data
        self.assertIn('browse', data)
        self.assertIsInstance(data['browse'], list)

        # 5. Expert Tips tab data
        self.assertIn('expert_tips', data)
        self.assertGreaterEqual(len(data['expert_tips']), 1)
        tip_titles = [t['title'] for t in data['expert_tips']]
        self.assertIn('Proper Core Bracing', tip_titles)

        # 6. Trending tab data
        self.assertIn('trending', data)
        self.assertIsInstance(data['trending'], list)

        # 7. Standalone /api/expert-tips/ endpoint
        resp_tips = self.client.get('/api/expert-tips/')
        self.assertEqual(resp_tips.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(resp_tips.data), 1)

        # 8. Workout list filtered by tab=trending
        resp_trending = self.client.get('/api/workouts/?tab=trending')
        self.assertEqual(resp_trending.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(resp_trending.data), 1)

    def test_26_dashboard_and_tab_plans(self):
        """Verify plans are returned across dashboard tabs, standalone /api/plans/, and by ID."""
        cat = Category.objects.create(name='Functional Cardio')
        plan = WorkoutPlan.objects.create(
            title='HIIT Ignition',
            description='Explosive functional cardio routine.',
            total_time_seconds=300,
            estimated_calories=120,
            level='intermediate',
            equipment_note='Kettlebell',
            category=cat,
            is_active=True,
        )
        WorkoutPlanExercise.objects.create(
            plan=plan,
            order=1,
            title='Kettlebell Swing',
            subtitle='Glutes • Hip Hinge',
            description='Drive through hips.',
            time_seconds=45,
        )

        # 1. Standalone /api/plans/ (AllowAny)
        resp_plans = self.client.get('/api/plans/')
        self.assertEqual(resp_plans.status_code, status.HTTP_200_OK)
        plan_ids = [p['id'] for p in resp_plans.data]
        self.assertIn(plan.id, plan_ids)
        target = next(p for p in resp_plans.data if p['id'] == plan.id)
        self.assertEqual(target['title'], 'HIIT Ignition')
        self.assertEqual(target['duration_minutes'], 5)
        self.assertEqual(target['duration_display'], '5 min')
        self.assertEqual(target['level_display'], 'INT')
        self.assertEqual(target['category_name'], 'Functional Cardio')
        self.assertEqual(target['exercise_count'], 1)

        # 2. Standalone /api/plans/<id>/ (AllowAny)
        resp_detail = self.client.get(f'/api/plans/{plan.id}/')
        self.assertEqual(resp_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_detail.data['id'], plan.id)
        self.assertEqual(len(resp_detail.data['exercises']), 1)
        self.assertEqual(resp_detail.data['exercises'][0]['title'], 'Kettlebell Swing')
        self.assertEqual(resp_detail.data['exercises'][0]['time_display'], '45s')

        # 3. /api/dashboard/plans/ and /api/dashboard/plans/<id>/
        resp_dash_plans = self.client.get('/api/dashboard/plans/')
        self.assertEqual(resp_dash_plans.status_code, status.HTTP_200_OK)
        resp_dash_detail = self.client.get(f'/api/dashboard/plans/{plan.id}/')
        self.assertEqual(resp_dash_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_dash_detail.data['title'], 'HIIT Ignition')

        # 4. Main /api/dashboard/ includes plans in root and tab fields
        self.client.force_authenticate(user=self.user1)
        resp_dash = self.client.get('/api/dashboard/')
        self.assertEqual(resp_dash.status_code, status.HTTP_200_OK)
        data = resp_dash.data
        self.assertIn('plans', data)
        self.assertIn('for_you_plans', data)
        self.assertIn('trending_plans', data)
        self.assertIn('browse_plans', data)
        self.assertGreaterEqual(len(data['plans']), 1)

        # Check category plans in browse
        browse_cat = next((b for b in data['browse'] if b['name'] == 'Functional Cardio'), None)
        self.assertIsNotNone(browse_cat)
        self.assertIn('plans', browse_cat)
        self.assertGreaterEqual(len(browse_cat['plans']), 1)
        self.assertEqual(browse_cat['plans'][0]['id'], plan.id)

        # 5. Dedicated tab plan routes
        resp_for_you_plans = self.client.get('/api/dashboard/for-you/plans/')
        self.assertEqual(resp_for_you_plans.status_code, status.HTTP_200_OK)
        resp_browse_plans = self.client.get('/api/dashboard/browse/plans/')
        self.assertEqual(resp_browse_plans.status_code, status.HTTP_200_OK)
        resp_trending_plans = self.client.get('/api/dashboard/trending/plans/')
        self.assertEqual(resp_trending_plans.status_code, status.HTTP_200_OK)

    def test_27_dashboard_cards_have_plans_with_exercises(self):
        """Verify each Figma card in warm_up and perfect_for_home links to a valid WorkoutPlan with exercises."""
        self.client.force_authenticate(user=self.user1)
        resp = self.client.get('/api/dashboard/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.data

        # Check warm_up_plans and perfect_for_home_plans arrays
        self.assertIn('warm_up_plans', data)
        self.assertIn('perfect_for_home_plans', data)
        self.assertGreaterEqual(len(data['warm_up_plans']), 1)
        self.assertGreaterEqual(len(data['perfect_for_home_plans']), 1)

        # Check warm_up Figma cards have valid plan_id and exercises
        figma_warmup_titles = [
            '5 Min Bodyweight Burn: Your Second Strenght Class',
            '20-Min Yoga Restoreative Class',
        ]
        checked_warmups = 0
        for card in data['warm_up']:
            if card.get('title') in figma_warmup_titles:
                plan_id = card.get('plan_id')
                self.assertIsNotNone(plan_id, f"Card '{card.get('title')}' in warm_up should have a plan_id")
                resp_plan = self.client.get(f'/api/plans/{plan_id}/')
                self.assertEqual(resp_plan.status_code, status.HTTP_200_OK)
                self.assertIn('exercises', resp_plan.data)
                self.assertGreaterEqual(len(resp_plan.data['exercises']), 1)
                checked_warmups += 1
        self.assertGreaterEqual(checked_warmups, 1)

        # Check perfect_for_home Figma cards have valid plan_id and exercises
        figma_home_titles = [
            '5 sets squats for increase leg strength.',
            '5 min morning mobility for lose body.',
        ]
        checked_homes = 0
        for card in data['perfect_for_home']:
            if card.get('title') in figma_home_titles:
                plan_id = card.get('plan_id')
                self.assertIsNotNone(plan_id, f"Card '{card.get('title')}' in perfect_for_home should have a plan_id")
                resp_plan = self.client.get(f'/api/plans/{plan_id}/')
                self.assertEqual(resp_plan.status_code, status.HTTP_200_OK)
                self.assertIn('exercises', resp_plan.data)
                self.assertGreaterEqual(len(resp_plan.data['exercises']), 1)
                checked_homes += 1
        self.assertGreaterEqual(checked_homes, 1)

    def test_28_dashboard_plans_for_you_varies_by_user_units(self):
        """Verify for_you_plans differs based on UserUnits model data (distance/cardio vs weight/lifting)."""
        from authentication.models import UserUnits

        # Create two distinct plans: one cardio/distance, one strength/lifting
        cardio_plan = WorkoutPlan.objects.create(
            title='10k Endurance Running Sprint',
            description='Endurance cardio running workout for speed and distance.',
            level='intermediate',
            equipment_note='Treadmill',
            is_active=True,
        )
        strength_plan = WorkoutPlan.objects.create(
            title='Heavy Barbell Strength & Power',
            description='Heavy weight lifting, muscle building, and squat strength.',
            level='hard',
            equipment_note='Barbell and plates',
            is_active=True,
        )

        # User 1: distance focused (e.g. miles)
        units1, _ = UserUnits.objects.get_or_create(user=self.user1)
        units1.distance = 'miles'
        units1.weight = 'kg'
        units1.save()

        # User 2: weight focused (e.g. lbs)
        units2, _ = UserUnits.objects.get_or_create(user=self.user2)
        units2.distance = 'km'
        units2.weight = 'lbs'
        units2.save()

        # Query dashboard for User 1
        self.client.force_authenticate(user=self.user1)
        resp1 = self.client.get('/api/dashboard/')
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)
        user1_plans = [p['title'] for p in resp1.data['for_you_plans']]
        self.assertIn(cardio_plan.title, user1_plans)

        # Full tab for User 1
        resp1_tab = self.client.get('/api/dashboard/for-you/plans/')
        self.assertEqual(resp1_tab.status_code, status.HTTP_200_OK)
        user1_tab_plans = [p['title'] for p in resp1_tab.data]
        self.assertIn(cardio_plan.title, user1_tab_plans)
        self.assertIn(strength_plan.title, user1_tab_plans)
        self.assertLess(user1_tab_plans.index(cardio_plan.title), user1_tab_plans.index(strength_plan.title))

        # Query dashboard for User 2
        self.client.force_authenticate(user=self.user2)
        resp2 = self.client.get('/api/dashboard/')
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        user2_plans = [p['title'] for p in resp2.data['for_you_plans']]
        self.assertIn(strength_plan.title, user2_plans)

        # Full tab for User 2
        resp2_tab = self.client.get('/api/dashboard/for-you/plans/')
        self.assertEqual(resp2_tab.status_code, status.HTTP_200_OK)
        user2_tab_plans = [p['title'] for p in resp2_tab.data]
        self.assertIn(strength_plan.title, user2_tab_plans)
        self.assertIn(cardio_plan.title, user2_tab_plans)
        self.assertLess(user2_tab_plans.index(strength_plan.title), user2_tab_plans.index(cardio_plan.title))

    def test_29_dashboard_plans_for_you_matches_user_workout_profile(self):
        """Verify for_you_plans matches UserWorkoutProfile (goal, location, level, duration)."""
        from authentication.models import UserWorkoutProfile

        # Plan A: Fat loss at home for beginner, 30 min
        home_fat_loss = WorkoutPlan.objects.create(
            title='Home Fat Burn High Intensity',
            description='Cardio and core for shedding fat at home.',
            goal='fat_loss',
            location='home',
            level='beginner',
            min_session_duration=20,
            max_session_duration=40,
            total_time_seconds=1800,
            is_active=True,
        )

        # Plan B: Muscle gain at gym for intermediate, 60 min
        gym_muscle = WorkoutPlan.objects.create(
            title='Gym Hypertrophy & Muscle Builder',
            description='Heavy lifting at gym for muscle building.',
            goal='muscle_gain',
            location='gym',
            level='intermediate',
            min_session_duration=45,
            max_session_duration=75,
            total_time_seconds=3600,
            is_active=True,
        )

        # User 1 sets workout profile: Fat Loss at Home
        UserWorkoutProfile.objects.update_or_create(
            user=self.user1,
            defaults={
                'goal': 'fat_loss',
                'location': 'home',
                'level': 'beginner',
                'session_duration': 30,
                'workout_days': 4,
            }
        )

        # User 2 sets workout profile: Muscle Gain at Gym
        UserWorkoutProfile.objects.update_or_create(
            user=self.user2,
            defaults={
                'goal': 'muscle_gain',
                'location': 'gym',
                'level': 'intermediate',
                'session_duration': 60,
                'workout_days': 5,
            }
        )

        # Test User 1 recommendation
        self.client.force_authenticate(user=self.user1)
        resp1 = self.client.get('/api/dashboard/')
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)
        user1_plans = [p['title'] for p in resp1.data['for_you_plans']]
        self.assertIn(home_fat_loss.title, user1_plans)

        resp1_tab = self.client.get('/api/dashboard/for-you/plans/')
        self.assertEqual(resp1_tab.status_code, status.HTTP_200_OK)
        user1_tab = [p['title'] for p in resp1_tab.data]
        self.assertIn(home_fat_loss.title, user1_tab)
        self.assertIn(gym_muscle.title, user1_tab)
        self.assertLess(user1_tab.index(home_fat_loss.title), user1_tab.index(gym_muscle.title))

        # Test User 2 recommendation
        self.client.force_authenticate(user=self.user2)
        resp2 = self.client.get('/api/dashboard/')
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        user2_plans = [p['title'] for p in resp2.data['for_you_plans']]
        self.assertIn(gym_muscle.title, user2_plans)

        resp2_tab = self.client.get('/api/dashboard/for-you/plans/')
        self.assertEqual(resp2_tab.status_code, status.HTTP_200_OK)
        user2_tab = [p['title'] for p in resp2_tab.data]
        self.assertIn(gym_muscle.title, user2_tab)
        self.assertIn(home_fat_loss.title, user2_tab)
        self.assertLess(user2_tab.index(gym_muscle.title), user2_tab.index(home_fat_loss.title))

        # Test GET /api/auth/workout-profile/ for User 1 (completed: all 5 fields set)
        self.client.force_authenticate(user=self.user1)
        get_resp1 = self.client.get('/api/auth/workout-profile/')
        self.assertEqual(get_resp1.status_code, status.HTTP_200_OK)
        self.assertTrue(get_resp1.data['is_completed'])
        self.assertEqual(get_resp1.data['goal'], 'fat_loss')

        # Test GET /api/auth/workout-profile/ for a new user with no profile (is_completed: false)
        new_user = User.objects.create_user(
            email='newuser_profile@example.com',
            username='newuser_profile',
            password='TestPassword123!',
            is_active=True,
            is_verified=True,
        )
        self.client.force_authenticate(user=new_user)
        get_resp_new = self.client.get('/api/auth/workout-profile/')
        self.assertEqual(get_resp_new.status_code, status.HTTP_200_OK)
        self.assertFalse(get_resp_new.data['is_completed'])
        self.assertIsNone(get_resp_new.data['goal'])

        # Test partial profile with missing fields -> is_completed must be false
        partial_user = User.objects.create_user(
            email='partial_profile@example.com',
            username='partial_profile',
            password='TestPassword123!',
            is_active=True,
            is_verified=True,
        )
        # Profile exists but goal is missing/null
        UserWorkoutProfile.objects.create(
            user=partial_user,
            goal=None,
            level='beginner',
            location='home',
            workout_days=3,
            session_duration=30,
        )
        self.client.force_authenticate(user=partial_user)
        partial_resp = self.client.get('/api/auth/workout-profile/')
        self.assertEqual(partial_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(partial_resp.data['is_completed'])

        # Update partial profile with PUT to complete all fields
        put_resp = self.client.put('/api/auth/workout-profile/', {
            'goal': 'endurance',
            'location': 'home',
            'level': 'advanced',
            'workout_days': 6,
            'session_duration': 50,
        })
        self.assertEqual(put_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(put_resp.data['goal'], 'endurance')
        self.assertTrue(put_resp.data['is_completed'])


class AdminContentEditingTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email='content-admin@example.com',
            username='contentadmin',
            password='Password123!',
            is_active=True,
            is_verified=True,
            is_staff=True,
        )
        self.admin.groups.add(Group.objects.get(name='HYKX Legacy API'))
        self.client.force_authenticate(user=self.admin)
        self.category = Category.objects.create(name='Machines')
        self.equipment = Equipment.objects.create(
            category=self.category,
            title='Cable machine',
        )

    def test_workout_steps_and_equipment_can_be_replaced_from_multipart_form(self):
        create_response = self.client.post('/api/admin/workouts/', {
            'title': 'Cable row',
            'duration_minutes': '20',
            'level': 'beginner',
            'flag': 'gym',
            'equipment_json': json.dumps([self.equipment.id]),
            'steps_json': json.dumps([
                {'description': 'Sit upright.'},
                {'description': 'Pull the handle toward your torso.'},
            ]),
            'is_active': 'true',
        }, format='multipart')

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        workout = Workout.objects.get(pk=create_response.data['id'])
        self.assertEqual(workout.steps.count(), 2)
        self.assertEqual(list(workout.equipment.values_list('id', flat=True)), [self.equipment.id])

        update_response = self.client.put(f'/api/admin/workouts/{workout.id}/', {
            'equipment_json': json.dumps([]),
            'steps_json': json.dumps([{'description': 'Use a controlled tempo.'}]),
        }, format='multipart')

        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        workout.refresh_from_db()
        self.assertEqual(workout.equipment.count(), 0)
        self.assertEqual(
            list(workout.steps.values_list('description', flat=True)),
            ['Use a controlled tempo.'],
        )

    def test_workout_plan_exercises_can_be_saved_from_multipart_form(self):
        response = self.client.post('/api/admin/plans/', {
            'title': 'Starter strength',
            'description': 'A simple starter plan.',
            'goal': 'strength',
            'location': 'gym',
            'level': 'beginner',
            'min_session_duration': '20',
            'max_session_duration': '30',
            'min_days_per_week': '2',
            'max_days_per_week': '3',
            'total_time_seconds': '1200',
            'estimated_calories': '120',
            'is_active': 'true',
            'exercises_json': json.dumps([{
                'order': 1,
                'title': 'Cable row',
                'subtitle': 'Back',
                'target_muscles': ['back'],
                'description': 'Pull with control.',
                'time_seconds': 45,
            }]),
        }, format='multipart')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        plan = WorkoutPlan.objects.get(pk=response.data['id'])
        self.assertEqual(plan.exercises.count(), 1)
        self.assertEqual(plan.exercises.get().title, 'Cable row')

