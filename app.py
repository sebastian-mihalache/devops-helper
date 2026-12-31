import os
import base64
import streamlit as st
import db_manager
import vector_store
import ai_helper
import pdf_generator
from generator import genereaza_handbook

APP_VERSION = "v1.4.0"
ADMIN_USER = os.getenv("ADMIN_USER", "sebastian").strip().lower()


def _get_authenticated_user() -> str:
    """Detectează userul autentificat din header-ul Caddy Basic Auth (sau ADMIN_USER pe LAN local)."""
    try:
        headers = st.context.headers
        if headers:
            lower_headers = {k.lower(): v for k, v in headers.items()}
            remote_user = lower_headers.get("x-remote-user") or lower_headers.get("x-forwarded-user")
            if remote_user and remote_user.strip():
                return remote_user.strip().lower()
            auth = lower_headers.get("authorization", "")
            if auth.lower().startswith("basic "):
                decoded = base64.b64decode(auth.split(" ", 1)[1].strip()).decode("utf-8", errors="ignore")
                if ":" in decoded:
                    user = decoded.split(":", 1)[0].strip().lower()
                    if user:
                        return user
    except Exception:
        pass
    return ADMIN_USER


@st.cache_data(show_spinner=False)
def _build_readme_pdf_cached(readme_text: str, mtime: float) -> bytes:
    return pdf_generator.generate_course_pdf(f"Cloud & DevOps Career Hub {APP_VERSION} - Documentație", readme_text)


@st.cache_data(ttl=600, show_spinner=False)
def _cached_gemini_models(api_key_hash: str, api_key: str) -> list:
    return ai_helper.get_available_gemini_models(api_key=api_key)


# --- Configurare Pagină ---
st.set_page_config(
    page_title="Cloud & DevOps Career Hub", 
    page_icon="🚀", 
    layout="wide"
)

# --- Stiluri CSS Premium (Aesthetic & Glassmorphism) ---
st.markdown("""
<style>
    /* Ajustări fine pentru lizibilitate */
    .stMarkdown, p, li {
        font-size: 1.02rem;
    }
    
    /* Titluri cu gradient */
    .main-title {
        font-size: 3rem !important;
        font-weight: 800;
        background: linear-gradient(90deg, #3b82f6, #8b5cf6, #ec4899);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.5rem;
    }
    
    .subtitle {
        font-size: 1.1rem;
        color: #94a3b8;
        margin-bottom: 2rem;
    }
    
    /* Carduri stilate */
    .feature-card {
        background: rgba(30, 41, 59, 0.45);
        backdrop-filter: blur(12px);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 12px;
        padding: 1.5rem;
        margin-bottom: 1rem;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
    }
    
    /* Taguri pentru Tech Stack */
    .tech-tag {
        display: inline-block;
        background: rgba(59, 130, 246, 0.2);
        color: #60a5fa;
        border: 1px solid rgba(59, 130, 246, 0.3);
        border-radius: 20px;
        padding: 0.25rem 0.75rem;
        font-size: 0.85rem;
        font-weight: 600;
        margin-right: 0.5rem;
        margin-bottom: 0.5rem;
    }
    
    /* Personalizare butoane Streamlit */
    .stButton>button {
        background: linear-gradient(90deg, #3b82f6, #6366f1) !important;
        color: white !important;
        border: none !important;
        border-radius: 8px !important;
        padding: 0.5rem 1.5rem !important;
        font-weight: 600 !important;
        transition: all 0.2s ease;
    }
    .stButton>button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(99, 102, 241, 0.4);
    }
</style>
""", unsafe_allow_html=True)

# --- Sincronizare automată dezactivată la startup pentru a preveni blocarea ---
# Sincronizarea folderului 'documente' se face manual din Sidebar.

# --- Identificare User (Caddy Basic Auth / LAN Local) ---
current_user = _get_authenticated_user()
is_admin = (current_user == ADMIN_USER)

# --- Sidebar ---
st.sidebar.markdown("## ⚙️ Configurări")

role_label = "Admin" if is_admin else "Invitat"
st.sidebar.caption(f"👤 Autentificat ca: **`{current_user}`** ({role_label})")

# --- Cheie Google Gemini API per sesiune ---
with st.sidebar.expander("🔑 Cheie Google Gemini API", expanded=(not is_admin and not st.session_state.get("user_gemini_api_key"))):
    if is_admin:
        user_key_input = st.text_input(
            "Cheie Gemini personală (opțional):",
            value=st.session_state.get("user_gemini_api_key", ""),
            type="password",
            key="sidebar_api_key_input",
            help="Dacă lași gol, se folosește cheia serverului din .env. Dacă introduci o cheie, se aplică doar sesiunii tale."
        )
        st.session_state["user_gemini_api_key"] = user_key_input.strip()
        if st.session_state["user_gemini_api_key"]:
            st.success("✅ Folosești cheia ta de sesiune.")
        elif os.getenv("GOOGLE_API_KEY"):
            st.info("🔐 Folosești cheia implicită din `.env`.")
        else:
            st.warning("⚠️ Nu există cheie în `.env` — introdu o cheie mai sus.")
    else:
        st.markdown(
            "Biblioteca de documente este **comună**, dar fiecare utilizator își folosește **propria cheie Google Gemini API** "
            "(gratuită din [Google AI Studio](https://aistudio.google.com/apikey))."
        )
        user_key_input = st.text_input(
            "Introdu cheia ta Gemini API:",
            value=st.session_state.get("user_gemini_api_key", ""),
            type="password",
            placeholder="AIza...",
            key="sidebar_api_key_input",
            help="Cheia rămâne exclusiv în memoria sesiunii tale din browser și nu se salvează pe server."
        )
        st.session_state["user_gemini_api_key"] = user_key_input.strip()
        if st.session_state["user_gemini_api_key"]:
            st.success("✅ Cheia ta este activă (doar pentru sesiunea ta).")
        else:
            st.warning("⚠️ Introdu cheia ta Gemini API ca să poți folosi Chat RAG, Analiza JD, Manualele și Quiz-urile.")

# Rezolvare cheie activă: invitații NU primesc niciodată cheia serverului din .env
if is_admin:
    active_api_key = st.session_state.get("user_gemini_api_key", "").strip() or os.getenv("GOOGLE_API_KEY", "").strip()
else:
    active_api_key = st.session_state.get("user_gemini_api_key", "").strip()


def has_active_api_key() -> bool:
    if active_api_key:
        return True
    st.warning(
        "🔑 Pentru a folosi funcțiile AI, introdu **cheia ta Google Gemini API** în Sidebar (meniul din stânga → **🔑 Cheie Google Gemini API**). "
        "Poți genera una gratuit în 30 de secunde din [Google AI Studio](https://aistudio.google.com/apikey)."
    )
    return False


# Selectare Model Dinamică
if active_api_key:
    import hashlib
    key_hash = hashlib.sha256(active_api_key.encode("utf-8")).hexdigest()[:12]
    available_models = _cached_gemini_models(key_hash, active_api_key)
else:
    available_models = [
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash",
        "gemini-3.5-flash",
        "gemini-3.6-flash"
    ]
default_idx = 0

selected_model = st.sidebar.selectbox(
    "Alege modelul Gemini:",
    options=available_models,
    index=default_idx,
    help="Modelele sunt ordonate automat după disponibilitate și latență. În caz de supraîncărcare (503), aplicația folosește automat fallback pe modele active."
)

# Sincronizare manuală fișiere în fundal (doar Admin)
import threading

if is_admin:
    if st.sidebar.button("🔄 Scanează folderul local"):
        if not active_api_key:
            st.sidebar.warning("Configurează o cheie Gemini API înainte de indexare.")
        elif not vector_store.is_indexing:
            thread = threading.Thread(target=vector_store.sync_local_directory, args=("documente", active_api_key))
            thread.daemon = True
            thread.start()
            st.sidebar.success("🚀 Scanarea a început în fundal! Pagina rămâne utilizabilă.")
            st.rerun()
        else:
            st.sidebar.warning("Scanarea este deja în curs!")

    # Afișare status progres
    if vector_store.is_indexing:
        st.sidebar.info(f"⏳ {vector_store.indexing_progress}")
        if st.sidebar.button("🔄 Actualizează Stadiu"):
            st.rerun()
    elif vector_store.indexing_progress:
        st.sidebar.success(f"💡 Status: {vector_store.indexing_progress}")

# Listare documente indexate în Sidebar (comună pentru toți)
st.sidebar.markdown("---")
with st.sidebar.expander("📚 Biblioteca comună indexată", expanded=False):
    docs = db_manager.get_all_documents()
    if docs:
        st.caption(f"{len(docs)} documente disponibile pentru Chat RAG:")
        for doc in docs:
            st.write(f"📄 {doc['filename']}")
    else:
        st.write("Niciun document indexat încă.")

# Subsol Sidebar (Metadata)
st.sidebar.markdown("---")
st.sidebar.markdown(
    f"<div style='text-align: center; color: #64748b; font-size: 0.8rem;'>"
    f"<b>Version:</b> {APP_VERSION}<br>"
    f"Created by Sebastian MM @msecur"
    f"</div>",
    unsafe_allow_html=True
)

# --- Interfața Principală ---
st.markdown("<h1 class='main-title'>🚀 Cloud & DevOps Career Hub</h1>", unsafe_allow_html=True)
st.markdown("<p class='subtitle'>Pregătește-te pentru interviuri, generează laboratoare practice și interoghează documentația tehnică cu ajutorul AI.</p>", unsafe_allow_html=True)

# Definire Tabs
tab_chat, tab_jd, tab_projects, tab_library, tab_labs, tab_quizzes, tab_docs = st.tabs([
    "💬 AI Copilot (Chat RAG)", 
    "📋 Analizator Job Descriptions", 
    "📁 Proiecte de Pregătire",
    "📚 Bibliotecă Documente", 
    "🧪 Laboratoare & Manuale",
    "✍️ Chestionare & Teste",
    "📖 Ghid & Documentație"
])

# ==========================================
# 1. TAB: AI COPILOT (CHAT RAG)
# ==========================================
with tab_chat:
    st.header("💬 Asistentul tău DevOps")
    st.write("Pune întrebări despre Kubernetes, Cloud, Linux sau Terraform. AI-ul va căuta automat fragmente relevante în cărțile și documentele tale din Bibliotecă pentru a-ți răspunde.")
    
    # Istoric conversație în session_state
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
        
    # Afișare mesaje anterioare
    for message in st.session_state.chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            
    # Input chat
    if prompt := st.chat_input("Exemplu: Cum configurez un cluster K8s multi-master pe AWS?"):
        if has_active_api_key():
            # Mesaj utilizator
            with st.chat_message("user"):
                st.markdown(prompt)
            st.session_state.chat_history.append({"role": "user", "content": prompt})
            
            # Răspuns AI
            with st.chat_message("assistant"):
                with st.spinner("AI-ul caută în bibliotecă și formulează răspunsul..."):
                    raspuns = ai_helper.ask_ai_with_rag(prompt, selected_model, api_key=active_api_key)
                    st.markdown(raspuns)
            st.session_state.chat_history.append({"role": "assistant", "content": raspuns})

# ==========================================
# 2. TAB: ANALIZATOR JOB DESCRIPTIONS
# ==========================================
with tab_jd:
    st.header("📋 Analiză Fișă de Post & Pregătire")
    
    st.write("Copiază textul unei fișe de post (JD) sau **încarcă direct un fișier** (PDF, TXT, MD) de pe calculatorul tău. AI-ul va analiza cerințele și îți va crea un plan de învățare.")
    
    uploaded_jd = st.file_uploader("Încarcă fișierul cu Job Description (PDF, TXT, MD):", type=["pdf", "txt", "md"], key="jd_file_uploader")
    
    extracted_title = ""
    extracted_text = ""
    
    if uploaded_jd is not None:
        file_ext = os.path.splitext(uploaded_jd.name)[1].lower()
        extracted_title = os.path.splitext(uploaded_jd.name)[0].replace("_", " ").replace("-", " ")
        
        if file_ext == ".pdf":
            try:
                from pypdf import PdfReader
                reader = PdfReader(uploaded_jd)
                pages_text = []
                for page in reader.pages:
                    p_text = page.extract_text()
                    if p_text:
                        pages_text.append(p_text)
                extracted_text = "\n".join(pages_text)
            except Exception as e:
                st.error(f"Eroare la citirea fișierului PDF: {e}")
        else:
            try:
                extracted_text = uploaded_jd.read().decode("utf-8")
            except Exception as e:
                st.error(f"Eroare la citirea fișierului text: {e}")
                
    jd_title = st.text_input("Titlul Postului (ex: DevOps Engineer Mid/Senior @ Companie):", value=extracted_title)
    jd_content = st.text_area("Conținutul fișei de post (Job Description):", value=extracted_text, height=200)
    
    autogen_materials = st.checkbox(
        "Generează automat toate materialele proiectului (Note de curs, Laboratoare practice, Test)",
        value=True,
        help="Dacă este bifat, asistentul va genera automat întregul curs de studii imediat după analiza inițială (durează ~45 secunde în total)."
    )
    
    if st.button("Analizează Job Description"):
        if not has_active_api_key():
            pass
        elif jd_title and jd_content:
            with st.spinner("Gemini analizează fișa de post și generează planul..."):
                rezultat = ai_helper.analyze_job_description(jd_title, jd_content, selected_model, api_key=active_api_key, owner=current_user)
                
            if rezultat and "tech_stack" in rezultat and rezultat["tech_stack"] != ["Eroare analiza"]:
                st.success("✅ Analiză inițială finalizată!")
                
                # Găsim ID-ul jobului din DB pentru a genera materialele specifice
                jds_list = db_manager.get_all_job_descriptions(owner=current_user)
                if jds_list:
                    latest_jd = jds_list[0]
                    new_jd_id = latest_jd["id"]
                    tech_stack_str = latest_jd["tech_stack"]
                    
                    if autogen_materials:
                        with st.spinner("AI-ul generează Notele de curs, Laboratoarele practice și Testul grilă... (durează ~30-45 secunde)"):
                            success = ai_helper.generate_job_course_materials(new_jd_id, jd_title, tech_stack_str, selected_model, api_key=active_api_key, owner=current_user)
                            if success:
                                st.success("🎉 Proiect creat! Toate materialele de curs, laboratoarele și chestionarul au fost salvate.")
                            else:
                                st.warning("⚠️ Analiza a fost salvată, dar generarea materialelor detaliate a eșuat. Le poți genera manual ulterior.")
                    else:
                        st.info("💡 Proiect creat! Planul de studiu este salvat. Poți genera materialele detaliate ulterior din tab-ul de Proiecte.")
                st.rerun()
            else:
                err_detail = ""
                if rezultat and "extracted_requirements" in rezultat and rezultat["extracted_requirements"]:
                    err_detail = f": {rezultat['extracted_requirements'][0]}"
                st.error(f"❌ A apărut o eroare la analiza fișei de post{err_detail}")
        else:
            st.warning("Te rog introdu atât titlul, cât și conținutul fișei de post!")
            
    # Istoric JD-uri analizate anterior (filtrat per utilizator)
    st.markdown("---")
    st.subheader("📋 Istoric Job-uri Analizate")
    jds = db_manager.get_all_job_descriptions(owner=current_user)
    if jds:
        st.info("💡 Toate materialele generate pentru joburile de mai jos sunt salvate și pot fi studiate interactiv în tab-ul **📁 Proiecte de Pregătire**.")
        for jd in jds:
            with st.expander(f"📁 {jd['title']} (salvat la {jd['created_at'][:10]})"):
                st.write(f"**Tech Stack:** {jd['tech_stack']}")
                
                job_dir = f"invatare/job_{jd['id']}"
                has_doc = os.path.exists(os.path.join(job_dir, "documentatie.md"))
                has_labs = os.path.exists(os.path.join(job_dir, "laboratoare.md"))
                has_quiz = os.path.exists(os.path.join(job_dir, "quiz.json"))
                
                status_parts = []
                if has_doc: status_parts.append("📖 Note de Curs")
                if has_labs: status_parts.append("🧪 Laboratoare Practice")
                if has_quiz: status_parts.append("✍️ Test")
                
                if status_parts:
                    st.write(f"**Materiale generate:** {', '.join(status_parts)}")
                else:
                    st.write("**Materiale generate:** Niciunul")
                    
                if st.button("Șterge Proiect", key=f"del_jd_{jd['id']}"):
                    if db_manager.delete_job_description(jd['id'], owner=current_user):
                        import shutil
                        if os.path.exists(job_dir):
                            shutil.rmtree(job_dir)
                    st.rerun()
    else:
        st.write("Încă nu ai analizat nicio fișă de post.")

# ==========================================
# 3. TAB: PROIECTE DE PREGĂTIRE
# ==========================================
with tab_projects:
    st.header("📁 Proiectele Tale de Pregătire")
    st.write("Aici găsești toate joburile analizate organizate ca proiecte complete de studiu. Fiecare proiect include planul de studiu, manuale/note de curs, laboratoare practice și chestionare interactive.")
    
    jds = db_manager.get_all_job_descriptions(owner=current_user)
    if not jds:
        st.info("Momentan nu ai niciun proiect salvat. Mergi la tab-ul **📋 Analizator Job Descriptions** pentru a analiza un Job Description și a genera un proiect.")
    else:
        # Importuri necesare locale
        import json
        
        # Selectbox pentru alegerea proiectului
        project_options = {f"📁 {jd['title']} (Creat la {jd['created_at'][:16]})": jd for jd in jds}
        selected_proj_name = st.selectbox("Selectează proiectul pe care dorești să îl studiezi:", list(project_options.keys()))
        selected_jd = project_options[selected_proj_name]
        
        jd_id = selected_jd["id"]
        title = selected_jd["title"]
        tech_stack = selected_jd["tech_stack"]
        study_plan = selected_jd["study_plan"]
        
        # Detalii Proiect Elegante
        st.markdown(f"""
        <div class='feature-card'>
            <h2 style='margin-top: 0; color: #60a5fa;'>{title}</h2>
            <p style='margin-bottom: 0.5rem;'><b>Tehnologii cheie:</b></p>
            <div>
                {''.join([f"<span class='tech-tag'>{tech.strip()}</span>" for tech in tech_stack.split(',') if tech.strip()])}
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        # Verificăm dacă materialele de curs există deja pe disc
        job_dir = f"invatare/job_{jd_id}"
        has_doc = os.path.exists(os.path.join(job_dir, "documentatie.md"))
        has_labs = os.path.exists(os.path.join(job_dir, "laboratoare.md"))
        has_quiz = os.path.exists(os.path.join(job_dir, "quiz.json"))
        
        if not (has_doc and has_labs and has_quiz):
            st.warning("⚠️ Acestui proiect îi lipsesc unele materiale detaliate (Note de curs, laboratoare sau teste).")
            if st.button("🎓 Generează Materiale Complete Acum", key=f"gen_proj_materials_{jd_id}"):
                if has_active_api_key():
                    with st.spinner("AI-ul generează cursul detaliat, laboratoarele practice și testul grilă... (durează ~30-45 secunde)"):
                        if ai_helper.generate_job_course_materials(jd_id, title, tech_stack, selected_model, api_key=active_api_key, owner=current_user):
                            st.success("✅ Toate materialele au fost generate cu succes!")
                            st.rerun()
                        else:
                            st.error("A apărut o eroare la generarea materialelor.")
            st.markdown("---")
            
        # Opțiune descărcare pachet complet PDF Ebook
        if has_doc or has_labs:
            try:
                doc_text = ""
                labs_text = ""
                if has_doc:
                    with open(os.path.join(job_dir, "documentatie.md"), "r", encoding="utf-8") as f:
                        doc_text = f.read()
                if has_labs:
                    with open(os.path.join(job_dir, "laboratoare.md"), "r", encoding="utf-8") as f:
                        labs_text = f.read()
                
                combined_pdf = pdf_generator.generate_combined_course_pdf(
                    project_title=title,
                    study_plan=study_plan,
                    doc_content=doc_text,
                    labs_content=labs_text
                )
                st.download_button(
                    label="📚 Descarcă Pachet Complet Curs (PDF Ebook)",
                    data=combined_pdf,
                    file_name=f"curs_complet_{title.replace(' ', '_')}.pdf",
                    mime="application/pdf",
                    key=f"dl_combined_pdf_{jd_id}"
                )
            except Exception as e:
                st.warning(f"Generare PDF Ebook indisponibilă: {e}")

        # Creăm sub-taburi pentru proiectul selectat
        p_tab_plan, p_tab_doc, p_tab_labs, p_tab_quiz = st.tabs([
            "📋 Plan de Studiu", 
            "📖 Note de Curs (Manual)", 
            "🧪 Laboratoare Practice", 
            "✍️ Test Proiect"
        ])
        
        with p_tab_plan:
            st.markdown("### 📋 Planul de Studiu & Întrebări Pregătitoare")
            st.markdown(study_plan)
            try:
                plan_pdf = pdf_generator.generate_course_pdf(f"Plan de Studiu - {title}", study_plan)
                st.download_button(
                    label="📄 Descarcă Plan de Studiu (PDF)",
                    data=plan_pdf,
                    file_name=f"plan_studiu_{title.replace(' ', '_')}.pdf",
                    mime="application/pdf",
                    key=f"dl_plan_pdf_{jd_id}"
                )
            except Exception as e:
                st.error(f"Eroare la generare PDF plan de studiu: {e}")
            
        with p_tab_doc:
            st.markdown("### 📖 Note de Curs & Cheat Sheets")
            if has_doc:
                try:
                    with open(os.path.join(job_dir, "documentatie.md"), "r", encoding="utf-8") as f:
                        doc_content = f.read()
                    st.markdown(doc_content)
                    
                    col_d1, col_d2 = st.columns(2)
                    with col_d1:
                        st.download_button(
                            label="⬇️ Descarcă Note de Curs (Markdown)",
                            data=doc_content,
                            file_name=f"documentatie_{title.replace(' ', '_')}.md",
                            mime="text/markdown",
                            key=f"dl_doc_{jd_id}"
                        )
                    with col_d2:
                        pdf_data = pdf_generator.generate_course_pdf(f"Note de Curs - {title}", doc_content)
                        st.download_button(
                            label="📄 Descarcă Note de Curs (PDF)",
                            data=pdf_data,
                            file_name=f"documentatie_{title.replace(' ', '_')}.pdf",
                            mime="application/pdf",
                            key=f"dl_doc_pdf_{jd_id}"
                        )
                except Exception as e:
                    st.error(f"Eroare la citirea documentației de pe disc: {e}")
            else:
                st.info("Notele de curs nu au fost generate încă pentru acest proiect.")
                
        with p_tab_labs:
            st.markdown("### 🧪 Laboratoare Practice Hands-on")
            if has_labs:
                try:
                    with open(os.path.join(job_dir, "laboratoare.md"), "r", encoding="utf-8") as f:
                        labs_content = f.read()
                    st.markdown(labs_content)
                    
                    col_l1, col_l2 = st.columns(2)
                    with col_l1:
                        st.download_button(
                            label="⬇️ Descarcă Laboratoare Practice (Markdown)",
                            data=labs_content,
                            file_name=f"laboratoare_{title.replace(' ', '_')}.md",
                            mime="text/markdown",
                            key=f"dl_labs_{jd_id}"
                        )
                    with col_l2:
                        pdf_labs_data = pdf_generator.generate_course_pdf(f"Laboratoare Practice - {title}", labs_content)
                        st.download_button(
                            label="📄 Descarcă Laboratoare Practice (PDF)",
                            data=pdf_labs_data,
                            file_name=f"laboratoare_{title.replace(' ', '_')}.pdf",
                            mime="application/pdf",
                            key=f"dl_labs_pdf_{jd_id}"
                        )
                except Exception as e:
                    st.error(f"Eroare la citirea laboratoarelor de pe disc: {e}")
            else:
                st.info("Laboratoarele practice nu au fost generate încă pentru acest proiect.")

                
        with p_tab_quiz:
            st.markdown("### ✍️ Test Grilă Interactiv pentru Job")
            if has_quiz:
                try:
                    with open(os.path.join(job_dir, "quiz.json"), "r", encoding="utf-8") as f:
                        questions = json.load(f)
                    
                    ans_key = f"quiz_answers_{jd_id}"
                    sub_key = f"quiz_submitted_{jd_id}"
                    if ans_key not in st.session_state:
                        st.session_state[ans_key] = {}
                    if sub_key not in st.session_state:
                        st.session_state[sub_key] = False
                        
                    for idx, q in enumerate(questions):
                        st.markdown(f"**Întrebarea {idx+1}: {q['question']}**")
                        radio_key = f"proj_{jd_id}_q_{idx}"
                        
                        # Determinăm indexul pre-selectat dacă există în answers
                        default_idx = st.session_state[ans_key].get(idx)
                        
                        user_choice = st.radio(
                            "Selectează răspunsul corect:",
                            options=q["options"],
                            index=default_idx,
                            key=radio_key,
                            disabled=st.session_state[sub_key]
                        )
                        
                        if user_choice:
                            st.session_state[ans_key][idx] = q["options"].index(user_choice)
                            
                        if st.session_state[sub_key]:
                            correct_idx = q["correct_index"]
                            user_idx = st.session_state[ans_key].get(idx, -1)
                            if user_idx == correct_idx:
                                st.success(f"✔️ Corect! Răspuns: {q['options'][correct_idx]}")
                            else:
                                user_ans_text = q['options'][user_idx] if user_idx != -1 else "Niciun răspuns selectat"
                                st.error(f"❌ Greșit! Răspunsul tău: {user_ans_text} | Răspuns corect: {q['options'][correct_idx]}")
                            st.info(f"💡 *Explicație:* {q['explanation']}")
                        st.markdown("---")
                        
                    if not st.session_state[sub_key]:
                        if st.button("Trimite Răspunsurile", key=f"btn_sub_{jd_id}"):
                            st.session_state[sub_key] = True
                            
                            score = 0
                            total = len(questions)
                            for idx, q in enumerate(questions):
                                if st.session_state[ans_key].get(idx) == q["correct_index"]:
                                    score += 1
                                    
                            # Căutăm ID-ul testului în DB pentru istoric
                            quiz_id = None
                            db_quizzes = db_manager.get_all_quizzes(owner=current_user)
                            for q_db in db_quizzes:
                                if q_db["subject"] == f"Job: {title}":
                                    quiz_id = q_db["id"]
                                    break
                            if not quiz_id:
                                quiz_id = db_manager.add_quiz(f"Job: {title}", questions, owner=current_user)
                                
                            db_manager.add_quiz_history(quiz_id, score, total, owner=current_user)
                            st.success(f"Test finalizat! Scorul tău: {score} / {total}")
                            st.rerun()
                    else:
                        col_re1, col_re2 = st.columns([1, 4])
                        with col_re1:
                            if st.button("Reîncepe Testul", key=f"btn_re_{jd_id}"):
                                st.session_state[sub_key] = False
                                st.session_state[ans_key] = {}
                                # Resetăm și radio-urile din session_state
                                for idx in range(len(questions)):
                                    radio_key = f"proj_{jd_id}_q_{idx}"
                                    if radio_key in st.session_state:
                                        del st.session_state[radio_key]
                                st.rerun()
                                
                        st.markdown("#### 📈 Istoric Încercări pentru acest Proiect")
                        history = db_manager.get_quiz_history(owner=current_user)
                        proj_history = [h for h in history if h["subject"] == f"Job: {title}"]
                        if proj_history:
                            for item in proj_history:
                                procent = (item['score'] / item['total_questions']) * 100
                                st.write(f"Scor: **{item['score']}/{item['total_questions']}** ({procent:.1f}%) — la data de {item['completed_at'][:16]}")
                        else:
                            st.write("Nu s-au înregistrat alte încercări finalizate pentru acest test.")
                except Exception as e:
                    st.error(f"Eroare la încărcarea sau rularea chestionarului: {e}")
            else:
                st.info("Chestionarul nu a fost generat încă. Apasă pe butonul de mai sus pentru a-l genera.")

# ==========================================
# 4. TAB: BIBLIOTECĂ DOCUMENTE (COMUNĂ)
# ==========================================
with tab_library:
    st.header("📚 Bibliotecă Comună de Documente")
    if is_admin:
        st.write("Aici poți încărca manual fișiere PDF, Markdown sau Text (ex: cărți tehnice, notițe personale, ghiduri). Acestea vor fi citite și indexate de AI pentru toți utilizatorii.")
        uploaded_files = st.file_uploader("Încarcă documente noi (PDF, MD, TXT):", type=["pdf", "md", "txt"], accept_multiple_files=True)
        
        if uploaded_files:
            if st.button("Indexează Documentele Selectate"):
                if has_active_api_key():
                    success_count = 0
                    fail_count = 0
                    
                    with st.spinner(f"Se procesează și se indexează {len(uploaded_files)} fișiere..."):
                        for uploaded_file in uploaded_files:
                            save_path = os.path.join("documente", uploaded_file.name)
                            try:
                                with open(save_path, "wb") as f:
                                    f.write(uploaded_file.getbuffer())
                                
                                if vector_store.index_file(save_path, api_key=active_api_key):
                                    success_count += 1
                                else:
                                    fail_count += 1
                            except Exception as e:
                                st.error(f"Eroare la salvarea fișierului {uploaded_file.name}: {e}")
                                fail_count += 1
                    
                    if success_count > 0:
                        st.success(f"✅ S-au indexat cu succes {success_count} fișiere!")
                    if fail_count > 0:
                        st.error(f"❌ {fail_count} fișiere nu au putut fi indexate.")
                    st.rerun()
    else:
        st.info("📚 Această bibliotecă tehnică este partajată în mod **read-only**. Poți interoga toate documentele indexate în tab-ul **💬 AI Copilot (Chat RAG)** folosind cheia ta Google Gemini API din Sidebar.")
                    
    st.markdown("---")
    
    with st.expander("📄 Fișiere înregistrate în bibliotecă", expanded=(not is_admin)):
        all_docs = db_manager.get_all_documents()
        if all_docs:
            for doc in all_docs:
                if is_admin:
                    col1, col2 = st.columns([4, 1])
                    with col1:
                        st.write(f"**{doc['filename']}** ({doc['file_type']}) — adăugat la {doc['uploaded_at']}")
                    with col2:
                        if st.button("Șterge document", key=f"del_doc_{doc['id']}"):
                            db_manager.delete_document(doc['id'])
                            local_path = os.path.join("documente", doc['filename'])
                            if os.path.exists(local_path):
                                os.remove(local_path)
                            st.success("Document eliminat.")
                            st.rerun()
                else:
                    st.write(f"📄 **{doc['filename']}** ({doc['file_type']})")
        else:
            st.write("Biblioteca este goală în acest moment.")
        
    st.markdown("---")
    
    with st.expander("🔗 Link-uri către Storage-uri Externe (Google Drive, Digi Storage, etc.)", expanded=False):
        if is_admin:
            st.write("Salvează legături rapide către folderele tale din Cloud (Google Drive, Digi Storage, Dropbox etc.) pentru a le accesa cu ușurință.")
            col_l1, col_l2 = st.columns([2, 3])
            with col_l1:
                st.markdown("##### Adaugă un link nou")
                link_name = st.text_input("Nume Storage (ex: Digi Storage - Cărți DevOps):", key="storage_link_name")
                link_url = st.text_input("URL Link (ex: https://storage.rcs-rds.ro/...):", key="storage_link_url")
                if st.button("Adaugă Link Storage"):
                    if link_name and link_url:
                        if not link_url.startswith(("http://", "https://")):
                            link_url = "https://" + link_url
                        db_manager.add_storage_link(link_name, link_url)
                        st.success(f"✅ Adăugat cu succes: {link_name}")
                        st.rerun()
                    else:
                        st.warning("Te rog introdu atât numele, cât și link-ul!")
                        
            with col_l2:
                st.markdown("##### Link-uri Salvate")
                links = db_manager.get_all_storage_links()
                if links:
                    for l in links:
                        c_l1, c_l2 = st.columns([4, 1])
                        with c_l1:
                            st.markdown(f"🌐 **[{l['name']}]({l['url']})**")
                        with c_l2:
                            if st.button("Șterge", key=f"del_link_{l['id']}"):
                                db_manager.delete_storage_link(l['id'])
                                st.rerun()
                else:
                    st.write("Nu ai salvat niciun link extern încă.")
        else:
            links = db_manager.get_all_storage_links()
            if links:
                for l in links:
                    st.markdown(f"🌐 **[{l['name']}]({l['url']})**")
            else:
                st.write("Nu există link-uri externe salvate.")

# ==========================================
# 5. TAB: LABORATOARE & MANUALE
# ==========================================
with tab_labs:
    st.header("🧪 Generare Manuale & Laboratoare")
    st.write("Introduceți un subiect de interes și AI-ul va crea un manual (handbook) structurat cu cele mai importante comenzi și explicații practice.")
    
    # Input principal pentru handbook
    subiect_handbook = st.text_input("Subiectul dorit (ex: K8s Pod Troubleshooting, Linux Networking):", "")
    
    btn_hb_label = "Generează și Salvează" if is_admin else "Generează Manual"
    if st.button(btn_hb_label, key="btn_gen_handbook"):
        if not has_active_api_key():
            pass
        elif subiect_handbook:
            with st.spinner(f"Gemini generează handbook-ul pentru {subiect_handbook}..."):
                rezultat = genereaza_handbook(subiect_handbook, model=selected_model, api_key=active_api_key)
                
                # Afișăm pe ecran
                st.markdown("---")
                st.markdown(rezultat)
                
                nume_fisier = f"{subiect_handbook.replace(' ', '_').replace('/', '_')}.md"
                if is_admin:
                    with open(nume_fisier, "w", encoding="utf-8") as f:
                        f.write(rezultat)
                    st.success(f"✅ Generat cu succes! Fișierul a fost salvat local ca: {nume_fisier}")
                else:
                    st.success("✅ Generat cu succes! Îl poți descărca mai jos în format Markdown sau PDF.")
                
                # Ofertă de download MD și PDF
                col_hb1, col_hb2 = st.columns(2)
                with col_hb1:
                    st.download_button("⬇️ Descarcă Markdown (.md)", rezultat, file_name=nume_fisier, key="dl_hb_md")
                with col_hb2:
                    try:
                        hb_pdf = pdf_generator.generate_course_pdf(f"Handbook - {subiect_handbook}", rezultat)
                        st.download_button("📄 Descarcă PDF (.pdf)", hb_pdf, file_name=nume_fisier.replace(".md", ".pdf"), mime="application/pdf", key="dl_hb_pdf")
                    except Exception as e:
                        st.warning(f"Generare PDF indisponibilă: {e}")
        else:
            st.warning("Te rog să introduci un subiect!")
            
    # Afișare arhivă locală de manuale MD (funcționalitate originală actualizată)
    st.markdown("---")
    st.subheader("📚 Arhiva Manuale Generate anterior")
    files = [f for f in os.listdir('.') if f.endswith('.md') and f not in ['README.md']]
    if files:
        selected_file = st.selectbox("Vezi manuale generate:", files)
        if selected_file:
            with open(selected_file, "r", encoding="utf-8") as f:
                content_archive = f.read()
            st.markdown(content_archive)
            
            c_arch1, c_arch2 = st.columns(2)
            with c_arch1:
                st.download_button("⬇️ Descarcă Markdown", content_archive, file_name=selected_file, mime="text/markdown", key=f"dl_arch_md_{selected_file}")
            with c_arch2:
                try:
                    arch_pdf = pdf_generator.generate_course_pdf(selected_file.replace(".md", ""), content_archive)
                    st.download_button("📄 Descarcă PDF", arch_pdf, file_name=selected_file.replace(".md", ".pdf"), mime="application/pdf", key=f"dl_arch_pdf_{selected_file}")
                except Exception as e:
                    st.warning(f"Eroare generare PDF arhivă: {e}")
    else:
        st.write("Încă nu ai generat niciun manual.")


# ==========================================
# 5. TAB: CHESTIONARE & TESTE
# ==========================================
with tab_quizzes:
    st.header("✍️ Chestionare Interactive (Quizzes)")
    st.write("Testează-ți cunoștințele tehnice! Poți genera un test nou sau poți rula testul unui Proiect existent.")
    
    # Alegere sursă test
    quiz_source = st.radio(
        "Alege tipul de chestionar:",
        ["Generat pe loc pe un subiect ales de tine", "Încarcă chestionarul unui Proiect existent"],
        horizontal=True
    )
    
    if quiz_source == "Generat pe loc pe un subiect ales de tine":
        col_sub, col_nr = st.columns([3, 1])
        with col_sub:
            quiz_subject = st.text_input("Subiectul testului (ex: Kubernetes Services, Linux Permissions, AWS IAM):")
        with col_nr:
            quiz_num_q = st.slider("Număr de întrebări:", min_value=3, max_value=10, value=5)
            
        if st.button("Generează Chestionar"):
            if not has_active_api_key():
                pass
            elif quiz_subject:
                with st.spinner("Se generează întrebările grilă..."):
                    questions = ai_helper.generate_quiz(quiz_subject, quiz_num_q, selected_model, api_key=active_api_key, owner=current_user)
                    if questions:
                        st.session_state.current_quiz = {
                            "subject": quiz_subject,
                            "questions": questions,
                            "quiz_id": db_manager.get_all_quizzes(owner=current_user)[0]["id"]
                        }
                        st.session_state.answers = {}
                        st.session_state.quiz_submitted = False
                        st.success("Test generat! Răspunde la întrebările de mai jos.")
                    else:
                        st.error("Eroare la generarea întrebărilor. Încearcă din nou.")
    else:
        # Preluăm joburile utilizatorului din DB
        jds_list = db_manager.get_all_job_descriptions(owner=current_user)
        # Filtrăm cele care au quiz.json local
        available_proj_quizzes = []
        for jd in jds_list:
            job_dir = f"invatare/job_{jd['id']}"
            if os.path.exists(os.path.join(job_dir, "quiz.json")):
                available_proj_quizzes.append(jd)
                
        if not available_proj_quizzes:
            st.info("Nu s-a găsit niciun chestionar de proiect generat încă. Generează sau completează un proiect mai întâi!")
        else:
            proj_quiz_options = {f"📁 {p['title']}": p for p in available_proj_quizzes}
            selected_proj_quiz = st.selectbox("Selectează proiectul:", list(proj_quiz_options.keys()))
            selected_p = proj_quiz_options[selected_proj_quiz]
            
            if st.button("Încarcă Testul Proiectului"):
                job_dir = f"invatare/job_{selected_p['id']}"
                try:
                    import json
                    with open(os.path.join(job_dir, "quiz.json"), "r", encoding="utf-8") as f:
                        questions = json.load(f)
                    
                    # Căutăm ID-ul testului în DB sau îl adăugăm
                    quiz_id = None
                    db_quizzes = db_manager.get_all_quizzes(owner=current_user)
                    for q_db in db_quizzes:
                        if q_db["subject"] == f"Job: {selected_p['title']}":
                            quiz_id = q_db["id"]
                            break
                    if not quiz_id:
                        quiz_id = db_manager.add_quiz(f"Job: {selected_p['title']}", questions, owner=current_user)
                        
                    st.session_state.current_quiz = {
                        "subject": f"Job: {selected_p['title']}",
                        "questions": questions,
                        "quiz_id": quiz_id
                    }
                    st.session_state.answers = {}
                    st.session_state.quiz_submitted = False
                    st.success("Testul proiectului a fost încărcat mai jos! Răspunde la întrebările de mai jos.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Eroare la citirea testului proiectului de pe disc: {e}")
                    
    # Dacă avem un quiz activ în sesiune, îl afișăm
    if "current_quiz" in st.session_state:
        st.markdown(f"## 📝 Chestionar: {st.session_state.current_quiz['subject']}")
        
        quiz_data = st.session_state.current_quiz["questions"]
        
        # Rulăm fiecare întrebare
        for idx, q in enumerate(quiz_data):
            st.markdown(f"**Întrebarea {idx+1}: {q['question']}**")
            
            # Cheie unică pentru starea răspunsului
            key_ans = f"q_{idx}"
            
            # Opțiuni
            user_choice = st.radio(
                "Selectează răspunsul corect:",
                options=q["options"],
                index=None, # Începe ne-selectat
                key=key_ans,
                disabled=st.session_state.quiz_submitted
            )
            
            if user_choice:
                # Salvăm indexul selecției utilizatorului
                st.session_state.answers[idx] = q["options"].index(user_choice)
                
            # Dacă testul a fost trimis, afișăm răspunsul corect și explicația
            if st.session_state.quiz_submitted:
                correct_idx = q["correct_index"]
                user_idx = st.session_state.answers.get(idx, -1)
                
                if user_idx == correct_idx:
                    st.success(f"✔️ Corect! Răspuns: {q['options'][correct_idx]}")
                else:
                    user_ans_text = q['options'][user_idx] if user_idx != -1 else "Niciun răspuns selectat"
                    st.error(f"❌ Greșit! Răspunsul tău: {user_ans_text} | Răspuns corect: {q['options'][correct_idx]}")
                    
                st.info(f"💡 *Explicație:* {q['explanation']}")
            st.markdown("---")
            
        # Buton pentru trimiterea testului
        if not st.session_state.quiz_submitted:
            if st.button("Trimite Răspunsurile"):
                st.session_state.quiz_submitted = True
                
                # Calculare scor
                score = 0
                total = len(quiz_data)
                for idx, q in enumerate(quiz_data):
                    if st.session_state.answers.get(idx) == q["correct_index"]:
                        score += 1
                        
                # Salvare în istoric DB
                db_manager.add_quiz_history(st.session_state.current_quiz["quiz_id"], score, total, owner=current_user)
                
                st.success(f"Test finalizat! Scorul tău: {score} / {total}")
                st.rerun()
        else:
            if st.button("Incepe alt test"):
                del st.session_state.current_quiz
                del st.session_state.answers
                st.session_state.quiz_submitted = False
                st.rerun()

    # Istoric scoruri teste
    st.markdown("---")
    st.subheader("📈 Istoric Rezultate Chestionare")
    history = db_manager.get_quiz_history(owner=current_user)
    if history:
        for item in history[:10]: # Primele 10 cele mai recente
            col_h1, col_h2, col_h3 = st.columns(3)
            with col_h1:
                st.write(f"📝 **{item['subject']}**")
            with col_h2:
                procent = (item['score'] / item['total_questions']) * 100
                st.write(f"Scor: **{item['score']}/{item['total_questions']}** ({procent:.1f}%)")
            with col_h3:
                st.write(f"📅 {item['completed_at'][:16]}")
    else:
        st.write("Nu ai finalizat niciun test până acum.")

# ==========================================
# 7. TAB: GHID & DOCUMENTAȚIE (README LIVE)
# ==========================================
with tab_docs:
    st.header("📖 Ghid de Utilizare & Documentație Tehnică")
    st.write("Documentația completă a aplicației este citită live din `README.md`, împreună cu starea curentă a instanței tale.")

    # Statistici live ale instanței
    stats = db_manager.get_db_stats(owner=current_user)
    disk_files = len([f for f in os.listdir("documente") if f.lower().endswith((".pdf", ".md", ".txt"))]) if os.path.exists("documente") else 0

    col_m1, col_m2, col_m3, col_m4 = st.columns(4)
    col_m1.metric("📚 Documente indexate", f"{stats['documents']} / {disk_files}")
    col_m2.metric("🧠 Fragmente RAG", f"{stats['document_chunks']:,}".replace(",", "."))
    col_m3.metric("📁 Proiecte JD", stats["job_descriptions"])
    col_m4.metric("✍️ Teste (generate / făcute)", f"{stats['quizzes']} / {stats['quiz_history']}")

    st.markdown("---")

    readme_path = "README.md"
    if os.path.exists(readme_path):
        with open(readme_path, "r", encoding="utf-8") as f:
            readme_content = f.read()
        readme_mtime = os.path.getmtime(readme_path)

        # Împărțim README-ul pe secțiuni (## ...) pentru navigare rapidă
        sections = {}
        current_sec = "🏠 Prezentare Generală"
        buf = []
        for line in readme_content.splitlines():
            if line.startswith("## "):
                sections[current_sec] = "\n".join(buf).strip()
                current_sec = line[3:].strip()
                buf = [line]
            else:
                buf.append(line)
        sections[current_sec] = "\n".join(buf).strip()

        col_nav, col_dl1, col_dl2 = st.columns([3, 1, 1])
        with col_nav:
            sec_choice = st.selectbox(
                "Sari rapid la o secțiune:",
                options=["📄 Toată documentația (completă)"] + list(sections.keys()),
                key="readme_section_select"
            )
        with col_dl1:
            st.markdown("<div style='height: 1.75rem;'></div>", unsafe_allow_html=True)
            st.download_button(
                label="⬇️ README (.md)",
                data=readme_content,
                file_name="README.md",
                mime="text/markdown",
                key="dl_readme_md"
            )
        with col_dl2:
            st.markdown("<div style='height: 1.75rem;'></div>", unsafe_allow_html=True)
            try:
                readme_pdf = _build_readme_pdf_cached(readme_content, readme_mtime)
                st.download_button(
                    label="📄 Ghid (.pdf)",
                    data=readme_pdf,
                    file_name=f"Cloud_DevOps_Career_Hub_{APP_VERSION}_Ghid.pdf",
                    mime="application/pdf",
                    key="dl_readme_pdf"
                )
            except Exception as e:
                st.warning(f"PDF indisponibil: {e}")

        st.markdown("---")
        if sec_choice == "📄 Toată documentația (completă)":
            st.markdown(readme_content)
        else:
            st.markdown(sections[sec_choice])
    else:
        st.warning("Fișierul `README.md` nu a fost găsit în directorul aplicației.")

# Subsol Pagina (Metadata)
st.markdown("---")
st.markdown(
    f"<div style='text-align: center; color: #64748b; font-size: 0.85rem; margin-top: 2rem; margin-bottom: 1rem;'>"
    f"🚀 Cloud & DevOps Career Hub &bull; <b>Version {APP_VERSION}</b> &bull; Created by Sebastian MM @msecur"
    f"</div>",
    unsafe_allow_html=True
)
