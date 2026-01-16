from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _

class UserTypes(models.TextChoices):
    rider = "Rider"
    customer = "Customer"
    chef = "Chef"
    admin = "Admin"

class User(AbstractUser):
    username = None
    email = models.EmailField(_('email address'), unique=True)
    user_type = models.CharField(
        max_length=255, default=UserTypes.customer, choices=UserTypes.choices
    )

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    def __str__(self):
        return self.email
