# HR Employee Support Assistant — System Design

Automated, multi-agent HR Employee Support Assistant capable of handling employee queries related to payroll, leave, onboarding, reimbursements, and HR policies. The system uses an orchestrating workflow with specialized agents to clean data, fetch policies via RAG, resolve employee queries, validate responses against compliance rules, track satisfaction metrics, and route unresolved issues to human HR teams.

---

## Table of Contents

1. [Solution Overview](#1-solution-overview)
2. [Core Components](#2-core-components)
   - [2.1 RAG Knowledge Base Update Flow](#21-rag-knowledge-base-update-flow)
3. [Specialized Agents](#3-specialized-agents)
4. [End-to-End Workflow](#4-end-to-end-workflow)
5. [Automated Flows](#5-automated-flows)
6. [Frontend Components](#6-frontend-components)
7. [Backend Infrastructure](#7-backend-infrastructure)
8. [Data Layer](#8-data-layer)
9. [Observability (LangSmith)](#9-observability-langsmith)
10. [Evaluations](#10-evaluations)
11. [Docker Packaging](#11-docker-packaging)
12. [Security & Governance](#12-security--governance)
13. [Additional Components](#13-additional-components)
14. [Implementation Phases](#14-implementation-phases)
15. [Success Metrics](#15-success-metrics)
16. [Pre-Implementation Decisions](#16-pre-implementation-decisions)

---

## 1. Solution Overview

| Layer | Purpose |
|-------|---------|
| **Frontend** | Employee chat UI, ticket status, feedback, admin dashboards |
| **Orchestrator** | Routes queries through specialized agents |
| **Specialized agents** | Query understanding, RAG, resolution, compliance, escalation, monitoring, feedback |
| **Knowledge & data** | HR policies (RAG), employee/HRIS data, compliance rules |
| **RAG ingestion** | AWS Textract → chunk/metadata → Amazon Titan embeddings (Bedrock) → MongoDB Atlas Vector Search |
| **Automated flows** | Deterministic workflows for high-volume, low-risk cases |
| **Observability** | LangSmith traces, metrics, alerts |
| **Evaluations** | Offline + online quality gates |
| **Packaging** | Single Docker image serving UI + API |

### Recommended Stack

| Component | Technology |
|-----------|------------|
| Orchestration | LangGraph (stateful multi-agent graphs) |
| LLM framework | LangChain |
| Observability | LangSmith |
| Backend | Python (FastAPI) |
| Frontend | React (Vite) or Next.js |
| Document extraction | AWS Textract |
| Agent / chat LLM | Amazon Nova 2 Lite via AWS Bedrock (`amazon.nova-2-lite-v1:0`) |
| Embeddings | Amazon Titan Embed Text v2 via AWS Bedrock (`amazon.titan-embed-text-v2:0`) |
| Vector DB | MongoDB Atlas Vector Search (`policy_chunks` collection) |
| Object storage | AWS S3 (policy source documents) |
| App DB | PostgreSQL |
| Queue (optional) | Redis or RabbitMQ |

---

## 2. Core Components

```mermaid
flowchart TB
    subgraph Client["Frontend"]
        ChatUI[Employee Chat UI]
        TicketUI[Ticket / Case Status]
        FeedbackUI[Feedback Widget]
        AdminUI[Admin / HR Dashboard]
    end

    subgraph Gateway["API Gateway"]
        API[FastAPI REST + WebSocket]
        Auth[Auth / RBAC Middleware]
    end

    subgraph Orchestration["Agent Orchestrator (LangGraph)"]
        Router[Supervisor / Router Node]
        QueryAgent[Query Agent]
        RetrieverAgent[Retriever Agent]
        ResolutionAgent[Resolution Agent]
        ComplianceAgent[Compliance Agent]
        EscalationAgent[Escalation Agent]
        MonitoringAgent[Monitoring Agent]
        FeedbackAgent[Feedback Agent]
    end

    subgraph Automation["Automated Flow Engine"]
        FlowEngine[Workflow Runner]
        PayrollFlow[Payroll Auto-Flow]
        LeaveFlow[Leave Auto-Flow]
        OnboardFlow[Onboarding Auto-Flow]
        ReimbFlow[Reimbursement Auto-Flow]
    end

    subgraph RAGIngestion["RAG Ingestion & Indexing Pipeline"]
        IngestAPI[Policy Admin API]
        JobQueue[Ingestion Job Queue]
        Textract[AWS Textract]
        BedrockParse[AWS Bedrock Parse & Clean]
        Chunker[Chunker]
        MetadataEnricher[Metadata Enricher]
        BedrockEmbed[Amazon Titan Embeddings via AWS Bedrock]
        AtlasWriter[MongoDB Atlas Vector Writer]
    end

    subgraph AWS["AWS Services"]
        S3[(AWS S3 Policy Bucket)]
        TextractSvc[AWS Textract API]
        BedrockSvc[AWS Bedrock Runtime]
    end

    subgraph Data["Data & Knowledge"]
        HRIS[(HRIS / Employee DB)]
        MongoAtlas[(MongoDB Atlas — policy_chunks + Vector Search Index)]
        MongoTickets[(MongoDB Atlas — ticketsystem)]
        PolicyRegistry[(Policy Registry / PostgreSQL)]
        RulesDB[(Compliance Rules)]
    end

    subgraph External["External Systems"]
        HRTeam[HR Human Queue / Email / Slack]
        PayrollSys[Payroll System API]
        LeaveSys[Leave Management API]
        PolicyCMS[Policy CMS / SharePoint]
    end

    subgraph Observability["Observability & Eval"]
        LangSmith[LangSmith Tracing]
        EvalSuite[Evaluation Pipeline]
    end

    ChatUI --> API
    TicketUI --> API
    FeedbackUI --> API
    AdminUI --> API
    API --> Auth --> Router

    Router --> QueryAgent
    QueryAgent --> RetrieverAgent
    RetrieverAgent -->|embed query via Bedrock| BedrockSvc
    RetrieverAgent -->|$vectorSearch| MongoAtlas
    RetrieverAgent --> HRIS
    AdminUI -->|upload / update / delete policy| IngestAPI
    IngestAPI --> S3
    IngestAPI --> JobQueue
    PolicyCMS -->|scheduled sync / webhook| IngestAPI
    JobQueue --> Textract
    S3 --> Textract
    Textract --> TextractSvc
    TextractSvc -->|raw text + layout| BedrockParse
    BedrockParse --> BedrockSvc
    BedrockParse --> Chunker --> MetadataEnricher --> BedrockEmbed
    BedrockEmbed --> BedrockSvc
    BedrockEmbed --> AtlasWriter
    AtlasWriter -->|insert / delete / bulkWrite| MongoAtlas
    AtlasWriter --> PolicyRegistry
    IngestAPI --> PolicyRegistry
    QueryAgent --> FlowEngine
    FlowEngine --> PayrollFlow & LeaveFlow & OnboardFlow & ReimbFlow
    FlowEngine --> PayrollSys & LeaveSys

    QueryAgent --> ResolutionAgent
    ResolutionAgent --> ComplianceAgent
    ComplianceAgent --> RulesDB
    ComplianceAgent -->|pass| MonitoringAgent
    ComplianceAgent -->|fail| EscalationAgent
    ResolutionAgent -->|unresolved| EscalationAgent
    EscalationAgent --> MongoTickets --> HRTeam

    API -->|POST /api/tickets| MongoTickets
    FeedbackAgent --> MongoTickets

    Orchestration --> LangSmith
    EvalSuite --> LangSmith
    RAGIngestion --> LangSmith
```

### 2.1 RAG Knowledge Base Update Flow

Policy documents are **written** through the ingestion pipeline (admin upload or external sync). The Retriever Agent **reads** from MongoDB Atlas Vector Search at query time using the same Amazon Titan embedding model via AWS Bedrock. These are separate paths: ingestion writes chunk documents to Atlas; retrieval runs `$vectorSearch` against the Atlas vector index.

#### Ingestion Pipeline (AWS Textract → Bedrock → MongoDB Atlas)

```mermaid
flowchart TB
    subgraph Sources["Ingestion Sources"]
        AdminUpload[HR Admin Upload UI]
        PolicyCMS[Policy CMS / SharePoint]
        CICD[CI/CD Policy Pack Deploy]
    end

    subgraph Intake["Intake"]
        API[Policy Admin API]
        Queue[Ingestion Job Queue]
        S3[(AWS S3)]
    end

    subgraph Extract["1. Text Extraction"]
        Textract[AWS Textract]
    end

    subgraph Transform["2. Parse & Clean"]
        BedrockLLM[AWS Bedrock LLM]
        ParseClean[Parse & Clean Service]
    end

    subgraph Prepare["3. Chunk & Metadata"]
        Chunk[Chunker]
        Meta[Metadata Enricher]
    end

    subgraph Vectorize["4. Embed & Index"]
        TitanEmbed[Amazon Titan Embeddings via AWS Bedrock]
        AtlasMgr[MongoDB Atlas Vector Writer]
        MongoAtlas[(MongoDB Atlas policy_chunks)]
    end

    subgraph Registry["5. Registry & Audit"]
        PolicyReg[(Policy Registry — PostgreSQL)]
        Audit[Ingestion Audit Log]
        EvalTrigger[Eval Re-run Trigger]
    end

    AdminUpload --> API
    PolicyCMS -->|sync / webhook| API
    CICD --> API

    API --> S3
    API --> PolicyReg
    API --> Queue

    Queue --> Textract
    S3 --> Textract
    Textract -->|blocks, tables, lines| ParseClean
    ParseClean --> BedrockLLM
    BedrockLLM -->|structured clean text| Chunk
    Chunk --> Meta
    Meta -->|chunks + metadata| TitanEmbed
    TitanEmbed -->|embedding arrays| AtlasMgr
    AtlasMgr -->|bulkWrite insert / deleteMany| MongoAtlas
    AtlasMgr --> PolicyReg
    AtlasMgr --> Audit
    PolicyReg --> EvalTrigger
```

#### Step-by-Step Pipeline

| Step | Service | Action |
|------|---------|--------|
| **1. Receive** | Policy Admin API | Validate file type, size, auth; assign `policy_id` + version |
| **2. Store raw** | AWS S3 | Persist original document at `s3://{bucket}/{policy_id}/{version}/` |
| **3. Enqueue** | Job Queue | Async job (Redis/Celery) for Textract → Bedrock → MongoDB Atlas pipeline |
| **4. Extract text** | **AWS Textract** | `DetectDocumentText` / `AnalyzeDocument` on S3 object; return blocks, tables, key-value pairs, reading order |
| **5. Parse & clean** | **AWS Bedrock** | Send Textract output to Bedrock LLM; normalize structure, remove headers/footers/page noise, fix OCR artifacts, output clean markdown/text |
| **6. Chunk** | Chunker | Split cleaned text with overlap (e.g. 512–1024 tokens, 10–20% overlap); preserve section boundaries where possible |
| **7. Metadata** | Metadata Enricher | Attach per-chunk metadata: `policy_id`, `version`, `chunk_id`, `category`, `region`, `effective_date`, `doc_type`, `section_title`, `page_range`, `status` |
| **8. Embed** | **Amazon Titan Embed Text v2 via AWS Bedrock** | Call Bedrock `InvokeModel` with `amazon.titan-embed-text-v2:0`; batch embed all chunks (same model used at retrieval time) |
| **9. Write to Atlas** | **MongoDB Atlas Vector Search** | `deleteMany` stale docs by `policy_id` (+ old `version` if updating); `insertMany` chunk documents with `embedding` field into `policy_chunks` collection |
| **10. Register** | Policy Registry (PostgreSQL) | Record version, Atlas collection name, chunk count, `indexed_at`, status (`active` / `deprecated`) |
| **11. Verify** | Index Manager | Optional retrieval smoke test (embed sample query → `$vectorSearch` on Atlas → validate top-k) |
| **12. Notify** | Post-ingest | Audit log; optional eval re-run if policy content changed |

#### AWS Service Details

| Service | Role | Notes |
|---------|------|-------|
| **AWS S3** | Source-of-truth storage for raw policy PDFs/DOCX | Textract reads directly from S3; enables re-index without re-upload |
| **AWS Textract** | OCR and layout-aware text extraction | Handles scanned PDFs, tables, forms; outputs structured blocks |
| **AWS Bedrock (LLM)** | RAG answer generation, ticket agent | **Amazon Nova 2 Lite** (`amazon.nova-2-lite-v1:0`); region-specific inference profile resolved at runtime |
| **AWS Bedrock (Titan)** | Generate embedding vectors | Model `amazon.titan-embed-text-v2:0`; 1024 dimensions, normalized |
| **MongoDB Atlas Vector Search** | Store and search policy chunk embeddings | Documents in `hr_support.policy_chunks`; vector index on `embedding` field; query via `$vectorSearch` aggregation |

#### MongoDB Atlas Document Schema

**Database:** `hr_support`  
**Collection:** `policy_chunks`  
**Vector Search Index:** `policy_vector_index` (on field `embedding`, dimensions match Titan model: 1024)

| Field | Type | Example |
|-------|------|---------|
| `_id` | ObjectId | Auto-generated |
| `chunk_id` | string | `leave-policy-2025-v3-0042` |
| `policy_id` | string | `leave-policy-2025` |
| `version` | int | `3` |
| `embedding` | array[float] | 1024-dim Titan vector |
| `text` | string | Chunk text for display and grounding |
| `category` | string | `leave` |
| `region` | string | `IN`, `US`, `GLOBAL` |
| `effective_date` | date | `2025-01-01` |
| `doc_type` | string | `handbook`, `faq`, `procedure` |
| `section_title` | string | `Annual Leave Entitlement` |
| `page_range` | string | `12-13` |
| `status` | string | `active` / `deprecated` |
| `indexed_at` | datetime | Ingestion timestamp |

**Vector index definition (Atlas):** index type `vectorSearch` on path `embedding`, similarity `cosine` or `dotProduct` (match Titan model), with filter fields indexed for pre-filter: `policy_id`, `category`, `region`, `status`, `effective_date`.

**Environment separation:** use separate Atlas databases or collections per environment (`policy_chunks_dev`, `policy_chunks_prod`) or a single collection with an `env` field filtered at query time.

#### Retrieval Path (Query Time)

```mermaid
flowchart LR
    Query[Employee Query] --> Retriever[Retriever Agent]
    Retriever --> EmbedQuery[Amazon Titan Embeddings via Bedrock]
    EmbedQuery --> VectorSearch[MongoDB Atlas $vectorSearch]
    VectorSearch --> Filter[Pre-filter region / category / status=active]
    Filter --> Chunks[Top-k policy chunks]
    Chunks --> Resolution[Resolution Agent]
```

The Retriever Agent embeds the employee query with the **same Titan model** (`amazon.titan-embed-text-v2:0`) and runs **`$vectorSearch`** on MongoDB Atlas against `policy_vector_index`, with a `filter` clause matching employee context (region, category, `status: active`).

#### Ingestion Triggers

| Trigger | Description |
|---------|-------------|
| **Manual upload** | HR admin uploads PDF/DOCX via Admin UI → stored in S3 → pipeline runs |
| **Policy update** | New version uploaded to S3; pipeline `deleteMany` on Atlas by `policy_id` (+ old `version`), then `insertMany` new chunk documents |
| **Policy delete / deprecate** | `deleteMany` on Atlas by `policy_id`, or `updateMany` set `status=deprecated`; mark inactive in registry |
| **Scheduled sync** | Nightly job pulls from Policy CMS → lands in S3 → triggers ingestion |
| **Webhook** | External CMS publish event → S3 copy → enqueue job |
| **Bulk deploy** | CI/CD uploads versioned policy pack to S3 → batch ingestion jobs |

#### Index Update Strategies (MongoDB Atlas)

| Operation | MongoDB Atlas | Policy Registry |
|-----------|---------------|-----------------|
| **New policy** | `insertMany` chunk documents with embeddings | Insert row, status `active` |
| **Updated policy** | `deleteMany` by `policy_id` + old `version` → `insertMany` new docs | Bump version; keep history |
| **Deprecated policy** | `deleteMany` by `policy_id` or `updateMany` set `status=deprecated` + filter at query | Status `deprecated`; retain for audit |
| **Metadata-only change** | `updateMany` on matching documents | Update registry fields |

#### Admin API Endpoints (RAG Management)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/admin/policies/upload` | POST | Upload new or updated policy document |
| `/api/admin/policies/{id}` | GET | View policy metadata and index status |
| `/api/admin/policies/{id}` | PUT | Trigger re-index for existing policy |
| `/api/admin/policies/{id}` | DELETE | Deprecate policy and remove/deprecate Atlas chunk documents |
| `/api/admin/policies/sync` | POST | Trigger manual CMS sync |
| `/api/admin/policies/jobs/{job_id}` | GET | Ingestion job status (pending / running / failed) |

#### Retrieval vs Ingestion Separation

| Path | Direction | When |
|------|-----------|------|
| **Ingestion** | S3 → Textract → Bedrock → MongoDB Atlas | On upload, sync, or scheduled job |
| **Retrieval** | Query → Bedrock Titan embed → Atlas `$vectorSearch` → Retriever Agent | On every employee query needing RAG |

The Retriever Agent never writes to MongoDB Atlas chunk documents. All index updates flow through the ingestion pipeline (Textract → chunk → metadata → Titan embed → Atlas bulkWrite) to keep indexing consistent, versioned, and auditable.

---

## 3. Specialized Agents

### 3.1 Query Agent (Intent + Entity Extraction + Triage)

**Purpose:** Transform raw employee messages into structured intent.

| Aspect | Detail |
|--------|--------|
| **Inputs** | User message, session history, employee profile (role, location, tenure) |
| **Outputs** | Intent category, sub-intent, entities, confidence score, route decision |
| **Intent categories** | `payroll`, `leave`, `onboarding`, `reimbursement`, `policy`, `other` |
| **Route decisions** | `automated_flow`, `rag_resolution`, `escalate_immediately`, `clarify` |

**Tools:**
- NLU / LLM classification
- Employee context lookup
- PII detection and redaction (pre-processing)

---

### 3.2 Retriever Agent (RAG)

**Purpose:** Fetch authoritative HR policy and procedural content.

| Aspect | Detail |
|--------|--------|
| **Inputs** | Structured query from Query Agent, employee context filters |
| **Outputs** | Ranked policy chunks with citations, metadata, retrieval confidence |

**Tools:**
- Semantic search via **MongoDB Atlas `$vectorSearch`** on `policy_chunks`
- Query embedding via **Amazon Titan Embed Text v2 on AWS Bedrock**
- Metadata filters (country, employment type, grade, `status=active`)
- Optional re-ranker (Bedrock LLM)
- Policy version resolver (effective on date X)

**Knowledge sources:**
- Employee handbook
- Leave policy
- Payroll FAQ
- Reimbursement policy
- Onboarding checklist
- Benefits documentation

---

### 3.3 Resolution Agent

**Purpose:** Generate actionable answers or execute read-only lookups.

| Aspect | Detail |
|--------|--------|
| **Inputs** | Query structure, retrieved policies, employee data, automation result |
| **Outputs** | Draft response, citations, suggested next steps, resolution status, action payload |
| **Resolution status** | `resolved`, `partial`, `needs_human` |

**Tools:**
- **Amazon Nova 2 Lite** (Bedrock) synthesis with citation grounding
- HRIS read APIs (leave balance, payslip status, onboarding tasks)
- Template responses for common patterns

**Guardrails:**
- Must cite retrieved sources for policy answers
- Must not invent policy details
- Must refuse unauthorized data access

---

### 3.4 Compliance Agent

**Purpose:** Validate responses before they reach the employee.

| Aspect | Detail |
|--------|--------|
| **Inputs** | Draft response, source chunks, employee context, query category |
| **Outputs** | `approved`, `revised`, `blocked`, or `escalate`; violations list; revised response |

**Rule categories:**

| Category | Examples |
|----------|----------|
| PII | No SSN, bank details, salary of others |
| Legal | No legal advice framing |
| Policy fidelity | Answer must match retrieved policy |
| Authorization | Employee can only see own data |
| Tone | Professional, non-discriminatory |
| Regional | Location-specific labor rules |
| Escalation triggers | Harassment, termination, legal threats |

**Implementation:** Rule engine (deterministic) + LLM judge (semantic checks).

---

### 3.5 Escalation Agent

**Purpose:** Route unresolved or sensitive cases to human HR.

**Triggers:**
- Low confidence across Query / Retriever / Resolution
- Compliance block or `needs_human` status
- Explicit "talk to HR" request
- Repeated failed attempts in session
- SLA breach on automated flow

**Outputs:**
- Ticket in MongoDB `ticketsystem` collection with full context bundle
- Priority (P1–P4)
- Assigned queue (Payroll HR, Benefits, General HR)
- Employee-facing acknowledgment message

**Integrations:** Jira, ServiceNow, Zendesk, email, Slack.

---

### 3.6 Monitoring Agent

**Purpose:** Runtime quality, latency, and operational metrics.

**Tracks:**
- Intent distribution
- Automation vs RAG vs escalation rates
- Compliance pass/fail rates
- Average resolution time
- Error rates by agent node
- Cost per conversation (tokens)

**Outputs:** Metrics to LangSmith + optional alerts (PagerDuty / Slack).

---

### 3.7 Feedback Agent

**Purpose:** Collect employee satisfaction and route negative feedback into the ticket system.

| Aspect | Detail |
|--------|--------|
| **Inputs** | Thumbs up/down, CSAT rating (1–5), free-text feedback |
| **Outputs** | Ticket record in MongoDB when feedback is negative or escalation is requested |

Negative feedback in the chat UI creates a ticket via `POST /api/tickets`, storing `feedback`, `rating`, `title`, and `assistant_response` in the **`ticketsystem`** MongoDB collection alongside HR workflow fields (`status`, `hr_response`, `employee_comment`).

---

### 3.8 Supervisor / Router (Orchestrator Node)

**Purpose:** Coordinate the agent graph as a state machine.

**Decisions:**
- Which path to take next
- When to loop (clarification)
- When to terminate
- When to invoke automated flow vs RAG

---

### Agent Interaction Summary

| Agent | Reads | Writes | Next Node(s) |
|-------|-------|--------|--------------|
| Query | Message, profile | Intent, entities, route | Retriever / AutoFlow / Clarify / Escalation |
| Retriever | Intent, filters | Policy chunks | Resolution |
| Resolution | Chunks, automation result | Draft answer | Compliance |
| Compliance | Draft, rules, sources | Approved / revised / blocked | Deliver / Resolution / Escalation |
| Escalation | Full state | Ticket (MongoDB) | Monitoring |
| Monitoring | All outcomes | LangSmith traces | End |
| Feedback | User rating | Ticket record (MongoDB) | Monitoring |

---

## 4. End-to-End Workflow

```mermaid
stateDiagram-v2
    [*] --> Ingest: Employee message
    Ingest --> QueryAgent: Clean + classify
    QueryAgent --> Clarify: Low confidence / missing entities
    Clarify --> QueryAgent: User reply
    QueryAgent --> AutoFlow: High-confidence + automatable
    QueryAgent --> Retriever: Policy / knowledge needed
    QueryAgent --> Escalation: Sensitive / urgent

    AutoFlow --> ResolutionAgent: Flow result
    Retriever --> ResolutionAgent: Policy chunks + context
    ResolutionAgent --> ComplianceAgent: Draft answer

    ComplianceAgent --> Deliver: Approved
    ComplianceAgent --> ResolutionAgent: Revise (loop max N)
    ComplianceAgent --> Escalation: Blocked / policy conflict

    Deliver --> FeedbackAgent: Show to employee
    FeedbackAgent --> MonitoringAgent: Log metrics
    Escalation --> MonitoringAgent: Log ticket
    MonitoringAgent --> [*]
```

### Shared Graph State (LangGraph)

| State Field | Description |
|-------------|-------------|
| `session_id` | Conversation ID |
| `employee_id` | Authenticated user |
| `messages` | Chat history |
| `intent` | Classified intent + entities |
| `retrieved_docs` | RAG chunks |
| `automation_result` | Output from automated flow |
| `draft_response` | Resolution agent output |
| `compliance_result` | Pass/fail + violations |
| `escalation_ticket` | Ticket if created |
| `trace_id` | LangSmith run ID |
| `feedback` | CSAT / thumbs |

---

## 5. Automated Flows

Use automated flows when intent is clear, risk is low, and APIs exist. Agents decide *whether* to invoke them; flows execute *how*.

### 5.1 Payroll

| Use Case | Automation Steps | Human Fallback |
|----------|------------------|----------------|
| Payslip not received | Check payroll cycle → verify generation status → resend link / explain cutoff | Payroll not processed |
| Tax form availability | Check year + region → provide download link / deadline | Missing form in system |
| Salary component explanation | Pull payslip breakdown → map to policy glossary | Dispute / incorrect amount |

### 5.2 Leave

| Use Case | Automation Steps | Human Fallback |
|----------|------------------|----------------|
| Leave balance inquiry | HRIS API → return balance by type | Sync failure |
| Leave application status | Lookup request ID → return approver / status | Policy exception |
| Holiday calendar | Region filter → return calendar | — |

### 5.3 Onboarding

| Use Case | Automation Steps | Human Fallback |
|----------|------------------|----------------|
| Onboarding checklist | Pull tasks by start date → show pending items | Missing assignment |
| Document upload reminder | List required docs + portal link | Verification failed |
| IT access status | Check provisioning tickets | Blocked account |

### 5.4 Reimbursements

| Use Case | Automation Steps | Human Fallback |
|----------|------------------|----------------|
| Claim status | Lookup claim ID → status + ETA | Rejected dispute |
| Policy limits | RAG + structured limits table | Edge category |
| Submission guide | Step-by-step from policy + form link | — |

### Flow Engine Design

Each flow is a YAML/JSON workflow definition or LangGraph subgraph:

1. Validate inputs (entities present)
2. Call external API / DB
3. Map result to employee-friendly message
4. Return structured result to Resolution Agent for phrasing
5. On failure → Escalation Agent

---

## 6. Frontend Components

### 6.1 Employee-Facing

| Component | Function |
|-----------|----------|
| Chat interface | Streaming responses, markdown, citations |
| Quick actions | "Check leave balance", "Payslip status", "Reimbursement status" |
| Clarification cards | Structured prompts when entities missing |
| Citation panel | Expand policy sources |
| Ticket tracker | View escalated case status |
| Feedback widget | Thumbs + optional comment + CSAT |
| Session history | Past conversations (authenticated) |

### 6.2 HR / Admin Dashboard

| Component | Function |
|-----------|----------|
| Escalation queue | Open tickets, assign, resolve |
| Conversation inspector | Full trace + LangSmith link |
| Metrics dashboard | Volume, automation rate, CSAT, escalation rate |
| Policy management | Upload/update/deprecate docs; view ingestion job status; trigger CMS sync |
| Compliance rule editor | Maintain deterministic rules |
| Eval results view | Latest eval run scores |

### 6.3 API Contract

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/chat` | POST | Send message (SSE/WebSocket for streaming) |
| `/api/sessions/{id}` | GET | Conversation history |
| `/api/tickets` | POST | Submit feedback as a support ticket (rating, feedback text, session context) |
| `/api/tickets/mine` | GET | List employee's open tickets |
| `/api/tickets/{id}` | GET | Ticket / escalation status |
| `/api/tickets/{id}/respond` | PATCH | HR response (admin) |
| `/api/tickets/{id}/close` | PATCH | Employee closes responded ticket |
| `/api/tickets/{id}/comment` | PATCH | Employee follow-up comment |
| `/api/admin/policies/upload` | POST | Upload policy document (starts ingestion) |
| `/api/admin/policies/{id}` | GET/PUT/DELETE | View, re-index, or deprecate a policy |
| `/api/admin/policies/sync` | POST | Trigger CMS sync |
| `/api/admin/policies/jobs/{job_id}` | GET | Ingestion job status |
| `/api/health` | GET | Health check |

**Auth:** SSO (OIDC) or JWT with employee ID scoping.

---

## 7. Backend Infrastructure

| Component | Responsibility |
|-----------|----------------|
| API layer (FastAPI) | REST, WebSocket/SSE, auth, rate limiting |
| Session manager | Conversation persistence |
| Employee context service | Profile, role, location from HRIS |
| RAG ingestion pipeline | S3 intake → Textract extract → chunk → metadata → Titan embed (Bedrock) → MongoDB Atlas bulkWrite |
| AWS Textract adapter | S3 document analysis; block/table extraction |
| AWS Bedrock adapter | Nova 2 Lite chat invocation + Titan embedding invocation |
| MongoDB Atlas client | `policy_chunks`: insertMany, deleteMany, $vectorSearch; `ticketsystem`: ticket CRUD |
| Policy Admin API | Upload to S3, update, deprecate, sync policies; enqueue ingestion jobs |
| Ingestion job worker | Async processing via Redis/RQ/Celery; retries and dead-letter queue |
| Index manager | Atlas chunk lifecycle: insert on publish, deleteMany on deprecate, re-index on update |
| Policy sync service | Scheduled/webhook pull from Policy CMS → land files in S3 |
| Compliance rules engine | Deterministic checks |
| Ticket service | CRUD for escalations and feedback in MongoDB `ticketsystem` collection |
| Integration adapters | Payroll, leave, reimbursement APIs |
| Secrets manager | AWS credentials (IAM), LangSmith, MongoDB Atlas connection string, Bedrock model IDs |
| Job worker (optional) | Async ingestion, scheduled evals |

---

## 8. Data Layer

| Store | Contents |
|-------|----------|
| PostgreSQL | Sessions, audit logs, **policy registry** (version, status, Atlas collection, chunk count) |
| AWS S3 | Raw policy PDFs / DOCX (source of truth; Textract input) |
| MongoDB Atlas — `policy_chunks` | Policy chunk embeddings + metadata; Vector Search index `policy_vector_index` |
| MongoDB Atlas — `ticketsystem` | Support tickets with embedded employee feedback, ratings, HR responses, and workflow status |
| Redis (optional) | Session cache, rate limits, **ingestion job queue** |

**MongoDB Atlas document fields (per policy chunk):**
- `chunk_id`, `policy_id`, `version`, `embedding`, `text`, `category`, `region`, `effective_date`, `doc_type`, `section_title`, `status`, `indexed_at`

**MongoDB Atlas document fields (per ticket in `ticketsystem`):**
- `ticket_id`, `employee_id`, `employee_email`, `session_id`, `title`, `feedback`, `rating`, `assistant_response`, `hr_response`, `employee_comment`, `status` (`open` / `responded` / `closed`), `created_at`, `updated_at`

**Policy registry (PostgreSQL) tracks:**
- Document identity, S3 URI, version history, ingestion job status, Atlas database/collection name, indexed_at, deprecated_at

**Data cleaning (Query Agent + ETL):**
- Normalize employee IDs
- Strip and format dates and amounts
- Redact PII from logs (keep in secure HRIS lookups only)
- Canonical intent labels for analytics

---

## 9. Observability (LangSmith)

### 9.1 Trace Points

| Trace Point | Tags |
|-------------|------|
| Full conversation run | `session_id`, `employee_id_hash` |
| Each agent node | `agent=query\|retriever\|...` |
| RAG retrieval | `retriever`, MongoDB `chunk_id`, vector search score, collection |
| RAG ingestion jobs | `policy_id`, version, Textract job ID, Bedrock model, chunk count, Atlas insert/delete counts |
| AWS Textract | document pages, extraction duration |
| AWS Bedrock | model ID, tokens, embedding batch size |
| LLM calls | model, tokens, latency |
| Compliance decision | `approved/blocked`, rule IDs |
| Escalation | `ticket_id`, queue |
| Automated flows | `flow_name`, step outcomes |

### 9.2 Setup Steps

1. Create LangSmith projects (`hr-support-prod`, `hr-support-dev`)
2. Set environment variables:
   - `LANGSMITH_TRACING=true`
   - `LANGSMITH_API_KEY`
   - `LANGSMITH_PROJECT`
3. Wrap LangGraph graph with `@traceable` / automatic LangChain tracing
4. Add custom metadata on every run (intent, route, compliance outcome)
5. Create dashboards: latency P95, error rate, cost per session
6. Set alerts: compliance block spike, escalation rate spike
7. Use LangSmith Datasets for eval replay

### 9.3 Logging Beyond LangSmith

- Structured JSON logs (correlation ID = trace ID)
- Audit log for data access (compliance)
- Do not log raw PII in LangSmith inputs — use redaction middleware

---

## 10. Evaluations

### 10.1 Evaluation Types

| Type | When | Purpose |
|------|------|---------|
| Offline evals | CI / nightly | Regression on golden dataset |
| Online evals | Production sample | Drift detection |
| Human review | Weekly | HR validates edge cases |
| Agent-level evals | Per node | Query accuracy, retrieval recall, compliance |

### 10.2 Golden Dataset Structure

Each example includes:
- **Input:** Employee message + profile context
- **Expected:** Intent, entities, policy citations, acceptable answer variants
- **Tags:** Category, difficulty, region, should_escalate

**Target:** 50–200 examples minimum per domain (payroll, leave, onboarding, reimbursement, policy).

### 10.3 Evaluators (LangSmith)

| Evaluator | Metric |
|-----------|--------|
| Intent accuracy | Exact match / fuzzy |
| Retrieval recall@k | Required doc in top-k |
| Citation grounding | Answer supported by chunks |
| Compliance pass rate | Rules not violated |
| Helpfulness (LLM judge) | 1–5 score |
| Escalation correctness | Should vs did escalate |
| Latency | P95 under SLA |

### 10.4 Eval Pipeline

1. Build dataset in LangSmith (import CSV/JSON)
2. Run graph against dataset (`evaluate()`)
3. Score with custom + built-in evaluators
4. Gate CI: fail if scores drop below threshold
5. Feed bad cases from Feedback Agent back into dataset

---

## 11. Docker Packaging

Single Docker image hosts frontend and backend together.

### 11.1 Container Layout

```
/app
  /backend          # FastAPI + LangGraph
  /frontend/dist    # Static build (Vite/Next export)
  /scripts
    start.sh        # Starts backend + nginx
```

### 11.2 Process Model

| Process | Role |
|---------|------|
| uvicorn | Backend on `:8000` |
| nginx | Serves static UI on `:80`, proxies `/api` → backend |

Alternative: FastAPI serves static files directly (simpler, less ideal for production).

### 11.3 Dockerfile Stages

1. **Stage 1 — Frontend build:** Node image → `npm run build`
2. **Stage 2 — Backend deps:** Python image → install requirements
3. **Stage 3 — Runtime:** Copy backend + frontend dist + nginx config
4. **Healthcheck:** `GET /api/health`

### 11.4 docker-compose (Local Dev)

| Service | Purpose |
|---------|---------|
| `app` | Single application image (FastAPI + frontend) |
| `postgres` | App DB + policy registry |
| `redis` | Ingestion job queue + cache |
| `localstack` (optional) | Local S3 emulator if not using real AWS S3 in dev |

**Note:** MongoDB Atlas Vector Search runs on an **Atlas cluster** (M10+ recommended for Vector Search). For local development, use a dedicated Atlas dev/staging cluster or MongoDB Atlas Local Docker image with Vector Search enabled — connect via `MONGODB_URI`.

**Environment variables:**

| Variable | Purpose |
|----------|---------|
| `AWS_REGION` | AWS region for Textract and Bedrock |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | AWS credentials (or IAM role in prod) |
| `S3_POLICY_BUCKET` | Bucket for raw policy documents |
| `BEDROCK_CHAT_MODEL_ID` | Bedrock chat model for RAG answers (e.g. `amazon.nova-2-lite-v1:0`) |
| `BEDROCK_EMBED_MODEL_ID` | Titan embed model (e.g. `amazon.titan-embed-text-v2:0`) |
| `BEDROCK_EMBED_DIMENSIONS` | Embedding dimensions (e.g. `1024`) |
| `MONGODB_URI` | MongoDB Atlas connection string |
| `MONGODB_DB_NAME` | Database name (e.g. `hr_support`) |
| `MONGODB_COLLECTION` | Policy chunk collection (e.g. `policy_chunks`) |
| `MONGODB_TICKETS_COLLECTION` | Ticket / feedback collection (e.g. `ticketsystem`) |
| `MONGODB_VECTOR_INDEX` | Atlas Vector Search index name (e.g. `policy_vector_index`) |
| `LANGSMITH_*` | LangSmith tracing (`LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`) |
| `DATABASE_URL` | PostgreSQL connection |

---

## 12. Security & Governance

| Area | Requirement |
|------|-------------|
| Authentication | SSO / corporate IdP |
| Authorization | Employee sees only own data |
| PII handling | Minimize in prompts; encrypt at rest |
| Audit trail | Who accessed what, when |
| Data retention | Chat retention policy |
| Prompt injection | System prompts + input sanitization |
| Human-in-the-loop | Mandatory for sensitive categories |
| Model choice | AWS Bedrock with enterprise DPA; data stays in AWS region |
| AWS IAM | Least-privilege roles: S3 read/write, Textract, Bedrock InvokeModel, scoped to policy bucket |
| S3 encryption | SSE-S3 or SSE-KMS on policy documents |
| MongoDB Atlas access | IP allowlist / VPC peering / PrivateLink; scoped DB user with read/write on `policy_chunks` and `ticketsystem` |

---

## 13. Additional Components

| Component | Purpose |
|-----------|---------|
| Mock HRIS / payroll APIs | Dev + eval without prod systems |
| MongoDB Atlas dev cluster | Dedicated Atlas cluster (or Atlas Local) with Vector Search index for dev/staging |
| LocalStack / AWS S3 (dev) | Optional local S3 if not hitting real AWS in dev |
| Bedrock model access | Enable Textract, Amazon Nova 2 Lite, and Amazon Titan Embed Text v2 in AWS account |
| Policy versioning | Answers reflect effective policy date |
| Feature flags | Gradual rollout of automation |
| Rate limiting | Abuse prevention |
| Multi-language support | Optional i18n for global workforce |
| SLA definitions | Escalation priority rules |
| Runbooks | HR team playbook linked in tickets |
| CI/CD | Build image, run evals, deploy |
| Infrastructure as Code | Terraform / K8s manifests if not bare Docker |

---

## 14. Implementation Phases

### Phase 0 — Foundation (1–2 weeks)

- Repo structure, Docker skeleton, health endpoints
- PostgreSQL + mock employee service
- LangSmith project + basic tracing
- Empty LangGraph with passthrough nodes

### Phase 1 — RAG + Policy Q&A (2–3 weeks)

- AWS S3 policy bucket + upload API
- Ingestion pipeline: Textract → chunk → metadata → Titan embed (Bedrock) → MongoDB Atlas
- Atlas Vector Search index on `policy_chunks`; create index via Atlas UI or Terraform
- Admin policy upload UI + ingestion job status
- Retriever Agent: Bedrock Titan query embed → Atlas `$vectorSearch`
- Resolution Agent uses **Amazon Nova 2 Lite** for grounded answer generation
- Resolution + Compliance agents
- Frontend chat (non-streaming OK initially)
- Offline eval dataset v1 (policy questions only)

### Phase 2 — Query Routing + Domain Intents (1–2 weeks)

- Query Agent with 5 HR categories
- Clarification loops
- Citations in UI

### Phase 3 — Automated Flows (2–3 weeks)

- Leave balance, payslip status, reimbursement status
- Flow engine + integration adapters
- Escalation on flow failure

### Phase 4 — Escalation + HR Dashboard (1–2 weeks)

- Ticket service in MongoDB `ticketsystem` + HR queue UI
- Escalation Agent with priority rules

### Phase 5 — Feedback + Monitoring (1 week)

- CSAT collection via ticket submission (`POST /api/tickets`)
- Metrics dashboard
- LangSmith dashboards + alerts

### Phase 6 — Eval Hardening + Production Readiness (1–2 weeks)

- Full eval suite in CI
- Security review, PII redaction, load test
- Single Docker image production build

---

## 15. Success Metrics

| KPI | Target (Example) |
|-----|------------------|
| First-contact resolution (automated + RAG) | ≥ 60% |
| Escalation rate | ≤ 25% |
| CSAT | ≥ 4.0 / 5 |
| Compliance block rate (pre-delivery) | Track; aim to revise not block |
| P95 response latency | ≤ 8s (streaming first token ≤ 2s) |
| Eval regression | No >5% drop on golden set |

---

## 16. Pre-Implementation Decisions

Decide before coding:

1. **LLM / embedding provider** — AWS Bedrock: **Amazon Nova 2 Lite** for chat/RAG answers, **Amazon Titan Embed Text v2** for embeddings; confirm model access in target AWS region
2. **MongoDB Atlas setup** — Atlas cluster tier (M10+ for Vector Search), index dimensions matching Titan embed model (1024), separate collections for `policy_chunks` and `ticketsystem`, dev vs prod cluster/collection strategy
3. **HRIS integration** — Real APIs vs mocks for v1
4. **Auth mechanism** — SSO available?
5. **Escalation destination** — ServiceNow, email, internal tool?
6. **Policy document format** — PDF only or structured CMS?
7. **AWS region** — Single region for S3, Textract, Bedrock, and data residency compliance
8. **Deployment target** — Docker on VM, ECS, K8s?
9. **Regions / compliance** — GDPR, India labor law, US state rules?
