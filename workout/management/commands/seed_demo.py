import os
import cloudinary.uploader
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from django.contrib.auth import get_user_model

from workout.models import (
    Category, Equipment, Workout, WorkoutStep,
    WorkoutLog, WorkoutSet, UserStreak, PersonalRecord,
    WorkoutPlan, WorkoutPlanExercise,
    EducationalContent,
)

User = get_user_model()

ASSETS = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'assets')


def p(path):
    return os.path.normpath(os.path.join(ASSETS, path))


EQUIPMENT_DATA = [
    {
        'title': 'Barbell',
        'description': 'A long metal bar used with weight plates for compound lifts like squats, deadlifts, and bench press.',
        'image': 'equipment/barbell.png',
    },
    {
        'title': 'Dumbbell',
        'description': 'Free weights used individually or in pairs for a wide range of isolation and compound exercises.',
        'image': 'equipment/dumbell.png',
    },
    {
        'title': 'Cable Machine',
        'description': 'A versatile pulley-based machine that provides constant tension throughout the range of motion.',
        'image': 'equipment/cable_machine.png',
    },
    {
        'title': 'Chest Press Machine',
        'description': 'A guided machine that targets the chest, shoulders, and triceps with a controlled pressing movement.',
        'image': 'equipment/chest_press.png',
    },
    {
        'title': 'Lat Pulldown Machine',
        'description': 'A machine used to target the latissimus dorsi by pulling a bar down toward the chest.',
        'image': 'equipment/lat_pull_down_machine.png',
    },
    {
        'title': 'Leg Extension Machine',
        'description': 'An isolation machine that targets the quadriceps through a seated knee extension movement.',
        'image': 'equipment/leg_extension.png',
    },
    {
        'title': 'Leg Press Machine',
        'description': 'A machine that targets quads, hamstrings, and glutes through a pushing movement with the legs.',
        'image': 'equipment/leg_press.png',
    },
    {
        'title': 'Pull Up Bar',
        'description': 'A bar mounted overhead used for bodyweight pulling exercises targeting the back and biceps.',
        'image': 'equipment/rear_pull_up.png',
    },
    {
        'title': 'Reverse Grip Lat Bar',
        'description': 'An attachment used on cable machines for reverse grip lat pulldown variations.',
        'image': 'equipment/reverse_grip_lat.png',
    },
]


WORKOUT_DATA = [
    {
        'category': 'Barbell',
        'equipment': 'Barbell',
        'flag': 'gym',
        'workouts': [
            {
                'title': 'Barbell Curl',
                'level': 'intermediate',
                'duration': 30,
                'sets': '4', 'reps': '10-12', 'rest': '60s',
                'muscles': ['Biceps', 'Forearms'],
                'video': 'workout/barbell/BarbellCurl.mp4',
                'steps': [
                    'Stand upright holding a barbell with an underhand grip, hands shoulder-width apart.',
                    'Keep your elbows close to your torso and curl the bar up toward your chest.',
                    'Squeeze your biceps at the top, then slowly lower back to the starting position.',
                ],
            },
            {
                'title': 'Barbell Alternate Biceps Curl',
                'level': 'intermediate',
                'duration': 30,
                'sets': '3', 'reps': '10 each side', 'rest': '60s',
                'muscles': ['Biceps', 'Forearms'],
                'video': 'workout/barbell/BarbellAlternateBicepsCurl.mp4',
                'steps': [
                    'Hold a barbell with an underhand grip at hip level.',
                    'Curl one side of the bar up while keeping the other side stable.',
                    'Alternate sides in a controlled motion for each rep.',
                ],
            },
            {
                'title': 'Barbell Close Grip Curl',
                'level': 'intermediate',
                'duration': 25,
                'sets': '3', 'reps': '12', 'rest': '60s',
                'muscles': ['Biceps', 'Brachialis'],
                'video': 'workout/barbell/BarbellClosegripCurl.mp4',
                'steps': [
                    'Hold the barbell with hands close together in an underhand grip.',
                    'Keep elbows pinned to your sides and curl the bar up.',
                    'Lower slowly and repeat for the desired reps.',
                ],
            },
            {
                'title': 'Barbell Reverse Close Grip Bench Press',
                'level': 'hard',
                'duration': 40,
                'sets': '4', 'reps': '8-10', 'rest': '90s',
                'muscles': ['Chest', 'Triceps', 'Shoulders'],
                'video': 'workout/barbell/Barbellreverseclosegripbenchpress.mp4',
                'steps': [
                    'Lie on a flat bench and grip the barbell with a close overhand grip.',
                    'Lower the bar slowly to your lower chest.',
                    'Press back up explosively while keeping elbows tucked.',
                ],
            },
            {
                'title': 'Barbell Standing Wide Grip Biceps Curl',
                'level': 'intermediate',
                'duration': 30,
                'sets': '3', 'reps': '10-12', 'rest': '60s',
                'muscles': ['Biceps', 'Forearms'],
                'video': 'workout/barbell/BarbellStandingWide-GripBicepsCurl.mp4',
                'steps': [
                    'Stand holding a barbell with a wide underhand grip.',
                    'Curl the bar up toward your shoulders keeping elbows stationary.',
                    'Lower the bar in a controlled manner back to the start.',
                ],
            },
            {
                'title': 'Feet Flat Bench Press',
                'level': 'intermediate',
                'duration': 40,
                'sets': '4', 'reps': '8-10', 'rest': '90s',
                'muscles': ['Chest', 'Triceps', 'Shoulders'],
                'video': 'workout/barbell/FeetFlatBenchPress.mp4',
                'steps': [
                    'Lie flat on a bench with feet flat on the floor.',
                    'Grip the barbell slightly wider than shoulder-width.',
                    'Lower the bar to your mid-chest and press back up.',
                ],
            },
            {
                'title': 'Reverse Grip Curl',
                'level': 'beginner',
                'duration': 25,
                'sets': '3', 'reps': '12', 'rest': '60s',
                'muscles': ['Brachialis', 'Forearms'],
                'video': 'workout/barbell/ReverseGripCurl.mp4',
                'steps': [
                    'Hold the barbell with an overhand grip hands shoulder-width apart.',
                    'Curl the bar up toward your shoulders without swinging.',
                    'Lower slowly and repeat.',
                ],
            },
        ],
    },
    {
        'category': 'Dumbbell',
        'equipment': 'Dumbbell',
        'flag': 'gym',
        'workouts': [
            {
                'title': 'Dumbbell Standing Biceps Curl',
                'level': 'beginner',
                'duration': 25,
                'sets': '3', 'reps': '12', 'rest': '60s',
                'muscles': ['Biceps'],
                'video': 'workout/dumble/DumbbellStandingBicepsCurl.mp4',
                'steps': [
                    'Stand holding a dumbbell in each hand with arms fully extended.',
                    'Curl both dumbbells up toward your shoulders simultaneously.',
                    'Lower slowly back to the starting position.',
                ],
            },
            {
                'title': 'Dumbbell Cross Body Curl',
                'level': 'beginner',
                'duration': 25,
                'sets': '3', 'reps': '10 each side', 'rest': '60s',
                'muscles': ['Biceps', 'Brachialis'],
                'video': 'workout/dumble/DumbbellCrossBodyCurl.mp4',
                'steps': [
                    'Hold a dumbbell in one hand at your side.',
                    'Curl the dumbbell across your body toward the opposite shoulder.',
                    'Lower and alternate arms each rep.',
                ],
            },
            {
                'title': 'Dumbbell Incline Curl',
                'level': 'intermediate',
                'duration': 30,
                'sets': '3', 'reps': '10-12', 'rest': '60s',
                'muscles': ['Biceps', 'Long Head'],
                'video': 'workout/dumble/DumbbellInclineCurl.mp4',
                'steps': [
                    'Sit on an incline bench holding a dumbbell in each hand.',
                    'Let arms hang straight down then curl both dumbbells up.',
                    'Squeeze at the top and lower slowly.',
                ],
            },
            {
                'title': 'Dumbbell Standing Front Raise Above Head',
                'level': 'intermediate',
                'duration': 25,
                'sets': '3', 'reps': '12', 'rest': '60s',
                'muscles': ['Shoulders', 'Front Deltoid'],
                'video': 'workout/dumble/DumbbellStandingFrontRaiseAboveHead.mp4',
                'steps': [
                    'Stand holding dumbbells in front of your thighs.',
                    'Raise both arms straight up above your head.',
                    'Lower slowly back to the starting position.',
                ],
            },
            {
                'title': 'Dumbbell Standing Overhead Press',
                'level': 'intermediate',
                'duration': 35,
                'sets': '4', 'reps': '10', 'rest': '75s',
                'muscles': ['Shoulders', 'Triceps'],
                'video': 'workout/dumble/DumbbellStandingOverheadPress.mp4',
                'steps': [
                    'Stand holding dumbbells at shoulder height with palms facing forward.',
                    'Press both dumbbells straight up until arms are fully extended.',
                    'Lower back to shoulder height and repeat.',
                ],
            },
            {
                'title': 'Dumbbell Standing Reverse Curl',
                'level': 'beginner',
                'duration': 25,
                'sets': '3', 'reps': '12', 'rest': '60s',
                'muscles': ['Brachialis', 'Forearms'],
                'video': 'workout/dumble/DumbbellStandingReverseCurl.mp4',
                'steps': [
                    'Hold dumbbells with an overhand grip at your sides.',
                    'Curl both dumbbells up toward your shoulders.',
                    'Lower in a controlled manner and repeat.',
                ],
            },
        ],
    },
    {
        'category': 'Cable',
        'equipment': 'Cable Machine',
        'flag': 'gym',
        'workouts': [
            {
                'title': 'Cable High Row',
                'level': 'intermediate',
                'duration': 30,
                'sets': '4', 'reps': '10-12', 'rest': '60s',
                'muscles': ['Back', 'Rear Deltoid', 'Biceps'],
                'video': 'workout/cable/CableHighRow.mp4',
                'steps': [
                    'Attach a wide bar to the high pulley of a cable machine.',
                    'Sit or stand and pull the bar toward your upper chest.',
                    'Squeeze your shoulder blades together at the end of the movement.',
                ],
            },
            {
                'title': 'Cable Kneeling Triceps Extension',
                'level': 'beginner',
                'duration': 25,
                'sets': '3', 'reps': '12-15', 'rest': '60s',
                'muscles': ['Triceps'],
                'video': 'workout/cable/CableKneelingTriceps.mp4',
                'steps': [
                    'Kneel facing away from a high cable pulley with a rope attachment.',
                    'Hold the rope behind your head and extend your arms forward.',
                    'Return slowly to the starting position.',
                ],
            },
            {
                'title': 'Cable Machine Kickback',
                'level': 'beginner',
                'duration': 25,
                'sets': '3', 'reps': '12 each side', 'rest': '60s',
                'muscles': ['Triceps'],
                'video': 'workout/cable/Cablemachinekickback.mp4',
                'steps': [
                    'Attach a single handle to a low cable pulley.',
                    'Hinge forward at the hips and extend your arm straight back.',
                    'Squeeze the tricep at full extension and return slowly.',
                ],
            },
            {
                'title': 'Cable Machine Twist Down Up',
                'level': 'intermediate',
                'duration': 30,
                'sets': '3', 'reps': '12 each side', 'rest': '60s',
                'muscles': ['Core', 'Obliques'],
                'video': 'workout/cable/CableMachineTwistDown-Up.mp4',
                'steps': [
                    'Set the cable pulley to a low position and attach a handle.',
                    'Stand sideways to the machine and rotate your torso upward.',
                    'Control the return and repeat on both sides.',
                ],
            },
            {
                'title': 'Cable Rope Overhead Triceps Extension',
                'level': 'intermediate',
                'duration': 30,
                'sets': '3', 'reps': '12', 'rest': '60s',
                'muscles': ['Triceps', 'Long Head'],
                'video': 'workout/cable/CableRopeHighPulleyOverheadTricepsExtension.mp4',
                'steps': [
                    'Attach a rope to a high pulley and face away from the machine.',
                    'Hold the rope behind your head with elbows bent.',
                    'Extend your arms forward and down then return slowly.',
                ],
            },
        ],
    },
    {
        'category': 'Machine',
        'equipment': 'Chest Press Machine',
        'flag': 'gym',
        'workouts': [
            {
                'title': 'Chest Press Machine',
                'level': 'beginner',
                'duration': 30,
                'sets': '3', 'reps': '12', 'rest': '60s',
                'muscles': ['Chest', 'Triceps', 'Shoulders'],
                'video': 'workout/machine/ChestPressMachine.mp4',
                'steps': [
                    'Sit on the chest press machine and adjust the seat so handles are at chest level.',
                    'Grip the handles and press forward until arms are fully extended.',
                    'Return slowly to the starting position.',
                ],
            },
            {
                'title': 'Incline Leg Press',
                'level': 'intermediate',
                'duration': 35,
                'sets': '4', 'reps': '10-12', 'rest': '75s',
                'muscles': ['Quads', 'Glutes', 'Hamstrings'],
                'video': 'workout/machine/InclineLegPress.mp4',
                'flag': 'gym',
                'equipment': 'Leg Press Machine',
                'steps': [
                    'Sit on the leg press machine and place feet shoulder-width apart on the platform.',
                    'Release the safety and lower the platform toward your chest.',
                    'Press back up without locking your knees.',
                ],
            },
            {
                'title': 'Lat Pulldown Machine',
                'level': 'beginner',
                'duration': 30,
                'sets': '3', 'reps': '12', 'rest': '60s',
                'muscles': ['Lats', 'Biceps', 'Rear Deltoid'],
                'video': 'workout/machine/LatPulldownMachine.mp4',
                'flag': 'gym',
                'equipment': 'Lat Pulldown Machine',
                'steps': [
                    'Sit at the lat pulldown machine and grip the bar wider than shoulder-width.',
                    'Pull the bar down to your upper chest while leaning slightly back.',
                    'Slowly return the bar to the starting position.',
                ],
            },
            {
                'title': 'Leg Extension Machine',
                'level': 'beginner',
                'duration': 25,
                'sets': '3', 'reps': '15', 'rest': '60s',
                'muscles': ['Quadriceps'],
                'video': 'workout/machine/LegExtensionMachine.mp4',
                'flag': 'gym',
                'equipment': 'Leg Extension Machine',
                'steps': [
                    'Sit on the leg extension machine with the pad resting on your shins.',
                    'Extend your legs fully until they are straight.',
                    'Lower slowly back to the starting position.',
                ],
            },
            {
                'title': 'Rear Pull Up',
                'level': 'hard',
                'duration': 35,
                'sets': '4', 'reps': '8-10', 'rest': '90s',
                'muscles': ['Lats', 'Biceps', 'Upper Back'],
                'video': 'workout/machine/RearPullup.mp4',
                'flag': 'gym',
                'equipment': 'Pull Up Bar',
                'steps': [
                    'Hang from a pull up bar with an overhand grip wider than shoulders.',
                    'Pull yourself up until your chin is above the bar.',
                    'Lower yourself slowly and repeat.',
                ],
            },
            {
                'title': 'Reverse Grip Lat Pulldown',
                'level': 'intermediate',
                'duration': 30,
                'sets': '3', 'reps': '12', 'rest': '60s',
                'muscles': ['Lats', 'Biceps'],
                'video': 'workout/machine/ReverseGripLatPulldown.mp4',
                'flag': 'gym',
                'equipment': 'Reverse Grip Lat Bar',
                'steps': [
                    'Grip the lat pulldown bar with an underhand grip hands shoulder-width apart.',
                    'Pull the bar down to your upper chest.',
                    'Slowly return to the starting position.',
                ],
            },
        ],
    },
    {
        'category': 'Body Weight',
        'equipment': None,
        'flag': 'home',
        'workouts': [
            {
                'title': 'Push Up',
                'level': 'beginner',
                'duration': 15,
                'sets': '3', 'reps': '15-20', 'rest': '45s',
                'muscles': ['Chest', 'Triceps', 'Shoulders'],
                'video': 'workout/body_weight/Pushup.mp4',
                'steps': [
                    'Start in a high plank position with hands slightly wider than shoulders.',
                    'Lower your chest to the floor keeping your body in a straight line.',
                    'Push back up to the starting position.',
                ],
            },
            {
                'title': 'Walking Lunges',
                'level': 'beginner',
                'duration': 20,
                'sets': '3', 'reps': '12 each leg', 'rest': '60s',
                'muscles': ['Quads', 'Glutes', 'Hamstrings'],
                'video': 'workout/body_weight/WalkingLunges.mp4',
                'steps': [
                    'Stand upright with feet together.',
                    'Step forward with one leg and lower your back knee toward the floor.',
                    'Push off the front foot and bring the back leg forward to repeat.',
                ],
            },
            {
                'title': 'Kettlebell Sumo Squat',
                'level': 'beginner',
                'duration': 20,
                'sets': '3', 'reps': '15', 'rest': '60s',
                'muscles': ['Glutes', 'Inner Thighs', 'Quads'],
                'video': 'workout/body_weight/KettlebellSumoSquat.mp4',
                'steps': [
                    'Stand with feet wider than shoulder-width and toes pointed out.',
                    'Hold a kettlebell with both hands between your legs.',
                    'Squat down keeping your chest up then drive through your heels to stand.',
                ],
            },
            {
                'title': 'Decline Bench Oblique Crunches',
                'level': 'intermediate',
                'duration': 20,
                'sets': '3', 'reps': '15 each side', 'rest': '45s',
                'muscles': ['Obliques', 'Core'],
                'video': 'workout/body_weight/Declinebenchobliquecrunches.mp4',
                'steps': [
                    'Lie on a decline bench with feet secured.',
                    'Place hands behind your head and crunch up rotating toward one knee.',
                    'Alternate sides each rep.',
                ],
            },
            {
                'title': 'Bodyweight Squat',
                'level': 'beginner',
                'duration': 15,
                'sets': '3', 'reps': '20', 'rest': '45s',
                'muscles': ['Quads', 'Glutes'],
                'video': 'workout/body_weight/1098699589-preview.mp4',
                'steps': [
                    'Stand with feet shoulder-width apart.',
                    'Lower your hips back and down until thighs are parallel to the floor.',
                    'Drive through your heels to return to standing.',
                ],
            },
            {
                'title': 'Core Plank Hold',
                'level': 'beginner',
                'duration': 10,
                'sets': '3', 'reps': '30-60s hold', 'rest': '45s',
                'muscles': ['Core', 'Shoulders'],
                'video': 'workout/body_weight/1100779579-preview.mp4',
                'steps': [
                    'Get into a forearm plank position.',
                    'Keep your body in a straight line from head to heels.',
                    'Hold for the desired time while breathing steadily.',
                ],
            },
            {
                'title': 'Hip Thrust',
                'level': 'intermediate',
                'duration': 20,
                'sets': '4', 'reps': '15', 'rest': '60s',
                'muscles': ['Glutes', 'Hamstrings'],
                'video': 'workout/body_weight/1110720947-preview.mp4',
                'steps': [
                    'Sit on the floor with your upper back against a bench.',
                    'Drive your hips upward by squeezing your glutes.',
                    'Lower back down and repeat.',
                ],
            },
            {
                'title': 'Lateral Band Walk',
                'level': 'beginner',
                'duration': 15,
                'sets': '3', 'reps': '15 each direction', 'rest': '45s',
                'muscles': ['Glutes', 'Hip Abductors'],
                'video': 'workout/body_weight/16516837-preview.mp4',
                'steps': [
                    'Place a resistance band around your ankles and stand with feet hip-width apart.',
                    'Step sideways keeping tension on the band.',
                    'Return in the opposite direction for one set.',
                ],
            },
            {
                'title': 'Glute Bridge',
                'level': 'beginner',
                'duration': 15,
                'sets': '3', 'reps': '20', 'rest': '45s',
                'muscles': ['Glutes', 'Hamstrings'],
                'video': 'workout/body_weight/b0df2d63-8adc-479b-7ccb-90de0625540d.mp4',
                'steps': [
                    'Lie on your back with knees bent and feet flat on the floor.',
                    'Drive your hips up by squeezing your glutes.',
                    'Hold at the top for a second then lower slowly.',
                ],
            },
            {
                'title': 'Squat Jump',
                'level': 'beginner',
                'duration': 15,
                'sets': '3', 'reps': '15', 'rest': '45s',
                'muscles': ['Legs', 'Power', 'Cardio'],
                'video': 'workout/cardio/JumpSquat.mp4',
                'steps': [
                    'Lower into a squat position with chest upright.',
                    'Explode upward jumping off the balls of your feet.',
                    'Land softly absorbing the impact through your knees.',
                ],
            },
            {
                'title': 'Push-Up',
                'level': 'beginner',
                'duration': 15,
                'sets': '3', 'reps': '15', 'rest': '45s',
                'muscles': ['Chest', 'Triceps'],
                'video': 'workout/body_weight/1100779579-preview.mp4',
                'steps': [
                    'Start in a high plank position with hands shoulder-width apart.',
                    'Lower your body until chest nearly touches the floor.',
                    'Push through your palms back to starting position.',
                ],
            },
            {
                'title': 'Plank Hold',
                'level': 'beginner',
                'duration': 15,
                'sets': '3', 'reps': '45s', 'rest': '45s',
                'muscles': ['Core', 'Abs'],
                'video': 'workout/body_weight/1100779579-preview.mp4',
                'steps': [
                    'Rest on your forearms with elbows beneath your shoulders.',
                    'Keep your core tight and body in a straight line.',
                    'Hold for the target duration while breathing steadily.',
                ],
            },
        ],
    },
    {
        'category': 'Cardio',
        'equipment': None,
        'flag': 'home',
        'workouts': [
            {
                'title': 'Burpees',
                'level': 'hard',
                'duration': 20,
                'sets': '4', 'reps': '10', 'rest': '60s',
                'muscles': ['Full Body', 'Cardio'],
                'video': 'workout/cardio/Burpees.mp4',
                'steps': [
                    'Stand with feet shoulder-width apart.',
                    'Drop into a squat, place hands on the floor and jump feet back into a plank.',
                    'Do a push up, jump feet forward then explode upward with a jump.',
                ],
            },
            {
                'title': 'Jumping Jacks',
                'level': 'beginner',
                'duration': 10,
                'sets': '3', 'reps': '30', 'rest': '30s',
                'muscles': ['Full Body', 'Cardio'],
                'video': 'workout/cardio/JumpingJacks.mp4',
                'steps': [
                    'Stand with feet together and arms at your sides.',
                    'Jump feet out wide while raising arms overhead.',
                    'Jump back to the starting position and repeat.',
                ],
            },
            {
                'title': 'Jump Squat',
                'level': 'intermediate',
                'duration': 20,
                'sets': '4', 'reps': '12', 'rest': '60s',
                'muscles': ['Quads', 'Glutes', 'Cardio'],
                'video': 'workout/cardio/JumpSquat.mp4',
                'steps': [
                    'Stand with feet shoulder-width apart.',
                    'Lower into a squat then explode upward jumping as high as possible.',
                    'Land softly and immediately go into the next squat.',
                ],
            },
            {
                'title': 'Mountain Climber',
                'level': 'intermediate',
                'duration': 15,
                'sets': '3', 'reps': '20 each leg', 'rest': '45s',
                'muscles': ['Core', 'Shoulders', 'Cardio'],
                'video': 'workout/cardio/MountainClimber.mp4',
                'steps': [
                    'Start in a high plank position.',
                    'Drive one knee toward your chest then quickly switch legs.',
                    'Maintain a fast pace while keeping your hips level.',
                ],
            },
            {
                'title': 'Cardio Circuit',
                'level': 'intermediate',
                'duration': 25,
                'sets': '3', 'reps': '15', 'rest': '45s',
                'muscles': ['Full Body', 'Cardio'],
                'video': 'workout/cardio/1110095027-preview.mp4',
                'steps': [
                    'Perform each exercise back to back with minimal rest.',
                    'Include jumping jacks, high knees, and mountain climbers.',
                    'Rest 45 seconds between full circuits.',
                ],
            },
        ],
    },
]


class Command(BaseCommand):
    help = 'Seed demo data from local assets folder into the database'

    def handle(self, *args, **kwargs):
        self.seed_equipment()
        self.seed_workouts()
        self.seed_plans()
        self.seed_subscription_plans()
        self.seed_content()
        self.seed_logs()
        self.seed_notifications()
        self.stdout.write(self.style.SUCCESS('Done. All demo data loaded.'))

    def seed_subscription_plans(self):
        from dashboard.models import Subscription
        self.stdout.write('Seeding subscription plans...')
        benefits = [
            'Unlimited routines',
            '100+ machines',
            'Details instruction, tips',
            'Advanced progress tracking',
            'Advanced analytics',
        ]
        Subscription.objects.update_or_create(
            title='HYKX',
            defaults={
                'tier_badge': 'Pro',
                'cta_label': 'Subscribe to Yearly plan',
                'subtitle': 'Get full access to HYKX',
                'benefits': benefits,
                'monthly_price': 4.99,
                'monthly_billing_note': '$4.99 billed monthly',
                'monthly_save_badge': '',
                'yearly_price': 24.99,
                'yearly_cadence_label': 'Yearly',
                'yearly_billing_note': '$24.99 billed yearly',
                'yearly_save_badge': 'Save 58%',
                'google_monthly_product_id': 'hykx_pro_monthly',
                'google_yearly_product_id': 'hykx_pro_yearly',
                'is_active': True,
            }
        )
        self.stdout.write("  Plan: HYKX (Pro Monthly $4.99 / Pro Yearly $24.99)")

    def _upload(self, relative_path, resource_type='image'):
        full = p(relative_path)
        if not os.path.exists(full):
            self.stdout.write(self.style.WARNING(f'  Missing asset: {full}'))
            return None
        folder = 'equipment' if resource_type == 'image' else 'workouts/videos'
        result = cloudinary.uploader.upload(full, resource_type=resource_type, folder=folder)
        return result.get('public_id')

    def _get_or_create_equipment(self, title):
        qs = Equipment.objects.filter(title=title)
        if qs.count() > 1:
            qs.exclude(pk=qs.first().pk).delete()
        return qs.first()

    def _get_or_create_workout(self, title):
        qs = Workout.objects.filter(title=title)
        if qs.count() > 1:
            qs.exclude(pk=qs.first().pk).delete()
        return qs.first()

    def seed_equipment(self):
        self.stdout.write('Seeding equipment...')
        for eq in EQUIPMENT_DATA:
            obj = self._get_or_create_equipment(eq['title'])
            created = False
            if not obj:
                obj = Equipment(title=eq['title'])
                created = True
            obj.description = eq['description']
            public_id = self._upload(eq['image'], resource_type='image')
            if public_id:
                obj.image = public_id
            obj.save()
            self.stdout.write(f"  {'Created' if created else 'Updated'}: {obj.title}")

    def seed_workouts(self):
        self.stdout.write('Seeding workouts...')
        for group in WORKOUT_DATA:
            cat, _ = Category.objects.get_or_create(name=group['category'])
            for w in group['workouts']:
                eq_title = w.get('equipment', group['equipment'])
                eq_obj = Equipment.objects.filter(title=eq_title).first() if eq_title else None

                workout = self._get_or_create_workout(w['title'])
                created = False
                if not workout:
                    created = True
                    workout = Workout(
                        title=w['title'],
                        level=w['level'],
                        flag=w.get('flag', group['flag']),
                        duration_minutes=w['duration'],
                        target_muscles=w['muscles'],
                        category=cat,
                        is_active=True,
                        sets=w['sets'],
                        reps=w['reps'],
                        rest=w['rest'],
                    )
                    workout.save()

                public_id = self._upload(w['video'], resource_type='video')
                if public_id:
                    workout.video = public_id
                    workout.save()

                if eq_obj:
                    workout.equipment.add(eq_obj)

                if created:
                    for i, step in enumerate(w['steps'], start=1):
                        WorkoutStep.objects.create(workout=workout, order=i, description=step)

                self.stdout.write(f"  {'Created' if created else 'Updated'}: {workout.title}")

    def seed_plans(self):
        self.stdout.write('Seeding workout plans...')
        plans = [
            {
                'title': 'Bodyweight Burn',
                'description': 'A high-intensity bodyweight circuit designed to burn calories and build endurance with zero equipment at home.',
                'goal': 'fat_loss',
                'location': 'home',
                'level': 'beginner',
                'min_session_duration': 20,
                'max_session_duration': 35,
                'min_days_per_week': 3,
                'max_days_per_week': 5,
                'estimated_calories': 60,
                'equipment_note': 'No equipment',
                'category_name': 'Body warm-up',
                'total_time_seconds': 720,
                'exercises': [
                    {'order': 1, 'title': 'Squat Jump', 'subtitle': 'Legs • Power', 'target_muscles': ['Legs', 'Power'], 'time_seconds': 45, 'description': 'Explode upward from a squat position, landing softly.'},
                    {'order': 2, 'title': 'Push-Up', 'subtitle': 'Chest • Triceps', 'target_muscles': ['Chest', 'Triceps'], 'time_seconds': 45, 'description': 'Lower your chest to the floor keeping body straight, then push back up.'},
                    {'order': 3, 'title': 'Mountain Climber', 'subtitle': 'Core • Cardio', 'target_muscles': ['Core', 'Cardio'], 'time_seconds': 45, 'description': 'Drive knees alternatively toward chest in a push-up position.'},
                    {'order': 4, 'title': 'Glute Bridge', 'subtitle': 'Glutes • Hamstrings', 'target_muscles': ['Glutes', 'Hamstrings'], 'time_seconds': 45, 'description': 'Lie on your back and drive hips upward squeezing glutes.'},
                    {'order': 5, 'title': 'Plank Hold', 'subtitle': 'Core • Abs', 'target_muscles': ['Core', 'Abs'], 'time_seconds': 45, 'description': 'Maintain straight body alignment on forearms and toes.'},
                ],
            },
            {
                'title': 'Core Crusher',
                'description': 'A focused core workout targeting abs, obliques, and lower back for a stronger midsection.',
                'goal': 'general_fitness',
                'location': 'home',
                'level': 'intermediate',
                'min_session_duration': 15,
                'max_session_duration': 30,
                'min_days_per_week': 2,
                'max_days_per_week': 4,
                'total_time_seconds': 300,
                'exercises': [
                    {'order': 1, 'title': 'Plank Hold', 'time_seconds': 45, 'description': 'Core. Shoulders.'},
                    {'order': 2, 'title': 'Bicycle Crunch', 'time_seconds': 45, 'description': 'Abs. Obliques.'},
                    {'order': 3, 'title': 'Leg Raise', 'time_seconds': 45, 'description': 'Lower Abs.'},
                    {'order': 4, 'title': 'Russian Twist', 'time_seconds': 45, 'description': 'Obliques. Core.'},
                    {'order': 5, 'title': 'Dead Bug', 'time_seconds': 45, 'description': 'Deep Core. Stability.'},
                    {'order': 6, 'title': 'Side Plank Left', 'time_seconds': 30, 'description': 'Obliques. Hip.'},
                    {'order': 7, 'title': 'Side Plank Right', 'time_seconds': 30, 'description': 'Obliques. Hip.'},
                ],
            },
            {
                'title': 'Upper Body Blast',
                'description': 'A dumbbell and barbell upper body gym session targeting chest, shoulders, back, and arms for maximum hypertrophy.',
                'goal': 'muscle_gain',
                'location': 'gym',
                'level': 'intermediate',
                'min_session_duration': 40,
                'max_session_duration': 60,
                'min_days_per_week': 3,
                'max_days_per_week': 5,
                'total_time_seconds': 2400,
                'estimated_calories': 250,
                'equipment_note': 'Dumbbells & Barbell',
                'category_name': 'Free Weights',
                'exercises': [
                    {'order': 1, 'title': 'Dumbbell Shoulder Press', 'time_seconds': 45, 'description': 'Shoulders. Triceps.'},
                    {'order': 2, 'title': 'Dumbbell Biceps Curl', 'time_seconds': 45, 'description': 'Biceps. Forearms.'},
                    {'order': 3, 'title': 'Dumbbell Lateral Raise', 'time_seconds': 45, 'description': 'Side Deltoid.'},
                    {'order': 4, 'title': 'Dumbbell Bent Over Row', 'time_seconds': 45, 'description': 'Back. Biceps.'},
                    {'order': 5, 'title': 'Dumbbell Triceps Kickback', 'time_seconds': 45, 'description': 'Triceps.'},
                    {'order': 6, 'title': 'Dumbbell Front Raise', 'time_seconds': 45, 'description': 'Front Deltoid.'},
                    {'order': 7, 'title': 'Push Up', 'time_seconds': 45, 'description': 'Chest. Triceps.'},
                    {'order': 8, 'title': 'Rest', 'time_seconds': 45, 'description': 'Breathe and recover.'},
                ],
            },
            {
                'title': 'Leg Day Power',
                'description': 'Heavy compound lower body strength circuit at gym targeting quads, hamstrings, glutes, and raw power.',
                'goal': 'strength',
                'location': 'gym',
                'level': 'advanced',
                'min_session_duration': 50,
                'max_session_duration': 75,
                'min_days_per_week': 3,
                'max_days_per_week': 4,
                'total_time_seconds': 3000,
                'estimated_calories': 320,
                'equipment_note': 'Barbell & Squat Rack',
                'category_name': 'Free Weights',
                'exercises': [
                    {'order': 1, 'title': 'Bodyweight Squat', 'time_seconds': 45, 'description': 'Quads. Glutes.'},
                    {'order': 2, 'title': 'Reverse Lunge Left', 'time_seconds': 45, 'description': 'Quads. Glutes.'},
                    {'order': 3, 'title': 'Reverse Lunge Right', 'time_seconds': 45, 'description': 'Quads. Glutes.'},
                    {'order': 4, 'title': 'Glute Bridge', 'time_seconds': 45, 'description': 'Glutes. Hamstrings.'},
                    {'order': 5, 'title': 'Squat Jump', 'time_seconds': 45, 'description': 'Legs. Power.'},
                    {'order': 6, 'title': 'Calf Raise', 'time_seconds': 45, 'description': 'Calves.'},
                    {'order': 7, 'title': 'Wall Sit', 'time_seconds': 45, 'description': 'Quads. Endurance.'},
                    {'order': 8, 'title': 'Hip Thrust', 'time_seconds': 45, 'description': 'Glutes. Hamstrings.'},
                    {'order': 9, 'title': 'Rest', 'time_seconds': 45, 'description': 'Breathe and recover.'},
                ],
            },
            {
                'title': 'Morning Energizer',
                'description': 'A quick low-impact morning routine to wake up the body and boost energy for the day at home.',
                'goal': 'general_fitness',
                'location': 'home',
                'level': 'beginner',
                'min_session_duration': 15,
                'max_session_duration': 30,
                'min_days_per_week': 3,
                'max_days_per_week': 7,
                'total_time_seconds': 240,
                'exercises': [
                    {'order': 1, 'title': 'Jumping Jacks', 'time_seconds': 30, 'description': 'Full Body. Warm Up.'},
                    {'order': 2, 'title': 'Arm Circles', 'time_seconds': 30, 'description': 'Shoulders. Mobility.'},
                    {'order': 3, 'title': 'Hip Rotation', 'time_seconds': 30, 'description': 'Hips. Mobility.'},
                    {'order': 4, 'title': 'High Knees', 'time_seconds': 30, 'description': 'Cardio. Hip Flexors.'},
                    {'order': 5, 'title': 'Bodyweight Squat', 'time_seconds': 30, 'description': 'Legs. Activation.'},
                    {'order': 6, 'title': 'Push Up', 'time_seconds': 30, 'description': 'Chest. Activation.'},
                    {'order': 7, 'title': 'Child Pose Stretch', 'time_seconds': 30, 'description': 'Back. Cool Down.'},
                    {'order': 8, 'title': 'Deep Breathing', 'time_seconds': 30, 'description': 'Relax. Focus.'},
                ],
            },
            {
                'title': 'HIIT Cardio Stamina',
                'description': 'High-intensity interval stamina training to build cardiovascular lung capacity and endurance.',
                'goal': 'endurance',
                'location': 'home',
                'level': 'intermediate',
                'min_session_duration': 30,
                'max_session_duration': 45,
                'min_days_per_week': 3,
                'max_days_per_week': 5,
                'total_time_seconds': 1800,
                'estimated_calories': 220,
                'equipment_note': 'No equipment',
                'category_name': 'Body warm-up',
                'exercises': [
                    {'order': 1, 'title': 'High Knees', 'time_seconds': 45, 'description': 'Cardio.'},
                    {'order': 2, 'title': 'Mountain Climber', 'time_seconds': 45, 'description': 'Endurance.'},
                    {'order': 3, 'title': 'Burpees', 'time_seconds': 45, 'description': 'Full body stamina.'},
                    {'order': 4, 'title': 'Jumping Jacks', 'time_seconds': 45, 'description': 'Pacing.'},
                ],
            },
            {
                'title': 'Gym Full Body Fat Shredder',
                'description': 'Fast-paced machine & dumbbell circuit for maximizing caloric expenditure in the gym.',
                'goal': 'fat_loss',
                'location': 'gym',
                'level': 'intermediate',
                'min_session_duration': 40,
                'max_session_duration': 55,
                'min_days_per_week': 4,
                'max_days_per_week': 5,
                'total_time_seconds': 2400,
                'estimated_calories': 350,
                'equipment_note': 'Dumbbells & Machines',
                'category_name': 'Free Weights',
                'exercises': [
                    {'order': 1, 'title': 'Goblet Squats', 'time_seconds': 45, 'description': 'Quads & Glutes.'},
                    {'order': 2, 'title': 'Dumbbell Thrusters', 'time_seconds': 45, 'description': 'Full body burn.'},
                    {'order': 3, 'title': 'Row Machine Sprint', 'time_seconds': 60, 'description': 'Cardio burn.'},
                ],
            },
            {
                'title': 'Pure Heavy Strength Protocol',
                'description': 'Barbell deadlift and bench press specialization for breaking plateau and building maximal strength.',
                'goal': 'strength',
                'location': 'gym',
                'level': 'advanced',
                'min_session_duration': 60,
                'max_session_duration': 90,
                'min_days_per_week': 3,
                'max_days_per_week': 4,
                'total_time_seconds': 3600,
                'estimated_calories': 400,
                'equipment_note': 'Barbell, Bench, Plates',
                'category_name': 'Barbell',
                'exercises': [
                    {'order': 1, 'title': 'Barbell Bench Press', 'time_seconds': 60, 'description': 'Heavy 5x5.'},
                    {'order': 2, 'title': 'Barbell Deadlift', 'time_seconds': 60, 'description': 'Heavy 3x5.'},
                ],
            },
        ]

        for plan_data in plans:
            category = None
            if 'category_name' in plan_data:
                category, _ = Category.objects.get_or_create(name=plan_data['category_name'])
            qs = WorkoutPlan.objects.filter(title=plan_data['title'])
            if qs.count() > 1:
                qs.exclude(pk=qs.first().pk).delete()
            plan = qs.first()
            created = not bool(plan)
            if not plan:
                plan = WorkoutPlan(
                    title=plan_data['title'],
                    description=plan_data['description'],
                    goal=plan_data.get('goal', 'general_fitness'),
                    location=plan_data.get('location', 'gym'),
                    level=plan_data['level'],
                    min_session_duration=plan_data.get('min_session_duration', 30),
                    max_session_duration=plan_data.get('max_session_duration', 60),
                    min_days_per_week=plan_data.get('min_days_per_week', 3),
                    max_days_per_week=plan_data.get('max_days_per_week', 4),
                    total_time_seconds=plan_data['total_time_seconds'],
                    estimated_calories=plan_data.get('estimated_calories', 60),
                    equipment_note=plan_data.get('equipment_note', 'No equipment'),
                    category=category,
                    is_active=True,
                )
                plan.save()
            else:
                plan.description = plan_data['description']
                plan.goal = plan_data.get('goal', plan.goal or 'general_fitness')
                plan.location = plan_data.get('location', plan.location or 'gym')
                plan.level = plan_data['level']
                plan.min_session_duration = plan_data.get('min_session_duration', plan.min_session_duration)
                plan.max_session_duration = plan_data.get('max_session_duration', plan.max_session_duration)
                plan.min_days_per_week = plan_data.get('min_days_per_week', plan.min_days_per_week)
                plan.max_days_per_week = plan_data.get('max_days_per_week', plan.max_days_per_week)
                plan.total_time_seconds = plan_data['total_time_seconds']
                plan.estimated_calories = plan_data.get('estimated_calories', 60)
                plan.equipment_note = plan_data.get('equipment_note', 'No equipment')
                plan.category = category
                plan.save()

            plan.exercises.all().delete()
            for ex in plan_data['exercises']:
                WorkoutPlanExercise.objects.create(plan=plan, **ex)
            self.stdout.write(f"  {'Created' if created else 'Updated'}: {plan.title}")

    def seed_logs(self):
        users = User.objects.all()
        if not users.exists():
            self.stdout.write(self.style.WARNING('No users found, skipping logs.'))
            return

        workouts = list(Workout.objects.filter(is_active=True)[:5])
        if not workouts:
            return

        now = timezone.now()
        offsets = [0, 1, 3, 5, 7]

        for user in users:
            WorkoutLog.objects.filter(user=user).delete()
            for i, workout in enumerate(workouts):
                log = WorkoutLog.objects.create(
                    user=user,
                    workout=workout,
                    duration_minutes=workout.duration_minutes,
                    calories_burned=workout.duration_minutes * 6,
                )
                for s in range(1, 4):
                    WorkoutSet.objects.create(log=log, kg=40 + s * 5, reps=10, is_checked=True)
                WorkoutLog.objects.filter(pk=log.pk).update(
                    logged_at=now - timedelta(days=offsets[i])
                )
            streak, _ = UserStreak.objects.get_or_create(user=user)
            streak.current_streak = 5
            streak.longest_streak = 14
            streak.last_logged_date = now.date()
            streak.save()

            # Seed personal records (1RM)
            prs = [
                {'exercise_name': 'Bench Press 1RM', 'weight_kg': 102.50, 'reps': 1, 'achieved_date': now.date() - timedelta(days=6), 'equipment_note': 'barbell', 'delta_display': '↑ +5kg', 'icon': 'bench_press'},
                {'exercise_name': 'Back Squat 1RM', 'weight_kg': 135.00, 'reps': 1, 'achieved_date': now.date() - timedelta(days=10), 'equipment_note': 'barbell', 'delta_display': '↑ +7.5kg', 'icon': 'squat'},
                {'exercise_name': 'Deadlift 1RM', 'weight_kg': 160.00, 'reps': 1, 'achieved_date': now.date() - timedelta(days=15), 'equipment_note': 'barbell', 'delta_display': '↑ +10kg', 'icon': 'deadlift'},
            ]
            for pr_item in prs:
                PersonalRecord.objects.update_or_create(
                    user=user,
                    exercise_name=pr_item['exercise_name'],
                    defaults=pr_item
                )

            self.stdout.write(f'  Logs & Progress PRs seeded for: {user.email}')

    def seed_content(self):
        self.stdout.write('Seeding educational content...')
        guides = [
            {
                'title': 'Beginner Barbell Guide',
                'content_type': 'guide',
                'description': 'Master the fundamentals of barbell training including grip, stance, and bar path.',
                'equipment_titles': ['Barbell'],
            },
            {
                'title': 'How to Bench Press with Proper Form',
                'content_type': 'article',
                'description': 'Step-by-step setup, arch, leg drive, and breathing techniques for bench pressing.',
                'equipment_titles': ['Barbell'],
            },
            {
                'title': 'Barbell Safety & Spotting Guidelines',
                'content_type': 'safety',
                'description': 'Crucial safety protocols for lifting heavy, using safety pins, and working with spotters.',
                'equipment_titles': ['Barbell'],
            },
            {
                'title': 'Dumbbell Mastery & Stability',
                'content_type': 'guide',
                'description': 'Unilateral training principles to eliminate muscle imbalances with dumbbells.',
                'equipment_titles': ['Dumbbell'],
            },
            {
                'title': 'Cable Machine Angle Optimization',
                'content_type': 'guide',
                'description': 'How to adjust pulley heights to align tension with muscle fiber orientation.',
                'equipment_titles': ['Cable Machine'],
            },
            {
                'title': 'Breathing Under Load: The Valsalva Maneuver',
                'content_type': 'safety',
                'description': 'Creating intra-abdominal pressure to protect the spine during heavy squats and deadlifts.',
                'equipment_titles': ['Barbell'],
            },
            {
                'title': 'Progressive Overload Principles',
                'content_type': 'article',
                'description': 'How to systematically increase weight, reps, or sets for continuous hypertrophy and strength.',
                'equipment_titles': [],
            },
            {
                'title': 'Dynamic Warm-Up vs Static Stretching',
                'content_type': 'guide',
                'description': 'Why dynamic movements prime your nervous system and prevent muscle tears before lifting.',
                'equipment_titles': [],
            },
        ]

        for item in guides:
            content, created = EducationalContent.objects.get_or_create(
                title=item['title'],
                defaults={
                    'content_type': item['content_type'],
                    'description': item['description'],
                }
            )
            for eq_title in item.get('equipment_titles', []):
                eq = Equipment.objects.filter(title__icontains=eq_title).first()
                if eq:
                    content.equipment.add(eq)
            self.stdout.write(f"  {'Created' if created else 'Existing'}: {content.title}")

    def seed_notifications(self):
        from dashboard.models import UserNotification
        self.stdout.write('Seeding user notifications...')
        demo_items = [
            {
                'title': '20% off',
                'message': 'You will get flat 20% off next 3 months.',
                'notification_type': 'offer',
                'metadata': {'discount_percent': 20, 'duration_months': 3},
            },
            {
                'title': 'MoneyBack',
                'message': 'You will get flat 20% off next 3 months.',
                'notification_type': 'offer',
                'metadata': {'guarantee': '30_days'},
            },
            {
                'title': 'Offer! Offer!',
                'message': 'You will get flat 20% off next 3 months.',
                'notification_type': 'offer',
                'metadata': {'promo_code': 'PROMO20'},
            },
        ]

        users = list(User.objects.all())
        # Global broadcast notification (user=None)
        for item in demo_items:
            UserNotification.objects.get_or_create(
                title=item['title'],
                user=None,
                defaults=item
            )

        # User-specific notifications
        for u in users:
            for item in demo_items:
                UserNotification.objects.get_or_create(
                    title=item['title'],
                    user=u,
                    defaults=item
                )
        self.stdout.write('  User demo notifications seeded successfully in database.')

