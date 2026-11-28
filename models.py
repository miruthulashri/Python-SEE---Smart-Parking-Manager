
from django.db import models


class ParkingSlot(models.Model):

    VEHICLE_TYPES = [
        ('CAR', 'Car'),
        ('BIKE', 'Bike'),
    ]

    slot_number = models.CharField(max_length=10, unique=True)

    vehicle_type = models.CharField(
        max_length=10,
        choices=VEHICLE_TYPES
    )

    is_occupied = models.BooleanField(default=False)

    def __str__(self):
        return self.slot_number


class ParkingRecord(models.Model):

    VEHICLE_TYPES = [
        ('CAR', 'Car'),
        ('BIKE', 'Bike'),
    ]

    vehicle_number = models.CharField(max_length=20)

    vehicle_type = models.CharField(
        max_length=10,
        choices=VEHICLE_TYPES
    )

    slot = models.ForeignKey(
        ParkingSlot,
        on_delete=models.PROTECT,
        related_name='parking_records'
    )

    entry_time = models.DateTimeField(auto_now_add=True)

    exit_time = models.DateTimeField(null=True, blank=True)

    charge = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=0
    )

    def __str__(self):
        return self.vehicle_number


from django.db import models


class LoginAttempt(models.Model):

    username = models.CharField(max_length=150, unique=True)

    failed_attempts = models.PositiveIntegerField(default=0)

    locked_until = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.username
