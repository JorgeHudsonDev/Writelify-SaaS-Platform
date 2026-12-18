# [NUEVO 2026] Archivo nuevo: registra los modelos en el admin de Django.
from django.contrib import admin

from .models import Account, CuponRecarga, Factura, Operacion, RecargasSaldo, Saldo


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ('user', 'rol', 'estado', 'modelo_gpt')
    exclude = ('clave_openai',)  # No mostrar la clave de OpenAI de los usuarios


@admin.register(Saldo)
class SaldoAdmin(admin.ModelAdmin):
    list_display = ('account', 'saldo_disponible')


@admin.register(Operacion)
class OperacionAdmin(admin.ModelAdmin):
    list_display = ('account', 'nombre_operacion', 'importe_pagado', 'fecha')


admin.site.register([CuponRecarga, Factura, RecargasSaldo])
