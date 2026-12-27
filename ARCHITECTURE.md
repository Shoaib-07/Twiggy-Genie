# Twiggy Genie — System Architecture

## 1. Overview

Twiggy Genie is an AI-powered food ordering application built using React, FastAPI, Groq, LangGraph, MCP, and PostgreSQL.

The system follows a modular architecture that separates the frontend, backend APIs, AI agent, MCP tools, and database.

## 2. System Architecture Diagram

```mermaid
flowchart TD
    U[User] --> F[React + Vite Frontend]
    F -->|REST API / JWT| B[FastAPI Backend]

    B --> A[LangGraph AI Agent]
    A --> L[Groq LLM]
    A -->|MCP Client| M[MCP Server]

    M --> T[Food Ordering Tools]
    T --> R[Restaurants and Menus]
    T --> C[Cart Management]
    T --> O[Order Management]

    B --> D[(PostgreSQL / Supabase)]
    M --> D
    B -->|API Response| F
```

## 3. Main Components

### Frontend
- React provides the user interface.
- Vite manages the development and production build.
- Communicates with FastAPI through REST APIs.
- Displays AI responses, cart information, tool activity, and order status.

### Backend
- FastAPI provides REST endpoints.
- Handles authentication using JWT.
- Manages users, profiles, restaurants, menus, carts, and orders.
- Applies server-side validation and business rules.

### AI Agent
- LangGraph manages the agent workflow.
- Groq provides LLM inference.
- Converts natural-language requests into structured tool calls.
- Maintains conversation context and coordinates food ordering operations.

### MCP Server
- Exposes application functionality as MCP tools.
- Allows the AI agent to interact with backend operations.
- Supports restaurant discovery, menu retrieval, cart management, order preview, order placement, tracking, and cancellation.

### Database
PostgreSQL stores application data, including users, profiles, restaurants, dishes, carts, cart items, orders, order items, confirmations, and conversations.

## 4. Data Model

The main database entities are:

| Entity | Purpose |
|---|---|
| users | User authentication and account information |
| user_profiles | Dietary preferences and allergen information |
| restaurants | Restaurant details |
| dishes | Menu items and pricing |
| carts | User shopping carts |
| cart_items | Individual cart entries and quantities |
| orders | Order details, pricing, and status |
| order_items | Items associated with an order |
| order_confirmations | Confirmation IDs, expiry, and usage tracking |
| conversations | Persistent AI conversation history |

### Entity Relationships

```mermaid
erDiagram
    users ||--o| user_profiles : has
    users ||--o{ carts : owns
    users ||--o{ orders : places
    users ||--o{ conversations : maintains
    users ||--o{ order_confirmations : creates

    restaurants ||--o{ dishes : offers
    carts ||--o{ cart_items : contains
    dishes ||--o{ cart_items : selected_in
    orders ||--o{ order_items : contains
    dishes ||--o{ order_items : references
```

## 5. Order Processing Workflow

1. User searches for restaurants and dishes.
2. AI agent interprets the request.
3. LangGraph coordinates the MCP tool calls.
4. User adds dishes to the cart.
5. The backend calculates item subtotal, delivery distance, delivery fee, and grand total.
6. The system generates an order preview and confirmation ID.
7. The user explicitly confirms the order.
8. The backend validates the confirmation, expiry, cart snapshot, and pricing.
9. The order is saved in PostgreSQL.
10. Users can track or cancel eligible orders.

## 6. Security Design

- JWT-based authentication.
- User-specific data access.
- Server-side quantity validation.
- Dietary and allergen checks.
- Explicit confirmation before order placement.
- Confirmation expiry validation.
- Replay protection using confirmation usage tracking.
- High-value order confirmation checks.
- API keys and secrets are stored in environment variables.

## 7. Important Design Trade-offs

### LangGraph
Used to organize the AI workflow into clear agent and tool execution steps instead of implementing all logic in one large function.

### MCP
Provides a standardized interface between the AI agent and application tools, separating language reasoning from business operations.

### PostgreSQL
Provides relational data storage and supports transactional order and cart operations.

### Server-side Order Confirmation
The LLM does not independently authorize order placement. The application handles explicit confirmation and backend validation to improve safety and reliability.

### Pricing Snapshot
The order preview stores a pricing snapshot. Order placement validates the cart against that snapshot to prevent unexpected pricing changes between preview and confirmation.

## 8. Deployment Architecture

| Component | Platform |
|---|---|
| Frontend | Vercel |
| Backend | Render |
| Database | Supabase PostgreSQL |
| LLM Inference | Groq API |
| MCP | FastAPI-hosted MCP endpoint |

## 9. Future Improvements

- Voice-based food ordering.
- Automated integration and security testing.
- Improved observability and monitoring.
- Advanced recommendation personalization.
- Scalable background processing.

---

**Twiggy Genie — AI-powered food ordering through natural language.**
