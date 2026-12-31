# 🚀 Cloud & DevOps Career Hub

> **Versiune:** `v1.4.0`  
> **Autor:** Sebastian MM (`@msecur`)  
> **Stack:** Python · Streamlit · Google Gemini API · SQLite · RAG Vectorial (`numpy`) · `fpdf2` · Docker

**Cloud & DevOps Career Hub** este o aplicație web interactivă construită ca un **copilot personal de învățare, documentare tehnică și pregătire pentru interviuri** în domeniile **Kubernetes, Linux, Terraform, Multi-Cloud (AWS, Azure, GCP, OCI), CI/CD și AI**.

Îți permite să interoghezi biblioteca proprie de cărți și ghiduri PDF prin **RAG (Retrieval-Augmented Generation)**, să analizezi fișe de post (**Job Descriptions**) transformându-le automat în **cursuri complete cu laboratoare practice și teste grilă**, și să exporți orice material în **Markdown** sau **PDF / Ebook**.

---

## 📋 Cuprins

1. [Funcționalități & Ghid de Utilizare](#-funcționalități--ghid-de-utilizare)
2. [Cum a fost construit (Arhitectură & Logică Internă)](#-cum-a-fost-construit-arhitectură--logică-internă)
3. [Structura Proiectului & Fișiere](#-structura-proiectului--fișiere)
4. [Versiunea v1 (`app.py`) vs v2 (`app_v2.py`)](#-versiunea-v1-apppy-vs-v2-app_v2py)
5. [Instalare & Rulare (Local, Docker & Ubuntu Server)](#-instalare--rulare-local-docker--ubuntu-server)
6. [Operare Zilnică, Update & Backup](#-operare-zilnică-update--backup)
7. [Găzduire în AWS (Free Tier)](#-găzduire-în-aws-free-tier)
8. [Troubleshooting (Rezolvare Probleme)](#-troubleshooting-rezolvare-probleme)
9. [Changelog](#-changelog)

---

## 🌟 Funcționalități & Ghid de Utilizare

Aplicația este organizată în **7 tab-uri** principale + un **Sidebar** de configurare:

### ⚙️ Sidebar (Meniul din stânga)
- **Identitate & Multi-User (Admin vs. Invitat):** detectează automat userul autentificat prin Caddy (`basic_auth`). Adminul (`sebastian`, configurabil prin `ADMIN_USER`) folosește implicit cheia `.env` și are control complet asupra bibliotecii; ceilalți utilizatori (**Invitați**) accesează **aceeași bibliotecă comună (read-only)** dar își introduc **propria cheie Google Gemini API** (stocată strict în sesiunea browserului lor, niciodată pe server), iar proiectele JD și istoricul de teste sunt separate per user.
- **Selector dinamic de model Gemini:** interoghează automat API-ul Gemini și listează modelele disponibile ordonate după viteză/stabilitate.
- **🔄 Scanează folderul local (Admin):** pornește indexarea în fundal (*multithreading*) a fișierelor noi adăugate în folderul `documente/` fără a bloca interfața.
- **📚 Biblioteca comună indexată:** afișează rapid lista tuturor documentelor deja indexate în baza de date vectorială.

### 1. 💬 AI Copilot (Chat RAG)
**Cum se folosește:**
- Scrie orice întrebare tehnică (ex: *"Cum depanez un Pod în CrashLoopBackOff?"* sau *"Cum configurez un S3 bucket securizat în Terraform?"*).
- Aplicația transformă întrebarea într-un vector, caută cele mai relevante **5 fragmente** din cărțile și ghidurile tale PDF/MD indexate și le trimite ca context către Gemini.
- Răspunsul apare formatat Markdown (cu comenzi și cod) și **citează la final documentele sursă** din biblioteca ta. Dacă informația nu există în PDF-uri, AI-ul completează din cunoștințele generale și menționează acest lucru.

### 2. 📋 Analizator Job Descriptions (JD)
**Cum se folosește:**
1. Încarcă direct un fișier **PDF, TXT sau MD** cu fișa de post (sau lipește textul manual și completează titlul).
2. Lasă bifată opțiunea **„Generează automat toate materialele proiectului”** (recomandat).
3. Apasă **Analizează Job Description**.

**Ce face AI-ul automat:**
- Extrage **Tech Stack-ul** și cerințele cheie (folosind *Structured Outputs* cu Pydantic).
- Creează un **Plan de Studiu** detaliat + **5 întrebări complexe de interviu tehnic cu răspunsuri**.
- Generează **în paralel** (3 thread-uri simultane, ~30–45s): note de curs complete, 3 laboratoare practice hands-on și un test grilă de 5 întrebări, salvate în `invatare/job_<id>/`.

### 3. 📁 Proiecte de Pregătire
**Cum se folosește:**
- Alege din dropdown oricare dintre joburile analizate anterior.
- Studiază organizat pe 4 sub-tab-uri: **📋 Plan de Studiu**, **📖 Note de Curs (Manual)**, **🧪 Laboratoare Practice** (cu fișiere YAML/Terraform și comenzi de verificare) și **✍️ Test Proiect** (interactiv, cu explicații și istoric scoruri).
- Poți descărca fiecare secțiune individual (`.md` / `.pdf`) sau tot cursul într-un singur **📚 Pachet Complet Curs (PDF Ebook)** cu copertă, numerotare de pagini și suport complet pentru diacritice românești.

### 4. 📚 Bibliotecă Documente
**Cum se folosește:**
- **Încărcare directă:** selectează unul sau mai multe fișiere `.pdf`, `.md`, `.txt` din browser și apasă **Indexează Documentele Selectate**.
- **Administrare:** vezi lista fișierelor indexate și le poți șterge curat (atât din SQLite, cât și de pe disc).
- **🔗 Link-uri Storage Externe:** salvează bookmark-uri rapide către folderele tale din Cloud (Google Drive, Digi Storage, Dropbox etc.).

### 5. 🧪 Laboratoare & Manuale
**Cum se folosește:**
- Introdu un subiect rapid (ex: *K8s Pod Troubleshooting*, *Linux Networking*, *Terraform AWS S3*).
- AI-ul generează un **handbook concis** care începe obligatoriu cu **„Cele mai importante 5 comenzi”**, urmat de exemple și troubleshooting, salvat automat ca `.md` și disponibil pentru descărcare în Markdown sau PDF.
- În secțiunea **Arhiva Manuale Generate anterior** poți reciti și exporta oricând manualele generate mai devreme.

### 6. ✍️ Chestionare & Teste
**Cum se folosește:**
- Alege fie **„Generat pe loc pe un subiect ales de tine”** (3–10 întrebări), fie **„Încarcă chestionarul unui Proiect existent”**.
- Bifează răspunsurile, apasă **Trimite Răspunsurile** și primești imediat scorul, marcarea variantelor corecte/greșite și explicația tehnică pentru fiecare întrebare.
- Toate încercările sunt salvate în tabelul `quiz_history` și afișate în **📈 Istoric Rezultate Chestionare**.

### 7. 📖 Ghid & Documentație (Activ în Aplicație)
- Afișează în timp real **statistici live** despre instanța ta (număr de documente indexate, fragmente RAG, proiecte, teste) și randează direct acest fișier `README.md` în interfață, cu opțiuni de **căutare/filtrare rapidă** și **descărcare `.md` / `.pdf`**.

---

## ⚙️ Cum a fost construit (Arhitectură & Logică Internă)

### Fluxul general de date

```text
┌──────────────────────────────────────────────────────────────────────┐
│                   Streamlit UI (app.py / app_v2.py)                  │
│  Chat RAG · JD Analyzer · Proiecte · Bibliotecă · Manuale · Quizzes  │
└───────────────┬──────────────────────┬───────────────────────┬───────┘
                │                      │                       │
                ▼                      ▼                       ▼
     ┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
     │   ai_helper.py   │    │ vector_store.py  │    │ pdf_generator.py │
     │ Gemini + Failover│    │ pypdf + chunking │    │  Markdown -> PDF │
     │ Pydantic Schemas │    │ gemini-embedding │    │  fpdf2 + DejaVu  │
     │ ThreadPool (x3)  │    │ Cosine Sim numpy │    │  Ebook Combinat  │
     └────────┬─────────┘    └────────┬─────────┘    └──────────────────┘
              │                       │
              ▼                       ▼
     ┌──────────────────┐    ┌──────────────────────────────────────────┐
     │ Google Gemini API│    │   Persistență Locală (Volume Docker)     │
     │  Flash + Embed-2 │    │ • devops_hub.db (SQLite: docs, chunks,   │
     └──────────────────┘    │   JDs, quizzes, history, storage_links)  │
                             │ • documente/ (biblioteca PDF/MD/TXT)     │
                             │ • invatare/job_<id>/ (cursuri generate)  │
                             └──────────────────────────────────────────┘
```

### Decizii tehnice cheie
1. **RAG 100% local, fără server extern de vectori (`vector_store.py`):**
   - Textul extras cu `pypdf` este împărțit în fragmente (*chunks*) de **1000 caractere** cu **200 caractere overlap** (ignorând fragmentele `< 50` caractere).
   - Fiecare fragment este embed-uit cu **`gemini-embedding-2`** și salvat ca JSON în SQLite (`document_chunks`).
   - La interogare, similitudinea cosinus se calculează local în memorie cu **`numpy`**:
     $$\text{similitudine} = \frac{A \cdot B}{\|A\| \|B\|}$$
   - Se selectează primele `top_k = 5` fragmente cu scor `> 0.3` și se atașează numele fișierului sursă.
2. **Reziliență la erori API (`ai_helper.py` & `vector_store.py`):**
   - **Failover automat între modele:** funcția `generate_content_with_retry()` încearcă modelul ales și trece automat prin lista de modele de rezervă la erori tranzitorii (`503 UNAVAILABLE`, `429 RESOURCE_EXHAUSTED`, *Overloaded*).
   - **Structured Outputs cu Pydantic:** analiza JD (`JobAnalysis`) și generarea quiz-urilor (`QuizContainer`) folosesc `response_schema`, cu fallback pe JSON pur și curățare sigură (`parse_json_safely`) pentru a preveni erorile de parsare.
   - **Retry cu Exponential Backoff la embeddings:** la erori de cotă `429`, indexarea așteaptă progresiv 15s → 30s → 45s înainte de reîncercare.
3. **Execuție concurentă:**
   - Indexarea folderului `documente/` rulează pe un **`threading.Thread` daemon** în fundal, afișând progresul live în sidebar.
   - Generarea unui curs complet pentru un job rulează cele 3 apeluri AI (`documentatie.md`, `laboratoare.md`, `quiz.json`) **în paralel** prin `concurrent.futures.ThreadPoolExecutor(max_workers=3)`.
4. **Export PDF cu suport diacritice românești (`pdf_generator.py`):**
   - Parser Markdown → `fpdf2` (titluri H1–H4, liste cu buline/numerotate, blocuri de cod cu fundal gri, linii separatoare, curățare emoji).
   - Detectează automat fonturile TTF ale sistemului: `Arial` / `Courier New` pe macOS, respectiv `DejaVuSans` / `DejaVuSansMono` pe Linux/Docker (instalate prin `fonts-dejavu-core`).
5. **Schema bazei de date SQLite (`devops_hub.db`):**
   - `documents` (`id`, `filename`, `file_type`, `uploaded_at`)
   - `document_chunks` (`id`, `document_id`, `chunk_index`, `text_content`, `embedding_json`)
   - `job_descriptions` (`id`, `title`, `content`, `tech_stack`, `study_plan`, `created_at`)
   - `quizzes` (`id`, `subject`, `questions_json`, `created_at`)
   - `quiz_history` (`id`, `quiz_id`, `score`, `total_questions`, `completed_at`)
   - `storage_links` (`id`, `name`, `url`, `created_at`)

---

## 🗂️ Structura Proiectului & Fișiere

```text
devops-helper/
├── app.py                  # Aplicația principală Streamlit (v1 — Gemini, recomandată)
├── ai_helper.py            # Integrare Gemini API, Pydantic schemas, failover & generare paralelă
├── app_v2.py               # Variantă Multi-LLM (Gemini / Claude / OpenAI configurabile din UI)
├── ai_helper_v2.py         # Backend Multi-LLM (salvează setările în user_config.json)
├── vector_store.py         # Extragere PDF, chunking, Gemini Embeddings, căutare cosinus & sync fundal
├── db_manager.py           # Inițializare SQLite și operații CRUD pe cele 6 tabele
├── pdf_generator.py        # Export Markdown -> PDF individual & Ebook combinat (fpdf2)
├── generator.py            # Generator rapid de handbook-uri DevOps (tab Laboratoare & Manuale)
├── requirements.txt        # Dependențe Python pinned
├── Dockerfile              # Imagine python:3.12-slim + fonts-dejavu-core + healthcheck
├── docker-compose.yml      # Orchestrare container + volume persistente + restart policy
├── .dockerignore           # Exclude datele mari și fișierele locale din contextul de build
├── .gitignore              # Exclude .env, DB, PDF-uri, cursuri locale și user_config.json
├── .streamlit/config.toml  # Tematică light/dark coerentă pentru sidebar
├── README.md               # Documentația completă (randată și live în tab-ul 📖 din UI)
├── .env                    # Cheia GOOGLE_API_KEY (local, ignorat în Git)
├── devops_hub.db           # Baza de date SQLite locală (ignorată în Git)
├── documente/              # Biblioteca locală de cărți/ghiduri PDF/MD/TXT (ignorată în Git)
└── invatare/               # Cursurile generate per job: invatare/job_<id>/ (ignorată în Git)
```

---

## 🔀 Versiunea v1 (`app.py`) vs v2 (`app_v2.py`)

| Caracteristică | `app.py` + `ai_helper.py` (**v1 — Implicit**) | `app_v2.py` + `ai_helper_v2.py` (**v2 — Multi-LLM**) |
| :--- | :--- | :--- |
| **Provideri AI** | Google Gemini (cheia din `.env`) | Gemini, Claude și OpenAI (chei configurabile din Sidebar) |
| **Robustete JSON** | **Pydantic `response_schema`** + `parse_json_safely()` | `json.loads()` direct |
| **Failover modele** | Complet (retry pe lista de modele + fallback non-schema) | Failover doar pe Gemini |
| **Recomandare** | ✅ **Recomandată în producție & Docker** | Utilă doar dacă vrei să comuți pe Claude / OpenAI din UI |

---

## 🚀 Instalare & Rulare (Local, Docker & Ubuntu Server)

### 1. Configurare `.env` (obligatoriu)
Creează un fișier `.env` în rădăcina proiectului:
```env
GOOGLE_API_KEY=cheia_ta_gemini_api_aici
```

### 2. Rulare locală pe Mac / Linux (Python venv)
```bash
cd /Users/sebastian/AI-work/devops-helper
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```
Deschide în browser: **`http://localhost:8501`**

### 3. Rulare cu Docker & Docker Compose (Recomandat pe Mac / Ubuntu Server)
> **Important pe Linux:** înainte de prima pornire, asigură-te că există fișierul `devops_hub.db` (fie copiat cu datele tale, fie creat gol cu `touch devops_hub.db`). Altfel, Docker va crea un director cu acest nume în loc de fișier.

```bash
# Dacă pornești curat, fără baza de date existentă:
touch devops_hub.db
mkdir -p documente invatare

# Build & pornire în fundal:
docker compose up -d --build

# Verificare stare și healthcheck:
docker compose ps
curl -fsS http://localhost:8501/_stcore/health
```

### 4. Setup pe Serverul Ubuntu (`sbt-home`)
Pe serverul Ubuntu de acasă (unde rulează deja Docker, `avahi-daemon` și UFW):
```bash
# 1. Deschide portul Streamlit în firewall:
sudo ufw allow 8501/tcp

# 2. Clonează proiectul (sau trage ultimele modificări):
cd ~/devops-helper
docker compose up -d --build
```
Aplicația devine accesibilă pe toată rețeaua Wi-Fi la:
- **`http://sbt-home.local:8501`** (via `avahi-daemon`)
- sau **`http://<IP-UBUNTU>:8501`**

---

## 🔄 Operare Zilnică, Update & Backup

### Update cod (Mac → GitHub → Ubuntu `sbt-home`)
Pe Mac (după modificări în cod):
```bash
cd /Users/sebastian/AI-work/devops-helper
git add .
git commit -m "Descriere modificare"
git push origin main
```
Pe Ubuntu (`sbt-home`) — datele din `devops_hub.db`, `documente/` și `invatare/` rămân intacte:
```bash
cd ~/devops-helper && git pull && docker compose up -d --build
```

### Sincronizare date locale (Mac → Ubuntu)
```bash
cd /Users/sebastian/AI-work/devops-helper
rsync -avh --progress .env devops_hub.db documente invatare sebastian@sbt-home.local:~/devops-helper/
```

### Comenzi utile Docker (Loguri & Restart)
```bash
docker compose ps                  # Status container + (healthy)
docker compose logs -f --tail=50   # Loguri live (erori API, indexare fundal)
docker compose restart             # Restart rapid fără rebuild
docker compose down                # Oprire container (datele rămân pe disc)
```

### Backup rapid
Pentru un backup complet al aplicației sunt suficiente 3 elemente:
1. `devops_hub.db` (baza de date cu vectori, joburi, quiz-uri și istoric)
2. `invatare/` (toate cursurile, laboratoarele și quiz-urile generate)
3. `documente/` (cărțile și manualele PDF/MD)

---

## ☁️ Găzduire în AWS (Free Tier)

1. Lansează o instanță **EC2 Ubuntu 24.04 LTS** (`t2.micro` / `t3.micro`) cu Security Group deschis pe `22` (SSH, doar IP-ul tău) și `8501` (sau `80`/`443` în spatele Nginx/Caddy).
2. Instalează Docker & Docker Compose (sau Python + `systemd`).
3. Clonează repo-ul, creează `.env` cu `GOOGLE_API_KEY`, pregătește `touch devops_hub.db` și rulează:
   ```bash
   docker compose up -d --build
   ```
4. *(Alternativ fără Docker)* creează un serviciu `systemd` (`/etc/systemd/system/devops-hub.service`) care rulează `.venv/bin/streamlit run app.py --server.port 8501 --server.address 0.0.0.0 --server.headless true` cu `Restart=always`.

---

## 🛠️ Troubleshooting (Rezolvare Probleme)

- **Docker creează `devops_hub.db` ca folder în loc de fișier:**
  ```bash
  docker compose down
  rm -rf devops_hub.db
  touch devops_hub.db   # sau copiază fișierul tău real devops_hub.db
  docker compose up -d
  ```
- **Erori `429 RESOURCE_EXHAUSTED` la indexarea multor PDF-uri:**
  Gemini Free Tier limitează numărul de cereri de embeddings pe minut/zi. `vector_store.py` face automat retry cu backoff (15s/30s/45s). Dacă atingi cota zilnică, poți relua a doua zi — butonul **🔄 Scanează folderul local** indexează doar fișierele noi care lipsesc din `devops_hub.db`.
- **Diacritice românești lipsă în PDF pe Linux:**
  Asigură-te că pachetul `fonts-dejavu-core` este instalat (este inclus automat în `Dockerfile`).
- **Eroare `bad interpreter` în `.venv` după mutarea folderului pe Mac:**
  Șterge și recreează mediul virtual curat:
  ```bash
  rm -rf .venv && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
  ```

---

## 📝 Changelog

- **`v1.4.0`** — Suport **Multi-User & Bring-Your-Own-Key (BYOK)**: biblioteca PDF/RAG rămâne comună (read-only pentru invitați), fiecare utilizator autentificat prin Caddy își introduce propria cheie Google Gemini API în sesiunea browserului (fără a consuma cota serverului), proiectele JD și istoricul de teste sunt izolate per user (`owner`), plus `HEALTHCHECK` dinamic și `STREAMLIT_SERVER_BASE_URL_PATH` pentru reverse proxy (`/devops`).
- **`v1.3.0`** — Documentație completă (`README.md`) integrată live în aplicație (tab nou **📖 Ghid & Documentație** cu statistici live + căutare + export MD/PDF); `Dockerfile` actualizat cu `fonts-dejavu-core` (diacritice PDF pe Linux) și `HEALTHCHECK`; `.dockerignore` optimizat pentru build rapid.
- **`v1.2.0`** — Export PDF individual și **Ebook Complet** (`pdf_generator.py`), Pydantic Structured Outputs & failover automat pe modele Gemini (`ai_helper.py`), versiune Multi-LLM (`app_v2.py`).
- **`v1.0.0`** — Versiunea inițială: Chat RAG pe PDF-uri cu SQLite + `numpy`, Analizator JD, generare cursuri/laboratoare/quiz-uri, Docker Compose.
