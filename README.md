# 🚀 Cloud & DevOps Career Hub — Documentație Tehnică

**Cloud & DevOps Career Hub** este o aplicație web interactivă dezvoltată în **Python (Streamlit)** concepută ca un copilot personal de învățare și pregătire pentru interviuri tehnice în domeniile: **Kubernetes, Linux, Multi-Cloud (AWS, GCP, Azure, OCI) și AI**.

---

## 📋 Cuprins
1. [Ce face aplicația? (Funcționalități)](#-ce-face-aplicația-funcționalități)
2. [Structura Proiectului & Fișiere](#-structura-proiectului--fișiere)
3. [Ghid de Instalare și Rulare](#-ghid-de-instalare-și-rulare)
4. [Detalii Arhitecturale și Logica Internă](#-detalii-arhitecturale-și-logica-internă)
5. [Ghid de Debugging & Rezolvare Probleme](#-ghid-de-debugging--rezolvare-probleme)
6. [Ghid de Găzduire în AWS (Free Tier)](#-ghid-de-găzduire-în-aws-free-tier)
7. [Rulare cu Docker (Mac, Windows, Linux)](#-rulare-cu-docker-mac-windows-linux)

---

## 🌟 Ce face aplicația? (Funcționalități)

*   **💬 AI Copilot (Chat RAG)**: Permite adresarea de întrebări tehnice complexe. AI-ul scanează biblioteca ta de cărți PDF, extrage paragrafele relevante, generează răspunsul și citează documentele sursă.
*   **📋 Analizator de Job Descriptions (JD)**: Încarci un PDF/TXT/MD cu o fișă de post. AI-ul extrage automat tech-stack-ul, generează un plan de studiu personalizat pe săptămâni și 5 întrebări complexe de interviu.
*   **🎓 Generare Cursuri dedicate**: Sub fiecare job analizat, poți genera cu un singur click un întreg curs local (Note de curs detaliate, 3 Laboratoare practice pas-cu-pas cu scripturi complete de YAML/Terraform și un chestionar dedicat).
*   **📚 Bibliotecă Documente & Link-uri Cloud**: Permite încărcarea multiplă de PDF-uri, dar și salvarea de legături rapide (bookmarks) către storage-uri externe (Digi Storage, Google Drive etc.).
*   **✍️ Chestionare Interactive (Quizzes)**: Generează teste grilă pe orice subiect DevOps sau bazate pe joburile tale. Răspunzi interactiv în UI, vezi scorul salvat în istoric și explicația detaliată pentru fiecare variantă.
*   **🧪 Laboratoare (Legacy)**: Include vechiul generator de handbook-uri rapide pentru subiecte generale.

---

## 🗂️ Structura Proiectului & Fișiere

Aplicația este modulară și organizată astfel:

```text
devops-helper/
├── app.py                  # Interfața web Streamlit, layout-ul pe file și logica vizuală
├── db_manager.py           # Managerul bazei de date SQLite (creare tabele și operațiuni CRUD)
├── vector_store.py         # Logica de procesare PDF, chunking, Gemini Embeddings și căutare semantică
├── ai_helper.py            # Logica de integrare Gemini API (RAG, analiză JD, generare teste/cursuri)
├── generator.py            # Modulul original pentru handbook-uri rapide (legacy)
├── .env                    # Fișierul de configurare pentru GOOGLE_API_KEY
├── .streamlit/             # Setările de tematică (config.toml) pentru sidebar light/dark
├── .venv/                  # Mediul virtual Python dedicat
├── documente/              # Folderul local unde sunt stocate cărțile și manualele PDF
└── invatare/               # Folderul local unde sunt salvate cursurile generate (.md și .json)
```

---

## 🚀 Ghid de Instalare și Rulare

### Prerechizite
Aplicația folosește **Python 3.14** (instalat prin Homebrew pe macOS) și următoarele pachete cheie: `streamlit`, `google-genai`, `numpy`, `pypdf` și `python-dotenv`.

### Pași pornire rapidă
1. Deschide terminalul în folderul aplicației:
   ```bash
   cd "/Users/sebastian/AI-work/devops-helper"
   ```
2. Activează mediul virtual Python:
   ```bash
   source .venv/bin/activate
   ```
3. Rulează aplicația Streamlit:
   ```bash
   streamlit run app.py
   ```
4. Deschide în browser adresa locală afișată: [http://localhost:8501](http://localhost:8501).

---

## ⚙️ Detalii Arhitecturale și Logica Internă

### 1. Schema Bazei de Date SQLite (`devops_hub.db`)
Baza de date conține următoarele tabele structurate:
*   `documents`: Stochează fișierele din bibliotecă (`id`, `filename`, `file_type`, `uploaded_at`).
*   `document_chunks`: Fragmentele de text extrase din PDF-uri (`id`, `document_id`, `chunk_index`, `text_content`, `embedding_json`).
*   `job_descriptions`: Fișele de post analizate (`id`, `title`, `content`, `tech_stack`, `study_plan`).
*   `quizzes` & `quiz_history`: Chestionarele generate în format JSON și istoricul încercărilor cu scoruri.
*   `storage_links`: Link-urile rapide către Google Drive/Digi Storage.

### 2. Căutarea Vectorială (RAG)
*   **Generare Vectori**: Textul extras din fișierele încărcate este împărțit în fragmente de ~1000 de caractere. Se apelează API-ul Gemini folosind modelul **`gemini-embedding-2`** care generează un vector de **3072 de dimensiuni** pentru fiecare fragment.
*   **Căutare Locală**: Când adresezi o întrebare în chat, textul întrebării este transformat în vector. Folosind biblioteca **`numpy`**, aplicația calculează similitudinea cosinus între întrebare și toate fragmentele din baza de date:
    $$\text{similitudine} = \frac{A \cdot B}{\|A\| \|B\|}$$
*   Fragmentele cu cel mai mare scor ($>0.3$) sunt trimise către `gemini-2.5-flash` în mod securizat ca context pentru a asigura un răspuns documentat și precis.

### 3. Rularea în Fundal (Multithreading)
De deoarece indexarea a peste 100 de cărți PDF de sute de pagini poate dura mult timp, scanarea folderului `documente/` se realizează pe un **thread de fundal** (`threading.Thread`) securizat. Utilizatorul poate folosi în continuare chat-ul sau chestionarele în timp ce aplicația indexează cărțile în background. Statusul este afișat în sidebar (ex: `Indexare 5/113: CKA_Guide.pdf`).

### 4. Limitarea de Cotă (Rate Limiting)
Gemini Free Tier permite maximum 1000 de cereri de embeddings pe zi. Pentru a preveni erorile de tip `429 RESOURCE_EXHAUSTED` la indexarea bibliotecilor mari, funcția `get_embedding` din `vector_store.py` are implementat un mecanism de **Retry cu Exponential Backoff** (așteaptă 15 secunde, apoi 30, apoi 45 la erori de cotă înainte de a reîncerca).

---

## 🛠️ Ghid de Debugging & Rezolvare Probleme

### Problema: Erori de tip `bad interpreter` la pornire
Apare atunci când folderul proiectului este redenumit sau mutat (de exemplu, din `/Users/sebastian/AI-work/` în `/Users/sebastian/AI-work/devops-helper/`), stricând legăturile absolute din mediul virtual.
*   **Simptom**: Rularea `.venv/bin/pip` sau `.venv/bin/streamlit` dă eroarea `bad interpreter: /path/to/old/python: no such file or directory`.
*   **Rezolvare**: Rulează următorul script Python într-un terminal pentru a rescrie căile din executabilele din `.venv/bin/`:
    ```python
    import os
    bin_dir = "/Users/sebastian/AI-work/devops-helper/.venv/bin"
    old_path = "/Users/sebastian/AI-work/.venv"
    new_path = "/Users/sebastian/AI-work/devops-helper/.venv"
    for filename in os.listdir(bin_dir):
        filepath = os.path.join(bin_dir, filename)
        if os.path.isfile(filepath) and not os.path.islink(filepath):
            try:
                with open(filepath, 'rb') as f: content = f.read()
                if old_path.encode() in content:
                    with open(filepath, 'wb') as f: f.write(content.replace(old_path.encode(), new_path.encode()))
                    print(f"Fixed: {filename}")
            except: pass
    ```

---

## ☁️ Ghid de Găzduire în AWS (Free Tier)

Când dorești să muți aplicația pe un server AWS permanent și gratuit:

### Pasul 1: Lansarea instanței EC2
1. Intră în AWS Console și mergi la **EC2**.
2. Lansează o instanță nouă folosind **Amazon Machine Image (AMI) Ubuntu 24.04 LTS**.
3. Alege tipul de instanță **`t2.micro`** (sau `t3.micro` în regiunile suportate), inclusă în AWS Free Tier (750 ore gratuite pe lună).
4. La Security Groups, permite traficul pe portul **`22` (SSH)** de pe IP-ul tău și adaugă o regulă nouă pentru a permite accesul pe portul **`8501` (Streamlit)** (sau poți folosi portul standard `80` dacă pui Nginx în față).

### Pasul 2: Configurarea sistemului pe server
Conectează-te prin SSH la instanță și rulează următoarele comenzi:
```bash
# Actualizare pachete
sudo apt update && sudo apt upgrade -y

# Instalare Python și pip
sudo apt install python3-pip python3-venv git -y

# Clonează proiectul pe server
git clone <URL_REPOZITORIU_TAU> devops-helper
cd devops-helper

# Creează mediul virtual și instalează dependențele
python3 -m venv .venv
source .venv/bin/activate
pip install streamlit google-genai numpy pypdf python-dotenv
```

### Pasul 3: Configurarea fișierului de mediu
Creează fișierul `.env` pe server:
```bash
nano .env
```
Adaugă cheia ta API:
```env
GOOGLE_API_KEY=cheia_ta_gemini_api_aici
```

### Pasul 4: Rularea permanentă ca Serviciu de Sistem (Systemd)
Pentru ca aplicația să ruleze permanent în fundal și să repornească automat dacă serverul pică, creează un serviciu systemd:
```bash
sudo nano /etc/systemd/system/devops-hub.service
```
Adaugă următoarea configurație:
```ini
[Unit]
Description=Streamlit Cloud & DevOps Career Hub
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/devops-helper
ExecStart=/home/ubuntu/devops-helper/.venv/bin/streamlit run app.py --server.port 8501 --server.address 0.0.0.0
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```
Salvează și rulează comenzile de pornire:
```bash
# Reîncarcă serviciile
sudo systemctl daemon-reload

# Pornește serviciul aplicației
sudo systemctl start devops-hub

# Activează pornirea automată la reboot
sudo systemctl enable devops-hub
```
Verifică starea rulării:
```bash
sudo systemctl status devops-hub
```
Acum poți accesa aplicația în browser la adresa IP publică a instanței tale EC2: `http://<IP_PUBLIC_AWS>:8501`.

---

## 🐳 Rulare cu Docker (Mac, Windows, Linux)

Dacă dorești să rulezi aplicația rapid pe orice computer, fără a te preocupa de versiunea de Python instalată sau de dependențe, poți folosi Docker și Docker Compose:

### Prerechizite
Instalează [Docker Desktop](https://www.docker.com/products/docker-desktop/) pe computerul tău (disponibil pentru Windows, Mac și Linux).

### Pași de rulare:
1. Asigură-te că ai creat fișierul `.env` în folderul proiectului (dacă nu există deja) și ai adăugat cheia ta Gemini:
   ```env
   GOOGLE_API_KEY=cheia_ta_gemini_aici
   ```
2. Pornește aplicația utilizând Docker Compose:
   ```bash
   docker compose up --build -d
   ```
3. Deschide browserul la adresa: [http://localhost:8501](http://localhost:8501).

Aplicația va citi și salva baza de date `devops_hub.db`, documentele din `documente/` și proiectele din `invatare/` direct pe computerul tău gazdă, astfel încât datele tale nu se pierd la repornirea sau ștergerea containerului.

Pentru a opri aplicația:
```bash
docker compose down
```

