# QACraft: Autonomous QA Agent

QACraft is an AI-powered tool that generates test cases and Selenium scripts based on project documentation and HTML files.

## Project Structure

- `backend/`: FastAPI backend for RAG and LLM orchestration.
- `frontend/`: Streamlit frontend for user interaction.
- `project_assets/`: Sample assets (HTML, Specs) for testing.

## Setup

1.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

2.  **Run Backend**:
    Open a terminal and run:
    ```bash
    uvicorn backend.main:app --reload
    ```
    The backend will start at `http://localhost:8000`.

3.  **Run Frontend**:
    Open a separate terminal and run:
    ```bash
    streamlit run frontend/app.py
    ```
    The frontend will open in your browser (usually `http://localhost:8501`).

## Usage

1.  **Upload Assets**:
    - Go to the Sidebar.
    - Upload `project_assets/product_specs.md` and `project_assets/ui_ux_guide.txt` to "Support Docs".
    - Upload `project_assets/checkout.html` to "Target HTML".
    - Click "Build Knowledge Base".

2.  **Generate Tests**:
    - Go to "Test Case Generator" tab.
    - Enter a requirement (e.g., "Generate tests for discount code").
    - Click "Generate Tests".

3.  **Generate Script**:
    - Go to "Selenium Scripter" tab.
    - Select a generated test case.
    - Click "Generate Script".
    - Copy the generated Python code.

## Notes

- This is a demo version using a mock LLM and local ChromaDB.
- To use a real LLM (Ollama/OpenAI), update `backend/main.py`.
