# Legacy (2023) con un cambio de 2026: nombre 'registro' en la URL.
# El código sin marcar es el original; los bloques entre [NUEVO 2026] y [FIN NUEVO 2026] se añadieron o cambiaron en 2026.
from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.inicio_sesion, name='login'),
    # [NUEVO 2026]
    path('registro/', views.register, name='registro')
]