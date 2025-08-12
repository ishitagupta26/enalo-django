import json
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from pathlib import Path
from .models import Invoice, InvoiceEntry, Organization,InvoiceAdditionalCharges
from django.shortcuts import get_object_or_404
from datetime import datetime
# ✅ Extract any Tally line errors for debugging
import xml.etree.ElementTree as ET
# ✅ Extra imports for auto fetch
import requests
import xml.etree.ElementTree as ET
import html



def xml_to_dict(element):
    """
    Recursively converts XML ElementTree to Python dict.
    """
    data = {}
    for child in element:
        child_data = xml_to_dict(child) if len(child) else (child.text.strip() if child.text and child.text.strip() else None)
        if child.tag in data:
            if isinstance(data[child.tag], list):
                data[child.tag].append(child_data)
            else:
                data[child.tag] = [data[child.tag], child_data]
        else:
            data[child.tag] = child_data
    return data
def parse_full_ledger(ledger):
    # Ledger Name
    ledger_name = ledger.get("@NAME")
    if not ledger_name:
        lang_name = ledger.get("LANGUAGENAME.LIST", {})
        if isinstance(lang_name, dict):
            name_list = lang_name.get("NAME.LIST", {})
            if isinstance(name_list, dict):
                ledger_name = name_list.get("NAME", "")

    # Address
    address_data = ledger.get("ADDRESS.LIST", {})
    if isinstance(address_data, dict):
        address_data = address_data.get("ADDRESS", "")
    elif isinstance(address_data, list):
        address_data = [addr.get("ADDRESS", "") if isinstance(addr, dict) else addr for addr in address_data]

    # Multiple Addresses
    multi_address_list = ledger.get("LEDMULTIADDRESSLIST.LIST", [])
    parsed_multi_addresses = []
    if isinstance(multi_address_list, dict):
        parsed_multi_addresses.append(_parse_multi_address(multi_address_list))
    elif isinstance(multi_address_list, list):
        for addr_block in multi_address_list:
            if isinstance(addr_block, dict):
                parsed_multi_addresses.append(_parse_multi_address(addr_block))

    # Contact Info
    phone = ledger.get("PHONENUMBER", "")
    mobile = ledger.get("MOBILENUMBER", "")
    ledger_mobile = ledger.get("LEDGERMOBILE", "")
    contact_person = ledger.get("LEDGERCONTACT", "")
    phone_final = ledger_mobile or mobile or phone

    contact_details_list = ledger.get("CONTACTDETAILS.LIST", {})
    if isinstance(contact_details_list, dict):
        phone_final = contact_details_list.get("PHONENUMBER", phone_final)
    elif isinstance(contact_details_list, list) and contact_details_list:
        first_contact = contact_details_list[0]
        if isinstance(first_contact, dict):
            phone_final = first_contact.get("PHONENUMBER", phone_final)

    # GST Details
    gst_details = ledger.get("LEDGSTREGDETAILS.LIST", {})
    gstin = place_of_supply = gst_reg_type = ""
    if isinstance(gst_details, dict):
        gstin = gst_details.get("GSTIN", "")
        place_of_supply = gst_details.get("PLACEOFSUPPLY", "")
        gst_reg_type = gst_details.get("GSTREGISTRATIONTYPE", "")
    elif isinstance(gst_details, list) and gst_details:
        latest = sorted(gst_details, key=lambda x: x.get("APPLICABLEFROM", ""), reverse=True)[0]
        gstin = latest.get("GSTIN", "")
        place_of_supply = latest.get("PLACEOFSUPPLY", "")
        gst_reg_type = latest.get("GSTREGISTRATIONTYPE", "")

    # Payment Details
    payment_details = ledger.get("PAYMENTDETAILS.LIST", {})
    upi_id = account_no = ifsc_code = bank_name = ""
    if isinstance(payment_details, dict):
        upi_id = payment_details.get("VIRTUALPAYMENTADDRESS", "")
        account_no = payment_details.get("ACCOUNTNUMBER", "")
        ifsc_code = payment_details.get("IFSCODE", "")
        bank_name = payment_details.get("BANKNAME", "")

    # Clean ledger
    ledger_data = {
        "name": ledger_name,
        "parent_group": ledger.get("PARENT", ""),
        "opening_balance": ledger.get("OPENINGBALANCE", ""),
        "closing_balance": ledger.get("CLOSINGBALANCE", ""),
        "email": ledger.get("EMAIL", ""),
        "phone": phone_final,
        "contact_person": contact_person,
        "gstin": gstin,
        "place_of_supply": place_of_supply,
        "gst_registration_type": gst_reg_type,
        "address": address_data,
        "multiple_addresses": parsed_multi_addresses if parsed_multi_addresses else None,
        "state": ledger.get("STATENAME", ""),
        "pincode": ledger.get("PINCODE", ""),
        "upi_id": upi_id,
        "account_no": account_no,
        "ifsc_code": ifsc_code,
        "bank_name": bank_name,
        "pan_number": ledger.get("INCOMETAXNUMBER", "")
    }
    return {k: v for k, v in ledger_data.items() if v}

def _parse_multi_address(addr_block):
    """Helper to parse each multi-address block"""
    addr_name = addr_block.get("ADDRESSNAME", "")
    addr_lines = addr_block.get("ADDRESS.LIST", "")
    if isinstance(addr_lines, dict):
        addr_lines = addr_lines.get("ADDRESS", "")
    elif isinstance(addr_lines, list):
        addr_lines = [a.get("ADDRESS", "") if isinstance(a, dict) else a for a in addr_lines]
    return {
        "type": addr_name,
        "address": addr_lines,
        "state": addr_block.get("STATE", ""),
        "pincode": addr_block.get("PINCODE", ""),
        "place_of_supply": addr_block.get("PLACEOFSUPPLY", "")
    }

@csrf_exempt
def import_tally_invoice(request):
    print("🚨 VIEW CALLED")

    try:
        xml_request = """ 
        <ENVELOPE>
          <HEADER>
            <VERSION>1</VERSION>
            <TALLYREQUEST>Export</TALLYREQUEST>
            <TYPE>Collection</TYPE>
            <ID>Sales Vouchers with Inventory</ID>
          </HEADER>
          <BODY>
            <DESC>
              <STATICVARIABLES>
                <SVFROMDATE>20250701</SVFROMDATE>
                <SVTODATE>20250731</SVTODATE>
                <EXPLODEFLAG>Yes</EXPLODEFLAG>
                <SVEXPORTFORMAT>XML</SVEXPORTFORMAT>
              </STATICVARIABLES>
              <TDL>
                <TDLMESSAGE>
                  <COLLECTION NAME="Sales Vouchers with Inventory" ISMODIFY="No" ISINITIALIZE="Yes">
                    <TYPE>Voucher</TYPE>
                    <CHILDOF>Sales</CHILDOF>
                    <BELONGSTO>Yes</BELONGSTO>
                    <FILTER>FilterGanesh</FILTER>
                    <FETCH>*</FETCH>
                    <FETCH>ALLINVENTORYENTRIES.LIST.*</FETCH>
                    <FETCH>LEDGERENTRIES.LIST.*</FETCH>
                  </COLLECTION>
                  <SYSTEM TYPE="Formulae" NAME="FilterGanesh">
                    $PartyLedgerName = "Ganesh Gupta"
                  </SYSTEM>
                </TDLMESSAGE>
              </TDL>
            </DESC>
          </BODY>
        </ENVELOPE>
        """

        # Fetch XML from Tally
        try:
            response = requests.post("http://localhost:9000", data=xml_request, timeout=10)
        except requests.exceptions.ConnectionError:
            return JsonResponse({"success": False, "error": "Tally not running or port 9000 not open"}, status=500)

        if response.status_code != 200:
            return JsonResponse({"success": False, "error": f"Tally returned {response.status_code}"}, status=500)

        cleaned_xml = html.unescape(response.text)
        try:
            root = ET.fromstring(cleaned_xml)
        except ET.ParseError as e:
            return JsonResponse({"success": False, "error": f"XML Parse error: {e}"}, status=500)

        def xml_to_dict(element):
            data = {}
            for child in element:
                child_data = xml_to_dict(child) if len(child) else (child.text.strip() if child.text and child.text.strip() else None)
                if child.tag in data:
                    if isinstance(data[child.tag], list):
                        data[child.tag].append(child_data)
                    else:
                        data[child.tag] = [data[child.tag], child_data]
                else:
                    data[child.tag] = child_data
            return data

        parsed_data = xml_to_dict(root)

        voucher = parsed_data.get("BODY", {}).get("DATA", {}).get("COLLECTION", {}).get("VOUCHER", {})
        if isinstance(voucher, list):
            voucher = voucher[0]

        # 🔹 Use the same parsing logic as all invoices
        invoice_dict = parse_full_invoice(voucher)

        # 🔹 Save Invoice to DB
        org, _ = Organization.objects.get_or_create(name=invoice_dict.get("organization", "") or "Default Org")
        invoice_obj = Invoice.objects.create(
            organization=org,
            invoice_number=invoice_dict["invoice_number"],
            contact_legal_name=invoice_dict["contact_legal_name"],
            reference_no=invoice_dict["reference_no"],
            tally_dispatch_doc_no=invoice_dict["dispatch_doc_no"],
            tally_dispatch_through=invoice_dict["shipped_by"],
            tally_final_destination=invoice_dict["final_destination"],
            tally_carrier_agent=invoice_dict["carrier_agent"],
            tally_bill_of_lading_no=invoice_dict["bill_of_lading_no"],
            tally_bill_of_lading_date=invoice_dict["bill_of_lading_date"],
            tally_motor_vehicle_no=invoice_dict["motor_vehicle_no"],
            tally_terms_of_delivery=invoice_dict["terms_of_delivery"],
            buyer_name=invoice_dict["buyer_name"],
            buyer_pan=invoice_dict["buyer_pan"],
            billing_address=invoice_dict["billing_address"],
            billing_address_state=invoice_dict["billing_address_state"],
            billing_address_pin_code=invoice_dict["billing_address_pin_code"],
            receive_type=invoice_dict["receive_type"],
            shipping_address=invoice_dict["shipping_address"],
            shipping_address_state=invoice_dict["shipping_address_state"],
            shipping_address_pin_code=invoice_dict["shipping_address_pin_code"],
            tally_shipping_note=invoice_dict["shipping_note"],
            invoice_amount=invoice_dict["invoice_amount"],
            sub_total=invoice_dict["sub_total"],
            total_taxable_amount=invoice_dict["total_taxable_amount"],
            reverse_charge=invoice_dict["reverse_charge"],
            invoice_payment_status=invoice_dict["payment_status"],
            place_of_supply=invoice_dict["place_of_supply"],
            customer_notes=invoice_dict["customer_notes"],
            invoice_issue_date=invoice_dict["invoice_issue_date"],
            stripe_invoice_id=invoice_dict["stripe_invoice_id"],
        )

        # 🔹 Add entries
        for e in invoice_dict["entries"]:
            InvoiceEntry.objects.create(invoice=invoice_obj, **e)

        # 🔹 Add additional charges
        for ac in invoice_dict["additional_charges"]:
            InvoiceAdditionalCharges.objects.create(
                invoice=invoice_obj,
                description=ac["description"],
                charge=ac["amount"],
                tax_rate=ac["tax_rate"]
            )

        return JsonResponse({
            "success": True,
            "invoice_id": invoice_obj.id,
            "invoice": invoice_dict
        })


    except Exception as e:
        import traceback
        return JsonResponse({"success": False, "error": str(e), "trace": traceback.format_exc()})

def get_invoice_by_id(request, invoice_id):
    invoice = get_object_or_404(Invoice, id=invoice_id)
    entries = InvoiceEntry.objects.filter(invoice=invoice)
    additional_charges = InvoiceAdditionalCharges.objects.filter(invoice=invoice)

    data = {
        "invoice_number": invoice.invoice_number,
        "contact_legal_name": invoice.contact_legal_name,
        "organization": invoice.organization.name if invoice.organization else "",
        "reference_no": invoice.reference_no,
        "dispatch_doc_no": invoice.tally_dispatch_doc_no,
        "shipped_by": invoice.tally_dispatch_through,
        "final_destination": invoice.tally_final_destination,
        "carrier_agent": invoice.tally_carrier_agent,
        "bill_of_lading_no": invoice.tally_bill_of_lading_no,
        "bill_of_lading_date": invoice.tally_bill_of_lading_date.strftime("%Y-%m-%d") if invoice.tally_bill_of_lading_date else "",
        "motor_vehicle_no": invoice.tally_motor_vehicle_no,
        "terms_of_delivery": invoice.tally_terms_of_delivery,
        "buyer_name": invoice.buyer_name,
        "buyer_pan": invoice.buyer_pan,
        "billing_address": invoice.billing_address,
        "billing_address_state": invoice.billing_address_state,
        "billing_address_pin_code": invoice.billing_address_pin_code,
        "receive_type": invoice.receive_type,
        "shipping_address": invoice.shipping_address,
        "shipping_address_state": invoice.shipping_address_state,
        "shipping_address_pin_code": invoice.shipping_address_pin_code,
        "shipping_note": invoice.tally_shipping_note,
        "invoice_amount": invoice.invoice_amount,
        "sub_total": invoice.sub_total,
        "total_taxable_amount": invoice.total_taxable_amount,
        "reverse_charge": invoice.reverse_charge,
        "payment_status": invoice.invoice_payment_status,
        "place_of_supply": invoice.place_of_supply,
        "customer_notes": invoice.customer_notes,
        "created_at": invoice.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        "invoice_issue_date": invoice.invoice_issue_date.strftime("%Y-%m-%d") if invoice.invoice_issue_date else "",
        "stripe_invoice_id": invoice.stripe_invoice_id,
        "entries": [
            {
                "item_name": e.item_name,
                "item_type": e.item_type,
                "description": e.description,
                "quantity": e.quantity,
                "unit_price": e.unit_price,
                "unit": e.unit,
                "hsn_sac": e.hsn_sac,
                "tax_rate": e.tax_rate,
                "tax_amount": e.tax_amount,
                "total_amount": e.total_amount,
                "taxable_amount": e.taxable_amount,
                "cgst": e.cgst,
                "sgst": e.sgst,
                "igst": e.igst,
                "cgst_amount": e.cgst_amount,
                "sgst_amount": e.sgst_amount,
                "igst_amount": e.igst_amount,
            }
            for e in entries
        ],
        "additional_charges": [
            {"description": ac.description, "amount": ac.charge, "tax_rate": ac.tax_rate}
            for ac in additional_charges
        ]
    }

    return JsonResponse({"success": True, "invoice": data})

def parse_full_invoice(voucher):
    def safe_get(obj, key, default=""):
        if isinstance(obj, dict):
            return obj.get(key, default)
        elif isinstance(obj, list) and len(obj) > 0:
            return obj[0].get(key, default) if isinstance(obj[0], dict) else default
        return default

    def safe_date(date_str):
        try:
            return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:]}"
        except:
            return date_str

    party_name = voucher.get("PARTYLEDGERNAME", "")

    invoice_data = {
        "invoice_number": voucher.get("VOUCHERNUMBER", ""),
        "contact_legal_name": party_name,
        "organization": "",
        "reference_no": voucher.get("REFERENCE", ""),
        "dispatch_doc_no": voucher.get("BASICSHIPDOCUMENTNO", ""),
        "shipped_by": voucher.get("BASICSHIPPEDBY", ""),
        "final_destination": voucher.get("BASICFINALDESTINATION", ""),
        "carrier_agent": voucher.get("EICHECKPOST", ""),
        "bill_of_lading_no": voucher.get("BILLOFLADINGNO", ""),
        "bill_of_lading_date": safe_date(voucher.get("BILLOFLADINGDATE", "")),
        "motor_vehicle_no": voucher.get("BASICSHIPVESSELNO", ""),
        "terms_of_delivery": safe_get(voucher.get("BASICORDERTERMS.LIST", {}), "BASICORDERTERMS", ""),
        "buyer_name": voucher.get("PARTYNAME", ""),
        "buyer_pan": voucher.get("BUYERPINNUMBER", ""),
        "billing_address": safe_get(voucher.get("ADDRESS.LIST", {}), "ADDRESS", ""),
        "billing_address_city": "",
        "billing_address_state": voucher.get("STATENAME", ""),
        "billing_address_pin_code": voucher.get("PARTYPINCODE", ""),
        "receive_type": voucher.get("BASICDUEDATEOFPYMT", ""),
        "shipping_address": safe_get(voucher.get("CONSIGNEEADDRESS.LIST", {}), "ADDRESS", ""),
        "shipping_address_city": "",
        "shipping_address_pin_code": voucher.get("CONSIGNEEPINCODE", ""),
        "shipping_address_state": voucher.get("CONSIGNEESTATENAME", ""),
        "shipping_note": safe_get(voucher.get("INVOICEDELNOTES.LIST", {}), "BASICSHIPDELIVERYNOTE", ""),
        "invoice_amount": 0,
        "sub_total": 0,
        "total_taxable_amount": 0,
        "reverse_charge": "Yes" if safe_get(voucher, "GSTOVRDNISREVCHARGEAPPL") == "Applicable" else "No",
        "payment_status": "due",
        "place_of_supply": voucher.get("PLACEOFSUPPLY", ""),
        "customer_notes": voucher.get("NARRATION", ""),
        "created_at": "",
        "invoice_issue_date": safe_date(voucher.get("DATE", "")),
        "stripe_invoice_id": voucher.get("GUID", ""),
        "entries": [],
        "additional_charges": [],
        "tax_rate": 0,
        "tax_amount": 0
    }

    # Entries & Subtotal
    total_amount_sum = 0
    taxable_amount_sum = 0
    inventories = voucher.get("ALLINVENTORYENTRIES.LIST", [])
    if isinstance(inventories, dict):
        inventories = [inventories]
    elif not inventories:
        inventories = []
    for inv in inventories:
        qty_str = safe_get(inv, "ACTUALQTY", "0")
        qty_parts = str(qty_str).split()
        quantity = float(qty_parts[0]) if qty_parts else 0
        unit = qty_parts[1] if len(qty_parts) > 1 else ""

        rate_str = safe_get(inv, "RATE", "0")
        try:
            unit_price = float(str(rate_str).split("/")[0]) if rate_str else 0
        except:
            unit_price = 0

        total_amount = float(safe_get(inv, "AMOUNT", 0) or 0)
        taxable_amount = float(safe_get(inv, "GSTOVRDNASSESSABLEVALUE", safe_get(inv, "AMOUNT", 0)) or 0)

        total_amount_sum += total_amount
        taxable_amount_sum += taxable_amount
        # 🔹 GST Extraction from RATEDETAILS.LIST
        cgst = sgst = igst = 0
        cgst_amount = sgst_amount = igst_amount = 0
        ratedetails = inv.get("RATEDETAILS.LIST", [])
        if isinstance(ratedetails, dict):
            ratedetails = [ratedetails]

        for rate in ratedetails:
            head = safe_get(rate, "GSTRATEDUTYHEAD", "").upper()
            rate_val = float(safe_get(rate, "GSTRATE", 0) or 0)
            if head == "CGST":
                cgst = rate_val
                cgst_amount = taxable_amount * cgst / 100
            elif head in ["SGST", "SGST/UTGST"]:
                sgst = rate_val
                sgst_amount = taxable_amount * sgst / 100
            elif head == "IGST":
                igst = rate_val
                igst_amount = taxable_amount * igst / 100

        # 🔹 Decide which tax applies (IGST vs CGST+SGST)
        if igst > 0:
            tax_rate_total = igst
            tax_amount_total = igst_amount
            cgst = sgst = 0
            cgst_amount = sgst_amount = 0
        else:
            tax_rate_total = cgst + sgst
            tax_amount_total = cgst_amount + sgst_amount
            igst = 0
            igst_amount = 0

        # 🔹 Append entry
        invoice_data["entries"].append({
            "item_name": safe_get(inv, "STOCKITEMNAME", ""),
            "item_type": safe_get(inv, "GSTOVRDNTYPEOFSUPPLY", ""),
            "description": safe_get(inv.get("BASICUSERDESCRIPTION.LIST", {}), "BASICUSERDESCRIPTION", ""),
            "quantity": quantity,
            "unit_price": unit_price,
            "unit": unit,
            "hsn_sac": safe_get(inv, "GSTHSNNAME", ""),
            "tax_rate": tax_rate_total,
            "tax_amount": tax_amount_total,
            "discount_rate": None,
            "discount_amount": None,
            "discount_type": "percentage",
            "total_amount": total_amount,
            "taxable_amount": taxable_amount,
            "cgst": cgst,
            "sgst": sgst,
            "igst": igst,
            "cgst_amount": cgst_amount,
            "sgst_amount": sgst_amount,
            "igst_amount": igst_amount
        })

    invoice_data["sub_total"] = total_amount_sum
    invoice_data["total_taxable_amount"] = taxable_amount_sum

    # Additional charges & tax
    ledger_entries = voucher.get("LEDGERENTRIES.LIST", [])
    if isinstance(ledger_entries, dict):
        ledger_entries = [ledger_entries]
    elif not ledger_entries:
        ledger_entries = []

    cgst_rate = cgst_amount = 0
    sgst_rate = sgst_amount = 0
    igst_rate = igst_amount = 0
    total_additional = 0

    for led in ledger_entries:
        desc_raw = safe_get(led, "LEDGERNAME", "")
        desc_lower = desc_raw.lower()
        amt = float(safe_get(led, "AMOUNT", 0) or 0)

        # Skip Party Ledger
        if desc_lower == party_name.lower():
            continue

        # Tax logic
        if "igst" in desc_lower:
            igst_rate = float(safe_get(led, "GSTTAXRATE", 0))
            igst_amount += abs(amt)
            continue
        elif "cgst" in desc_lower:
            cgst_rate = float(safe_get(led, "GSTTAXRATE", 0))
            cgst_amount += abs(amt)
            continue
        elif "sgst" in desc_lower or "utgst" in desc_lower:
            sgst_rate = float(safe_get(led, "GSTTAXRATE", 0))
            sgst_amount += abs(amt)
            continue

        # Additional charge
        invoice_data["additional_charges"].append({
            "description": desc_raw,
            "amount": amt,
            "tax_rate": safe_get(led, "GSTTAXRATE", 0)
        })
        total_additional += amt

        # 🔹 Tax Logic - Always one type present
            # 🔹 Determine GST type & charges_gst
        if igst > 0:
            gst_type = "IGST"
            charges_gst_value = igst_amount
            invoice_tax_rate = igst
            invoice_tax_amount = igst_amount
            cgst_amount = 0
            sgst_amount = 0
        else:
            gst_type = "CGST+SGST"
            charges_gst_value = cgst_amount + sgst_amount
            invoice_tax_rate = cgst + sgst
            invoice_tax_amount = cgst_amount + sgst_amount
            igst_amount = 0

        # Add fields to invoice
        invoice_data["charges_gst"] = charges_gst_value
        invoice_data["gst_type"] = gst_type  # NEW field for type
        invoice_data["tax_rate"] = invoice_tax_rate  # ✅ Only correct one
        invoice_data["tax_amount"] = invoice_tax_amount  # ✅ Only correct one

        # Remove duplicate tax_rate & tax_amount at bottom
        # (Ensure not adding again later)

        # Final invoice amount
        invoice_data["invoice_amount"] = total_amount_sum + total_additional + charges_gst_value

    return invoice_data

    
@csrf_exempt
def import_tally_all_sales_invoices(request):
    """
    Fetch all Sales invoices from Tally with full details (same as single invoice).
    """
    xml_request = """
    <ENVELOPE>
      <HEADER>
        <VERSION>1</VERSION>
        <TALLYREQUEST>Export</TALLYREQUEST>
        <TYPE>Collection</TYPE>
        <ID>All Sales Vouchers</ID>
      </HEADER>
      <BODY>
        <DESC>
          <STATICVARIABLES>
            <SVFROMDATE>20250701</SVFROMDATE>
            <SVTODATE>20250731</SVTODATE>
            <EXPLODEFLAG>Yes</EXPLODEFLAG>
            <SVEXPORTFORMAT>XML</SVEXPORTFORMAT>
          </STATICVARIABLES>
          <TDL>
            <TDLMESSAGE>
              <COLLECTION NAME="All Sales Vouchers" ISMODIFY="No" ISINITIALIZE="Yes">
                <TYPE>Voucher</TYPE>
                <CHILDOF>Sales</CHILDOF>
                <BELONGSTO>Yes</BELONGSTO>
                <FETCH>*</FETCH>
                <FETCH>ALLINVENTORYENTRIES.LIST.*</FETCH>
                <FETCH>LEDGERENTRIES.LIST.*</FETCH>
              </COLLECTION>
            </TDLMESSAGE>
          </TDL>
        </DESC>
      </BODY>
    </ENVELOPE>
    """

    # 🔹 Request from Tally
    try:
        response = requests.post("http://localhost:9000", data=xml_request, timeout=10)
        if response.status_code != 200:
            return JsonResponse({"success": False, "error": f"Tally returned {response.status_code}"}, status=500)
    except requests.exceptions.ConnectionError:
        return JsonResponse({"success": False, "error": "Tally not running"}, status=500)

    # 🔹 Parse XML response
    cleaned_xml = html.unescape(response.text)
    try:
        root = ET.fromstring(cleaned_xml)
    except ET.ParseError as e:
        return JsonResponse({"success": False, "error": f"XML Parse error: {e}"}, status=500)

    def xml_to_dict(element):
        data = {}
        for child in element:
            child_data = xml_to_dict(child) if len(child) else (child.text.strip() if child.text and child.text.strip() else None)
            if child.tag in data:
                if isinstance(data[child.tag], list):
                    data[child.tag].append(child_data)
                else:
                    data[child.tag] = [data[child.tag], child_data]
            else:
                data[child.tag] = child_data
        return data

    parsed_data = xml_to_dict(root)

    # 🔹 Save locally (optional)
    file_path = Path(__file__).resolve().parent / "tally_all_response.json"
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(parsed_data, f, indent=4, ensure_ascii=False)

    with open(file_path, "r") as f:
        data = json.load(f)

    vouchers = data.get("BODY", {}).get("DATA", {}).get("COLLECTION", {}).get("VOUCHER", [])
    if isinstance(vouchers, dict):
        vouchers = [vouchers]  # Ensure list

    # 🔹 Parse each voucher with helper
    all_invoices_data = [parse_full_invoice(voucher) for voucher in vouchers]

    return JsonResponse({"success": True, "invoices": all_invoices_data})
@csrf_exempt
def import_tally_customer_ledgers(request):
    xml_request = """
    <ENVELOPE>
    <HEADER>
        <VERSION>1</VERSION>
        <TALLYREQUEST>Export</TALLYREQUEST>
        <TYPE>Collection</TYPE>
        <ID>AllCustomerSupplierLedgers</ID>
    </HEADER>
    <BODY>
        <DESC>
            <STATICVARIABLES>
                <SVEXPORTFORMAT>SysName:XML</SVEXPORTFORMAT>
            </STATICVARIABLES>
            <TDL>
                <TDLMESSAGE>
                    <COLLECTION NAME="AllCustomerSupplierLedgers" ISMODIFY="No">
                        <TYPE>Ledger</TYPE>
                        <BELONGSTO>Yes</BELONGSTO>

                        <!-- 🔹 Basic Info -->
                        <NATIVEMETHOD>NAME</NATIVEMETHOD>
                        <NATIVEMETHOD>PARENT</NATIVEMETHOD>
                        <NATIVEMETHOD>OPENINGBALANCE</NATIVEMETHOD>
                        <NATIVEMETHOD>CLOSINGBALANCE</NATIVEMETHOD>
                        <NATIVEMETHOD>EMAIL</NATIVEMETHOD>
                        <NATIVEMETHOD>ADDRESS.LIST</NATIVEMETHOD>
                        <NATIVEMETHOD>STATENAME</NATIVEMETHOD>
                        <NATIVEMETHOD>PINCODE</NATIVEMETHOD>
                        <NATIVEMETHOD>LEDMULTIADDRESSLIST.LIST</NATIVEMETHOD>



                        <!-- 🔹 Contact Info -->
                        <NATIVEMETHOD>PHONENUMBER</NATIVEMETHOD>
                        <NATIVEMETHOD>MOBILENUMBER</NATIVEMETHOD>
                        <NATIVEMETHOD>CONTACTNAME</NATIVEMETHOD>
                        <NATIVEMETHOD>LEDGERCONTACT.LIST</NATIVEMETHOD>
                        <NATIVEMETHOD>CONTACTDETAILS.LIST</NATIVEMETHOD>
                        <NATIVEMETHOD>LEDMAILINGDETAILS.LIST</NATIVEMETHOD>
                        <NATIVEMETHOD>PRIORSTATENAME</NATIVEMETHOD>
                        <NATIVEMETHOD>PAYMENTDETAILS.LIST</NATIVEMETHOD>

                        <!-- 🔹 Bank Info -->
                        <NATIVEMETHOD>BANKDETAILS.LIST</NATIVEMETHOD>
                        <NATIVEMETHOD>BANKACCOUNTNUMBER</NATIVEMETHOD>
                        <NATIVEMETHOD>IFSCODE</NATIVEMETHOD>
                        <NATIVEMETHOD>BANKNAME</NATIVEMETHOD>
                        <NATIVEMETHOD>LEDGSTREGDETAILS.LIST</NATIVEMETHOD>

                        <!-- 🔹 PAN Info -->
                        <NATIVEMETHOD>INCOMETAXNUMBER</NATIVEMETHOD>

                        <!-- Filter for Debtors & Creditors -->
                        <FILTERS>CustomerSupplierFilter</FILTERS>
                    </COLLECTION>

                    <!-- Filter Formula -->
                    <SYSTEM TYPE="Formulae" NAME="CustomerSupplierFilter">
                        ($PARENT = "Sundry Debtors") OR ($PARENT = "Sundry Creditors")
                    </SYSTEM>
                </TDLMESSAGE>
            </TDL>
        </DESC>
    </BODY>
</ENVELOPE>
    """

    try:
        response = requests.post("http://localhost:9000", data=xml_request, timeout=20)
        if response.status_code != 200:
            return JsonResponse({"success": False, "error": f"Tally returned {response.status_code}"}, status=500)
    except requests.exceptions.ConnectionError:
        return JsonResponse({"success": False, "error": "Tally not running"}, status=500)

    cleaned_xml = html.unescape(response.text)
    root = ET.fromstring(cleaned_xml)

    def xml_to_dict(element):
        data = {}
        for child in element:
            child_data = xml_to_dict(child) if len(child) else (child.text.strip() if child.text and child.text.strip() else None)
            if child.tag in data:
                if isinstance(data[child.tag], list):
                    data[child.tag].append(child_data)
                else:
                    data[child.tag] = [data[child.tag], child_data]
            else:
                data[child.tag] = child_data
        return data

    parsed_data = xml_to_dict(root)

    ledgers = parsed_data.get("BODY", {}).get("DATA", {}).get("COLLECTION", {}).get("LEDGER", [])
    if isinstance(ledgers, dict):
        ledgers = [ledgers]

    ledger_list = []
    for ledger in ledgers:
        # Name
        ledger_name = ledger.get("@NAME")
        if not ledger_name:
            lang_name = ledger.get("LANGUAGENAME.LIST", {})
            if isinstance(lang_name, dict):
                name_list = lang_name.get("NAME.LIST", {})
                if isinstance(name_list, dict):
                    ledger_name = name_list.get("NAME", "")
        # Multiple addresses
        multi_address_list = ledger.get("LEDMULTIADDRESSLIST.LIST", [])
        parsed_multi_addresses = []

        if isinstance(multi_address_list, dict):
            addr_name = multi_address_list.get("ADDRESSNAME", "")
            addr_lines = multi_address_list.get("ADDRESS.LIST", "")
            if isinstance(addr_lines, dict):
                addr_lines = addr_lines.get("ADDRESS", "")
            elif isinstance(addr_lines, list):
                addr_lines = [a.get("ADDRESS", "") if isinstance(a, dict) else a for a in addr_lines]
            
            parsed_multi_addresses.append({
                "type": addr_name,
                "address": addr_lines,
                "state": multi_address_list.get("STATE", ""),
                "pincode": multi_address_list.get("PINCODE", ""),
                "place_of_supply": multi_address_list.get("PLACEOFSUPPLY", "")
            })

        elif isinstance(multi_address_list, list):
            for addr_block in multi_address_list:
                if isinstance(addr_block, dict):
                    addr_name = addr_block.get("ADDRESSNAME", "")
                    addr_lines = addr_block.get("ADDRESS.LIST", "")
                    if isinstance(addr_lines, dict):
                        addr_lines = addr_lines.get("ADDRESS", "")
                    elif isinstance(addr_lines, list):
                        addr_lines = [a.get("ADDRESS", "") if isinstance(a, dict) else a for a in addr_lines]
                    
                    parsed_multi_addresses.append({
                        "type": addr_name,
                        "address": addr_lines,
                        "state": addr_block.get("STATE", ""),
                        "pincode": addr_block.get("PINCODE", ""),
                        "place_of_supply": addr_block.get("PLACEOFSUPPLY", "")
                    })

       
        # Address
        address_data = ledger.get("ADDRESS.LIST", {})
        if isinstance(address_data, dict):
            address_data = address_data.get("ADDRESS", "")
        elif isinstance(address_data, list):
            address_data = [addr.get("ADDRESS", "") if isinstance(addr, dict) else addr for addr in address_data]

        phone = ledger.get("PHONENUMBER", "")
        mobile = ledger.get("MOBILENUMBER", "")
        ledger_mobile = ledger.get("LEDGERMOBILE", "")
        contact_person = ledger.get("LEDGERCONTACT", "")

        phone_final = ledger_mobile or mobile or phone

        pan_number = ledger.get("INCOMETAXNUMBER", "")

        # GST details (latest applicable)
        gstin = ""
        place_of_supply = ""
        gst_reg_type = ""
        gst_details = ledger.get("LEDGSTREGDETAILS.LIST", {})

        if isinstance(gst_details, dict):
            gstin = gst_details.get("GSTIN", "") or gst_details.get("GSTINNUMBER", "")
            place_of_supply = gst_details.get("PLACEOFSUPPLY", "")
            gst_reg_type = gst_details.get("GSTREGISTRATIONTYPE", "")
        elif isinstance(gst_details, list) and gst_details:
            sorted_gst = sorted(gst_details, key=lambda x: x.get("APPLICABLEFROM", ""), reverse=True)
            latest_gst = sorted_gst[0]
            gstin = latest_gst.get("GSTIN", "") or latest_gst.get("GSTINNUMBER", "")
            place_of_supply = latest_gst.get("PLACEOFSUPPLY", "")
            gst_reg_type = latest_gst.get("GSTREGISTRATIONTYPE", "")

        # Contact details
        contact_details_list = ledger.get("CONTACTDETAILS.LIST", {})
        contact_phone = ""
        if isinstance(contact_details_list, dict):
            contact_phone = contact_details_list.get("PHONENUMBER", "")
            country_code = contact_details_list.get("COUNTRYISDCODE", "")
            if contact_phone and country_code:
                contact_phone = f"{country_code}-{contact_phone}"
        elif isinstance(contact_details_list, list) and contact_details_list:
            first_contact = contact_details_list[0]
            if isinstance(first_contact, dict):
                contact_phone = first_contact.get("PHONENUMBER", "")
                country_code = first_contact.get("COUNTRYISDCODE", "")
                if contact_phone and country_code:
                    contact_phone = f"{country_code}-{contact_phone}"

        phone_final = contact_phone or phone_final

        # State
        state_value = ledger.get("STATENAME", "")
        if not state_value:
            state_value = ledger.get("PRIORSTATENAME", "")
        if not state_value:
            mailing_details = ledger.get("LEDMAILINGDETAILS.LIST", {})
            if isinstance(mailing_details, dict):
                state_value = mailing_details.get("STATE", "")
            elif isinstance(mailing_details, list) and mailing_details:
                first_mail = mailing_details[0]
                if isinstance(first_mail, dict):
                    state_value = first_mail.get("STATE", "")

        # Payment Details
        payment_details = ledger.get("PAYMENTDETAILS.LIST", {})
        upi_id = ""
        account_no = ""
        ifsc_code = ""
        bank_name = ""
        if isinstance(payment_details, dict):
            upi_id = payment_details.get("VIRTUALPAYMENTADDRESS", "")
            account_no = payment_details.get("ACCOUNTNUMBER", "")
            ifsc_code = payment_details.get("IFSCODE", "")
            bank_name = payment_details.get("BANKNAME", "")
        elif isinstance(payment_details, list) and payment_details:
            first_payment = payment_details[0]
            if isinstance(first_payment, dict):
                upi_id = first_payment.get("VIRTUALPAYMENTADDRESS", "")
                account_no = first_payment.get("ACCOUNTNUMBER", "")
                ifsc_code = first_payment.get("IFSCODE", "")
                bank_name = first_payment.get("BANKNAME", "")

        # Append cleaned ledger
        ledger_data = {
            "name": ledger_name,
            "parent_group": ledger.get("PARENT", ""),
            "opening_balance": ledger.get("OPENINGBALANCE", ""),
            "closing_balance": ledger.get("CLOSINGBALANCE", ""),
            "email": ledger.get("EMAIL", ""),
            "phone": phone_final,
            "contact_person": contact_person,
            "gstin": gstin,
            "place_of_supply": place_of_supply,
            "gst_registration_type": gst_reg_type,
            "address": address_data,
            "multiple_addresses": parsed_multi_addresses if parsed_multi_addresses else None,
            "state": state_value,
            "pincode": ledger.get("PINCODE", ""),
            "upi_id": upi_id,
            "account_no": account_no,
            "ifsc_code": ifsc_code,
            "bank_name": bank_name,
            "pan_number": pan_number
            
        }
        # Remove empty fields
        ledger_cleaned = {k: v for k, v in ledger_data.items() if v not in [None, "", " "]}
        ledger_list.append(ledger_cleaned)

    return JsonResponse({"success": True, "customer_ledgers": ledger_list})
@csrf_exempt
def import_tally_sales_and_ledgers(request):
    try:
        # ============================
        # 1️⃣ Fetch All Sales Invoices
        # ============================
        sales_xml = """
        <ENVELOPE>
            <HEADER>
                <VERSION>1</VERSION>
                <TALLYREQUEST>Export</TALLYREQUEST>
                <TYPE>Collection</TYPE>
                <ID>All Sales Vouchers</ID>
            </HEADER>
            <BODY>
                <DESC>
                    <STATICVARIABLES>
                        <SVFROMDATE>20250701</SVFROMDATE>
                        <SVTODATE>20250731</SVTODATE>
                        <EXPLODEFLAG>Yes</EXPLODEFLAG>
                        <SVEXPORTFORMAT>XML</SVEXPORTFORMAT>
                    </STATICVARIABLES>
                    <TDL>
                        <TDLMESSAGE>
                            <COLLECTION NAME="All Sales Vouchers" ISMODIFY="No" ISINITIALIZE="Yes">
                                <TYPE>Voucher</TYPE>
                                <CHILDOF>Sales</CHILDOF>
                                <BELONGSTO>Yes</BELONGSTO>
                                <FETCH>*</FETCH>
                                <FETCH>ALLINVENTORYENTRIES.LIST.*</FETCH>
                                <FETCH>LEDGERENTRIES.LIST.*</FETCH>
                            </COLLECTION>
                        </TDLMESSAGE>
                    </TDL>
                </DESC>
            </BODY>
        </ENVELOPE>
        """

        sales_resp = requests.post("http://localhost:9000", data=sales_xml, timeout=15)
        if sales_resp.status_code != 200:
            return JsonResponse({"success": False, "error": f"Tally (Sales) returned {sales_resp.status_code}"}, status=500)

        sales_data = xml_to_dict(ET.fromstring(html.unescape(sales_resp.text))) or {}
        sales_vouchers = sales_data.get("BODY", {}).get("DATA", {}).get("COLLECTION", {}).get("VOUCHER", [])
        if isinstance(sales_vouchers, dict):
            sales_vouchers = [sales_vouchers]
        all_invoices = [parse_full_invoice(v) for v in sales_vouchers if v] if sales_vouchers else []

        # ============================
        # 2️⃣ Fetch All Ledgers (Debtors + Creditors)
        # ============================
        ledger_xml = """
        <ENVELOPE>
            <HEADER>
                <VERSION>1</VERSION>
                <TALLYREQUEST>Export</TALLYREQUEST>
                <TYPE>Collection</TYPE>
                <ID>AllCustomerSupplierLedgers</ID>
            </HEADER>
            <BODY>
                <DESC>
                    <STATICVARIABLES>
                        <SVEXPORTFORMAT>SysName:XML</SVEXPORTFORMAT>
                    </STATICVARIABLES>
                    <TDL>
                        <TDLMESSAGE>
                            <COLLECTION NAME="AllCustomerSupplierLedgers" ISMODIFY="No">
                                <TYPE>Ledger</TYPE>
                                <BELONGSTO>Yes</BELONGSTO>
                                <FETCH>NAME,PARENT,OPENINGBALANCE,CLOSINGBALANCE,EMAIL,ADDRESS.LIST,STATENAME,PINCODE,
                                       PHONENUMBER,MOBILENUMBER,LEDGERCONTACT.LIST,CONTACTDETAILS.LIST,
                                       LEDMAILINGDETAILS.LIST,PRIORSTATENAME,PAYMENTDETAILS.LIST,
                                       INCOMETAXNUMBER,LEDGSTREGDETAILS.LIST,LEDMULTIADDRESSLIST.LIST</FETCH>
                                <FILTERS>CustomerSupplierFilter</FILTERS>
                            </COLLECTION>
                            <SYSTEM TYPE="Formulae" NAME="CustomerSupplierFilter">
                                ($PARENT = "Sundry Debtors") OR ($PARENT = "Sundry Creditors")
                            </SYSTEM>
                        </TDLMESSAGE>
                    </TDL>
                </DESC>
            </BODY>
        </ENVELOPE>
        """

        ledger_resp = requests.post("http://localhost:9000", data=ledger_xml, timeout=15)
        if ledger_resp.status_code != 200:
            return JsonResponse({"success": False, "error": f"Tally (Ledgers) returned {ledger_resp.status_code}"}, status=500)

        ledger_data = xml_to_dict(ET.fromstring(html.unescape(ledger_resp.text))) or {}
        ledgers = ledger_data.get("BODY", {}).get("DATA", {}).get("COLLECTION", {}).get("LEDGER", [])
        if isinstance(ledgers, dict):
            ledgers = [ledgers]
        all_ledgers = [parse_full_ledger(l) for l in ledgers if l] if ledgers else []

        # ============================
        # 3️⃣ Combine & Return
        # ============================
        return JsonResponse({
            "success": True,
            "sales_invoices": all_invoices,
            "customer_ledgers": all_ledgers
        })

    except Exception as e:
        import traceback
        return JsonResponse({
            "success": False,
            "error": str(e),
            "trace": traceback.format_exc()
        })




import json
import html
import xml.etree.ElementTree as ET
import requests
import time
import traceback
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
@csrf_exempt
def create_tally_sales_voucher(request):
    if request.method != "POST":
        return JsonResponse({"success": False, "message": "Method not allowed"}, status=405)

    try:
        payload = json.loads(request.body)

        missing = []
        if not payload.get("place_of_supply"):
            missing.append("place_of_supply")
        if not payload.get("billing_address"):
            missing.append("billing_address")

        if missing:
            return JsonResponse({
                "success": False,
                "message": f"Missing required field(s): {', '.join(missing)}"
            }, status=400)
        buyer_gstin = payload.get("buyer_gstin", "").strip() or None
        if buyer_gstin:
            payload["buyer_gstin"] = buyer_gstin   # make sure the builder sees it

        # Build XML for Sales voucher
        xml_payload = build_sales_voucher_xml(payload)

        # Post to Tally
        resp = requests.post(
            "http://localhost:9000",
            data=xml_payload.encode("utf-8"),
            headers={"Content-Type": "text/xml"},
            timeout=20
        )
        if resp.status_code != 200:
            return JsonResponse({"success": False, "message": f"Tally returned {resp.status_code}"}, status=502)

        try:
            root_debug = ET.fromstring(resp.text)
            line_errors = root_debug.findall(".//LINEERROR")
            error_msgs = [err.text.strip() for err in line_errors if err is not None and err.text]
            if error_msgs:
                print("Tally LINEERROR(s):", error_msgs)  # Console log
                summary_error_text = "; ".join(error_msgs)
            else:
                summary_error_text = None
        except ET.ParseError:
            summary_error_text = None

        # Parse Tally import summary
        summary = {}
        try:
            root = ET.fromstring(html.unescape(resp.text))
            for tag in ("CREATED", "ALTERED", "DELETED", "ERRORS", "LASTVCHID", "LASTVCHALTERID", "LASTMID"):
                node = root.find(f".//{tag}")
                if node is not None and node.text is not None:
                    summary[tag.lower()] = node.text
        except Exception:
            summary["raw"] = resp.text

        # ✅ Fetch Voucher Number & Details if creation was successful
        if summary.get("created") == "1" and summary.get("lastvchid"):
            last_vch_id = summary["lastvchid"]
            company = payload.get("company", "")
            
            # Add small delay to let Tally process the voucher
            time.sleep(1)

        
            # ================================
            # NEW: Robust fetch by MasterId
            # ================================
            try:
                query_xml_by_id = f"""
                <ENVELOPE>
                  <HEADER><TALLYREQUEST>Export Data</TALLYREQUEST></HEADER>
                  <BODY>
                    <EXPORTDATA>
                      <REQUESTDESC>
                        <REPORTNAME>Collection of Vouchers</REPORTNAME>
                        <STATICVARIABLES>
                          <SVEXPORTFORMAT>XML</SVEXPORTFORMAT>
                          {"<SVCURRENTCOMPANY>"+html.escape(company)+"</SVCURRENTCOMPANY>" if company else ""}
                        </STATICVARIABLES>
                        <TDL>
                          <TDLMESSAGE>
                            <COLLECTION NAME="VchById" ISMODIFY="No" ISINITIALIZE="Yes">
                              <TYPE>Voucher</TYPE>
                              <FETCH>MASTERID</FETCH>
                              <FETCH>GUID</FETCH>
                              <FETCH>VOUCHERNUMBER</FETCH>
                              <FETCH>DATE</FETCH>
                              <FETCH>VOUCHERTYPENAME</FETCH>
                              <FETCH>PARTYLEDGERNAME</FETCH>
                              <FETCH>REFERENCE</FETCH>
                              <FETCH>NARRATION</FETCH>

                              <!-- Inventory lines -->
                              <FETCH>ALLINVENTORYENTRIES.LIST</FETCH>
                              <FETCH>STOCKITEMNAME</FETCH>
                              <FETCH>BILLEDQTY</FETCH>
                              <FETCH>RATE</FETCH>
                              <FETCH>AMOUNT</FETCH>

                              <!-- Ledger lines -->
                              <FETCH>LEDGERENTRIES.LIST</FETCH>
                              <FETCH>LEDGERNAME</FETCH>
                              <FETCH>AMOUNT</FETCH>

                              <FILTER>OnlyThisId</FILTER>
                            </COLLECTION>

                            <SYSTEM TYPE="Number" NAME="vID">{html.escape(last_vch_id)}</SYSTEM>
                            <FORMULA NAME="OnlyThisId">$MasterId = $$Number:$vID</FORMULA>
                          </TDLMESSAGE>
                        </TDL>
                      </REQUESTDESC>
                    </EXPORTDATA>
                  </BODY>
                </ENVELOPE>
                """.strip()

                vch_resp_m = requests.post(
                    "http://localhost:9000",
                    data=query_xml_by_id.encode("utf-8"),
                    headers={"Content-Type": "text/xml"},
                    timeout=20
                )

                if vch_resp_m.status_code == 200:
                    vch_root_m = ET.fromstring(vch_resp_m.text)
                    voucher_nodes_m = vch_root_m.findall(".//VOUCHER")
                    if voucher_nodes_m:
                        summary["fetch_method"] = "by_masterid_collection"
                        voucher_m = voucher_nodes_m[0]

                        # Voucher number
                        vch_number_node_m = voucher_m.find(".//VOUCHERNUMBER")
                        if vch_number_node_m is not None and vch_number_node_m.text:
                            summary["voucher_number"] = vch_number_node_m.text

                        # Party name
                        party_node_m = voucher_m.find(".//PARTYLEDGERNAME")
                        if party_node_m is not None and party_node_m.text:
                            summary["party_ledger"] = party_node_m.text

                        # Date
                        date_node_m = voucher_m.find(".//DATE")
                        if date_node_m is not None and date_node_m.text:
                            summary["date"] = date_node_m.text

                        # Reference
                        ref_node_m = voucher_m.find(".//REFERENCE")
                        if ref_node_m is not None and ref_node_m.text:
                            summary["reference"] = ref_node_m.text

                        # Items
                        items_m = []
                        for inv in voucher_m.findall(".//ALLINVENTORYENTRIES.LIST"):
                            stock_name = (inv.findtext("STOCKITEMNAME") or "").strip()
                            if stock_name:
                                items_m.append({
                                    "name": stock_name,
                                    "qty": (inv.findtext("BILLEDQTY") or "").strip(),
                                    "rate": (inv.findtext("RATE") or "").strip(),
                                    "amount": (inv.findtext("AMOUNT") or "").strip()
                                })
                        if items_m:
                            summary["items"] = items_m

                        # Ledgers
                        ledgers_m = []
                        for led in voucher_m.findall(".//LEDGERENTRIES.LIST"):
                            ledger_name = (led.findtext("LEDGERNAME") or "").strip()
                            if ledger_name:
                                ledgers_m.append({
                                    "ledger_name": ledger_name,
                                    "amount": (led.findtext("AMOUNT") or "").strip()
                                })
                        if ledgers_m:
                            summary["ledgers"] = ledgers_m
                else:
                    # keep silent; old methods below will still try
                    pass

            except requests.exceptions.RequestException as e:
                # ignore here; old methods below will still try
                summary.setdefault("voucher_fetch_error", f"MasterId fetch request error: {str(e)}")
            except ET.ParseError as e:
                summary.setdefault("voucher_fetch_error", f"MasterId fetch XML parse error: {str(e)}")
            except Exception as e:
                summary.setdefault("voucher_fetch_error", f"MasterId fetch unexpected error: {str(e)}")

            # Try Method 1: Direct voucher ID fetch
            query_xml = f"""
            <ENVELOPE>
            <HEADER>
                <TALLYREQUEST>Export Data</TALLYREQUEST>
            </HEADER>
            <BODY>
                <EXPORTDATA>
                <REQUESTDESC>
                    <REPORTNAME>Vouchers</REPORTNAME>
                    <STATICVARIABLES>
                    <SVEXPORTFORMAT>XML</SVEXPORTFORMAT>
                    <VOUCHERID>{last_vch_id}</VOUCHERID>
                    </STATICVARIABLES>
                    <FETCHLIST>
                    <FETCH>VOUCHERNUMBER</FETCH>
                    <FETCH>DATE</FETCH>
                    <FETCH>PARTYLEDGERNAME</FETCH>
                    <FETCH>REFERENCE</FETCH>
                    <FETCH>NARRATION</FETCH>
                    <FETCH>ALLINVENTORYENTRIES.LIST</FETCH>
                    <FETCH>STOCKITEMNAME</FETCH>
                    <FETCH>BILLEDQTY</FETCH>
                    <FETCH>RATE</FETCH>
                    <FETCH>AMOUNT</FETCH>
                    <FETCH>LEDGERENTRIES.LIST</FETCH>
                    <FETCH>LEDGERNAME</FETCH>
                    <FETCH>AMOUNT</FETCH>
                    </FETCHLIST>
                </REQUESTDESC>
                </EXPORTDATA>
            </BODY>
            </ENVELOPE>
            """

            try:
                vch_resp = requests.post("http://localhost:9000", data=query_xml.encode("utf-8"),
                                         headers={"Content-Type": "text/xml"}, timeout=20)
                
                print(f"Voucher fetch response status: {vch_resp.status_code}")
                print(f"Voucher fetch response: {vch_resp.text}")  # Debug log
                
                if vch_resp.status_code == 200:
                    vch_root = ET.fromstring(vch_resp.text)
                    
                    # Check if we got any voucher data
                    voucher_nodes = vch_root.findall(".//VOUCHER")
                    if not voucher_nodes:
                        # Method 2: Try alternative - get by date range
                        voucher_date = payload.get("date", "")
                        party_name = payload.get("party_ledger", "")
                        
                        if voucher_date:
                            tally_date = voucher_date.replace("-", "")
                            
                            query_xml_alt = f"""
                            <ENVELOPE>
                            <HEADER>
                                <TALLYREQUEST>Export Data</TALLYREQUEST>
                            </HEADER>
                            <BODY>
                                <EXPORTDATA>
                                <REQUESTDESC>
                                    <REPORTNAME>Vouchers</REPORTNAME>
                                    <STATICVARIABLES>
                                    <SVEXPORTFORMAT>XML</SVEXPORTFORMAT>
                                    <SVFROMDATE>{tally_date}</SVFROMDATE>
                                    <SVTODATE>{tally_date}</SVTODATE>
                                    <VOUCHERTYPENAME>Sales</VOUCHERTYPENAME>
                                    <SVCURRENTCOMPANY>{html.escape(company)}</SVCURRENTCOMPANY>
                                    </STATICVARIABLES>
                                    <FETCHLIST>
                                    <FETCH>VOUCHERNUMBER</FETCH>
                                    <FETCH>DATE</FETCH>
                                    <FETCH>PARTYLEDGERNAME</FETCH>
                                    <FETCH>REFERENCE</FETCH>
                                    <FETCH>AMOUNT</FETCH>
                                    <FETCH>ALLINVENTORYENTRIES.LIST</FETCH>
                                    <FETCH>STOCKITEMNAME</FETCH>
                                    <FETCH>BILLEDQTY</FETCH>
                                    <FETCH>RATE</FETCH>
                                    <FETCH>LEDGERENTRIES.LIST</FETCH>
                                    <FETCH>LEDGERNAME</FETCH>
                                    </FETCHLIST>
                                </REQUESTDESC>
                                </EXPORTDATA>
                            </BODY>
                            </ENVELOPE>
                            """
                            
                            alt_resp = requests.post("http://localhost:9000", data=query_xml_alt.encode("utf-8"),
                                                    headers={"Content-Type": "text/xml"}, timeout=20)
                            
                            if alt_resp.status_code == 200:
                                alt_root = ET.fromstring(alt_resp.text)
                                voucher_nodes = alt_root.findall(".//VOUCHER")
                                
                                # Find voucher for this party (most recent if multiple)
                                matching_vouchers = []
                                for voucher in voucher_nodes:
                                    voucher_party = voucher.findtext("PARTYLEDGERNAME", "").strip()
                                    if voucher_party == party_name:
                                        matching_vouchers.append(voucher)
                                
                                if matching_vouchers:
                                    voucher_nodes = [matching_vouchers[-1]]  # Get the last matching voucher
                                    summary["fetch_method"] = "date_range"
                                else:
                                    summary["voucher_fetch_error"] = f"No vouchers found for party '{party_name}' on {voucher_date}"
                            else:
                                summary["voucher_fetch_error"] = f"Alternative fetch failed: {alt_resp.status_code}"
                        else:
                            summary["voucher_fetch_error"] = "No voucher found with the given ID and no date provided for alternative fetch"
                    else:
                        summary["fetch_method"] = summary.get("fetch_method", "direct_id")
                    
                    # Process voucher data if found
                    if voucher_nodes:
                        voucher = voucher_nodes[0]
                        
                        # Voucher number
                        vch_number_node = voucher.find(".//VOUCHERNUMBER")
                        if vch_number_node is not None and vch_number_node.text:
                            summary["voucher_number"] = vch_number_node.text

                        # Party name
                        party_node = voucher.find(".//PARTYLEDGERNAME")
                        if party_node is not None:
                            summary["party_ledger"] = party_node.text

                        # Date
                        date_node = voucher.find(".//DATE")
                        if date_node is not None:
                            summary["date"] = date_node.text

                        # Reference
                        ref_node = voucher.find(".//REFERENCE")
                        if ref_node is not None:
                            summary["reference"] = ref_node.text

                        # Items
                        items = []
                        for inv in voucher.findall(".//ALLINVENTORYENTRIES.LIST"):
                            stock_name = inv.findtext("STOCKITEMNAME", "").strip()
                            if stock_name:  # Only add if stock name exists
                                item = {
                                    "name": stock_name,
                                    "qty": inv.findtext("BILLEDQTY", "").strip(),
                                    "rate": inv.findtext("RATE", "").strip(),
                                    "amount": inv.findtext("AMOUNT", "").strip()
                                }
                                items.append(item)
                        if items:
                            summary["items"] = items

                        # Ledgers (including taxes, additional charges)
                        ledgers = []
                        for led in voucher.findall(".//LEDGERENTRIES.LIST"):
                            ledger_name = led.findtext("LEDGERNAME", "").strip()
                            if ledger_name:  # Only add if ledger name exists
                                ledger = {
                                    "ledger_name": ledger_name,
                                    "amount": led.findtext("AMOUNT", "").strip()
                                }
                                ledgers.append(ledger)
                        if ledgers:
                            summary["ledgers"] = ledgers
                else:
                    summary["voucher_fetch_error"] = f"Fetch failed with status {vch_resp.status_code}"
                    
            except requests.exceptions.RequestException as e:
                summary["voucher_fetch_error"] = f"Request error: {str(e)}"
            except ET.ParseError as e:
                summary["voucher_fetch_error"] = f"XML parse error: {str(e)}"
            except Exception as e:
                summary["voucher_fetch_error"] = f"Unexpected error: {str(e)}"

        # Determine success and return response
        if summary.get("created") == "1":
            # Success response with voucher details if available
            response_data = {
                "success": True,
                "message": "Sales voucher created successfully in Tally",
                "voucher_id": summary.get("lastvchid"),
                "tally_summary": summary
            }
            
            # Add original payload data for reference if fetch failed
            # Add original payload data for reference if fetch failed
            if summary.get("voucher_fetch_error"):
                response_data["created_voucher"] = {
                    "party_ledger": payload.get("party_ledger"),
                    "date": payload.get("date"),
                    "reference_no": payload.get("reference_no"),
                    "place_of_supply": payload.get("place_of_supply"),
                    "narration": payload.get("narration"),
                    "payment_terms": payload.get("payment_terms"),
                    "po_no": payload.get("po_no"),
                    "sales_person": payload.get("sales_person"),
                    "billing_address": payload.get("billing_address"),
                    "shipping_address": payload.get("shipping_address"),
                    "dispatch": payload.get("dispatch"),
                    "transporter": payload.get("transporter"),
                    "phone_no": payload.get("phone_no"),          
                    "email_id": payload.get("email_id"), 
                    "buyer_gstin": payload.get("buyer_gstin", None),  
                    "total_items": len(payload.get("items", [])),
                    "items": payload.get("items", []),
                    "bill_amount": payload.get("bill_ref", {}).get("amount") if payload.get("bill_ref") else None
                }

            response_data["contact_info"] = {
                        "phone_no": payload.get("phone_no"),
                        "email_id": payload.get("email_id")
                    }

            return JsonResponse(response_data, status=200)
        else:
            # Creation failed
            ok = summary.get("errors", "0") == "0" and summary.get("created", "0") != "0"
            return JsonResponse({
                "success": ok,
                "tally_summary": summary,
                "tally_response_xml": resp.text if not ok else None
            }, status=200 if ok else 500)

    except Exception as e:
        return JsonResponse({
            "success": False, 
            "message": str(e), 
            "trace": traceback.format_exc()
        }, status=500)


def build_sales_voucher_xml(p):
    def val(x, default=""):
        return "" if x is None else x if isinstance(x, str) else str(x)
    def d8(s):
        return "" if not s else s.replace("-", "")

    company = p.get("company")
    party = p.get("party_ledger") or ""
    if not party:
        raise ValueError("party_ledger is required")

    vno            = p.get("voucher_number")
    narration      = p.get("narration", "")
    place_supply   = p.get("place_of_supply", "")
    ref_no         = p.get("reference_no", "")
    due_terms      = p.get("payment_terms", "")
    date           = d8(p.get("date", ""))
    po_no          = p.get("po_no", "")
    sales_person   = p.get("sales_person", "")
    currency       = p.get("currency", "₹")  # Changed to rupee symbol
    bill_ref       = p.get("bill_ref")
    buyer_gstin = (p.get("buyer_gstin") or "").strip()
    gstin_xml = f"<PARTYGSTIN>{html.escape(buyer_gstin)}</PARTYGSTIN>" if buyer_gstin else ""

    # Optional contact info
    
    # --- Addresses ---
    def addr_block(lines):
        if not lines:
            return ""
        if isinstance(lines, str):
            lines = [lines]
        inner = "".join(f"<ADDRESS>{html.escape(str(x))}</ADDRESS>" for x in lines)
        return f"<ADDRESS.LIST>{inner}</ADDRESS.LIST>"

    billing_addr_xml  = addr_block(p.get("billing_address"))
    shipping_addr_xml = ""
    ship_lines = p.get("shipping_address")
    if ship_lines:
        if isinstance(ship_lines, str):
            ship_lines = [ship_lines]
        ship_inner = "".join(f"<BASICBUYERADDRESS>{html.escape(str(x))}</BASICBUYERADDRESS>" for x in ship_lines)
        shipping_addr_xml = f"<BASICBUYERADDRESS.LIST>{ship_inner}</BASICBUYERADDRESS.LIST>"

    # --- Dispatch / Transport ---
    disp = p.get("dispatch") or {}
    shipped_by   = val(disp.get("shipped_by"))
    ship_doc_no  = val(disp.get("ship_document_no"))
    final_dest   = val(disp.get("final_destination"))
    vehicle_no   = val(disp.get("vehicle_no"))

    trans = p.get("transporter") or {}
    driver_lic   = val(trans.get("driver_license_no"))
    driver_name  = val(trans.get("driver_name"))
    transport_mode = val(trans.get("transport_mode"))
    challan_no   = val(trans.get("challan_no"))
    challan_date = d8(trans.get("challan_date"))
   
    phone_no = p.get("phone_no", "")
    email_id = p.get("email_id", "")
    phone_xml = f"<LEDGERMOBILE>{html.escape(phone_no)}</LEDGERMOBILE>" if phone_no else ""
    email_xml = f"<EMAIL>{html.escape(email_id)}</EMAIL>" if email_id else ""

    # --- Items (with GST/cess) ---
    items_xml = []
    for it in p.get("items", []):
        qty   = float(it.get("qty", 0))
        unit  = it.get("unit", "")
        rate  = float(it.get("rate", 0.0))
        assess_val = float(it.get("assessable_value", qty * rate))

        gst_type = (it.get("gst_type") or "").upper()
        gst_rate = float(it.get("gst_rate", 0.0))

        rate_details = []
        if gst_type == "IGST":
            rate_details.append(f"""
                <RATEDETAILS.LIST>
                    <GSTRATEDUTYHEAD>IGST</GSTRATEDUTYHEAD>
                    <GSTRATEVALUATIONTYPE>Based on Value</GSTRATEVALUATIONTYPE>
                    <GSTRATE>{gst_rate}</GSTRATE>
                </RATEDETAILS.LIST>
            """)
        else:
            half = round(gst_rate/2.0, 2)
            rate_details.append(f"""
                <RATEDETAILS.LIST>
                    <GSTRATEDUTYHEAD>CGST</GSTRATEDUTYHEAD>
                    <GSTRATEVALUATIONTYPE>Based on Value</GSTRATEVALUATIONTYPE>
                    <GSTRATE>{half}</GSTRATE>
                </RATEDETAILS.LIST>
                <RATEDETAILS.LIST>
                    <GSTRATEDUTYHEAD>SGST/UTGST</GSTRATEDUTYHEAD>
                    <GSTRATEVALUATIONTYPE>Based on Value</GSTRATEVALUATIONTYPE>
                    <GSTRATE>{half}</GSTRATE>
                </RATEDETAILS.LIST>
            """)

        cess_block = ""
        if it.get("cess_per_unit"):
            cess_block = f"""
                <RATEDETAILS.LIST>
                    <GSTRATEDUTYHEAD>Cess</GSTRATEDUTYHEAD>
                    <GSTRATEVALUATIONTYPE>Based on Quantity</GSTRATEVALUATIONTYPE>
                    <GSTRATEPERUNIT>{float(it['cess_per_unit'])}</GSTRATEPERUNIT>
                </RATEDETAILS.LIST>
            """
        elif it.get("cess_amount"):
            cess_block = f"""
                <RATEDETAILS.LIST>
                    <GSTRATEDUTYHEAD>Cess</GSTRATEDUTYHEAD>
                    <GSTRATEVALUATIONTYPE>Based on Value</GSTRATEVALUATIONTYPE>
                </RATEDETAILS.LIST>
            """

        items_xml.append(f"""
            <ALLINVENTORYENTRIES.LIST>
                <BASICUSERDESCRIPTION.LIST>
                    <BASICUSERDESCRIPTION>{html.escape(it.get('description',''))}</BASICUSERDESCRIPTION>
                </BASICUSERDESCRIPTION.LIST>
                <STOCKITEMNAME>{html.escape(it.get('name',''))}</STOCKITEMNAME>
                <GSTHSNNAME>{html.escape(it.get('hsn',''))}</GSTHSNNAME>
                <GSTOVRDNTYPEOFSUPPLY>Goods</GSTOVRDNTYPEOFSUPPLY>

                <!-- we keep assessable=value so ledger taxes total out correctly -->
                <ISGSTASSESSABLEVALUEOVERRIDDEN>Yes</ISGSTASSESSABLEVALUEOVERRIDDEN>
                <GSTOVRDNASSESSABLEVALUE>{assess_val:.2f}</GSTOVRDNASSESSABLEVALUE>

                <RATE>{rate:.2f}/{html.escape(unit)}</RATE>
                <ACTUALQTY>{qty} {html.escape(unit)}</ACTUALQTY>
                <BILLEDQTY>{qty} {html.escape(unit)}</BILLEDQTY>
                <AMOUNT>{assess_val:.2f}</AMOUNT>

                <ACCOUNTINGALLOCATIONS.LIST>
                    <LEDGERNAME>Sales</LEDGERNAME>
                    <ISDEEMEDPOSITIVE>No</ISDEEMEDPOSITIVE>
                    <AMOUNT>{assess_val:.2f}</AMOUNT>
                </ACCOUNTINGALLOCATIONS.LIST>

                {''.join(rate_details)}
                {cess_block}
            </ALLINVENTORYENTRIES.LIST>
        """)

    items_xml_str = "\n".join(items_xml)

    # --- Ledger entries (party, addl charges, explicit taxes) ---
    ledger_entries_xml = []

    # party amount (negative)
    if bill_ref:
        party_amount = -abs(float(bill_ref.get("amount", 0)))
    else:
        total_items = sum(float(i.get("assessable_value", i.get("qty",0)*i.get("rate",0))) for i in p.get("items", []))
        addl        = sum(float(x.get("amount", 0)) for x in (p.get("additional_charges") or []))
        taxes       = sum(float(x.get("amount", 0)) for x in (p.get("tax_ledgers") or []))
        party_amount = -(total_items + addl + taxes)

    bill_xml = ""
    if bill_ref:
        bill_xml = f"""
        <BILLALLOCATIONS.LIST>
            <NAME>{html.escape(str(bill_ref.get('name','')))}</NAME>
            <BILLTYPE>New Ref</BILLTYPE>
            {f"<BILLCREDITPERIOD>{html.escape(str(bill_ref.get('credit_period','')))}</BILLCREDITPERIOD>" if bill_ref.get('credit_period') else ""}
            <AMOUNT>{party_amount:.2f}</AMOUNT>
        </BILLALLOCATIONS.LIST>
        """

    ledger_entries_xml.append(f"""
        <LEDGERENTRIES.LIST>
            <LEDGERNAME>{html.escape(party)}</LEDGERNAME>
            <ISDEEMEDPOSITIVE>Yes</ISDEEMEDPOSITIVE>
            <AMOUNT>{party_amount:.2f}</AMOUNT>
            {bill_xml}
        </LEDGERENTRIES.LIST>
    """)

    # additional charges
    for ch in (p.get("additional_charges") or []):
        amt = float(ch.get("amount", 0))
        ledger_entries_xml.append(f"""
            <LEDGERENTRIES.LIST>
                <LEDGERNAME>{html.escape(ch.get('ledger',''))}</LEDGERNAME>
                <ISDEEMEDPOSITIVE>No</ISDEEMEDPOSITIVE>
                <AMOUNT>{amt:.2f}</AMOUNT>
            </LEDGERENTRIES.LIST>
        """)

    # explicit tax ledgers (if you pass them)
    for t in (p.get("tax_ledgers") or []):
        amt = float(t.get("amount", 0))
        rate_slab = ""
        if t.get("rate") not in [None, ""]:
            rate_slab = f"<RATEOFINVOICETAX.LIST><RATEOFINVOICETAX>{html.escape(str(t['rate']))}</RATEOFINVOICETAX></RATEOFINVOICETAX.LIST>"
        ledger_entries_xml.append(f"""
            <LEDGERENTRIES.LIST>
                <LEDGERNAME>{html.escape(t.get('ledger',''))}</LEDGERNAME>
                <ISDEEMEDPOSITIVE>No</ISDEEMEDPOSITIVE>
                {rate_slab}
                <AMOUNT>{amt:.2f}</AMOUNT>
            </LEDGERENTRIES.LIST>
        """)

    ledger_xml_str = "\n".join(ledger_entries_xml)

    # company / staticvars
    company_block = f"<SVCURRENTCOMPANY>{html.escape(company)}</SVCURRENTCOMPANY>" if company else ""

    # --- Voucher body with extra fields mapped ---
    voucher_block = f"""
    <VOUCHER VCHTYPE="Sales" ACTION="Create" OBJVIEW="Invoice Voucher View">
        <DATE>{date}</DATE>
        {"<VOUCHERNUMBER>"+html.escape(str(vno))+"</VOUCHERNUMBER>" if vno else ""}
        <VOUCHERTYPENAME>Sales</VOUCHERTYPENAME>
        <PARTYLEDGERNAME>{html.escape(party)}</PARTYLEDGERNAME>
        {phone_xml}
        {email_xml}
        {gstin_xml} 
        <!-- Added Currency -->
        <CURRENCYNAME>{html.escape(currency)}</CURRENCYNAME>

        <REFERENCE>{html.escape(ref_no)}</REFERENCE>
        <PLACEOFSUPPLY>{html.escape(place_supply)}</PLACEOFSUPPLY>
        <NARRATION>{html.escape(narration)}</NARRATION>
        <BASICDUEDATEOFPYMT>{html.escape(due_terms)}</BASICDUEDATEOFPYMT>
        <BASICSHIPPEDBY>{html.escape(shipped_by)}</BASICSHIPPEDBY>
        <BASICSHIPDOCUMENTNO>{html.escape(ship_doc_no)}</BASICSHIPDOCUMENTNO>
        <BASICFINALDESTINATION>{html.escape(final_dest)}</BASICFINALDESTINATION>
        <BASICSHIPVESSELNO>{html.escape(vehicle_no)}</BASICSHIPVESSELNO>

        <!-- PO No & Sales person (best-effort mapping) -->
        <BASICORDERREF>{html.escape(po_no)}</BASICORDERREF>
        <ADDITIONALNARRATION>{html.escape(sales_person)}</ADDITIONALNARRATION>

        <!-- Transport related (best-effort fields present in many builds) -->
        <DRIVERLICENSENO>{html.escape(driver_lic)}</DRIVERLICENSENO>
        <DRIVERNAME>{html.escape(driver_name)}</DRIVERNAME>
        <TRANSPORTMODE>{html.escape(transport_mode)}</TRANSPORTMODE>
        <BILLOFLADINGNO>{html.escape(challan_no)}</BILLOFLADINGNO>
        <BILLOFLADINGDATE>{challan_date}</BILLOFLADINGDATE>

        {billing_addr_xml}
        {shipping_addr_xml}

        {items_xml_str}
        {ledger_xml_str}
    </VOUCHER>
    """

    # Final envelope
    return f"""
<ENVELOPE>
  <HEADER>
    <TALLYREQUEST>Import Data</TALLYREQUEST>
  </HEADER>
  <BODY>
    <IMPORTDATA>
      <REQUESTDESC>
        <REPORTNAME>Vouchers</REPORTNAME>
        <STATICVARIABLES>
          {company_block}
          <SVEXPORTFORMAT>XML</SVEXPORTFORMAT>
          <ISDETAILED>Yes</ISDETAILED>
        </STATICVARIABLES>
      </REQUESTDESC>
      <REQUESTDATA>
        <TALLYMESSAGE xmlns:UDF="TallyUDF">
          {voucher_block}
        </TALLYMESSAGE>
      </REQUESTDATA>
    </IMPORTDATA>
  </BODY>
</ENVELOPE>
""".strip()