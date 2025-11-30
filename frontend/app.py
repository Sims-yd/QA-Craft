import streamlit as st
import requests
import pandas as pd
import json

# Configuration
BACKEND_URL = "http://localhost:8000"

st.set_page_config(page_title="QACraft", layout="wide")
st.title("QACraft: Autonomous QA Agent")

# Session State
if "generated_tests" not in st.session_state:
    st.session_state.generated_tests = []

# --- Sidebar ---
st.sidebar.header("Knowledge Base")
uploaded_files = st.sidebar.file_uploader("Upload Support Docs (PDF, MD, TXT)", accept_multiple_files=True)
target_html = st.sidebar.file_uploader("Upload Target HTML", type=["html"])

if st.sidebar.button("Build Knowledge Base"):
    if uploaded_files or target_html:
        files = []
        if uploaded_files:
            files.extend([("files", (f.name, f, f.type)) for f in uploaded_files])
        if target_html:
            files.append(("files", (target_html.name, target_html, target_html.type)))
        
        with st.spinner("Uploading and Indexing..."):
            try:
                # Reset file pointers
                for _, (name, f, type) in files:
                    f.seek(0)
                    
                response = requests.post(f"{BACKEND_URL}/build-knowledge-base", files=files)
                if response.status_code == 200:
                    st.sidebar.success("Knowledge Base Built!")
                else:
                    st.sidebar.error(f"Error: {response.text}")
            except Exception as e:
                st.sidebar.error(f"Connection Error: {e}")
    else:
        st.sidebar.warning("Please upload files first.")

# --- Main Content ---
tab1, tab2 = st.tabs(["Test Case Generator", "Selenium Scripter"])

# --- Tab 1: Test Case Generator ---
with tab1:
    st.header("Generate Test Cases")
    user_requirement = st.text_input("Enter Requirement (e.g., 'Generate tests for discount code')")
    
    if st.button("Generate Tests"):
        if user_requirement:
            with st.spinner("Querying Knowledge Base..."):
                try:
                    payload = {"prompt": user_requirement}
                    response = requests.post(f"{BACKEND_URL}/generate-test-cases", json=payload)
                    if response.status_code == 200:
                        data = response.json()
                        st.session_state.generated_tests = data.get("results", [])
                        st.success(f"Generated {len(st.session_state.generated_tests)} test cases.")
                    else:
                        st.error(f"Error: {response.text}")
                except Exception as e:
                    st.error(f"Connection Error: {e}")
        else:
            st.warning("Please enter a requirement.")

    if st.session_state.generated_tests:
        df = pd.DataFrame(st.session_state.generated_tests)
        st.dataframe(df)

# --- Tab 2: Selenium Scripter ---
with tab2:
    st.header("Generate Selenium Script")
    
    if st.session_state.generated_tests:
        # Create a list of options for the selectbox
        test_options = [f"{t['Test_ID']}: {t['Test_Scenario']}" for t in st.session_state.generated_tests]
        selected_option = st.selectbox("Select Test Case", test_options)
        
        if st.button("Generate Script"):
            # Find the selected test object
            selected_test = next((t for t in st.session_state.generated_tests if f"{t['Test_ID']}: {t['Test_Scenario']}" == selected_option), None)
            
            if selected_test:
                with st.spinner("Generating Script..."):
                    try:
                        payload = {
                            "test_scenario": selected_test['Test_Scenario']
                        }
                        response = requests.post(f"{BACKEND_URL}/generate-selenium-script", json=payload)
                        if response.status_code == 200:
                            script_code = response.json().get("script", "")
                            st.code(script_code, language="python")
                        else:
                            st.error(f"Error: {response.text}")
                    except Exception as e:
                        st.error(f"Connection Error: {e}")
            else:
                st.error("Test case not found.")
    else:
        st.info("No test cases available. Generate them in Tab 1 first.")
