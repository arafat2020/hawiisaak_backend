import json
from datetime import date, timedelta
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from workout.models import (
    Category, Workout, WorkoutPlan, WorkoutPlanDay,
    WorkoutPlanExercise, WorkoutSession, WorkoutSessionExercise,
    WorkoutSessionSet, UserStreak, PersonalRecord, WorkoutLog, WorkoutSet,
)
from dashboard.models import Subscription, UserSubscription

User = get_user_model()


class BespokePlansAndFeaturesTestCase(APITestCase):

    def setUp(self):
        # Create users
        self.user1 = User.objects.create_user(
            email='alice@example.com',
            password='StrongPass123',
            username='alice',
            is_active=True,
            is_verified=True,
        )
        self.user2 = User.objects.create_user(
            email='bob@example.com',
            password='StrongPass123',
            username='bob',
            is_active=True,
            is_verified=True,
        )

        # Create Category
        self.cat_strength = Category.objects.create(name='Strength', slug='strength', body_region='upper_body')
        self.cat_home = Category.objects.create(name='Home', slug='home-cat', body_region='upper_body')

        # Create Sample Workouts
        self.workout_bench = Workout.objects.create(
            title='Barbell Bench Press',
            level='intermediate',
            flag='gym',
            target_muscles=['Chest', 'Shoulders', 'Triceps'],
            category=self.cat_strength,
            duration_minutes=15,
            calories=120,
            is_active=True,
        )
        self.workout_pullup = Workout.objects.create(
            title='Assisted Pull-Up',
            level='beginner',
            flag='gym',
            target_muscles=['Back', 'Biceps'],
            category=self.cat_strength,
            duration_minutes=15,
            calories=120,
            is_active=True,
        )
        self.workout_squat = Workout.objects.create(
            title='Front Plank (from knees)',
            level='beginner',
            flag='gym',
            target_muscles=['Core', 'Total Abdominals'],
            category=self.cat_strength,
            duration_minutes=10,
            calories=80,
            is_active=True,
        )

        # Create Bespoke Multi-day Plan (Resistance Training)
        self.gym_plan = WorkoutPlan.objects.create(
            title='Resistance Training - Full Body Split Program',
            description='4-day bespoke resistance program',
            goal='muscle_gain',
            location='gym',
            level='intermediate',
            category=self.cat_strength,
            is_active=True,
        )
        # 4 Plan Days
        self.day1 = WorkoutPlanDay.objects.create(
            plan=self.gym_plan,
            day_number=1,
            day_name='Day 1',
            split_name='Push',
            title='Day 1: Push',
            focus='Chest, shoulders, triceps',
            is_rest_day=False,
            order=1,
        )
        self.day2 = WorkoutPlanDay.objects.create(
            plan=self.gym_plan,
            day_number=2,
            day_name='Day 2',
            split_name='Pull',
            title='Day 2: Pull',
            focus='Back, biceps, lower back',
            is_rest_day=False,
            order=2,
        )
        self.day3 = WorkoutPlanDay.objects.create(
            plan=self.gym_plan,
            day_number=3,
            day_name='Day 3',
            split_name='Legs',
            title='Day 3: Legs',
            focus='Quadriceps, hamstrings, calves, core',
            is_rest_day=False,
            order=3,
        )
        self.day4 = WorkoutPlanDay.objects.create(
            plan=self.gym_plan,
            day_number=4,
            day_name='Day 4',
            split_name='Rest',
            title='Day 4: Rest / Recovery',
            focus='Recovery; repeat cycle or take additional rest days',
            is_rest_day=True,
            rest_note='Take 24-48 hours rest.',
            order=4,
        )

        # Exercises on plan
        self.plan_ex1 = WorkoutPlanExercise.objects.create(
            plan=self.gym_plan,
            plan_day=self.day1,
            workout=self.workout_bench,
            order=1,
            title='Barbell Bench Press',
            subtitle='Chest - Pectoralis • Free Weights',
            target_muscles=['Chest', 'Shoulders'],
            day_number=1,
            day_name='Push',
            muscle_group='Chest - Pectoralis',
            difficulty_level='Intermediate',
            ulc='Upper',
            movement_pattern='Push',
            modality='Free Weights',
            joint='Multi-Joint (Compound)',
        )
        self.plan_ex2 = WorkoutPlanExercise.objects.create(
            plan=self.gym_plan,
            plan_day=self.day2,
            workout=self.workout_pullup,
            order=1,
            title='Assisted Pull-Up',
            subtitle='Back • Free Weights',
            target_muscles=['Back', 'Biceps'],
            day_number=2,
            day_name='Pull',
            muscle_group='Back - Latissimus Dorsi',
            difficulty_level='Beginner',
            ulc='Upper',
            movement_pattern='Pull',
            modality='Free Weights',
            joint='Multi-Joint (Compound)',
        )

        # Create Subscription Plan in DB
        self.sub_plan = Subscription.objects.create(
            title='HYKX Pro',
            tier_badge='PRO',
            monthly_price=14.99,
            yearly_price=99.99,
            google_monthly_product_id='hykx_pro_monthly',
            is_active=True,
            benefits=['Bespoke Plans', 'AI Scanner', 'Advanced Analytics'],
        )

    # 1. Plan Listing & Details Tests
    def test_list_plans(self):
        url = '/api/plans/'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Should include gym plan
        plan_titles = [p['title'] for p in response.data]
        self.assertIn(self.gym_plan.title, plan_titles)

    def test_plan_details_includes_schedule_and_rest_day(self):
        url = f'/api/plans/{self.gym_plan.id}/'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('schedule', response.data)
        schedule = response.data['schedule']
        self.assertEqual(len(schedule), 4)

        # Check Rest Day representation
        rest_day = next(d for d in schedule if d['day_number'] == 4)
        self.assertTrue(rest_day['is_rest_day'])
        self.assertEqual(rest_day['split_name'], 'Rest')
        self.assertEqual(rest_day['exercise_count'], 0)
        self.assertEqual(rest_day['exercises'], [])

    def test_filter_plan_by_day_number(self):
        # Query Day 1 (Push)
        url = f'/api/plans/{self.gym_plan.id}/?day=1'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['exercises']), 1)
        self.assertEqual(response.data['exercises'][0]['title'], 'Barbell Bench Press')
        self.assertEqual(response.data['exercises'][0]['day_name'], 'Push')
        self.assertEqual(response.data['exercises'][0]['modality'], 'Free Weights')

    def test_filter_plan_by_day_name(self):
        # Query 'push'
        url = f'/api/plans/{self.gym_plan.id}/?day=push'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['exercises']), 1)
        self.assertEqual(response.data['exercises'][0]['title'], 'Barbell Bench Press')

    def test_filter_plan_by_rest_day(self):
        # Query Day 4 (Rest)
        url = f'/api/plans/{self.gym_plan.id}/?day=4'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data.get('is_rest_day'))
        self.assertEqual(len(response.data['exercises']), 0)

    def test_plan_schedule_endpoint(self):
        url = f'/api/plans/{self.gym_plan.id}/schedule/'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_days'], 4)
        self.assertEqual(len(response.data['schedule']), 4)

    def test_plan_day_detail_endpoint(self):
        url = f'/api/plans/{self.gym_plan.id}/days/1/'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['day_number'], 1)
        self.assertEqual(response.data['split_name'], 'Push')
        self.assertEqual(len(response.data['exercises']), 1)

    # 2. Workout Session Direct Recording Tests
    def test_record_completed_workout_session(self):
        self.client.force_authenticate(user=self.user1)
        from dashboard.models import UserSubscription
        UserSubscription.objects.create(user=self.user1, status='active')
        url = '/api/workout-sessions/record/'
        payload = {
            'plan_id': self.gym_plan.id,
            'workout_day': 'Day 1: Push',
            'day_number': 1,
            'workout_date': '2026-11-01',
            'duration_minutes': 45,
            'note': 'Great chest workout',
            'exercises': [
                {
                    'workout_id': self.workout_bench.id,
                    'custom_title': 'Barbell Bench Press',
                    'sets': [
                        {'set_number': 1, 'weight_kg': 80.0, 'reps': 10, 'is_completed': True},
                        {'set_number': 2, 'weight_kg': 90.0, 'reps': 8, 'is_completed': True},
                        {'set_number': 3, 'weight_kg': 100.0, 'reps': 5, 'is_completed': True},
                    ]
                }
            ]
        }
        response = self.client.post(url, data=payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], 'completed')
        self.assertEqual(response.data['workout_day'], 'Day 1: Push')
        # Total volume: (80*10) + (90*8) + (100*5) = 800 + 720 + 500 = 2020 kg
        self.assertEqual(float(response.data['total_volume']), 2020.0)
        self.assertEqual(response.data['total_sets'], 3)
        self.assertEqual(response.data['exercise_count'], 1)
        self.assertIn('Chest', response.data['muscle_groups'])

        # Verify DB session created
        session = WorkoutSession.objects.filter(user=self.user1).first()
        self.assertIsNotNone(session)
        self.assertEqual(session.status, 'completed')
        self.assertEqual(float(session.total_volume), 2020.0)

        # Verify PersonalRecord was created/updated
        pr = PersonalRecord.objects.filter(user=self.user1).first()
        self.assertIsNotNone(pr)
        self.assertEqual(float(pr.weight_kg), 100.0)

    # 3. User Data Isolation Test
    def test_user_data_isolation(self):
        # Record session for user1
        WorkoutSession.objects.create(
            user=self.user1,
            title="User 1 Private Session",
            status='completed',
            total_volume=5000.0,
            total_sets=10,
            duration_seconds=1800,
            completed_at=timezone.now(),
        )

        # User 2 checks summary
        self.client.force_authenticate(user=self.user2)
        url = '/api/progress/summary/?period=today'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # User 2 should have 0 workouts and 0 volume
        self.assertEqual(response.data['summary']['workouts_count'], 0)
        self.assertEqual(response.data['summary']['total_volume_kg'], 0.0)
        self.assertEqual(len(response.data['sessions']), 0)

    # 4. Progress Summary (Single Day & Weekly Range)
    def test_single_day_progress_summary(self):
        today_str = timezone.now().date().isoformat()
        # Create completed session for user1 today
        s = WorkoutSession.objects.create(
            user=self.user1,
            title="Chest & Triceps",
            status='completed',
            total_volume=3200.0,
            total_sets=15,
            duration_seconds=2700,
            muscle_groups=['Chest', 'Triceps'],
            completed_at=timezone.now(),
        )
        se = WorkoutSessionExercise.objects.create(
            session=s,
            exercise=self.workout_bench,
            order=1,
            status='completed',
        )
        WorkoutSessionSet.objects.create(
            session_exercise=se,
            set_number=1,
            weight_kg=80.0,
            reps=10,
            is_completed=True
        )

        self.client.force_authenticate(user=self.user1)
        url = f'/api/progress/summary/?date={today_str}'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['is_single_day'])
        self.assertEqual(response.data['workout_date'], today_str)
        self.assertGreaterEqual(response.data['summary']['workouts_count'], 1)
        self.assertIn('Chest', response.data['summary']['muscle_groups_trained'])

    def test_weekly_progress_summary_empty_range_handled_gracefully(self):
        self.client.force_authenticate(user=self.user2)
        url = '/api/progress/summary/?period=1w'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['is_single_day'])
        self.assertEqual(response.data['summary']['workouts_count'], 0)
        self.assertEqual(response.data['summary']['total_volume_kg'], 0.0)
        self.assertEqual(response.data['summary']['muscle_groups_trained'], [])
        self.assertEqual(len(response.data['daily_breakdown']), 7)

    def test_invalid_date_format_returns_400(self):
        self.client.force_authenticate(user=self.user1)
        url = '/api/progress/summary/?date=invalid-date'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # 5. Subscription Status & Entitlement Checks
    def test_user_subscription_status_unsubscribed(self):
        self.client.force_authenticate(user=self.user1)
        url = '/api/subscriptions/status/'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['is_premium'])
        self.assertFalse(response.data['has_subscription'])
        self.assertFalse(self.user1.is_premium)

    def test_user_subscription_status_active_premium(self):
        # Create active subscription for user1
        UserSubscription.objects.create(
            user=self.user1,
            plan=self.sub_plan,
            status='active',
            billing_cycle='yearly',
            payment_source='stripe',
            current_period_end=timezone.now() + timedelta(days=365),
        )

        self.client.force_authenticate(user=self.user1)
        url = '/api/subscriptions/status/'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['is_premium'])
        self.assertTrue(response.data['has_subscription'])
        self.assertTrue(self.user1.is_premium)
        self.assertIn('bespoke_workout_plans', response.data['entitlements'])

    def test_apple_app_store_verification(self):
        self.client.force_authenticate(user=self.user2)
        url = '/api/subscriptions/apple/verify/'
        payload = {
            'product_id': 'hykx_pro_yearly',
            'original_transaction_id': 'apple_txn_987654321',
            'billing_cycle': 'yearly',
        }
        response = self.client.post(url, data=payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
        self.assertTrue(response.data['is_premium'])
        self.assertEqual(response.data['payment_source'], 'apple_app_store')

        # Check DB
        sub = UserSubscription.objects.filter(user=self.user2).first()
        self.assertIsNotNone(sub)
        self.assertEqual(sub.status, 'active')
        self.assertEqual(sub.payment_source, 'apple_app_store')
        self.assertEqual(sub.apple_original_transaction_id, 'apple_txn_987654321')
        self.assertTrue(self.user2.is_premium)

