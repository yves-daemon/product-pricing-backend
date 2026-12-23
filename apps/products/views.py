import calendar
import arrow
from django.shortcuts import render
import logging
from rest_framework import viewsets, permissions, status
from rest_framework.response import Response
from rest_framework.decorators import action
from apps.products.pagination import CustomPagination
from apps.shipping.models import Shipping, ShippingItems
from apps.userActivities.models import Notifications
from apps.userActivities.serializers import NotificationListSerializer
from apps.users.permissions import TokenRequiredPermission
from django.db import transaction
from django.core.exceptions import ValidationError
from decimal import Decimal, InvalidOperation

from django.db.models import Case, When, Value, IntegerField, Q, F, Prefetch, Sum, Count
from django.db.models.functions import TruncMonth
from apps.users.decorators import check_fields
from apps.products.models import PricingCalculator, Product, ProductCategory
from rest_framework.generics import ListAPIView
from apps.products.serializers import (
    ProductCategoryCreateUpdateSerializer,
    ProductCategoryListSerializer,
    ProductCreateUpdateSerializer,
    ProductListSerializer,
    PricingCalculatorCreateUpdateSerializer,
    PricingCalculatorListSerializer
)
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
# Create your views here.

logger = logging.getLogger(__name__)


class ProductCategoryViewset(viewsets.ModelViewSet):
    queryset = ProductCategory.objects.all()
    permission_classes = [TokenRequiredPermission]
    lookup_field = "uid"

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return ProductCategoryCreateUpdateSerializer
        return ProductCategoryListSerializer

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response(
            {"success": True, "info": serializer.data}, status=status.HTTP_200_OK
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(
            {"success": True, "info": serializer.data}, status=status.HTTP_200_OK
        )

    @check_fields(["name"])
    def create(self, request, *args, **kwargs):
        try:
            data = request.data
            name = data.get("name")
            category = ProductCategory.objects.filter(name=name)

            if category.exists():
                return Response(
                    {"success": False, "info": "product category already exists"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            serializer = self.get_serializer(data=data)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(
                {"success": True, "info": "Product category created successfully"},
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.warning(str(e))
            return Response(
                {
                    "success": True,
                    "info": "An error occured whilst processing your request",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class ProductViewset(viewsets.ModelViewSet):
    queryset = Product.objects.all()
    permission_classes = [TokenRequiredPermission]
    lookup_field = "uid"
    pagination_class = CustomPagination

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return ProductCreateUpdateSerializer
        return ProductListSerializer

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response({"success": True, "info": serializer.data})
        serializer = self.get_serializer(queryset, many=True)
        return Response(
            {"success": True, "info": serializer.data}, status=status.HTTP_200_OK
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(
            {"success": True, "info": serializer.data}, status=status.HTTP_200_OK
        )

    # @check_fields(["name", "category", "cost_price", "stock"])
    def create(self, request, *args, **kwargs):
        try:
            data_list = request.data  # expecting a list of product dicts
            if not isinstance(data_list, list):
                # convert single object to list for uniform processing
                data_list = [data_list]

            products_to_create = []
            existing_names = set(Product.objects.filter(name__in=[d.get("name") for d in data_list])
                                 .values_list("name", flat=True))

            category_ids = set(d.get("category") for d in data_list)
            existing_categories = set(ProductCategory.objects.filter(id__in=category_ids)
                                      .values_list("id", flat=True))

            errors = []

            for idx, data in enumerate(data_list):
                name = data.get("name")
                category = data.get("category")

                if name in existing_names:
                    errors.append(
                        {"index": idx, "info": f"Product '{name}' already exists"})
                    continue

                if category not in existing_categories:
                    errors.append(
                        {"index": idx, "info": f"Category ID '{category}' does not exist"})
                    continue

                product = Product(
                    name=name,
                    category_id=category,
                    sku = data.get("sku"),
                    cost_price=data.get("cost_price"),
                    stock=data.get("stock"),
                )
                products_to_create.append(product)

            if products_to_create:
                Product.objects.bulk_create(products_to_create)

            return Response(
                {
                    "success": True,
                    "info": "Products created successfully",
                    "errors": errors
                },
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.warning(str(e))
            return Response(
                {
                    "success": False,
                    "info": "An error occurred whilst processing your request",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(
        detail=False,
        methods=["get"],
        url_path="search/(?P<query>[^/.]+)",
    )
    def search_product(self, request, *args, **kwargs):
        try:
            query = kwargs.get("query")
            products = Product.objects.filter(name__icontains=query)
            serializer = self.get_serializer(products, many=True)
            return Response(
                {"success": True, "info": serializer.data}, status=status.HTTP_200_OK
            )

        except Exception as e:
            logger.warning(str(e))
            return Response(
                {
                    "success": True,
                    "info": "An error occured whilst processing your request",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(
        detail=False,
        methods=["get"],
        url_path="category/(?P<category>[^/.]+)",
    )
    def get_products_by_category(self, request, *args, **kwargs):
        try:
            category = kwargs.get("category")
            products = Product.objects.filter(category__name__iexact=category)
            serializer = self.get_serializer(products, many=True)
            return Response(
                {"success": True, "info": serializer.data}, status=status.HTTP_200_OK
            )

        except Exception as e:
            logger.warning(str(e))
            return Response(
                {
                    "success": True,
                    "info": "An error occured whilst processing your request",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class PricingCalculatorViewset(viewsets.ModelViewSet):
    queryset = PricingCalculator.objects.select_related(
        "shipping"
    )
    permission_classes = [TokenRequiredPermission]
    lookup_field = "uid"

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return PricingCalculatorCreateUpdateSerializer
        return PricingCalculatorListSerializer

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response(
            {"success": True, "info": serializer.data}, status=status.HTTP_200_OK
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(
            {"success": True, "info": serializer.data}, status=status.HTTP_200_OK
        )

    
    @check_fields(["shipping", "shipping_cost", "import_tax", "other_costs", "other_cost_type"])
    def create(self, request, *args, **kwargs):
        try:
            data = request.data.copy()

            # -------------------------------
            # Validate Shipping
            # -------------------------------
            shipping_id = data.get("shipping")
            try:
                shipping = Shipping.objects.get(id=shipping_id)
            except Shipping.DoesNotExist:
                return Response(
                    {"success": False, "info": "Shipping does not exist"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            shipping_items = ShippingItems.objects.select_related("product").filter(
                shipping=shipping
            )

            if not shipping_items.exists():
                return Response(
                    {"success": False, "info": "No items found for this shipping"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # -------------------------------
            # Parse numeric fields
            # -------------------------------
            try:
                shipping_cost = Decimal(str(data.get("shipping_cost", "0")))
                import_tax = Decimal(str(data.get("import_tax", "0")))
                other_costs = Decimal(str(data.get("other_costs", "0")))
            except (InvalidOperation, ValueError, TypeError):
                return Response(
                    {"success": False, "info": "Invalid numeric values provided"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            other_cost_type = data.get("other_cost_type", "fixed")

            # -------------------------------
            # Calculate products total (only for percentage calc)
            # -------------------------------
            products_total = sum(
                item.unit_price * item.quantity for item in shipping_items
            )

            if products_total <= 0:
                return Response(
                    {"success": False, "info": "Invalid product purchase total"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # -------------------------------
            # Calculate other cost cash value
            # -------------------------------
            if other_cost_type == "percentage":
                other_cost_amount = (products_total * other_costs) / Decimal("100")
            else:
                other_cost_amount = other_costs

            # -------------------------------
            # Total shared costs
            # -------------------------------
            shared_costs_total = shipping_cost + import_tax + other_cost_amount
            data["total_cost"] = str(shared_costs_total)

            # -------------------------------
            # Equal distribution setup (CLIENT RULE)
            # -------------------------------
            total_items = sum(item.quantity for item in shipping_items)

            if total_items <= 0:
                return Response(
                    {"success": False, "info": "Invalid total quantity"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            shared_cost_per_item = (
                shared_costs_total / total_items
            ).quantize(Decimal("0.01"))

            # -------------------------------
            # Atomic Transaction
            # -------------------------------
            with transaction.atomic():

                serializer = self.get_serializer(data=data)
                serializer.is_valid(raise_exception=True)
                serializer.save()

                products_to_update = []

                for item in shipping_items:
                    unit_cost = Decimal(item.unit_price)
                    quantity = item.quantity

                    # Client rule: 3x purchase cost
                    base_cost = unit_cost * Decimal("3")

                    selling_price = base_cost + shared_cost_per_item

                    product = item.product
                    product.cost_price = unit_cost
                    product.selling_price = selling_price
                    product.stock += quantity

                    products_to_update.append(product)

                if products_to_update:
                    Product.objects.bulk_update(
                        products_to_update,
                        ["selling_price", "cost_price", "stock"],
                    )

            return Response(
                {"success": True, "info": "Pricing calculator created successfully"},
                status=status.HTTP_201_CREATED,
            )

        except Exception as e:
            logger.error(f"Error creating pricing calculator: {str(e)}")
            return Response(
                {"success": False, "info": "An error occurred while processing your request"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )




class PricingDasboardData(ListAPIView):
    permission_classes = [TokenRequiredPermission]

    def list(self, request, *args, **kwargs):

        cards_data = self._get_cards_data()
        notifications_data = self._fetch_recent_notifications(request.user)
        pricing_calculators = self._fetch_recent_price_generation()
        bar_chart = self._get_bar_chart_data()
        line_chart = self._get_line_chart_data()

        return Response(
            {
                "success": True,
                "data": {
                    "dasboard_cards": cards_data,
                    "bar_chart": bar_chart,
                    "line_chart": line_chart,
                    "notifications": notifications_data,
                    "pricing_calculators": pricing_calculators
                },
            },
            status=status.HTTP_200_OK,
        )

    def _get_cards_data(self):
        a_month_ago = arrow.now().shift(months=-1).datetime
        base_products = Product.objects.select_related("category")

        # products card
        total_products = base_products.count()
        total_products_from_last_month = base_products.filter(
            created_at__gte=a_month_ago
        ).count()

        difference_in_products = total_products - total_products_from_last_month

        # revenue cards
        total_revenue = base_products.aggregate(
            total=Sum("selling_price"))["total"] or 0
        revenue_from_last_month = base_products.filter(
            created_at__gte=a_month_ago
        ).aggregate(total=Sum("selling_price"))["total"] or 0

        difference_in_revenue = total_revenue - revenue_from_last_month

        revenue_percentage = (
            round((difference_in_revenue / total_revenue) * 100, 2)
            if total_revenue else 0
        )

        # profit cards (using proper expression)
        total_profit = base_products.aggregate(
            total=Sum(F("selling_price") - F("cost_price"))
        )["total"] or 0

        total_profit_from_last_month = base_products.filter(
            created_at__gte=a_month_ago
        ).aggregate(
            total=Sum(F("selling_price") - F("cost_price"))
        )["total"] or 0

        difference_in_profit = total_profit - total_profit_from_last_month

        profit_percentage = (
            round((difference_in_profit / total_profit) * 100, 2)
            if total_profit else 0
        )

        # shipping breakdown
        base_shipping = Shipping.objects.all()
        total_shipping_made = base_shipping.count()
        total_shipping_made_from_last_month = base_shipping.filter(
            created_at__gte=a_month_ago
        ).count()

        difference_in_shipping = total_shipping_made - \
            total_shipping_made_from_last_month

        data = {
            "products": {
                "total_products": total_products,
                "from_last_month": difference_in_products
            },
            "revenue": {
                "total_revenue": total_revenue,
                "from_last_month": revenue_percentage
            },
            "profits": {
                "total_profit": total_profit,
                "from_last_month": profit_percentage
            },
            "shipping": {
                "total_shipping_made": total_shipping_made,
                "from_last_month": difference_in_shipping
            }
        }

        return data

    def _fetch_recent_notifications(self, user):
        notifications = Notifications.objects.filter(
            recipient=user, is_read=False).order_by("-timestamp")[:3]
        return NotificationListSerializer(notifications, many=True).data

    def _fetch_recent_price_generation(self):
        price_calculations = PricingCalculator.objects.select_related("shipping").order_by(
            "-created_at")[:7]
        return PricingCalculatorListSerializer(price_calculations, many=True).data

    def _get_bar_chart_data(self):
        # Count how many shipments are in each status
        status_counts = (
            Shipping.objects
            .values('status')
            .annotate(total=Count('id'))
            .order_by()  # no ordering needed
        )

        # Labels (statuses)
        labels = [item['status'].title() for item in status_counts]

        # Values (number of shipments per status)
        data = [item['total'] for item in status_counts]

        # Colors (same structure you provided)
        background_colors = [
            'rgba(255, 99, 132, 0.2)',
            'rgba(54, 162, 235, 0.2)',
            'rgba(255, 206, 86, 0.2)',
            'rgba(75, 192, 192, 0.2)',
            'rgba(153, 102, 255, 0.2)',
            'rgba(255, 159, 64, 0.2)',
        ][:len(labels)]

        border_colors = [
            'rgba(255, 99, 132, 1)',
            'rgba(54, 162, 235, 1)',
            'rgba(255, 206, 86, 1)',
            'rgba(75, 192, 192, 1)',
            'rgba(153, 102, 255, 1)',
            'rgba(255, 159, 64, 1)',
        ][:len(labels)]

        return {
            "labels": labels,
            "datasets": [
                {
                    "label": "Shipments per Status",
                    "data": data,
                    "backgroundColor": background_colors,
                    "borderColor": border_colors,
                    "borderWidth": 1,
                }
            ],
        }

    def _get_line_chart_data(self):
        now = arrow.now()
        year = now.year

        # 1. Build a dictionary for all 12 months initialized with 0
        month_map = {month: 0 for month in range(1, 13)}

        # 2. Query monthly profit for the current year
        profits = (
            Product.objects.filter(
                created_at__year=year
            )
            .annotate(month=TruncMonth('created_at'))
            .values('month')
            .annotate(total_profit=Sum(F("selling_price") - F("cost_price")))
            .order_by('month')
        )

        # 3. Fill month_map with actual values
        for p in profits:
            month_number = p['month'].month
            month_map[month_number] = float(p['total_profit'] or 0)

        # 4. Build final output
        labels = [calendar.month_abbr[m] for m in month_map.keys()]
        data = [month_map[m] for m in month_map.keys()]

        return {
            "labels": labels,   # ["Jan","Feb",...,"Dec"]
            "data": data        # Always 12 values
        }
