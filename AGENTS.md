# PaisaFlow – Project Development Rules

## 1. Project Objective

Build a secure, scalable personal expense tracker called PaisaFlow.

## 2. Technology Stack

- Frontend: HTML5, CSS3, Vanilla JavaScript.
- Backend: Python and FastAPI.
- Database: Supabase PostgreSQL.
- ORM: SQLAlchemy.
- Validation: Pydantic.
- Authentication: Supabase Auth.
- Testing: Pytest and Playwright.

## 3. Development Strategy

Follow this development order strictly:

1. Database architecture and schema.
2. Database migrations and relationships.
3. Database security and RLS.
4. Backend architecture and database integration.
5. Authentication and authorization.
6. Frontend development.
7. Testing and deployment.

Do not start frontend development before database and backend foundations are approved.

## 4. Existing Code Preservation

- Inspect the entire existing codebase before modifying anything.
- Reuse existing business logic wherever possible.
- Do not delete existing working features.
- Do not replace working modules without explaining why.
- Maintain backward compatibility with existing API contracts where practical.
- Document breaking changes before implementation.

## 5. Database Standards

- Use PostgreSQL UUID primary keys.
- Use NUMERIC for financial amounts.
- Use foreign keys and proper constraints.
- Every user-owned record must have user_id.
- Use Supabase Auth as the identity provider.
- Implement Row Level Security.
- Never expose service-role credentials.
- Use version-controlled SQL migrations.
- Add appropriate indexes and unique constraints.
- Maintain a database data dictionary.

## 6. Security Standards

- Never hardcode API keys, passwords or secrets.
- Keep .env files out of Git.
- Use .env.example with placeholders.
- Never use real personal financial records in development tests.
- Validate authentication on protected endpoints.
- Enforce user-level data isolation.
- Never trust user_id supplied by the frontend.
- Do not disable security policies to make tests pass.

## 7. Coding Standards

- Separate routes, services, repositories, schemas and models.
- Avoid duplicate business logic.
- Use clear naming conventions.
- Handle errors properly.
- Add tests for important business operations.
- Write maintainable and documented code.

## 8. Agent Working Rules

- Inspect before implementing.
- Plan before changing architecture.
- Work in small milestones.
- Explain proposed database changes.
- Never overwrite existing data.
- Never run destructive SQL automatically.
- Ask for approval before applying migrations to a live database.
- Run relevant tests after every significant change.
- Report completed work, modified files, test results and remaining issues.

## 9. Current Development Milestone

DATABASE FIRST.

Only work on:
- Database design.
- Entity relationships.
- SQL schema.
- Constraints and indexes.
- RLS policies.
- Supabase migration files.
- Seed data using synthetic examples.
- Database documentation.

Do not implement frontend or new backend features until database design is reviewed and approved.