from django.contrib import admin
from apps.shipping.models import Shipping,ShippingItems
# Register your models here.

@admin.register(Shipping)
class ShippingAdmin(admin.ModelAdmin):
    list_display = tuple(field.name for field in Shipping._meta.fields)
    list_filter = ('status', 'carrier')
    search_fields = ('name', 'tracking_number')
    list_per_page = 10


@admin.register(ShippingItems)

class ShippingItemsAdmin(admin.ModelAdmin):
    list_display = tuple(field.name for field in ShippingItems._meta.fields)
    list_per_page = 10
