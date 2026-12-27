from django.contrib import admin
from .models import Journey, Leg, TripCard, Advance, Expense

@admin.register(Journey)
class JourneyAdmin(admin.ModelAdmin):
    list_display = ['journey_number', 'driver', 'vehicle', 'branch', 'status', 'start_date', 'end_date']
    list_filter = ['status', 'branch', 'start_date']
    search_fields = ['journey_number', 'driver__username', 'vehicle__plate_number']
    readonly_fields = ['journey_number', 'created_at', 'updated_at']
    raw_id_fields = ['driver', 'vehicle', 'branch', 'created_by']

@admin.register(Leg)
class LegAdmin(admin.ModelAdmin):
    list_display = ['journey', 'sequence_number', 'from_location', 'to_location', 'trip_type', 'distance_km', 'salary']
    list_filter = ['trip_type', 'company', 'created_at']
    search_fields = ['journey__journey_number', 'from_location', 'to_location', 'company__name']
    raw_id_fields = ['journey', 'company', 'route']

@admin.register(TripCard)
class TripCardAdmin(admin.ModelAdmin):
    list_display = ['journey', 'is_printed', 'is_returned', 'printed_at', 'returned_at']
    list_filter = ['is_printed', 'is_returned', 'printed_at', 'returned_at']
    search_fields = ['journey__journey_number']
    raw_id_fields = ['journey', 'printed_by', 'returned_by']

@admin.register(Advance)
class AdvanceAdmin(admin.ModelAdmin):
    list_display = ['journey', 'driver', 'amount', 'is_deducted', 'given_at']
    list_filter = ['is_deducted', 'given_at']
    search_fields = ['journey__journey_number', 'driver__username', 'reason']
    raw_id_fields = ['journey', 'driver', 'given_by']

@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ['leg', 'amount', 'description', 'created_at']
    list_filter = ['created_at']
    search_fields = ['leg__journey__journey_number', 'description', 'receipt_number']
    raw_id_fields = ['leg', 'created_by']
