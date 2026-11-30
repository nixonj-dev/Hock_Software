import base64
import io
import json
import os
from PIL import Image



# Default configuration matches your original hardcoded values
DEFAULT_LAYOUT = {
    "date": {"top": 17.7, "left": 128.9},
    "time": {"top": 23.7, "left": 128.9},
    "name": {"top": 57.8, "left": 35.2},
    "father_name": {"top": 65.1, "left": 65.7},
    "address": {"top": 71.6, "left": 38.3},
    "phone": {"top": 90.8, "left": 119.7},
    "original_amount": {"top": 7.7, "left": 130.6},
    "value_amount": {"top": 100.1, "left": 92.1},
    "items_table": {"top": 107.3, "left": 8.6}
}

CONFIG_FILE = 'print_layout.json'

def get_layout_config():
    """Loads layout from JSON or returns default if file doesn't exist."""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                saved_config = json.load(f)
                # Merge with default to ensure all keys exist
                config = DEFAULT_LAYOUT.copy()
                config.update(saved_config)
                return config
        except Exception:
            return DEFAULT_LAYOUT
    return DEFAULT_LAYOUT

def generate_html_receipt(data, item_list, customer_photo_data, item_photo_data):
    """
    Generates HTML using dynamic layout configuration.
    """
    from datetime import datetime
    current_time = datetime.now().strftime("%I:%M %p") # Example: 02:30 PM
    
    # Load the dynamic configuration
    layout = get_layout_config()

    # --- 1. Helper: Image Processing ---
    def get_image_base64(binary_data):
        if not binary_data: return ""
        try:
            image = Image.open(io.BytesIO(binary_data))
            image.thumbnail((200, 200)) 
            buffered = io.BytesIO()
            image.save(buffered, format="JPEG")
            return base64.b64encode(buffered.getvalue()).decode('utf-8')
        except Exception: return ""

    # --- 2. Build Item Table Rows ---
    item_rows = ""
    for i, item in enumerate(item_list):
        item_display = f"{item['name']} - {item['qty']} ({item['purity']})"
        item_rows += f"""
        <tr>
            <td style="width: 10mm; text-align: center;">{i+1})</td>
            <td style="width: 80mm;">{item_display}</td>
            <td style="width: 30mm; text-align: right;">{item['weight']} g</td>
        </tr>
        """

    # --- 3. HTML Structure ---
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>Print {data['form_no']}</title>
        <style>
            @page {{ size: 177mm 215mm; margin: 0; }}
            body {{ margin: 0; padding: 0; font-family: 'Arial', sans-serif; font-size: 14px; font-weight: bold; background: transparent; }}
            .paper {{ width: 177mm; height: 215mm; position: relative; }}
            .field {{ position: absolute; white-space: nowrap; }}
            .item-table {{ position: absolute; border-collapse: collapse; font-size: 14px; }}
            .item-table td {{ padding: 2px 5px; }}
        </style>
    </head>
    <body>
        <div class="paper">
            <div class="field" style="top: {layout['date']['top']}mm; left: {layout['date']['left']}mm; font-size: 18px;">
                {data['date']}
            </div>
            <div class="field" style="top: {layout['time']['top']}mm; left: {layout['time']['left']}mm;">
                {current_time}
            </div>
            <div class="field" style="top: {layout['name']['top']}mm; left: {layout['name']['left']}mm;">
                {data['name']}
            </div>
            <div class="field" style="top: {layout['father_name']['top']}mm; left: {layout['father_name']['left']}mm;">
                {data['father_name']}
            </div>
            <div class="field" style="top: {layout['address']['top']}mm; left: {layout['address']['left']}mm;">
                {data['address']}, {data['post']} - {data['pincode']}
            </div>
            <div class="field" style="top: {layout['phone']['top']}mm; left: {layout['phone']['left']}mm; font-size: 16px;">
                {data['phone']}
            </div>
            <div class="field" style="top: {layout['original_amount']['top']}mm; left: {layout['original_amount']['left']}mm; font-size: 20px;">
                {data['original_amount']}/-
            </div>
            <div class="field" style="top: {layout['value_amount']['top']}mm; left: {layout['value_amount']['left']}mm;">
                {data['value_amount']}/-
            </div>
            <table class="item-table" style="top: {layout['items_table']['top']}mm; left: {layout['items_table']['left']}mm;">
                <tbody>{item_rows}</tbody>
            </table>
        </div>
        <script>
            window.onload = function() {{ setTimeout(function() {{ window.print(); }}, 50); }};
            window.onafterprint = function() {{ window.close(); }};
        </script>
    </body>
    </html>
    """
    return html_content