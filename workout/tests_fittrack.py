import io
from unittest.mock import patch
from PIL import Image

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from rest_framework import status
from rest_framework.test import APITestCase

from dashboard.models import UserSubscription
from workout.models import Category, Equipment, Workout, WorkoutStep, WorkoutLog, WorkoutSet, UserStreak, PersonalRecord

User = get_user_model()


def create_dummy_image(filename="test.jpg", format="JPEG"):
    file_obj = io.BytesIO()
    image = Image.new("RGB", (100, 100), color=(73, 109, 137))
    image.save(file_obj, format=format)
    file_obj.seek(0)
    file_obj.name = filename
    return file_obj


class FitTrackFeatureTests(APITestCase):
    def setUp(self):
        # Users
        self.user1 = User.objects.create_user(
            email='user1@fittrack.test',
            username='AlexTrainer',
            password='TestPassword123!',
            is_active=True,
            is_verified=True,
        )
        self.user2 = User.objects.create_user(
            email='user2@fittrack.test',
            username='BobAthlete',
            password='TestPassword123!',
            is_active=True,
            is_verified=True,
        )

        # Core categories
        self.cat_shoulders = Category.objects.get_or_create(
            name='Shoulders',
            defaults={'slug': 'shoulders', 'body_region': 'upper_body', 'icon': 'body-shoulders'}
        )[0]
        self.cat_chest = Category.objects.get_or_create(
            name='Chest',
            defaults={'slug': 'chest', 'body_region': 'upper_body', 'icon': 'body-chest'}
        )[0]
        self.cat_back = Category.objects.get_or_create(
            name='Back',
            defaults={'slug': 'back', 'body_region': 'upper_body', 'icon': 'body-back'}
        )[0]
        self.cat_arms = Category.objects.get_or_create(
            name='Arms',
            defaults={'slug': 'arms', 'body_region': 'upper_body', 'icon': 'body-arms'}
        )[0]
        self.cat_legs = Category.objects.get_or_create(
            name='Legs',
            defaults={'slug': 'legs', 'body_region': 'lower_body', 'icon': 'body-legs'}
        )[0]
        self.cat_core = Category.objects.get_or_create(
            name='Core',
            defaults={'slug': 'core', 'body_region': 'core', 'icon': 'body-core'}
        )[0]

        # Equipment
        self.eq_dumbbell = Equipment.objects.create(
            title='Dumbbell',
            description='Adjustable dumbbells for free weight training'
        )
        self.eq_barbell = Equipment.objects.create(
            title='Barbell',
            description='Olympic barbell with weight plates'
        )

        # Workouts
        self.w_shoulder_press = Workout.objects.create(
            title='Dumbbell Shoulder Press',
            level='beginner',
            flag='gym',
            duration_minutes=25,
            calories=180,
            sets='3-4',
            reps='10-12',
            rest='60s',
            target_muscles=['Anterior Deltoids', 'Lateral Deltoids', 'Triceps'],
            category=self.cat_shoulders,
            is_active=True
        )
        self.w_shoulder_press.equipment.add(self.eq_dumbbell)

        WorkoutStep.objects.create(
            workout=self.w_shoulder_press,
            order=1,
            description='Sit on bench with dumbbells at shoulder level, palms facing forward.'
        )
        WorkoutStep.objects.create(
            workout=self.w_shoulder_press,
            order=2,
            description='Push weights overhead smoothly until arms are extended but not locked.'
        )
        WorkoutStep.objects.create(
            workout=self.w_shoulder_press,
            order=3,
            description='Lower slowly back to ear level and repeat.'
        )

        self.w_bench_press = Workout.objects.create(
            title='Barbell Bench Press',
            level='intermediate',
            flag='gym',
            duration_minutes=30,
            calories=220,
            sets='4',
            reps='8-10',
            rest='90s',
            target_muscles=['Pectoralis Major', 'Triceps', 'Front Delts'],
            category=self.cat_chest,
            is_active=True
        )
        self.w_bench_press.equipment.add(self.eq_barbell)

        self.w_squats = Workout.objects.create(
            title='Barbell Back Squat',
            level='hard',
            flag='gym',
            duration_minutes=35,
            calories=280,
            sets='5',
            reps='5',
            rest='120s',
            target_muscles=['Quadriceps', 'Glutes', 'Hamstrings'],
            category=self.cat_legs,
            is_active=True
        )
        self.w_squats.equipment.add(self.eq_barbell)

    # ------------------------------------------------------------------------
    # Feature A: Home Screen Tests
    # ------------------------------------------------------------------------
    def test_home_screen_unauthenticated(self):
        url = reverse('fittrack-home')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data

        self.assertIn('greeting', data)
        self.assertIn('subtitle', data)
        self.assertIn('user_stats', data)
        self.assertEqual(data['user_stats']['streak_days'], 0)
        self.assertIn('quick_actions', data)
        self.assertEqual(
            [action['action_url'] for action in data['quick_actions']],
            ['/api/equipment/scan/', '/api/fittrack/workouts/', '/api/progress/'],
        )
        self.assertIn('body_regions', data)
        self.assertIn('categories', data)
        self.assertIn('featured_workouts', data)
        self.assertIn('bottom_navigation', data)

    def test_home_screen_authenticated(self):
        self.client.force_authenticate(user=self.user1)

        # Create a log and streak
        UserStreak.objects.create(user=self.user1, current_streak=7, longest_streak=10)
        WorkoutLog.objects.create(
            user=self.user1,
            workout=self.w_shoulder_press,
            duration_minutes=25,
            calories_burned=180
        )

        url = reverse('fittrack-home')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data

        self.assertIn('AlexTrainer', data['greeting'])
        self.assertEqual(data['user_stats']['streak_days'], 7)
        self.assertEqual(data['user_stats']['weekly_workouts'], 1)
        self.assertEqual(data['user_stats']['calories_burned'], 180)
        self.assertEqual(len(data['recent_activity']), 1)
        self.assertEqual(data['recent_activity'][0]['workout_id'], self.w_shoulder_press.id)

    # ------------------------------------------------------------------------
    # Feature B: Categories & Body Part Filters Tests
    # ------------------------------------------------------------------------
    def test_category_listing_all(self):
        url = reverse('fittrack-workout-categories')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data

        slugs = [c['slug'] for c in data]
        for expected in ['shoulders', 'chest', 'back', 'arms', 'legs', 'core']:
            self.assertIn(expected, slugs)

        # Check shoulder category fields
        shoulders = next(c for c in data if c['slug'] == 'shoulders')
        self.assertEqual(shoulders['body_region'], 'upper_body')
        self.assertEqual(shoulders['icon'], 'body-shoulders')
        self.assertGreaterEqual(shoulders['workout_count'], 1)

    def test_category_filter_upper_body(self):
        url = f"{reverse('fittrack-workout-categories')}?region=upper_body"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for cat in response.data:
            self.assertEqual(cat['body_region'], 'upper_body')

    def test_category_filter_lower_body(self):
        url = f"{reverse('fittrack-workout-categories')}?region=lower_body"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for cat in response.data:
            self.assertEqual(cat['body_region'], 'lower_body')

    def test_category_filter_core(self):
        url = f"{reverse('fittrack-workout-categories')}?region=core"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for cat in response.data:
            self.assertEqual(cat['body_region'], 'core')

    def test_category_filter_invalid_region(self):
        url = f"{reverse('fittrack-workout-categories')}?region=invalid_region"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Invalid region', response.data['detail'])

    # ------------------------------------------------------------------------
    # Feature C: Workout Listing & Filtering Tests
    # ------------------------------------------------------------------------
    def test_workout_list_pagination(self):
        url = f"{reverse('fittrack-workout-list')}?page=1&page_size=2"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data

        self.assertIn('count', data)
        self.assertEqual(data['page'], 1)
        self.assertEqual(data['page_size'], 2)
        self.assertEqual(len(data['results']), 2)
        self.assertIsNotNone(data['next'])

    def test_workout_list_filter_category_slug(self):
        url = f"{reverse('fittrack-workout-list')}?category=shoulders"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for item in response.data['results']:
            self.assertEqual(item['category']['slug'], 'shoulders')

    def test_workout_list_filter_body_region(self):
        url = f"{reverse('fittrack-workout-list')}?body_region=lower_body"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(len(response.data['results']) >= 1)
        for item in response.data['results']:
            self.assertEqual(item['body_region'], 'lower_body')

    def test_workout_list_filter_difficulty(self):
        url = f"{reverse('fittrack-workout-list')}?difficulty=beginner"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for item in response.data['results']:
            self.assertEqual(item['difficulty'], 'beginner')

    def test_workout_list_filter_difficulty_advanced_mapping(self):
        url = f"{reverse('fittrack-workout-list')}?difficulty=advanced"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for item in response.data['results']:
            self.assertEqual(item['level'], 'hard')

    def test_workout_list_search(self):
        url = f"{reverse('fittrack-workout-list')}?search=Shoulder"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(len(response.data['results']) >= 1)
        self.assertIn('Shoulder', response.data['results'][0]['name'])

    def test_workout_list_invalid_params(self):
        # Invalid page
        res1 = self.client.get(f"{reverse('fittrack-workout-list')}?page=abc")
        self.assertEqual(res1.status_code, status.HTTP_400_BAD_REQUEST)

        # Invalid page_size
        res2 = self.client.get(f"{reverse('fittrack-workout-list')}?page_size=500")
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)

        # Invalid difficulty
        res3 = self.client.get(f"{reverse('fittrack-workout-list')}?difficulty=impossible")
        self.assertEqual(res3.status_code, status.HTTP_400_BAD_REQUEST)

        # Invalid body_region
        res4 = self.client.get(f"{reverse('fittrack-workout-list')}?body_region=space")
        self.assertEqual(res4.status_code, status.HTTP_400_BAD_REQUEST)

    def test_workout_list_empty_results(self):
        url = f"{reverse('fittrack-workout-list')}?search=NonExistentWorkoutTitle123456"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)
        self.assertEqual(len(response.data['results']), 0)

    def test_unversioned_workout_list_body_region_pagination_and_sorting(self):
        self.client.force_authenticate(user=self.user1)

        # Core filter with pagination
        res_core = self.client.get(f"{reverse('workout-list')}?body_region=core&page=1&page_size=50")
        self.assertEqual(res_core.status_code, status.HTTP_200_OK)
        self.assertIn('results', res_core.data)
        self.assertTrue(len(res_core.data['results']) >= 1)
        self.assertTrue(all(item['body_region'] == 'core' for item in res_core.data['results']))

        # Unfiltered paginated response should be sorted by (body_region, category.name, -id)
        res_all = self.client.get(f"{reverse('workout-list')}?page=1&page_size=50")
        self.assertEqual(res_all.status_code, status.HTTP_200_OK)
        sort_keys = [
            (item['body_region'], item['category']['name'])
            for item in res_all.data['results']
        ]
        self.assertEqual(sort_keys, sorted(sort_keys))

        # Invalid body_region returns 400
        res_bad = self.client.get(f"{reverse('workout-list')}?body_region=space&page=1&page_size=50")
        self.assertEqual(res_bad.status_code, status.HTTP_400_BAD_REQUEST)

        # Unpaginated call keeps plain list contract
        res_plain = self.client.get(f"{reverse('workout-list')}?body_region=lower_body")
        self.assertEqual(res_plain.status_code, status.HTTP_200_OK)
        self.assertIsInstance(res_plain.data, list)
        self.assertTrue(all(item['body_region'] == 'lower_body' for item in res_plain.data))

    # ------------------------------------------------------------------------
    # Feature D: Workout Details Tests
    # ------------------------------------------------------------------------
    def test_workout_detail_by_id(self):
        UserSubscription.objects.create(
            user=self.user1,
            status='active',
            current_period_end=timezone.now() + timedelta(days=30),
        )
        self.client.force_authenticate(user=self.user1)
        url = reverse('fittrack-workout-detail-pk', kwargs={'pk': self.w_shoulder_press.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data

        self.assertEqual(data['id'], self.w_shoulder_press.id)
        self.assertEqual(data['name'], 'Dumbbell Shoulder Press')
        self.assertEqual(data['sets'], '3-4')
        self.assertEqual(data['reps'], '10-12')
        self.assertEqual(data['rest'], '60s')
        self.assertTrue(len(data['instructions']) == 3)
        self.assertEqual(data['instructions'][0]['order'], 1)
        self.assertEqual(data['instructions'][0]['text'], 'Sit on bench with dumbbells at shoulder level, palms facing forward.')
        self.assertTrue(len(data['required_equipment']) >= 1)
        self.assertEqual(data['required_equipment'][0]['title'], 'Dumbbell')
        self.assertIn('related_workouts', data)

    def test_workout_detail_not_found(self):
        url = reverse('fittrack-workout-detail-pk', kwargs={'pk': 999999})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # ------------------------------------------------------------------------
    # Feature E: Equipment Scanning Integration Tests
    # ------------------------------------------------------------------------
    def test_equipment_scan_no_file(self):
        self.client.force_authenticate(user=self.user1)
        url = reverse('fittrack-equipment-scan')
        response = self.client.post(url, {})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_equipment_scan_invalid_file_format(self):
        self.client.force_authenticate(user=self.user1)
        url = reverse('fittrack-equipment-scan')
        file_obj = io.BytesIO(b'dummy pdf content')
        file_obj.name = 'test.pdf'
        response = self.client.post(url, {'image': file_obj}, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Unsupported image format', response.data['detail'])

    @patch('cloudinary.models.CloudinaryField.pre_save', return_value='')
    @patch('workout.views.identify_equipment_with_gemini')
    def test_equipment_scan_success(self, mock_gemini, _mock_upload):
        self.client.force_authenticate(user=self.user1)
        mock_gemini.return_value = ('dumbbell', 0.95, ['Dumbbell', 'Free weights'], None)

        url = reverse('fittrack-equipment-scan')
        img = create_dummy_image()
        response = self.client.post(url, {'image': img}, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data

        self.assertEqual(data['status'], 'completed')
        self.assertEqual(data['match']['equipment']['title'], 'Dumbbell')
        self.assertTrue(len(data['recommended_workouts']) >= 1)
        self.assertEqual(data['recommended_workouts'][0]['id'], self.w_shoulder_press.id)

    @patch('cloudinary.models.CloudinaryField.pre_save', return_value='')
    @patch('workout.views.identify_equipment_with_gemini')
    def test_equipment_scan_low_confidence_fallback(self, mock_gemini, _mock_upload):
        self.client.force_authenticate(user=self.user1)
        mock_gemini.return_value = ('unknown machine', 0.35, [], None)

        url = reverse('fittrack-equipment-scan')
        img = create_dummy_image()
        response = self.client.post(url, {'image': img}, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data

        self.assertIn(data['status'], ['low_confidence', 'no_match'])
        self.assertIn('suggested_equipment', data)

    # ------------------------------------------------------------------------
    # Feature F: User Workout Progress Tests
    # ------------------------------------------------------------------------
    def test_workout_complete_unauthenticated(self):
        url = reverse('fittrack-workout-complete', kwargs={'pk': self.w_shoulder_press.id})
        response = self.client.post(url, {})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_workout_complete_success(self):
        self.client.force_authenticate(user=self.user1)
        from dashboard.models import UserSubscription
        UserSubscription.objects.create(user=self.user1, status='active')
        url = reverse('fittrack-workout-complete', kwargs={'pk': self.w_shoulder_press.id})

        payload = {
            'duration_minutes': 28,
            'calories_burned': 210,
            'note': 'Strong session with 22.5kg',
            'completed_sets': [
                {'kg': 18.0, 'reps': 12, 'is_checked': True},
                {'kg': 20.0, 'reps': 10, 'is_checked': True},
                {'kg': 22.5, 'reps': 8, 'is_checked': True},
            ]
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data

        self.assertEqual(data['status'], 'success')
        self.assertEqual(data['log']['workout_id'], self.w_shoulder_press.id)
        self.assertEqual(data['log']['sets_count'], 3)
        self.assertEqual(data['streak']['current_streak'], 1)

        # Check DB
        self.assertTrue(WorkoutLog.objects.filter(user=self.user1, workout=self.w_shoulder_press).exists())
        self.assertEqual(WorkoutSet.objects.filter(log__user=self.user1).count(), 3)
        # Check PersonalRecord created
        pr = PersonalRecord.objects.filter(user=self.user1, exercise_name=self.w_shoulder_press.title).first()
        self.assertIsNotNone(pr)
        self.assertEqual(float(pr.weight_kg), 22.5)

    def test_progress_history_authenticated_and_user_isolation(self):
        # Create log for user1
        log1 = WorkoutLog.objects.create(
            user=self.user1,
            workout=self.w_shoulder_press,
            duration_minutes=25,
            calories_burned=180,
            note='Alex log'
        )
        WorkoutSet.objects.create(log=log1, kg=20.0, reps=10)

        # Create log for user2
        log2 = WorkoutLog.objects.create(
            user=self.user2,
            workout=self.w_bench_press,
            duration_minutes=40,
            calories_burned=300,
            note='Bob private log'
        )

        # Authenticate as user1
        self.client.force_authenticate(user=self.user1)
        url = reverse('fittrack-workout-progress-history')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data

        self.assertEqual(data['summary']['total_completed_workouts'], 1)
        self.assertEqual(data['summary']['total_minutes_trained'], 25)
        self.assertEqual(data['summary']['total_calories_burned'], 180)
        self.assertEqual(len(data['results']), 1)
        self.assertEqual(data['results'][0]['workout_id'], self.w_shoulder_press.id)
        # Verify user2's log is NOT in user1's history
        for item in data['results']:
            self.assertNotEqual(item['workout_id'], self.w_bench_press.id)
            self.assertNotEqual(item['note'], 'Bob private log')

    def test_progress_endpoint(self):
        self.client.force_authenticate(user=self.user1)
        url = reverse('workout-progress')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data

        self.assertIn('total_volume_lifted', data)
        self.assertIn('volume_chart', data)
        self.assertIn('metrics', data)
        self.assertIn('personal_records', data)


    def test_today_progress_with_date_range_params(self):
        from django.utils import timezone
        today = timezone.now().date()

        self.client.force_authenticate(user=self.user1)

        url1 = f"/api/progress/?start_date={today}&end_date={today}"
        res1 = self.client.get(url1)
        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        data1 = res1.data

        self.assertEqual(data1['start_date'], str(today))
        self.assertEqual(data1['end_date'], str(today))
        self.assertEqual(data1['period'], 'today')
        self.assertIn('date_range_display', data1)
        self.assertIn('total_volume_lifted', data1)
        self.assertIn('total_volume_display', data1)
        self.assertIn('volume_unit', data1)
        self.assertIn('volume_chart', data1)
        self.assertIn('metrics', data1)
        self.assertIn('personal_records', data1)
        self.assertIn('workouts', data1['metrics'])
        self.assertIn('avg_duration', data1['metrics'])
        self.assertIn('total_sets', data1['metrics'])
        self.assertIn('best_streak', data1['metrics'])

    def test_today_progress_with_completed_workout_calculates_actual_today_stats(self):
        from django.utils import timezone
        today = timezone.now().date()

        self.client.force_authenticate(user=self.user1)

        # Log a completed workout today with sets: 2 sets of 50kg x 10 reps = 1000 kg volume
        log = WorkoutLog.objects.create(
            user=self.user1,
            workout=self.w_bench_press,
            duration_minutes=35,
            calories_burned=220,
            note='Today chest session'
        )
        WorkoutSet.objects.create(log=log, kg=50.0, reps=10, is_checked=True)
        WorkoutSet.objects.create(log=log, kg=50.0, reps=10, is_checked=True)

        url = f"/api/progress/?start_date={today}&end_date={today}"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data

        self.assertEqual(data['period'], 'today')
        self.assertEqual(data['start_date'], str(today))
        self.assertEqual(data['end_date'], str(today))
        self.assertEqual(data['total_volume_lifted'], 1000.0)
        self.assertEqual(data['total_volume_display'], '1,000 kg')
        self.assertEqual(data['metrics']['workouts']['value'], 1)
        self.assertEqual(data['metrics']['avg_duration']['value_minutes'], 35)
        self.assertEqual(data['metrics']['total_sets']['value'], 2)
        self.assertEqual(len(data['volume_chart']), 1)
        self.assertEqual(data['volume_chart'][0]['volume'], 1000.0)
        self.assertEqual(data['volume_chart'][0]['date'], str(today))

    def test_exercise_and_equipment_images_not_null(self):
        url = reverse('fittrack-workout-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for w in response.data['results']:
            self.assertIsNotNone(w['image'], f"Workout {w['id']} has null image")
            self.assertIsNotNone(w['thumbnail_url'], f"Workout {w['id']} has null thumbnail_url")

        UserSubscription.objects.create(
            user=self.user1,
            status='active',
            current_period_end=timezone.now() + timedelta(days=30),
        )
        self.client.force_authenticate(user=self.user1)
        detail_url = reverse('fittrack-workout-detail-pk', kwargs={'pk': self.w_shoulder_press.id})
        d_res = self.client.get(detail_url)
        self.assertEqual(d_res.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(d_res.data['image'])
        for eq in d_res.data['required_equipment']:
            self.assertIsNotNone(eq['image'], f"Equipment {eq['title']} has null image")
