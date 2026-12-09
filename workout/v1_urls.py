from django.urls import path
from .views import (
    FitTrackHomeView,
    FitTrackCategoryListView,
    FitTrackWorkoutListView,
    FitTrackWorkoutDetailView,
    FitTrackWorkoutCompleteView,
    FitTrackEquipmentScanView,
    FitTrackProgressHistoryView,
    ProgressView,
    WorkoutPlanListView,
    WorkoutPlanDetailView,
    WorkoutPlanScheduleView,
    WorkoutPlanDayDetailView,
    NewToFitnessPlansView,
    WorkoutSessionRecordView,
    WorkoutProgressSummaryView,
)

urlpatterns = [
    # Feature A: Home Screen
    path('home/', FitTrackHomeView.as_view(), name='v1-home'),

    # Feature B: Categories & Body Parts
    path('workouts/categories/', FitTrackCategoryListView.as_view(), name='v1-workout-categories'),

    # Feature C & D: Workout Listing & Details
    path('workouts/', FitTrackWorkoutListView.as_view(), name='v1-workout-list'),
    path('workouts/<int:pk>/', FitTrackWorkoutDetailView.as_view(), name='v1-workout-detail-pk'),
    path('workouts/<str:pk>/', FitTrackWorkoutDetailView.as_view(), name='v1-workout-detail-slug'),

    # Feature E: Equipment Scanning
    path('equipment/scan/', FitTrackEquipmentScanView.as_view(), name='v1-equipment-scan'),

    # Bespoke Workout Plans & Days
    path('plans/', WorkoutPlanListView.as_view(), name='v1-plan-list'),
    path('plans/new-to-fitness/', NewToFitnessPlansView.as_view(), name='v1-new-to-fitness-plans'),
    path('plans/<int:pk>/', WorkoutPlanDetailView.as_view(), name='v1-plan-detail'),
    path('plans/<int:pk>/schedule/', WorkoutPlanScheduleView.as_view(), name='v1-plan-schedule'),
    path('plans/<int:pk>/days/', WorkoutPlanScheduleView.as_view(), name='v1-plan-days-list'),
    path('plans/<int:pk>/days/<str:day>/', WorkoutPlanDayDetailView.as_view(), name='v1-plan-day-detail'),

    # Workout Sessions Direct Recording
    path('workout-sessions/record/', WorkoutSessionRecordView.as_view(), name='v1-workout-session-record'),

    # Feature F: User Progress, Completion & Summary
    path('workouts/<int:pk>/complete/', FitTrackWorkoutCompleteView.as_view(), name='v1-workout-complete'),
    path('progress/', ProgressView.as_view(), name='v1-progress'),
    path('progress/summary/', WorkoutProgressSummaryView.as_view(), name='v1-progress-summary'),
    path('progress/history/', FitTrackProgressHistoryView.as_view(), name='v1-progress-history'),
]

