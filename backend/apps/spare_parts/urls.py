from django.urls import path, include
from rest_framework.routers import SimpleRouter
from .views import (
    SparePartCategoryViewSet, WarehouseViewSet, SupplierViewSet, SparePartViewSet,
    WarehouseStockViewSet,     PurchaseInvoiceViewSet, PurchaseInvoiceItemViewSet, PurchaseBackorderViewSet, PurchaseOrderViewSet, GoodsReceiptViewSet, SupplierInstallmentViewSet, SupplierPaymentViewSet,
    MaintenanceSparePartUsageViewSet, StockAlertViewSet, StockMovementViewSet
    , MaterialRequestViewSet
    , RemovedPartViewSet
    , SparePartUnitViewSet, SparePartRepairOrderViewSet
    , StockTransferViewSet
    , StocktakeViewSet
)

router = SimpleRouter()
router.register(r'categories', SparePartCategoryViewSet)
router.register(r'warehouses', WarehouseViewSet)
router.register(r'suppliers', SupplierViewSet)
router.register(r'spare-parts', SparePartViewSet)
router.register(r'warehouse-stock', WarehouseStockViewSet)
router.register(r'purchase-invoices', PurchaseInvoiceViewSet, basename='purchase-invoice')
router.register(r'purchase-orders', PurchaseOrderViewSet, basename='purchase-order')
router.register(r'goods-receipts', GoodsReceiptViewSet, basename='goods-receipt')
router.register(r'supplier-installments', SupplierInstallmentViewSet, basename='supplier-installment')
router.register(r'supplier-payments', SupplierPaymentViewSet, basename='supplier-payment')
router.register(r'purchase-items', PurchaseInvoiceItemViewSet)
router.register(r'purchase-backorders', PurchaseBackorderViewSet, basename='purchase-backorder')
router.register(r'maintenance-usage', MaintenanceSparePartUsageViewSet)
router.register(r'material-requests', MaterialRequestViewSet, basename='material-request')
router.register(r'removed-parts', RemovedPartViewSet, basename='removed-part')
router.register(r'stock-alerts', StockAlertViewSet)
router.register(r'stock-movements', StockMovementViewSet, basename='stock-movement')
router.register(r'stock-transfers', StockTransferViewSet, basename='stock-transfer')
router.register(r'stocktakes', StocktakeViewSet, basename='stocktake')
router.register(r'part-units', SparePartUnitViewSet, basename='part-unit')
router.register(r'part-repair-orders', SparePartRepairOrderViewSet, basename='part-repair-order')

urlpatterns = [
    path('', include(router.urls)),
]
