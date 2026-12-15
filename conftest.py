"""Test-process setup.

api.main builds the app at import time and refuses to start
without API_KEY, so tests set a known key here, before any test
module imports the API. This only affects the pytest process.
"""

import os

os.environ["API_KEY"] = "test-api-key"
os.environ.pop("ALLOW_NO_AUTH", None)
