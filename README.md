# CareerIQ — AI-Powered Job Search & Application Intelligence

CareerIQ is a local-first career intelligence platform designed
to help job seekers organize applications, manage follow-ups,
analyze hiring outcomes, and make data-driven career decisions.

The project establishes a reliable application management and
analytics foundation before introducing AI-powered resume
analysis, semantic job matching, intelligent job discovery,
and agentic workflow automation.

## Project Status

Core MVP implemented.
AI intelligence features are under development.

---

## Project Motivation

Managing job applications across multiple job boards, company websites, emails, and spreadsheets can be time-consuming and difficult to organize.

CareerIQ aims to solve this problem by providing a centralized platform that helps job seekers:

- Organize job opportunities and applications.
- Track progress throughout the hiring process.
- Manage recruiter follow-ups and interview preparation.
- Understand job search performance through historical analytics.
- Make more informed career decisions based on recorded outcomes.

## Implemented Features
## Core Features

- Interactive career analytics dashboard
- Job and company management
- Searchable and filterable job catalog
- Application lifecycle management
- Drag-and-drop Kanban application tracker
- Application status history
- Resume version and application notes tracking
- Follow-up reminder management
- Application conversion and outcome analytics
- Company, job category, and resume version comparisons
- Responsive interface and keyboard accessibility improvements
- Automated unit, component, and API integration testing

### Job and Company Management

- Company and job catalog management.
- Job search, filtering, and pagination.
- Salary, location, employment type, and work arrangement tracking.
- Input validation and duplicate prevention.

### Application Management

- Job application recording.
- Application status, priority, resume version, and notes management.
- Validated hiring-stage transitions.
- Automatic status history recording.
- Transactional database operations and rollback protection.

### Follow-up Management

- Create, edit, and reschedule reminders.
- Complete and reopen tasks.
- Automatic completion timestamps.
- Timezone-aware classification of overdue, due-today, and upcoming tasks.

### Dashboard Analytics

- Job search overview and key performance indicators.
- Current application pipeline.
- Historical response, interview, offer, and acceptance rates.
- Average recorded response time.
- Weekly and monthly application trends.
- Job category and company performance.
- Resume version performance.
- Follow-up workload and prioritized daily actions.
- Small-sample warnings for performance comparisons.

## Technology Stack

### Frontend
- React
- Vite
- React Router
- TanStack Query
- Axios
- Recharts
- dnd-kit
- Lucide React

### Backend
- Python
- FastAPI
- SQLAlchemy
- Pydantic
- SQLite

### Testing
- pytest
- Vitest
- React Testing Library
- Mock Service Worker (MSW)

### Development
- Git and GitHub
- REST API
- OpenAPI documentation

### Planned Technologies

- React and Vite — frontend development
- TanStack Query — API state management
- Recharts — interactive data visualization
- LLMs — document intelligence and explanations
- Embeddings and vector search — semantic job matching
- Gmail integration — application tracking automation

## System Architecture

CareerIQ follows a layered architecture that separates HTTP handling, business logic, database access, and data validation.

```mermaid
flowchart TD
    A[React Frontend] <--> B[TanStack Query and Axios]
    B <--> C[FastAPI REST API]

    C <--> D[Job Management]
    C <--> E[Application Workflows]
    C <--> F[Follow-up Management]
    C <--> G[Analytics Engine]

    D <--> H[SQLAlchemy ORM]
    E <--> H
    F <--> H
    G <--> H

    H <--> I[(SQLite Database)]
```

Pydantic schemas define and validate API request and response contracts.

### Architectural Principles

- Separation of concerns.
- Reusable business logic.
- Deterministic calculations for factual metrics.
- Transactional consistency.
- Privacy-first local data storage.
- Modular and testable components.
- AI integration only where intelligent interpretation is beneficial.

## Database Design

The relational database contains six core tables.

| Table | Description |
|---|---|
| companies | Company information |
| jobs | Saved job opportunities |
| applications | Job application records |
| application_events | Historical application status changes |
| follow_ups | Reminders and scheduled tasks |

```mermaid
erDiagram
    COMPANIES ||--o{ JOBS : offers
    JOBS ||--o| APPLICATIONS : receives
    APPLICATIONS ||--o{ APPLICATION_EVENTS : records
    APPLICATIONS ||--o{ FOLLOW_UPS : contains
```

The database enforces relationships between records and supports transactional updates to maintain consistency.

## Analytics Methodology

CareerIQ distinguishes between current application status and historical hiring outcomes.

For example, an application that reached an interview and was later rejected still contributes to the historical interview conversion rate.

Analytics techniques include:

- SQL aggregations and conditional counting.
- Multi-table joins.
- Distinct application counting to prevent duplication.
- Historical event analysis.
- Time-series aggregation.
- Missing-period zero filling.
- Timezone-aware date calculations.
- Sample-size warnings.
- Cross-endpoint metric consistency validation.

All current analytics are calculated deterministically rather than generated by an LLM.

Historical performance metrics describe recorded outcomes and should not be interpreted as causal evidence of resume or job category effectiveness.

## API Endpoints

Base URL: `/api/v1`

### Companies

| Method | Endpoint | Description |
|---|---|---|
| GET | /companies/ | List companies |
| POST | /companies/ | Create a company |

### Jobs

| Method | Endpoint | Description |
|---|---|---|
| GET | /jobs/ | Search and filter jobs |
| GET | /jobs/{id} | Retrieve job details |
| POST | /jobs/ | Create a job |

### Applications

| Method | Endpoint | Description |
|---|---|---|
| GET | /applications/ | List applications |
| GET | /applications/{id} | Retrieve application details |
| GET | /applications/{id}/events | Retrieve status history |
| POST | /applications/ | Record an application |
| PATCH | /applications/{id} | Update an application |

### Follow-ups

| Method | Endpoint | Description |
|---|---|---|
| GET | /follow-ups/ | List reminders |
| GET | /follow-ups/{id} | Retrieve reminder details |
| POST | /follow-ups/ | Create a reminder |
| PATCH | /follow-ups/{id} | Update a reminder |

### Analytics

| Method | Endpoint | Description |
|---|---|---|
| GET | /analytics/overview | Overview and KPIs |
| GET | /analytics/pipeline | Current application pipeline |
| GET | /analytics/conversions | Historical conversion metrics |
| GET | /analytics/trends | Weekly and monthly trends |
| GET | /analytics/categories | Job category performance |
| GET | /analytics/companies | Company performance |
| GET | /analytics/resumes | Resume version performance |
| GET | /analytics/follow-ups | Follow-up workload |

## Project Structure

```text
CareerIQ/
├── backend/
│   ├── app/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   ├── services/
│   │   ├── routers/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   └── main.py
│   ├── scripts/
│   │   ├── init_db.py
│   │   └── seed_database.py
│   ├── tests/
│   └── requirements.txt
├── .gitignore
└── README.md
```

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/AreshmaD/CareerIQ.git
cd CareerIQ/backend
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Initialize the development database

```bash
export CAREERIQ_ENV=development
python -m scripts.init_db
```

### 5. Generate synthetic data

```bash
python -m scripts.seed_database
```

The original synthetic dataset includes:

| Entity | Records |
|---|---:|
| Companies | 20 |
| Jobs | 100 |
| Applications | 50 |
| Application events | 149 |
| Follow-up reminders | 15 |
| Total | 334 |

Synthetic data enables reproducible development, testing, analytics validation, and portfolio demonstrations without exposing personal information.

### 6. Start the backend

```bash
uvicorn app.main:app --reload
```

### 7. Access the API

- API: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI specification: http://127.0.0.1:8000/openapi.json

## Testing and Quality Assurance

CareerIQ uses automated testing to validate database integrity, API behavior, business rules, analytics calculations, and cross-component workflows.

Test coverage includes:

- Database constraints and synthetic data validation.
- Job and company management.
- Application lifecycle management.
- Duplicate prevention.
- Transaction rollback.
- Status transition validation.
- Historical event consistency.
- Analytics calculations and edge cases.
- Empty database handling.
- Date boundaries and daylight saving time.
- Follow-up completion and reopening.

Run all tests:

```bash
python -m pytest -q
```

Run tests with detailed output:

```bash
python -m pytest -v
```

Tests use isolated temporary databases to protect development and personal application records.

## Automated Testing

CareerIQ uses automated testing across backend business logic,
REST API workflows, frontend utilities, React components,
and HTTP integration.

| Testing Layer | Passing Tests |
|---|---:|
| Backend | 90 |
| Frontend Unit Tests | 67 |
| React Component Tests | 21 |
| MSW Integration Tests | 9 |
| Total | 187 |

Integration tests use synthetic fixtures and mocked HTTP
responses to avoid modifying personal application data.

### Run Backend Tests

From the project root:

    cd backend
    source .venv/bin/activate
    python -m pytest -q

### Run Frontend Tests

From the project root:

    npm --prefix frontend test

### Frontend Quality Checks

    npm --prefix frontend run lint
    npm --prefix frontend run build

## Data Privacy

CareerIQ is designed as a local-first application with separate development and private databases.

```text
backend/data/
├── demo/
│   └── careeriq_demo.db
└── private/
    └── careeriq.db
```

Synthetic development data is used for demonstrations and testing. Personal application records, resumes, recruiter information, uploaded documents, and environment secrets must not be committed to version control.

The project currently targets local, single-user operation. Authentication and production deployment security are planned for later development.

## Development Roadmap

- [x] Phase 1: Backend Foundation and Analytics
- [x] Phase 2: Interactive Frontend and Automated Testing
- [ ] Phase 3: Resume and Job Description Intelligence
- [ ] Phase 4: Semantic Matching and Explainable Ranking
- [ ] Phase 5: Gmail Integration and Workflow Automation
- [ ] Phase 6: Intelligent Job Discovery
- [ ] Phase 7: Career Decision Intelligence
- [ ] Phase 8: Agentic AI Assistant
- [ ] Phase 9: Production Readiness and Deployment

## Future AI Capabilities

The planned AI intelligence layer will support:

- Resume and job description parsing.
- Semantic job matching using embeddings.
- Explainable opportunity ranking.
- Skill gap identification.
- Personalized application recommendations.
- Retrieval-augmented generation (RAG).
- Intelligent email classification.
- Human-in-the-loop workflow automation.

AI-generated recommendations will remain separate from deterministic database operations and factual analytics.

### Job Description Prompt Optimization

Conducted a controlled comparison of three prompt strategies using the same local GPT-OSS 20B model, structured output schema, inference configuration, and synthetic job description.

- Detailed prompt with JSON input returned an empty structured profile.
- Minimal prompt with JSON input recovered all 10 expected technical skills and all four job responsibilities.
- Minimal prompt with plain-text input achieved equivalent skill coverage.

Selected the minimal JSON-based approach to preserve section metadata for downstream verification.

Although extraction completeness improved, the model still produced errors in skill relationships, education equivalence, and qualification classification. These findings motivated a deterministic semantic verification layer rather than additional prompt complexity.

Results are based on a single controlled job description and do not establish general extraction accuracy.

## Author

**Reshma Dangol**

Master's in Data Science

Interests: Applied AI, Machine Learning, Data Engineering, Analytics, and Intelligent Systems.

GitHub: [AreshmaD](https://github.com/AreshmaD)

---

CareerIQ is an ongoing personal and portfolio project focused on building a practical, explainable, and privacy-conscious career intelligence system.
