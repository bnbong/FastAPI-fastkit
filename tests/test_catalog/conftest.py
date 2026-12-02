# --------------------------------------------------------------------------
# Shared fixtures for the catalog tests.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import pytest

#: The smallest catalog the loader accepts; tests break one thing at a time.
MINIMAL_CATALOG = """
schema_version = 1

[defaults]
level = "hello"
preset = "layered"
package_manager = "pip"
base_dependencies = ["fastapi"]

[[concepts]]
id = "testing"
title = "Testing"
url = "https://fastapi.tiangolo.com/tutorial/testing/"

[[levels]]
id = "hello"
label = "Hello"
description = "Hello level"
template = "fastapi-hello"
asks_database = false
concepts = ["testing"]

[[levels]]
id = "prod"
label = "Production"
description = "Production level"
preset = "layered"
asks_database = true

[levels.bundle]
database = "SQLite"
auth = "Users"
deployment = ["compose"]

[[presets]]
id = "layered"
template = "fastapi-default"
summary = "Layered"

[[templates]]
id = "fastapi-hello"
kind = "level"
description = "Hello"
concepts = ["testing"]

[[templates]]
id = "fastapi-default"
kind = "level"
description = "Default"

[[package_managers]]
id = "pip"
dependency_file = "requirements.txt"
executable = "pip"
description = "pip"

[[axes]]
id = "database"
label = "Database"
description = "Database"
section = "features"
multi = false
default = "None"

  [[axes.options]]
  id = "SQLite"
  runtime = ["aiosqlite"]
  tags = ["sql"]

  [[axes.options]]
  id = "Mongo"
  runtime = ["pymongo"]

  [[axes.options]]
  id = "None"
  none = true

[[axes]]
id = "auth"
label = "Auth"
description = "Auth"
section = "features"
multi = false
default = "None"

  [[axes.options]]
  id = "Users"
  summary = "Users"
  runtime = ["fastapi-users"]

  [[axes.options]]
  id = "None"
  none = true
  summary = "No auth"

[[axes]]
id = "testing"
label = "Testing"
description = "Testing"
section = "features"
multi = false
default = "Basic"

  [[axes.options]]
  id = "Basic"
  dev = ["pytest"]
  concepts = ["testing"]

  [[axes.options]]
  id = "None"
  none = true

[[axes]]
id = "utilities"
label = "Utilities"
description = "Utilities"
section = "features"
multi = true
default = "None"

  [[axes.options]]
  id = "CORS"
  built_in = true

  [[axes.options]]
  id = "Limits"
  runtime = ["limits"]

  [[axes.options]]
  id = "None"
  none = true

[[axes]]
id = "deployment"
label = "Deployment"
description = "Deployment"
section = "deployment"
multi = true
default = "None"

  [[axes.options]]
  id = "Docker"

  [[axes.options]]
  id = "compose"

  [[axes.options]]
  id = "None"
  none = true

[[rules]]
id = "users-need-sql"
kind = "requires"
when = { auth = "Users" }
require = { database = ["SQLite"] }
message = "Users needs {allowed}, but {selected} is selected."

[[rules]]
id = "compose-docker"
kind = "implies"
when = { deployment = "compose" }
add = { deployment = ["Docker"] }

[[rules]]
id = "tests-on-sqlite"
kind = "adds"
when = { testing = "*", database = ["Mongo"] }
dev = ["aiosqlite"]
runtime = ["mongomock"]

[[rules]]
id = "note-limits"
kind = "note"
when = { utilities = "*" }
message = "Limits are per process."
"""


@pytest.fixture
def minimal_catalog_text() -> str:
    """TOML text of :data:`MINIMAL_CATALOG`."""
    return MINIMAL_CATALOG
