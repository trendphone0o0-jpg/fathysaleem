from decimal import Decimal

from django.db.models import Sum

from .models import FuelStationPayment, FuelStationPaymentAllocation, FuelTransaction


def _unallocated_payment_amount(payment):
    allocated = payment.allocations.aggregate(total=Sum('amount'))['total'] or Decimal('0')
    return max(Decimal('0'), payment.amount - allocated)


def _allocate(amount, payment, fuel_transaction):
    if amount > 0:
        FuelStationPaymentAllocation.objects.create(
            payment=payment,
            fuel_transaction=fuel_transaction,
            amount=amount,
        )


def allocate_payment_fifo(payment):
    remaining = payment.amount
    transactions = FuelTransaction.objects.select_for_update().filter(
        station=payment.station,
    ).order_by('payment_date', 'created_at', 'pk')

    for fuel_transaction in transactions:
        amount = min(remaining, fuel_transaction.amount_due)
        if amount <= 0:
            continue
        _allocate(amount, payment, fuel_transaction)
        remaining -= amount
        if remaining == 0:
            break


def apply_station_credit_to_transaction(fuel_transaction):
    remaining = fuel_transaction.amount_due
    if remaining <= 0 or fuel_transaction.station_id is None:
        return

    payments = FuelStationPayment.objects.select_for_update().filter(
        station_id=fuel_transaction.station_id,
    ).order_by('payment_date', 'created_at', 'pk')
    for payment in payments:
        available = _unallocated_payment_amount(payment)
        amount = min(remaining, available)
        if amount <= 0:
            continue
        _allocate(amount, payment, fuel_transaction)
        remaining -= amount
        if remaining == 0:
            break
