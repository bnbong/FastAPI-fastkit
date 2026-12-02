# Vorlagen verwenden

FastAPI-fastkit bietet vorgefertigte Projektvorlagen, mit denen Sie schnell mit verschiedenen Tech-Stacks starten können.

## Verfügbare Vorlagen

Prüfen Sie die verfügbaren Vorlagen mit dem Befehl `list-templates`:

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

## Beschreibungen der Vorlagen

### 1. `fastapi-hello`

**Kleinste FastAPI-App**

- Eine `main.py` mit drei Endpunkten: `GET /` (optionaler Query-Parameter `name`), `POST /items` (speichert das Element im Speicher, liefert 201), `GET /items/{item_id}` (404, wenn es fehlt)
- Ein pydantic-Modell, eine Testdatei, kein Settings-Modul
- Die erste Vorlage, die Sie als FastAPI-Einsteiger erzeugen sollten

### 2. `fastapi-default`

**Einfaches FastAPI-Projekt**

- Grundlegende FastAPI-Einrichtung mit essenziellen Funktionen
- Itemverwaltung mit Mock-Daten
- Ideal zum Lernen und für einfache APIs
- Enthält grundlegende CRUD-Operationen

**Am besten für:**

- FastAPI-Einsteiger
- Einfache Web-APIs
- Lernen und Prototyping

### 3. `fastapi-custom-response`

**Asynchrone Item-Management-API mit benutzerdefiniertem Antwortsystem**

- Benutzerdefinierte Antwortmodelle und Formatierung
- Erweiterte Fehlerbehandlung
- Unterstützung für Paginierung
- Benutzerdefinierte HTTP-Statuscodes und Antworten

**Am besten für:**

- APIs, die bestimmte Antwortformate benötigen
- Erweiterte Anforderungen an die Fehlerbehandlung
- Benutzerdefinierte Geschäftslogik in Antworten

### 4. `fastapi-empty`

**Minimales FastAPI-Projekt**

- Absolute Minimal-Einrichtung von FastAPI
- Keine vorgefertigten Funktionen
- Leere Leinwand für individuelle Entwicklung

**Am besten für:**

- Bei Null beginnen
- Minimale Abhängigkeiten
- Spezielle Architekturanforderungen

## Ein Projekt aus einer Vorlage erstellen

Verwenden Sie den Befehl `startdemo`, um ein Projekt aus einer Vorlage zu erstellen:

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

## Funktionsvergleich der Vorlagen

| Funktion | Hello | Default | Custom Response | Empty |
| --------- | --------- | --------- | --------- | --------- |
| **FastAPI-Basis** | ✅ | ✅ | ✅ | ✅ |
| **Mock-Daten** | ❌ | ✅ | ✅ | ❌ |
| **Async-Unterstützung** | Basis | Basis | ✅ | ❌ |
| **Benutzerdefinierte Antworten** | ❌ | ❌ | ✅ | ❌ |
| **Docker** | ❌ | ❌ | ❌ | ❌ |
| **Datenbank** | Keine | Mock | Mock | Keine |
| **ORM** | ❌ | ❌ | ❌ | ❌ |
| **Migrationen** | ❌ | ❌ | ❌ | ❌ |
| **Testen** | ✅ | ✅ | ✅ | ❌ |
| **Am besten für** | Einstieg | Lernen | Benutzerdefinierte APIs | Individuelles |

## Vorlagenspezifische Einrichtung

### `fastapi-sqlmodel` verwenden

`fastapi-sqlmodel` funktioniert mit SQLite, PostgreSQL oder MySQL über eine einzige `DATABASE_URL`.

### `fastapi-custom-response` verwenden

Diese Vorlage enthält fortgeschrittene Antwortbehandlung:

1. **Benutzerdefinierte Antwortmodelle:**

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

2. **Erweiterte Fehlerbehandlung:**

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

## Projektstruktur der Vorlagen

Jede Vorlage folgt einer konsistenten, aber angepassten Struktur:

### Struktur von `fastapi-default`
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

## Vorlagen anpassen

Nachdem Sie ein Projekt aus einer Vorlage erstellt haben, können Sie es anpassen:

### 1. Neue Routen hinzufügen

<div class="termy">

```console
$ fastkit addroute posts my-blog-api
$ fastkit addroute users my-blog-api
$ fastkit addroute comments my-blog-api
```

</div>

### 2. Konfiguration anpassen

Bearbeiten Sie `src/core/config.py` nach Ihren Bedürfnissen:

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "My Blog API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    # Database settings (for PostgreSQL templates)
    DATABASE_URL: str = "postgresql://user:password@localhost/dbname"

    # Security settings
    SECRET_KEY: str = "your-secret-key-here"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    class Config:
        env_file = ".env"

settings = Settings()
```

### 3. Umgebungsvariablen hinzufügen

Erstellen Sie eine `.env`-Datei im Projekt-Stammverzeichnis:

```env
# .env
PROJECT_NAME=My Blog API
VERSION=1.0.0
DEBUG=True

# Database (for PostgreSQL templates)
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/myblogdb

# Security
SECRET_KEY=your-super-secret-key-here
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

## Vorlagen testen

Jede Vorlage wird mit vorkonfigurierten Tests ausgeliefert:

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

## Entwicklungs-Workflow mit Vorlagen

### 1. Die passende Vorlage wählen

- **Lernen / einfache APIs**: `fastapi-hello`, `fastapi-default`
- **Benutzerdefinierte Antwortformate**: `fastapi-custom-response`
- **Datenbankanwendungen**: `fastapi-sqlmodel`
- **Eigene Architektur**: `fastapi-empty`

### 2. Erstellen und Einrichten

<div class="termy">

```console
$ fastkit startdemo
# Follow the prompts
$ cd your-project
$ source .venv/bin/activate
```

</div>

### 3. Entwicklung

<div class="termy">

```console
# Start development server
$ fastkit runserver

# Tests ausführen
$ python -m pytest

# Neue Funktionen hinzufügen
$ fastkit addroute new-resource your-project
```

</div>

### 4. Deployment

Für die Produktionsvorlagen (`fastapi-sqlmodel`):

<div class="termy">

```console
# Build for production
$ docker build -t your-app .
```

</div>

## Best Practices

### 1. Vorlagen mit Bedacht wählen

- Beginnen Sie mit einfacheren Vorlagen zum Lernen
- Nutzen Sie Datenbankvorlagen für datengetriebene Apps
- Verwenden Sie für Produktionsdeployments eine Vorlage mit `Dockerfile` (`fastapi-sqlmodel`, `fastapi-auth-jwt`, `fastapi-llm-agent`) oder wählen Sie Docker in `init`

### 2. Umgebungsverwaltung

- Verwenden Sie immer `.env`-Dateien für die Konfiguration
- Committen Sie niemals sensible Daten in die Versionsverwaltung
- Nutzen Sie unterschiedliche Umgebungen für Entwicklung/Produktion

### 3. Anpassungsstrategie

- Fügen Sie neue Routen mit `fastkit addroute` hinzu
- Passen Sie vorhandenen Code an Ihre Geschäftslogik an
- Halten Sie die Projektstruktur übersichtlich

### 4. Testen

- Führen Sie Tests während der Entwicklung regelmäßig aus
- Ergänzen Sie Tests für neu implementierte Funktionen
- Nutzen Sie die mitgelieferte Teststruktur als Leitfaden

## Fehlerbehebung

### Probleme mit der Datenbankverbindung (PostgreSQL-Vorlagen)

Wenn Sie keine Verbindung zu PostgreSQL herstellen können:

1. **Prüfen Sie, ob Docker läuft:**

   <div class="termy">
   ```console
   $ docker ps
   ```
   </div>

2. **Umgebungsvariablen prüfen:**

   ```env
   DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/dbname
   ```

### Fehlgeschlagene Docker-Builds

Wenn der Docker-Build fehlschlägt:

1. **Syntax des Dockerfile prüfen**
2. **Sicherstellen, dass alle Dateien vorhanden sind**
3. **Prüfen, ob der Docker-Daemon läuft**

### Fehlende Abhängigkeiten

Wenn Sie Import-Fehler erhalten:

1. **Aktivieren Sie die virtuelle Umgebung:**
   <div class="termy">
   ```console
   $ source .venv/bin/activate
   ```
   </div>

2. **Abhängigkeiten installieren:**
   <div class="termy">
   ```console
   $ pip install -r requirements.txt
   ```
   </div>

## Nächste Schritte

Jetzt, da Sie die Vorlagen verstehen:

1. **[Ihr erstes Projekt](../tutorial/first-project.md)**: bauen Sie eine vollständige Anwendung
2. **[Routen hinzufügen](adding-routes.md)**: erweitern Sie Ihr vorlagenbasiertes Projekt
3. **[CLI-Referenz](cli-reference.md)**: meistern Sie alle verfügbaren Befehle

!!! tip "Tipps zu Vorlagen"
    - Vorlagen sind hervorragende Ausgangspunkte, keine fertigen Lösungen
    - Passen Sie Vorlagen an Ihre spezifischen Anforderungen an
    - Studieren Sie den Code der Vorlagen, um FastAPI-Best-Practices zu lernen
    - Nutzen Sie Versionsverwaltung, um Ihre Anpassungen nachzuhalten
