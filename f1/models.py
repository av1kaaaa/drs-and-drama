from django.db import models

# Create your models here.
class Driver(models.Model):
    driver_id = models.IntegerField(unique=True)
    name = models.CharField(max_length=100)
    nationality = models.CharField(max_length=50)
    date_of_birth = models.DateField(null=True, blank=True)
    number = models.IntegerField(null=True, blank=True)
    code = models.CharField(max_length=10, blank=True)

    def __str__(self):
        return self.name