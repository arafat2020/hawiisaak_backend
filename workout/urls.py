from django.urls import path
from .views import (
    DashboardView,
    CategoryListCreateView, CategoryDetailView,
    EquipmentListCreateView, EquipmentDetailView,
    WorkoutListView, WorkoutDetailView, ScanWorkoutDetailView,
    WorkoutAdminListCreateView, WorkoutAdminDetailView,
    BookmarkToggleView, BookmarkListView,
    WorkoutLogView, WorkoutLogDetailView,
    CardioLogView, CardioLogDetailView,
    EquipmentScanView, EquipmentScanSelectView, EquipmentScanQuotaView, HealthCheckView,
    WorkoutPlanListView, WorkoutPlanDetailView, WorkoutPlanScheduleView, WorkoutPlanDayDetailView, WorkoutPlanCompleteView,
    NewToFitnessPlansView,
    WorkoutSessionRecordView, WorkoutProgressSummaryView,
    WorkoutPlanAdminListCreateView, WorkoutPlanAdminDetailView,
    WorkoutSessionStartView, WorkoutSessionActiveView, WorkoutSessionDetailView,
    WorkoutSessionAddExerciseView, WorkoutSessionSetView, WorkoutSessionCardioView,
    WorkoutSessionNoteView, WorkoutSessionCompleteExerciseView,
    WorkoutSessionSaveView, WorkoutSessionFinishView, WorkoutSessionHistoryView,
    ProgressView, ExpertTipsListView, ExpertTipDetailView,
    DashboardForYouView, DashboardBrowseView, TrendingWorkoutListView, TrendingPlanListView,
    FitTrackWorkoutListView, FitTrackWorkoutDetailView, FitTrackEquipmentScanView,
    FitTrackHomeView, FitTrackCategoryListView, FitTrackWorkoutCompleteView, FitTrackProgressHistoryView,
)

urlpatterns = [
    # FitTrack workout API
    path('fittrack/workouts/', FitTrackWorkoutListView.as_view(), name='fittrack-workout-list'),
    path('fittrack/workouts/<int:pk>/', FitTrackWorkoutDetailView.as_view(), name='fittrack-workout-detail-pk'),
    path('fittrack/workouts/<str:pk>/', FitTrackWorkoutDetailView.as_view(), name='fittrack-workout-detail-slug'),
    path('equipment/scan/', FitTrackEquipmentScanView.as_view(), name='fittrack-equipment-scan'),
    path('home/', FitTrackHomeView.as_view(), name='fittrack-home'),
    path('workouts/categories/', FitTrackCategoryListView.as_view(), name='fittrack-workout-categories'),
    path('workouts/<int:pk>/complete/', FitTrackWorkoutCompleteView.as_view(), name='fittrack-workout-complete'),
    path('progress/history/', FitTrackProgressHistoryView.as_view(), name='fittrack-workout-progress-history'),

    # Dashboard
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('dashboard/for-you/', DashboardForYouView.as_view(), name='dashboard-for-you'),
    path('dashboard/for-you/plans/', WorkoutPlanListView.as_view(), name='dashboard-for-you-plans'),
    path('dashboard/browse/', DashboardBrowseView.as_view(), name='dashboard-browse'),
    path('dashboard/browse/plans/', WorkoutPlanListView.as_view(), name='dashboard-browse-plans'),
    path('dashboard/expert-tips/', ExpertTipsListView.as_view(), name='dashboard-expert-tips'),
    path('dashboard/expert-tips/<int:pk>/', ExpertTipDetailView.as_view(), name='dashboard-expert-tips-detail'),
    path('dashboard/trending/', TrendingWorkoutListView.as_view(), name='dashboard-trending'),
    path('dashboard/trending/plans/', TrendingPlanListView.as_view(), name='dashboard-trending-plans'),
    path('dashboard/plans/', WorkoutPlanListView.as_view(), name='dashboard-plan-list'),
    path('dashboard/plans/<int:pk>/', WorkoutPlanDetailView.as_view(), name='dashboard-plan-detail'),
    path('dashboard/<int:pk>/', WorkoutDetailView.as_view(), name='dashboard-workout-detail-pk'),
    path('dashboard/workout/<int:pk>/', WorkoutDetailView.as_view(), name='dashboard-workout-detail'),
    path('dashboard/workouts/<int:pk>/', WorkoutDetailView.as_view(), name='dashboard-workouts-detail'),

    # Expert Tips & Educational Content
    path('expert-tips/', ExpertTipsListView.as_view(), name='expert-tips-list'),
    path('expert-tips/<int:pk>/', ExpertTipDetailView.as_view(), name='expert-tip-detail'),
    path('educational-content/', ExpertTipsListView.as_view(), name='educational-content-list'),
    path('educational-content/<int:pk>/', ExpertTipDetailView.as_view(), name='educational-content-detail'),

    # Trending
    path('trending/', TrendingWorkoutListView.as_view(), name='trending-list'),
    path('workouts/trending/', TrendingWorkoutListView.as_view(), name='workout-trending-list'),
    path('trending/plans/', TrendingPlanListView.as_view(), name='trending-plan-list'),

    # Progress & Analytics
    path('progress/', ProgressView.as_view(), name='workout-progress'),
    path('progress/summary/', WorkoutProgressSummaryView.as_view(), name='workout-progress-summary'),
    path('workout-sessions/progress/', ProgressView.as_view(), name='workout-sessions-progress'),

    # Category (admin CRUD + user GET)
    path('categories/', CategoryListCreateView.as_view(), name='category-list'),
    path('categories/<int:pk>/', CategoryDetailView.as_view(), name='category-detail'),

    # Equipment (admin CRUD + user GET)
    path('equipment/', EquipmentListCreateView.as_view(), name='equipment-list'),
    path('equipment/<int:pk>/', EquipmentDetailView.as_view(), name='equipment-detail'),
    path('equipment/<int:pk>/exercises/', WorkoutListView.as_view(), name='equipment-exercises'),
    path('equipment/<int:pk>/workouts/', WorkoutListView.as_view(), name='equipment-workouts'),

    # Workouts & Exercises (user side)
    path('workouts/', WorkoutListView.as_view(), name='workout-list'),
    path('workouts/<int:pk>/', WorkoutDetailView.as_view(), name='workout-detail'),
    path('exercises/', WorkoutListView.as_view(), name='exercise-list'),
    path('exercises/<int:pk>/', WorkoutDetailView.as_view(), name='exercise-detail'),

    # Workouts (admin side)
    path('admin/workouts/', WorkoutAdminListCreateView.as_view(), name='admin-workout-list'),
    path('admin/workouts/<int:pk>/', WorkoutAdminDetailView.as_view(), name='admin-workout-detail'),

    # Bookmarks
    path('workouts/<int:pk>/bookmark/', BookmarkToggleView.as_view(), name='bookmark-toggle'),
    path('bookmarks/', BookmarkListView.as_view(), name='bookmark-list'),

    # AI Equipment Scan & Manual Selection
    path('scan/', EquipmentScanView.as_view(), name='equipment-scan'),
    path('scan/quota/', EquipmentScanQuotaView.as_view(), name='equipment-scan-quota'),
    path('scan/<int:pk>/', ScanWorkoutDetailView.as_view(), name='scan-workout-detail'),
    path('scan/<int:scan_id>/select/', EquipmentScanSelectView.as_view(), name='equipment-scan-select-legacy'),
    path('equipment-scans/', EquipmentScanView.as_view(), name='equipment-scans-list'),
    path('equipment-scans/quota/', EquipmentScanQuotaView.as_view(), name='equipment-scans-quota'),
    path('equipment-scans/<int:pk>/', ScanWorkoutDetailView.as_view(), name='equipment-scans-detail'),
    path('equipment-scans/<int:scan_id>/select/', EquipmentScanSelectView.as_view(), name='equipment-scans-select'),

    # Workout Sessions & Execution Lifecycle
    path('workout-sessions/', WorkoutSessionStartView.as_view(), name='workout-session-create'),
    path('workout-sessions/start/', WorkoutSessionStartView.as_view(), name='workout-session-start'),
    path('workout-sessions/record/', WorkoutSessionRecordView.as_view(), name='workout-session-record'),
    path('workout-sessions/active/', WorkoutSessionActiveView.as_view(), name='workout-session-active'),
    path('workout-sessions/history/', WorkoutSessionHistoryView.as_view(), name='workout-session-history'),

    # Active Session convenience routes (no session id required in URL)
    path('workout-sessions/active/add-exercise/', WorkoutSessionAddExerciseView.as_view(), {'pk': 'active'}, name='workout-session-active-add-exercise'),
    path('workout-sessions/active/sets/', WorkoutSessionSetView.as_view(), {'pk': 'active'}, name='workout-session-active-sets'),
    path('workout-sessions/active/cardio/', WorkoutSessionCardioView.as_view(), {'pk': 'active'}, name='workout-session-active-cardio'),
    path('workout-sessions/active/notes/', WorkoutSessionNoteView.as_view(), {'pk': 'active'}, name='workout-session-active-notes'),
    path('workout-sessions/active/exercises/<int:exercise_id>/complete/', WorkoutSessionCompleteExerciseView.as_view(), {'pk': 'active'}, name='workout-session-active-complete-exercise'),
    path('workout-sessions/active/save/', WorkoutSessionSaveView.as_view(), {'pk': 'active'}, name='workout-session-active-save'),
    path('workout-sessions/active/finish/', WorkoutSessionFinishView.as_view(), {'pk': 'active'}, name='workout-session-active-finish'),

    # Explicit session ID routes
    path('workout-sessions/<int:pk>/', WorkoutSessionDetailView.as_view(), name='workout-session-detail'),
    path('workout-sessions/<int:pk>/add-exercise/', WorkoutSessionAddExerciseView.as_view(), name='workout-session-add-exercise'),
    path('workout-sessions/<int:pk>/sets/', WorkoutSessionSetView.as_view(), name='workout-session-sets'),
    path('workout-sessions/<int:pk>/cardio/', WorkoutSessionCardioView.as_view(), name='workout-session-cardio'),
    path('workout-sessions/<int:pk>/notes/', WorkoutSessionNoteView.as_view(), name='workout-session-notes'),
    path('workout-sessions/<int:pk>/exercises/<int:exercise_id>/complete/', WorkoutSessionCompleteExerciseView.as_view(), name='workout-session-complete-exercise'),
    path('workout-sessions/<int:pk>/save/', WorkoutSessionSaveView.as_view(), name='workout-session-save'),
    path('workout-sessions/<int:pk>/finish/', WorkoutSessionFinishView.as_view(), name='workout-session-finish'),

    # Legacy Workout Logging
    path('logs/workout/', WorkoutLogView.as_view(), name='workout-log-list'),
    path('logs/workout/<int:pk>/', WorkoutLogDetailView.as_view(), name='workout-log-detail'),

    # Legacy Cardio Logging
    path('logs/cardio/', CardioLogView.as_view(), name='cardio-log-list'),
    path('logs/cardio/<int:pk>/', CardioLogDetailView.as_view(), name='cardio-log-detail'),

    # Workout Plans
    path('plans/', WorkoutPlanListView.as_view(), name='plan-list'),
    path('plans/new-to-fitness/', NewToFitnessPlansView.as_view(), name='new-to-fitness-plans'),
    path('plans/<int:pk>/', WorkoutPlanDetailView.as_view(), name='plan-detail'),
    path('plans/<int:pk>/schedule/', WorkoutPlanScheduleView.as_view(), name='plan-schedule'),
    path('plans/<int:pk>/days/', WorkoutPlanScheduleView.as_view(), name='plan-days-list'),
    path('plans/<int:pk>/days/<str:day>/', WorkoutPlanDayDetailView.as_view(), name='plan-day-detail'),
    path('plans/<int:pk>/complete/', WorkoutPlanCompleteView.as_view(), name='plan-complete'),

    # Workout Plans (admin)
    path('admin/plans/', WorkoutPlanAdminListCreateView.as_view(), name='admin-plan-list'),
    path('admin/plans/<int:pk>/', WorkoutPlanAdminDetailView.as_view(), name='admin-plan-detail'),

    # Health / manual test
    path('health/', HealthCheckView.as_view(), name='health-check'),
]
