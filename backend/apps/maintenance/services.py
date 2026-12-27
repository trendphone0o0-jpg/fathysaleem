from django.utils import timezone

from .models import MonthlyInspectionPlan


def sync_monthly_inspection_alerts():
    from apps.alerts.models import Alert

    today = timezone.localdate()
    plans = MonthlyInspectionPlan.objects.select_related('vehicle').all()
    due_plan_ids = set(
        plans.filter(
            is_active=True,
            next_due_date__lte=today,
        ).exclude(vehicle__status='retired').values_list('id', flat=True)
    )

    for plan in plans:
        matching_alerts = Alert.objects.filter(
            alert_type='monthly_inspection_due',
            related_model='monthly_inspection_plan',
            related_id=plan.pk,
            status__in=['active', 'acknowledged'],
        )
        if plan.pk in due_plan_ids:
            due_days = (today - plan.next_due_date).days
            if not matching_alerts.exists():
                Alert.objects.create(
                    alert_type='monthly_inspection_due',
                    priority='high' if due_days > 0 else 'medium',
                    vehicle=plan.vehicle,
                    title=f'الفحص الشهري مستحق - {plan.vehicle.plate_number}',
                    description=(
                        f'موعد الفحص الشهري للمركبة {plan.vehicle.plate_number} '
                        f'كان {plan.next_due_date}'
                    ),
                    expiry_date=plan.next_due_date,
                    days_remaining=-due_days,
                    related_id=plan.pk,
                    related_model='monthly_inspection_plan',
                )
        else:
            matching_alerts.update(status='resolved', updated_at=timezone.now())

    return len(due_plan_ids)
