# ADK Python - Claude Code Context

## Project Overview

The **Agent Development Kit (ADK)** is Google's open-source, code-first Python toolkit for building, evaluating, and deploying sophisticated AI agents. While optimized for Gemini and the Google ecosystem, ADK is model-agnostic and deployment-agnostic, designed to make agent development feel more like traditional software development.

### Key Repository Information
- **Package Name**: `google-adk`
- **Python Versions**: 3.9-3.13
- **License**: Apache 2.0
- **Main Branch**: `main`
- **Release Cadence**: Weekly
- **Installation**: `pip install google-adk`

## Architecture & Core Components

### Project Structure
```
src/google/adk/
├── agents/          # Agent implementations and configurations
├── models/          # LLM integrations (Gemini, Anthropic, LiteLLM)
├── tools/           # Built-in and extensible tool ecosystem
├── flows/           # LLM processing flows and orchestration
├── auth/            # Authentication and credential management
├── evaluation/      # Agent evaluation framework
├── sessions/        # Session and memory management
├── artifacts/       # Artifact storage (GCS, in-memory)
├── cli/             # Command-line interface
├── a2a/             # Agent-to-Agent protocol integration
└── utils/           # Common utilities
```

### Core Agent Types

1. **LlmAgent** (`src/google/adk/agents/llm_agent.py`)
   - Primary agent class for LLM-powered agents
   - Supports Gemini, Anthropic, and other models via LiteLLM
   - Configurable via code or YAML

2. **Sequential/Parallel/Loop Agents** 
   - Workflow orchestration agents
   - Multi-agent system coordination
   - Hierarchical agent structures

3. **BaseAgent** (`src/google/adk/agents/base_agent.py`)
   - Abstract base for custom agent implementations
   - Event-driven architecture
   - Callback system for observability

### Model Support

**Primary Models** (`src/google/adk/models/`):
- **GoogleLLM**: Gemini models (1.5 Flash, 2.0 Flash, Pro, etc.)
- **AnthropicLLM**: Claude models
- **LiteLLM**: 100+ models via proxy

**Live/Streaming Features**:
- Gemini Live API integration
- Bidirectional streaming
- Audio transcription support
- Real-time multi-agent coordination

### Tool Ecosystem

**Built-in Tools** (`src/google/adk/tools/`):
- `google_search`: Web search capabilities
- `vertex_ai_search_tool`: Enterprise search
- `load_memory`/`preload_memory`: Memory management
- `transfer_to_agent`: Multi-agent communication
- `exit_loop`: Loop control
- `get_user_choice`: Human-in-the-loop

**Google Cloud Integration Tools**:
- **BigQuery** (`tools/bigquery/`): Data warehouse queries
- **Bigtable** (`tools/bigtable/`): NoSQL database
- **Spanner** (`tools/spanner/`): Distributed SQL
- **APIHub** (`tools/apihub_tool/`): API discovery
- **Application Integration** (`tools/application_integration_tool/`)
- **Computer Use** (`tools/computer_use/`): Desktop automation

**External Integrations**:
- **MCP Tools** (`tools/mcp_tool/`): Model Context Protocol
- **OpenAPI Tools** (`tools/openapi_tool/`): REST API integration
- **LangChain Tools**: LangChain ecosystem integration
- **CrewAI Tools**: CrewAI framework integration

## Development Patterns & Best Practices

### Code Style Guidelines
- **Indentation**: 2 spaces
- **Line Length**: 80 characters max
- **Naming**: `snake_case` for functions/variables, `CamelCase` for classes
- **Imports**: Use relative imports in src/, absolute in tests/
- **Future Annotations**: Always include `from __future__ import annotations`

### Agent Configuration Patterns

**Code-First Approach**:
```python
from google.adk.agents import Agent
from google.adk.tools import google_search

agent = Agent(
    name="search_assistant",
    model="gemini-2.0-flash",
    instruction="You are a helpful assistant...",
    tools=[google_search]
)
```

**Config-First Approach** (YAML):
```yaml
# agent.yaml
name: "my_agent"
model: "gemini-2.0-flash" 
instruction: "System prompt here"
tools:
  - google_search
```

**Multi-Agent Systems**:
```python
coordinator = LlmAgent(
    name="Coordinator",
    model="gemini-2.0-flash",
    sub_agents=[greeter, task_executor]
)
```

### Authentication Patterns
- OAuth2 credential management
- Service account integration
- Session-based credential storage
- Google Cloud authentication

### Testing Infrastructure
- Unit tests: `pytest tests/unittests`
- Integration tests: `pytest tests/integration`
- Evaluation framework for agent performance
- Mock services for Google Cloud components

## CLI & Development Tools

### Core Commands
- `adk deploy`: Deploy to Cloud Run/Vertex AI Agent Engine
- `adk eval`: Run evaluation datasets
- `adk web`: Launch development UI
- `adk create`: Scaffold new agents

### Development UI Features
- Interactive agent testing
- Session management
- Tool execution visualization
- Multi-agent flow debugging

## Key Dependencies & Integration Points

### Google Services
- **Google GenAI SDK** (`google-genai`): Core Gemini integration
- **Vertex AI Platform** (`google-cloud-aiplatform`): MLOps integration
- **Cloud Storage** (`google-cloud-storage`): Artifact management
- **Secret Manager**: Credential storage
- **Cloud Speech**: Audio transcription

### Framework Integrations
- **FastAPI**: Web server and API endpoints
- **Pydantic**: Data validation and models
- **OpenTelemetry**: Observability and tracing
- **SQLAlchemy**: Database ORM for sessions
- **LangGraph**: Agent orchestration (optional)

## Performance & Deployment

### Deployment Targets
- **Cloud Run**: Containerized deployment
- **Vertex AI Agent Engine**: Managed AI agent platform
- **GKE**: Kubernetes orchestration
- **Local Development**: Built-in dev server

### Memory & Session Management
- In-memory services for development
- Vertex AI Memory Banks for production
- Database-backed session persistence
- GCS artifact storage

## Testing & Evaluation

### Testing Framework
- **Unit Tests**: Component-level testing
- **Integration Tests**: End-to-end scenarios  
- **Agent Evaluation**: Performance metrics
- **Safety Evaluation**: Content safety checks

### Evaluation Metrics
- Response quality assessment
- Tool usage effectiveness
- Multi-turn conversation handling
- Safety and compliance checks

## Extension Points

### Custom Agents
- Inherit from `BaseAgent`
- Implement async `run()` method
- Use event system for observability

### Custom Tools  
- Inherit from `BaseTool` or `BaseToolset`
- Support authentication patterns
- Follow Google Cloud integration patterns

### Custom Models
- Implement `BaseLlm` interface
- Support streaming responses
- Handle function calling

## Version & Compatibility

### Semantic Versioning
- **MAJOR**: Breaking API changes
- **MINOR**: New features, backward compatible  
- **PATCH**: Bug fixes

### Breaking Change Areas
- Public API signatures
- Data schemas (sessions, evaluations)
- CLI interfaces
- Tool interfaces
- Configuration formats

## Common Development Commands

```bash
# Development setup
pip install -e .[dev,test]

# Code formatting
./autoformat.sh

# Testing
pytest tests/unittests
pytest tests/integration

# Agent evaluation
adk eval samples/hello_world samples/hello_world/eval_set.json

# Launch dev UI
adk web samples/hello_world

# Deploy agent
adk deploy samples/hello_world
```

## Special Features

### Agent2Agent (A2A) Protocol
- Remote agent communication
- Distributed agent networks
- Protocol-based agent discovery

### Live/Streaming Capabilities  
- Gemini Live API integration
- Real-time audio processing
- Bidirectional streaming
- Tool callback streaming

### Observability
- OpenTelemetry integration
- Google Cloud Trace export
- Agent execution tracking
- Tool usage telemetry

## Sample Agents & Examples

The repository includes 40+ sample agents demonstrating:
- Single agent patterns
- Multi-agent orchestration
- Tool integration patterns
- Authentication flows
- Evaluation techniques
- Streaming/live features
- Google Cloud service integration

Key sample categories:
- Basic agents (hello world, search)
- Multi-agent workflows
- Tool-specific examples (BigQuery, Spanner, etc.)
- Authentication examples (OAuth, service accounts)
- Advanced patterns (human-in-loop, MCP integration)
- Live streaming examples

This comprehensive context should help Claude Code understand the ADK Python platform architecture, development patterns, and integration points for effective code assistance.