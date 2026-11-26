# Development Guide — EFM Intelligence Agent

**Mode:** Assessment/design baseline. No AI code has been added.

## 1. Development principles

Continue the existing EFM-FIR stack. Inspect the current code, callers, service contracts, permission dependencies, models and tests before any change. Keep the existing README and business workflows intact. Do not edit existing migrations or introduce schema changes without an approved design and new reviewed Alembic revision.

Repository root: `Gashaw512/EFM-FIR`; default branch: `master`. A documentation-only assessment branch is used for these deliverables.

## 2. Existing prerequisites

Use the repository's checked-in setup guides for Python, Node, PostgreSQL and local application startup. Confirm exact supported versions against the current deployment target. Existing dependencies are listed in `backend/requirements.txt`; frontend dependencies are pinned through `frontend/package-lock.json`.

AI-specific packages are not selected. Do not install LangChain/LangGraph, vector databases, model runtimes or embedding libraries until the architecture decision records their need, support status, license, footprint and security review.

## 3. Existing repository structure

- `backend/app/api`: FastAPI routers.
- `backend/app/core`: settings, security and permission catalog.
- `backend/app/db`: SQLAlchemy base and session.
- `backend/app/models`: ORM models.
- `backend/app/schemas`: Pydantic API contracts.
- `backend/app/services`: business logic.
- `backend/migrations`: Alembic revisions.
- `backend/tests`: backend tests.
- `frontend/src/pages`: route pages.
- `frontend/src/components`: shared UI/layout/navigation.
- `frontend/src/lib`: API client, auth and domain helpers.

Follow the established router → service → model layering. Keep database operations in service/repository code, not in React or model prompts.

## 4. Proposed future AI module boundaries

A possible future layout, subject to detailed design:

```text
backend/app/
  api/ai_assistant.py              # authenticated API boundary
  schemas/ai_assistant.py           # strict request/response schemas
  services/ai/
    orchestrator.py                # bounded intent routing
    analytics.py                   # deterministic approved queries
    retrieval.py                   # ACL-filtered retrieval
    generation.py                  # local inference client
    citations.py                   # source validation/formatting
    output_validation.py           # response schema and policy checks
    audit.py                       # AI audit metadata
    prompts/                       # versioned, reviewed templates
```

Do not create this structure until the service boundary, permissions and runtime are approved. A separate AI service may be appropriate if host isolation requires it; avoid a second authentication system.

## 5. Backend development standards

- Require existing authenticated context and explicit capability permission.
- Validate all inputs with Pydantic; impose length, size, time and pagination limits.
- Use parameterized SQL and reviewed query templates.
- Never execute model-generated SQL, Python, shell, URLs or arbitrary function calls.
- Use read-only DB views/role for analytics where feasible.
- Apply ACL filters before retrieval and recheck before returning citations.
- Minimize/redact context and prevent secrets/PII from entering logs.
- Use bounded timeouts, concurrency limits and safe exception messages.
- Audit actor, capability, model/prompt version, source references and approval metadata.
- Keep generation, retrieval and business action code separate.
- Add synthetic unit, integration, access-control and adversarial tests.

## 6. Frontend development standards

Use the existing React Router, Axios API client, TanStack Query and component conventions. Use `useAuth()` for presentation only; backend authorization remains authoritative. Display AI content as an unapproved suggestion, show citations and data freshness, and require explicit user action for any future workflow action. Never place model credentials or direct inference endpoints in browser configuration.

## 7. Local model configuration

The exact model/runtime has not been selected. Evaluate a bank-approved local runtime (Ollama is one candidate) and open-weight models (Qwen family is one candidate). Record exact artifact version, hash, license, quantization, context size, memory use, throughput and evaluation results.

Model runtime must bind only to a private interface and be reachable only from the AI service. It must not have database credentials, shell tool access or general outbound internet. Use a separate embedding model only if retrieval evaluation demonstrates the need.

## 8. API integration

The API should accept a constrained task request, not arbitrary tool instructions. It should:
1. authenticate and resolve permissions;
2. validate capability and resource scope;
3. route to deterministic analytics or ACL-filtered retrieval;
4. minimize evidence context;
5. call the local model with bounded parameters;
6. validate output and citation references;
7. audit metadata and return a draft/advisory response.

Do not create AI routes until API contracts and permissions are approved.

## 9. Database integration

Start with read-only access. Prefer existing service-layer methods for permission-aware record access or curated SQL views. If a dedicated DB identity is required, grant SELECT only on approved objects and columns; deny DDL/DML. Do not give credentials to the model process. No pgvector extension or AI table currently exists in the inspected repository.

## 10. Testing and debugging

The existing test configuration uses PostgreSQL and repository guidance warns that the test fixture drops/rebuilds the configured test database public schema. Confirm the actual server/database and synthetic-only status before running tests. Never point tests at production or UAT.

AI test suites should include deterministic metric reconciliation, role matrices, cross-record leakage, document ACLs, injection attempts, source citations, output schema, refusal/abstention, model failure, timeouts, load and resource consumption. Use synthetic records and synthetic documents.

## 11. Version control and review

Use a feature branch and focused commits. Review diffs, migration operations, dependency changes, model artifacts and licenses. Require code review and security review for AI service, prompt templates, retrieval policy and permission changes. Never commit `.env`, credentials, real incident data, model files or unapproved documents.

## 12. Development workflow

1. Read `AGENTS.md`, `TECHNICAL_AUDIT.md`, `PHASE_STATUS.md` and relevant business/UAT documents.
2. Confirm the approved requirement and owner.
3. Write/update architecture and threat model.
4. Implement the smallest bounded component.
5. Add synthetic tests and verify on isolated test infrastructure.
6. Review security and operational impact.
7. Record actual test/build results and unresolved limitations.
8. Obtain approval before merging or deploying.
