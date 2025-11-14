import streamlit as st
import pandas as pd
import numpy as np
import logging
import sys
from io import StringIO, BytesIO

# Configure logger
# Logs will be written to allocation.log and standard output
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('allocation.log') # Log to a file
    ]
)
logger = logging.getLogger(__name__)

# --- Core Allocation Logic ---

def allocate_btp_mtp(df_students: pd.DataFrame):
    """
    Implements the BTP/MTP allocation logic based on CGPA and Mod N preference system.
    """
    
    # 1. Count faculties dynamically and determine N
    non_pref_cols = ['Roll', 'Name', 'Email', 'CGPA']
    faculty_cols = [col for col in df_students.columns if col not in non_pref_cols]
    N = len(faculty_cols)
    
    if N == 0:
        raise ValueError("No faculty preference columns found.")
    
    S = len(df_students)
    base_quota = S // N
    extra_quota_count = S % N

    # 2. Sort by CGPA (descending)
    df_sorted = df_students.sort_values(by='CGPA', ascending=False).reset_index(drop=True)
    
    # 3. Allocation logic
    
    # Determine the final quota for each faculty
    faculty_quota = {fac: base_quota for fac in faculty_cols}
    # Assign the extra quota (if any)
    for i in range(extra_quota_count):
         faculty_quota[faculty_cols[i]] += 1

    faculty_allocation_count = {fac: 0 for fac in faculty_cols}
    allocation_results = []
    fac_pref_stats = {fac: {i: 0 for i in range(1, N + 1)} for fac in faculty_cols}

    # Iterate through students in CGPA order (merit)
    for index, student in df_sorted.iterrows():
        allocated = False
        
        # Create a preference map: {Pref_Rank: Faculty_Name}
        pref_map = {int(student[fac_col]): fac_col for fac_col in faculty_cols}
        
        # Check preferences from 1st to Nth
        for rank in range(1, N + 1):
            fac_name = pref_map.get(rank)
            
            if fac_name is None:
                continue
            
            # Check if the faculty's quota is not full
            if faculty_allocation_count[fac_name] < faculty_quota[fac_name]:
                
                # Allocate the student
                faculty_allocation_count[fac_name] += 1
                
                allocation_results.append({
                    'Roll': student['Roll'],
                    'Name': student['Name'],
                    'Email': student['Email'],
                    'CGPA': student['CGPA'],
                    'Allocated_Fac': fac_name,
                    'Pref_Rank': rank
                })
                
                # Update stats for Output B
                fac_pref_stats[fac_name][rank] += 1
                
                allocated = True
                break
        
        if not allocated:
            logger.warning(f"Student {student['Roll']} could not be allocated. All preferred faculty quotas are full.")
            allocation_results.append({
                'Roll': student['Roll'],
                'Name': student['Name'],
                'Email': student['Email'],
                'CGPA': student['CGPA'],
                'Allocated_Fac': 'UNALLOCATED',
                'Pref_Rank': np.nan
            })

    # --- Prepare Output A: Allocation CSV ---
    df_allocation = pd.DataFrame(allocation_results)
    df_output_a = df_students.merge(df_allocation[['Roll', 'Allocated_Fac', 'Pref_Rank']], on='Roll', how='left')
    
    # --- Prepare Output B: Faculty Preference Stats CSV ---
    data_for_df_b = []
    for fac in faculty_cols:
        row = {'Fac': fac}
        for rank in range(1, N + 1):
            row[f'Count Pref {rank}'] = fac_pref_stats[fac][rank]
        data_for_df_b.append(row)
        
    df_output_b = pd.DataFrame(data_for_df_b)
    
    return df_output_a, df_output_b, pd.Series(faculty_allocation_count)

# --- Streamlit Application ---

def main():
    st.set_page_config(page_title="BTP/MTP Allocation System", layout="centered")
    st.title("BTP/MTP Allocation System (Merit-Based, Fixed Quota)")
    st.markdown("Upload the student preference and CGPA data file to run the allocation algorithm.")

    uploaded_file = st.file_uploader("Upload input_btp_mtp_allocation.csv", type="csv")

    if uploaded_file is not None:
        try:
            # Read the file
            df_students = pd.read_csv(uploaded_file)
            st.success("File uploaded successfully!")
            
            # Run the allocation
            df_allocation, df_stats, allocation_summary = allocate_btp_mtp(df_students.copy())

            st.subheader("Allocation Results")
            st.success("Allocation completed successfully!")
            
            # Display Allocation Summary
            st.markdown("### Allocation Summary (Quota: 5 Students/Faculty)")
            st.dataframe(allocation_summary.rename("Allocated Students"))
            
            st.markdown("---")
            
            # Output A: Allocation CSV
            st.markdown("### A) Final Allocation List")
            st.dataframe(df_allocation.head(10))
            
            # Create a CSV download link for Output A
            csv_output_a = df_allocation.to_csv(index=False).encode('utf-8')
            st.download_button(
                label="Download output_btp_mtp_allocation.csv",
                data=csv_output_a,
                file_name='output_btp_mtp_allocation.csv',
                mime='text/csv',
                key='download-a'
            )
            
            st.markdown("---")
            
            # Output B: Faculty Preference Stats
            st.markdown("### B) Faculty Preference Stats")
            st.dataframe(df_stats)
            
            # Create a CSV download link for Output B
            csv_output_b = df_stats.to_csv(index=False).encode('utf-8')
            st.download_button(
                label="Download fac_preference_count.csv",
                data=csv_output_b,
                file_name='fac_preference_count.csv',
                mime='text/csv',
                key='download-b'
            )
            
        except ValueError as ve:
            logger.error(f"Data error: {ve}")
            st.error(f"**Data Error:** {ve}. Please check your input file for missing or incorrect columns/values.")
        except Exception as e:
            logger.error(f"Unexpected error during allocation: {e}", exc_info=True)
            st.error("An unexpected error occurred during the allocation process.")
            st.warning("See `allocation.log` for details if running locally.")

if __name__ == '__main__':
    # Add try-catch for the main function to catch Streamlit start-up issues
    try:
        main()
    except Exception as e:
        logger.critical(f"Streamlit application failed to start: {e}", exc_info=True)
        # Cannot use st.error here as Streamlit is likely not running