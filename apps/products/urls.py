from django.urls import path,include
from rest_framework.routers import DefaultRouter

from apps.products.views import ProductViewset,ProductCategoryViewset,PricingCalculatorViewset,PricingDasboardData

router = DefaultRouter()

router.register(r'products', ProductViewset, basename='products')
router.register(r'categories', ProductCategoryViewset, basename='categories')
router.register(r'pricing-calculator', PricingCalculatorViewset, basename='pricing-calculator')

urlpatterns = [
    path('', include(router.urls)),
    path('pricing-dashboard/',PricingDasboardData.as_view(),name='pricing-dashboard')
]