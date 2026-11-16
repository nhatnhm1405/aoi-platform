"""Service layer: business rules.

Services receive repositories (never a raw `Session`) through their
constructor and raise `HTTPException` for rule violations.
"""
