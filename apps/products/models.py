from django.db import models
import uuid
# Create your models here.

class ProductCategory(models.Model):
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name}"
    
    class Meta:
        verbose_name = "Product Category"
        verbose_name_plural = "Product Categories"
        ordering = ["-created_at"]


class Product(models.Model):
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(max_length=255)
    category = models.ForeignKey("products.ProductCategory", on_delete=models.SET_NULL, null=True, blank=True)
    stock = models.PositiveIntegerField(default=0)
    # the cost price of the product
    cost_price = models.DecimalField(max_digits=10, decimal_places=2,default=0.00)   
    # the selling price of the product
    selling_price = models.DecimalField(max_digits=10, decimal_places=2,default=0.00)
    sku = models.CharField(max_length=255, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name}"
    
    class Meta:
        verbose_name = "Product"
        verbose_name_plural = "Products"
        ordering = ["-created_at"]


class PricingCalculator(models.Model):
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    shipping = models.ForeignKey("shipping.Shipping", on_delete=models.SET_NULL, null=True, blank=True)
    shipping_cost = models.DecimalField(max_digits=10, decimal_places=2,default=0.00)
    import_tax = models.DecimalField(max_digits=10, decimal_places=2,default=0.00)
    other_costs = models.DecimalField(max_digits=10, decimal_places=2,default=0.00)
    other_cost_type = models.CharField(max_length=255,default="percentage",choices=[("percentage","percentage"),("fixed","fixed")])
    total_cost = models.DecimalField(max_digits=10, decimal_places=2,default=0.00)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.shipping}"
    
    class Meta:
        verbose_name = "Pricing Calculator"
        verbose_name_plural = "Pricing Calculators"
        ordering = ["-created_at"]
