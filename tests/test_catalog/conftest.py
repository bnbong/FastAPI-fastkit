# --------------------------------------------------------------------------
# Shared fixtures for the catalog tests.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json

import pytest

from fastapi_fastkit.catalog.loader import GUIDE_KEYS


def _guide_table() -> str:
    """A ``[guide]`` table with every key; placeholders where allowed."""
    lines = ["[guide]"]
    for key, placeholders in GUIDE_KEYS.items():
        text = f"{key} text" + "".join(f" {{{name}}}" for name in placeholders)
        lines.append(f"{key} = {json.dumps(text)}")
    return "\n".join(lines) + "\n"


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
read_first = "Read `main.py`."
extend = "Copy an endpoint."
template = "fastapi-hello"
asks_database = false
concepts = ["testing"]

[[levels]]
id = "prod"
label = "Production"
description = "Production level"
read_first = "Read `src/main.py`."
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
read_first = "Read `main.py`."
addroute = false

[[templates]]
id = "fastapi-default"
kind = "level"
description = "Default"
read_first = "Read `src/main.py`."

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
  guide = "SQLite guide."
  docs = "https://sqlite.org/"

  [[axes.options]]
  id = "Mongo"
  runtime = ["pymongo"]
  guide = "Mongo guide."
  docs = "https://pymongo.readthedocs.io/"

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
  guide = "Users guide."
  docs = "https://fastapi-users.github.io/"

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
  guide = "Basic guide."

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
  guide = "Limits guide."
  docs = "https://limits.readthedocs.io/"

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
  guide = "Docker guide."
  docs = "https://docs.docker.com/"

  [[axes.options]]
  id = "compose"
  guide = "Compose guide."
  docs = "https://docs.docker.com/compose/"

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

""" + _guide_table()


@pytest.fixture
def minimal_catalog_text() -> str:
    """TOML text of :data:`MINIMAL_CATALOG`."""
    return MINIMAL_CATALOG
