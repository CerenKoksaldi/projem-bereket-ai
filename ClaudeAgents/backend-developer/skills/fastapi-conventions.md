# Skill: FastAPI Conventions

How this project structures FastAPI code. Follow these unless a spec explicitly overrides.

## Project layout

```
backend/
├── app/
│   ├── main.py              # FastAPI app factory + lifespan
│   ├── config.py            # pydantic-settings
│   ├── db/
│   │   ├── session.py       # async engine + session factory
│   │   └── models/          # SQLAlchemy / SQLModel models
│   ├── api/
│   │   ├── deps.py          # shared dependencies (db, auth, pagination)
│   │   └── v1/              # versioned routers
│   │       ├── products.py
│   │       ├── listings.py
│   │       └── ...
│   ├── schemas/             # Pydantic request/response models
│   ├── services/            # business logic, not HTTP-aware
│   ├── scrapers/            # one module per source
│   ├── pipelines/           # Celery tasks for normalize/enrich
│   ├── ai/
│   │   ├── client.py        # shared Anthropic client with caching
│   │   └── prompts/         # versioned prompt templates
│   └── observability/       # logging, tracing, metrics setup
├── migrations/              # Alembic
├── tests/
│   ├── unit/
│   └── integration/
└── pyproject.toml
```

## Endpoint shape

```python
# api/v1/products.py
from fastapi import APIRouter, Depends, status
from app.api.deps import DbSession, Pagination
from app.schemas.product import ProductRead, ProductCreate
from app.services import products as svc

router = APIRouter(prefix="/products", tags=["products"])

@router.get("", response_model=list[ProductRead])
async def list_products(
    db: DbSession,
    page: Pagination,
) -> list[ProductRead]:
    return await svc.list_products(db, page)

@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
async def create_product(
    payload: ProductCreate,
    db: DbSession,
) -> ProductRead:
    return await svc.create_product(db, payload)
```

Rules:
- The route handler is thin: validate, delegate to a service, return.
- Business logic lives in `services/`, which is HTTP-agnostic and unit-testable.
- DB sessions come from a dependency, not constructed inside the handler.
- Status codes are explicit on writes. Don't rely on the default 200.

## Pydantic models

- Separate `*Create`, `*Update`, `*Read` models. Don't reuse the DB model as the API model.
- Use `model_config = ConfigDict(from_attributes=True)` on `*Read` for ORM mode.
- Validators (`@field_validator`) for shape-only checks. Cross-field domain rules go in services.

## Errors

- One `AppException(Exception)` base + concrete subclasses (`NotFoundError`, `ValidationError`, `ConflictError`).
- Single FastAPI exception handler maps `AppException` → HTTP. Handlers never `raise HTTPException(...)` directly.

## Dependencies

- `DbSession = Annotated[AsyncSession, Depends(get_db)]` — declare once, reuse everywhere.
- Auth: `CurrentUser = Annotated[User, Depends(get_current_user)]`.
- Pagination: cursor-based, declared as a dependency that returns a typed object.

## OpenAPI

- Every router has a `tags` list — keeps the docs page navigable.
- Every endpoint has a one-line docstring; it becomes the OpenAPI summary.
- Response models are explicit (`response_model=...`) so the schema is published.
