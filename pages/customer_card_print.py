# File: pages/customer_card_print.py
import base64
import json
import os
import datetime
import app_styles as styles

CONFIG_FILE = 'card_layout.json'

# Fallback default coordinates if the user resets or hasn't saved yet
DEFAULT_CARD_LAYOUT = {
    "form_no": {"top": 47.5, "left": 17.6, "font_size": 12},
    "date": {"top": 50.4, "left": 58.2, "font_size": 12},
    "amount": {"top": 42.8, "left": 64.3, "font_size": 14}, 
    "name": {"top":  62.2, "left": 15.9, "font_size": 12},
    "address": {"top": 69.5, "left": 13.5, "font_size": 12},
    "items": {"top": 78.4, "left": 12.9, "font_size": 11},
    "due_date": {"top": 50.4, "left": 17.6, "font_size": 12}
}

def get_card_layout():
    """Loads layout from JSON or Database, or returns default."""
    layout = {k: v.copy() if isinstance(v, dict) else v for k, v in DEFAULT_CARD_LAYOUT.items()}
    try:
        # Load using our Dual-Storage system
        saved_layout = styles.load_json_with_db_fallback(CONFIG_FILE, {})
        if isinstance(saved_layout, dict) and saved_layout:
            for key in layout:
                if key in saved_layout:
                    if isinstance(layout[key], dict) and isinstance(saved_layout[key], dict):
                        layout[key].update(saved_layout[key])
                    else:
                        layout[key] = saved_layout[key]
            
            # Extract background image & boolean flags
            if "bg_image_path" in saved_layout:
                layout["bg_image_path"] = saved_layout["bg_image_path"]
            if "print_due_date" in saved_layout:
                layout["print_due_date"] = saved_layout["print_due_date"]
    except Exception as e:
        print(f"Error loading card layout: {e}")
        
    return layout

def generate_card_html(data, items_list):
    """Generates HTML for pre-printed cards using dynamic X/Y and Auto-Wrapping."""
    
    layout = get_card_layout()
    form_no = data.get('form_no', '')
    
    # --- 1. Determine GOLD or SILVER based on form_no prefix ---
    loan_type_prefix = ""
    if form_no.startswith(('GL', 'BG', 'BXG')):
        loan_type_prefix = "GOLD: "
    elif form_no.startswith(('SL', 'BS', 'BXS')):
        loan_type_prefix = "SILVER: "

    # --- 2. Format the Items & Weight Logic ---
    total_weight = sum(float(item.get('weight', 0)) for item in items_list)
    
    formatted_items = []
    for item in items_list:
        name = item.get('name', '').strip()
        if name:
            qty = item.get('qty', '1')
            weight = float(item.get('weight', 0))
            formatted_items.append(f"{name} ({qty})-{weight}G")
    
    items_string = ", ".join(formatted_items)
    
    items_text = ""
    if items_string:
        items_text = f"{loan_type_prefix}{items_string} - TW: {total_weight:.3f}g"

    # --- 3. Calculate 1-Year Due Date (Handling Leap Years) ---
    due_date_str = ""
    if layout.get("print_due_date", False):
        loan_date_str = data.get('loan_date', '')
        if loan_date_str:
            try:
                loan_date_obj = datetime.datetime.strptime(loan_date_str, "%d/%m/%Y").date()
                try:
                    # Add exactly 1 year
                    due_date_obj = loan_date_obj.replace(year=loan_date_obj.year + 1)
                except ValueError:
                    # If Feb 29th and next year is not a leap year, fallback to Feb 28th
                    due_date_obj = loan_date_obj.replace(year=loan_date_obj.year + 1, day=28)
                due_date_str = due_date_obj.strftime("%d/%m/%Y")
            except ValueError:
                pass

    # --- 4. Generate the HTML ---
    due_date_html = ""
    if layout.get("print_due_date", False) and due_date_str:
        due_date_html = f"""<div class="field" style="top: {layout['due_date']['top']}mm; left: {layout['due_date']['left']}mm; font-size: {layout['due_date']['font_size']}px;">{due_date_str}</div>"""

    html_content = f"""
    <!DOCTYPE html>
    <html lang="ta">
    <head>
        <meta charset="UTF-8">
        <title>Customer ID Card</title>
        <style>
            @page {{ size: 100mm 100mm; margin: 0; }}
            body {{
                width: 100mm; height: 100mm; margin: 0; padding: 0;
                font-family: 'Latha', 'Nirmala UI', 'Arial', sans-serif; 
                font-weight: bold; color: #000;
                position: relative;
            }}
            .field {{ position: absolute; white-space: nowrap; }}
        </style>
    </head>
    <body>
        <div class="field" style="top: {layout['form_no']['top']}mm; left: {layout['form_no']['left']}mm; font-size: {layout['form_no']['font_size']}px;">{form_no}</div>
        <div class="field" style="top: {layout['date']['top']}mm; left: {layout['date']['left']}mm; font-size: {layout['date']['font_size']}px;">{data.get('loan_date', '')}</div>
        <div class="field" style="top: {layout['amount']['top']}mm; left: {layout['amount']['left']}mm; font-size: {layout['amount']['font_size']}px;">Rs. {data.get('original_amount', 0):,}/-</div>
        <div class="field" style="top: {layout['name']['top']}mm; left: {layout['name']['left']}mm; font-size: {layout['name']['font_size']}px;">{data.get('name', '')}</div>
        <div class="field" style="top: {layout['address']['top']}mm; left: {layout['address']['left']}mm; font-size: {layout['address']['font_size']}px;">{data.get('address', '')}</div>
        <div class="field" style="top: {layout['items']['top']}mm; left: {layout['items']['left']}mm; font-size: {layout['items']['font_size']}px; white-space: normal; right: 4mm; line-height: 2;">{items_text}</div>
        {due_date_html}
    </body>
    </html>
    """
    return html_content