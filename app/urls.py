# Legacy (2023). Nuevo en 2026: la raíz / redirige al inicio.
# El código sin marcar es el original; los bloques entre [NUEVO 2026] y [FIN NUEVO 2026] se añadieron o cambiaron en 2026.
"""
URL configuration for app project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
# [NUEVO 2026]
from django.views.generic import RedirectView
from django.contrib.auth.decorators import login_required
from . import views

urlpatterns = [
    # [NUEVO 2026]
    path('', RedirectView.as_view(url='/onboarding/', permanent=False)),
    path('admin/', admin.site.urls),
    path('onboarding/', login_required(views.onboarding), name='app/onboarding'),
    path('configuration/', login_required(views.configuration_cuenta), name='app/configuration'),
    path('account/', include('accounts.urls')),
    path('generador-contenido/', include('generarcontenido.urls')),
    path('logout/', views.logout_view, name='logout')
]
