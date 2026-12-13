from __future__ import annotations

from collections.abc import Generator
import os
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.db.seed import (
    seed_default_automation,
    seed_organization_defaults,
    seed_roles,
    seed_subscription_plans,
)
from app.db.session import get_db
from app.main import create_app
from app.models import Base, Organization, Role, RoleCode, SubscriptionPlan, SubscriptionStatus, User


@pytest.fixture(scope="session")
def test_settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    upload_tmp = tmp_path_factory.mktemp("test_uploads")
    return Settings(
        app_env="test",
        debug=True,
        jwt_secret_key="test-jwt-secret-key-at-least-32-characters-long",
        access_token_expire_minutes=15,
        refresh_token_expire_days=7,
        upload_dir=str(upload_tmp),
    )


@pytest.fixture()
def db_session(test_settings: Settings) -> Generator[Session, None, None]:
    test_db_url = (
        os.getenv("TEST_DATABASE_URL", "").strip()
        or test_settings.test_database_url.strip()
    )
    if test_db_url:
        engine = create_engine(test_db_url, pool_pre_ping=True, future=True)
    else:
        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            future=True,
        )

        @event.listens_for(engine, "connect")
        def set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )

    session = TestingSessionLocal()
    try:
        seed_roles(session)
        plans = seed_subscription_plans(session)
        seed_default_automation(session)
        default_org = Organization(
            name="Atri Demo Organization",
            slug="atri-demo-organization",
            owner_name="Test Owner",
            business_email="owner@atriems.local",
            phone_number="+91 9876543210",
            subscription_plan_id=plans["standard"].id,
            subscription_status=SubscriptionStatus.ACTIVE.value,
            is_active=True,
        )
        session.add(default_org)
        session.commit()
        session.refresh(default_org)
        seed_organization_defaults(session, default_org.id, include_fms_blueprints=True)
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session, test_settings: Settings) -> Generator[TestClient, None, None]:
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def default_organization(db_session: Session) -> Organization:
    return db_session.query(Organization).filter(Organization.slug == "atri-demo-organization").one()


@pytest.fixture()
def create_user(db_session: Session, default_organization: Organization):
    """Factory fixture to create users inside the default or a specified organization."""

    def _create_user(
        email: str,
        password: str = "StrongPass!123",
        full_name: str = "Test User",
        role_code: RoleCode = RoleCode.EMPLOYEE,
        is_active: bool = True,
        organization_id: uuid.UUID | None = None,
    ) -> User:
        role = db_session.query(Role).filter(Role.code == role_code.value).one()
        target_org_id = organization_id or default_organization.id
        user = User(
            email=email.lower(),
            full_name=full_name,
            password_hash=hash_password(password),
            role_id=role.id,
            organization_id=target_org_id,
            is_active=is_active,
        )
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)
        return user

    return _create_user
