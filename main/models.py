from django.db import models

# Create your models here.

# Users
class User(models.Model):
    username = models.CharField(max_length=25)
    password = models.CharField(max_length=255)
