import uuid
from typing import cast

import pytest
from fastapi.encoders import jsonable_encoder
from pwdlib.hashers.bcrypt import BcryptHasher
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.core.errors import AppError
from app.core.security import verify_password
from app.models import User, UserRole, get_datetime_utc
from app.repositories.user import EmailTakenError, UserRepository
from app.schemas.user import UserCreate, UserUpdate
from tests.utils.user import create_random_user, user_service_for
from tests.utils.utils import random_email, random_lower_string


def error_code(error: AppError) -> str:
    return cast(dict[str, str], error.detail)["code"]


def new_user(email: str, role: str = "hr") -> UserCreate:
    return UserCreate.model_validate(
        {
            "email": email,
            "password": random_lower_string(),
            "full_name": "Test User",
            "role": role,
        }
    )


def test_create_user(db: Session) -> None:
    admin = create_random_user(db, role="admin")
    email = random_email()
    user = user_service_for(db).create_user(new_user(email), created_by=admin.id)
    assert user.email == email
    assert user.role == UserRole.hr
    assert user.full_name == "Test User"
    assert user.created_by == admin.id
    assert user.is_active is True
    assert user.password_hash.startswith("$argon2")


def test_create_admin(db: Session) -> None:
    user = user_service_for(db).create_user(new_user(random_email(), "admin"))
    assert user.role == UserRole.admin


def test_create_user_email_taken_ignores_case(db: Session) -> None:
    email = random_email()
    user_service_for(db).create_user(new_user(email))
    with pytest.raises(AppError) as error:
        user_service_for(db).create_user(new_user(email.upper()))
    assert error.value.status_code == 409
    assert error_code(error.value) == "EMAIL_TAKEN"


def test_create_user_reuses_email_of_deactivated_user(db: Session) -> None:
    email = random_email()
    old = user_service_for(db).create_user(new_user(email))
    old.deleted_at = get_datetime_utc()
    UserRepository(db).save(old)
    user = user_service_for(db).create_user(new_user(email))
    assert user.id != old.id
    assert user.is_active


def test_create_user_lost_race_is_email_taken(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The unique index catches an insert that passed the check too late."""
    email = random_email()
    user_service_for(db).create_user(new_user(email))
    monkeypatch.setattr(UserRepository, "get_active_by_email", lambda _, __: None)
    with pytest.raises(AppError) as error:
        user_service_for(db).create_user(new_user(email))
    assert error_code(error.value) == "EMAIL_TAKEN"
    # The session is usable again after the rollback
    assert user_service_for(db).get_user_by_email(email)


def test_repository_save_other_integrity_error_is_raised(db: Session) -> None:
    user = User(
        email=random_email(),
        password_hash="x",
        full_name="Test User",
        role=UserRole.hr,
        created_by=uuid.uuid4(),  # no such user: the foreign key fails
    )
    with pytest.raises(IntegrityError) as error:
        UserRepository(db).save(user)
    assert not isinstance(error.value, EmailTakenError)


def test_update_user(db: Session) -> None:
    admin = create_random_user(db, role="admin")
    user = create_random_user(db)
    new_password = random_lower_string()
    updated = user_service_for(db).update_user(
        user.id,
        UserUpdate(full_name="  New Name  ", role="admin", password=new_password),
        admin=admin,
    )
    assert updated.full_name == "New Name"
    assert updated.role == UserRole.admin
    assert updated.updated_by == admin.id
    verified, _ = verify_password(new_password, updated.password_hash)
    assert verified


def test_update_user_keeps_unset_fields(db: Session) -> None:
    admin = create_random_user(db, role="admin")
    user = create_random_user(db)
    old_hash = user.password_hash
    updated = user_service_for(db).update_user(
        user.id, UserUpdate(full_name="Only Name"), admin=admin
    )
    assert updated.role == UserRole.hr
    assert updated.password_hash == old_hash


def test_admin_cannot_change_own_role(db: Session) -> None:
    admin = create_random_user(db, role="admin")
    with pytest.raises(AppError) as error:
        user_service_for(db).update_user(admin.id, UserUpdate(role="hr"), admin=admin)
    assert error.value.status_code == 409
    assert error_code(error.value) == "CANNOT_MODIFY_SELF"
    db.refresh(admin)
    assert admin.role == UserRole.admin


def test_admin_can_edit_own_name_and_keep_role(db: Session) -> None:
    admin = create_random_user(db, role="admin")
    updated = user_service_for(db).update_user(
        admin.id, UserUpdate(full_name="Me", role="admin"), admin=admin
    )
    assert updated.full_name == "Me"
    assert updated.role == UserRole.admin


def test_update_deactivated_user_is_not_found(db: Session) -> None:
    admin = create_random_user(db, role="admin")
    user = create_random_user(db)
    user.deleted_at = get_datetime_utc()
    UserRepository(db).save(user)
    with pytest.raises(AppError) as error:
        user_service_for(db).update_user(
            user.id, UserUpdate(full_name="X"), admin=admin
        )
    assert error.value.status_code == 404
    assert error_code(error.value) == "NOT_FOUND"


def test_authenticate_user(db: Session) -> None:
    email = random_email()
    user_in = new_user(email)
    user = user_service_for(db).create_user(user_in)
    authenticated_user = user_service_for(db).authenticate(
        email=email, password=user_in.password
    )
    assert authenticated_user
    assert user.email == authenticated_user.email


def test_not_authenticate_user(db: Session) -> None:
    user = user_service_for(db).authenticate(
        email=random_email(), password=random_lower_string()
    )
    assert user is None


def test_get_user(db: Session) -> None:
    user = create_random_user(db, role="admin")
    user_2 = db.get(User, user.id)
    assert user_2
    assert user.email == user_2.email
    assert jsonable_encoder(user) == jsonable_encoder(user_2)


def test_authenticate_user_with_bcrypt_upgrades_to_argon2(db: Session) -> None:
    """Test that a user with bcrypt password hash gets upgraded to argon2 on login."""
    email = random_email()
    password = random_lower_string()

    # Create a bcrypt hash directly (simulating legacy password)
    bcrypt_hasher = BcryptHasher()
    bcrypt_hash = bcrypt_hasher.hash(password)
    assert bcrypt_hash.startswith("$2")  # bcrypt hashes start with $2

    # Create user with bcrypt hash directly in the database
    user = User(
        email=email,
        password_hash=bcrypt_hash,
        full_name="Test User",
        role=UserRole.hr,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Verify the hash is bcrypt before authentication
    assert user.password_hash.startswith("$2")

    # Authenticate - this should upgrade the hash to argon2
    authenticated_user = user_service_for(db).authenticate(
        email=email, password=password
    )
    assert authenticated_user
    assert authenticated_user.email == email

    db.refresh(authenticated_user)

    # Verify the hash was upgraded to argon2
    assert authenticated_user.password_hash.startswith("$argon2")

    verified, updated_hash = verify_password(password, authenticated_user.password_hash)
    assert verified
    # Should not need another update since it's already argon2
    assert updated_hash is None
