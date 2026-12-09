from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.contrib.auth.hashers import identify_hasher, UNUSABLE_PASSWORD_PREFIX
from django.db import models
from cloudinary.models import CloudinaryField


def is_raw_password(password):
    if not password or not isinstance(password, str):
        return False
    if password.startswith(UNUSABLE_PASSWORD_PREFIX):
        return False
    try:
        identify_hasher(password)
        return False
    except (ValueError, TypeError):
        return True


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError('Email required')
        email = self.normalize_email(email)
        if not extra.get('username'):
            base_username = email.split('@')[0]
            candidate = base_username
            counter = 1
            while self.model.objects.filter(username=candidate).exists():
                candidate = f"{base_username}{counter}"
                counter += 1
            extra['username'] = candidate
        user = self.model(email=email, **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault('is_staff', True)
        extra.setdefault('is_superuser', True)
        extra.setdefault('is_active', True)
        extra.setdefault('is_verified', True)
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    GENDER_CHOICES = [('male', 'Male'), ('female', 'Female')]

    email = models.EmailField(unique=True)
    username = models.CharField(max_length=150, unique=True)
    gender = models.CharField(max_length=6, choices=GENDER_CHOICES, blank=True, default='male')
    date_of_birth = models.DateField(null=True, blank=True)

    is_active = models.BooleanField(default=False)
    is_staff = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    # model = models.CharField("AIzaSyB0P28U4Yynk4c3G14G-gbLh8tvbSExjaw")


    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    def save(self, *args, **kwargs):
        if self.email and not self.username:
            base_username = self.email.split('@')[0]
            candidate = base_username
            counter = 1
            UserClass = self.__class__
            while UserClass.objects.filter(username=candidate).exclude(pk=self.pk).exists():
                candidate = f"{base_username}{counter}"
                counter += 1
            self.username = candidate

        # Automatically hash raw passwords
        if is_raw_password(self.password):
            self.set_password(self.password)

        super().save(*args, **kwargs)

    def __str__(self):
        return self.email

    @property
    def is_premium(self):
        sub = getattr(self, 'subscription', None)
        return bool(sub and sub.is_valid)


class OTPCode(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='otps')
    code = models.CharField(max_length=6)
    purpose = models.CharField(max_length=20)  # 'verify' | 'reset'
    created_at = models.DateTimeField(auto_now_add=True)
    is_used = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']


class UserUnits(models.Model):
    WEIGHT = [('kg', 'kg'), ('lbs', 'lbs')]
    DISTANCE = [('km', 'km'), ('miles', 'miles')]
    MEASUREMENT = [('cm', 'cm'), ('in', 'in')]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='units')
    weight = models.CharField(max_length=5, choices=WEIGHT, default='kg')
    distance = models.CharField(max_length=5, choices=DISTANCE, default='km')
    body_measurements = models.CharField(max_length=5, choices=MEASUREMENT, default='cm')

    def __str__(self):
        return f"{self.user.email} units"


class UserWorkoutProfile(models.Model):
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

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='workout_profile'
    )

    goal = models.CharField(
        max_length=30,
        choices=GOAL_CHOICES,
        null=True,
        blank=True
    )

    level = models.CharField(
        max_length=20,
        choices=LEVEL_CHOICES,
        null=True,
        blank=True
    )

    location = models.CharField(
        max_length=10,
        choices=LOCATION_CHOICES,
        null=True,
        blank=True
    )

    workout_days = models.PositiveSmallIntegerField(
        null=True,
        blank=True
    )

    session_duration = models.PositiveSmallIntegerField(
        null=True,
        blank=True
    )

    def __str__(self):
        return f"{self.user.email} workout profile"


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    profile_image = CloudinaryField('profile_image', folder='profiles/', null=True, blank=True)
    name = models.CharField(max_length=200, blank=True)
    bio = models.TextField(blank=True)
    is_private = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.email} profile"
