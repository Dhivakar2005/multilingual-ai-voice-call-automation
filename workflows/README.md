# n8n Workflow – Dum Biryani House (`Priya`)

Using this workflow screenshot, build your own n8n workflow — or contact the repository owner (**Dhivakar G**) if you need help setting it up.

> **Note:** Raw workflow export files (`workflows/*.json`) are excluded from Git via `.gitignore` to keep private credentials, sheet IDs, and internal endpoints secure.

## n8n Workflow Screenshot

![n8n Workflow](n8n-workflow-ravca.png)

## How It Connects to This Repository

1. **Trigger & AI Order Extraction:** Receives confirmed order details from the **Sarvam AI (Priya)** voice agent.
2. **Google Sheets Persistence:** Appends structured rows to `Orders` (`status: "Confirmed"`), `Order_Items`, and `Customers` (and logs failures to `Sync_Failures`).
3. **Initial Confirmation:** Sends the initial **Order Taken** WhatsApp notification to the customer.
4. **Optional Real-Time Dashboard Push:** Calls `POST /api/webhooks/n8n` with header `X-Webhook-Secret` (otherwise synced automatically every 30 minutes via `APScheduler`).

For payload details and dashboard ownership rules, see [`docs/workflow-documentation.md`](../docs/workflow-documentation.md).
