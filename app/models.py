# Legacy (2023). Nuevo en 2026: Account.uuid, modelo Operacion, lista MODELOS_GPT y clave más larga.
# El código sin marcar es el original; los bloques entre [NUEVO 2026] y [FIN NUEVO 2026] se añadieron o cambiaron en 2026.
# [NUEVO 2026]
import uuid

# [FIN NUEVO 2026]
from django.db import models
from django.contrib.auth.models import User

# [NUEVO 2026]
# Modelos de OpenAI que se pueden elegir en Configuración
MODELOS_GPT = (
    ('gpt-4o-mini', 'GPT-4o mini (barato)'),
    ('gpt-4.1-mini', 'GPT-4.1 mini'),
    ('gpt-4o', 'GPT-4o'),
    ('gpt-4.1', 'GPT-4.1'),
)

# [FIN NUEVO 2026]
class Account(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    # [NUEVO 2026]
    uuid = models.UUIDField(default=uuid.uuid4, editable=False)  # Nombre de la carpeta privada de PDFs del usuario
    # Resto de campos del modelo sin incluir email, Nombre y Apellidos
    rol = models.CharField(choices=(('cliente', 'Cliente'), ('administrador', 'Administrador')), max_length=20)
    direccion = models.CharField(max_length=100)
    ciudad = models.CharField(max_length=50)
    codigo_postal = models.CharField(max_length=10)
    telefono = models.CharField(max_length=20)
    estado = models.CharField(choices=(('activo', 'Activo'), ('inhabilitado', 'Inhabilitado'), ('cancelado', 'Cancelado')), default='activo', max_length=15)
    cupon_recarga = models.ForeignKey('CuponRecarga', null=True, on_delete=models.SET_NULL)
    # [NUEVO 2026]
    clave_openai = models.CharField(max_length=255, blank=True, default="")  # Nuevo campo para almacenar la clave de OpenAI
    modelo_gpt = models.CharField(choices=MODELOS_GPT, max_length=30, default='gpt-4o-mini')  # Nuevo campo para almacenar el modelo de GPT
    # [FIN NUEVO 2026]

class CuponRecarga(models.Model):
    codigo = models.CharField(max_length=20)
    tipo_codigo = models.CharField(choices=(('específico', 'Específico'), ('genérico', 'Genérico')), max_length=10)
    porcentaje_anadido = models.DecimalField(max_digits=5, decimal_places=2)
    estado = models.CharField(choices=(('activo', 'Activo'), ('inactivo', 'Inactivo')), max_length=10)

class Saldo(models.Model):
    account = models.OneToOneField(Account, on_delete=models.CASCADE, related_name='saldo_account', default=0.00)
    saldo_disponible = models.DecimalField(max_digits=10, decimal_places=2)

class Factura(models.Model):
    usuario = models.ForeignKey(Account, on_delete=models.CASCADE)
    razon_social = models.CharField(max_length=100)
    base_imponible = models.DecimalField(max_digits=10, decimal_places=4)
    total_pagar = models.DecimalField(max_digits=10, decimal_places=4)
    fecha_factura = models.DateTimeField()
    estado = models.CharField(choices=(('Enviada', 'Enviada'), ('Pendiente de Envío', 'Pendiente de Envío'), ('Problema', 'Problema')), max_length=20)

class RecargasSaldo(models.Model):
    importe = models.DecimalField(max_digits=10, decimal_places=4)
    fecha_recarga = models.DateTimeField()
    usuario = models.ForeignKey(Account, on_delete=models.CASCADE)
    # [NUEVO 2026]
    cupon_recarga = models.ForeignKey(CuponRecarga, null=True, on_delete=models.SET_NULL)

class Operacion(models.Model):
    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name='operaciones')
    nombre_operacion = models.CharField(max_length=100)
    importe_pagado = models.DecimalField(max_digits=10, decimal_places=4)
    beneficio_operacion = models.DecimalField(max_digits=10, decimal_places=4)
    fecha = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.nombre_operacion} ({self.importe_pagado} €)"
    # [FIN NUEVO 2026]
