from decimal import Decimal

from rest_framework import serializers
from .models import (
    SparePartCategory, Warehouse, Supplier, SupplierContact, SupplierPhone,
    SupplierBankAccount, SparePart,
    WarehouseStock, PurchaseInvoice, PurchaseInvoiceItem,
    MaintenanceSparePartUsage, StockAlert, StockMovement
    ,     MaterialRequest, MaterialRequestItem, PurchaseOrder, PurchaseOrderItem, PurchaseBackorder, GoodsReceipt, GoodsReceiptItem, SupplierInstallment, SupplierPayment
    , RemovedPart
    , SparePartUnit, SparePartRepairOrder, StockTransfer, StockTransferItem,
    Stocktake, StocktakeItem
)
from django.db import transaction
from django.db.models import F, Sum
from apps.branches.models import Branch
from .services import create_part_units, sync_purchase_backorder, unit_status_for_warehouse


class SparePartCategorySerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(source='branch.name', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    parent_name = serializers.CharField(source='parent.name', read_only=True, allow_null=True)
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = SparePartCategory
        fields = [
            'id', 'code', 'name', 'parent', 'parent_name', 'full_name', 'branch',
            'branch_name', 'warehouse', 'warehouse_name', 'description', 'is_active',
            'created_at', 'updated_at',
        ]

    def get_full_name(self, obj):
        return obj.get_full_name()

    def validate(self, attrs):
        parent = attrs.get('parent', getattr(self.instance, 'parent', None))
        if parent and self.instance:
            category = parent
            seen_ids = set()
            while category and category.pk not in seen_ids:
                if category.pk == self.instance.pk:
                    raise serializers.ValidationError({
                        'parent': 'لا يمكن جعل التصنيف تابعاً لنفسه أو لأحد تصنيفاته الفرعية',
                    })
                seen_ids.add(category.pk)
                category = category.parent

        if not attrs.get('code') and attrs.get('name'):
            branch = attrs.get('branch') or (self.instance.branch if self.instance else None)
            generated = SparePartCategory(code='', name=attrs['name'], branch=branch, warehouse=attrs.get('warehouse')).generate_code()
            attrs['code'] = generated
        return attrs


class WarehouseSerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(source='branch.name', read_only=True)
    responsible_person_name = serializers.CharField(
        source='responsible_person.get_full_name', read_only=True, allow_null=True,
    )
    categories = serializers.PrimaryKeyRelatedField(
        many=True, queryset=SparePartCategory.objects.all(), required=False,
    )
    category_names = serializers.SerializerMethodField()
    
    class Meta:
        model = Warehouse
        fields = [
            'id', 'code', 'name', 'branch', 'branch_name', 'warehouse_type',
            'location', 'responsible_person', 'responsible_person_name',
            'categories', 'category_names', 'capacity', 'is_active', 'created_at',
        ]

    def get_category_names(self, obj):
        return [category.get_full_name() for category in obj.categories.all()]


class SupplierContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupplierContact
        fields = ['id', 'name', 'job_title']
        read_only_fields = ['id']
        extra_kwargs = {'job_title': {'required': False, 'allow_blank': True}}


class SupplierPhoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupplierPhone
        fields = ['id', 'phone_number']
        read_only_fields = ['id']


class SupplierBankAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupplierBankAccount
        fields = ['id', 'bank_name', 'account_number']
        read_only_fields = ['id']
        extra_kwargs = {'bank_name': {'required': False, 'allow_blank': True}}


class SupplierSerializer(serializers.ModelSerializer):
    contacts = SupplierContactSerializer(many=True, required=False)
    phones = SupplierPhoneSerializer(many=True, required=False)
    bank_accounts = SupplierBankAccountSerializer(many=True, required=False)

    class Meta:
        model = Supplier
        fields = [
            'id', 'name', 'contact_person', 'contacts', 'phone', 'phones',
            'bank_accounts', 'email', 'address', 'is_approved', 'created_at',
        ]
        extra_kwargs = {
            'contact_person': {'required': False, 'allow_blank': True},
            'phone': {'required': False, 'allow_blank': True},
        }

    def validate(self, attrs):
        if self.instance is None:
            contacts = attrs.get('contacts')
            contact_person = attrs.get('contact_person')
            if not contacts and not contact_person:
                raise serializers.ValidationError({'contacts': 'أضف مسؤولاً واحداً على الأقل'})

            phones = attrs.get('phones')
            phone = attrs.get('phone')
            if not phones and not phone:
                raise serializers.ValidationError({'phones': 'أضف رقم هاتف واحداً على الأقل'})
        return attrs

    def _related_data(self, validated_data):
        contacts = validated_data.pop('contacts', None)
        phones = validated_data.pop('phones', None)
        bank_accounts = validated_data.pop('bank_accounts', None)

        if contacts is None and 'contact_person' in validated_data:
            contacts = ([{'name': validated_data['contact_person'], 'job_title': ''}]
                        if validated_data['contact_person'] else [])
        if phones is None and 'phone' in validated_data:
            phones = ([{'phone_number': validated_data['phone']}]
                      if validated_data['phone'] else [])
        return contacts, phones, bank_accounts

    @staticmethod
    def _replace_related(instance, related_model, related_name, records):
        if records is None:
            return
        getattr(instance, related_name).all().delete()
        related_model.objects.bulk_create([
            related_model(supplier=instance, **record) for record in records
        ])

    def create(self, validated_data):
        contacts, phones, bank_accounts = self._related_data(validated_data)
        if contacts is not None:
            validated_data['contact_person'] = contacts[0]['name'] if contacts else ''
        if phones is not None:
            validated_data['phone'] = phones[0]['phone_number'] if phones else ''

        with transaction.atomic():
            supplier = Supplier.objects.create(**validated_data)
            self._replace_related(supplier, SupplierContact, 'contacts', contacts)
            self._replace_related(supplier, SupplierPhone, 'phones', phones)
            self._replace_related(supplier, SupplierBankAccount, 'bank_accounts', bank_accounts)
        return supplier

    def update(self, instance, validated_data):
        contacts, phones, bank_accounts = self._related_data(validated_data)
        if contacts is not None:
            validated_data['contact_person'] = contacts[0]['name'] if contacts else ''
        if phones is not None:
            validated_data['phone'] = phones[0]['phone_number'] if phones else ''

        with transaction.atomic():
            for attr, value in validated_data.items():
                setattr(instance, attr, value)
            instance.save()
            self._replace_related(instance, SupplierContact, 'contacts', contacts)
            self._replace_related(instance, SupplierPhone, 'phones', phones)
            self._replace_related(instance, SupplierBankAccount, 'bank_accounts', bank_accounts)
        return instance


class SparePartSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    category_full_name = serializers.SerializerMethodField()
    supplier_name = serializers.CharField(source='supplier.name', read_only=True, allow_null=True)
    category_code = serializers.CharField(source='category.code', read_only=True)
    code = serializers.CharField(required=False, allow_blank=True)
    
    class Meta:
        model = SparePart
        fields = ['id', 'code', 'name', 'description', 'category', 'category_code', 'category_name',
                  'category_full_name',
                  'supplier', 'supplier_name', 'tracking_mode', 'manufacturer', 'model',
                  'unit_price', 'min_stock_level',
                  'image', 'is_active', 'created_at']

    def validate(self, attrs):
        category = attrs.get('category') or getattr(self.instance, 'category', None)
        if not category:
            raise serializers.ValidationError({'category': 'التصنيف مطلوب'})

        if (
            self.instance
            and attrs.get('tracking_mode') == 'quantity'
            and SparePartUnit.objects.filter(spare_part=self.instance).exists()
        ):
            raise serializers.ValidationError({
                'tracking_mode': 'لا يمكن إلغاء التتبع بالرقم المسلسل بعد إنشاء وحدات للقطعة',
            })

        if not attrs.get('code') and category:
            generated = SparePart(category=category, name=attrs.get('name', getattr(self.instance, 'name', ''))).generate_code()
            attrs['code'] = generated
        return attrs

    def get_category_full_name(self, obj):
        return obj.category.get_full_name() if obj.category_id else None


class WarehouseStockSerializer(serializers.ModelSerializer):
    spare_part_code = serializers.CharField(source='spare_part.code', read_only=True)
    spare_part_name = serializers.CharField(source='spare_part.name', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    is_low_stock = serializers.SerializerMethodField()
    branch_name = serializers.CharField(source='warehouse.branch.name', read_only=True)
    warehouse_type = serializers.CharField(source='warehouse.warehouse_type', read_only=True)
    tracking_mode = serializers.CharField(source='spare_part.tracking_mode', read_only=True)
    
    class Meta:
        model = WarehouseStock
        fields = [
            'id', 'warehouse', 'warehouse_name', 'branch_name', 'warehouse_type',
            'spare_part', 'spare_part_code', 'spare_part_name', 'tracking_mode',
            'quantity', 'opening_balance', 'min_stock_level', 'is_low_stock', 'last_updated',
        ]
        read_only_fields = ['id', 'quantity', 'opening_balance', 'last_updated']
    
    def get_is_low_stock(self, obj):
        threshold = obj.min_stock_level
        if threshold is None:
            threshold = obj.spare_part.min_stock_level
        return obj.quantity <= threshold


class PurchaseInvoiceItemSerializer(serializers.ModelSerializer):
    spare_part_code = serializers.CharField(source='spare_part.code', read_only=True)
    spare_part_name = serializers.CharField(source='spare_part.name', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    category_name = serializers.SerializerMethodField()
    remaining_quantity = serializers.SerializerMethodField()
    
    class Meta:
        model = PurchaseInvoiceItem
        fields = ['id', 'spare_part', 'spare_part_code', 'spare_part_name', 
                  'category_name', 'description', 'quantity', 'quantity_received',
                  'remaining_quantity', 'unit_price', 'total', 'warehouse',
                  'warehouse_name', 'procurement_source']
        read_only_fields = ['id', 'total', 'spare_part_code', 'spare_part_name', 'warehouse_name']

    def get_category_name(self, obj):
        return obj.spare_part.category.get_full_name() if obj.spare_part.category_id else None

    def get_remaining_quantity(self, obj):
        return max(obj.quantity - obj.quantity_received, 0)


class PurchaseBackorderSerializer(serializers.ModelSerializer):
    invoice = serializers.IntegerField(source='invoice_item.invoice_id', read_only=True)
    invoice_number = serializers.CharField(source='invoice_item.invoice.invoice_number', read_only=True)
    supplier_name = serializers.CharField(source='invoice_item.invoice.supplier.name', read_only=True)
    invoice_item_id = serializers.IntegerField(read_only=True)
    spare_part_code = serializers.CharField(source='invoice_item.spare_part.code', read_only=True)
    spare_part_name = serializers.CharField(source='invoice_item.spare_part.name', read_only=True)
    description = serializers.CharField(source='invoice_item.description', read_only=True)
    category_name = serializers.SerializerMethodField()
    warehouse = serializers.IntegerField(source='invoice_item.warehouse_id', read_only=True)
    warehouse_name = serializers.CharField(source='invoice_item.warehouse.name', read_only=True, allow_null=True)
    quantity_ordered = serializers.IntegerField(source='invoice_item.quantity', read_only=True)
    unit_price = serializers.DecimalField(source='invoice_item.unit_price', max_digits=10, decimal_places=2, read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = PurchaseBackorder
        fields = [
            'id', 'invoice', 'invoice_number', 'supplier_name', 'invoice_item_id',
            'spare_part_code', 'spare_part_name', 'category_name', 'description',
            'warehouse', 'warehouse_name', 'quantity_ordered', 'quantity_pending',
            'unit_price', 'status', 'status_display', 'created_at', 'updated_at',
        ]
        read_only_fields = fields

    def get_category_name(self, obj):
        category = obj.invoice_item.spare_part.category
        return category.get_full_name() if category else None


class PurchaseInvoiceSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source='supplier.name', read_only=True)
    items = PurchaseInvoiceItemSerializer(many=True, read_only=True)
    total_items = serializers.SerializerMethodField()
    
    class Meta:
        model = PurchaseInvoice
        fields = ['id', 'invoice_number', 'supplier', 'supplier_name', 'purchase_order', 'invoice_date',
                  'total_amount', 'payment_type', 'status', 'notes', 'items', 
                  'total_items', 'created_by', 'created_at']
        read_only_fields = ['id', 'status', 'created_by', 'created_at', 'items', 'total_items']
    
    def get_total_items(self, obj):
        return obj.items.count()


class CreatePurchaseInvoiceSerializer(serializers.ModelSerializer):
    items = PurchaseInvoiceItemSerializer(many=True)
    
    class Meta:
        model = PurchaseInvoice
        fields = ['id', 'invoice_number', 'supplier', 'purchase_order', 'invoice_date', 'total_amount',
                  'payment_type', 'status', 'notes', 'items']
        extra_kwargs = {
            'total_amount': {'required': False},
        }

    def validate(self, attrs):
        items = attrs.get('items', [])
        if not items:
            raise serializers.ValidationError({'items': 'يجب إضافة صنف واحد على الأقل'})

        invoice_status = attrs.get('status', PurchaseInvoice._meta.get_field('status').default)
        calculated_total = Decimal('0')
        total_quantity = 0
        total_received = 0
        for index, item in enumerate(items):
            quantity = item['quantity']
            unit_price = item['unit_price']
            expected_total = (Decimal(quantity) * unit_price).quantize(Decimal('0.01'))
            item['total'] = expected_total
            calculated_total += expected_total
            quantity_received = item.get('quantity_received', 0)
            if quantity_received > quantity:
                raise serializers.ValidationError({
                    'items': {index: 'الكمية المستلمة لا يمكن أن تتجاوز كمية الفاتورة'}
                })
            if not item.get('warehouse'):
                raise serializers.ValidationError({
                    'items': {index: 'المخزن مطلوب لكل صنف'}
                })
            if item['warehouse'].warehouse_type != 'new_parts':
                raise serializers.ValidationError({
                    'items': {index: 'استلام المشتريات يكون في مخزن القطع الجديدة'}
                })
            total_quantity += quantity
            total_received += quantity_received

        if invoice_status == 'pending' and total_received:
            raise serializers.ValidationError({'items': 'استخدم إذن الاستلام لتسجيل الكميات المستلمة'})
        if invoice_status == 'partial' and not 0 < total_received < total_quantity:
            raise serializers.ValidationError({
                'items': 'الفاتورة الجزئية يجب أن تحتوي على كمية مستلمة وكمية متبقية'
            })
        if invoice_status == 'received':
            for item in items:
                item['quantity_received'] = 0

        attrs['total_amount'] = calculated_total
        return attrs
    
    def create(self, validated_data):
        items_data = validated_data.pop('items', [])
        request = self.context.get('request')
        validated_data['created_by'] = request.user.username if request and request.user.is_authenticated else ''

        with transaction.atomic():
            invoice = PurchaseInvoice.objects.create(**validated_data)
            for item_data in items_data:
                item = PurchaseInvoiceItem.objects.create(invoice=invoice, **item_data)
                if invoice.status in {'received', 'partial'}:
                    self._update_stock(item)
                sync_purchase_backorder(item)
        return invoice
    
    def _update_stock(self, item):
        """تحديث جرد المخزن عند استقبال الفاتورة مع قفل السجل وتسجيل حركة الجرد"""
        quantity_to_add = item.quantity if item.invoice.status == 'received' else item.quantity_received
        if quantity_to_add <= 0:
            return
        with transaction.atomic():
            warehouse_stock, _ = WarehouseStock.objects.select_for_update().get_or_create(
                warehouse=item.warehouse,
                spare_part=item.spare_part,
            )

            # use F expressions then refresh to get concrete value
            warehouse_stock.quantity = F('quantity') + quantity_to_add
            warehouse_stock.save()
            warehouse_stock.refresh_from_db()
            if item.invoice.status == 'received':
                item.quantity_received = item.quantity
                item.save(update_fields=['quantity_received'])

            # سجل حركة المخزون
            StockMovement.objects.create(
                warehouse=item.warehouse,
                spare_part=item.spare_part,
                quantity_delta=quantity_to_add,
                balance_after=warehouse_stock.quantity,
                source_type='purchase',
                source_id=item.id,
                created_by=(self.context.get('request').user.username if self.context.get('request') and getattr(self.context.get('request'), 'user', None) else '')
            )
            create_part_units(
                item.warehouse,
                item.spare_part,
                quantity_to_add,
                procurement_source=item.procurement_source,
            )


class PurchaseOrderItemSerializer(serializers.ModelSerializer):
    spare_part_code = serializers.CharField(source='spare_part.code', read_only=True)
    spare_part_name = serializers.CharField(source='spare_part.name', read_only=True)

    class Meta:
        model = PurchaseOrderItem
        fields = ['id', 'spare_part', 'spare_part_code', 'spare_part_name', 'quantity', 'unit_price', 'total']
        read_only_fields = ['id', 'total']


class PurchaseOrderSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source='supplier.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    items = PurchaseOrderItemSerializer(many=True)

    class Meta:
        model = PurchaseOrder
        fields = ['id', 'order_number', 'supplier', 'supplier_name', 'order_date', 'expected_date',
                  'status', 'status_display', 'total_amount', 'notes', 'created_by', 'approved_by',
                  'items', 'created_at', 'updated_at']
        read_only_fields = ['id', 'status', 'total_amount', 'created_by', 'approved_by', 'created_at', 'updated_at']

    def validate(self, attrs):
        if not attrs.get('items'):
            raise serializers.ValidationError({'items': 'يجب إضافة صنف واحد على الأقل'})
        return attrs

    def create(self, validated_data):
        items = validated_data.pop('items')
        request = self.context['request']
        order = PurchaseOrder.objects.create(created_by=request.user, **validated_data)
        total = Decimal('0')
        for item in items:
            row = PurchaseOrderItem.objects.create(order=order, **item)
            total += row.total
        order.total_amount = total
        order.save(update_fields=['total_amount', 'updated_at'])
        return order


class GoodsReceiptItemSerializer(serializers.ModelSerializer):
    spare_part_code = serializers.CharField(source='invoice_item.spare_part.code', read_only=True)
    spare_part_name = serializers.CharField(source='invoice_item.spare_part.name', read_only=True)

    class Meta:
        model = GoodsReceiptItem
        fields = ['id', 'invoice_item', 'spare_part_code', 'spare_part_name', 'warehouse', 'quantity_received', 'unit_cost']
        read_only_fields = ['id']


class GoodsReceiptSerializer(serializers.ModelSerializer):
    items = GoodsReceiptItemSerializer(many=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    received_by_name = serializers.CharField(source='received_by.username', read_only=True)
    invoice_number = serializers.CharField(source='invoice.invoice_number', read_only=True)

    class Meta:
        model = GoodsReceipt
        fields = ['id', 'receipt_number', 'invoice', 'invoice_number', 'received_date', 'status', 'status_display',
                  'received_by', 'received_by_name', 'notes', 'items', 'created_at']
        read_only_fields = ['id', 'status', 'received_by', 'created_at']

    def validate(self, attrs):
        items = attrs.get('items', [])
        if not items:
            raise serializers.ValidationError({'items': 'يجب إضافة صنف واحد على الأقل'})
        invoice = attrs['invoice']
        invoice_item_ids = [item['invoice_item'].id for item in items]
        if len(invoice_item_ids) != len(set(invoice_item_ids)):
            raise serializers.ValidationError({'items': 'لا يمكن تكرار نفس الصنف في إذن الاستلام'})

        for item in items:
            invoice_item = item['invoice_item']
            if invoice_item.invoice_id != invoice.id:
                raise serializers.ValidationError({'items': 'كل الأصناف يجب أن تتبع نفس الفاتورة'})
            receipt_total = invoice_item.goods_receipt_items.aggregate(total=Sum('quantity_received'))['total'] or 0
            received = max(invoice_item.quantity_received, receipt_total)
            if received + item['quantity_received'] > invoice_item.quantity:
                raise serializers.ValidationError({'items': f'الكمية المستلمة تتجاوز كمية الصنف {invoice_item.id}'})
        return attrs

    def create(self, validated_data):
        items = validated_data.pop('items')
        receipt = GoodsReceipt.objects.create(
            received_by=self.context['request'].user,
            **validated_data,
        )
        GoodsReceiptItem.objects.bulk_create([
            GoodsReceiptItem(receipt=receipt, **item)
            for item in items
        ])
        return receipt


class SupplierInstallmentSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = SupplierInstallment
        fields = ['id', 'invoice', 'installment_number', 'due_date', 'amount', 'status',
                  'status_display', 'paid_at', 'notes']
        read_only_fields = ['id', 'status', 'paid_at']


class SupplierPaymentSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source='supplier.name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = SupplierPayment
        fields = ['id', 'supplier', 'supplier_name', 'invoice', 'installment', 'amount',
                  'payment_date', 'payment_method', 'reference_number', 'notes',
                  'created_by', 'created_by_name', 'created_at']
        read_only_fields = ['id', 'created_by', 'created_at']

    def validate(self, attrs):
        installment = attrs.get('installment')
        invoice = attrs.get('invoice')
        supplier = attrs.get('supplier')
        if installment:
            if invoice and installment.invoice_id != invoice.id:
                raise serializers.ValidationError({'installment': 'القسط لا يتبع الفاتورة المحددة'})
            if supplier and installment.invoice.supplier_id != supplier.id:
                raise serializers.ValidationError({'supplier': 'المورد لا يطابق الفاتورة'})
        if invoice and supplier and invoice.supplier_id != supplier.id:
            raise serializers.ValidationError({'supplier': 'المورد لا يطابق الفاتورة'})
        return attrs


class MaintenanceSparePartUsageSerializer(serializers.ModelSerializer):
    spare_part_code = serializers.CharField(source='spare_part.code', read_only=True)
    spare_part_name = serializers.CharField(source='spare_part.name', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    maintenance_vehicle_plate = serializers.CharField(source='maintenance.vehicle.plate_number', read_only=True, allow_null=True)
    maintenance_info = serializers.SerializerMethodField()
    trailer_plate = serializers.CharField(source='trailer.plate_number', read_only=True, allow_null=True)
    part_units = serializers.PrimaryKeyRelatedField(many=True, read_only=True)
    
    class Meta:
        model = MaintenanceSparePartUsage
        fields = ['id', 'maintenance', 'maintenance_vehicle_plate', 'trailer', 'trailer_plate', 'maintenance_info', 'spare_part', 'spare_part_code', 'spare_part_name',
                  'quantity_used', 'warehouse', 'warehouse_name', 'unit_cost', 
                  'total_cost', 'usage_date', 'source_type', 'movement_type', 'destination_location',
                  'notes', 'invoice_number', 'external_party', 'is_replacement', 'replaced_unit', 'part_units']

    def get_maintenance_info(self, obj):
        if not obj.maintenance:
            return None
        vehicle = obj.maintenance.vehicle
        return {
            'id': obj.maintenance.id,
            'vehicle_plate': vehicle.plate_number if vehicle else None,
            'vehicle_id': vehicle.id if vehicle else None,
            'type': obj.maintenance.type,
            'status': obj.maintenance.status,
        }


class StockMovementSerializer(serializers.ModelSerializer):
    spare_part_code = serializers.CharField(source='spare_part.code', read_only=True)
    spare_part_name = serializers.CharField(source='spare_part.name', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    branch_name = serializers.CharField(source='warehouse.branch.name', read_only=True)
    source_type_display = serializers.CharField(source='get_source_type_display', read_only=True)

    class Meta:
        model = StockMovement
        fields = [
            'id', 'warehouse', 'warehouse_name', 'branch_name', 'spare_part', 'spare_part_code',
            'spare_part_name', 'quantity_delta', 'balance_after', 'source_type',
            'source_type_display', 'source_id', 'created_by', 'created_at',
        ]


class StockTransferItemSerializer(serializers.ModelSerializer):
    units = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=SparePartUnit.objects.select_related('warehouse', 'spare_part'),
        required=False,
    )
    spare_part_code = serializers.CharField(source='spare_part.code', read_only=True)
    spare_part_name = serializers.CharField(source='spare_part.name', read_only=True)
    unit_serials = serializers.SerializerMethodField()

    class Meta:
        model = StockTransferItem
        fields = ['id', 'spare_part', 'spare_part_code', 'spare_part_name', 'quantity', 'units', 'unit_serials']
        read_only_fields = ['id', 'spare_part_code', 'spare_part_name', 'unit_serials']

    def get_unit_serials(self, obj):
        return list(obj.units.order_by('serial_number').values_list('serial_number', flat=True))


class StockTransferSerializer(serializers.ModelSerializer):
    items = StockTransferItemSerializer(many=True)
    source_warehouse_name = serializers.CharField(source='source_warehouse.name', read_only=True)
    source_branch_name = serializers.CharField(source='source_warehouse.branch.name', read_only=True)
    destination_warehouse_name = serializers.CharField(source='destination_warehouse.name', read_only=True)
    destination_branch_name = serializers.CharField(source='destination_warehouse.branch.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    requested_by_name = serializers.CharField(source='requested_by.username', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.username', read_only=True, allow_null=True)
    dispatched_by_name = serializers.CharField(source='dispatched_by.username', read_only=True, allow_null=True)
    received_by_name = serializers.CharField(source='received_by.username', read_only=True, allow_null=True)

    class Meta:
        model = StockTransfer
        fields = [
            'id', 'transfer_number', 'source_warehouse', 'source_warehouse_name',
            'source_branch_name', 'destination_warehouse', 'destination_warehouse_name',
            'destination_branch_name', 'status', 'status_display', 'items', 'notes',
            'requested_by_name', 'approved_by_name', 'dispatched_by_name', 'received_by_name',
            'submitted_at', 'approved_at', 'dispatched_at', 'received_at',
        ]
        read_only_fields = [
            'id', 'transfer_number', 'status', 'requested_by_name', 'approved_by_name',
            'dispatched_by_name', 'received_by_name', 'submitted_at', 'approved_at',
            'dispatched_at', 'received_at',
        ]

    def validate(self, attrs):
        source = attrs.get('source_warehouse')
        destination = attrs.get('destination_warehouse')
        if source and destination:
            if source.pk == destination.pk:
                raise serializers.ValidationError({'destination_warehouse': 'يجب أن يكون مخزن الوجهة مختلفاً عن مخزن المصدر'})
            if not source.is_active or not destination.is_active:
                raise serializers.ValidationError({'detail': 'يجب أن يكون مخزنا المصدر والوجهة نشطين'})
            if source.warehouse_type == 'scrap' and destination.warehouse_type != 'scrap':
                raise serializers.ValidationError({
                    'destination_warehouse': 'لا يمكن تحويل قطعة هالكة إلى مخزن صالح للصرف؛ استخدم مسار الإصلاح المعتمد',
                })

        items = attrs.get('items', [])
        if not items:
            raise serializers.ValidationError({'items': 'أضف صنفاً واحداً على الأقل'})
        seen_parts = set()
        errors = {}
        for index, item in enumerate(items):
            part = item['spare_part']
            if not part.is_active:
                errors[index] = 'لا يمكن تحويل صنف غير نشط'
                continue
            if part.pk in seen_parts:
                errors[index] = 'لا تكرر الصنف نفسه في بنود التحويل'
                continue
            seen_parts.add(part.pk)
            units = item.get('units', [])
            if part.tracking_mode == 'serialized':
                expected_status = unit_status_for_warehouse(source.warehouse_type)
                if len(units) != item['quantity']:
                    errors[index] = 'حدد الرقم المسلسل لكل قطعة في الأصناف المسلسلة'
                    continue
                unit_ids = [unit.pk for unit in units]
                if len(set(unit_ids)) != len(unit_ids):
                    errors[index] = 'لا يمكن تكرار الرقم المسلسل'
                    continue
                if any(
                    unit.spare_part_id != part.pk
                    or unit.warehouse_id != source.pk
                    or unit.status != expected_status
                    for unit in units
                ):
                    errors[index] = 'يجب اختيار وحدات مطابقة لحالة مخزن المصدر والصنف المحدد'
                    continue
            elif units:
                errors[index] = 'لا تختَر أرقاماً مسلسلّة لصنف متتبع بالكمية'
                continue
            if source.categories.exists() and not source.categories.filter(pk=part.category_id).exists():
                errors[index] = 'تصنيف الصنف غير مسموح في مخزن المصدر'
            if destination.categories.exists() and not destination.categories.filter(pk=part.category_id).exists():
                errors[index] = 'تصنيف الصنف غير مسموح في مخزن الوجهة'
        if errors:
            raise serializers.ValidationError({'items': errors})
        return attrs

    def create(self, validated_data):
        items_data = validated_data.pop('items')
        with transaction.atomic():
            transfer = StockTransfer.objects.create(
                **validated_data,
                requested_by=self.context['request'].user,
            )
            for item_data in items_data:
                units = item_data.pop('units', [])
                item = StockTransferItem.objects.create(transfer=transfer, **item_data)
                if units:
                    item.units.set(units)
        return transfer


class StocktakeItemSerializer(serializers.ModelSerializer):
    counted_units = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=SparePartUnit.objects.select_related('warehouse', 'spare_part'),
        required=False,
    )
    spare_part_code = serializers.CharField(source='spare_part.code', read_only=True)
    spare_part_name = serializers.CharField(source='spare_part.name', read_only=True)
    expected_quantity = serializers.IntegerField(read_only=True)
    quantity_delta = serializers.IntegerField(read_only=True)
    unit_serials = serializers.SerializerMethodField()

    class Meta:
        model = StocktakeItem
        fields = [
            'id', 'spare_part', 'spare_part_code', 'spare_part_name',
            'expected_quantity', 'counted_quantity', 'quantity_delta',
            'counted_units', 'unit_serials', 'notes',
        ]
        read_only_fields = ['id', 'spare_part_code', 'spare_part_name', 'expected_quantity', 'quantity_delta', 'unit_serials']

    def get_unit_serials(self, obj):
        return list(obj.counted_units.order_by('serial_number').values_list('serial_number', flat=True))


class StocktakeSerializer(serializers.ModelSerializer):
    items = StocktakeItemSerializer(many=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    branch_name = serializers.CharField(source='warehouse.branch.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    counted_by_name = serializers.CharField(source='counted_by.username', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.username', read_only=True, allow_null=True)

    class Meta:
        model = Stocktake
        fields = [
            'id', 'stocktake_number', 'warehouse', 'warehouse_name', 'branch_name',
            'status', 'status_display', 'items', 'notes', 'counted_by_name',
            'approved_by_name', 'counted_at', 'approved_at',
        ]
        read_only_fields = [
            'id', 'stocktake_number', 'status', 'counted_by_name', 'approved_by_name',
            'counted_at', 'approved_at',
        ]

    def validate(self, attrs):
        warehouse = attrs.get('warehouse')
        items = attrs.get('items', [])
        if not warehouse or not warehouse.is_active:
            raise serializers.ValidationError({'warehouse': 'اختر مخزناً نشطاً للجرد'})
        if not items:
            raise serializers.ValidationError({'items': 'أضف صنفاً واحداً على الأقل للجرد'})

        seen_parts = set()
        errors = {}
        for index, item in enumerate(items):
            part = item['spare_part']
            if not part.is_active:
                errors[index] = 'لا يمكن جرد صنف غير نشط'
                continue
            if part.pk in seen_parts:
                errors[index] = 'لا تكرر الصنف نفسه في بنود الجرد'
                continue
            seen_parts.add(part.pk)
            counted_units = item.get('counted_units', [])
            if part.tracking_mode == 'serialized':
                if len(counted_units) != item['counted_quantity']:
                    errors[index] = 'حدد الرقم المسلسل لكل قطعة فعلية'
                    continue
                if len({unit.pk for unit in counted_units}) != len(counted_units):
                    errors[index] = 'لا يمكن تكرار الرقم المسلسل'
                    continue
                if any(
                    unit.spare_part_id != part.pk
                    or unit.warehouse_id != warehouse.pk
                    or unit.status not in {'available', 'missing'}
                    for unit in counted_units
                ):
                    errors[index] = 'اختر وحدات متاحة أو مفقودة بالجرد من الصنف والمخزن المحددين'
            elif counted_units:
                errors[index] = 'لا تُدخل أرقاماً مسلسلّة لصنف متتبع بالكمية'
            if warehouse.categories.exists() and not warehouse.categories.filter(pk=part.category_id).exists():
                errors[index] = 'تصنيف الصنف غير مسموح في المخزن'
        if errors:
            raise serializers.ValidationError({'items': errors})
        return attrs

    def create(self, validated_data):
        items_data = validated_data.pop('items')
        with transaction.atomic():
            stocktake = Stocktake.objects.create(
                **validated_data,
                counted_by=self.context['request'].user,
            )
            for item_data in items_data:
                counted_units = item_data.pop('counted_units', [])
                stock = WarehouseStock.objects.filter(
                    warehouse=stocktake.warehouse,
                    spare_part=item_data['spare_part'],
                ).first()
                item = StocktakeItem.objects.create(
                    stocktake=stocktake,
                    expected_quantity=stock.quantity if stock else 0,
                    **item_data,
                )
                if counted_units:
                    item.counted_units.set(counted_units)
        return stocktake


class MaterialRequestItemSerializer(serializers.ModelSerializer):
    spare_part_code = serializers.CharField(source='spare_part.code', read_only=True)
    spare_part_name = serializers.CharField(source='spare_part.name', read_only=True)
    total_cost = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    part_units = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=SparePartUnit.objects.select_related('warehouse', 'spare_part'),
        required=False,
    )
    part_unit_serials = serializers.SerializerMethodField()

    class Meta:
        model = MaterialRequestItem
        fields = [
            'id', 'spare_part', 'spare_part_code', 'spare_part_name',
            'quantity_requested', 'unit_cost', 'issued_quantity', 'total_cost',
            'part_units', 'part_unit_serials',
        ]
        read_only_fields = ['id', 'issued_quantity', 'total_cost', 'part_unit_serials']
        extra_kwargs = {'unit_cost': {'required': False}}

    def get_part_unit_serials(self, obj):
        return [unit.serial_number for unit in obj.part_units.all()]


class MaterialRequestSerializer(serializers.ModelSerializer):
    items = MaterialRequestItemSerializer(many=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    order_number = serializers.CharField(source='maintenance_order.order_number', read_only=True)
    requested_by_name = serializers.CharField(source='requested_by.username', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.username', read_only=True, allow_null=True)
    issued_by_name = serializers.CharField(source='issued_by.username', read_only=True, allow_null=True)

    class Meta:
        model = MaterialRequest
        fields = [
            'id', 'request_number', 'maintenance_order', 'order_number', 'warehouse',
            'warehouse_name', 'status', 'status_display', 'requested_by',
            'requested_by_name', 'approved_by', 'approved_by_name', 'issued_by',
            'issued_by_name', 'submitted_at', 'approved_at', 'issued_at', 'notes',
            'items', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'request_number', 'status', 'requested_by', 'approved_by',
            'issued_by', 'submitted_at', 'approved_at', 'issued_at', 'created_at',
            'updated_at',
        ]

    def validate(self, attrs):
        items = attrs.get('items', [])
        if not items:
            raise serializers.ValidationError({'items': 'يجب إضافة قطعة واحدة على الأقل'})

        maintenance_order = attrs.get(
            'maintenance_order',
            getattr(self.instance, 'maintenance_order', None),
        )
        warehouse = attrs.get('warehouse', getattr(self.instance, 'warehouse', None))
        if warehouse and warehouse.warehouse_type not in {'new_parts', 'refurbished'}:
            raise serializers.ValidationError({
                'warehouse': 'طلبات الصرف تقبل مخازن القطع الجديدة أو المجددة الصالحة للصرف فقط',
            })
        if maintenance_order and warehouse:
            if maintenance_order.maintenance_id is None:
                raise serializers.ValidationError({
                    'maintenance_order': 'اربط أمر الصيانة بسجل صيانة فعلي قبل طلب الصرف',
                })
            if maintenance_order.vehicle.branch_id != warehouse.branch_id:
                raise serializers.ValidationError({
                    'warehouse': 'يجب أن يكون مخزن الصرف تابعاً لفرع المركبة',
                })
            if maintenance_order.status in {'completed', 'closed', 'cancelled'}:
                raise serializers.ValidationError({
                    'maintenance_order': 'لا يمكن طلب صرف لأمر صيانة مغلق أو ملغى',
                })

        spare_part_ids = [item['spare_part'].id for item in items]
        if len(spare_part_ids) != len(set(spare_part_ids)):
            raise serializers.ValidationError({'items': 'لا يمكن تكرار نفس القطعة في الطلب'})
        warehouse = attrs.get('warehouse', getattr(self.instance, 'warehouse', None))
        errors = {}
        for index, item in enumerate(items):
            part = item['spare_part']
            if not part.is_active:
                errors[index] = 'لا يمكن طلب صنف غير نشط'
                continue
            part_units = item.get('part_units', [])
            if part.tracking_mode == 'serialized':
                if len(part_units) != item['quantity_requested']:
                    errors[index] = 'حدد الرقم المسلسل لكل قطعة مطلوبة'
                    continue
                if len({unit.pk for unit in part_units}) != len(part_units):
                    errors[index] = 'لا يمكن تكرار الرقم المسلسل'
                    continue
                if any(
                    unit.spare_part_id != part.pk
                    or unit.warehouse_id != warehouse.pk
                    or unit.status != 'available'
                    for unit in part_units
                ):
                    errors[index] = 'يجب اختيار قطع متاحة من نفس الصنف ومخزن الصرف'
            elif part_units:
                errors[index] = 'لا تختَر أرقاماً مسلسلّة لصنف متتبع بالكمية'
        if errors:
            raise serializers.ValidationError({'items': errors})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop('items')
        request = self.context['request']
        for item in items_data:
            item.setdefault('unit_cost', item['spare_part'].unit_price)
        material_request = MaterialRequest.objects.create(
            requested_by=request.user,
            **validated_data,
        )
        for item_data in items_data:
            part_units = item_data.pop('part_units', [])
            item = MaterialRequestItem.objects.create(material_request=material_request, **item_data)
            if part_units:
                item.part_units.set(part_units)
        return material_request


class RemovedPartSerializer(serializers.ModelSerializer):
    spare_part_code = serializers.CharField(source='spare_part.code', read_only=True)
    spare_part_name = serializers.CharField(source='spare_part.name', read_only=True)
    vehicle_plate = serializers.CharField(source='vehicle.plate_number', read_only=True, allow_null=True)
    trailer_plate = serializers.CharField(source='trailer.plate_number', read_only=True, allow_null=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    warehouse_name = serializers.CharField(source='return_warehouse.name', read_only=True, allow_null=True)
    service_center_name = serializers.CharField(source='service_center.name', read_only=True, allow_null=True)
    part_units = serializers.PrimaryKeyRelatedField(many=True, read_only=True)

    class Meta:
        model = RemovedPart
        fields = [
            'id', 'vehicle', 'vehicle_plate', 'trailer', 'trailer_plate', 'maintenance', 'source_usage',
            'spare_part', 'spare_part_code', 'spare_part_name', 'quantity',
            'original_unit_cost', 'status', 'status_display', 'removal_reason',
            'inspection_notes', 'repair_cost', 'scrap_value', 'return_warehouse',
            'warehouse_name', 'service_center', 'service_center_name', 'removed_at', 'inspected_at', 'processed_at',
            'part_units',
            'created_by', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'status', 'inspected_at', 'processed_at', 'created_by',
            'created_at', 'updated_at',
        ]
        extra_kwargs = {'original_unit_cost': {'required': False}}

    def validate(self, attrs):
        source_usage = attrs.get('source_usage')
        maintenance = attrs.get('maintenance')
        vehicle = attrs.get('vehicle')
        spare_part = attrs.get('spare_part')
        if source_usage:
            if maintenance and source_usage.maintenance_id != maintenance.id:
                raise serializers.ValidationError({'source_usage': 'الاستخدام لا ينتمي إلى سجل الصيانة المحدد'})
            if vehicle and source_usage.maintenance_id and source_usage.maintenance.vehicle_id != vehicle.id:
                raise serializers.ValidationError({'vehicle': 'السيارة لا تطابق سيارة سجل الاستخدام'})
            trailer = attrs.get('trailer')
            if trailer and source_usage.trailer_id != trailer.id:
                raise serializers.ValidationError({'trailer': 'المقطورة لا تطابق سجل الاستخدام'})
            if spare_part and source_usage.spare_part_id != spare_part.id:
                raise serializers.ValidationError({'spare_part': 'القطعة لا تطابق سجل الاستخدام'})
        return attrs

    def create(self, validated_data):
        source_usage = validated_data.get('source_usage')
        if source_usage and 'original_unit_cost' not in validated_data:
            validated_data['original_unit_cost'] = source_usage.unit_cost
        return super().create(validated_data)


class SparePartUnitSerializer(serializers.ModelSerializer):
    spare_part_code = serializers.CharField(source='spare_part.code', read_only=True)
    spare_part_name = serializers.CharField(source='spare_part.name', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True, allow_null=True)
    warehouse_type = serializers.CharField(source='warehouse.warehouse_type', read_only=True, allow_null=True)
    vehicle_plate = serializers.CharField(source='vehicle.plate_number', read_only=True, allow_null=True)
    trailer_plate = serializers.CharField(source='trailer.plate_number', read_only=True, allow_null=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    condition_display = serializers.CharField(source='get_condition_display', read_only=True)
    procurement_source_display = serializers.CharField(source='get_procurement_source_display', read_only=True)

    class Meta:
        model = SparePartUnit
        fields = [
            'id', 'spare_part', 'spare_part_code', 'spare_part_name', 'category',
            'category_name', 'serial_number', 'barcode', 'procurement_source',
            'procurement_source_display', 'status', 'status_display', 'condition',
            'condition_display', 'warehouse', 'warehouse_name', 'warehouse_type',
            'vehicle', 'vehicle_plate', 'trailer', 'trailer_plate', 'installed_at', 'created_at',
        ]
        read_only_fields = fields


class SparePartRepairOrderSerializer(serializers.ModelSerializer):
    units = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=SparePartUnit.objects.select_related('warehouse', 'spare_part'),
    )
    unit_details = SparePartUnitSerializer(source='units', many=True, read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    location_display = serializers.CharField(source='get_location_display', read_only=True)
    parent_order_number = serializers.CharField(source='parent_maintenance_order.order_number', read_only=True, allow_null=True)
    service_center_name = serializers.CharField(source='service_center.name', read_only=True, allow_null=True)
    created_by = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = SparePartRepairOrder
        fields = [
            'id', 'units', 'unit_details', 'parent_maintenance_order', 'parent_order_number',
            'maintenance', 'location', 'location_display', 'service_center', 'service_center_name',
            'external_workshop', 'status', 'status_display', 'repair_cost', 'destination',
            'install_vehicle', 'notes', 'created_by', 'created_at', 'completed_at',
        ]
        read_only_fields = ['status', 'created_by', 'created_at', 'completed_at']

    def validate(self, attrs):
        units = attrs.get('units', [])
        if not units:
            raise serializers.ValidationError({'units': 'اختر قطعة واحدة على الأقل'})
        if any(
            unit.status != 'maintenance'
            or not unit.warehouse_id
            or unit.warehouse.warehouse_type != 'maintenance'
            for unit in units
        ):
            raise serializers.ValidationError({'units': 'يجب أن تكون كل القطع في مخزن الصيانة'})
        if any(unit.repair_orders.filter(status='in_progress').exists() for unit in units):
            raise serializers.ValidationError({'units': 'توجد قطعة مرتبطة بالفعل بأمر صيانة مفتوح'})
        location = attrs.get('location')
        if location == 'service_center' and not attrs.get('service_center'):
            raise serializers.ValidationError({'service_center': 'اختر مركز الخدمة'})
        if location == 'external_workshop' and not attrs.get('external_workshop'):
            raise serializers.ValidationError({'external_workshop': 'اسم الورشة الخارجية مطلوب'})
        return attrs


class StockAlertSerializer(serializers.ModelSerializer):
    spare_part_code = serializers.CharField(source='spare_part.code', read_only=True)
    spare_part_name = serializers.CharField(source='spare_part.name', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    alert_type_display = serializers.CharField(source='get_alert_type_display', read_only=True)
    
    class Meta:
        model = StockAlert
        fields = ['id', 'warehouse', 'warehouse_name', 'spare_part', 'spare_part_code', 
                  'spare_part_name', 'current_quantity', 'min_stock_level', 'alert_type', 
                  'alert_type_display', 'is_acknowledged', 'acknowledged_by', 
                  'acknowledged_at', 'created_at']
