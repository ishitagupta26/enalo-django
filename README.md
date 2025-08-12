#  Tally Integration API – README

This Django-based API connects to Tally on `http://localhost:9000` to fetch and parse invoice, ledger, and combined data.

---

-->Notes
1.Ensure Tally is running and listening on port 9000.

2.All API calls post XML requests to Tally and parse the XML response into structured JSON.

3.Data is cleaned and optionally saved into the Django backend depending on the endpoint.

##  1. Import Sales Invoice for a Specific Party

- URL: `/api/import-tally-invoice/`  
- Method: `POST`  
- Purpose: Fetches a single invoice for `"Ganesh Gupta"` from Tally and saves it in the database.

Request Body: 
_None_

Response:
```json
{
  "success": true,
  "invoice_id": 3,
  "invoice": { ...full invoice data... }
}


2. Get Invoice by ID
URL: /api/get-invoice/<int:invoice_id>/

Method: GET

Purpose: Retrieve full details of a previously saved invoice using its id.
Response:
{
  "success": true,
  "invoice": {
    "invoice_number": "INV-001",
    "contact_legal_name": "Ganesh Gupta",
    ...
    "entries": [...],
    "additional_charges": [...]
  }
}

3. Import All Sales Invoices
URL: /api/import-tally-all-sales-invoices/

Method: POST

Purpose: Fetches and returns all sales vouchers from Tally (does not save to DB).

Request Body:
None

Response:
{
  "success": true,
  "invoices": [
    {
      "invoice_number": "...",
      "entries": [...],
      ...
    }
  ]
}

4. Import All Customer/Supplier Ledgers
URL: /api/import-tally-customer-ledgers/

Method: POST

Purpose: Fetches ledgers of all customers and suppliers from Tally.

Request Body:
None

Response:
{
  "success": true,
  "customer_ledgers": [
    {
      "name": "Ganesh Gupta",
      "gstin": "...",
      "phone": "...",
      ...
    }
  ]
}

5. Import Combined Sales & Ledgers
URL: /api/import-tally-sales-and-ledgers/

Method: POST

Purpose: Fetches both all sales invoices and customer/supplier ledgers together in one API.

Request Body:
None

Response:
{
  "success": true,
  "sales_invoices": [...],
  "customer_ledgers": [...]
}

