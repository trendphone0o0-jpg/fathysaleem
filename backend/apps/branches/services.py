from decimal import Decimal
import uuid

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .models import CustodyTransaction


@transaction.atomic
def post_custody(*, branch, amount, journey_number, source_key, transaction_type,
                 notes='', actor=None, journey=None, driver=None, reversal_of=None,
                 subject=None, source='branch.custody'):
    """Create one immutable signed custody posting, or return the existing one."""
    signed_amount = Decimal(amount)
    if transaction_type == 'deduct':
        signed_amount = -abs(signed_amount)
    elif transaction_type in ('add', 'refund'):
        signed_amount = abs(signed_amount)
    else:
        raise ValueError(f'Unsupported custody transaction type: {transaction_type}')

    posting, created = CustodyTransaction.objects.get_or_create(
        source_key=source_key,
        defaults={
            'branch': branch,
            'amount': abs(signed_amount),
            'signed_amount': signed_amount,
            'journey_number': journey_number,
            'transaction_type': transaction_type,
            'notes': notes,
            'created_by': actor.username if actor else '',
            'journey': journey,
            'driver': driver,
            'reversal_of': reversal_of,
        },
    )
    if created:
        branch.check_custody_alert()
        if actor:
            from django.contrib.contenttypes.models import ContentType
            from apps.reports.models import EntityTimelineEvent

            timeline_subject = subject or branch
            event_types = {
                'add': 'custody.issued',
                'deduct': 'custody.expense_recorded',
                'refund': 'custody.refunded',
            }
            EntityTimelineEvent.objects.create(
                event_type=event_types.get(transaction_type, 'custody.recorded'),
                title=f'Custody transaction for journey {journey_number}',
                description=notes,
                content_type=ContentType.objects.get_for_model(timeline_subject),
                object_id=timeline_subject.pk,
                occurred_at=posting.created_at,
                actor=actor,
                metadata={
                    'event_id': f'custody-transaction-{posting.pk}',
                    'source': source,
                    'branch_id': branch.pk,
                    'journey_number': journey_number,
                    'transaction_id': posting.pk,
                    'transaction_type': transaction_type,
                    'amount': str(amount),
                },
            )
    return posting


@transaction.atomic
def issue_advance_custody(*, advance, actor=None):
    branch_id = advance.branch_id or (advance.journey.branch_id if advance.journey_id else None)
    if branch_id is None:
        raise ValidationError({'branch': 'حدد الفرع الذي صرف السلفة'})

    from .models import Branch

    branch = Branch.objects.select_for_update().get(pk=branch_id)
    amount = Decimal(advance.amount)
    remaining = Decimal(str(branch.remaining_custody))
    if amount > remaining:
        raise ValidationError({
            'amount': f'المبلغ يتجاوز عهدة الفرع المتاحة ({remaining:.2f} ج.م)',
        })

    return post_custody(
        branch=branch,
        amount=amount,
        journey_number=advance.journey.journey_number if advance.journey_id else f'ADV-{advance.pk}',
        source_key=f'branch:{branch.pk}:driver-advance:{advance.pk}',
        transaction_type='deduct',
        notes=advance.reason,
        actor=actor,
        journey=advance.journey,
        driver=advance.driver,
        subject=advance.journey or branch,
        source='branch.custody.driver_advance',
    )


@transaction.atomic
def adjust_leg_custody(*, leg, previous_amount=Decimal('0'), previous_branch=None,
                       target_amount=None, actor=None):
    from .models import Branch

    old_amount = Decimal(previous_amount or 0)
    new_amount = Decimal(
        leg.advance_amount if target_amount is None else target_amount
    )
    old_branch_id = getattr(previous_branch, 'pk', previous_branch) or leg.journey.branch_id
    new_branch_id = leg.branch_id or leg.journey.branch_id
    if old_amount == new_amount and old_branch_id == new_branch_id:
        return []

    postings = []
    if old_branch_id == new_branch_id:
        delta = new_amount - old_amount
        if delta == 0:
            return postings
        branch = Branch.objects.select_for_update().get(pk=new_branch_id)
        if delta > 0:
            remaining = Decimal(str(branch.remaining_custody))
            if delta > remaining:
                raise ValidationError({
                    'advance_amount': (
                        f'المبلغ يتجاوز عهدة الفرع المتاحة ({remaining:.2f} ج.م)'
                    ),
                })
            transaction_type = 'deduct'
        else:
            transaction_type = 'refund'
        movements = [(branch, abs(delta), transaction_type)]
    else:
        old_branch = Branch.objects.select_for_update().get(pk=old_branch_id)
        new_branch = Branch.objects.select_for_update().get(pk=new_branch_id)
        if new_amount > Decimal(str(new_branch.remaining_custody)):
            remaining = Decimal(str(new_branch.remaining_custody))
            raise ValidationError({
                'advance_amount': (
                    f'المبلغ يتجاوز عهدة الفرع المتاحة ({remaining:.2f} ج.م)'
                ),
            })
        movements = []
        if old_amount > 0:
            movements.append((old_branch, old_amount, 'refund'))
        if new_amount > 0:
            movements.append((new_branch, new_amount, 'deduct'))

    for branch, amount, transaction_type in movements:
        postings.append(post_custody(
            branch=branch,
            amount=amount,
            journey_number=leg.journey.journey_number,
            source_key=f'journey:{leg.journey_id}:leg:{leg.pk}:custody:{uuid.uuid4()}',
            transaction_type=transaction_type,
            notes=f'عهدة المشوار الفرعي رقم {leg.sequence_number}',
            actor=actor,
            journey=leg.journey,
            driver=leg.journey.driver,
            subject=leg.journey,
            source='journey.leg.custody',
        ))
    return postings


@transaction.atomic
def reverse_custody_posting(*, posting, source_key, actor=None, notes=''):
    if posting.reversals.exists():
        return posting.reversals.first()
    transaction_type = 'refund' if posting.signed_amount < 0 else 'deduct'
    return post_custody(
        branch=posting.branch,
        amount=abs(posting.signed_amount),
        journey_number=posting.journey_number,
        source_key=source_key,
        transaction_type=transaction_type,
        notes=notes or f'Reversal of custody posting {posting.pk}',
        actor=actor,
        journey=posting.journey,
        driver=posting.driver,
        reversal_of=posting,
        subject=posting.journey or posting.branch,
        source='custody.reversal',
    )