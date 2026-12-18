# Legacy (2023) con un cambio de 2026: se crea el saldo al registrarse.
# El código sin marcar es el original; los bloques entre [NUEVO 2026] y [FIN NUEVO 2026] se añadieron o cambiaron en 2026.
from django.shortcuts import render, redirect
from django.urls import reverse
from django.contrib.auth import authenticate, login as auth_login
from django.contrib.auth.models import User
from app import models, views
from django.utils import timezone
import re

def inicio_sesion(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('contraseña')

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return render(request, 'login.html', {'email_incorrecto': True})

        if not user.check_password(password):
            return render(request, 'login.html', {'contrasena_incorrecta': True})

        authenticated_user = authenticate(request, username=user.username, password=password)

        if authenticated_user is not None:
            auth_login(request, authenticated_user)
            # Actualizar campo last_login en la base de datos
            authenticated_user.last_login = timezone.now()
            authenticated_user.save()
            # Redireccionar a la URL de onboarding o a la página deseada
            return redirect('app/onboarding')  # Reemplaza 'app' con el nombre de tu aplicación
        else:
            # Usuario o contraseña incorrectos
            return render(request, 'login.html', {'error': 'Usuario o contraseña incorrectos'})
    else:
        return render(request, 'login.html')

def register(request):
    if request.method == 'POST':
        nombre = request.POST['id_nombre']
        apellidos = request.POST['id_apellidos']
        email = request.POST['email']
        contraseña = request.POST['contraseña']
        repetir_contraseña = request.POST['repetir_contraseña']

        # Verificar si el email ya está registrado
        if User.objects.filter(email=email).exists():
            email_existente = True
        else:
            email_existente = False

        # Validar que nombre y apellidos no sean cadenas vacías
        if not nombre.strip() or not apellidos.strip():
            campos_vacios = True
        else:
            campos_vacios = False

        # Validar que las contraseñas coinciden
        if contraseña != repetir_contraseña:
            contrasenas_no_coinciden = True
        else:
            contrasenas_no_coinciden = False

        # Validar que la contraseña cumple los requisitos
        regex_simbolo = re.compile(r'[!@#$%^&*()_+\-=[\]{};\\:\'"\\|,.<>/?]+')
        regex_mayuscula = re.compile(r'[A-Z]+')
        longitud_minima = 8

        if not (regex_simbolo.search(contraseña) and regex_mayuscula.search(contraseña) and len(contraseña) >= longitud_minima):
            contraseña_invalida = True
        else:
            contraseña_invalida = False

        # Comprobar todas las validaciones
        if email_existente or campos_vacios or contrasenas_no_coinciden or contraseña_invalida:
            # Renderizar el template con los datos necesarios y errores
            return render(request, 'registro.html', {
                'email_existente': email_existente,
                'campos_vacios': campos_vacios,
                'contrasenas_no_coinciden': contrasenas_no_coinciden,
                'contraseña_invalida': contraseña_invalida,
                # Resto de los datos que necesitas pasar al template
            })
        else:
            # Crear el usuario
            user = User.objects.create_user(username=email, email=email, password=contraseña)
            user.first_name = nombre
            user.last_name = apellidos
            user.save()

            account = models.Account(user=user, rol='cliente')
            account.save()
            # [NUEVO 2026]
            models.Saldo.objects.create(account=account, saldo_disponible=0)

            # Renderizar el template con el mensaje de éxito
            return render(request, 'registro.html', {
                'registro_exitoso': True,
                # Resto de los datos que necesitas pasar al template
            })
    else:
        # Si es una solicitud GET, simplemente renderiza el template
        return render(request, 'registro.html')