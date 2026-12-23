from django.urls import path,include
from rest_framework.routers import DefaultRouter
from apps.shipping.views import ShippingViewset

router = DefaultRouter()

router.register(r'shippings', ShippingViewset, basename='shippings')



urlpatterns = [
    path('', include(router.urls))
]