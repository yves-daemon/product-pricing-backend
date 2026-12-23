from django.shortcuts import render
from django.shortcuts import render
import logging
from rest_framework import viewsets, permissions, status
from rest_framework.response import Response
from rest_framework.decorators import action
from apps.products.models import Product
from apps.products.pagination import CustomPagination
from apps.users.permissions import TokenRequiredPermission
from apps.users.decorators import check_fields
from apps.shipping.models import Shipping,ShippingItems
from apps.shipping.serializers import (
    ShippingCreateUpdateSerializer,
    ShippingListSerializer,
    shippingItemCreateUpdateSerializer,
    ShippingItemsListSerializer,
)
# Create your views here.


logger = logging.getLogger(__name__)


class ShippingViewset(viewsets.ModelViewSet):
    queryset = Shipping.objects.all()
    serializer_class = ShippingCreateUpdateSerializer
    permission_classes = [TokenRequiredPermission]
    pagination_class = CustomPagination
    lookup_field = "uid"

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return ShippingCreateUpdateSerializer
        return ShippingListSerializer
    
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
    
    @check_fields(["name", "arrival_date", "tracking_number", "carrier", "items"])
    def create(self, request, *args, **kwargs):
        try:
            data = request.data
            name = data.get("name")
            tracking_number = data.get("tracking_number")
            items = data.get("items", [])

            # --- Validate shipping uniqueness ---
            if Shipping.objects.filter(name=name).exists():
                return Response(
                    {"success": False, "info": "Shipping already exists"},
                    status=status.HTTP_400_BAD_REQUEST,
                )


            # --- Validate items ---
            if not isinstance(items, list) or not items:
                return Response(
                    {"success": False, "info": "Items must be a non-empty list"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            for item in items:
                product_id = item.get("product")
                quantity = item.get("quantity")
                unit_price = item.get("unit_price")

                # Check for missing data
                if not product_id:
                    return Response(
                        {"success": False, "info": "Product ID is required"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                
                if not quantity:
                    return Response(
                        {"success": False, "info": "Quantity is required"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                
                if not unit_price:
                    return Response(
                        {"success": False, "info": "Unit price is required"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                # Validate product
                if not Product.objects.filter(id=product_id).exists():
                    return Response(
                        {"success": False, "info": f"Product with id {product_id} does not exist"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                # Validate quantity
                if quantity <= 0:
                    return Response(
                        {"success": False, "info": "Quantity must be greater than 0"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                

            # --- Create Shipping record ---
            serializer = self.get_serializer(data=data)
            serializer.is_valid(raise_exception=True)
            shipping = serializer.save()

            # --- Bulk create related shipping items ---
            shipping_items = [
                ShippingItems(
                    shipping=shipping,
                    product_id=item["product"],  # use product_id for FK
                    quantity=item["quantity"],
                    unit_price=item.get("unit_price", 0),
                )
                for item in items
            ]
            ShippingItems.objects.bulk_create(shipping_items)

            return Response(
                {"success": True, "info": "Shipping created successfully"},
                status=status.HTTP_201_CREATED,
            )

        except Exception as e:
            logger.error(str(e), exc_info=True)
            return Response(
                {
                    "success": False,
                    "info": "An error occurred while processing your request",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        
    def update(self, request, *args, **kwargs):
        try:
            data = request.data
            instance = self.get_object()

            items = data.get("items", [])

            # Fetch all current shipping items for this shipping
            existing_items = {
                si.product_id: si
                for si in ShippingItems.objects.filter(shipping=instance)
            }

            new_shipping_items = []

            for item in items:
                product_id = item.get("product")
                quantity = item.get("quantity")
                unit_price = item.get("unit_price")

                # Validate product
                product = Product.objects.filter(id=product_id).first()
                if not product:
                    return Response(
                        {"success": False, "info": f"Product with id {product_id} does not exist"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                # If shipping already contains this product → update
                if product_id in existing_items:
                    shipping_item = existing_items[product_id]
                    shipping_item.quantity = quantity
                    shipping_item.unit_price = unit_price
                    shipping_item.save(update_fields=["quantity", "unit_price"])

                else:
                    # NEW PRODUCT → add to this shipping
                    new_shipping_items.append(
                        ShippingItems(
                            shipping=instance,
                            product=product,
                            quantity=quantity,
                            unit_price=unit_price
                        )
                    )

            # Bulk create newly added items
            if new_shipping_items:
                ShippingItems.objects.bulk_create(new_shipping_items)

            # Update main shipping record
            serializer = self.get_serializer(instance, data=data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()

            return Response(
                {"success": True, "info": "Shipping updated successfully"},
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.warning(str(e), exc_info=True)
            return Response(
                {
                    "success": False,
                    "info": "An error occurred while processing your request",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        
    @action(
        detail=False,
        methods=["post"],
        permission_classes=[TokenRequiredPermission],
        url_path="confirm-shipment-delivered",
    )
    def confirm_shipment_delivered(self, request, *args, **kwargs):
        try:
            data = request.data
            shipping_id = data.get("shipping_id")

            shipping = Shipping.objects.filter(id=shipping_id).first()
            if not shipping:
                return Response({"success": False, "info": "Shipping not found"}, status=status.HTTP_404_NOT_FOUND)

            shipping.status = Shipping.StatusChoices.DELIVERED
            shipping.save(update_fields=["status"])

            return Response({"success": True, "info": "Shipment delivered successfully"}, status=status.HTTP_200_OK)

        except Exception as e:
            logger.warning(str(e), exc_info=True)
            return Response({"success": False, "info": "An error occurred while processing your request"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
    
    @action(
    detail=False,
    methods=["post"],
    permission_classes=[TokenRequiredPermission],
    url_path="change-shipment-status",
)
    def change_shipment_status(self, request, *args, **kwargs):
        try:
            data = request.data
            shipping_id = data.get("shipping_id")
            status_name = data.get("status")

            # --- Validate request data ---
            if not shipping_id or not status_name:
                return Response(
                    {"success": False, "info": "Both 'shipping_id' and 'status' are required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # --- Check if shipping exists ---
            shipping = Shipping.objects.filter(id=shipping_id).first()
            if not shipping:
                return Response(
                    {"success": False, "info": "Shipping not found"},
                    status=status.HTTP_404_NOT_FOUND,
                )

            # --- Validate status value ---
            valid_statuses = [choice for choice, _ in Shipping.StatusChoices.choices]
            if status_name not in valid_statuses:
                return Response(
                    {
                        "success": False,
                        "info": f"Invalid status '{status_name}'. Valid statuses are: {', '.join(valid_statuses)}",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # --- Check current status conditions ---
            if shipping.status == status_name:
                return Response(
                    {"success": False, "info": f"Shipment is already {status_name}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if shipping.status == Shipping.StatusChoices.DELIVERED:
                return Response(
                    {"success": False, "info": "Shipment has already been delivered and cannot be modified"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # --- Update status ---
            shipping.status = status_name
            shipping.save(update_fields=["status"])

            return Response(
                {
                    "success": True,
                    "info": f"Shipment status changed to {status_name} successfully",
                },
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.warning(str(e), exc_info=True)
            return Response(
                {
                    "success": False,
                    "info": "An error occurred while processing your request",
                    "error": str(e),  # helpful for debugging in dev mode
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    

