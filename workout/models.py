from django.db import models
from django.conf import settings
from cloudinary.models import CloudinaryField


class Category(models.Model):
    # Left over from before VA.json became the only dataset: kept for history, hidden from every list.
    is_retired = models.BooleanField(default=False)
    BODY_REGION_CHOICES = [
        ('upper_body', 'Upper Body'),
        ('lower_body', 'Lower Body'),
        ('core', 'Core'),
    ]

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True, blank=True, null=True)
    body_region = models.CharField(max_length=30, choices=BODY_REGION_CHOICES, default='upper_body', blank=True)
    icon = models.CharField(max_length=100, blank=True, default='')
    image = CloudinaryField('image', folder='categories/', null=True, blank=True)
    image_url = models.URLField(max_length=500, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug and self.name:
            from django.utils.text import slugify
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1
            while Category.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)


class Equipment(models.Model):
    # Left over from before VA.json became the only dataset: kept for history, hidden from every list.
    is_retired = models.BooleanField(default=False)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='equipment')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    image = CloudinaryField('image', folder='equipment/', null=True, blank=True)
    image_url = models.URLField(max_length=500, blank=True, default='')
    total_scans = models.PositiveIntegerField(default=0)
    match_accuracy = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class Workout(models.Model):
    # Left over from before VA.json became the only dataset: kept for history, hidden from every list.
    is_retired = models.BooleanField(default=False)
    LEVEL_CHOICES = [('beginner', 'Beginner'), ('intermediate', 'Intermediate'), ('hard', 'Hard')]
    FLAG_CHOICES = [('home', 'Home'), ('gym', 'Gym')]

    title = models.CharField(max_length=200)
    image = CloudinaryField('image', folder='workouts/', null=True, blank=True)
    image_url = models.URLField(max_length=500, blank=True, default='')
    video = CloudinaryField('video', folder='workouts/videos/', resource_type='video', null=True, blank=True)
    video_url = models.CharField(max_length=500, blank=True, default='')
    duration_minutes = models.PositiveIntegerField(default=0)
    level = models.CharField(max_length=15, choices=LEVEL_CHOICES, default='beginner')
    flag = models.CharField(max_length=10, choices=FLAG_CHOICES, default='gym')
    sets = models.CharField(max_length=20, blank=True)       # e.g. "3-5"
    reps = models.CharField(max_length=20, blank=True)       # e.g. "6-12"
    rest = models.CharField(max_length=20, blank=True)       # e.g. "60s-90s"
    target_muscles = models.JSONField(default=list, blank=True)
    muscle_images = models.JSONField(default=list, blank=True)  # [{muscle, role, image}]
    equipment = models.ManyToManyField(Equipment, blank=True, related_name='workouts')
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='workouts')
    calories = models.PositiveIntegerField(default=120, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # --- Exercise dataset (resources/vitalanimations_4k/VA.json) ---
    SECTION_CHOICES = [('upper', 'Upper Body'), ('lower', 'Lower Body'), ('core', 'Core'), ('cardio', 'Cardio')]
    external_id = models.CharField(max_length=20, unique=True, null=True, blank=True)  # e.g. HX0042
    source = models.CharField(max_length=20, blank=True, default='')        # vital / gymvisual / bespoke
    hykx_section = models.CharField(max_length=10, choices=SECTION_CHOICES, blank=True, default='')
    exercise_type = models.CharField(max_length=20, blank=True, default='')  # strength / stretching / mobility / cardio
    exercise_description = models.TextField(blank=True, default='')
    video_url_hd = models.CharField(max_length=500, blank=True, default='')  # 1080p mp4 for the detail view
    video_url_480 = models.CharField(max_length=500, blank=True, default='')  # 480p mp4 (low bandwidth)
    video_url_4k = models.CharField(max_length=500, blank=True, default='')   # 4k mp4
    movement_type = models.CharField(max_length=10, blank=True, default='')  # push / pull / static
    joint_type = models.CharField(max_length=10, blank=True, default='')     # multi / single
    modality = models.CharField(max_length=20, blank=True, default='')       # free_weight / cable / machine
    attribution = models.CharField(max_length=200, blank=True, default='')
    is_free = models.BooleanField(default=False)  # part of a free New to Fitness plan

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    @property
    def slug(self):
        from django.utils.text import slugify
        base = slugify(self.title) or 'workout'
        return f"{base}-{self.id}" if self.id else base

    @property
    def description(self):
        first_step = self.steps.first()
        return first_step.description if first_step else ''


class WorkoutStep(models.Model):
    workout = models.ForeignKey(Workout, on_delete=models.CASCADE, related_name='steps')
    order = models.PositiveIntegerField(default=1)
    description = models.TextField()

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"{self.workout.title} - Step {self.order}"


class WorkoutBookmark(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='bookmarks')
    workout = models.ForeignKey(Workout, on_delete=models.CASCADE, related_name='bookmarks')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'workout')

    def __str__(self):
        return f"{self.user.email} → {self.workout.title}"


class WorkoutLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='workout_logs')
    workout = models.ForeignKey(Workout, on_delete=models.CASCADE, related_name='logs')
    note = models.TextField(blank=True)
    duration_minutes = models.PositiveIntegerField(default=0)
    calories_burned = models.PositiveIntegerField(default=0)
    logged_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-logged_at']

    def __str__(self):
        return f"{self.user.email} - {self.workout.title}"


class WorkoutSet(models.Model):
    log = models.ForeignKey(WorkoutLog, on_delete=models.CASCADE, related_name='sets')
    kg = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    reps = models.PositiveIntegerField(null=True, blank=True)
    is_checked = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.log} - {self.kg}kg x {self.reps}"


class CardioLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='cardio_logs')
    workout = models.ForeignKey(Workout, on_delete=models.CASCADE, related_name='cardio_logs')
    note = models.TextField(blank=True)
    time_minutes = models.PositiveIntegerField(default=0)
    distance_km = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    speed_kmh = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    incline = models.DecimalField(max_digits=4, decimal_places=1, default=0)
    logged_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-logged_at']

    def __str__(self):
        return f"{self.user.email} - cardio - {self.logged_at.date()}"


class UserStreak(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='streak')
    current_streak = models.PositiveIntegerField(default=0)
    longest_streak = models.PositiveIntegerField(default=0, null=True, blank=True)
    last_logged_date = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"{self.user.email} - {self.current_streak} days (best: {self.longest_streak})"


class PersonalRecord(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='personal_records')
    exercise_name = models.CharField(max_length=150)
    weight_kg = models.DecimalField(max_digits=6, decimal_places=2)
    reps = models.PositiveIntegerField(default=1)
    achieved_date = models.DateField(null=True, blank=True)
    equipment_note = models.CharField(max_length=100, blank=True, default='')
    delta_display = models.CharField(max_length=50, blank=True, default='')
    icon = models.CharField(max_length=50, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-weight_kg']

    def __str__(self):
        return f"{self.user.email} - {self.exercise_name}: {self.weight_kg}kg"


class WorkoutPlan(models.Model):
    # Left over from before VA.json became the only dataset: kept for history, hidden from every list.
    is_retired = models.BooleanField(default=False)

    GOAL_CHOICES = [
        ('muscle_gain', 'Muscle Gain'),
        ('fat_loss', 'Fat Loss'),
        ('strength', 'Strength'),
        ('endurance', 'Endurance'),
        ('general_fitness', 'General Fitness'),
    ]

    LEVEL_CHOICES = [
        ('beginner', 'Beginner'),
        ('intermediate', 'Intermediate'),
        ('advanced', 'Advanced'),
    ]

    LOCATION_CHOICES = [
        ('home', 'Home'),
        ('gym', 'Gym'),
    ]

    PROGRAM_CHOICES = [('general', 'General'), ('new_to_fitness', 'New to Fitness (free)')]

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    # Explicit key for the free "New to Fitness" programmes (one active plan per location).
    program = models.CharField(max_length=20, choices=PROGRAM_CHOICES, default='general', db_index=True)

    image = CloudinaryField(
        'image',
        folder='plans/',
        null=True,
        blank=True
    )
    image_url = models.URLField(max_length=500, blank=True, default='')

    goal = models.CharField(
        max_length=30,
        choices=GOAL_CHOICES,
        default='general_fitness'
    )

    level = models.CharField(
        max_length=15,
        choices=LEVEL_CHOICES,
        default='beginner'
    )

    location = models.CharField(
        max_length=10,
        choices=LOCATION_CHOICES,
        default='gym'
    )

    min_session_duration = models.PositiveIntegerField(
        default=30
    )

    max_session_duration = models.PositiveIntegerField(
        default=60
    )

    min_days_per_week = models.PositiveSmallIntegerField(
        default=3
    )

    max_days_per_week = models.PositiveSmallIntegerField(
        default=3
    )

    total_time_seconds = models.PositiveIntegerField(default=0)

    estimated_calories = models.PositiveIntegerField(default=60)

    equipment_note = models.CharField(
        max_length=100,
        default='No equipment',
        blank=True
    )

    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='plans'
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['program', 'location'],
                condition=models.Q(program='new_to_fitness', is_active=True),
                name='uniq_active_new_to_fitness_plan_per_location',
            ),
        ]

    def __str__(self):
        return self.title

    @property
    def duration_minutes(self):
        return (
            self.total_time_seconds // 60
            if self.total_time_seconds
            else 0
        )


class WorkoutPlanDay(models.Model):
    plan = models.ForeignKey(WorkoutPlan, on_delete=models.CASCADE, related_name='plan_days')
    day_number = models.PositiveSmallIntegerField(default=1)
    day_name = models.CharField(max_length=50)                 # e.g. 'Day 1', 'Day 2'
    split_name = models.CharField(max_length=50)               # e.g. 'Push', 'Pull', 'Legs', 'Rest'
    title = models.CharField(max_length=150)                    # e.g. 'Day 1: Push'
    focus = models.CharField(max_length=255, blank=True)       # e.g. 'Chest, shoulders, triceps'
    is_rest_day = models.BooleanField(default=False)
    rest_note = models.TextField(blank=True, default='')       # Recovery instructions
    order = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ['day_number', 'order']
        unique_together = ('plan', 'day_number')

    def __str__(self):
        return f"{self.plan.title} - {self.day_name}: {self.split_name}"


class WorkoutPlanExercise(models.Model):
    plan = models.ForeignKey(WorkoutPlan, on_delete=models.CASCADE, related_name='exercises')
    plan_day = models.ForeignKey(WorkoutPlanDay, on_delete=models.SET_NULL, null=True, blank=True, related_name='exercises')
    workout = models.ForeignKey(Workout, on_delete=models.SET_NULL, null=True, blank=True, related_name='plan_exercises')
    order = models.PositiveIntegerField(default=1)
    title = models.CharField(max_length=200)
    subtitle = models.CharField(max_length=100, blank=True)
    target_muscles = models.JSONField(default=list, blank=True)
    description = models.TextField(blank=True)
    time_seconds = models.PositiveIntegerField(default=45)

    # Bespoke metadata fields
    day_number = models.PositiveSmallIntegerField(null=True, blank=True)
    day_name = models.CharField(max_length=50, blank=True, default='')
    muscle_group = models.CharField(max_length=150, blank=True, default='')
    difficulty_level = models.CharField(max_length=50, blank=True, default='')
    ulc = models.CharField(max_length=50, blank=True, default='')
    movement_pattern = models.CharField(max_length=50, blank=True, default='')
    modality = models.CharField(max_length=50, blank=True, default='')
    joint = models.CharField(max_length=50, blank=True, default='')

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"{self.plan.title} - {self.order}. {self.title}"


from django.utils import timezone


class WorkoutPlanLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='plan_logs')
    plan = models.ForeignKey(WorkoutPlan, on_delete=models.CASCADE, related_name='logs')
    calories_burned = models.PositiveIntegerField(default=0)
    logged_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-logged_at']

    def __str__(self):
        return f"{self.user.email} - {self.plan.title}"


class EducationalContent(models.Model):
    CONTENT_TYPES = [
        ('guide', 'Guide'),
        ('article', 'Article'),
        ('video', 'Video'),
        ('safety', 'Safety Tips'),
    ]

    title = models.CharField(max_length=200)
    content_type = models.CharField(max_length=20, choices=CONTENT_TYPES, default='guide')
    description = models.TextField(blank=True)
    content_url = models.URLField(blank=True)
    image = CloudinaryField('image', folder='content/', null=True, blank=True)
    equipment = models.ManyToManyField(Equipment, blank=True, related_name='contents')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class WorkoutSession(models.Model):
    STATUS_CHOICES = [
        ('in_progress', 'In Progress'),
        ('paused', 'Paused'),
        ('completed', 'Completed'),
        ('abandoned', 'Abandoned'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='workout_sessions')
    workout = models.ForeignKey(Workout, on_delete=models.SET_NULL, null=True, blank=True, related_name='sessions')
    plan = models.ForeignKey(WorkoutPlan, on_delete=models.SET_NULL, null=True, blank=True, related_name='sessions')
    title = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='in_progress')
    started_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)
    duration_seconds = models.PositiveIntegerField(default=0)
    calories_burned = models.PositiveIntegerField(default=0)
    current_exercise = models.ForeignKey(Workout, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    workout_day = models.CharField(max_length=50, blank=True, default='')
    day_number = models.PositiveSmallIntegerField(null=True, blank=True)
    workout_date = models.DateField(default=timezone.now)
    total_volume = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_sets = models.PositiveIntegerField(default=0)
    exercise_count = models.PositiveIntegerField(default=0)
    muscle_groups = models.JSONField(default=list, blank=True)
    note = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-started_at']

    def __str__(self):
        return f"{self.user.email} - {self.title or 'Session'} ({self.status})"

    @property
    def elapsed_seconds(self):
        if self.status == 'completed':
            if self.duration_seconds:
                return int(self.duration_seconds)
            if self.completed_at and self.started_at:
                return max(0, int((self.completed_at - self.started_at).total_seconds()))
        if self.status == 'paused':
            return int(self.duration_seconds or 0)
        if self.started_at:
            return max(0, int((timezone.now() - self.started_at).total_seconds()))
        return int(self.duration_seconds or 0)


class WorkoutSessionExercise(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
    ]

    session = models.ForeignKey(WorkoutSession, on_delete=models.CASCADE, related_name='session_exercises')
    exercise = models.ForeignKey(Workout, on_delete=models.CASCADE, related_name='session_entries')
    order = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    custom_title = models.CharField(max_length=200, blank=True)
    subtitle = models.CharField(max_length=100, blank=True)
    target_time_seconds = models.PositiveIntegerField(default=45)
    note = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['order']

    def __str__(self):
        title = self.custom_title or (self.exercise.title if self.exercise else 'Exercise')
        return f"{self.session} - {self.order}. {title} ({self.status})"

    @property
    def display_title(self):
        return self.custom_title or (self.exercise.title if self.exercise else '')

    @property
    def display_subtitle(self):
        if self.subtitle:
            return self.subtitle
        if self.exercise and self.exercise.target_muscles:
            return ' • '.join(self.exercise.target_muscles[:2])
        return ''


class WorkoutSessionSet(models.Model):
    session_exercise = models.ForeignKey(WorkoutSessionExercise, on_delete=models.CASCADE, related_name='sets')
    set_number = models.PositiveIntegerField(default=1)
    weight_kg = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    reps = models.PositiveIntegerField(null=True, blank=True)
    is_completed = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['set_number']

    def __str__(self):
        return f"Set {self.set_number}: {self.weight_kg}kg x {self.reps}"


class WorkoutSessionCardio(models.Model):
    session_exercise = models.ForeignKey(WorkoutSessionExercise, on_delete=models.CASCADE, related_name='cardio_logs')
    duration_seconds = models.PositiveIntegerField(default=0)
    distance_km = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    speed_kmh = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    incline_percent = models.DecimalField(max_digits=4, decimal_places=1, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.duration_seconds}s - {self.distance_km}km"
