# Legacy (2023). Nuevo en 2026: la clave de OpenAI ya no se devuelve a la página y la lista de modelos sale de MODELOS_GPT.
# El código sin marcar es el original; los bloques entre [NUEVO 2026] y [FIN NUEVO 2026] se añadieron o cambiaron en 2026.
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import logout
from django.contrib.auth.models import User
from app.models import Account

# Menú onboarding (Elementos a cargar)
@login_required
def elements(request):
    if request.user.is_authenticated:
        saldo_disponible = request.user.account.saldo.saldo_disponible
        nombre_completo = request.user.account.user.first_name
    else:
        saldo_disponible = "No tienes un duro"
    return {'saldo_disponible': saldo_disponible, 'nombre_completo': nombre_completo}

@login_required(login_url='/account/login/')
def onboarding(request):
    return render(request, 'onboarding.html')

@login_required(login_url='/account/login/')
def configuration_cuenta(request):
    # Obtener el objeto Account asociado al usuario autenticado
    account = Account.objects.get(user=request.user)

    if request.method == 'POST':
        # Si se envió el formulario y es una solicitud POST, procesar los datos recibidos
        modelo_gpt = request.POST.get('modelo_gpt')
        # [NUEVO 2026]
        clave_openai = (request.POST.get('clave_openai') or '').strip()

        # Actualizar los campos en el objeto Account
        account.modelo_gpt = modelo_gpt
        # [NUEVO 2026]
        if clave_openai:  # Si se deja vacío se mantiene la clave guardada
            account.clave_openai = clave_openai
        # [FIN NUEVO 2026]

        # Guardar los cambios en la base de datos
        account.save()

        # Redireccionar a una página de éxito o a otra vista si es necesario
        return redirect('app/onboarding')

    # Si es una solicitud GET, mostrar el formulario con los datos actuales
    modelo_gpt = account.modelo_gpt
    # [NUEVO 2026]
    # No se devuelve la clave a la página: solo si hay una guardada y sus últimos caracteres
    clave = account.clave_openai or ''
    clave_guardada = f"…{clave[-4:]}" if clave else ''
    from app.models import MODELOS_GPT
    # [FIN NUEVO 2026]

    # [NUEVO 2026]
    return render(request, 'configuration_account.html', {'modelo_gpt': modelo_gpt, 'clave_guardada': clave_guardada, 'modelos': MODELOS_GPT})

def logout_view(request):
    logout(request)
    return redirect('login')