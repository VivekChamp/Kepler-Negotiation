
# import frappe

# def price_list_setting(doc, method):
#     price_list = "DEFAULT PRICE LIST"
#     if not price_list:
#         return

#     currency = frappe.get_value("Price List", price_list, "currency") or "AED"
#     uom = doc.stock_uom  # Mandatory UOM from Item

#     if not uom:
#         return  # Safety check

#     # Find existing Item Price
#     item_price_name = frappe.db.get_value("Item Price", {
#         "item_code": doc.name,
#         "price_list": price_list,
#         "uom": uom
#     })

#     values = {
#         "price_list_rate": doc.custom_standard_selling_price or 0,
#         "custom_negotiation_price": doc.custom_minimum_selling_price or 0,
#         "currency": currency,
#         "uom": uom  # Mandatory
#     }

#     if item_price_name:
#         # Update existing
#         frappe.db.set_value("Item Price", item_price_name, values)
#     else:
#         # Create new with all mandatory fields
#         new_price = frappe.get_doc({
#             "doctype": "Item Price",
#             "item_code": doc.name,          # Mandatory
#             "price_list": price_list,       # Mandatory
#             "uom": uom,                     # Mandatory
#             "price_list_rate": doc.custom_standard_selling_price or 0,  # Mandatory
#             "currency": currency,
#             "custom_negotiation_price": doc.custom_minimum_selling_price or 0
#         })
#         new_price.insert(ignore_permissions=True)

#     frappe.msgprint("Item Price updated in DEFAULT PRICE LIST.")


import frappe

# Your mapping
# Letter to digit converting.
# LETTER_TO_DIGIT = {
#     "B": "1", "A": "2", "C": "3", "K": "4", "G": "5",
#     "R": "6", "O": "7", "U": "8", "N": "9", "D": "0"
# }
# def convert_code_to_price(code):
#     code = code.strip().upper()
#     price_str = ""
#     for char in code:
#         digit = DIGIT_TO_LETTER.get(char)
#         if digit is None:
#             return 0
#         price_str += digit
#     return int(price_str) if price_str else 0



DIGIT_TO_LETTER = {
    "0": "D",
    "1": "B",
    "2": "A",
    "3": "C",
    "4": "K",
    "5": "G",
    "6": "R",
    "7": "O",
    "8": "U",
    "9": "N"
}

def convert_price_to_code(price):
    """
    Convert price (number) to negotiation code (e.g., 1800 → "BUOO")
    """
    price_str = str(price)
    code = ""
    for digit in price_str:
        letter = DIGIT_TO_LETTER.get(digit)
        if letter is None:
            return ""  # Invalid digit
        code += letter
    return code.upper() if code else ""

def price_list_setting(doc, method):
    price_list = "DEFAULT PRICE LIST"
    if not price_list:
        return

    currency = frappe.get_value("Price List", price_list, "currency") or "AED"
    uom = doc.stock_uom

    if not uom:
        return

    # Convert code from custom_minimum_selling_price
    code = (doc.custom_minimum_selling_price or "").strip()
    # negotiated_price = convert_code_to_price(code)
    negotiated_price = convert_price_to_code(code)

    standard_price = doc.custom_standard_selling_price or 0

    # Find or create Item Price
    item_price_name = frappe.db.get_value("Item Price", {
        "item_code": doc.name,
        "price_list": price_list,
        "uom": uom
    })

    values = {
        "price_list_rate": standard_price,
        "custom_negotiation_price": negotiated_price,
        "currency": currency,
        "uom": uom
    }

    if item_price_name:
        frappe.db.set_value("Item Price", item_price_name, values)
    else:
        frappe.get_doc({
            "doctype": "Item Price",
            "item_code": doc.name,
            "price_list": price_list,
            "uom": uom,
            **values
        }).insert(ignore_permissions=True)

    if code and negotiated_price:
        frappe.msgprint(f"Code '{code}' converted to {negotiated_price} in Item Price.")