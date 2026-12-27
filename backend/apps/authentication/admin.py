from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, DriverProfile, DriverAccounting
from .models import WorkerProfile, EmployeeProfile, BranchManagerProfile, UserStatusHistory

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['username', 'email', 'first_name', 'last_name', 'role', 'is_active', 'created_at']
    list_filter = ['role', 'is_active', 'created_at']
    search_fields = ['username', 'email', 'first_name', 'last_name']
    
    fieldsets = BaseUserAdmin.fieldsets + (
        ('معلومات إضافية', {'fields': ('role', 'phone', 'national_id')}),
    )
    
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('معلومات إضافية', {'fields': ('role', 'phone', 'national_id')}),
    )

@admin.register(DriverProfile)
class DriverProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'license_number', 'status', 'hire_date', 'base_salary']
    list_filter = ['status', 'hire_date']
    search_fields = ['user__username', 'license_number']


@admin.register(DriverAccounting)
class DriverAccountingAdmin(admin.ModelAdmin):
    list_display = ['driver', 'year', 'month', 'total_salary', 'total_expenses', 'final_salary', 'is_paid']
    list_filter = ['year', 'month', 'is_paid', 'created_at']
    search_fields = ['driver__username']
    readonly_fields = ['total_journeys', 'total_distance', 'total_salary', 'total_night_allowance',
                      'total_expenses', 'total_fuel_cost', 'total_advance', 'final_salary', 'created_at', 'updated_at']
    
    fieldsets = (
        ('السائق والفترة', {
            'fields': ('driver', 'year', 'month')
        }),
        ('الإجماليات المحسوبة', {
            'fields': ('total_journeys', 'total_distance', 'total_salary', 'total_night_allowance',
                      'total_expenses', 'total_fuel_cost', 'total_advance'),
            'classes': ('collapse',)
        }),
        ('الخصومات والسلف', {
            'fields': ('additional_deductions', 'deduction_reason', 'total_advances_given')
        }),
        ('النتيجة النهائية', {
            'fields': ('final_salary',)
        }),
        ('الدفع', {
            'fields': ('is_paid', 'paid_at', 'paid_by', 'payment_notes')
        }),
        ('التواريخ', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

@admin.register(WorkerProfile)
class WorkerProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'hire_date', 'is_active']
    search_fields = ['user__username']

@admin.register(EmployeeProfile)
class EmployeeProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'position', 'hire_date']
    search_fields = ['user__username', 'position']

@admin.register(BranchManagerProfile)
class BranchManagerProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'managed_branch']
    search_fields = ['user__username', 'managed_branch__name']

@admin.register(UserStatusHistory)
class UserStatusHistoryAdmin(admin.ModelAdmin):
    list_display = ['user', 'previous_status', 'new_status', 'changed_by', 'created_at']
    search_fields = ['user__username', 'changed_by__username']
    readonly_fields = ['created_at']
