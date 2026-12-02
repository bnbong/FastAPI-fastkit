# Usar plantillas

FastAPI-fastkit ofrece plantillas de proyecto ya preparadas para que puedas empezar rápido con distintas pilas tecnológicas.

## Plantillas disponibles

Consulta las plantillas disponibles con el comando `list-templates`:

<div class="termy">

```console
$ fastkit list-templates
                              Available Templates
┌───────────────────────────┬──────────────────────────────────────────────────┐
│fastapi-hello              │ Smallest FastAPI app: three endpoints, one model,│
│                           │ their tests                                      │
│fastapi-empty              │ Minimal FastAPI Template                         │
│fastapi-single-module      │ FastAPI Single Module Template                   │
│fastapi-default            │ Simple FastAPI Project                           │
│fastapi-domain-starter     │ FastAPI Domain Starter                           │
│fastapi-custom-response    │ Async Item Management API with Custom Response   │
│                           │ System                                           │
│fastapi-auth-jwt           │ FastAPI JWT Authentication                       │
│fastapi-sqlmodel           │ FastAPI SQLModel                                 │
│fastapi-mcp                │ FastAPI MCP Project                              │
│fastapi-llm-agent          │ FastAPI LLM Agent                                │
└───────────────────────────┴──────────────────────────────────────────────────┘
```

</div>

## Descripción de las plantillas

### 1. `fastapi-hello`

**La app FastAPI más pequeña**

- Un `main.py` con tres endpoints: `GET /` (parámetro de consulta opcional `name`), `POST /items` (guarda el elemento en memoria y devuelve 201), `GET /items/{item_id}` (404 si no existe)
- Un modelo pydantic, un archivo de pruebas y ningún módulo de settings
- La primera plantilla que conviene generar si eres nuevo en FastAPI

### 2. `fastapi-default`

**Proyecto FastAPI simple**

- Configuración básica de FastAPI con lo esencial
- Gestión de items con datos mock
- Perfecto para aprender y APIs simples
- Incluye operaciones CRUD básicas

**Ideal para:**

- Principiantes en FastAPI
- APIs web simples
- Aprendizaje y prototipado

### 3. `fastapi-custom-response`

**API de gestión de items async con sistema de respuesta personalizada**

- Modelos y formato de respuesta personalizados
- Manejo avanzado de errores
- Soporte de paginación
- Códigos de estado HTTP y respuestas personalizadas

**Ideal para:**

- APIs que requieren formatos de respuesta específicos
- Necesidades avanzadas de manejo de errores
- Lógica de negocio personalizada en las respuestas

### 4. `fastapi-empty`

**Proyecto FastAPI mínimo**

- Configuración mínima de FastAPI
- Sin funciones añadidas de antemano
- Lienzo en blanco para desarrollo personalizado

**Ideal para:**

- Empezar desde cero
- Dependencias mínimas
- Requisitos de arquitectura personalizada

## Crear un proyecto desde una plantilla

Usa el comando `startdemo` para crear un proyecto a partir de una plantilla:

<div class="termy">

```console
$ fastkit startdemo
Enter the project name: my-blog-api
Enter the author name: John Doe
Enter the author email: john@example.com
Enter the project description: Blog API

Available Templates:
           fastapi-default
┌─────────────┬──────────────────────┐
│ Description │ Simple FastAPI       │
│             │ Project              │
│ Stack       │ FastAPI, Uvicorn     │
│ Database    │ Mock Data            │
│ Features    │ Basic CRUD           │
└─────────────┴──────────────────────┘

Select template (fastapi-hello, fastapi-default, fastapi-custom-response, fastapi-empty): fastapi-default

           Project Information
┌──────────────┬─────────────────────┐
│ Project Name │ my-blog-api         │
│ Author       │ John Doe            │
│ Author Email │ john@example.com    │
│ Description  │ Blog API            │
└──────────────┴─────────────────────┘

       Template Dependencies
┌──────────────┬───────────────────┐
│ Dependency 1 │ fastapi           │
│ Dependency 2 │ uvicorn           │
│ Dependency 3 │ pydantic          │
│ Dependency 4 │ pydantic-settings │
│ Dependency 5 │ python-dotenv     │
└──────────────┴───────────────────┘

Available Package Managers:
                   Package Managers
┌────────┬────────────────────────────────────────────┐
│ PIP    │ Standard Python package manager            │
│ UV     │ Fast Python package manager                │
│ PDM    │ Modern Python dependency management        │
│ POETRY │ Python dependency management and packaging │
└────────┴────────────────────────────────────────────┘

Select package manager (pip, uv, pdm, poetry) [uv]: uv
Do you want to proceed with project creation? [y/N]: y

✨ FastAPI project 'my-blog-api' from 'fastapi-default' has been created successfully!
```

</div>

## Comparación de funcionalidades de las plantillas

| Funcionalidad | Hello | Default | Custom Response | Empty |
| --------- | --------- | --------- | --------- | --------- |
| **FastAPI básico** | ✅ | ✅ | ✅ | ✅ |
| **Datos mock** | ❌ | ✅ | ✅ | ❌ |
| **Soporte async** | Básico | Básico | ✅ | ❌ |
| **Respuestas personalizadas** | ❌ | ❌ | ✅ | ❌ |
| **Docker** | ❌ | ❌ | ❌ | ❌ |
| **Base de datos** | Ninguna | Mock | Mock | Ninguna |
| **ORM** | ❌ | ❌ | ❌ | ❌ |
| **Migraciones** | ❌ | ❌ | ❌ | ❌ |
| **Pruebas** | ✅ | ✅ | ✅ | ❌ |
| **Ideal para** | Primer paso | Aprendizaje | APIs personalizadas | Personalizado |

## Configuración específica por plantilla

### Usar `fastapi-sqlmodel`

`fastapi-sqlmodel` funciona con SQLite, PostgreSQL o MySQL mediante una sola `DATABASE_URL`.

### Usar `fastapi-custom-response`

Esta plantilla incluye un manejo avanzado de respuestas:

1. **Modelos de respuesta personalizados:**

```python
from src.helper.pagination import PaginatedResponse
from src.schemas.base import StandardResponse

@router.get("/", response_model=PaginatedResponse[Item])
def read_items(skip: int = 0, limit: int = 10):
    items = items_crud.get_multi(skip=skip, limit=limit)
    total = items_crud.count()

    return PaginatedResponse(
        data=items,
        total=total,
        page=skip // limit + 1,
        pages=(total + limit - 1) // limit
    )

@router.post("/", response_model=StandardResponse[Item])
def create_item(item: ItemCreate):
    new_item = items_crud.create(item)
    return StandardResponse(
        data=new_item,
        message="Item created successfully",
        status_code=201
    )
```

2. **Manejo mejorado de errores:**

```python
from src.helper.exceptions import ItemNotFoundError, ValidationError

@router.get("/{item_id}", response_model=StandardResponse[Item])
def read_item(item_id: int):
    try:
        item = items_crud.get(item_id)
        return StandardResponse(data=item)
    except ItemNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=f"Item with id {item_id} not found"
        )
```

## Estructura de proyecto de las plantillas

Cada plantilla sigue una estructura consistente pero personalizada:

### Estructura de `fastapi-default`
```
my-project/
├── src/
│   ├── main.py
│   ├── core/config.py
│   ├── api/
│   │   ├── api.py
│   │   └── routes/items.py
│   ├── crud/items.py
│   ├── schemas/items.py
│   └── mocks/mock_items.json
├── tests/
├── scripts/
└── requirements.txt
```

## Personalizar las plantillas

Tras crear un proyecto desde una plantilla, puedes personalizarlo:

### 1. Añadir rutas nuevas

<div class="termy">

```console
$ fastkit addroute posts my-blog-api
$ fastkit addroute users my-blog-api
$ fastkit addroute comments my-blog-api
```

</div>

### 2. Modificar la configuración

Edita `src/core/config.py` según tus necesidades:

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "My Blog API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    # Configuración de base de datos (para plantillas PostgreSQL)
    DATABASE_URL: str = "postgresql://user:password@localhost/dbname"

    # Configuración de seguridad
    SECRET_KEY: str = "your-secret-key-here"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    class Config:
        env_file = ".env"

settings = Settings()
```

### 3. Añadir variables de entorno

Crea un archivo `.env` en la raíz del proyecto:

```env
# .env
PROJECT_NAME=My Blog API
VERSION=1.0.0
DEBUG=True

# Base de datos (para plantillas PostgreSQL)
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/myblogdb

# Seguridad
SECRET_KEY=your-super-secret-key-here
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

## Probar las plantillas

Cada plantilla viene con pruebas preconfiguradas:

<div class="termy">

```console
$ cd my-blog-api
$ source .venv/bin/activate
$ python -m pytest

======================== test session starts ========================
tests/test_items.py::test_create_item PASSED
tests/test_items.py::test_read_items PASSED
tests/test_items.py::test_read_item PASSED
tests/test_items.py::test_update_item PASSED
tests/test_items.py::test_delete_item PASSED
======================== 5 passed in 0.23s ========================
```

</div>

## Flujo de trabajo con plantillas

### 1. Elegir la plantilla adecuada

- **Aprendizaje / APIs simples**: `fastapi-hello`, `fastapi-default`
- **Formatos de respuesta personalizados**: `fastapi-custom-response`
- **Aplicaciones con base de datos**: `fastapi-sqlmodel`
- **Arquitectura personalizada**: `fastapi-empty`

### 2. Crear y preparar

<div class="termy">

```console
$ fastkit startdemo
# Sigue los prompts
$ cd your-project
$ source .venv/bin/activate
```

</div>

### 3. Desarrollo

<div class="termy">

```console
# Arrancar el servidor de desarrollo
$ fastkit runserver

# Ejecutar pruebas
$ python -m pytest

# Añadir nuevas funcionalidades
$ fastkit addroute new-resource your-project
```

</div>

### 4. Despliegue

Para plantillas de producción (`fastapi-sqlmodel`):

<div class="termy">

```console
# Build para producción
$ docker build -t your-app .
```

</div>

## Buenas prácticas

### 1. Elegir plantillas con cabeza

- Empieza con plantillas más simples para aprender
- Usa plantillas con base de datos para apps basadas en datos
- Para despliegues a producción, usa una plantilla que incluya `Dockerfile` (`fastapi-sqlmodel`, `fastapi-auth-jwt`, `fastapi-llm-agent`) o selecciona Docker en `init`

### 2. Gestión del entorno

- Usa siempre archivos `.env` para la configuración
- Nunca comitees datos sensibles al control de versiones
- Usa entornos distintos para desarrollo / producción

### 3. Estrategia de personalización

- Añade rutas nuevas con `fastkit addroute`
- Modifica el código existente para adaptarlo a tu lógica de negocio
- Mantén la estructura del proyecto ordenada

### 4. Pruebas

- Ejecuta las pruebas regularmente durante el desarrollo
- Añade pruebas para cada funcionalidad nueva
- Usa la estructura de pruebas incluida como guía

## Solución de problemas

### Problemas de conexión a base de datos (plantillas PostgreSQL)

Si no puedes conectarte a PostgreSQL:

1. **Comprueba que Docker está corriendo:**

   <div class="termy">
   ```console
   $ docker ps
   ```
   </div>

2. **Revisa las variables de entorno:**

   ```env
   DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/dbname
   ```

### Fallos al construir la imagen Docker

Si falla el build de Docker:

1. **Comprueba la sintaxis del Dockerfile**
2. **Verifica que todos los archivos están presentes**
3. **Comprueba que el daemon de Docker está corriendo**

### Dependencias faltantes

Si recibes errores de import:

1. **Activa el entorno virtual:**
   <div class="termy">
   ```console
   $ source .venv/bin/activate
   ```
   </div>

2. **Instala las dependencias:**
   <div class="termy">
   ```console
   $ pip install -r requirements.txt
   ```
   </div>

## Próximos pasos

Ahora que entiendes las plantillas:

1. **[Tu primer proyecto](../tutorial/first-project.md)**: Construye una aplicación completa
2. **[Añadir rutas](adding-routes.md)**: Amplía tu proyecto basado en plantilla
3. **[Referencia de la CLI](cli-reference.md)**: Domina todos los comandos disponibles

!!! tip "Consejos sobre plantillas"
    - Las plantillas son excelentes puntos de partida, no soluciones finales
    - Personaliza las plantillas según tus requisitos específicos
    - Lee el código de las plantillas para aprender buenas prácticas de FastAPI
    - Usa el control de versiones para rastrear tus personalizaciones
