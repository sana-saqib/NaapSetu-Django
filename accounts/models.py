import bcrypt
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("must_change_password", False)
        extra_fields.setdefault("sign_in_tracking_started", True)
        extra_fields.setdefault("created_at", timezone.now())
        user = self.model(
            email=self.normalize_email(email),
            **extra_fields,
        )
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault("role", "admin")
        extra_fields.setdefault("is_active", True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser):
    class Role(models.TextChoices):
        CUSTOMER = "customer", "Customer"
        TAILOR = "tailor", "Tailor"
        ADMIN = "admin", "Admin"

    user_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)
    email = models.EmailField(max_length=150, unique=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    password = models.CharField(max_length=255, db_column="password_hash")
    role = models.CharField(max_length=8, choices=Role.choices)
    is_active = models.BooleanField()
    must_change_password = models.BooleanField()
    created_at = models.DateTimeField()
    last_login = models.DateTimeField(
        blank=True, null=True, db_column="last_signed_in_at"
    )
    sign_in_tracking_started = models.BooleanField()

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]

    class Meta:
        managed = False
        db_table = "users"

    @property
    def is_staff(self):
        return self.role == self.Role.ADMIN

    @property
    def is_superuser(self):
        return self.role == self.Role.ADMIN

    def has_perm(self, perm, obj=None):
        return self.is_active and self.is_superuser

    def has_module_perms(self, app_label):
        return self.is_active and self.is_superuser

    def check_password(self, raw_password):
        if self.password.startswith("$2y$"):
            if raw_password is None:
                return False
            php_hash = self.password.replace("$2y$", "$2b$", 1)
            return bcrypt.checkpw(
                raw_password.encode("utf-8")[:72],
                php_hash.encode("utf-8"),
            )
        return super().check_password(raw_password)
