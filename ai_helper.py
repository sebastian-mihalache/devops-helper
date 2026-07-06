import os
import json
import re
from google import genai
from google.genai import types
from dotenv import load_dotenv
import db_manager
import vector_store

load_dotenv()

# Configuram clientul GenAI
client = genai.Client(
    api_key=os.getenv("GOOGLE_API_KEY")
)

def get_gemini_client():
    return client

def ask_ai_with_rag(query: str, model: str = "gemini-2.5-flash") -> str:
    """Interoghează AI-ul oferind ca context fragmentele relevante găsite în cărți."""
    # 1. Căutăm fragmente similare pe disc/DB
    similar_chunks = vector_store.search_similar_chunks(query, top_k=5)
    
    context = ""
    sources = []
    if similar_chunks:
        context_parts = []
        for i, chunk in enumerate(similar_chunks):
            # Luăm numele documentului pentru a-l afișa ca sursă
            doc_id = chunk["document_id"]
            conn = db_manager.get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT filename FROM documents WHERE id = ?", (doc_id,))
            row = cursor.fetchone()
            filename = row["filename"] if row else "Necunoscut"
            conn.close()
            
            context_parts.append(f"--- Fragment din [{filename}] (Similitudine: {chunk['score']:.2f}) ---\n{chunk['text']}")
            if filename not in sources:
                sources.append(filename)
        context = "\n\n".join(context_parts)

    # 2. Construim promptul
    if context:
        prompt = f"""Ești un expert DevOps și Cloud Architecture. Răspunde la întrebarea utilizatorului folosind informațiile din contextul furnizat mai jos extras din documentațiile și cărțile sale.
Dacă informația nu se află în context, folosește-ți cunoștințele generale pentru a completa răspunsul, dar menționează acest lucru.

CONTEXT FURNIZAT:
{context}

ÎNTREBARE UTILIZATOR:
{query}

Răspunde clar, structurat (folosește Markdown, liste și blocuri de cod unde este cazul)."""
    else:
        prompt = f"""Ești un expert DevOps și Cloud Architecture. Răspunde la întrebarea utilizatorului.
(Notă: Nu s-a găsit context specific în documentele încărcate în bibliotecă, deci răspunde pe baza cunoștințelor tale generale).

ÎNTREBARE UTILIZATOR:
{query}

Răspunde clar, structurat (folosește Markdown, liste și blocuri de cod unde este cazul)."""

    try:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
        )
        answer = response.text
        if sources:
            answer += "\n\n---\n**📚 Surse identificate în biblioteca ta:** " + ", ".join([f"`{s}`" for s in sources])
        return answer
    except Exception as e:
        return f"A apărut o eroare la apelarea modelului Gemini: {e}"

def analyze_job_description(title: str, jd_text: str, model: str = "gemini-2.5-flash") -> dict:
    """Analizează o fișă de post (JD) și returnează tehnologiile și planul de studiu."""
    prompt = f"""Ești un expert de top în Recrutare Tehnică și DevOps/Cloud Architecture. 
Analizează următoarea fișă de post (Job Description) intitulată: "{title}".

FIȘA DE POST:
{jd_text}

Te rog să generezi un răspuns în format JSON valid care să conțină exact următoarele chei:
1. "tech_stack": O listă (array) de string-uri cu principalele tehnologii menționate (ex: ["Kubernetes", "AWS", "Terraform", "Python"]).
2. "extracted_requirements": O listă scurtă cu principalele responsabilități sau cerințe non-tehnice.
3. "study_plan": Un plan de studiu detaliat în format Markdown care să îl pregătească pe utilizator pentru acest post (pe săptămâni sau pe subiecte, conținând concepte cheie de învățat).
4. "interview_prep": O listă de 5 întrebări de interviu tehnic complexe (cu răspunsurile lor sugerate incluse) specifice acestui tech stack și nivel al jobului.

Formatul răspunsului trebuie să fie strict JSON. Nu include text înainte sau după JSON-ul propriu-zis.
"""
    try:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json"
            )
        )
        
        # Curățare text răspuns (uneori modelul pune cod în blockuri ```json)
        text = response.text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()
        
        data = json.loads(text)
        
        # Salvăm în baza de date
        tech_stack_str = ", ".join(data.get("tech_stack", []))
        # Salvăm planul de studiu + pregătirea interviului ca un bloc markdown
        study_plan_full = data.get("study_plan", "") + "\n\n## 💡 Întrebări Pregătire Interviu\n"
        for idx, q in enumerate(data.get("interview_prep", [])):
            if isinstance(q, dict):
                study_plan_full += f"\n**Q{idx+1}: {q.get('question', '')}**\n*Răspuns:* {q.get('answer', q.get('explanation', ''))}\n"
            else:
                study_plan_full += f"\n**Q{idx+1}: {q}**\n"
                
        db_manager.add_job_description(title, jd_text, tech_stack_str, study_plan_full)
        
        return data
    except Exception as e:
        print(f"Eroare la analiza JD: {e}")
        # Răspuns de fallback
        return {
            "tech_stack": ["Eroare analiza"],
            "extracted_requirements": [str(e)],
            "study_plan": "Nu s-a putut genera planul de studiu din cauza unei erori.",
            "interview_prep": []
        }

def generate_quiz(subject: str, num_questions: int = 5, model: str = "gemini-2.5-flash") -> list:
    """Generează un set de întrebări grilă (quiz) pe baza unui subiect DevOps."""
    prompt = f"""Ești un evaluator tehnic DevOps. Generează un chestionar (quiz) cu {num_questions} întrebări grilă despre: "{subject}".
Fiecare întrebare trebuie să aibă exact 4 opțiuni de răspuns și o singură opțiune corectă.

Răspunde strict în format JSON valid. Formatul trebuie să fie o listă de obiecte (array of objects) unde fiecare obiect reprezintă o întrebare și are fix structura asta:
[
  {{
    "question": "Întrebarea propriu-zisă...",
    "options": ["Varianta A", "Varianta B", "Varianta C", "Varianta D"],
    "correct_index": 0, // Indexul variantei corecte (0, 1, 2 sau 3)
    "explanation": "Explicație de ce este corect acest răspuns și de ce celelalte sunt greșite."
  }}
]

Nu pune cod Markdown în jurul JSON-ului, doar textul JSON curat.
"""
    try:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json"
            )
        )
        
        text = response.text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()
        
        questions = json.loads(text)
        
        # Salvăm chestionarul în baza de date
        db_manager.add_quiz(subject, questions)
        
        return questions
    except Exception as e:
        print(f"Eroare la generarea quiz-ului: {e}")
        return []

def generate_job_course_materials(jd_id: int, title: str, tech_stack: str, model: str = "gemini-2.5-flash") -> bool:
    """Generează note de studiu, laboratoare practice și chestionar dedicate pentru o fișă de post în paralel."""
    import concurrent.futures
    
    dir_path = f"invatare/job_{jd_id}"
    if not os.path.exists(dir_path):
        os.makedirs(dir_path)
        
    # 1. Definire Prompts
    doc_prompt = f"""Ești un inginer DevOps senior. Generează o documentație de studiu extrem de detaliată și bine structurată (curs/cheat sheets) axată pe tehnologiile: {tech_stack}.
Această documentație îl va pregăti pe un candidat pentru postul: "{title}".
Include concepte fundamentale, bune practici în cloud, arhitecturi recomandate și explicații teoretice.
Răspunde în format Markdown cu titluri clare, tabele și exemple."""
    
    lab_prompt = f"""Ești un inginer Cloud & Platform Engineer. Generează 3 laboratoare practice hands-on detaliate bazate pe tehnologiile: {tech_stack}.
Fiecare laborator trebuie să aibă:
1. Obiectivul laboratorului
2. Prerechizite
3. Ghid pas-cu-pas cu comenzi de rulat în terminal (Linux, kubectl, terraform etc.) și fișiere de configurare (YAML, tf) complete.
4. Cum se verifică succesul laboratorului.
Subiectele laboratoarelor trebuie să fie foarte relevante pentru jobul: "{title}".
Răspunde în format Markdown."""

    quiz_prompt = f"""Ești un evaluator tehnic DevOps. Generează un chestionar (quiz) cu 5 întrebări grilă bazate pe tehnologiile: {tech_stack} și specifice pentru cerințele postului: "{title}".
Fiecare întrebare trebuie să aibă exact 4 opțiuni de răspuns și o singură opțiune corectă.

Răspunde strict în format JSON valid. Formatul trebuie să fie o listă de obiecte (array of objects) unde fiecare obiect reprezintă o întrebare și are fix structura asta:
[
  {{
    "question": "Întrebarea...",
    "options": ["Opțiunea A", "Opțiunea B", "Opțiunea C", "Opțiunea D"],
    "correct_index": 0,
    "explanation": "Explicație de ce este corect acest răspuns și de ce celelalte sunt greșite."
  }}
]
"""

    def call_doc():
        try:
            res = client.models.generate_content(model=model, contents=doc_prompt)
            with open(os.path.join(dir_path, "documentatie.md"), "w", encoding="utf-8") as f:
                f.write(res.text)
            return True
        except Exception as e:
            print(f"Eroare generare documentație: {e}")
            return False

    def call_labs():
        try:
            res = client.models.generate_content(model=model, contents=lab_prompt)
            with open(os.path.join(dir_path, "laboratoare.md"), "w", encoding="utf-8") as f:
                f.write(res.text)
            return True
        except Exception as e:
            print(f"Eroare generare laboratoare: {e}")
            return False

    def call_quiz():
        try:
            res = client.models.generate_content(
                model=model,
                contents=quiz_prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json"
                )
            )
            text = res.text.strip()
            if text.startswith("```json"):
                text = text[7:]
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()
            
            questions = json.loads(text)
            with open(os.path.join(dir_path, "quiz.json"), "w", encoding="utf-8") as f:
                json.dump(questions, f, indent=2)
                
            # Înregistrăm și în DB
            db_manager.add_quiz(f"Job: {title}", questions)
            return True
        except Exception as e:
            print(f"Eroare generare quiz: {e}")
            return False

    # Executare task-uri în paralel
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            executor.submit(call_doc): "documentatie",
            executor.submit(call_labs): "laboratoare",
            executor.submit(call_quiz): "quiz"
        }
        
        results = {}
        for future in concurrent.futures.as_completed(futures):
            task_name = futures[future]
            try:
                results[task_name] = future.result()
            except Exception as exc:
                print(f"Task-ul {task_name} a generat o excepție: {exc}")
                results[task_name] = False

    return results.get("documentatie", False) and results.get("laboratoare", False)

