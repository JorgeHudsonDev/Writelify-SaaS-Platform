# Legacy (2023): sin cambios.
from django.urls import path
from . import views

urlpatterns = [
    path('desde-pdfs/', views.generarcontenidofrompdfs, name='generatecontentfrompdf'),
    path('desde-urls/', views.generarcontenidofromurls, name='generatecontentfromurls'),
    path('desde-google-serp/', views.generarcontenidofromserp, name='generatecontentfromserp')

]