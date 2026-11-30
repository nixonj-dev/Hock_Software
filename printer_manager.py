# File: printer_manager.py

import win32print
import tempfile
import os
import sys
import subprocess
import time
import pdfkit

class PrinterManager:
    @staticmethod
    def get_base_path():
        """
        PyInstaller Magic: This finds the exact folder where your .exe is running 
        on the new laptop, so it can find your printer folders dynamically!
        """
        if getattr(sys, 'frozen', False):
            # Running as a compiled .exe
            return os.path.dirname(sys.executable)
        else:
            # Running as a normal Python script in your editor
            return os.path.dirname(os.path.abspath(__file__))

    @staticmethod
    def get_available_printers():
        try:
            printers = win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS)
            return [printer[2] for printer in printers]
        except Exception:
            return []

    @staticmethod
    def print_html_silently(html_content, printer_name, job_type="RECEIPT"):
        
        # --- NEW DYNAMIC PATH CONFIGURATION ---
        base_dir = PrinterManager.get_base_path()
        wkhtmltopdf_path = os.path.join(base_dir, 'wkhtmltopdf', 'bin', 'wkhtmltopdf.exe')
        sumatra_path = os.path.join(base_dir, 'SumatraPDF', 'SumatraPDF.exe')
        
        # --- VALIDATION ---
        if not printer_name or printer_name == "None" or printer_name == "":
            return False, "No printer assigned. Please go to Settings and assign a printer."
            
        if not os.path.exists(wkhtmltopdf_path):
            return False, f"wkhtmltopdf missing! Expected at: {wkhtmltopdf_path}"
            
        if not os.path.exists(sumatra_path):
            return False, f"SumatraPDF missing! Expected at: {sumatra_path}"

        # --- PDF GENERATION ---
        config = pdfkit.configuration(wkhtmltopdf=wkhtmltopdf_path)
        
        if job_type == "CARD":
            options = {
                'page-width': '100mm', 'page-height': '100mm',
                'margin-top': '0mm', 'margin-right': '0mm', 'margin-bottom': '0mm', 'margin-left': '0mm',
                'disable-smart-shrinking': '', 'quiet': ''
            }
        else:
            options = { 'page-size': 'A4', 'quiet': '' }

        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_pdf:
            pdf_path = tmp_pdf.name

        try:
            # Convert HTML to PDF
            pdfkit.from_string(html_content, pdf_path, configuration=config, options=options)
            
            # --- NEW: Set SumatraPDF Print Settings based on Job Type ---
            print_args = [sumatra_path, "-print-to", printer_name]
            
            if job_type == "CARD":
                # 'noscale' forces exact millimeters, preventing the Epson from stretching it
                print_args.extend(["-print-settings", "noscale"])
            else:
                # 'shrink' is safe for A4 receipts
                print_args.extend(["-print-settings", "shrink"])
                
            print_args.extend(["-silent", pdf_path])
            
            # Print Silently
            subprocess.run(print_args, check=True)
            
            return True, "Job sent successfully."
            
        except subprocess.CalledProcessError as e:
            return False, f"SumatraPDF failed to print: {e}"
        except Exception as e:
            return False, f"Print engine error: {e}"
        finally:
            # Clean up the temp file after giving Windows time to spool
            time.sleep(2)
            if os.path.exists(pdf_path):
                try: os.remove(pdf_path)
                except: pass