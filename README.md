# Writelify (antes ContentFlash)

Plataforma SaaS en Django para generar contenido con IA (OpenAI + LangChain) a partir de PDFs, de URLs o de los resultados de Google (SERP). Cada usuario guarda su propia clave de OpenAI y paga por uso con un saldo.

> La herramienta "desde Google SERP" ya no está disponible: dependía de SerpAPI, que se ha retirado. Su código se mantiene como referencia.

## Tecnologías

- **Backend:** Python, Django 5.2
- **Base de datos:** PostgreSQL (en Docker, con Adminer para verla)
- **IA:** LangChain 0.3, OpenAI, FAISS
- **Scraping y documentos:** trafilatura, BeautifulSoup, pypdf

## Requisitos

- Python 3.10 a 3.13 (probado con 3.12 y 3.13)
- Docker Desktop con Docker Compose, o un PostgreSQL propio
- Git
- Una clave de API de OpenAI para usar las herramientas de generación

## Cómo montarlo en local

### 1. Clonar el repositorio

```bash
git clone https://github.com/JorgeHudsonDev/Writelify-SaaS-Platform.git
cd Writelify-SaaS-Platform
```

### 2. Crear el archivo `.env`

Copia la plantilla y rellena los valores (ver [Variables del `.env`](#variables-del-env)).

```bash
cp .env.example .env            # Linux / macOS
copy .env.example .env          # Windows (cmd o PowerShell)
```

Como mínimo cambia `DJANGO_SECRET_KEY` y `POSTGRES_PASSWORD`. El `.env` está en `.gitignore` y no se sube nunca al repositorio.

### 3. Levantar PostgreSQL con Docker Compose

```bash
docker compose up -d
```

Arranca dos contenedores: `writelify-db` (PostgreSQL en el puerto 5432) y `writelify-adminer` (Adminer en http://localhost:8080). Los dos leen el usuario, la contraseña y el nombre de la base de datos del `.env`.

Para ver la base de datos en Adminer usa: Sistema *PostgreSQL*, Servidor `db`, y el usuario, la contraseña y la base de datos de tu `.env`.

> Si prefieres tu propio PostgreSQL, sáltate este paso y ajusta `POSTGRES_HOST` y `POSTGRES_PORT` en el `.env`.

### 4. Crear el entorno virtual e instalar dependencias

```bash
python -m venv venv

# Activar el entorno
source venv/bin/activate        # Linux / macOS
venv\Scripts\activate           # Windows

pip install -r requirements.txt
```

### 5. Crear las tablas y el superusuario

```bash
python manage.py migrate
python manage.py createsuperuser
```

### 6. Arrancar el servidor

```bash
python manage.py runserver
```

Abre http://localhost:8000.

### 7. Probar la aplicación

1. Regístrate en http://localhost:8000/account/registro/ e inicia sesión.
2. En **Configuración**, guarda tu clave de OpenAI y elige el modelo GPT.
3. El saldo de una cuenta nueva es 0. Entra en http://localhost:8000/admin/ con el superusuario, abre **Saldos** y súbelo (por ejemplo a 5).
4. Usa las herramientas "desde PDF" o "desde URL". Si algo falla, la página muestra el motivo en el cuadro de respuesta.

## Variables del `.env`

| Variable | Qué es |
|---|---|
| `DJANGO_SECRET_KEY` | Clave secreta de Django. Genera una con `python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"` |
| `DJANGO_DEBUG` | `True` en local, `False` en producción |
| `DJANGO_ALLOWED_HOSTS` | Dominios permitidos, separados por comas |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Base de datos (las usa también `compose.yml`) |
| `POSTGRES_HOST`, `POSTGRES_PORT` | Por defecto `localhost` y `5432` |
| `OPENAI_API_KEY`, `PRUEBA_PDF_PATH` | Solo para el script suelto `generarcontenido/prueba_from_pdf.py`. En la app, cada usuario guarda su propia clave en su cuenta |

## Problemas frecuentes

**En Windows sale `failed to find libmagic`.** Pasa si se instaló `python-magic` en lugar de `python-magic-bin`. Con el venv activado:

```bash
pip uninstall -y python-magic
pip install python-magic-bin
```

**`connection refused` al hacer `migrate`.** PostgreSQL no está arrancado. Comprueba con `docker compose ps` que `writelify-db` está en marcha y que el `.env` tiene los mismos datos con los que se creó el contenedor. Si cambiaste la contraseña después de crearlo, bórralo con `docker compose down -v` y vuelve a levantarlo (esto borra los datos de la base de datos).

**El puerto 5432 u 8080 ya está ocupado.** Cambia el puerto de la izquierda en `compose.yml` (por ejemplo `5433:5432`) y pon el mismo en `POSTGRES_PORT`.

## Qué es legacy y qué es nuevo

El proyecto original es de 2023 y se recuperó en 2026. En el código:

- Cada archivo empieza con un comentario que dice si es **legacy (2023)**, **nuevo** o **mixto**.
- En los archivos mixtos, el código sin marcar es el original y lo añadido en 2026 va entre `# [NUEVO 2026]` y `# [FIN NUEVO 2026]`. Si es una sola línea, solo lleva `# [NUEVO 2026]` encima.

| Parte | Estado |
|---|---|
| Modelos, vistas y lógica de IA (`app/`, `accounts/`, `generarcontenido/`) | Legacy, con arreglos de 2026 marcados |
| Migraciones 0001 a 0004 | Legacy |
| Migraciones 0005 y 0006, `app/admin.py` | Nuevo (2026) |
| Plantillas HTML y `base.css` | Rehechas en 2026 (diseño nuevo), con los mismos campos |
| `.env.example`, `.gitignore`, `requirements.txt`, `README.md` | Nuevo (2026) |
| Función "desde Google SERP" | Legacy, desactivada en 2026 |

Los cambios de 2026 fueron: sacar las claves del código a `.env`, actualizar a Django 5.2 y LangChain 0.3, completar lo que faltaba para arrancar (modelo `Operacion`, `uuid`, `MEDIA_ROOT`), mostrar los errores al usuario y el diseño nuevo.

## Estructura

```
├── accounts/            # Registro e inicio de sesión
├── app/                 # Proyecto Django: settings, modelos (cuentas, saldo, operaciones,
│                        # facturas, cupones), admin, plantillas base y estáticos
├── generarcontenido/    # Herramientas de generación y lógica de scraping e IA (utilidades.py)
├── compose.yml          # PostgreSQL + Adminer
├── .env.example         # Plantilla de variables de entorno
├── requirements.txt
└── manage.py
```
