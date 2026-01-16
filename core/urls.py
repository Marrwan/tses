from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

api_v1_patterns = [
    path('auth/', include('accounts.urls')),
    path('audit/', include('audit.urls')),
]

urlpatterns = [
    path('admin/', admin.site.urls),

    path('api/v1/', include(api_v1_patterns)),
    
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
]
