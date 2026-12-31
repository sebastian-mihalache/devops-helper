import os
import json
import re
from typing import List, Optional, Union
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from dotenv import load_dotenv
import db_manager
import vector_store

load_dotenv()

# Client implicit pentru admin (din .env)
_default_api_key = os.getenv("GOOGLE_API_KEY")
client = genai.Client(api_key=_default_api_key) if _default_api_key else None

FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash",
    "gemini-3.5-flash",
    "gemini-flash-latest",
    "gemini-3.6-flash"
]

class InterviewQuestion(BaseModel):
    question: str = Field(description="Întrebarea de interviu tehnic")
    answer: str = Field(description="Răspunsul recomandat și explicația tehnică detaliată")

class JobAnalysis(BaseModel):
    tech_stack: List[str] = Field(default_factory=list, description="Lista tehnologiilor DevOps / Cloud menționate")
    extracted_requirements: List[str] = Field(default_factory=list, description="Responsabilități sau cerințe principale non-tehnice")
    study_plan: str = Field(..., description="Plan de studiu detaliat Markdown structurat pe săptămâni/subiecte")
    interview_prep: List[InterviewQuestion] = Field(default_factory=list, description="5 întrebări complexe de interviu tehnic cu răspunsuri")

class QuizQuestion(BaseModel):
    question: str = Field(description="Întrebarea propriu-zisă")
    options: List[str] = Field(description="Exact 4 opțiuni de răspuns")
    correct_index: int = Field(description="Indexul variantei corecte (0, 1, 2 sau 3)")
    explanation: str = Field(description="Explicație de ce acest răspuns este corect")

class QuizContainer(BaseModel):
    questions: List[QuizQuestion] = Field(description="Lista întrebărilor generate")

def get_gemini_client(api_key: str = None):
    """Returnează un client GenAI izolat pentru cheia primită (nu partajează cheia între sesiuni)."""
    if api_key and api_key.strip():
        return genai.Client(api_key=api_key.strip())
    if client is not None:
        return client
    env_key = os.getenv("GOOGLE_API_KEY")
    if env_key:
        return genai.Client(api_key=env_key)
    raise ValueError("Nu este configurată nicio cheie Google Gemini API. Introdu cheia ta în Sidebar.")

def generate_content_with_retry(model: str, contents, config=None, fallback_models: list = None, api_key: str = None):
    """
    Apelează client.models.generate_content cu retry și fallback automat pe modele stabile
    în caz de erori tranzitorii (503 UNAVAILABLE, 429 RESOURCE_EXHAUSTED, rate-limits).
    """
    active_client = get_gemini_client(api_key)
    if fallback_models is None:
        fallback_models = FALLBACK_MODELS
        
    candidates = [model] if model else []
    for fb in fallback_models:
        if fb not in candidates:
            candidates.append(fb)
            
    last_err = None
    for cand in candidates:
        try:
            return active_client.models.generate_content(
                model=cand,
                contents=contents,
                config=config
            )
        except Exception as e:
            err_str = str(e)
            last_err = e
            is_transient = any(code in err_str for code in ["503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "high demand", "Overloaded"])
            print(f"[Gemini API] Modelul '{cand}' a întâmpinat o problemă: {err_str[:120]}... {'(Reîncercăm cu modelul de rezervă...)' if is_transient else ''}")
            
            if is_transient:
                continue
            
            # Dacă schema nu este suportată pe modelul respectiv, încercăm cu fallback pe JSON pur
            if config and getattr(config, 'response_schema', None) is not None:
                try:
                    fallback_config = types.GenerateContentConfig(response_mime_type="application/json")
                    return active_client.models.generate_content(
                        model=cand,
                        contents=contents,
                        config=fallback_config
                    )
                except Exception as inner_e:
                    last_err = inner_e
                    continue
            continue
            
    raise last_err or RuntimeError("Toate apelurile către modelele Gemini au eșuat.")

def parse_json_safely(text: str):
    """Curăță și parsează JSON-ul returnat de LLM, gestionând blocuri de markdown și eventuale caractere ne-escapate."""
    if not text:
        raise ValueError("Răspunsul primit de la model este gol.")
        
    cleaned = text.strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:]
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    cleaned = cleaned.strip()
    
    try:
        return json.loads(cleaned)
    except Exception:
        # Încercăm extragerea primului bloc structurat { ... } sau [ ... ]
        first_brace = cleaned.find("{")
        last_brace = cleaned.rfind("}")
        first_bracket = cleaned.find("[")
        last_bracket = cleaned.rfind("]")
        
        candidates = []
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            candidates.append(cleaned[first_brace:last_brace + 1])
        if first_bracket != -1 and last_bracket != -1 and last_bracket > first_bracket:
            candidates.append(cleaned[first_bracket:last_bracket + 1])
            
        for cand in candidates:
            try:
                return json.loads(cand)
            except Exception:
                pass
        raise

def get_available_gemini_models(api_key: str = None) -> list:
    """Descoperă dinamic modelele de generare text disponibile în API-ul Gemini al utilizatorului."""
    default_models = [
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash",
        "gemini-3.5-flash",
        "gemini-3.6-flash"
    ]
    try:
        active_client = get_gemini_client(api_key)
        live_models = []
        for m in active_client.models.list():
            name = getattr(m, 'name', '')
            if name.startswith("models/"):
                name = name.replace("models/", "")
            if ("flash" in name or "pro" in name or "gemma" in name) and not name.startswith("antigravity"):
                if not any(x in name for x in ["tts", "image", "audio", "embedding", "veo", "imagen", "lyria", "robotics", "computer-use", "customtools", "live-preview", "transcribe"]):
                    if name not in ["gemini-2.5-flash-lite", "gemini-2.5-pro"]:
                        if name not in live_models:
                            live_models.append(name)
        # Sortăm astfel încât modelele stabile și rapide Flash să fie primele opțiuni
        preferred_priority = [
            "gemini-3.5-flash-lite",
            "gemini-3.1-flash-lite",
            "gemini-2.5-flash",
            "gemini-3.5-flash",
            "gemini-flash-latest",
            "gemini-3.6-flash"
        ]
        sorted_models = [m for m in preferred_priority if m in live_models]
        sorted_models += [m for m in live_models if m not in sorted_models]
        return sorted_models if sorted_models else default_models
    except Exception:
        return default_models

def ask_ai_with_rag(query: str, model: str = "gemini-2.5-flash", api_key: str = None) -> str:
    """Interoghează AI-ul oferind ca context fragmentele relevante găsite în cărți."""
    # 1. Căutăm fragmente similare pe disc/DB folosind cheia sesiunii curente
    similar_chunks = vector_store.search_similar_chunks(query, top_k=5, api_key=api_key)
    
    context = ""
    sources = []
    if similar_chunks:
        context_parts = []
        for i, chunk in enumerate(similar_chunks):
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
        response = generate_content_with_retry(
            model=model,
            contents=prompt,
            api_key=api_key,
        )
        answer = response.text
        if sources:
            answer += "\n\n---\n**📚 Surse identificate în biblioteca ta:** " + ", ".join([f"`{s}`" for s in sources])
        return answer
    except Exception as e:
        return f"A apărut o eroare la apelarea modelului Gemini: {e}"

def analyze_job_description(title: str, jd_text: str, model: str = "gemini-2.5-flash", api_key: str = None, owner: str = "sebastian") -> dict:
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
"""
    try:
        response = generate_content_with_retry(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=JobAnalysis
            ),
            api_key=api_key,
        )
        
        data = parse_json_safely(response.text)
        
        # Salvăm în baza de date
        tech_stack_str = ", ".join(data.get("tech_stack", []))
        study_plan_full = data.get("study_plan", "") + "\n\n## 💡 Întrebări Pregătire Interviu\n"
        for idx, q in enumerate(data.get("interview_prep", [])):
            if isinstance(q, dict):
                study_plan_full += f"\n**Q{idx+1}: {q.get('question', '')}**\n*Răspuns:* {q.get('answer', q.get('explanation', ''))}\n"
            else:
                study_plan_full += f"\n**Q{idx+1}: {q}**\n"
                
        db_manager.add_job_description(title, jd_text, tech_stack_str, study_plan_full, owner=owner)
        
        return data
    except Exception as e:
        print(f"Eroare la analiza JD: {e}")
        return {
            "tech_stack": ["Eroare analiza"],
            "extracted_requirements": [str(e)],
            "study_plan": f"Nu s-a putut genera planul de studiu din cauza unei erori: {e}",
            "interview_prep": []
        }

def generate_quiz(subject: str, num_questions: int = 5, model: str = "gemini-2.5-flash", api_key: str = None, owner: str = "sebastian") -> list:
    """Generează un set de întrebări grilă (quiz) pe baza unui subiect DevOps."""
    prompt = f"""Ești un evaluator tehnic DevOps. Generează un chestionar (quiz) cu {num_questions} întrebări grilă despre: "{subject}".
Fiecare întrebare trebuie să aibă exact 4 opțiuni de răspuns și o singură opțiune corectă."""
    try:
        response = generate_content_with_retry(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=QuizContainer
            ),
            api_key=api_key,
        )
        
        parsed = parse_json_safely(response.text)
        if isinstance(parsed, dict) and "questions" in parsed:
            questions = parsed["questions"]
        elif isinstance(parsed, list):
            questions = parsed
        else:
            questions = []
        
        # Salvăm chestionarul în baza de date
        db_manager.add_quiz(subject, questions, owner=owner)
        
        return questions
    except Exception as e:
        print(f"Eroare la generarea quiz-ului: {e}")
        return []

def generate_job_course_materials(jd_id: int, title: str, tech_stack: str, model: str = "gemini-2.5-flash", api_key: str = None, owner: str = "sebastian") -> bool:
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
Fiecare întrebare trebuie să aibă exact 4 opțiuni de răspuns și o singură opțiune corectă."""

    def call_doc():
        try:
            res = generate_content_with_retry(model=model, contents=doc_prompt, api_key=api_key)
            with open(os.path.join(dir_path, "documentatie.md"), "w", encoding="utf-8") as f:
                f.write(res.text)
            return True
        except Exception as e:
            print(f"Eroare generare documentație: {e}")
            return False

    def call_labs():
        try:
            res = generate_content_with_retry(model=model, contents=lab_prompt, api_key=api_key)
            with open(os.path.join(dir_path, "laboratoare.md"), "w", encoding="utf-8") as f:
                f.write(res.text)
            return True
        except Exception as e:
            print(f"Eroare generare laboratoare: {e}")
            return False

    def call_quiz():
        try:
            res = generate_content_with_retry(
                model=model,
                contents=quiz_prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=QuizContainer
                ),
                api_key=api_key,
            )
            parsed = parse_json_safely(res.text)
            if isinstance(parsed, dict) and "questions" in parsed:
                questions = parsed["questions"]
            elif isinstance(parsed, list):
                questions = parsed
            else:
                questions = []

            with open(os.path.join(dir_path, "quiz.json"), "w", encoding="utf-8") as f:
                json.dump(questions, f, indent=2, ensure_ascii=False)
                
            # Înregistrăm și în DB
            db_manager.add_quiz(f"Job: {title}", questions, owner=owner)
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
