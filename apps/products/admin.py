from django.contrib import admin
from apps.products.models import Product,ProductCategory,PricingCalculator
# Register your models here.

@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    list_display = tuple(field.name for field in ProductCategory._meta.fields)
    search_fields = ('name',)
    list_per_page = 10


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = tuple(field.name for field in Product._meta.fields)
    search_fields = ('name',)
    list_per_page = 10


@admin.register(PricingCalculator)
class PricingCalculatorAdmin(admin.ModelAdmin):
    list_display = tuple(field.name for field in PricingCalculator._meta.fields)
    search_fields = ('name',)
    list_per_page = 10