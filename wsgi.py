"""Entry point for a production WSGI server (e.g. PythonAnywhere).

PythonAnywhere's own WSGI file imports `application` from here
(see README.md, "Deploy to PythonAnywhere").
"""
from app import create_app

application = create_app()
