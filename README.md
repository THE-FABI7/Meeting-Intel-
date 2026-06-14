# 🧠 Meeting Intelligence Platform

> **Enterprise-grade AI platform for automated meeting transcription analysis and structured summary generation.**  
> Built for KAVANTIC S.A.S. — designed to evolve into a multi-tenant corporate intelligence hub.

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/streamlit-1.35+-red.svg)](https://streamlit.io)
[![LiteLLM](https://img.shields.io/badge/litellm-unified_LLM_gateway-green.svg)](https://litellm.ai)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 📋 Table of Contents

- [Architecture Overview](#architecture-overview)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [Configuration](#configuration)
- [Usage Guide](#usage-guide)
- [Storage Providers](#storage-providers)
- [AI Models](#ai-models)
- [Running Tests](#running-tests)
- [Docker Deployment](#docker-deployment)
- [Extending the Platform](#extending-the-platform)
- [Roadmap](#roadmap)

---

## 🏛️ Architecture Overview

The platform follows **Clean Architecture** principles with clear separation of concerns across four layers:

```
┌─────────────────────────────────────────────────────────────────┐
│  UI Layer (Streamlit)  ·  app.py                                │
│  Presentation only — no business logic                          │
└──────────────────────────┬──────────────────────────────────────┘
                           │ calls
┌──────────────────────────▼──────────────────────────────────────┐
│  Application Layer  ·  services/meeting_orchestrator.py         │
│  Facade / Use-case coordinator — orchestrates all workflows     │
└────┬──────────────┬──────────────┬──────────────┬──────────────┘
     │              │              │              │
┌────▼────┐   ┌─────▼─────┐  ┌───▼────┐  ┌──────▼──────┐
│Document │   │ AI Service │  │Export  │  │ History     │
│Service  │   │(Orchestr.) │  │Service │  │ Service     │
└────┬────┘   └─────┬──────┘  └───┬────┘  └─────────────┘
     │              │              │
┌────▼────────────────────────────▼───────────────────────────────┐
│  Infrastructure Layer  ·  providers/                            │
│  LLM: LiteLLMProvider  ·  Storage: Local | GDrive | GitHub     │
│  Strategy Pattern — swappable without touching business logic   │
└─────────────────────────────────────────────────────────────────┘
```

### Design Patterns Applied

| Pattern | Where | Why |
|---------|-------|-----|
| **Strategy** | `LLMProvider`, `StorageProvider` | Swap AI backends or storage targets without code changes |
| **Factory** | `providers/llm/factory.py`, `providers/storage/factory.py` | Centralised provider instantiation with dependency injection |
| **Facade** | `MeetingOrchestrator` | Single entry point hides subsystem complexity from UI |
| **Repository** | `HistoryService` | Abstracts persistence away from business logic |
| **Template Method** | `PromptTemplate` | Shared structure; subclasses provide concrete prompts |

---

## ✨ Features

### Core Capabilities
- 📄 **Multi-format ingestion** — PDF (pdfplumber + pypdf fallback) and DOCX
- 🤖 **Multi-provider AI** — OpenAI, Claude, Gemini, Groq, Ollama (local)
- 📝 **Structured templates** — Executive, Technical, Management
- 💬 **Custom prompt injection** — Augment any template with free-text instructions
- ✅ **Action item extraction** — Typed JSON with owner, task, priority, date
- 💾 **Multi-target storage** — Local filesystem, Google Drive, GitHub

### Advanced Features
- 🔄 **Comparison mode** — Run the same document through N models side-by-side
- 📜 **Execution history** — Full audit trail with tokens, latency, model metrics
- 📊 **Usage metrics** — Per-run and aggregate token consumption tracking
- ⬇️ **One-click export** — Download Markdown and JSON directly from UI
- 🐳 **Production-ready Docker** — Multi-stage build, non-root user, healthcheck

---

## 🛠️ Tech Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| UI | Streamlit 1.35+ | Rapid enterprise UIs, native file upload |
| Data models | Pydantic v2 | Strict typing, validation, serialisation |
| Config | pydantic-settings | .env management with type safety |
| LLM gateway | LiteLLM | Single interface for 100+ LLM providers |
| PDF extraction | pdfplumber + pypdf | Layered fallback for robustness |
| DOCX extraction | python-docx | Native OOXML parsing |
| Logging | structlog | Structured JSON logs for log aggregation |
| Testing | pytest + pytest-cov | Comprehensive test coverage |
| Container | Docker + Compose | Reproducible deployments |

---

## 🚀 Getting Started

### Prerequisites

- Python 3.11+
- At least one API key (OpenAI, Anthropic, Gemini, or Groq) **or** Ollama running locally

### 1. Clone & Install

```bash
git clone https://github.com/your-org/meeting-intelligence-platform.git
cd meeting-intelligence-platform

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env and add your API keys
```

### 3. Run

```bash
streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) — you're live.

---

## ⚙️ Configuration

All configuration is managed through `.env`. The file is loaded via `pydantic-settings` and validated at startup.

```env
# Minimum viable config (OpenAI only)
OPENAI_API_KEY=sk-...

# Recommended production config
ANTHROPIC_API_KEY=sk-ant-...
GEMINI_API_KEY=AIza...
GROQ_API_KEY=gsk_...
LOG_LEVEL=INFO
MAX_FILE_SIZE_MB=20
```

See [`.env.example`](.env.example) for all available options.

---

## 📖 Usage Guide

### Processing a Meeting

1. Upload a **PDF or DOCX** transcript in the main area
2. Select a **model** from the sidebar (e.g. *Claude 3.5 Sonnet*)
3. Choose a **template** (Executive / Technical / Management)
4. Optionally add **custom instructions** (e.g. *"highlight security risks"*)
5. Click **⚡ Generar Resumen Inteligente**

Results appear in tabbed view: Summary · Actions · JSON · Storage info.

### Comparison Mode

Navigate to **🔄 Modo Comparación** in the sidebar:
- Upload a document
- Select 2+ models to compare
- Results are displayed side-by-side with latency and token metrics

### History

**📜 Historial** shows all past executions with filtering by model, plus aggregate metrics.

---

## 💾 Storage Providers

### Local (default)
Files saved to `./exports/` — no extra configuration needed.

### GitHub
```env
GITHUB_TOKEN=ghp_...
GITHUB_REPO=your-org/your-repo
GITHUB_BRANCH=main
GITHUB_UPLOAD_PATH=meeting-summaries
```

### Google Drive
1. Create a project in [Google Cloud Console](https://console.cloud.google.com)
2. Enable the **Google Drive API**
3. Create OAuth2 credentials → download `credentials.json`
4. Place in `config/credentials.json`
5. Set `GOOGLE_CREDENTIALS_PATH=config/credentials.json`

First run will open a browser for OAuth consent; subsequent runs use the cached token.

---

## 🤖 AI Models

Models are configured in `config/settings.py` under `model_catalogue`.
Adding a new model requires only a new entry — no code changes.

| Label | LiteLLM Model ID | Provider |
|-------|-----------------|----------|
| GPT-4o | `gpt-4o` | OpenAI |
| Claude 3.5 Sonnet | `claude-3-5-sonnet-20241022` | Anthropic |
| Gemini 1.5 Pro | `gemini/gemini-1.5-pro` | Google |
| Llama 3.1 70B (Groq) | `groq/llama-3.1-70b-versatile` | Groq |
| Llama 3.1 8B (Local) | `ollama/llama3.1` | Ollama |

---

## 🧪 Running Tests

```bash
# All tests
pytest

# With coverage report
pytest --cov=. --cov-report=html
open htmlcov/index.html

# Specific module
pytest tests/test_domain.py -v
```

---

## 🐳 Docker Deployment

```bash
# Build and start
docker compose up --build

# With local Ollama
docker compose --profile local-llm up --build

# Production (background)
docker compose up -d

# Logs
docker compose logs -f app
```

The app runs on port **8501**. Exports are mounted to `./exports/` on the host.

---

## 🔌 Extending the Platform

### Add a new LLM Provider

```python
# providers/llm/my_provider.py
class MyCustomProvider(LLMProvider):
    def complete(self, system_prompt, user_prompt, config) -> LLMResponse:
        # Your implementation
        ...

# providers/llm/factory.py — add one line:
ModelProvider.MY_PROVIDER: MyCustomProvider,
```

### Add a new Storage Backend (e.g. AWS S3)

```python
# providers/storage/s3_storage.py
class S3StorageProvider(StorageProvider):
    def save(self, content, filename, content_type) -> StorageResult: ...
    def is_available(self) -> bool: ...

# providers/storage/factory.py — add one branch:
elif target == StorageTarget.S3:
    return S3StorageProvider(bucket=settings.s3_bucket, ...)
```

### Add a new Summary Template

```python
# templates/prompt_templates.py
class SalesMeetingTemplate(PromptTemplate):
    template_type = TemplateType.SALES
    @property
    def system_prompt(self) -> str:
        return "You are a sales analyst..."

# Register it:
_REGISTRY[TemplateType.SALES] = SalesMeetingTemplate()
```

---

## 🗺️ Roadmap

### Phase 2 — Integrations
- [ ] **Jira** — Auto-create tickets from extracted action items
- [ ] **Confluence** — Publish summaries directly to Confluence spaces
- [ ] **Microsoft Teams** — Post summary cards to channels
- [ ] **Slack** — Rich summary notifications
- [ ] **SharePoint** — Document library upload

### Phase 3 — Platform
- [ ] Multi-tenant architecture with team workspaces
- [ ] Real-time streaming responses (SSE)
- [ ] Audio file ingestion (Whisper transcription pipeline)
- [ ] Custom template editor in UI
- [ ] REST API layer (FastAPI) for headless/programmatic access
- [ ] Role-based access control

### Phase 4 — Intelligence
- [ ] Cross-meeting trend analysis
- [ ] Action item follow-up tracking
- [ ] Speaker identification and attribution
- [ ] Meeting quality scoring

---

## 🏢 About

Built by **KAVANTIC S.A.S.** — Cybersecurity, IT Infrastructure & AI Automation.

> *This platform was designed with corporate scalability in mind.  
> Every architectural decision was made to minimise future migration costs.*
