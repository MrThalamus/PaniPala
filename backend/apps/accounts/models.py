from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone

from apps.core.phone import is_banglalink, normalize_phone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def get_by_natural_key(self, phone):
        """Login lookups accept any phone format (01..., +880..., 880...)."""
        try:
            phone = normalize_phone(phone)
        except Exception:
            pass  # unknown format: fall through to an exact lookup (DoesNotExist)
        return super().get_by_natural_key(phone)

    def create_user(self, phone, role, name="", password=None, **extra):
        user = self.model(phone=normalize_phone(phone), role=role, name=name, **extra)
        # Farmers and owners log in only with OTP: their password is unusable.
        if password and role == User.Role.ADMIN:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **extra):
        extra.setdefault("name", "Admin")
        extra["is_superuser"] = True
        name = extra.pop("name")
        return self.create_user(phone, role=User.Role.ADMIN, name=name, password=password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        FARMER = "farmer", "Farmer"
        OWNER = "owner", "Owner"
        ADMIN = "admin", "Admin"

    class Language(models.TextChoices):
        BN = "bn", "বাংলা"
        EN = "en", "English"

    phone = models.CharField(max_length=13, unique=True)
    role = models.CharField(max_length=10, choices=Role.choices)
    name = models.CharField(max_length=80, blank=True)
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.BN)
    is_banglalink = models.BooleanField(default=False, editable=False)
    otp_verified_at = models.DateTimeField(null=True, blank=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        ordering = ["id"]

    def save(self, *args, **kwargs):
        self.phone = normalize_phone(self.phone)
        self.is_banglalink = is_banglalink(self.phone)
        self.is_staff = self.role == self.Role.ADMIN  # is_staff only for admins
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name or '-'} ({self.phone}, {self.role})"


class OtpRequest(models.Model):
    MAX_ATTEMPTS = 5
    TTL_SECONDS = 300

    phone = models.CharField(max_length=13, db_index=True)
    reference_no = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    verified_at = models.DateTimeField(null=True, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    applink_subscription_status = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"OTP {self.phone} {self.reference_no}"
