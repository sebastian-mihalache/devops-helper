import os
import json
import re
import urllib.request
import urllib.parse
from google import genai
from google.genai import types
from dotenv import load_dotenv
import db_manager
import vector_store

load_dotenv()

CONFIG_FILE = "user_config.json"

def load_user_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "provider": "Gemini",
        "gemini_api_key": os.getenv("GOOGLE_API_KEY", ""),
        "claude_api_key": "",
        "openai_api_key": "",
        "selected_model": "gemini-3.6-flash"
    }

def save_user_config(config):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=4)

def get_available_gemini_models() -> list:
    """Descoperă dinamic modelele de generare text disponibile în API-ul Gemini al utilizatorului."""
    default_models = [
        "gemini-3.6-flash",
        "gemini-3.5-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.1-pro-preview",
        "gemini-2.5-flash",
        "gemini-2.5-pro",
        "gemini-2.5-flash-lite"
    ]
    try:
        config = load_user_config()
        api_key = config.get("gemini_api_key") or os.getenv("GOOGLE_API_KEY")
        if not api_key:
            return default_models
        client = genai.Client(api_key=api_key)
        live_models = []
        for m in client.models.list():
            name = getattr(m, 'name', '')
            if name.startswith("models/"):
                name = name.replace("models/", "")
            if ("flash" in name or "pro" in name or "gemma" in name) and not name.startswith("antigravity"):
                if not any(x in name for x in ["tts", "image", "audio", "embedding", "veo", "imagen", "lyria", "robotics", "computer-use", "customtools"]):
                    if name not in live_models:
                        live_models.append(name)
        return live_models if live_models else default_models
    except Exception:
        return default_models

# Funcție centralizată de apel LLM
def generate_text_with_llm(prompt: str, system_instruction: str = None, response_mime_type: str = None) -> str:
    config = load_user_config()
    provider = config.get("provider", "Gemini")
    
    if provider == "Gemini":
        api_key = config.get("gemini_api_key") or os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("Cheia API Gemini nu este configurată în setări!")
        
        # Inițializăm clientul Gemini
        client = genai.Client(api_key=api_key)
        model = config.get("selected_model", "gemini-3.6-flash")

        
        # Pregătim configurarea
        gen_config = {}
        if response_mime_type:
            gen_config["response_mime_type"] = response_mime_type
        if system_instruction:
            gen_config["system_instruction"] = system_instruction
            
        fallback_candidates = [model, "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash", "gemini-3.5-flash"]
        unique_candidates = [m for idx, m in enumerate(fallback_candidates) if m and m not in fallback_candidates[:idx]]
        
        last_e = None
        for m in unique_candidates:
            try:
                res = client.models.generate_content(
                    model=m,
                    contents=prompt,
                    config=types.GenerateContentConfig(**gen_config) if gen_config else None
                )
                return res.text
            except Exception as e:
                last_e = e
                if any(code in str(e) for code in ["503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "high demand"]):
                    continue
                raise
        raise last_e

    elif provider == "Claude":
        api_key = config.get("claude_api_key")
        if not api_key:
            raise ValueError("Cheia API Claude nu este configurată în setări!")
            
        model = config.get("selected_model", "claude-3-5-sonnet-20241022")
        url = "https://api.anthropic.com/v1/messages"
        
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        
        body = {
            "model": model,
            "max_tokens": 4000,
            "messages": [{"role": "user", "content": prompt}]
        }
        if system_instruction:
            body["system"] = system_instruction
            
        req = urllib.request.Request(
            url, 
            data=json.dumps(body).encode("utf-8"), 
            headers=headers, 
            method="POST"
        )
        
        try:
            with urllib.request.urlopen(req) as response:
                res_data = json.loads(response.read().decode("utf-8"))
                return res_data["content"][0]["text"]
        except urllib.error.HTTPError as e:
            error_msg = e.read().decode("utf-8")
            raise Exception(f"Eroare Anthropic API: {error_msg}")

    elif provider == "OpenAI":
        api_key = config.get("openai_api_key")
        if not api_key:
            raise ValueError("Cheia API OpenAI nu este configurată în setări!")
            
        model = config.get("selected_model", "gpt-4o")
        url = "https://api.openai.com/v1/chat/completions"
        
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        messages = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})
        
        body = {
            "model": model,
            "messages": messages
        }
        if response_mime_type == "application/json":
            body["response_format"] = {"type": "json_object"}
            
        req = urllib.request.Request(
            url, 
            data=json.dumps(body).encode("utf-8"), 
            headers=headers, 
            method="POST"
        )
        
        try:
            with urllib.request.urlopen(req) as response:
                res_data = json.loads(response.read().decode("utf-8"))
                return res_data["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            error_msg = e.read().decode("utf-8")
            raise Exception(f"Eroare OpenAI API: {error_msg}")
            
    else:
        raise ValueError(f"Provider necunoscut: {provider}")

def ask_ai_with_rag(query: str, model_ignored: str = None) -> str:
    """Interoghează AI-ul oferind ca context fragmentele relevante găsite în cărți."""
    # Nota: Embeddings-urile folosesc în continuare Gemini, deoarece baza SQLite stochează vectori de gemini-embedding-2.
    similar_chunks = vector_store.search_similar_chunks(query, top_k=5)
    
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

    system_instruction = "Ești un expert DevOps și Cloud Architecture. Răspunde clar, structurat (folosește Markdown, liste și blocuri de cod unde este cazul)."

    if context:
        prompt = f"""Răspunde la întrebarea utilizatorului folosind informațiile din contextul furnizat mai jos extras din documentațiile și cărțile sale.
Dacă informația nu se află în context, folosește-ți cunoștințele generale pentru a completa răspunsul, dar menționează acest lucru.

CONTEXT FURNIZAT:
{context}

ÎNTREBARE UTILIZATOR:
{query}"""
    else:
        prompt = f"""Răspunde la întrebarea utilizatorului.
(Notă: Nu s-a găsit context specific în documentele încărcate în bibliotecă, deci răspunde pe baza cunoștințelor tale generale).

ÎNTREBARE UTILIZATOR:
{query}"""

    try:
        answer = generate_text_with_llm(prompt, system_instruction=system_instruction)
        if sources:
            answer += "\n\n---\n**📚 Surse identificate în biblioteca ta:** " + ", ".join([f"`{s}`" for s in sources])
        return answer
    except Exception as e:
        return f"A apărut o eroare la apelarea modelului: {e}"

def analyze_job_description(title: str, jd_text: str, model_ignored: str = None) -> dict:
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
        response_text = generate_text_with_llm(prompt, response_mime_type="application/json")
        
        # Curățare text răspuns
        text = response_text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()
        
        data = json.loads(text)
        
        # Salvăm în baza de date
        tech_stack_str = ", ".join(data.get("tech_stack", []))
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
        return {
            "tech_stack": ["Eroare analiza"],
            "extracted_requirements": [str(e)],
            "study_plan": f"Nu s-a putut genera planul de studiu din cauza unei erori: {e}",
            "interview_prep": []
        }

def generate_quiz(subject: str, num_questions: int = 5, model_ignored: str = None) -> list:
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
        response_text = generate_text_with_llm(prompt, response_mime_type="application/json")
        
        text = response_text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()
        
        questions = json.loads(text)
        db_manager.add_quiz(subject, questions)
        return questions
    except Exception as e:
        print(f"Eroare la generarea quiz-ului: {e}")
        return []

def generate_job_course_materials(jd_id: int, title: str, tech_stack: str, model_ignored: str = None) -> bool:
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
            res_text = generate_text_with_llm(doc_prompt)
            with open(os.path.join(dir_path, "documentatie.md"), "w", encoding="utf-8") as f:
                f.write(res_text)
            return True
        except Exception as e:
            print(f"Eroare generare documentație: {e}")
            return False

    def call_labs():
        try:
            res_text = generate_text_with_llm(lab_prompt)
            with open(os.path.join(dir_path, "laboratoare.md"), "w", encoding="utf-8") as f:
                f.write(res_text)
            return True
        except Exception as e:
            print(f"Eroare generare laboratoare: {e}")
            return False

    def call_quiz():
        try:
            res_text = generate_text_with_llm(quiz_prompt, response_mime_type="application/json")
            text = res_text.strip()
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
