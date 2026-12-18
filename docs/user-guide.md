# Staff User Guide – Dum Biryani House Operations Dashboard

Welcome to the **Dum Biryani House** Restaurant Operations Dashboard! This guide explains how restaurant staff and managers can manage voice orders, menu items, delivery zones, and customer notifications without needing technical knowledge.

---

## 1. Introduction
Our AI phone assistant, **Priya**, answers customer calls in **Tamil, Tanglish, and English**. When a customer places an order over the phone, the system automatically saves the order to Google Sheets, sends the customer their first WhatsApp confirmation, and displays the order here in your dashboard.

---

## 2. Signing In
1. Open the dashboard in your browser (for example, `http://localhost:5173`).
2. Enter your **Username** (default: `admin`) and **Password**.
3. Use the **Sun / Moon** icon in the top-right corner anytime to switch between **Light Mode** and **Dark Mode**.

---

## 3. How Customers Place Orders (Through Priya)
1. A customer calls the restaurant phone number.
2. Priya greets them, answers questions about our dishes and prices, and takes their order (Pickup/Takeaway or Delivery).
3. Priya confirms the items, quantities, address (for delivery), and total bill.
4. Once confirmed, the system sends the customer an initial **Order Taken** WhatsApp message and adds the order to the dashboard.

---

## 4. How to View Orders
1. Click **Order Management** in the left sidebar.
2. Use the search box to find an order by **Order ID**, **Customer Name**, or **Phone Number**.
3. Filter by status (**Order Taken**, **Processing**, **Completed**) or order type (**Delivery**, **Takeaway**).
4. Click the **Eye (View)** icon on any row to open the full order panel showing ordered items, delivery address, status history, and WhatsApp messages.

---

## 5. How to Verify Bills
1. Open an order's detail panel in **Order Management**.
2. Check the **Ordered Items** table: verify each dish's **Qty**, **Unit Price**, and **Subtotal**.
3. Confirm the **Total** matches the sum of items (plus delivery charge if applicable in **Delivery Management**).

---

## 6. How to Manage Order Records (Updating Status)
Every order goes through 3 simple stages:
1. **Order Taken** – New order received from phone/n8n.
2. **Processing** – Click **Mark Processing** when the kitchen starts preparing the order, then confirm in the popup. This automatically saves the update and sends a "being prepared" WhatsApp message to the customer.
3. **Completed** – Click **Mark Completed** when the order is ready for pickup or out for delivery. This updates records and sends the final completion WhatsApp message.

> **Tip:** You will never accidentally send the same WhatsApp update twice — the dashboard automatically blocks duplicate sends unless you explicitly click **Explicit Resend** on the **WhatsApp Management** page.

---

## 7. Managing Menu & Delivery Areas
- **Menu Management:** Click **Mark Sold Out** if a dish finishes during service, or **Edit** to update a price.
- **Delivery Management:** Search by pincode or city, add new delivery zones, or click **Disable / Enable** to pause delivery to an area.

---

## 8. How to Access Call Information & Peak Hours
1. On **Restaurant Overview**, check the **Peak Time Distribution (Hourly IST)** chart to see your busiest order and call hours across all 24 hours.
2. Click **Voice Call Management** in the sidebar to view **Main Call Analytics** (total calls, duration, AI/user latency, languages, inbound/outbound mix) and **AI Performance & Diagnostics**.
3. Click any call row to inspect the AI summary, customer details, original/translated transcripts, and recording player (when available).

---

## 9. Settings, Custom Logo & Execution Logs
- **Settings → Custom Brand Logo:** Upload a custom logo for your signed-in account (stored per account without changing other users' logos) or reset to the default Dum Biryani House logo.
- **Execution Logs:** Click **Clear** to dismiss resolved errors from the active dashboard view — every record remains safely archived in MongoDB (`Show Cleared / Archived`).

---

## 10. Troubleshooting Common Problems
| Problem | What to Do |
| :--- | :--- |
| **New orders from Google Sheets aren't showing yet** | Click the **Sync Now** button in the top bar to pull the latest rows immediately (automatic sync runs every 30 minutes). |
| **Page says "MongoDB is disconnected"** | Ask your administrator to verify the internet connection and MongoDB Atlas IP whitelist, then restart the backend. |
| **WhatsApp message shows "Failed"** | Open **WhatsApp Management**, inspect the error message, and click **Retry Send**. Once it succeeds, the message automatically moves to **Successful** and is removed from **Failed**. |
| **Bell icon has unread alerts** | Click the bell icon in the top bar to inspect recent alerts; click **×** or **Clear all** to dismiss them after checking. |

---

## 11. Frequently Asked Questions (FAQ)
- **Q: Should I send the first WhatsApp order confirmation from the dashboard?**  
  **A:** No. Our automation (n8n) already sends the initial confirmation when Priya finishes the call. Only use the dashboard for **Processing** and **Completed** updates.
- **Q: What happens if we add a new column in Google Sheets?**  
  **A:** During the next sync, the dashboard automatically detects the new column and displays it inside **Database Explorer** and **Schema History**.
- **Q: Can I still view orders if Priya (Sarvam AI) is temporarily offline?**  
  **A:** Yes! All synced orders, customers, and menu data are stored in our own database and remain available 24/7.
