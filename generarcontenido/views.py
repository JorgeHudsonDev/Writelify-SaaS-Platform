# Legacy (2023). Nuevo en 2026: mensajes de error para el usuario, respuestas JSON, reutilizar PDFs subidos, saldo con Decimal, SERP desactivado y llamadas síncronas envueltas con sync_to_async.
# El código sin marcar es el original; los bloques entre [NUEVO 2026] y [FIN NUEVO 2026] se añadieron o cambiaron en 2026.
from django.shortcuts import render
from django import forms
from django.http import JsonResponse, HttpResponse, HttpResponseNotAllowed
from django.core.cache import cache
from django.db import transaction
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from .utilidades import (preguntar_a_pdf, scraping_urls, preguntar_a_base_conocimiento, obtener_resultados_serp)
from django.contrib.auth.models import User
from django.contrib.auth import get_user
from django.conf import settings
from app.models import Account, Saldo, Operacion
from functools import wraps
from decimal import Decimal
from asgiref.sync import sync_to_async, async_to_sync
# [NUEVO 2026]
from langchain_core.prompts.chat import (
    ChatPromptTemplate,
    SystemMessagePromptTemplate,
    HumanMessagePromptTemplate,
)
import os
import asyncio
import itertools
import aiofiles
import re
import shutil
import glob
import json
import magic
# [NUEVO 2026]
import logging

def mensaje_error_openai(e):
    """Traduce los errores de OpenAI a un mensaje que se pueda mostrar al usuario."""
    import openai
    if isinstance(e, openai.AuthenticationError):
        return 'OpenAI rechaza la clave: revisa la clave guardada en Configuración.'
    if isinstance(e, openai.NotFoundError):
        return 'El modelo elegido no existe o tu cuenta no tiene acceso: elige otro en Configuración.'
    if isinstance(e, openai.RateLimitError):
        return 'OpenAI indica límite o falta de crédito en tu cuenta de OpenAI.'
    if isinstance(e, openai.APIError):
        return f'Error de OpenAI: {getattr(e, "message", e)}'
    return str(e) or 'Se produjo un error inesperado.'

class ErrorUsuario(Exception):
    """Error con un mensaje pensado para mostrarse al usuario."""
# [FIN NUEVO 2026]

class UploadPDFForm(forms.Form):
    # [NUEVO 2026]
    upload_pdf = forms.FileField(required=False)
    consulta = forms.CharField(required=False)

# Comprobar si tienes una clave API para usar las herramientas
@sync_to_async
def validar_api_openai(api_key):
    try:
        # [NUEVO 2026]
        if api_key and re.match(r'^sk-[A-Za-z0-9_\-]{20,}$', api_key.strip()):
            return True
        else:
            return False
    except Account.DoesNotExist:
        return False

# Comprobación de saldos y gestión de saldo
@sync_to_async
def verificar_saldo(account):
    saldo_obj = Saldo.objects.get(account=account)
    return saldo_obj.saldo_disponible

@sync_to_async
def cobrar_saldo_pdf(account, archivo):
    saldo = account.saldo_account
    tamano_mb = archivo.size / (1024 * 1024)  # Tamaño del archivo en MB
    tarifa = 0.005  # Tarifa por MB
    # [NUEVO 2026]
    monto = Decimal(str(round(tamano_mb * tarifa, 2)))
    saldo.saldo_disponible -= monto
    saldo.save()

@sync_to_async
def restar_saldo(account):
    # Get the saldo object synchronously (no need to use 'await' here)
    saldo_obj = Saldo.objects.get(account=account)
    saldo_actual = saldo_obj.saldo_disponible
    # [NUEVO 2026]
    nuevo_saldo = saldo_actual - Decimal('0.20')
    saldo_obj.saldo_disponible = nuevo_saldo
    saldo_obj.save()
    return nuevo_saldo

# Si algo falla restablecer saldo
@sync_to_async
def restablecer_saldo(account, saldo_inicial):
    restoresaldo = Saldo.objects.get(account=account)
    restoresaldo.saldo_disponible = saldo_inicial  # Asignar el valor inicial al saldo disponible
    restoresaldo.save()
    print("Tu saldo restablecido es: " + str(saldo_inicial))
    return 

def validar_tamano_archivo(archivo):
    max_tamano_archivo = 50 * 1024 * 1024  # 50 MB en bytes
    if archivo.size <= max_tamano_archivo:
        return True
    else:
        return False

def validar_capacidad_carpeta(account, archivo):
    max_capacidad_carpeta = 100 * 1024 * 1024  # 500 MB en bytes
    folder_path = os.path.join(settings.MEDIA_ROOT, f"{account.uuid}_pdfs")
    carpeta_actual = sum(
        os.path.getsize(os.path.join(folder_path, archivo))
        for archivo in os.listdir(folder_path)
        if os.path.isfile(os.path.join(folder_path, archivo))
    )
    nuevo_archivo = archivo.size if archivo else 0
    totalyarchivo = carpeta_actual + nuevo_archivo
    if totalyarchivo <= max_capacidad_carpeta:
        return True
    else:
        return False

@sync_to_async
def calcular_monto_cobro(archivo):
    tamano_mb = archivo.size / (1024 * 1024)  # Tamaño del archivo en MB
    tarifa = 0.0126  # Tarifa por MB
    return tamano_mb * tarifa

def get_account(view_func):
    @wraps(view_func)
    def wrapped_view(request, *args, **kwargs):
        user = get_user(request)
        if user.is_authenticated:
            # [NUEVO 2026]
            # Los usuarios creados con createsuperuser no tienen cuenta ni saldo: se crean aquí
            account, _ = Account.objects.get_or_create(user=user, defaults={'rol': 'administrador' if user.is_superuser else 'cliente'})
            Saldo.objects.get_or_create(account=account, defaults={'saldo_disponible': 0})
            user.account = account
            # [FIN NUEVO 2026]
            request.account = user.account
            # [NUEVO 2026]
            request.api_key = (user.account.clave_openai or '').strip()
            request.model_name = user.account.modelo_gpt
            request.saldo = request.user.account.saldo_account.saldo_disponible
            request.first_name = user.first_name
        else:
            request.account = None
            request.api_key = None
            request.model_name = None
            request.saldo = None
            request.first_name = None
        return view_func(request, *args, **kwargs)
    return wrapped_view

@get_account
@login_required(login_url='/account/login/')
@async_to_sync
async def generarcontenidofrompdfs(request):
    user = request.user
    account = request.account
    api_key = request.api_key
    model_name = request.model_name
    uuid = account.uuid
    folder_name = f"{uuid}_pdfs"
    folder_path = os.path.join(settings.MEDIA_ROOT, folder_name)
    os.makedirs(folder_path, exist_ok=True)

    def validar_archivo_pdf(archivo):
        # Validar tipo MIME del archivo (asegurarse de que sea un PDF)
        mime_type = magic.from_buffer(archivo.read(), mime=True)
        if mime_type != 'application/pdf':
            # [NUEVO 2026]
            raise ErrorUsuario("El archivo subido no es un PDF válido.")
        archivo.seek(0)  # Volver al principio del archivo

        # Validar el tamaño del archivo
        if not validar_tamano_archivo(archivo):
            # [NUEVO 2026]
            raise ErrorUsuario("El tamaño del archivo excede el límite permitido (50 MB).")

    async def procesar_archivo_pdf(saldo_disponible, uploaded_file):
        if not validar_capacidad_carpeta(account, uploaded_file):
            # [NUEVO 2026]
            raise ErrorUsuario("El tamaño de su carpeta no admite el archivo a subir.")

        validar_archivo_pdf(uploaded_file)

        monto_cobro = await calcular_monto_cobro(uploaded_file)

        if saldo_disponible < monto_cobro:
            # [NUEVO 2026]
            raise ErrorUsuario(f"Saldo insuficiente ({saldo_disponible} €) para subir el archivo. Recarga tu saldo.")

        file_path = os.path.join(folder_path, uploaded_file.name)
        with open(file_path, 'wb') as file:
            for chunk in uploaded_file.chunks():
                file.write(chunk)

        return file_path

    if request.method == 'POST':
        query = request.POST.get('consulta', '')
        saldo_disponible = request.saldo
        form = UploadPDFForm(request.POST, request.FILES)
        
        if form.is_valid():
            # [NUEVO 2026]
            uploaded = form.cleaned_data['upload_pdf']
            nuevo_archivo = False
            # [FIN NUEVO 2026]
            try:
                # Obtener api_key valida
                api_key_valida = await validar_api_openai(api_key)
                # Validar si la API es válida
                if not api_key_valida:
                    # [NUEVO 2026]
                    return JsonResponse({'error': 'Falta la clave de OpenAI o no tiene el formato correcto (debe empezar por "sk-"). Guárdala en Configuración.'})

                if uploaded:
                    file_path = await procesar_archivo_pdf(saldo_disponible, uploaded)
                    nuevo_archivo = True
                else:
                    # Usar un PDF que el usuario ya subió antes
                    nombre = os.path.basename(request.POST.get('selected_pdf', ''))
                    file_path = os.path.join(folder_path, nombre)
                    if not nombre or not os.path.isfile(file_path):
                        return JsonResponse({'error': 'Sube un PDF o elige uno de tus PDFs.'})

                chat_history = await sync_to_async(preguntar_a_pdf)(query=query, selected_pdf=file_path, claveapi=api_key, modelo=model_name)
                    # [FIN NUEVO 2026]
                chat_text = ""
                for entry in chat_history['chat_history']:
                    question = entry['query']
                    answer = entry['output']
                    chat_text += f"Pregunta: {question}\nRespuesta: {answer}\n\n"
                # [NUEVO 2026]
                if not nuevo_archivo:
                    return JsonResponse({'chat_text': chat_text})
                # [FIN NUEVO 2026]
                await cobrar_saldo_pdf(account, form.cleaned_data['upload_pdf'])  # Cobrar el saldo

                # Registrar la operación en la base de datos usando sync_to_async
                monto_cobro = await calcular_monto_cobro(form.cleaned_data['upload_pdf'])
                beneficio = monto_cobro - (0.001 * (form.cleaned_data['upload_pdf'].size / (1024 * 1024)))

                operacion = await sync_to_async(Operacion.objects.create)(
                    account=account,
                    nombre_operacion="Subida de Archivo PDF",
                    importe_pagado=monto_cobro,
                    beneficio_operacion=beneficio
                )

                # [NUEVO 2026]
                return JsonResponse({'chat_text': chat_text})

            except Exception as e:
                # [NUEVO 2026]
                # Si ocurre un error con un archivo nuevo, se eliminará el archivo
                if uploaded and nuevo_archivo:
                    file_path = os.path.join(folder_path, uploaded.name)
                    if os.path.exists(file_path):
                        os.remove(file_path)
                logging.exception("Error en generar contenido desde PDF")
                if isinstance(e, ErrorUsuario):
                    return JsonResponse({'error': str(e)})
                return JsonResponse({'error': mensaje_error_openai(e)})
        else:
            return JsonResponse({'error': 'Formulario no válido.'})
                # [FIN NUEVO 2026]

    else:
        form = UploadPDFForm()

    # [NUEVO 2026]
    pdf_files = [os.path.basename(p) for p in glob.glob(os.path.join(folder_path, '*.pdf'))]
    return render(request, 'generatefrompdf.html', {'pdf_files': pdf_files, 'form': form})

@get_account
@login_required(login_url='/account/login/')
@async_to_sync
async def generarcontenidofromurls(request):
    # Acceder a la cuenta del usuario con request.account
    account = request.account
    # Acceder a la clave API con request.api_key
    api_key = request.api_key
    # Acceder al nombre del modelo con request.model_name
    model_name = request.model_name

    # Capturar el saldo inicial del usuario antes de iniciar el proceso
    saldo_inicial = await verificar_saldo(account)

    if request.method == 'POST':
        query = request.POST.get('prompt', '')
        print(f"Preguntamos a las URLs: {query}")

        # Obtener las URLs y guardarlas en un array
        urls = []
        url_count = 1
        while True:
            url_key = 'url{}'.format(url_count)
            url_value = request.POST.get(url_key)
            if url_value:
                urls.append(url_value)
                url_count += 1
            else:
                break
        # Obtener api_key valida
        api_key_valida = await validar_api_openai(api_key)
        # Validar si la API es válida
        if not api_key_valida:
            # [NUEVO 2026]
            return JsonResponse({'error': 'Falta la clave de OpenAI o no tiene el formato correcto (debe empezar por "sk-"). Guárdala en Configuración.'})

        # Obtener los contenidos de la caché o realizar el scrapeo si no están en la caché
        cache_key = 'contenidos'
        contenidos = cache.get(cache_key)
        if contenidos is None or 'urls' not in contenidos or contenidos['urls'] != urls:
            # Restar saldo de scraping (0.10) si el usuario tiene suficiente saldo disponible
            if saldo_inicial >= 0.20:
                # Restar saldo y obtener el nuevo saldo
                nuevo_saldo = await restar_saldo(account)
                operacion = await sync_to_async(Operacion.objects.create)(
                    account=account,
                    nombre_operacion="Scraping de URLs",
                    importe_pagado=0.20,
                    beneficio_operacion=0.20
                )
            else:
                # [NUEVO 2026]
                return JsonResponse({'error': 'Saldo insuficiente para usar esta funcionalidad (se requiere un mínimo de 0,20 €).', 'saldo_actual': saldo_inicial})

            print("Se realiza el scrapeo de las URLs...")
            # [NUEVO 2026]
            contents = [c for c in await sync_to_async(scraping_urls)(urls) if c]
            if not contents:
                await restablecer_saldo(account, saldo_inicial)
                return JsonResponse({'error': 'No se pudo extraer texto de esas URLs. No se te ha cobrado.'})
            # [FIN NUEVO 2026]
            contenidos = {'urls': urls, 'data': contents}
            # Guardar los contenidos en la caché durante un tiempo determinado (por ejemplo, 1 hora)
            cache.set(cache_key, contenidos, timeout=3600)
        else:
            print("Se utiliza la información de la caché.")
            # No se realiza el scrapeo, por lo tanto, no se debe restar el saldo nuevamente
            nuevo_saldo = saldo_inicial

        # [NUEVO 2026]
        try:
            chat_history = await sync_to_async(preguntar_a_base_conocimiento)(query, contenidos['data'], api_key, model_name)
        except Exception as e:
            logging.exception("Error en generar contenido desde URLs")
            return JsonResponse({'error': mensaje_error_openai(e)})
        # [FIN NUEVO 2026]
        # Obtener el texto de la pregunta y la respuesta
        chat_text = ""
        for entry in chat_history['chat_history']:
            question = entry['query']
            answer = entry['output']
            chat_text += f"Pregunta: {question}\nRespuesta: {answer}\n\n"

        # Convertir chat_text a JSON y retornar como respuesta HTTP
        return JsonResponse({'chat_text': chat_text, 'nuevo_saldo': nuevo_saldo})

    return render(request, 'generatefromurl.html')

# [NUEVO 2026]
# La función de Google SERP dependía de SerpAPI y de ecommercetools, que ya no se usan.
# Se mantiene el código como referencia, pero la herramienta queda desactivada.
SERP_DISPONIBLE = False

# [FIN NUEVO 2026]
# Vista para generar contenido desde SERP
@get_account
@login_required(login_url='/account/login/')
@async_to_sync
async def generarcontenidofromserp(request):
    # Acceder a la cuenta del usuario con request.account
    account = request.account
    # Acceder a la clave API con request.api_key
    api_key = request.api_key
    # Acceder al nombre del modelo con request.model_name
    model_name = request.model_name

    # [NUEVO 2026]
    if not SERP_DISPONIBLE:
        if request.method == "POST":
            return JsonResponse({'error': 'Esta función ya no está disponible.'})
        return render(request, 'generatefromserp.html', {'no_disponible': True})

    # [FIN NUEVO 2026]
    saldo_suficiente = await verificar_saldo(account)
    print("Tu saldo inicial es: " + str(saldo_suficiente))
    
    if request.method == "POST":
        keyword = request.POST.get('keyword', '')
        query = request.POST.get('prompt', '')
        serp = request.POST.get('serp', '')

        serp_mappings = {
            "espana": "google.es",
            "portugal": "google.pt",
            "mexico": "google.com.mx",
            "argentina": "google.com.ar",
            "reino_unido": "google.co.uk",
            "alemania": "google.de",
            "francia": "google.fr"
        }
        serp_domain = serp_mappings.get(serp, '')

        try:
            # Obtener api_key valida
            api_key_valida = await validar_api_openai(api_key)

            # Obtener la palabra clave anteriormente utilizada almacenada en la sesión
            previous_keyword = request.session.get('previous_keyword')

            # Obtener la serp anteriormente utilizada almacenada en la sesión
            previous_serp = request.session.get('previous_serp')
            cache_key = 'contenidos'
            contenidos = cache.get(cache_key)
            # Verificar si la palabra clave actual es igual a la palabra clave anterior
            # y si la serp actual es igual a la serp anterior
            if contenidos is None or previous_keyword != keyword or previous_serp != serp:
                if round(saldo_suficiente, 2) >= 1.40 and api_key_valida:
                    try:
                        print("Se realiza el scrapeo de la SERP...")
                        # [NUEVO 2026]
                        contenidos = await sync_to_async(obtener_resultados_serp)(keyword, serp_domain)

                        cache.set(cache_key, contenidos, timeout=3600)

                        # Almacenar la keyword y la serp actuales en la sesión
                        request.session['previous_keyword'] = keyword
                        request.session['previous_serp'] = serp

                    except Exception as e:
                        # Error en el scrapeo de SERP
                        return JsonResponse({'error': f"Hubo un problema al Scrapear la SERP para la keyword: {keyword}"})
                else:
                    # Saldo insuficiente o clave de OpenAI no válida
                    if round(saldo_suficiente, 2) < 1.40:
                        return JsonResponse({'error': 'Saldo insuficiente. Por favor, recargue su cuenta.'})
                    elif not api_key_valida:
                        return JsonResponse({'error': 'Clave de OpenAI no válida.'})

            else:
                # Utilizar los contenidos almacenados en la caché
                print("Se utiliza la información de la caché.")

            # [NUEVO 2026]
            chat_history = await sync_to_async(preguntar_a_base_conocimiento)(query, contenidos, api_key, model_name)
            chat_text = ""
            if 'chat_history' in chat_history and isinstance(chat_history['chat_history'], list):
                for entry in chat_history['chat_history']:
                    question = entry['query']
                    answer = entry['output']
                    chat_text += f"Prompt: {question}\nRespuesta: {answer}\n\n"
            else:
                # Manejar el caso en el que chat_history no tenga el formato esperado
                return JsonResponse({'error': 'Se produjo un error. El historial de chat no tiene el formato esperado.'})
            
            saldo_nuevo = await verificar_saldo(account)
            print(saldo_nuevo)
            # Realizar la operación para obtener el monto restante
            monto_restante = saldo_suficiente - saldo_nuevo

            # Definir un valor predeterminado para nombre_operacion
            nombre_operacion = ""
            beneficio = 0.0

            # Calcular el beneficio y el nombre de la operación según el monto restante
            if round(monto_restante, 2) == 0.20:
                beneficio = 0.195
                nombre_operacion = "Scraping SERPs Custom Search"
            elif round(monto_restante, 2) == 0.40:
                beneficio = 0.40
                nombre_operacion = "Scraping SERP Ecommercetools"
            elif round(monto_restante, 2) == 1.40:
                beneficio = 0.40
                nombre_operacion = "Scraping SERP SERPAPI"

            # Verificar si se cumplió alguna de las condiciones
            if nombre_operacion and beneficio:
                # Registrar la operación en la base de datos
                operacion = await sync_to_async(Operacion.objects.create)(
                    account=account,
                    nombre_operacion=nombre_operacion,
                    importe_pagado=round(monto_restante, 2),
                    beneficio_operacion=beneficio,
                )
            # Convertir chat_text a JSON y retornar como respuesta HTTP
            return JsonResponse({'chat_text': chat_text})

        except Exception as e:
            # Restablecer el saldo del usuario al valor inicial
            await restablecer_saldo(account, saldo_suficiente)

            # Registrar el error para su posterior análisis o notificación
            print(f"Ocurrió un error: {str(e)}")

            # Retornar una respuesta de error
            return JsonResponse({'error': 'Se produjo un error. Por favor, inténtelo de nuevo.'})

    return render(request, 'generatefromserp.html')