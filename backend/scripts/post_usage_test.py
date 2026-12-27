import requests
import sys

API_BASE = "http://127.0.0.1:8000/api"
ADMIN = {"username": "admin", "password": "admin"}

s = requests.Session()
# login
r = s.post(f"{API_BASE}/auth/login/", json=ADMIN)
if r.status_code != 200:
    print("Login failed:", r.status_code, r.text)
    sys.exit(1)
token = r.json().get("token")
if not token:
    print("No token in login response:\n", r.text)
    sys.exit(1)
headers = {"Authorization": f"Token {token}", "Content-Type": "application/json"}

# find a warehouse stock with quantity>0
r = s.get(f"{API_BASE}/spare-parts/warehouse-stock/", headers=headers)
if r.status_code != 200:
    print("Failed to list warehouse stock:", r.status_code, r.text)
    sys.exit(1)
stocks = r.json()
print("warehouse-stock response type:", type(stocks))
print("warehouse-stock response preview:", stocks if isinstance(stocks, list) else list(stocks.items())[:5])
stock = None
if isinstance(stocks, list):
    for st in stocks:
        if isinstance(st, dict) and st.get("quantity", 0) > 0:
            stock = st
            break
        # handle case where items are stringified JSON
        if isinstance(st, str):
            try:
                import json as _json
                parsed = _json.loads(st)
                if parsed.get("quantity", 0) > 0:
                    stock = parsed
                    break
            except Exception:
                continue
else:
    # sometimes API returns paginated dict
    if isinstance(stocks, dict) and "results" in stocks:
        for st in stocks["results"]:
            if st.get("quantity", 0) > 0:
                stock = st
                break

if not stock:
    print("No warehouse stock with quantity > 0 found. Creating test spare part, warehouse, and stock...")
    # ensure spare part exists
    r_sp = s.get(f"{API_BASE}/spare-parts/spare-parts/", headers=headers)
    if r_sp.status_code != 200:
        print("Failed to list spare parts:", r_sp.status_code, r_sp.text)
        sys.exit(1)
    sps = r_sp.json()
    sp_id = None
    if isinstance(sps, list) and sps:
        sp_id = sps[0].get("id")
    elif isinstance(sps, dict) and sps.get("results"):
        sp_id = sps["results"][0].get("id")
    if not sp_id:
        # create spare part
        payload_sp = {"name": "TEST-SP", "code": "TEST-SP-001", "unit_price": 10}
        r_create_sp = s.post(f"{API_BASE}/spare-parts/spare-parts/", json=payload_sp, headers=headers)
        if r_create_sp.status_code not in (200,201):
            print("Failed to create spare part:", r_create_sp.status_code, r_create_sp.text)
            sys.exit(1)
        sp_id = r_create_sp.json().get("id")

    # ensure warehouse exists
    r_wh = s.get(f"{API_BASE}/spare-parts/warehouses/", headers=headers)
    if r_wh.status_code != 200:
        print("Failed to list warehouses:", r_wh.status_code, r_wh.text)
        sys.exit(1)
    whs = r_wh.json()
    wh_id = None
    if isinstance(whs, list) and whs:
        wh_id = whs[0].get("id")
    elif isinstance(whs, dict) and whs.get("results"):
        wh_id = whs["results"][0].get("id")
    if not wh_id:
        # need a branch id to create a warehouse
        r_br = s.get(f"{API_BASE}/branches/", headers=headers)
        if r_br.status_code != 200:
            print("Failed to list branches (needed to create warehouse):", r_br.status_code, r_br.text)
            sys.exit(1)
        brs = r_br.json()
        branch_id = None
        if isinstance(brs, list) and brs:
            branch_id = brs[0].get("id")
        elif isinstance(brs, dict) and brs.get("results"):
            branch_id = brs["results"][0].get("id")
        if not branch_id:
            print("No branches available; cannot create warehouse. Create a branch first.")
            sys.exit(1)
        payload_wh = {"name": "TEST-WH", "code": "TEST-WH-001", "branch": branch_id}
        r_create_wh = s.post(f"{API_BASE}/spare-parts/warehouses/", json=payload_wh, headers=headers)
        if r_create_wh.status_code not in (200,201):
            print("Failed to create warehouse:", r_create_wh.status_code, r_create_wh.text)
            sys.exit(1)
        wh_id = r_create_wh.json().get("id")

    # create warehouse stock
    payload_stock = {"spare_part": sp_id, "warehouse": wh_id, "quantity": 5, "unit_cost": 10}
    r_create_stock = s.post(f"{API_BASE}/spare-parts/warehouse-stock/", json=payload_stock, headers=headers)
    if r_create_stock.status_code in (200,201):
        stock = r_create_stock.json()
    else:
        print("Could not create warehouse stock (status):", r_create_stock.status_code)
        print(r_create_stock.text)
        # proceed with known spare_part and warehouse ids; the maintenance-usage create may get_or_create stock
        stock = {"spare_part": sp_id, "warehouse": wh_id, "id": None, "unit_cost": 10}
        # Try to create a supplier and a received purchase invoice to add stock
        print("Attempting to create supplier and purchase invoice to add stock...")
        r_sup = s.get(f"{API_BASE}/spare-parts/suppliers/", headers=headers)
        if r_sup.status_code != 200:
            print("Failed to list suppliers:", r_sup.status_code, r_sup.text)
        sups = r_sup.json() if r_sup.status_code == 200 else []
        sup_id = None
        if isinstance(sups, list) and sups:
            sup_id = sups[0].get("id")
        elif isinstance(sups, dict) and sups.get("results"):
            sup_id = sups["results"][0].get("id")
        if not sup_id:
            payload_sup = {"name": "TEST-SUP", "contact_person": "Tester", "phone": "0000000000", "address": "Test Address"}
            r_create_sup = s.post(f"{API_BASE}/spare-parts/suppliers/", json=payload_sup, headers=headers)
            if r_create_sup.status_code in (200,201):
                sup_id = r_create_sup.json().get("id")
            else:
                print("Failed to create supplier:", r_create_sup.status_code, r_create_sup.text)

        if sup_id:
            invoice_payload = {
                "invoice_number": "TEST-INV-001",
                "supplier": sup_id,
                "invoice_date": "2024-01-01",
                "total_amount": 50,
                "payment_type": "cash",
                "status": "received",
                "items": [
                    {"spare_part": sp_id, "quantity": 5, "unit_price": 10, "total": 50, "warehouse": wh_id, "quantity_received": 5}
                ]
            }
            r_inv = s.post(f"{API_BASE}/spare-parts/purchase-invoices/", json=invoice_payload, headers=headers)
            print("Create invoice status:", r_inv.status_code)
            print(r_inv.text)
            # After receiving, fetch warehouse-stock again
            r = s.get(f"{API_BASE}/spare-parts/warehouse-stock/", headers=headers)
            if r.status_code == 200:
                stocks = r.json()
                if isinstance(stocks, dict) and stocks.get("results"):
                    for st in stocks["results"]:
                        if st.get("spare_part") == sp_id and st.get("warehouse") == wh_id:
                            stock = st
                            break

# prepare payload
payload = {
    "maintenance": stock.get("maintenance") or 1,
    "spare_part": stock.get("spare_part"),
    "quantity_used": 1,
    "warehouse": stock.get("warehouse"),
    "unit_cost": stock.get("unit_cost") or 0,
    "total_cost": (stock.get("unit_cost") or 0) * 1,
}

print("Using stock:", stock)

r = s.post(f"{API_BASE}/spare-parts/maintenance-usage/", json=payload, headers=headers)
print("POST response status:", r.status_code)
print(r.text)

# check stock after
r2 = s.get(f"{API_BASE}/spare-parts/warehouse-stock/{stock.get('id')}/", headers=headers)
print("Stock after status:", r2.status_code)
print(r2.text)
