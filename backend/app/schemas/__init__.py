"""Schema layer: Pydantic/SQLModel classes for request and response bodies.

Schemas never import from `app.models`; table models import the shared
`*Base` classes from here.
"""
