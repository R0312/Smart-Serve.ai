# SmartServe AI — Architecture Overview

SmartServe AI is a multi-tenant **Agentic Restaurant POS Platform** built with FastAPI, async SQLAlchemy 2.0, PostgreSQL, WebSockets, and Google Gemini.

## Core Modules

1. **Multi-Tenant Authentication & Staff RBAC (`app/api/routes/auth.py`, `app/api/routes/staff.py`)**
   - JWT access tokens + rotating refresh token families with reuse detection (`RefreshToken`).
   - Tenant isolation via `X-Restaurant-ID` header and `require_role(...)` dependency (`OWNER`, `MANAGER`, `STAFF`, `KITCHEN`).
   - Staff invitation/creation, role promotion/demotion safeguards, and membership listing.

2. **Menu, Modifiers & Inventory (`app/api/routes/menu.py`, `app/api/routes/inventory.py`)**
   - Categories, dietary flags (`is_vegetarian`, `is_vegan`, `is_gluten_free`, `allergens`), kitchen routing stations (`MAIN`, `GRILL`, `BAR`, `DESSERT`), and configurable modifier groups/options.
   - Inventory tracking with optional `menu_item_id` linkage for automatic stock deduction on KOT confirmation and automatic 86ing when stock hits zero.
   - Low-stock alert feed (`/api/v1/inventory/alerts`).

3. **Tables, Floor Plan & Reservations (`app/api/routes/tables.py`)**
   - Section-based floor plan summary (`/api/v1/tables/floor-plan`), QR code tokens, and status lifecycle (`AVAILABLE`, `OCCUPIED`, `RESERVED`, `CLEANING`).
   - Reservations with party-size validation and one-step seating (`/api/v1/reservations/{id}/seat`).

4. **Orders, KOT & Real-Time Kitchen Display System (`app/api/routes/orders.py`, `app/api/routes/kds.py`)**
   - Multi-station KOT splitting on order confirmation (`/api/v1/orders/{id}/confirm`) and addendum firing (`/api/v1/orders/{id}/fire-kot`).
   - KDS workflow (`QUEUED` -> `PREPARING` -> `READY` -> `BUMPED`) synchronized with `OrderItem` and `Order` statuses.
   - Authenticated WebSocket feed at `/ws/kds/{restaurant_id}` broadcasting `kot.created` and `kot.updated` events in real time.

5. **Billing, Split Payments & Invoices (`app/api/routes/billing.py`)**
   - Dynamic bill quotes with flat/percentage discounts, tax rates, and service charges.
   - Split payments across `CASH`, `CARD`, `UPI`, `WALLET`, and `OTHER` with tip tracking, refund handling, automatic table release, itemized `Invoice` generation, and period revenue summaries.

6. **Gemini Agentic AI (`app/api/routes/ai.py`)**
   - Requires `GEMINI_API_KEY`.
   - Conversational AI waiter (`/api/v1/ai/waiter/chat`) capable of answering dietary questions and optionally creating/updating `DRAFT` orders directly from natural language.
   - Smart upsell recommendations (`/api/v1/ai/upsell`), operational insights (`/api/v1/ai/insights`), and live kitchen triage (`/api/v1/ai/kitchen-triage`).
