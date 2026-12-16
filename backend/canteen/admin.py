from django.contrib import admin

from canteen.models import (
    CanteenAuditLog,
    CanteenLocation,
    CanteenNotification,
    Cart,
    CartItem,
    Collection,
    DispatchBatch,
    DispatchBatchItem,
    FoodCategory,
    FoodItem,
    FulfilmentRequest,
    MenuAvailability,
    Order,
    OrderItem,
    Payment,
    Refund,
)


@admin.register(CanteenLocation)
class CanteenLocationAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "location_type", "order_cutoff_time", "scheduled_arrival_time", "is_active")


admin.site.register(FoodCategory)
admin.site.register(FoodItem)
admin.site.register(MenuAvailability)
admin.site.register(Cart)
admin.site.register(CartItem)
admin.site.register(Order)
admin.site.register(OrderItem)
admin.site.register(Payment)
admin.site.register(Refund)
admin.site.register(DispatchBatch)
admin.site.register(DispatchBatchItem)
admin.site.register(Collection)
admin.site.register(FulfilmentRequest)
admin.site.register(CanteenAuditLog)
admin.site.register(CanteenNotification)
