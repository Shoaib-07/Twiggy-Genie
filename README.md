# Twiggy Genie 🍔

**An AI-Powered Food Ordering Assistant**

Twiggy Genie is an AI-powered food ordering assistant that allows users to interact with restaurants, explore menus, manage shopping carts, preview orders, and place food orders using natural language.

It combines Large Language Models, LangGraph, and Model Context Protocol (MCP) to provide an intelligent and interactive food ordering experience.

## 🚀 Live Demo

- **Frontend:** https://twiggy-genie-seven-lime.vercel.app
- **Backend API (Base URL):** https://twiggy-genie-9afh.onrender.com
- **API Documentation (Swagger):** https://twiggy-genie-9afh.onrender.com/docs

## ✨ Features

### AI-Powered Food Assistant
- Natural-language food ordering.
- AI-based food recommendations.
- Restaurant and menu discovery.
- Hinglish and English interaction.
- MCP-powered tool execution.

### Restaurant & Cart Management
- Browse restaurants and menus.
- Add dishes to cart.
- Update item quantities.
- Remove individual cart items.
- Support for multi-restaurant carts.
- View cart totals.

### Order Management
- Generate order previews.
- Calculate delivery distance and fees.
- Estimate delivery time.
- Explicit user confirmation before placing orders.
- Confirmation expiry validation.
- High-value order confirmation protection.
- Track and cancel orders.

### Security
- JWT-based authentication.
- User-specific cart and order access.
- Dietary and allergen restrictions.
- Server-side quantity validation.
- Order confirmation validation.
- Replay protection for order confirmations.
- Protection against prompt injection attempts.

## 🛠️ Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite |
| Backend | Python, FastAPI |
| LLM | Groq API |
| AI Agent Framework | LangGraph |
| Tool Integration | Model Context Protocol (MCP) |
| Database | PostgreSQL / Supabase |
| Authentication | JWT |
| Deployment | Vercel, Render |

## 🏗️ Architecture

The application follows a modular architecture:

1. **Frontend:** React-based interface for user interaction.
2. **Backend:** FastAPI handles authentication, APIs, cart operations, and order management.
3. **AI Agent:** LangGraph coordinates LLM reasoning and tool execution.
4. **LLM:** Groq provides language understanding and AI responses.
5. **MCP Server:** Exposes food ordering operations as tools.
6. **Database:** PostgreSQL stores users, restaurants, dishes, carts, orders, and conversations.

See [ARCHITECTURE.md](ARCHITECTURE.md) for detailed architecture and data flow.

## 🔧 Local Setup

### Prerequisites

- Python 3.12+
- Node.js and npm
- PostgreSQL database
- Groq API key

### 1. Clone the repository

```bash
git clone https://github.com/Shoaib-07/Twiggy-Genie.git
cd Twiggy-Genie
```

### 2. Backend setup

```bash
python -m venv .venv
```

Activate the environment:

Windows:

```powershell
.venv\Scripts\activate
```

Linux/macOS:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure the environment variables using the backend configuration and `.env.example`.

Start the backend:

```bash
uvicorn app.main:app --reload --app-dir backend
```

Backend runs at:

`http://127.0.0.1:8000`

API documentation:

`http://127.0.0.1:8000/docs`

### 3. Frontend setup

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at:

`http://localhost:5173`

## 🔐 Environment Variables

Never commit real API keys, database credentials, or JWT secrets.

Configure the required variables in your local environment:

- `DATABASE_URL` – PostgreSQL connection string.
- `GROQ_API_KEY` – Groq API key.
- `JWT_SECRET_KEY` – Secret used for JWT authentication.
- `MCP_SERVER_URL` – MCP server endpoint.

See `.env.example` for the configuration template.

## 🧪 Testing & Validation

The following functionality has been manually tested:

| Test | Result |
|---|---|
| User signup and login | Passed |
| Restaurant discovery | Passed |
| Menu browsing | Passed |
| Cart add, update and remove | Passed |
| AI food recommendations | Passed |
| MCP tool integration | Passed |
| Multi-restaurant cart | Passed |
| Delivery fee calculation | Passed |
| Order preview | Passed |
| Explicit order confirmation | Passed |
| Expired confirmation rejection | Passed |
| Successful order placement | Passed |
| Database order verification | Passed |
| Order cancellation | Passed |
| Frontend production build | Passed |
| Production deployment | Passed |

**Note:** These are manual functional test results. Not every security edge case has been independently verified.

## 🤖 AI Usage Log

AI tools were used during development for:

- Brainstorming and refining the application architecture.
- Debugging and troubleshooting.
- Reviewing implementation approaches.
- Improving documentation.
- Testing scenarios and identifying edge cases.

The project implementation, integration, testing, and deployment were carried out by the developer, who understands the codebase and its components.

## 📁 Project Structure

```text
Twiggy-Genie/
│
├── backend/
│   ├── agents/
│   ├── app/
│   └── mcp_server/
│
├── frontend/
│   ├── src/
│   ├── public/
│   └── package.json
│
├── dataset/
├── requirements.txt
├── runtime.txt
├── .gitignore
├── .env.example
├── README.md
└── ARCHITECTURE.md
```

## 🔮 Future Improvements

- Voice-based food ordering.
- More advanced conversational memory.
- Improved recommendation personalization.
- Enhanced automated testing.
- Better order status notifications.

## 👨‍💻 Author

**Shoaib**

GitHub: [@Shoaib-07](https://github.com/Shoaib-07)

---

**Twiggy Genie — Your AI-powered food ordering companion!** 🍕
