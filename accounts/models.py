
from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import RegexValidator
from django.contrib.auth.password_validation import validate_password

class UserManager(BaseUserManager):

    def create_user(self, mobile, password=None, **extra_fields):

        if not mobile:
            raise ValueError("Mobile is required")
        if not password:
            raise ValueError("Password must have value")
        
        user = self.model(
            mobile=mobile,
            **extra_fields
        )
        validate_password(password, user)

        user.set_password(password)
        
        user.full_clean()

        user.save(using=self._db)

        return user

    def create_superuser(self, mobile, password=None, **extra_fields):

        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True")

        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True")

        return self.create_user(
            mobile=mobile,
            password=password,
            **extra_fields
        )


class User(AbstractUser):

    username = None

    mobile = models.CharField(
        max_length=11,
        unique=True,
        validators=[
            RegexValidator(
                regex=r"^09\d{9}$",
                message="شماره تماس باید با 09 شروع شود و 11 رقم باشد."
            )
        ]
    )

    USERNAME_FIELD = "mobile"

    REQUIRED_FIELDS = []

    objects = UserManager()
