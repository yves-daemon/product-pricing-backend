from rest_framework import serializers
from apps.products.serializers import ProductListSerializer
from apps.shipping.models import Shipping,ShippingItems


class shippingItemCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShippingItems
        fields = '__all__'


class ShippingItemsListSerializer(serializers.ModelSerializer):
    product = serializers.SerializerMethodField()

    def get_product(self, obj):
        if obj.product:
            prod = ProductListSerializer(obj.product).data
            return prod
    class Meta:
        model = ShippingItems
        fields = '__all__'



class ShippingCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shipping
        fields = '__all__'



class ShippingListSerializer(serializers.ModelSerializer):
    items = serializers.SerializerMethodField()

    def get_items(self, obj):
        items = ShippingItems.objects.filter(shipping=obj)
        return ShippingItemsListSerializer(items, many=True).data
    
    class Meta:
        model = Shipping
        fields = ["id", "uid", "name", "arrival_date", "tracking_number", "carrier", "status", "items", "created_at", "updated_at"]
