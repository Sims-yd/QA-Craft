import os
import shutil
from typing import List, Optional
from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel
import chromadb
from chromadb.utils import embedding_functions
from sentence_transformers import SentenceTransformer
import google.generativeai as genai
import pymupdf # fitz
import uuid
import json
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="QACraft Backend (Real AI)")

# --- Configuration ---
CHROMA_DB_DIR = "./chroma_db"
UPLOAD_DIR = "./uploaded_files"
os.makedirs(CHROMA_DB_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

# --- Global Store (Simple In-Memory) ---
# Stores the raw HTML content of the target application for script generation
TARGET_HTML_STORE = {"content": ""}

# --- LLM Setup (Gemini) ---
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
if not GOOGLE_API_KEY:
    print("WARNING: GOOGLE_API_KEY not found in environment variables.")

genai.configure(api_key=GOOGLE_API_KEY)
model = genai.GenerativeModel('gemini-2.5-pro')

# --- Vector DB Setup ---
# Using local SentenceTransformer for embeddings to save API costs/latency on large docs
embedding_model = SentenceTransformer('all-MiniLM-L6-v2')

class LocalEmbeddingFunction(embedding_functions.EmbeddingFunction):
    def __call__(self, input: List[str]) -> List[List[float]]:
        return embedding_model.encode(input).tolist()

chroma_client = chromadb.PersistentClient(path=CHROMA_DB_DIR)
collection = chroma_client.get_or_create_collection(
    name="qacraft_knowledge_base",
    embedding_function=LocalEmbeddingFunction()
)

# --- Models ---
class TestQuery(BaseModel):
    prompt: str

class ScriptRequest(BaseModel):
    test_scenario: str
    # html_content is now optional/ignored as we use the global store
    html_content: Optional[str] = None 

# --- Helper Functions ---

def extract_text_from_file(file_path: str, file_type: str) -> str:
    text = ""
    try:
        if file_type == "application/pdf":
            doc = pymupdf.open(file_path)
            for page in doc:
                text += page.get_text()
        else: # txt, md, html
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
    except Exception as e:
        print(f"Error reading {file_path}: {e}")
    return text

def chunk_text(text: str, chunk_size: int = 1000) -> List[str]:
    return [text[i:i+chunk_size] for i in range(0, len(text), chunk_size)]

# --- Endpoints ---

@app.post("/build-knowledge-base")
async def build_knowledge_base(files: List[UploadFile] = File(...)):
    documents = []
    metadatas = []
    ids = []
    
    # Reset Target HTML Store if new HTML is uploaded
    # (Assuming the last HTML file uploaded is the target)
    
    for file in files:
        file_path = os.path.join(UPLOAD_DIR, file.filename)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        text = extract_text_from_file(file_path, file.content_type)
        
        # If it's an HTML file, save to global store for Selenium generation
        if file.filename.endswith(".html"):
            TARGET_HTML_STORE["content"] = text
            
        # Chunk and Index
        chunks = chunk_text(text)
        for i, chunk in enumerate(chunks):
            documents.append(chunk)
            metadatas.append({"source": file.filename, "chunk_id": i})
            ids.append(str(uuid.uuid4()))
            
    if documents:
        collection.add(documents=documents, metadatas=metadatas, ids=ids)
        
    return {"message": f"Processed {len(files)} files. KB updated with {len(documents)} chunks."}

@app.post("/generate-test-cases")
async def generate_test_cases(query: TestQuery):
    # 1. Retrieve Context
    results = collection.query(query_texts=[query.prompt], n_results=3)
    context_chunks = results['documents'][0] if results['documents'] else []
    context_str = "\n\n".join(context_chunks)
    
    # 2. Prompt Gemini
    prompt = f"""
    Context from documentation:
    {context_str}
    
    User Requirement: {query.prompt}
    
    Task: Generate comprehensive test cases based on the requirement and context.
    Output ONLY a JSON array of objects. Each object must have these keys:
    - "Test_ID": string (e.g., TC001)
    - "Feature": string
    - "Test_Scenario": string (detailed steps)
    - "Expected_Result": string
    - "Grounded_In": string (source filename or 'General')
    
    Do not include markdown formatting like ```json. Just the raw JSON array.
    """
    
    try:
        response = model.generate_content(prompt)
        response_text = response.text.strip()
        # Cleanup potential markdown
        if response_text.startswith("```json"):
            response_text = response_text[7:]
        if response_text.endswith("```"):
            response_text = response_text[:-3]
            
        tests_data = json.loads(response_text)
        return {"results": tests_data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"LLM Generation Error: {str(e)}")

@app.post("/generate-selenium-script")
async def generate_selenium_script(request: ScriptRequest):
    html_content = TARGET_HTML_STORE["content"]
    if not html_content:
        raise HTTPException(status_code=400, detail="No Target HTML found. Please upload an HTML file first.")
        
    prompt = f"""
    You are a Selenium QA Expert.
    
    Target HTML Page Source:
    {html_content}
    
    Test Scenario to Automate:
    {request.test_scenario}
    
    Task: Write a robust Python Selenium script to automate this scenario.
    - Use the EXACT IDs, Classes, and Names found in the HTML.
    - Include setup (webdriver.Chrome) and teardown (driver.quit).
    - Add comments explaining the steps.
    - Output ONLY valid Python code. No markdown formatting.
    """
    
    try:
        response = model.generate_content(prompt)
        script_code = response.text.strip()
        # Cleanup markdown
        if script_code.startswith("```python"):
            script_code = script_code[9:]
        if script_code.endswith("```"):
            script_code = script_code[:-3]
            
        return {"script": script_code}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"LLM Generation Error: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
