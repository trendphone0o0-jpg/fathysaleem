from django.contrib import admin
from .models import (
    Branch, BranchBankAccount, BranchContact, BranchPhoneNumber,
    CustodyTransaction, CustodyAlert,
)


class BranchPhoneInline(admin.TabularInline):
    model = BranchPhoneNumber
    extra = 0


class BranchContactInline(admin.TabularInline):
    model = BranchContact
    extra = 0


class BranchBankAccountInline(admin.TabularInline):
    model = BranchBankAccount
    extra = 0

@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'phone', 'is_headquarters', 'total_custody', 'remaining_custody', 'usage_percentage_display', 'created_at']
    list_filter = ['is_headquarters', 'created_at']
    search_fields = ['name', 'code', 'address']
    inlines = [BranchPhoneInline, BranchContactInline, BranchBankAccountInline]
    readonly_fields = ['created_at', 'updated_at', 'remaining_custody', 'usage_percentage_display']
    fieldsets = (
        ('معلومات الفرع', {
            'fields': ('name', 'code', 'address', 'phone', 'is_headquarters')
        }),
        ('العهدة', {
            'fields': ('total_custody', 'remaining_custody', 'usage_percentage_display', 'custody_alert_threshold')
        }),
        ('تاريخ', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def remaining_custody(self, obj):
        """عرض الرصيد المتبقي"""
        remaining = obj.remaining_custody
        color = 'green' if remaining > 0 else 'red'
        return f'<span style="color: {color}; font-weight: bold;">{remaining:,.2f} ج.م</span>'
    remaining_custody.short_description = 'الرصيد المتبقي'
    remaining_custody.allow_tags = True
    
    def usage_percentage_display(self, obj):
        """عرض نسبة الاستخدام"""
        percentage = obj.usage_percentage
        color = 'green' if percentage < 50 else 'orange' if percentage < 80 else 'red'
        return f'<span style="color: {color}; font-weight: bold;">{percentage:.1f}%</span>'
    usage_percentage_display.short_description = 'نسبة الاستخدام'
    usage_percentage_display.allow_tags = True


@admin.register(CustodyTransaction)
class CustodyTransactionAdmin(admin.ModelAdmin):
    list_display = ['branch', 'journey_number', 'get_transaction_type', 'amount', 'created_at']
    list_filter = ['transaction_type', 'branch', 'created_at']
    search_fields = ['branch__name', 'journey_number', 'notes']
    readonly_fields = ['created_at', 'branch', 'journey_number']
    
    def get_transaction_type(self, obj):
        """عرض نوع العملية بألوان"""
        colors = {
            'deduct': '#ff4444',
            'refund': '#44aa44',
            'add': '#4444ff'
        }
        color = colors.get(obj.transaction_type, '#000000')
        return f'<span style="color: {color}; font-weight: bold;">{obj.get_transaction_type_display()}</span>'
    get_transaction_type.short_description = 'نوع العملية'
    get_transaction_type.allow_tags = True
    
    def has_add_permission(self, request):
        """منع إضافة عمليات يدوية (يتم إضافتها من النظام)"""
        return False


@admin.register(CustodyAlert)
class CustodyAlertAdmin(admin.ModelAdmin):
    list_display = ['branch', 'get_alert_type_color', 'percentage_used', 'remaining_custody', 'is_acknowledged', 'created_at']
    list_filter = ['alert_type', 'is_acknowledged', 'branch', 'created_at']
    search_fields = ['branch__name']
    readonly_fields = ['created_at', 'branch', 'percentage_used', 'remaining_custody']
    actions = ['acknowledge_alerts']
    
    def get_alert_type_color(self, obj):
        """عرض نوع التنبيه بألوان"""
        colors = {
            'low_balance': '#ff9800',
            'critical': '#ff5722',
            'zero': '#f44336'
        }
        color = colors.get(obj.alert_type, '#000000')
        status = '✓ مؤكد' if obj.is_acknowledged else '⚠️ جديد'
        return f'<span style="color: {color}; font-weight: bold;">{obj.get_alert_type_display()} ({status})</span>'
    get_alert_type_color.short_description = 'التنبيه'
    get_alert_type_color.allow_tags = True
    
    @admin.action(description='تأكيد التنبيهات المحددة')
    def acknowledge_alerts(self, request, queryset):
        from django.utils import timezone
        count = queryset.update(
            is_acknowledged=True,
            acknowledged_at=timezone.now(),
            acknowledged_by=request.user.username
        )
        self.message_user(request, f'تم تأكيد {count} تنبيه')
    
    def has_add_permission(self, request):
        """منع إضافة تنبيهات يدوية"""
        return False
    
    def has_delete_permission(self, request, obj=None):
        """منع حذف التنبيهات"""
        return False
