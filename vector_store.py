import os
import numpy as np
from pypdf import PdfReader
from google import genai
from dotenv import load_dotenv
import db_manager

load_dotenv()

# Client implicit pentru operatiuni server-side (indexare admin)
_default_api_key = os.getenv("GOOGLE_API_KEY")
client = genai.Client(api_key=_default_api_key) if _default_api_key else None


def get_client(api_key: str = None):
    """Returnează un client GenAI izolat pentru cheia specificată (sau clientul implicit din .env)."""
    if api_key and api_key.strip():
        return genai.Client(api_key=api_key.strip())
    if client is not None:
        return client
    env_key = os.getenv("GOOGLE_API_KEY")
    if env_key:
        return genai.Client(api_key=env_key)
    raise ValueError("Nu este configurată nicio cheie Google Gemini API.")


def get_embedding(text: str, api_key: str = None):
    """Obține embedding-ul (vectorul) pentru un text folosind Gemini API cu retry în caz de rate-limit."""
    import time
    active_client = get_client(api_key)
    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = active_client.models.embed_content(
                model="gemini-embedding-2",
                contents=text
            )
            return response.embeddings[0].values
        except Exception as e:
            err_msg = str(e)
            if "RESOURCE_EXHAUSTED" in err_msg or "429" in err_msg:
                sleep_time = 15 * (attempt + 1)
                print(f"Limită de cotă atinsă. Reîncercare în {sleep_time} secunde... ({attempt+1}/{max_retries})")
                time.sleep(sleep_time)
            else:
                print(f"Eroare la generarea embedding-ului: {e}")
                break
    return None


def split_text(text: str, chunk_size: int = 1000, overlap: int = 200) -> list:
    """Împarte un text mare în bucăți (chunks) mai mici cu suprapunere (overlap)."""
    chunks = []
    start = 0
    text_len = len(text)
    
    while start < text_len:
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk.strip())
        start += (chunk_size - overlap)
        
    return [c for c in chunks if len(c) > 50] # Ignorăm chunk-urile foarte mici sau goale

def extract_text_from_pdf(pdf_path: str) -> str:
    """Extrage tot textul dintr-un fișier PDF."""
    try:
        reader = PdfReader(pdf_path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
        return text
    except Exception as e:
        print(f"Eroare la citirea PDF-ului {pdf_path}: {e}")
        return ""

def index_file(file_path: str, api_key: str = None):
    """
    Extrage textul, generează chunk-urile, 
    calculează embedding-urile și le salvează în SQLite.
    """
    filename = os.path.basename(file_path)
    file_ext = os.path.splitext(filename)[1].lower()
    
    # 1. Extragere text
    text = ""
    if file_ext == ".pdf":
        text = extract_text_from_pdf(file_path)
    elif file_ext in [".txt", ".md"]:
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                text = f.read()
        except Exception as e:
            print(f"Eroare la citirea fișierului text: {e}")
            return False
    else:
        print(f"Format nesuportat: {file_ext}")
        return False
        
    if not text.strip():
        print(f"Nu s-a putut extrage text din {filename}.")
        return False
        
    # 2. Salvare document în baza de date
    doc_id = db_manager.add_document(filename, file_ext)
    if not doc_id:
        print(f"Documentul {filename} este deja înregistrat.")
        return False
        
    # 3. Chunking
    chunks = split_text(text)
    print(f"Indexare {filename}: se generează {len(chunks)} chunk-uri...")
    
    # 4. Generare vectori și salvare chunk-uri
    for idx, chunk in enumerate(chunks):
        vector = get_embedding(chunk, api_key=api_key)
        if vector:
            db_manager.add_chunk(doc_id, idx, chunk, vector)
            
    print(f"Indexare completă pentru {filename}!")
    return True

def cosine_similarity(v1, v2):
    """Calculează similitudinea cosinus între doi vectori."""
    v1 = np.array(v1)
    v2 = np.array(v2)
    dot_product = np.dot(v1, v2)
    norm_v1 = np.linalg.norm(v1)
    norm_v2 = np.linalg.norm(v2)
    if norm_v1 == 0 or norm_v2 == 0:
        return 0.0
    return float(dot_product / (norm_v1 * norm_v2))

def search_similar_chunks(query: str, top_k: int = 5, api_key: str = None) -> list:
    """Caută cele mai relevante bucăți de text din baza de date bazat pe o interogare."""
    query_vector = get_embedding(query, api_key=api_key)
    if not query_vector:
        return []
        
    all_chunks = db_manager.get_all_chunks()
    if not all_chunks:
        return []
        
    scored_chunks = []
    for chunk in all_chunks:
        if not chunk["embedding"]:
            continue
        sim = cosine_similarity(query_vector, chunk["embedding"])
        scored_chunks.append((sim, chunk))
        
    # Sortare descrescătoare după similitudine
    scored_chunks.sort(key=lambda x: x[0], reverse=True)
    
    # Returnăm primele top_k fragmente cu scor de similitudine rezonabil (> 0.3)
    results = []
    for score, chunk in scored_chunks[:top_k]:
        if score > 0.3:
            results.append({
                "score": score,
                "text": chunk["text_content"],
                "document_id": chunk["document_id"]
            })
            
    return results

# Starea indexării în fundal
is_indexing = False
indexing_progress = ""

def sync_local_directory(directory_path: str = "documente", api_key: str = None):
    """Scanează folderul local și indexează automat fișierele noi."""
    global is_indexing, indexing_progress
    if is_indexing:
        return 0
        
    is_indexing = True
    try:
        if not os.path.exists(directory_path):
            os.makedirs(directory_path)
            
        existing_docs = {doc["filename"] for doc in db_manager.get_all_documents()}
        files_on_disk = [f for f in os.listdir(directory_path) if f.lower().endswith(('.pdf', '.txt', '.md'))]
        new_files = [f for f in files_on_disk if f not in existing_docs]
        
        if not new_files:
            indexing_progress = "Finalizat. Nu s-au găsit fișiere noi."
            is_indexing = False
            return 0
            
        indexed_count = 0
        total_new = len(new_files)
        for idx, filename in enumerate(new_files):
            indexing_progress = f"Indexare {idx+1}/{total_new}: {filename}"
            file_path = os.path.join(directory_path, filename)
            print(f"Fișier nou detectat local: {filename}. Începe indexarea...")
            if index_file(file_path, api_key=api_key):
                indexed_count += 1
                
        indexing_progress = f"Scanare finalizată! S-au indexat {indexed_count} fișiere."
    except Exception as e:
        indexing_progress = f"Eroare: {e}"
    finally:
        is_indexing = False
        
    return indexed_count
