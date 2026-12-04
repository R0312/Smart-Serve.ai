# SmartServe AI — API Quick Reference

Base URL: `http://localhost:8000`
POS Web UI: `http://localhost:8000/pos/`
Interactive OpenAPI docs: `http://localhost:8000/docs`

## Authentication Headers

For all restaurant-scoped POS endpoints, include:
- `Authorization: Bearer <access_token>`
- `X-Restaurant-ID: <restaurant_uuid>`

## Endpoint Groups

| Group | Prefix | Key Endpoints |
|---|---|---|
| Health | `/health` | `GET /health/`, `GET /health/database` |
| Auth | `/api/v1/auth` | `POST /register`, `POST /login`, `POST /refresh`, `POST /logout`, `GET /me`, `GET /memberships` |
| Restaurants | `/api/v1/restaurants` | `POST /`, `GET /`, `GET /{id}`, `PUT /{id}`, `DELETE /{id}` |
| Staff | `/api/v1/staff` | `GET /`, `POST /`, `PATCH /{membership_id}`, `DELETE /{membership_id}` |
| Menu | `/api/v1/menu` | `/categories`, `/modifier-groups`, `/items`, `PATCH /items/{id}/availability` |
| Inventory | `/api/v1/inventory` | `POST /`, `GET /`, `GET /alerts`, `PATCH /{id}`, `POST /{id}/adjust` |
| Tables & Reservations | `/api/v1` | `/tables`, `GET /tables/floor-plan`, `PATCH /tables/{id}/status`, `/reservations`, `POST /reservations/{id}/seat` |
| Orders | `/api/v1/orders` | `POST /`, `GET /`, `POST /{id}/items`, `POST /{id}/confirm`, `POST /{id}/fire-kot`, `PATCH /{id}/status` |
| KDS & WebSockets | `/api/v1/kds`, `/ws/kds/{restaurant_id}` | `GET /tickets`, `PATCH /tickets/{id}/status`, `GET /metrics`, `WS /ws/kds/{restaurant_id}?token=...` |
| Billing | `/api/v1/billing` | `POST /orders/{id}/quote`, `POST /orders/{id}/payments`, `POST /payments/{id}/refund`, `GET /orders/{id}/invoice`, `GET /summary` |
| Agentic AI (Gemini) | `/api/v1/ai` | `POST /waiter/chat`, `POST /upsell`, `GET /insights`, `POST /kitchen-triage`, `POST /profit-plan` |

The daily billing and low-stock digest can also be generated from the command line with `automation/workflows/daily_digest.py`; see [the feature demo](FEATURE_DEMO.md).
