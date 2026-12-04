# SmartServe AI

SmartServe AI is a restaurant point-of-sale and operations app built with FastAPI, PostgreSQL, SQLAlchemy, a browser-based POS, and optional Gemini-powered assistants. It supports restaurant setup, staff roles, menu and stock management, table service, orders, kitchen tickets, billing, and AI-assisted analysis.

## Run with Docker

Prerequisites: Docker Desktop with Compose enabled.

From the project directory:

```powershell
docker compose up --build
```

The backend applies database migrations when it starts. Open:

- POS: <http://localhost:8000/pos/>
- API reference: <http://localhost:8000/docs>
- Health: <http://localhost:8000/health/>

To stop the app, press **Ctrl+C**. `docker compose down` stops and removes the containers while keeping the database volume. **Avoid `docker compose down -v` if you want to keep your restaurant data.**

### Enable Gemini features

Create a `.env` file beside `docker-compose.yml` and add your Google AI Studio key:

```dotenv
GEMINI_API_KEY=your_gemini_api_key
```

Restart or rebuild the backend after changing the key:

```powershell
docker compose up --build
```

Without the key, the POS and non-AI features still run; Gemini requests return a configuration error. Do not commit `.env` or share your API key.

## First run

1. Open the POS URL and select **Register Restaurant**.
2. Create the owner account and restaurant. The first account receives the `OWNER` role.
3. Sign in. The owner can add menu items, inventory, tables, and staff from the navigation tabs.
4. Follow the [feature demo](docs/FEATURE_DEMO.md) to run a complete order through kitchen and payment, then try the AI tools.

There is no preloaded demo restaurant; create one and add a few menu items to see the order and analytics flows.

## Features

- **Accounts and access:** owner registration, login, refresh/logout, restaurant memberships, and role-checked access (`OWNER`, `MANAGER`, `STAFF`, `KITCHEN`).
- **Restaurant and staff administration:** restaurant records and staff membership management, including role changes and removal.
- **Menu:** categories, menu items, dietary flags, kitchen stations, modifier groups/options, and availability controls.
- **Inventory:** stock quantities, costs, reorder thresholds, low-stock alerts, adjustments, order-linked deductions, and marking a menu item unavailable when linked stock is depleted.
- **Tables and reservations:** floor plan and table statuses, reservation creation/updates, and seating.
- **POS orders:** dine-in or takeaway orders, modifiers, editable draft tickets, confirmation, and kitchen order tickets (KOTs).
- **Kitchen Display System:** ticket queue, station filters, preparation states, kitchen metrics, and live KDS updates over authenticated WebSockets.
- **Billing:** bill quotes with discounts, taxes and service charges; payments including split payments; invoices; payment summaries; and owner/manager refunds.
- **AI tools (Gemini):** waiter chat with optional draft-order creation, menu upsells, operational insights, kitchen triage, and the manager-led next-month profit plan.
- **Daily digest script:** command-line report of billing summary and low-stock alerts (`automation/workflows/daily_digest.py`).

## Agent workflow

In **AI Waiter & Insights**, select **Build profit plan**. The backend provides restaurant data to four specialist analyses (sales/menu, inventory, marketing, and kitchen), then asks a manager analysis to synthesize findings and actions that require owner approval. These are role-specific Gemini calls in one backend workflow, not separately deployed services. The plan does not apply operational changes.

The current data model has no recipe-level ingredient costing or recorded waste, and the plan's sales baseline uses all available POS history. Customer profiles and campaign response tracking are also absent. The workflow calls out these limitations rather than claiming verified margins, waste, or campaign performance.

## API and architecture

Restaurant-scoped API routes require a bearer access token and an `X-Restaurant-ID` header. The interactive API reference at `/docs` shows request and response schemas after startup.

| Area | Route prefix |
| --- | --- |
| Health | `/health` |
| Authentication | `/api/v1/auth` |
| Restaurants | `/api/v1/restaurants` |
| Staff | `/api/v1/staff` |
| Menu | `/api/v1/menu` |
| Inventory | `/api/v1/inventory` |
| Tables and reservations | `/api/v1/tables`, `/api/v1/reservations` |
| Orders | `/api/v1/orders` |
| KDS | `/api/v1/kds`, `/ws/kds/{restaurant_id}` |
| Billing | `/api/v1/billing` |
| AI | `/api/v1/ai` |

See [docs/API_GUIDE.md](docs/API_GUIDE.md) for endpoint details and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for implementation notes.

## Project layout

```text
backend/       FastAPI app, SQLAlchemy models/services, migrations, and tests
frontend/      Zero-build HTML/CSS/JavaScript POS
automation/    Operational digest workflow
docs/          API, architecture, and feature demo guides
docker-compose.yml
```
