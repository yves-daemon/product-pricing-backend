from rest_framework import serializers
from apps.products.models import Product, ProductCategory, PricingCalculator
from django.db.models import Q, Aggregate, Sum, Count, F, ExpressionWrapper, DecimalField


from apps.shipping.models import ShippingItems
from decimal import Decimal


class ProductCategoryCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductCategory
        fields = '__all__'


class ProductCategoryListSerializer(serializers.ModelSerializer):
    products = serializers.SerializerMethodField()

    def get_products(self, obj):
        products = Product.objects.filter(category=obj).aggregate(
            total_stock=Sum('stock'))['total_stock'] or 0
        return products

    class Meta:
        model = ProductCategory
        fields = '__all__'


class ProductCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = '__all__'


class CategorySimpleSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductCategory
        fields = ['id', 'uid', 'name']

class ProductListSerializer(serializers.ModelSerializer):
    category = CategorySimpleSerializer(read_only=True)
    profit = serializers.SerializerMethodField()

    def get_profit(self, obj):
        profit = obj.selling_price - obj.cost_price
        return profit

    class Meta:
        model = Product
        fields = '__all__'


class PricingCalculatorCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = PricingCalculator
        fields = '__all__'

class PricingCalculatorListSerializer(serializers.ModelSerializer):
    products = serializers.SerializerMethodField()
    other_costs = serializers.SerializerMethodField()
    shipping = serializers.SerializerMethodField()
    
    def get_shipping(self, obj):
        if obj.shipping:
            return {"id": obj.shipping.id, "uid": obj.shipping.uid, "name": obj.shipping.name}
        else:
            return None

    def get_products(self, obj):
        if not obj.shipping:
            return []

        products_qs = Product.objects.filter(
            shippingitems__shipping=obj.shipping
        )

        return ProductListSerializer(products_qs, many=True).data


    def get_other_costs(self, obj):
        """
        Return the original input value (either percentage or fixed amount)
        This is what was entered by the user
        """
        return obj.other_costs

    

    class Meta:
        model = PricingCalculator
        fields = '__all__'
