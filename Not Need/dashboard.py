import streamlit as st
import sqlite3
import pandas as pd
import plotly.express as px

# Set the page configuration for the web browser
st.set_page_config(page_title="Loan Business Dashboard", layout="wide")

st.title("📈 Daily Loan Dispersal Trend")
st.markdown("This dashboard tracks the daily trend of Gold, Silver, and the Total loan amounts given out.")

# --- STEP 1: Fetch Data from Database ---
@st.cache_data
def load_and_process_data():
    conn = sqlite3.connect('users.db')
    
    query = """
        SELECT loan_date as date, total_given_amount as gold_amount, 0 as silver_amount 
        FROM gold_loan
        UNION ALL
        SELECT loan_date as date, 0 as gold_amount, total_given_amount as silver_amount 
        FROM silver_loan
    """
    
    # Read the query into a Pandas DataFrame (Fixed the typo here!)
    df = pd.read_sql_query(query, conn)
    conn.close()
    
    # Process Dates
    df['date'] = pd.to_datetime(df['date'], format='%d/%m/%Y', errors='coerce')
    df = df.dropna(subset=['date'])
    
    # Group by Day
    daily_totals = df.groupby('date')[['gold_amount', 'silver_amount']].sum().reset_index()
    
    # ---> NEW: Calculate Total Loan Amount Column <---
    daily_totals['total_loan_amount'] = daily_totals['gold_amount'] + daily_totals['silver_amount']
    
    # Sort the data sequentially by date
    daily_totals = daily_totals.sort_values('date')
    
    return daily_totals

# Load the data
data = load_and_process_data()

# --- STEP 2: Build the User Interface (Filters & Charts) ---

if data.empty:
    st.warning("No loan data found in the database.")
else:
    # Set up the FROM and TO date filters in the sidebar
    min_date = data['date'].min().date()
    max_date = data['date'].max().date()
    
    st.sidebar.header("Filter Options")
    date_range = st.sidebar.date_input(
        "Select Date Range (From - To):",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date
    )
    
    # Apply the date filter based on user selection
    if len(date_range) == 2:
        start_date, end_date = date_range
        start_date = pd.to_datetime(start_date)
        end_date = pd.to_datetime(end_date)
        filtered_data = data[(data['date'] >= start_date) & (data['date'] <= end_date)]
    else:
        filtered_data = data
        
    # --- STEP 3: Create the Plotly Line Graph ---
    fig = px.line(
        filtered_data, 
        x='date', 
        y=['gold_amount', 'silver_amount', 'total_loan_amount'], # Added total column here
        title="Daily Loan Dispersal (Gold, Silver & Total)",
        labels={
            'date': 'Loan Date',
            'value': 'Amount (₹)',
            'variable': 'Category'
        },
        color_discrete_map={
            'gold_amount': '#FFD700',       # Gold color
            'silver_amount': '#C0C0C0',     # Silver color
            'total_loan_amount': '#FF4B4B'  # Bold Red for the Total line
        },
        markers=True # This adds dots to the line chart for each day
    )
    
    # Make lines thicker, dots bigger, and set hover mode to show all 3 values at once
    fig.update_traces(line=dict(width=3), marker=dict(size=8))
    fig.update_layout(xaxis_tickangle=-45, hovermode="x unified")
    
    # Clean up the names in the legend
    legend_names = {
        'gold_amount': 'Gold Loan', 
        'silver_amount': 'Silver Loan', 
        'total_loan_amount': 'Total Loan Amount'
    }
    fig.for_each_trace(lambda t: t.update(name=legend_names[t.name],
                                          legendgroup=legend_names[t.name],
                                          hovertemplate=t.hovertemplate.replace(t.name, legend_names[t.name])))
    
    # Display the chart
    st.plotly_chart(fig, use_container_width=True)

    # --- STEP 4: Display Summary Table ---
    st.subheader("Data Summary Table")
    display_df = filtered_data.copy()
    
    # Format date and rename columns beautifully for the table
    display_df['date'] = display_df['date'].dt.strftime('%d-%m-%Y')
    display_df.rename(columns={
        'date': 'Date',
        'gold_amount': 'Gold Amount (₹)',
        'silver_amount': 'Silver Amount (₹)',
        'total_loan_amount': 'Total Amount (₹)'
    }, inplace=True)
    
    st.dataframe(display_df, use_container_width=True)