import sqlite3
import json
import os

DB_PATH = "devops_hub.db"

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    
    # Tabel pentru documente
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT UNIQUE,
            file_type TEXT,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Tabel pentru chunk-uri de documente
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS document_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id INTEGER,
            chunk_index INTEGER,
            text_content TEXT,
            embedding_json TEXT, -- Vectorul salvat ca JSON string
            FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
        )
    """)
    
    # Tabel pentru Job Descriptions (JD)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS job_descriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            content TEXT,
            tech_stack TEXT,
            study_plan TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Tabel pentru Chestionare (Quizzes)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS quizzes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT,
            questions_json TEXT, -- Listă de întrebări stocată ca JSON
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Tabel pentru Istoric Chestionare
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS quiz_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quiz_id INTEGER,
            score INTEGER,
            total_questions INTEGER,
            completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE
        )
    """)
    
    # Tabel pentru link-uri externe de stocare (Google Drive, Digi Storage etc.)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS storage_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Migrare sigură (backwards-compatible) pentru suport multi-user (coloana owner)
    for table in ("job_descriptions", "quizzes", "quiz_history"):
        cursor.execute(f"PRAGMA table_info({table})")
        cols = {row["name"] for row in cursor.fetchall()}
        if "owner" not in cols:
            cursor.execute(f"ALTER TABLE {table} ADD COLUMN owner TEXT DEFAULT 'sebastian'")
    
    conn.commit()
    conn.close()

# --- Operațiuni Documente ---

def add_document(filename, file_type):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO documents (filename, file_type) VALUES (?, ?)", 
            (filename, file_type)
        )
        doc_id = cursor.lastrowid
        conn.commit()
        return doc_id
    except sqlite3.IntegrityError:
        # Documentul există deja, returnăm ID-ul existent
        cursor.execute("SELECT id FROM documents WHERE filename = ?", (filename,))
        row = cursor.fetchone()
        return row["id"] if row else None
    finally:
        conn.close()

def delete_document(doc_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    conn.commit()
    conn.close()

def get_all_documents():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM documents ORDER BY uploaded_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def add_chunk(document_id, chunk_index, text_content, embedding_vector):
    conn = get_connection()
    cursor = conn.cursor()
    embedding_json = json.dumps(embedding_vector)
    cursor.execute(
        "INSERT INTO document_chunks (document_id, chunk_index, text_content, embedding_json) VALUES (?, ?, ?, ?)",
        (document_id, chunk_index, text_content, embedding_json)
    )
    conn.commit()
    conn.close()

def get_all_chunks():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM document_chunks")
    rows = cursor.fetchall()
    conn.close()
    return [
        {
            "id": row["id"],
            "document_id": row["document_id"],
            "chunk_index": row["chunk_index"],
            "text_content": row["text_content"],
            "embedding": json.loads(row["embedding_json"]) if row["embedding_json"] else []
        }
        for row in rows
    ]

# --- Operațiuni Job Descriptions ---

def add_job_description(title, content, tech_stack, study_plan, owner="sebastian"):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO job_descriptions (title, content, tech_stack, study_plan, owner) VALUES (?, ?, ?, ?, ?)",
        (title, content, tech_stack, study_plan, owner)
    )
    jd_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return jd_id

def get_all_job_descriptions(owner=None):
    conn = get_connection()
    cursor = conn.cursor()
    if owner:
        cursor.execute(
            "SELECT * FROM job_descriptions WHERE COALESCE(owner, 'sebastian') = ? ORDER BY created_at DESC",
            (owner,)
        )
    else:
        cursor.execute("SELECT * FROM job_descriptions ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def delete_job_description(jd_id, owner=None):
    conn = get_connection()
    cursor = conn.cursor()
    if owner:
        cursor.execute(
            "DELETE FROM job_descriptions WHERE id = ? AND COALESCE(owner, 'sebastian') = ?",
            (jd_id, owner)
        )
    else:
        cursor.execute("DELETE FROM job_descriptions WHERE id = ?", (jd_id,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted

# --- Operațiuni Chestionare ---

def add_quiz(subject, questions, owner="sebastian"):
    conn = get_connection()
    cursor = conn.cursor()
    questions_json = json.dumps(questions)
    cursor.execute(
        "INSERT INTO quizzes (subject, questions_json, owner) VALUES (?, ?, ?)",
        (subject, questions_json, owner)
    )
    quiz_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return quiz_id

def get_all_quizzes(owner=None):
    conn = get_connection()
    cursor = conn.cursor()
    if owner:
        cursor.execute(
            "SELECT * FROM quizzes WHERE COALESCE(owner, 'sebastian') = ? ORDER BY created_at DESC",
            (owner,)
        )
    else:
        cursor.execute("SELECT * FROM quizzes ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return [
        {
            "id": row["id"],
            "subject": row["subject"],
            "questions": json.loads(row["questions_json"]),
            "owner": row["owner"] if "owner" in row.keys() and row["owner"] else "sebastian",
            "created_at": row["created_at"]
        }
        for row in rows
    ]

def add_quiz_history(quiz_id, score, total_questions, owner="sebastian"):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO quiz_history (quiz_id, score, total_questions, owner) VALUES (?, ?, ?, ?)",
        (quiz_id, score, total_questions, owner)
    )
    conn.commit()
    conn.close()

def get_quiz_history(owner=None):
    conn = get_connection()
    cursor = conn.cursor()
    if owner:
        cursor.execute("""
            SELECT qh.*, q.subject 
            FROM quiz_history qh 
            JOIN quizzes q ON qh.quiz_id = q.id 
            WHERE COALESCE(qh.owner, 'sebastian') = ?
            ORDER BY qh.completed_at DESC
        """, (owner,))
    else:
        cursor.execute("""
            SELECT qh.*, q.subject 
            FROM quiz_history qh 
            JOIN quizzes q ON qh.quiz_id = q.id 
            ORDER BY qh.completed_at DESC
        """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

# --- Operațiuni Link-uri Storage ---

def add_storage_link(name, url):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO storage_links (name, url) VALUES (?, ?)",
        (name, url)
    )
    link_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return link_id

def get_all_storage_links():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM storage_links ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def delete_storage_link(link_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM storage_links WHERE id = ?", (link_id,))
    conn.commit()
    conn.close()

def get_db_stats(owner=None):
    """Returnează rapid statisticile bazei de date fără a încărca embedding-urile în memorie."""
    conn = get_connection()
    cursor = conn.cursor()
    stats = {}
    for table in ["documents", "document_chunks", "storage_links"]:
        cursor.execute(f"SELECT COUNT(*) AS cnt FROM {table}")
        stats[table] = cursor.fetchone()["cnt"]
    for table in ["job_descriptions", "quizzes", "quiz_history"]:
        if owner:
            cursor.execute(
                f"SELECT COUNT(*) AS cnt FROM {table} WHERE COALESCE(owner, 'sebastian') = ?",
                (owner,)
            )
        else:
            cursor.execute(f"SELECT COUNT(*) AS cnt FROM {table}")
        stats[table] = cursor.fetchone()["cnt"]
    conn.close()
    return stats

# Inițializează baza de date la import
init_db()
