import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import datetime
from tkcalendar import DateEntry
import app_styles as styles
import pandas as pd
import tempfile
import webbrowser
import os
import base64
import io

# --- Matplotlib Imports for Graphing ---
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
plt.style.use('seaborn-v0_8-whitegrid')

class InterestPage(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=styles.COLOR_BACKGROUND)

        self.from_date = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.to_date = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.total_interest_var = tk.StringVar(value="₹ 0.00")
        
        # --- NEW: Filter for loan type ---
        self.loan_type_filter_var = tk.StringVar(value="All")
        # --- END NEW ---
        
        self.report_data = pd.DataFrame()
        self.form_no_map = {}
        self.current_chart_type = tk.StringVar(value="Bar")
        
        self._setup_scrollable_frame()
        self._create_widgets()
        
        # --- MODIFIED: Load the map first, then fetch data ---
        self._build_form_no_map()
        self.fetch_and_display_data()
        # --- END MODIFIED ---

    def _setup_scrollable_frame(self):
        """Creates the main canvas and scrollbar for the whole page."""
        self.canvas = tk.Canvas(self, bg=styles.COLOR_BACKGROUND, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas, bg=styles.COLOR_BACKGROUND)

        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self.canvas_window, width=e.width))

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

    def _create_widgets(self):
        main_frame = self.scrollable_frame
        main_frame.columnconfigure(0, weight=1)

        header_frame = tk.Frame(main_frame, bg=styles.COLOR_BACKGROUND)
        header_frame.grid(row=0, column=0, sticky="ew", padx=25, pady=(20, 10))
        tk.Label(header_frame, text="Interest Income Dashboard", font=styles.FONT_TITLE, bg=styles.COLOR_BACKGROUND).pack(side="left")
        
        filter_frame = tk.Frame(main_frame, bg=styles.COLOR_BACKGROUND)
        filter_frame.grid(row=1, column=0, sticky="ew", padx=25, pady=10)
        
        tk.Label(filter_frame, text="From:", font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(0, 5))
        from_cal = DateEntry(filter_frame, textvariable=self.from_date, width=12, date_pattern='dd/mm/y', font=styles.FONT_BODY)
        from_cal.pack(side="left", padx=(0, 20))
        from_cal.bind("<<DateEntrySelected>>", self.fetch_and_display_data)

        tk.Label(filter_frame, text="To:", font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(0, 5))
        to_cal = DateEntry(filter_frame, textvariable=self.to_date, width=12, date_pattern='dd/mm/y', font=styles.FONT_BODY)
        to_cal.pack(side="left", padx=(0, 20))
        to_cal.bind("<<DateEntrySelected>>", self.fetch_and_display_data)
        
        # --- NEW: Loan Type Filter ---
        tk.Label(filter_frame, text="Loan Type:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(10, 5))
        loan_type_options = ["All", "GL", "SL", "BG", "BS", "BXG", "BXS"]
        loan_type_combo = ttk.Combobox(filter_frame, textvariable=self.loan_type_filter_var, values=loan_type_options, state="readonly", font=styles.FONT_BODY)
        loan_type_combo.pack(side="left", padx=(0, 20))
        loan_type_combo.bind("<<ComboboxSelected>>", self.fetch_and_display_data)
        # --- END NEW ---
        
        tk.Button(filter_frame, text="Print Report", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_BLUE, fg="white", relief="flat", command=self._print_report).pack(side="right", padx=(20, 0))
        
        summary_card = tk.Frame(main_frame, bg=styles.COLOR_SURFACE, highlightbackground="#d5dbdb", highlightthickness=1)
        summary_card.grid(row=2, column=0, sticky="ew", padx=25, pady=10)
        tk.Label(summary_card, text="Total Interest Earned in Period (for selected filter)", font=styles.FONT_HEADER, bg=styles.COLOR_SURFACE, fg=styles.COLOR_SECONDARY_TEXT).pack(pady=(10,0))
        tk.Label(summary_card, textvariable=self.total_interest_var, font=styles.FONT_HERO, bg=styles.COLOR_SURFACE, fg=styles.COLOR_ACCENT_GREEN).pack(pady=(0,10))

        content_frame = tk.Frame(main_frame, bg=styles.COLOR_BACKGROUND)
        content_frame.grid(row=3, column=0, sticky="nsew", padx=25, pady=10)
        content_frame.columnconfigure(0, weight=1); content_frame.rowconfigure(0, weight=1)

        graph_frame = tk.LabelFrame(content_frame, text="Interest Visualization", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE, padx=15, pady=10)
        graph_frame.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
        graph_frame.rowconfigure(1, weight=1); graph_frame.columnconfigure(0, weight=1)
        
        button_bar = tk.Frame(graph_frame, bg=styles.COLOR_SURFACE)
        button_bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        
        for chart_type in ["Bar", "Line", "Pie"]:
            btn = tk.Radiobutton(button_bar, text=f"{chart_type} Chart", variable=self.current_chart_type, value=chart_type, indicatoron=0, command=self.draw_graph, font=styles.FONT_BODY_BOLD, width=12, relief="raised", bd=2, selectcolor=styles.COLOR_ACCENT_BLUE)
            btn.pack(side="left", padx=5, ipady=5)
            setattr(self, f"{chart_type.lower()}_btn", btn)

        self.canvas_frame = tk.Frame(graph_frame, bg='white')
        self.canvas_frame.grid(row=1, column=0, sticky="nsew")
        self.tooltip = tk.Label(self.canvas_frame, text="", bg="lightyellow", relief="solid", borderwidth=1, font=("Arial", 9))

        data_frame = tk.LabelFrame(content_frame, text="Daily Interest Breakdown (for selected filter)", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE, padx=10, pady=10)
        data_frame.grid(row=1, column=0, sticky="nsew")
        data_frame.rowconfigure(0, weight=1); data_frame.columnconfigure(0, weight=1)

        # --- MODIFIED: Updated Treeview columns ---
        self.tree = ttk.Treeview(data_frame, columns=("date", "new", "doc_charge", "close", "due", "total"), show="headings", height=8)
        self.tree.grid(row=0, column=0, sticky="nsew")
        
        self.tree.heading("date", text="Date"); self.tree.column("date", width=120, anchor="center")
        self.tree.heading("new", text="New Loan Int."); self.tree.column("new", width=150, anchor="e")
        self.tree.heading("doc_charge", text="Doc Charge"); self.tree.column("doc_charge", width=150, anchor="e") # New
        self.tree.heading("close", text="Closing Int."); self.tree.column("close", width=150, anchor="e")
        self.tree.heading("due", text="Due/Other Int."); self.tree.column("due", width=150, anchor="e")
        self.tree.heading("total", text="Daily Total"); self.tree.column("total", width=150, anchor="e")
        # --- END MODIFIED ---

        tree_scroll = ttk.Scrollbar(data_frame, orient="vertical", command=self.tree.yview)
        tree_scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=tree_scroll.set)
        
    def _build_form_no_map(self):
        """
        NEW: Creates a Python dictionary that maps every form_no in the
        database to its loan type (e.g., 'GL', 'BS').
        """
        self.form_no_map = {}
        loan_tables = {
            "gold_loan": "GL", "silver_loan": "SL",
            "BigLoanGold": "BG", "BigLoanSilver": "BS",
            "BoxLoanGold": "BXG", "BoxLoanSilver": "BXS"
        }
        
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                for table, prefix in loan_tables.items():
                    cursor.execute(f"SELECT form_no FROM {table}")
                    for row in cursor.fetchall():
                        self.form_no_map[row[0]] = prefix
            print(f"Built form_no map with {len(self.form_no_map)} entries.")
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to build loan map: {e}")

    def fetch_and_display_data(self, event=None):
        """
        MODIFIED: This function now performs all data filtering and aggregation
        using Pandas for high performance and flexibility.
        """
        from_date = datetime.datetime.strptime(self.from_date.get(), "%d/%m/%Y").strftime('%Y%m%d')
        to_date = datetime.datetime.strptime(self.to_date.get(), "%d/%m/%Y").strftime('%Y%m%d')
        
        try:
            conn = sqlite3.connect(styles.DB_PATH)
            # 1. Fetch ALL data from the log within the date range
            query = """
                SELECT log_date, source, amount, related_form_no
                FROM interest_log
                WHERE substr(log_date, 7, 4) || substr(log_date, 4, 2) || substr(log_date, 1, 2) BETWEEN ? AND ?
            """
            raw_data = pd.read_sql_query(query, conn, params=(from_date, to_date))
            conn.close()

            if raw_data.empty:
                self.report_data = pd.DataFrame()
                self.update_ui()
                return

            # 2. Map 'related_form_no' to its 'loan_type' (GL, SL, etc.)
            raw_data['loan_type'] = raw_data['related_form_no'].map(self.form_no_map).fillna('Other')

            # 3. Apply the Loan Type Filter
            selected_type = self.loan_type_filter_var.get()
            if selected_type == "All":
                filtered_df = raw_data
            else:
                # Filter to include the selected type AND 'Other' (for Due/Extra)
                filtered_df = raw_data[
                    (raw_data['loan_type'] == selected_type) | 
                    (raw_data['loan_type'] == 'Other')
                ]

            # 4. Group data into the categories we want
            filtered_df['log_date'] = pd.to_datetime(filtered_df['log_date'], format='%d/%m/%Y')
            
            # Pivot the data by the 'source' column
            pivot = filtered_df.pivot_table(
                index='log_date',
                columns='source',
                values='amount',
                aggfunc='sum'
            ).fillna(0)

            # 5. Create the final DataFrame with our desired columns
            # This cleanly combines sources into the correct buckets
            final_df = pd.DataFrame(index=pivot.index)
            final_df['loan_interest'] = pivot.get('New Loan', 0)
            final_df['doc_charge'] = pivot.get('Doc Charge', 0) # Our new category
            final_df['close_interest'] = pivot.get('Loan Closure', 0)
            
            # Combine 'Due/Extra Payment' and 'Outer Loan Closure' into one "due" bucket
            due_other_cols = [col for col in ['Due/Extra Payment', 'Outer Loan Closure'] if col in pivot.columns]
            final_df['due_interest'] = pivot[due_other_cols].sum(axis=1)

            self.report_data = final_df

        except (sqlite3.Error, ValueError) as e:
            messagebox.showerror("Database Error", f"Failed to fetch interest data: {e}")
            self.report_data = pd.DataFrame()

        self.update_ui()


    def update_ui(self):
        """
        MODIFIED: Updates the UI based on the new self.report_data structure,
        which now includes 'doc_charge'.
        """
        total_interest = 0 if self.report_data.empty else self.report_data.sum().sum()
        self.total_interest_var.set(f"₹ {total_interest:,.2f}")

        for i in self.tree.get_children(): self.tree.delete(i)
        
        if not self.report_data.empty:
            # Sort by date (index) just in case
            sorted_data = self.report_data.sort_index()
            
            for date, row in sorted_data.iterrows():
                daily_total = row.sum()
                self.tree.insert("", "end", values=(
                    date.strftime('%d-%m-%Y'),
                    f"₹ {row.loan_interest:,.2f}",
                    f"₹ {row.doc_charge:,.2f}",      # New column added
                    f"₹ {row.close_interest:,.2f}",
                    f"₹ {row.due_interest:,.2f}",
                    f"₹ {daily_total:,.2f}"
                ))

        self.draw_graph()

    def draw_graph(self):
        """
        MODIFIED: Draws graphs for the 4 categories:
        'loan_interest', 'doc_charge', 'close_interest', 'due_interest'
        """
        for chart in ["Bar", "Line", "Pie"]:
            btn = getattr(self, f"{chart.lower()}_btn")
            is_active = self.current_chart_type.get() == chart
            btn.config(relief="sunken" if is_active else "raised", 
                       bg=styles.COLOR_ACCENT_BLUE if is_active else "#f0f0f0", 
                       fg="white" if is_active else "black")

        for widget in self.canvas_frame.winfo_children():
            widget.destroy()
        self.tooltip = tk.Label(self.canvas_frame, text="", bg="lightyellow", relief="solid", borderwidth=1, font=("Arial", 9))

        if self.report_data.empty:
            tk.Label(self.canvas_frame, text="No data available to display graph.", font=styles.FONT_BODY).pack(pady=50)
            return

        fig = Figure(figsize=(5, 4), dpi=100)
        fig.patch.set_facecolor('white')
        ax = fig.add_subplot(111)
        ax.set_facecolor('white')
        
        chart_mode = self.current_chart_type.get()
        
        # Define colors for our 4 categories
        color_palette = ['#4C72B0', '#E57373', '#55A868', '#C44E52'] # Blue, Red(ish), Green, Dark Red
        
        if chart_mode in ["Bar", "Line"]:
            plot_kwargs = {
                'kind': 'bar' if chart_mode == "Bar" else 'line',
                'stacked': False,
                'ax': ax,
                'color': color_palette
            }
            if chart_mode == "Line":
                plot_kwargs['marker'] = 'o'
            
            # Plot the 4 columns
            self.report_data.plot(**plot_kwargs)
            
            title = "Daily Interest by Source" if chart_mode == "Bar" else "Daily Interest Trend"
            ax.set_title(title, fontsize=12)
            fig.autofmt_xdate(rotation=45, ha="right")
        
        elif chart_mode == "Pie":
            # Get the sum of all 4 columns
            totals = self.report_data.sum()
            # Filter out any categories that are zero
            totals = totals[totals > 0]
            
            labels = [f'{idx.replace("_", " ").title()}\n(₹{val:,.0f})' for idx, val in totals.items()]
            
            wedges, _, _ = ax.pie(totals, autopct='%1.1f%%', startangle=140,
                                     colors=[color_palette[i] for i, v in enumerate(self.report_data.sum()) if v > 0])
            ax.legend(wedges, labels, title="Interest Type", loc="center left", bbox_to_anchor=(0.9, 0, 0.5, 1))
            ax.set_title("Interest Source Contribution", fontsize=12)

        if chart_mode != "Pie":
            # Rename columns for a prettier legend
            ax.legend(title='Interest Type', fontsize=8, labels=['New Loan', 'Doc Charge', 'Closing', 'Due/Other'])
        ax.set_ylabel("Amount (₹)", fontsize=9)
        ax.set_xlabel(None)
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, self.canvas_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        canvas.mpl_connect("motion_notify_event", lambda event: self._on_hover(event, ax, chart_mode))
    
    def _on_hover(self, event, ax, chart_mode):
        visible = self.tooltip.winfo_viewable()
        if event.inaxes != ax:
            if visible: self.tooltip.place_forget()
            return
        
        found = False
        if chart_mode == "Bar":
            for bar in ax.patches:
                cont, _ = bar.contains(event)
                if cont:
                    self.tooltip.config(text=f"Amount: ₹{bar.get_height():,.2f}")
                    self.tooltip.place(x=event.x + 15, y=event.y)
                    found = True
                    break
        elif chart_mode == "Line":
             for line in ax.get_lines():
                cont, ind = line.contains(event)
                if cont:
                    _, ydata = line.get_data()
                    self.tooltip.config(text=f"Amount: ₹{ydata[ind['ind'][0]]:,.2f}")
                    self.tooltip.place(x=event.x + 15, y=event.y)
                    found = True
                    break
        elif chart_mode == "Pie":
            totals = self.report_data.sum()
            totals = totals[totals > 0] # Filter out zeros
            for i, wedge in enumerate(ax.patches):
                cont, _ = wedge.contains(event)
                if cont:
                    label = totals.index[i].replace('_', ' ').title()
                    value = totals.iloc[i]
                    self.tooltip.config(text=f"{label}\nAmount: ₹{value:,.2f}")
                    self.tooltip.place(x=event.x + 15, y=event.y)
                    found = True
                    break

        if not found and visible:
            self.tooltip.place_forget()

    def _print_report(self):
        """
        MODIFIED: Generates a two-page report including the new 'Doc Charge' column.
        """
        if self.report_data.empty:
            messagebox.showinfo("No Data", "There is no data to print.")
            return

        images_b64 = {}
        for chart_type in ["Bar", "Line", "Pie"]:
            fig = Figure(figsize=(8, 4.5), dpi=120)
            ax = fig.add_subplot(111)
            self._draw_graph_for_print(ax, fig, chart_type)
            
            with io.BytesIO() as buf:
                fig.savefig(buf, format='png')
                images_b64[chart_type] = base64.b64encode(buf.getvalue()).decode('utf-8')
            plt.close(fig)

        total = self.report_data.sum().sum()
        
        # --- NEW: Generate HTML for the daily data table ---
        table_html = "<table class='data-table'><thead><tr><th>Date</th><th>New Loan Int.</th><th>Doc Charge</th><th>Closing Int.</th><th>Due/Other Int.</th><th>Daily Total</th></tr></thead><tbody>"
        
        # Sort by date for the table
        sorted_data = self.report_data.sort_index()
        
        for date, row in sorted_data.iterrows():
            daily_total = row.sum()
            table_html += f"""
                <tr>
                    <td>{date.strftime('%d-%m-%Y')}</td>
                    <td class='amount'>₹ {row.loan_interest:,.2f}</td>
                    <td class='amount'>₹ {row.doc_charge:,.2f}</td>
                    <td class='amount'>₹ {row.close_interest:,.2f}</td>
                    <td class='amount'>₹ {row.due_interest:,.2f}</td>
                    <td class='amount total-col'>₹ {daily_total:,.2f}</td>
                </tr>
            """
        table_html += "</tbody></table>"

        # --- NEW: Build the final multi-page HTML ---
        html = f"""
        <!DOCTYPE html><html><head><title>Interest Report</title><style>
        body {{ font-family: Arial, sans-serif; }} .container {{ width: 900px; margin: auto; }}
        h1, h2 {{ text-align: center; color: #333; border-bottom: 1px solid #ccc; padding-bottom: 10px;}}
        .total {{ font-weight: bold; font-size: 1.5em; text-align:center; margin: 20px 0; }}
        .graph-container {{ margin-top: 30px; text-align: center; page-break-inside: avoid; }}
        .graph-container img {{ max-width: 100%; height: auto; border: 1px solid #ddd; }}
        .page-break {{ page-break-before: always; }}
        .data-table {{ width: 100%; border-collapse: collapse; margin-top: 20px; font-size: 0.9em;}}
        .data-table th, .data-table td {{ border: 1px solid #ddd; padding: 8px; }}
        .data-table th {{ background-color: #f2f2f2; }}
        .amount {{ text-align: right; }} .total-col {{ font-weight: bold; }}
        </style></head><body><div class="container">
        <h1>Interest Income Report</h1>
        <h2>Period: {self.from_date.get()} to {self.to_date.get()}</h2>
        <h3>Loan Type Filter: {self.loan_type_filter_var.get()}</h3>
        <p class="total">Total Interest Earned: ₹ {total:,.2f}</p>
        <div class="graph-container"><h2>Daily Summary - Bar Chart</h2><img src="data:image/png;base64,{images_b64['Bar']}"></div>
        <div class="graph-container"><h2>Daily Summary - Line Graph</h2><img src="data:image/png;base64,{images_b64['Line']}"></div>
        <div class="graph-container"><h2>Overall Contribution - Pie Chart</h2><img src="data:image/png;base64,{images_b64['Pie']}"></div>
        
        <div class="page-break"></div>
        
        <h2>Daily Interest Breakdown</h2>
        {table_html}
        </div></body></html>
        """
        
        try:
            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f:
                f.write(html)
            webbrowser.open(f'file://{os.path.realpath(f.name)}')
        except Exception as e:
            messagebox.showerror("Error", f"Could not open print preview: {e}")

    def _draw_graph_for_print(self, ax, fig, chart_type):
        """
        MODIFIED: Helper function to draw graphs for printing, now with 4 categories.
        """
        # Define colors for our 4 categories
        color_palette = ['#4C72B0', '#E57373', '#55A868', '#C44E52']
        
        if chart_type in ["Bar", "Line"]:
            plot_kwargs = {
                'kind': 'bar' if chart_type == "Bar" else 'line',
                'stacked': False,
                'ax': ax,
                'color': color_palette
            }
            if chart_type == "Line":
                plot_kwargs['marker'] = 'o'
            
            self.report_data.plot(**plot_kwargs)

            ax.xaxis.set_major_formatter(mdates.DateFormatter('%d-%m-%Y'))
            fig.autofmt_xdate(rotation=45, ha="right")

            title = "Daily Interest by Source" if chart_type == "Bar" else "Daily Interest Trend"
            ax.set_title(title, fontsize=12)

        elif chart_type == "Pie":
            totals = self.report_data.sum()
            # Filter out any categories that are zero
            totals = totals[totals > 0]
            
            labels = [idx.replace('_', ' ').title() for idx in totals.index]
            ax.pie(totals, labels=labels, autopct='%1.1f%%', startangle=140,
                   colors=[color_palette[i] for i, v in enumerate(self.report_data.sum()) if v > 0])
            ax.set_title("Interest Source Contribution", fontsize=12)
        
        if chart_type != "Pie":
             ax.legend(title='Interest Type', fontsize=8, labels=['New Loan', 'Doc Charge', 'Closing', 'Due/Other'])
        ax.set_ylabel("Amount (₹)", fontsize=9)
        ax.set_xlabel("Date", fontsize=9)
        fig.tight_layout()