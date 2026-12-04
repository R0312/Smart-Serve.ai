# SmartServe AI Feature Demo

This walkthrough uses the browser POS and the API docs. It starts with a new restaurant and follows one order from menu setup through payment, then demonstrates the supporting operations and AI features.

## 1. Create the owner account

1. Open <http://localhost:8000/pos/> and choose **Register Restaurant**.
2. Enter owner name/email/password and restaurant name/email/phone/address.
3. Register, then sign in. The initial account is the restaurant owner.

## 2. Set up a menu and stock

1. Open **Menu / Stock / Staff → Menu**.
2. Add a category such as `Drinks` and menu items such as `Garden Burger` ($12) and `Lemonade` ($4). Set prep times and stations, for example `GRILL` and `BAR`; optionally mark dietary properties.
3. To demo modifiers, open `/docs`, create a modifier group at `POST /api/v1/menu/modifier-groups` with options in its `options` array, then create the menu item with that group's UUID in `modifier_group_ids`. The POS will show the modifier picker for that item.
4. Open **Inventory** and add stock items. Link an item to a menu item where appropriate, set quantity, reorder threshold, units per order, and cost per unit.
5. Adjust stock with the row controls. Set a quantity below the threshold and verify it appears in inventory alerts. Linked stock is deducted when a confirmed order is processed; depletion can make that menu item unavailable.

## 3. Add a table and reservation

1. Open **Tables & Reservations** and add table `A1` with a capacity of 4.
2. Create a reservation for a name, party size, and future date/time.
3. Use **Seat** on the reservation to assign an available table. The floor plan and table status update.

## 4. Run an order through POS and kitchen

1. Open **POS Terminal**, choose table `A1` for dine-in (or choose takeaway).
2. Add `Garden Burger` and `Lemonade` from the menu; change quantities or select modifiers if configured.
3. Select **Confirm & Fire KOT**. The order is confirmed and a kitchen ticket is created. Inventory linked to the sold items is deducted.
4. Open **Kitchen (KDS)**. The ticket appears, with its station and order items.
5. Select **Start Prep**, then **Mark Ready**, then **Bump / Served** as the kitchen progresses. KDS metrics update; connected screens receive ticket changes live.
6. Return to POS and use **Fire Addendum KOT** after adding another item to a confirmed order.

## 5. Quote, pay, and review the invoice

1. Select the active order and open **Discount / Quote**. Enter a discount, tax rate, or service charge and review the updated balance.
2. Choose **Pay / Split Bill**. Record one or more payments (for example, part by card and the remainder by cash) until the balance is paid.
3. Select **View Invoice** to review the itemized invoice.
4. Managers/owners can see billing totals in the AI view and billing API. Owners/managers can refund a payment from the API docs (`POST /api/v1/billing/payments/{payment_id}/refund`).

## 6. Try AI features

Set `GEMINI_API_KEY` in the root `.env`, restart the app, and sign in. AI requests require a working internet connection and Gemini access.

### Waiter chat and upsell

1. In **AI Waiter & Insights**, ask a menu question such as `What vegetarian options do you have?`.
2. To try order suggestions, ask for an item and quantity. The **Auto-create/add to Draft Order** checkbox controls whether suggestions modify a draft order.
3. From an order in POS, choose **AI Upsells**. Review a suggested pairing and select **Add** to add it to the draft.

### Operational insights and kitchen triage

1. Choose **Generate Insights** to analyze available POS revenue, popular items, kitchen metrics, and low-stock alerts.
2. Open **Kitchen (KDS)** and choose **AI Kitchen Triage** to request a priority order and batching tips for active tickets.

### Coordinated profit-improvement agents

1. In **AI Waiter & Insights**, click **Build profit plan**.
2. Review the manager summary and the four specialist sections: sales/menu, inventory, marketing, and kitchen operations.
3. Review **Actions requiring owner approval** and the assumptions. Recommendations remain proposals; this feature does not change prices, place purchases, launch campaigns, or alter kitchen settings.

## 7. Staff and roles

From **Menu / Stock / Staff → Staff**, an owner can add team members and assign supported roles. Review the resulting membership and role permissions by signing in with the team member's account. API access uses the same role checks; trying an owner-only operation with a staff account should be rejected.

## 8. Run the daily digest

With the app running, execute from PowerShell (replace values with the owner account and restaurant ID):

```powershell
python .\automation\workflows\daily_digest.py `
  --base-url http://localhost:8000 `
  --email owner@example.com `
  --password "your-password" `
  --restaurant-id YOUR_RESTAURANT_UUID
```

The script prints a JSON billing summary and low-stock alert list. Find the restaurant UUID in the registration response or the authenticated memberships endpoint.

## API demo and troubleshooting

Open <http://localhost:8000/docs> to make authenticated requests and inspect schemas. First register/login, then use the access token as `Bearer <token>` and include `X-Restaurant-ID: <restaurant UUID>` for restaurant-scoped endpoints.

- `GET /health/` should return `200` when the backend is running.
- `GET /health/database` checks database connectivity.
- If the app is at `/pos/**` and returns 404, remove `**`; use exactly `/pos/`.
- If an AI action reports that Gemini is not configured, put `GEMINI_API_KEY=...` in the root `.env` (next to `docker-compose.yml`) and restart Compose.
- Keep the same database volume between runs; `docker compose down -v` deletes persisted database data.
