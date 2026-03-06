# Multi-Tenant Organization Manager (Backend)

A secure, async, multi-tenant backend service built with **Python 3.11+**, **FastAPI**, **SQLAlchemy 2.0 (async)**, **PostgreSQL**, **JWT**, and **RBAC**. Users create organizations, invite members, manage items, and (as admins) view audit logs and get a simple summary of today’s activity.

## Quick start

```bash
docker compose up
```

- API: **http://localhost:8000**
- Docs: **http://localhost:8000/docs**
- Health: **http://localhost:8000/health**

---

## Architecture

### Stack

| Layer        | Choice              | Rationale |
|-------------|---------------------|-----------|
| Runtime     | Python 3.11+        | Async native, modern typing |
| Web         | FastAPI              | Async, OpenAPI, dependency injection |
| ORM         | SQLAlchemy 2.0 async| Async engine + sessions, explicit SQL style |
| DB          | PostgreSQL           | JSONB, full-text search, robustness |
| Auth        | JWT (python-jose)    | Stateless, `sub` = user id |
| Password    | bcrypt (passlib)     | Industry standard hashing |
| Tests       | pytest, pytest-asyncio, testcontainers | Real Postgres in tests |

### Design decisions

1. **Multi-tenancy**  
   Every org-scoped resource (items, audit logs, memberships) is keyed by `organization_id`. Access is enforced in the API layer via membership + role checks (RBAC).

2. **RBAC**  
   - **Admin**: create org, invite users, list/search users, list all items, audit logs, ask (summary of today’s logs).  
   - **Member**: add items, list only their own items.  
   Implemented as FastAPI dependencies that load membership and enforce role (e.g. `get_org_admin`, `get_org_member`).

3. **Async end-to-end**  
   All I/O (DB) is async to avoid blocking under concurrency.

4. **Full-text search**  
   User search uses PostgreSQL `to_tsvector` / `plainto_tsquery` with a GIN index on `(full_name || ' ' || email)` so admins can search by keyword.

5. **Audit + ask**  
   Actions (org created, user invited, item created, etc.) write to `audit_logs`. 

### Tradeoffs

- **JWT in process**: No revocation; short expiry and secure `SECRET_KEY` are important. For revocation, you’d add a token blocklist or use short-lived tokens + refresh.
- **Single DB**: No read replicas; acceptable for the assignment scope. Scaling would add replicas and/or read-only sessions.

---

## Database design

### ER (conceptual)

- **users**  
  - id (UUID), email (unique), hashed_password, full_name, created_at  

- **organizations**  
  - id (UUID), org_name, created_at  

- **memberships**  
  - id (UUID), user_id (FK users), organization_id (FK organizations), role (enum: admin | member), created_at  
  - Unique (user_id, organization_id)  

- **items**  
  - id (UUID), organization_id (FK), created_by_id (FK users), item_details (JSONB), created_at  

- **audit_logs**  
  - id (UUID), organization_id (FK), user_id (FK, nullable), action, details (JSONB), created_at  

### Indexes

- `users`: unique on `email`; GIN on `to_tsvector('english', full_name || ' ' || email)` for full-text search.  
- `memberships`: FK indexes; practical to add unique (user_id, organization_id) and index on (organization_id) for list/search.  
- `items`: (organization_id), (created_by_id).  
- `audit_logs`: (organization_id, created_at) for today’s logs and listing.

### Diagram (text)

```
users 1───* memberships *───1 organizations
  │              │                    │
  │              │                    ├──* items (created_by_id → users)
  │              │                    └──* audit_logs
  └──────────────┴── items.created_by_id
```

---

## How to run locally

### With Docker (recommended)

```bash
docker compose up
```

Backend and Postgres start; API at **http://localhost:8000**.

### Without Docker

1. Start PostgreSQL (e.g. port 5432, user `postgres`, password `postgres`, DB `orgmanager`).
2. Create a virtualenv and install deps:

   ```bash
   python3.11 -m venv .venv
   source .venv/bin/activate  # or .venv\Scripts\activate on Windows
   pip install -r requirements.txt
   ```

3. Set env (optional; defaults work against local Postgres):

   ```bash
   export DATABASE_URL="postgresql+asyncpg://postgres:postgres@localhost:5432/orgmanager"
   export SECRET_KEY="a-long-random-secret"
   ```

4. Run the app:

   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

Tables and the GIN index are created on startup.

---

## API summary

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/auth/register` | No | Register (email, password, full_name) |
| POST | `/auth/login` | No | Login → JWT |
| POST | `/organization` | Bearer | Create org; caller becomes admin |
| POST | `/organization/{id}/user` | Bearer Admin | Invite user (email, role) |
| GET | `/organizations/{id}/users` | Bearer Admin | List users (paginated) |
| GET | `/organizations/{id}/users/search?q=` | Bearer Admin | Full-text search users |
| POST | `/organizations/{id}/item` | Bearer Member+ | Create item |
| GET | `/organizations/{id}/item` | Bearer Member+ | List items (member: own, admin: all) |
| GET | `/organizations/{id}/audit-logs` | Bearer Admin | List audit logs |

All protected routes require: `Authorization: Bearer <access_token>`.

---

## Testing

- **pytest** + **pytest-asyncio** + **testcontainers** (Postgres).  
- Tests cover: **authentication** (register, login, duplicate email, wrong password), **RBAC** (admin-only list/invite, 403 for member), **organization isolation** (member sees only own items; no access to other org).

Run tests (requires Docker for testcontainers):

```bash
pip install -r requirements.txt
pytest -v
```

---

## Repository layout

```
.
├── app/
│   ├── main.py           # FastAPI app, lifespan (create tables + GIN index)
│   ├── config.py         # Settings (env)
│   ├── database.py       # Async engine, session, get_db
│   ├── api/              # Routes: auth, organization, items, audit
│   ├── core/             # security (JWT, bcrypt), dependencies (RBAC)
│   ├── models/           # User, Organization, Membership, Item, AuditLog
│   ├── schemas/          # Pydantic request/response
│   └── services/         # audit log helper
├── tests/
│   ├── test_auth.py
│   ├── test_rbac.py
│   └── test_organization_isolation.py
├── conftest.py           # testcontainers Postgres, client, fixtures
├── pytest.ini
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── README.md
```

---

## License

MIT (or as required by your assignment).
