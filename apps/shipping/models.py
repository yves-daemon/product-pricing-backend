from django.db import models
import uuid
# Create your models here.


class Shipping(models.Model):
    class StatusChoices(models.TextChoices):
        PENDING = 'pending', "Pending"
        PROCESSING = 'processing', "Processing"
        DELIVERED = 'delivered', "Delivered"
        SHIPPED = 'shipped', "Shipped"
        OVERDUE = 'overdue', "Overdue"
        CANCELLED = 'cancelled', "Cancelled"


    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(max_length=255, null=True, blank=True)
    arrival_date = models.DateField(null=True, blank=True)
    tracking_number = models.CharField(max_length=255, null=True, blank=True)
    carrier = models.CharField(max_length=255, null=True, blank=True)
    status = models.CharField(max_length=255, choices=StatusChoices.choices, default=StatusChoices.PENDING)
    description = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name
    
    class Meta:
        verbose_name = 'Shipping'
        verbose_name_plural = 'Shippings'
        ordering = ['-created_at']


class ShippingItems(models.Model):
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    shipping = models.ForeignKey('shipping.Shipping', on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2,default=0.00)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.product.name} - {self.quantity}"
    
    class Meta:
        verbose_name = 'Shipping Item'
        verbose_name_plural = 'Shipping Items'
        ordering = ['-created_at']
