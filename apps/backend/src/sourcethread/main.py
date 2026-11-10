"""Uvicorn entry point; validates configuration at process startup."""

from sourcethread.application import create_app

app = create_app()
