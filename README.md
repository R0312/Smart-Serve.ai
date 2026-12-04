# Smart-Serve.ai

SmartServe AI is a restaurant POS and operations platform with menu, inventory, tables, reservations, orders, kitchen, billing, and staff management. Optional Gemini agents support waiter chat, upselling, kitchen triage, operational insights, and a manager-led profit plan built from restaurant data.

## Run with Docker

Prerequisite: Docker Desktop with Compose enabled.

From the project directory, run:

```powershell
docker compose up --build
```

The backend applies database migrations at startup. Open:

- POS: <http://localhost:8000/pos/>
- Interactive API docs: <http://localhost:8000/docs>
- Health check: <http://localhost:8000/health/>

Stop the app with **Ctrl+C**. `docker compose down` stops the containers and keeps the database volume. Avoid `docker compose down -v` if you want to preserve restaurant data.

### Enable Gemini features

Create `.env` beside `docker-compose.yml` and add your Google AI Studio key:

```dotenv
GEMINI_API_KEY=your_gemini_api_key
```

Then rebuild/restart with `docker compose up --build`. Without the key, non-AI POS features still run, but Gemini actions return a configuration error. Do not commit `.env` or share the key.

## First run

1. Open the POS URL and choose **Register Restaurant**.
2. Create an owner account and restaurant. The first account receives the `OWNER` role.
3. Sign in and add menu items, inventory, tables, and staff.
4. Follow the [feature demo](docs/FEATURE_DEMO.md) to run an order through kitchen and payment, then try the AI tools.

There is no preloaded demo restaurant. Create one and add menu items to try the order and analytics flows.

## Features

- **Accounts and access:** registration, login, token refresh/logout, restaurant memberships, and role-checked access (`OWNER`, `MANAGER`, `STAFF`, `KITCHEN`).
- **Restaurant and staff administration:** restaurant records, staff membership management, role changes, and removal.
- **Menu:** categories, menu items, dietary flags, kitchen stations, modifier groups/options, and availability controls.
- **Inventory:** stock quantities and costs, reorder thresholds, low-stock alerts, adjustments, order-linked deductions, and marking a menu item unavailable when linked stock is depleted.
- **Tables and reservations:** floor plan, table statuses, reservation creation/updates, and seating.
- **POS orders:** dine-in/takeaway, modifiers, editable draft orders, confirmation, and kitchen order tickets (KOTs).
- **Kitchen Display System:** ticket queue, station filters, preparation statuses, kitchen metrics, and authenticated live updates over WebSockets.
- **Billing:** quotes with discounts, taxes, and service charges; split payments; invoices; payment summaries; and owner/manager refunds.
- **AI tools (Gemini):** waiter chat with optional draft-order creation, menu upsells, operational insights, kitchen triage, and a manager-led next-month profit plan.
- **Daily digest:** command-line billing summary and low-stock report (`automation/workflows/daily_digest.py`).

## Profit plan agents

In **AI Waiter & Insights**, select **Build profit plan**. Four specialist analyses (sales/menu, inventory, marketing, and kitchen) receive restaurant data; a manager analysis synthesizes their findings into a plan and actions that require owner approval. These are role-specific Gemini calls in one backend workflow, not separately deployed services. The plan does not apply operational changes.

The current data model has no recipe-level ingredient costing or recorded waste, so true item margins and waste cannot be measured. The plan uses all available POS history rather than a date-range comparison, and customer profiles or campaign response data are unavailable. It reports these limitations instead of presenting hypotheses as measured results.

## API and architecture

Restaurant-scoped routes require a bearer access token and an `X-Restaurant-ID` header. Use `/docs` to inspect request/response schemas after startup.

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

See [the API guide](docs/API_GUIDE.md), [architecture overview](docs/ARCHITECTURE.md), and [feature demo](docs/FEATURE_DEMO.md).

## Project layout

```text
backend/       FastAPI app, SQLAlchemy models/services, migrations, and tests
frontend/      Zero-build HTML/CSS/JavaScript POS
automation/    Operational digest workflow
docs/          API, architecture, and feature demo guides
docker-compose.yml
```
