from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.vehicles.models import Vehicle

from .models import MonthlyInspectionPlan


@receiver(post_save, sender=Vehicle)
def create_monthly_inspection_plan(sender, instance, created, **kwargs):
    if created:
        MonthlyInspectionPlan.objects.get_or_create(vehicle=instance)
