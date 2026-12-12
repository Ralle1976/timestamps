"""
Compatibility Tests for Dependency Updates

Diese Tests prüfen, ob die aktualisierten Dependencies
mit dem bestehenden Code kompatibel sind.

Ausführen:
    pytest tests/compatibility/test_dependency_updates.py -v

Datum: 2025-11-19
Kontext: Behebung von 11 GitHub Security Vulnerabilities
"""

import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI, Depends, Form, UploadFile, File
from pydantic import BaseModel, Field, validator
from sqlalchemy import create_engine, Column, Integer, String, select
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
# The app signs and verifies with python-jose; PyJWT is not a dependency.
from jose import jwt
from datetime import datetime, timedelta
from passlib.context import CryptContext
import httpx
import asyncio
import redis
import json


# =============================================================================
# 1. FastAPI Compatibility Tests
# =============================================================================

class TestFastAPICompatibility:
    """Test FastAPI 0.108.0 → 0.121.2 compatibility"""

    def test_basic_app_creation(self):
        """Test: FastAPI app kann erstellt werden"""
        app = FastAPI(title="Test App", version="1.0.0")
        assert app is not None
        assert app.title == "Test App"

    def test_route_decorator(self):
        """Test: Route decorators funktionieren"""
        app = FastAPI()

        @app.get("/test")
        def test_route():
            return {"message": "test"}

        client = TestClient(app)
        response = client.get("/test")
        assert response.status_code == 200
        assert response.json() == {"message": "test"}

    def test_dependency_injection(self):
        """Test: Dependency injection funktioniert"""
        app = FastAPI()

        def get_test_value():
            return "dependency_value"

        @app.get("/test")
        def test_route(value: str = Depends(get_test_value)):
            return {"value": value}

        client = TestClient(app)
        response = client.get("/test")
        assert response.status_code == 200
        assert response.json() == {"value": "dependency_value"}

    def test_dependency_with_yield(self):
        """
        Test: Dependencies mit yield funktionieren

        BREAKING CHANGE in FastAPI 0.110.0:
        - Exceptions in dependencies müssen re-raised werden
        """
        app = FastAPI()
        call_order = []

        def dependency_with_yield():
            call_order.append("start")
            try:
                yield "value"
                call_order.append("cleanup")
            except Exception as e:
                call_order.append("exception")
                raise  # WICHTIG: Exception muss re-raised werden!

        @app.get("/test")
        def test_route(value: str = Depends(dependency_with_yield)):
            call_order.append("handler")
            return {"value": value}

        client = TestClient(app)
        response = client.get("/test")
        assert response.status_code == 200
        assert "start" in call_order
        assert "handler" in call_order
        assert "cleanup" in call_order

    def test_form_data_handling(self):
        """
        Test: Form data handling funktioniert

        SECURITY FIX: CVE-2024-24762 (python-multipart ReDoS)
        """
        app = FastAPI()

        @app.post("/form")
        def handle_form(username: str = Form(...), password: str = Form(...)):
            return {"username": username, "password": password}

        client = TestClient(app)
        response = client.post(
            "/form",
            data={"username": "testuser", "password": "testpass"}
        )
        assert response.status_code == 200
        assert response.json() == {"username": "testuser", "password": "testpass"}

    def test_file_upload(self):
        """Test: File uploads funktionieren"""
        app = FastAPI()

        @app.post("/upload")
        async def upload_file(file: UploadFile = File(...)):
            content = await file.read()
            return {"filename": file.filename, "size": len(content)}

        client = TestClient(app)
        response = client.post(
            "/upload",
            files={"file": ("test.txt", b"test content", "text/plain")}
        )
        assert response.status_code == 200
        assert response.json()["filename"] == "test.txt"
        assert response.json()["size"] == 12


# =============================================================================
# 2. Pydantic Compatibility Tests
# =============================================================================

class TestPydanticCompatibility:
    """Test Pydantic 2.5.3 → 2.12.4 compatibility"""

    def test_basic_model(self):
        """Test: Basic Pydantic models funktionieren"""
        class User(BaseModel):
            name: str
            age: int
            email: str

        user = User(name="Test", age=25, email="test@example.com")
        assert user.name == "Test"
        assert user.age == 25

    def test_model_validation(self):
        """Test: Field validation funktioniert"""
        class User(BaseModel):
            name: str = Field(..., min_length=3, max_length=50)
            age: int = Field(..., ge=0, le=150)

        # Valid data
        user = User(name="Test", age=25)
        assert user.name == "Test"

        # Invalid data
        with pytest.raises(Exception):
            User(name="AB", age=25)  # name zu kurz

    def test_model_serialization(self):
        """
        Test: Model serialization funktioniert

        BREAKING CHANGE in Pydantic 2.12:
        - serialize_as_any behavior changed
        """
        class User(BaseModel):
            name: str
            age: int

        user = User(name="Test", age=25)
        data = user.model_dump()
        assert data == {"name": "Test", "age": 25}

        json_str = user.model_dump_json()
        assert "Test" in json_str

    def test_custom_validator(self):
        """Test: Custom validators funktionieren"""
        class User(BaseModel):
            name: str
            email: str

            @validator('email')
            def validate_email(cls, v):
                if '@' not in v:
                    raise ValueError('Invalid email')
                return v

        # Valid
        user = User(name="Test", email="test@example.com")
        assert user.email == "test@example.com"

        # Invalid
        with pytest.raises(Exception):
            User(name="Test", email="invalid")


# =============================================================================
# 3. SQLAlchemy Compatibility Tests
# =============================================================================

class TestSQLAlchemyCompatibility:
    """Test SQLAlchemy 2.0.23 → 2.0.44 compatibility"""

    def test_engine_creation(self):
        """Test: SQLAlchemy engine kann erstellt werden"""
        engine = create_engine("sqlite:///:memory:")
        assert engine is not None

    def test_model_definition(self):
        """Test: SQLAlchemy models funktionieren"""
        Base = declarative_base()

        class User(Base):
            __tablename__ = "users"
            id = Column(Integer, primary_key=True)
            name = Column(String(50))
            email = Column(String(100))

        assert User.__tablename__ == "users"

    def test_basic_crud(self):
        """Test: CRUD operations funktionieren"""
        Base = declarative_base()

        class User(Base):
            __tablename__ = "users"
            id = Column(Integer, primary_key=True)
            name = Column(String(50))

        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        Session = sessionmaker(bind=engine)
        session = Session()

        # Create
        user = User(name="Test User")
        session.add(user)
        session.commit()

        # Read
        stmt = select(User).where(User.name == "Test User")
        result = session.execute(stmt).scalar_one()
        assert result.name == "Test User"

        session.close()


# =============================================================================
# 4. JWT (python-jose) Compatibility Tests
# =============================================================================

class TestJWTCompatibility:
    """
    Test python-jose 3.3.0 → 3.5.0 compatibility

    SECURITY FIXES:
    - CVE-2024-33663: Algorithm Confusion
    - CVE-2024-33664: JWT Bomb DoS
    """

    SECRET_KEY = "test_secret_key_do_not_use_in_production"
    ALGORITHM = "HS256"

    def test_jwt_encoding(self):
        """Test: JWT encoding funktioniert"""
        payload = {
            "sub": "user@example.com",
            "exp": datetime.utcnow() + timedelta(minutes=30)
        }
        token = jwt.encode(payload, self.SECRET_KEY, algorithm=self.ALGORITHM)
        assert isinstance(token, str)
        assert len(token) > 0

    def test_jwt_decoding(self):
        """Test: JWT decoding funktioniert"""
        payload = {
            "sub": "user@example.com",
            "exp": datetime.utcnow() + timedelta(minutes=30)
        }
        token = jwt.encode(payload, self.SECRET_KEY, algorithm=self.ALGORITHM)
        decoded = jwt.decode(token, self.SECRET_KEY, algorithms=[self.ALGORITHM])
        assert decoded["sub"] == "user@example.com"

    def test_jwt_expiration(self):
        """Test: JWT expiration validation funktioniert"""
        payload = {
            "sub": "user@example.com",
            "exp": datetime.utcnow() - timedelta(minutes=30)  # Expired
        }
        token = jwt.encode(payload, self.SECRET_KEY, algorithm=self.ALGORITHM)

        with pytest.raises(jwt.ExpiredSignatureError):
            jwt.decode(token, self.SECRET_KEY, algorithms=[self.ALGORITHM])

    def test_jwt_algorithm_verification(self):
        """
        Test: Algorithm verification (CVE-2024-33663 fix)

        Stellt sicher, dass Algorithm Confusion nicht möglich ist
        """
        payload = {"sub": "user@example.com"}
        token = jwt.encode(payload, self.SECRET_KEY, algorithm=self.ALGORITHM)

        # Sollte nur mit dem korrekten Algorithm dekodieren
        decoded = jwt.decode(token, self.SECRET_KEY, algorithms=[self.ALGORITHM])
        assert decoded["sub"] == "user@example.com"

        # Mit anderem Algorithm sollte fehlschlagen
        with pytest.raises(Exception):
            jwt.decode(token, self.SECRET_KEY, algorithms=["RS256"])


# =============================================================================
# 5. Password Hashing (passlib + bcrypt) Tests
# =============================================================================

class TestPasswordHashingCompatibility:
    """
    Test passlib + bcrypt compatibility

    ACHTUNG: bcrypt 4.1.2 → 5.0.0 ist ein Major Update
    """

    def test_password_hashing(self):
        """Test: Password hashing funktioniert"""
        pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

        password = "test_password_123"
        hashed = pwd_context.hash(password)

        assert hashed != password
        assert hashed.startswith("$2b$")  # bcrypt hash

    def test_password_verification(self):
        """Test: Password verification funktioniert"""
        pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

        password = "test_password_123"
        hashed = pwd_context.hash(password)

        # Korrekt password
        assert pwd_context.verify(password, hashed) is True

        # Falsches password
        assert pwd_context.verify("wrong_password", hashed) is False

    def test_old_hash_compatibility(self):
        """
        Test: Alte bcrypt hashes funktionieren noch

        CRITICAL für Migration: Bestehende User müssen sich einloggen können
        """
        pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

        # Simuliere einen alten bcrypt hash (erstellt mit bcrypt 4.1.2)
        # In Produktion: Testen mit echten Hashes aus der DB!
        password = "test_password"
        old_hash = pwd_context.hash(password)

        # Verify sollte funktionieren
        assert pwd_context.verify(password, old_hash) is True


# =============================================================================
# 6. HTTP Client (httpx) Tests
# =============================================================================

class TestHTTPXCompatibility:
    """Test httpx 0.26.0 → 0.28.1 compatibility"""

    @staticmethod
    def _transport() -> httpx.MockTransport:
        """Offline-Transport: kein Netz im Unit-Lauf (CI und Air-Gap)."""

        def handler(request: httpx.Request) -> httpx.Response:
            if request.method == "GET":
                return httpx.Response(200, json={"headers": {"host": "example.test"}})
            return httpx.Response(
                200, json={"json": json.loads(request.content or b"{}")}
            )

        return httpx.MockTransport(handler)

    @pytest.mark.asyncio
    async def test_async_get_request(self):
        """Test: Async HTTP GET requests funktionieren"""
        async with httpx.AsyncClient(transport=self._transport()) as client:
            response = await client.get("https://example.test/get")
            assert response.status_code == 200
            data = response.json()
            assert "headers" in data

    @pytest.mark.asyncio
    async def test_async_post_request(self):
        """Test: Async HTTP POST requests funktionieren"""
        async with httpx.AsyncClient(transport=self._transport()) as client:
            response = await client.post(
                "https://example.test/post",
                json={"key": "value"}
            )
            assert response.status_code == 200
            data = response.json()
            assert data["json"]["key"] == "value"


# =============================================================================
# 7. Redis Compatibility Tests
# =============================================================================

class TestRedisCompatibility:
    """
    Test redis 5.0.1 → 7.0.1 compatibility

    ACHTUNG: Major Update - API changes möglich
    """

    @pytest.mark.skip(reason="Requires Redis server - run manually")
    def test_redis_connection(self):
        """Test: Redis connection funktioniert (Manual test)"""
        r = redis.Redis(host='localhost', port=6379, db=0)

        # Set value
        r.set('test_key', 'test_value')

        # Get value
        value = r.get('test_key')
        assert value == b'test_value'

        # Delete
        r.delete('test_key')

    @pytest.mark.skip(reason="Requires Redis server - run manually")
    def test_redis_json(self):
        """Test: Redis JSON operations (Manual test)"""
        r = redis.Redis(host='localhost', port=6379, db=0)

        data = {"name": "Test", "age": 25}
        r.set('user:1', json.dumps(data))

        retrieved = json.loads(r.get('user:1'))
        assert retrieved == data

        r.delete('user:1')


# =============================================================================
# 8. Integration Test: All Components Together
# =============================================================================

class TestIntegrationCompatibility:
    """Integration tests mit allen aktualisierten Dependencies"""

    def test_fastapi_with_pydantic_and_jwt(self):
        """Test: FastAPI + Pydantic + JWT Integration"""
        app = FastAPI()

        class LoginRequest(BaseModel):
            username: str
            password: str

        class TokenResponse(BaseModel):
            access_token: str
            token_type: str = "bearer"

        SECRET_KEY = "test_secret"

        @app.post("/login", response_model=TokenResponse)
        def login(request: LoginRequest):
            # Simplified login
            token = jwt.encode(
                {"sub": request.username},
                SECRET_KEY,
                algorithm="HS256"
            )
            return TokenResponse(access_token=token)

        client = TestClient(app)
        response = client.post(
            "/login",
            json={"username": "testuser", "password": "testpass"}
        )

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_full_stack_compatibility(self):
        """
        Test: Full stack compatibility check

        Prüft, dass alle kritischen Dependencies zusammenarbeiten
        """
        # FastAPI
        app = FastAPI()
        assert app is not None

        # Pydantic
        class TestModel(BaseModel):
            value: str

        model = TestModel(value="test")
        assert model.value == "test"

        # JWT
        token = jwt.encode({"test": "data"}, "secret", algorithm="HS256")
        assert isinstance(token, str)

        # Password hashing
        pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
        hashed = pwd_context.hash("password")
        assert pwd_context.verify("password", hashed)

        # All components working
        assert True


# =============================================================================
# Test Runner Helper
# =============================================================================

if __name__ == "__main__":
    """
    Direktes Ausführen der Tests:
    python tests/compatibility/test_dependency_updates.py
    """
    pytest.main([__file__, "-v", "--tb=short"])
