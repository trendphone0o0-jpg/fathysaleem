from decimal import Decimal
from rest_framework import status, generics, permissions, viewsets
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from django.contrib.auth import login, logout
from django.db.models import Q, Sum
from django.utils import timezone
from django.shortcuts import get_object_or_404
import calendar
from datetime import datetime
from .models import User, DriverProfile, DriverAccounting, PhoneNumber, WorkerProfile, EmployeeProfile, BranchManagerProfile, UserStatusHistory
from .serializers import UserSerializer, DriverProfileSerializer, LoginSerializer, CreateUserSerializer, DriverAccountingSerializer, DriverAccountingDetailSerializer, PhoneNumberSerializer
from .serializers import WorkerProfileSerializer, EmployeeProfileSerializer, BranchManagerProfileSerializer, UserStatusHistorySerializer
from apps.branches.models import Branch


class PhoneNumberViewSet(viewsets.ModelViewSet):
    """ViewSet for managing user phone numbers"""
    serializer_class = PhoneNumberSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user_id = self.request.query_params.get('user_id')
        if user_id:
            return PhoneNumber.objects.filter(user_id=user_id)
        # Users can only see their own phone numbers
        if self.request.user.is_staff:
            return PhoneNumber.objects.all()
        return PhoneNumber.objects.filter(user=self.request.user)
    
    @action(detail=False, methods=['post'])
    def add_phone(self, request):
        """Add a new phone number for a user"""
        user_id = request.data.get('user_id')
        phone_number = request.data.get('phone_number')
        phone_type = request.data.get('phone_type', 'personal')
        
        # Verify user has permission
        if not request.user.is_staff and user_id != request.user.id:
            return Response(
                {'error': 'ليس لديك صلاحية الوصول'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({'error': 'المستخدم غير موجود'}, status=status.HTTP_404_NOT_FOUND)
        
        phone_obj = PhoneNumber.objects.create(
            user=user,
            phone_number=phone_number,
            phone_type=phone_type
        )
        serializer = self.get_serializer(phone_obj)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['delete'])
    def delete_phone(self, request, pk=None):
        """Delete a phone number"""
        phone = self.get_object()
        
        # Verify user has permission
        if not request.user.is_staff and phone.user_id != request.user.id:
            return Response(
                {'error': 'ليس لديك صلاحية الوصول'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        phone.delete()
        return Response({'message': 'تم حذف رقم الهاتف بنجاح'})
    
    @action(detail=True, methods=['patch'])
    def set_primary(self, request, pk=None):
        """Set a phone number as primary"""
        phone = self.get_object()
        
        # Verify user has permission
        if not request.user.is_staff and phone.user_id != request.user.id:
            return Response(
                {'error': 'ليس لديك صلاحية الوصول'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        phone.is_primary = True
        phone.save()
        serializer = self.get_serializer(phone)
        return Response(serializer.data)


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = CreateUserSerializer
    permission_classes = [permissions.AllowAny]

@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def login_view(request):
    serializer = LoginSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.validated_data['user']
        login(request, user)
        token, created = Token.objects.get_or_create(user=user)
        
        user_data = UserSerializer(user).data
        if user.role == 'driver':
            try:
                driver_profile = DriverProfile.objects.get(user=user)
                user_data['driver_profile'] = DriverProfileSerializer(driver_profile).data
            except DriverProfile.DoesNotExist:
                user_data['driver_profile'] = None
        
        return Response({
            'user': user_data,
            'token': token.key
        })
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
def logout_view(request):
    try:
        request.user.auth_token.delete()
    except:
        pass
    logout(request)
    return Response({'message': 'تم تسجيل الخروج بنجاح'})

@api_view(['GET'])
def profile_view(request):
    user_data = UserSerializer(request.user).data
    if request.user.role == 'driver':
        try:
            driver_profile = DriverProfile.objects.get(user=request.user)
            user_data['driver_profile'] = DriverProfileSerializer(driver_profile).data
        except DriverProfile.DoesNotExist:
            user_data['driver_profile'] = None
    return Response(user_data)

class UserListView(generics.ListCreateAPIView):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

@api_view(['PATCH'])
@permission_classes([permissions.IsAuthenticated])
def update_user_role(request, user_id):
    if request.user.role != 'manager':
        return Response({'detail': 'تغيير صلاحيات الموظفين متاح للمدير فقط'}, status=status.HTTP_403_FORBIDDEN)

    user = get_object_or_404(User, pk=user_id)
    role = request.data.get('role')
    if role not in ('manager', 'staff', 'driver'):
        return Response({'role': ['الدور غير صحيح']}, status=status.HTTP_400_BAD_REQUEST)

    user.role = role
    user.is_staff = role in ('manager', 'staff')
    user.save(update_fields=['role', 'is_staff'])
    return Response(UserSerializer(user).data)


class DriverProfileListView(generics.ListCreateAPIView):
    queryset = DriverProfile.objects.select_related('user').all().order_by('id')
    serializer_class = DriverProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

class DriverProfileDetailView(generics.RetrieveUpdateAPIView):
    queryset = DriverProfile.objects.select_related('user').all()
    serializer_class = DriverProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

@api_view(['PATCH'])
@permission_classes([permissions.IsAuthenticated])
def update_driver_status(request, driver_id):
    try:
        driver_profile = DriverProfile.objects.get(id=driver_id)
        new_status = request.data.get('status')
        
        if new_status not in ['available', 'on_journey', 'leave', 'sick_leave']:
            return Response({'error': 'الحالة غير صحيحة'}, status=status.HTTP_400_BAD_REQUEST)
        
        driver_profile.status = new_status
        driver_profile.save()
        
        return Response({'message': 'تم تحديث حالة السائق بنجاح'})
    except DriverProfile.DoesNotExist:
        return Response({'error': 'السائق غير موجود'}, status=status.HTTP_404_NOT_FOUND)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def driver_accounting_list(request):
    """List all drivers with their current month accounting"""
    if not request.user.is_staff:
        return Response({'error': 'ليس لديك صلاحية الوصول'}, status=status.HTTP_403_FORBIDDEN)
    
    # Get current month and year
    now = timezone.localtime(timezone.now())
    month = request.query_params.get('month', f"{now.year}-{now.month:02d}")
    
    # Parse month param (format: 2026-05)
    try:
        year, month_num = map(int, month.split('-'))
    except:
        year = now.year
        month_num = now.month
    
    # Get or create accounting records for all drivers
    drivers = User.objects.filter(role='driver')
    data = []
    
    for driver in drivers:
        accounting, created = DriverAccounting.objects.get_or_create(
            driver=driver,
            year=year,
            month=month_num
        )
        
        # Recalculate from journeys
        accounting = update_driver_accounting(driver, year, month_num)
        serializer = DriverAccountingSerializer(accounting)
        data.append(serializer.data)
    
    return Response(data)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def driver_accounting_detail(request, driver_id):
    """Get detailed accounting for a specific driver"""
    if not request.user.is_staff:
        return Response({'error': 'ليس لديك صلاحية الوصول'}, status=status.HTTP_403_FORBIDDEN)
    
    try:
        driver = User.objects.get(id=driver_id, role='driver')
    except User.DoesNotExist:
        return Response({'error': 'السائق غير موجود'}, status=status.HTTP_404_NOT_FOUND)
    
    now = timezone.localtime(timezone.now())
    month = request.query_params.get('month', f"{now.year}-{now.month:02d}")
    
    try:
        year, month_num = map(int, month.split('-'))
    except:
        year = now.year
        month_num = now.month
    
    accounting, created = DriverAccounting.objects.get_or_create(
        driver=driver,
        year=year,
        month=month_num
    )
    
    # Recalculate from journeys
    accounting = update_driver_accounting(driver, year, month_num)
    serializer = DriverAccountingDetailSerializer(accounting)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def driver_accounting_history(request, driver_id):
    """Return all monthly accounting records for one driver, optionally filtered by payment state."""
    if not request.user.is_staff:
        return Response({'error': 'ليس لديك صلاحية الوصول'}, status=status.HTTP_403_FORBIDDEN)

    try:
        driver = User.objects.get(id=driver_id, role='driver')
    except User.DoesNotExist:
        return Response({'error': 'السائق غير موجود'}, status=status.HTTP_404_NOT_FOUND)

    status_filter = request.query_params.get('status', '').strip().lower()
    queryset = DriverAccounting.objects.filter(driver=driver).order_by('-year', '-month')

    if status_filter == 'paid':
        queryset = queryset.filter(is_paid=True)
    elif status_filter == 'pending':
        queryset = queryset.filter(is_paid=False)

    serializer = DriverAccountingSerializer(queryset, many=True)
    return Response(serializer.data)


@api_view(['PATCH'])
@permission_classes([permissions.IsAuthenticated])
def mark_accounting_paid(request, accounting_id):
    """Mark accounting as paid"""
    if not request.user.is_staff:
        return Response({'error': 'ليس لديك صلاحية الوصول'}, status=status.HTTP_403_FORBIDDEN)
    
    try:
        accounting = DriverAccounting.objects.get(id=accounting_id)
        accounting = update_driver_accounting(accounting.driver, accounting.year, accounting.month)
        accounting.is_paid = True
        accounting.paid_at = timezone.now()
        accounting.paid_by = request.user
        accounting.payment_notes = request.data.get('payment_notes', '')
        accounting.save()

        accounting.carry_balance = accounting.signed_carry_balance
        accounting.save(update_fields=['carry_balance'])

        total_income = (
            accounting.total_salary
            + accounting.total_night_allowance
            + accounting.total_nollon
            + accounting.custody_refund
        )
        total_deductions = accounting.total_due
        if total_income >= total_deductions:
            from apps.journeys.models import Advance

            Advance.objects.filter(
                driver=accounting.driver,
                is_deducted=False,
                request_status='approved',
            ).filter(
                Q(given_at__year__lt=accounting.year)
                | Q(
                    given_at__year=accounting.year,
                    given_at__month__lte=accounting.month,
                )
            ).exclude(reason='عهدة بدء الرحلة').update(is_deducted=True)

            from apps.traffic.models import DriverLedgerEntry
            import calendar
            month_end = datetime(
                accounting.year,
                accounting.month,
                calendar.monthrange(accounting.year, accounting.month)[1],
            ).date()
            DriverLedgerEntry.objects.filter(
                driver__user=accounting.driver,
                status='open',
                violation__violation_date__lte=month_end,
            ).update(
                status='settled',
                settled_at=timezone.now(),
                notes='تمت التسوية ضمن حساب السائق الشهري',
            )
        
        serializer = DriverAccountingSerializer(accounting)
        return Response(serializer.data)
    except DriverAccounting.DoesNotExist:
        return Response({'error': 'السجل غير موجود'}, status=status.HTTP_404_NOT_FOUND)


@api_view(['PATCH'])
@permission_classes([permissions.IsAuthenticated])
def update_accounting_deductions(request, accounting_id):
    """Update additional deductions for accounting"""
    if not request.user.is_staff:
        return Response({'error': 'ليس لديك صلاحية الوصول'}, status=status.HTTP_403_FORBIDDEN)
    
    try:
        from decimal import Decimal
        accounting = DriverAccounting.objects.get(id=accounting_id)
        target_month = request.data.get('target_month')
        if target_month:
            try:
                target_year, target_month_num = map(int, str(target_month).split('-'))
            except (TypeError, ValueError):
                return Response({'error': 'الشهر المستهدف غير صحيح'}, status=status.HTTP_400_BAD_REQUEST)
            target_accounting = update_driver_accounting(
                accounting.driver,
                target_year,
                target_month_num,
            )
            if target_accounting.is_paid:
                return Response({
                    'error': 'لا يجوز إضافة خصم أو تصحيح على شهر تم اعتماد الدفع له',
                }, status=status.HTTP_400_BAD_REQUEST)
            accounting = target_accounting
        old_values = {
            'additional_deductions': str(accounting.additional_deductions),
            'deduction_reason': accounting.deduction_reason,
            'total_advances_given': str(accounting.total_advances_given),
            'correction_delta': str(accounting.correction_delta),
            'correction_reason': accounting.correction_reason,
        }
        
        # Update fields with proper type conversion
        if 'additional_deductions' in request.data:
            val = request.data.get('additional_deductions')
            accounting.additional_deductions = Decimal(str(val)) if val else Decimal('0')
        if 'deduction_reason' in request.data:
            accounting.deduction_reason = request.data.get('deduction_reason', '')
        if 'total_advances_given' in request.data:
            val = request.data.get('total_advances_given')
            accounting.total_advances_given = Decimal(str(val)) if val else Decimal('0')
        if 'correction_delta' in request.data:
            val = request.data.get('correction_delta')
            accounting.correction_delta = Decimal(str(val)) if val else Decimal('0')
        if 'correction_reason' in request.data:
            accounting.correction_reason = request.data.get('correction_reason', '')
        deduction_type = request.data.get('deduction_type')
        deduction_amount = Decimal(str(request.data.get('deduction_amount') or '0'))
        if deduction_amount > 0:
            existing_deduction = AuditLog.objects.filter(
                entity_type='driver_accounting_correction',
                entity_id=accounting.id,
                new_values__deduction_type=deduction_type,
                new_values__deduction_amount=str(deduction_amount),
            ).exists()
            if existing_deduction:
                return Response({
                    'error': 'لا يجوز استخدام نفس الخصم مرة أخرى لنفس السائق والشهر',
                }, status=status.HTTP_400_BAD_REQUEST)
        deduction_type = request.data.get('deduction_type')
        deduction_amount = Decimal(str(request.data.get('deduction_amount') or '0'))
        if deduction_type and deduction_amount > 0:
            duplicate_key = (
                deduction_type,
                accounting.driver_id,
                accounting.year,
                accounting.month,
                str(deduction_amount),
                request.data.get('deduction_reason', ''),
            )
            existing_correction = accounting.correction_reason and (
                accounting.correction_reason == request.data.get('deduction_reason', '')
                and accounting.additional_deductions == deduction_amount
            )
            if existing_correction:
                return Response({
                    'error': 'لا يجوز استخدام نفس الخصم مرة أخرى لنفس السائق والشهر',
                }, status=status.HTTP_400_BAD_REQUEST)
        
        # Calculate final salary
        accounting.calculate_final_salary()
        accounting.save()

        from apps.reports.models import AuditLog
        duplicate_audit = AuditLog.objects.filter(
            entity_type='driver_accounting_correction',
            entity_id=accounting.id,
            new_values__deduction_type=request.data.get('deduction_type'),
            new_values__deduction_amount=str(request.data.get('deduction_amount') or '0'),
        ).exists()
        if duplicate_audit:
            return Response({
                'error': 'لا يجوز استخدام نفس الخصم مرة أخرى لنفس السائق والشهر',
            }, status=status.HTTP_400_BAD_REQUEST)
        AuditLog.objects.create(
            user=request.user,
            action='update',
            entity_type='driver_accounting_correction',
            entity_id=accounting.id,
            old_values=old_values,
            new_values={
                'additional_deductions': str(accounting.additional_deductions),
                'deduction_reason': accounting.deduction_reason,
                'total_advances_given': str(accounting.total_advances_given),
                'correction_delta': str(accounting.correction_delta),
                'correction_reason': accounting.correction_reason,
                'target_month': f'{accounting.year}-{accounting.month:02d}',
                'deduction_type': request.data.get('deduction_type', ''),
                'deduction_amount': str(request.data.get('deduction_amount') or '0'),
            },
            ip_address=request.META.get('REMOTE_ADDR'),
            device=request.META.get('HTTP_USER_AGENT', ''),
        )
        
        serializer = DriverAccountingSerializer(accounting)
        return Response(serializer.data)
    except DriverAccounting.DoesNotExist:
        return Response({'error': 'السجل غير موجود'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


def update_driver_accounting(driver, year, month):
    """
    Helper function to recalculate driver accounting from journeys
    
    المحاسبة الشهرية بناءً على تاريخ بدء الجولات الفرعية (Legs)
    حتى لو كانت الجولة الفرعية متممة في شهر آخر
    """
    from apps.journeys.models import Journey, Advance, FuelTransaction, Leg
    from apps.settings.models import SystemSettings
    from datetime import datetime, timedelta
    from django.db.models import Q
    from django.utils import timezone as django_timezone
    
    accounting, _ = DriverAccounting.objects.get_or_create(
        driver=driver,
        year=year,
        month=month
    )

    # Get all legs for this driver and then filter by the local month/year of start_date.
    all_legs = list(Leg.objects.filter(
        journey__driver=driver,
        journey__status__in=['completed', 'on_way']
    ).select_related('journey'))

    def get_leg_month(leg):
        if leg.start_date:
            return django_timezone.localtime(leg.start_date).year, django_timezone.localtime(leg.start_date).month
        if leg.leg_date:
            return leg.leg_date.year, leg.leg_date.month
        if leg.journey.start_date:
            return django_timezone.localtime(leg.journey.start_date).year, django_timezone.localtime(leg.journey.start_date).month
        return None

    legs = [leg for leg in all_legs if get_leg_month(leg) == (year, month)]

    previous_accounting = DriverAccounting.objects.filter(
        driver=driver,
    ).filter(
        Q(year__lt=year) | Q(year=year, month__lt=month)
    ).order_by('-year', '-month').first()

    opening_carry_balance = Decimal('0')
    if previous_accounting:
        opening_carry_balance = previous_accounting.carry_balance

    custody_by_month = {}
    for leg in all_legs:
        leg_month = get_leg_month(leg)
        if leg_month is None or leg_month >= (year, month):
            continue
        totals = custody_by_month.setdefault(leg_month, [Decimal('0'), Decimal('0')])
        totals[0] += leg.advance_amount
        totals[1] += leg.expenses
    prior_custody_fuel = FuelTransaction.objects.filter(
        journey__driver=driver,
        funding_source='driver_custody',
        payment_date__lt=datetime(year, month, 1).date(),
    ).values('payment_date__year', 'payment_date__month').annotate(
        total=Sum('amount_paid_at_purchase'),
    )
    for item in prior_custody_fuel:
        key = (item['payment_date__year'], item['payment_date__month'])
        totals = custody_by_month.setdefault(key, [Decimal('0'), Decimal('0')])
        totals[1] += item['total'] or Decimal('0')

    if previous_accounting:
        previous_fuel_custody = FuelTransaction.objects.filter(
            journey__driver=driver,
            funding_source='driver_custody',
            payment_date__year=previous_accounting.year,
            payment_date__month=previous_accounting.month,
        ).aggregate(total=Sum('amount_paid_at_purchase'))['total'] or Decimal('0')
        opening_custody = max(
            Decimal('0'),
            previous_accounting.total_available_custody
            - previous_accounting.total_expenses
            - previous_fuel_custody,
        )
        cursor_year, cursor_month = previous_accounting.year, previous_accounting.month
        if cursor_month == 12:
            cursor_year, cursor_month = cursor_year + 1, 1
        else:
            cursor_month += 1
    elif custody_by_month:
        opening_custody = Decimal('0')
        cursor_year, cursor_month = min(custody_by_month)
    else:
        opening_custody = Decimal('0')
        cursor_year, cursor_month = year, month

    while (cursor_year, cursor_month) < (year, month):
        monthly_custody, monthly_expenses = custody_by_month.get(
            (cursor_year, cursor_month),
            (Decimal('0'), Decimal('0')),
        )
        opening_custody = max(
            Decimal('0'),
            opening_custody + monthly_custody - monthly_expenses,
        )
        if cursor_month == 12:
            cursor_year, cursor_month = cursor_year + 1, 1
        else:
            cursor_month += 1

    accounting.opening_custody_balance = opening_custody
    accounting.opening_carry_balance = opening_carry_balance

    # Get journeys that have legs in this month
    journey_ids = set(leg.journey_id for leg in legs)
    journeys = list(
        Journey.objects.filter(id__in=journey_ids).prefetch_related('legs', 'advances', 'fuel_transactions')
    )

    # Calculate totals from legs in this month only
    total_journeys = len(journey_ids)
    total_distance = sum(leg.distance_km for leg in legs)
    total_salary = sum(leg.salary for leg in legs)
    total_expenses = sum(leg.expenses for leg in legs)
    journeys_with_fuel_transactions = set(
        FuelTransaction.objects.filter(journey__driver=driver)
        .values_list('journey_id', flat=True)
        .distinct()
    )
    total_fuel_cost = (
        FuelTransaction.objects.filter(
            journey__driver=driver,
            payment_date__year=year,
            payment_date__month=month,
        ).aggregate(total=Sum('total'))['total'] or Decimal('0')
    ) + sum(
        leg.fuel_cost for leg in legs
        if leg.journey_id not in journeys_with_fuel_transactions
    )
    total_fuel_paid_from_custody = FuelTransaction.objects.filter(
        journey__driver=driver,
        funding_source='driver_custody',
        payment_date__year=year,
        payment_date__month=month,
    ).aggregate(total=Sum('amount_paid_at_purchase'))['total'] or Decimal('0')

    # Custody is recorded per leg, including sub-journeys.
    total_advance = sum(leg.advance_amount for leg in legs)
    total_nollon = sum(leg.nollon for leg in legs)
    custody_refund = Decimal('0')
    if total_fuel_cost == 0 or total_fuel_paid_from_custody > 0:
        custody_refund = max(
            Decimal('0'),
            total_expenses + total_fuel_paid_from_custody - opening_custody - sum(
                leg.advance_amount for leg in legs
            ),
        )

    total_night_allowance = 0
    night_rate = SystemSettings.get_settings().night_allowance_rate
    for journey in journeys:
        if not journey.start_date or not journey.end_date:
            continue
        start = django_timezone.localtime(journey.start_date).date()
        end = django_timezone.localtime(journey.end_date).date()
        total_night_allowance += sum(
            1 for night_date in (start + timedelta(days=offset) for offset in range((end - start).days))
            if night_date.year == year and night_date.month == month
        ) * night_rate

    # Carry unpaid separate advances forward until a salary payment clears them.
    # Exclude auto-created custody entries that were previously stored as advances.
    advances = Advance.objects.filter(
        driver=driver,
        is_deducted=False,
        request_status='approved',
    ).exclude(reason='عهدة بدء الرحلة')
    advances = advances.filter(
        Q(given_at__year__lt=year)
        | Q(given_at__year=year, given_at__month__lte=month)
    )
    total_advances_given = advances.aggregate(Sum('amount'))['amount__sum'] or 0

    # Update accounting totals
    accounting.total_journeys = total_journeys
    accounting.total_distance = int(total_distance)
    accounting.total_salary = total_salary
    accounting.total_night_allowance = total_night_allowance
    accounting.total_nollon = total_nollon
    accounting.custody_refund = custody_refund
    accounting.total_expenses = total_expenses
    accounting.total_fuel_cost = total_fuel_cost
    accounting.total_fuel_paid_from_custody = total_fuel_paid_from_custody
    accounting.total_advance = total_advance
    accounting.total_advances_given = total_advances_given

    # Calculate final salary using the same business rule as the accounting model
    accounting.calculate_final_salary()
    accounting.save()
    return accounting


class DriverListView(generics.ListAPIView):
    """List all drivers - for filters and selections"""
    queryset = User.objects.filter(role='driver')
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]


class WorkerProfileListView(generics.ListCreateAPIView):
    queryset = WorkerProfile.objects.select_related('user').all()
    serializer_class = WorkerProfileSerializer
    permission_classes = [permissions.IsAuthenticated]


class WorkerProfileDetailView(generics.RetrieveUpdateAPIView):
    queryset = WorkerProfile.objects.select_related('user').all()
    serializer_class = WorkerProfileSerializer
    permission_classes = [permissions.IsAuthenticated]


class EmployeeProfileListView(generics.ListCreateAPIView):
    queryset = EmployeeProfile.objects.select_related('user').all()
    serializer_class = EmployeeProfileSerializer
    permission_classes = [permissions.IsAuthenticated]


class EmployeeProfileDetailView(generics.RetrieveUpdateAPIView):
    queryset = EmployeeProfile.objects.select_related('user').all()
    serializer_class = EmployeeProfileSerializer
    permission_classes = [permissions.IsAuthenticated]


class BranchManagerProfileListView(generics.ListCreateAPIView):
    queryset = BranchManagerProfile.objects.select_related('user', 'managed_branch').all()
    serializer_class = BranchManagerProfileSerializer
    permission_classes = [permissions.IsAuthenticated]


class BranchManagerProfileDetailView(generics.RetrieveUpdateAPIView):
    queryset = BranchManagerProfile.objects.select_related('user', 'managed_branch').all()
    serializer_class = BranchManagerProfileSerializer
    permission_classes = [permissions.IsAuthenticated]


class UserStatusHistoryListView(generics.ListAPIView):
    queryset = UserStatusHistory.objects.select_related('user', 'changed_by').all()
    serializer_class = UserStatusHistorySerializer
    permission_classes = [permissions.IsAuthenticated]
