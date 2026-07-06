# Ghid Rapid DevOps: Kubernetes, Linux, Terraform & AI Interview

Acest ghid scurt este conceput pentru a oferi o referință rapidă și puncte cheie pentru un expert DevOps, acoperind subiecte esențiale și pregătirea pentru interviuri.

---

**Cele mai importante 5 comenzi**

1.  `kubectl get pods -A` - Listează toate pod-urile din toate namespace-urile Kubernetes pentru o vedere de ansamblu.
2.  `ssh user@host` - Conectare sigură la un server Linux la distanță.
3.  `terraform plan` - Generează și arată un plan de execuție pentru modificările infrastructurii.
4.  `git status` - Afișează starea curentă a depozitului Git local.
5.  `docker ps` - Listează toate containerele Docker care rulează pe sistem.

---

## 1. Kubernetes

**Exemple rapide:**
*   `kubectl apply -f deployment.yaml` - Desfășoară o aplicație conform fișierului YAML.
*   `kubectl logs <pod-name>` - Afișează log-urile unui pod specific.
*   `kubectl describe pod <pod-name>` - Oferă detalii complete despre un pod (evenimente, stări).

**Tips & Best Practices:**
*   **Imutabilitate:** Tratează infrastructura și containerele ca imutabile (reconstruiește, nu modifica).
*   **Health Checks:** Configurează `livenessProbe` și `readinessProbe` pentru pod-uri.
*   **Namespaces:** Organizează resursele și echipele în namespace-uri logice.
*   **GitOps:** Folosește Git ca sursă unică de adevăr pentru configurația Kubernetes.

**Troubleshooting rapid:**
1.  **Pod Pending/CrashLoopBackOff:** `kubectl describe pod <pod-name>` pentru a vedea evenimente și erori.
2.  **Serviciu inaccesibil:** Verifică `kubectl get svc`, `kubectl get ep` și regulile de rețea/firewall.
3.  **Resurse insuficiente:** `kubectl top node` și `kubectl top pod` pentru a identifica consumul.

## 2. Linux

**Exemple rapide:**
*   `systemctl status <service>` - Verifică starea unui serviciu `systemd`.
*   `ps aux | grep <process>` - Găsește procese specifice.
*   `df -h` - Afișează utilizarea discului într-un format lizibil.
*   `du -sh /path/to/dir` - Calculează dimensiunea unui director.

**Tips & Best Practices:**
*   **SSH Keys:** Folosește autentificare bazată pe chei SSH, nu parole.
*   **Log Management:** Monitorizează log-urile (`journalctl`, `/var/log/`).
*   **Permisiuni:** Înțelege și aplică corect `chmod` și `chown`.
*   **Automation:** Scriptează sarcini repetitive cu `bash` sau `Python`.

**Troubleshooting rapid:**
1.  **Utilizare CPU/RAM mare:** `top` sau `htop` pentru a identifica procesele consumatoare.
2.  **Serviciu oprit:** `systemctl status <service>` și `journalctl -u <service>` pentru log-uri.
3.  **Spațiu pe disc:** `df -h` și `du -sh *` în directoare mari.

## 3. Terraform

**Exemple rapide:**
*   `terraform init` - Inițializează un director Terraform (descarcă provideri).
*   `terraform apply` - Aplică modificările definite în fișierele de configurare.
*   `terraform destroy` - Șterge infrastructura gestionată de Terraform.

**Tips & Best Practices:**
*   **State Management:** Folosește un backend de stare la distanță (S3, Azure Storage, GCS) pentru a preveni coruperea și a permite colaborarea.
*   **Modules:** Modularizează configurația pentru reutilizabilitate și mentenabilitate.
*   **Variables:** Folosește variabile pentru a parametra configurațiile și a le face mai flexibile.
*   **Version Control:** Gestionează toate fișierele Terraform în Git.

**Troubleshooting rapid:**
1.  **Erori la `terraform plan`:** Verifică sintaxa (`terraform validate`), autentificarea la cloud provider.
2.  **Drift:** Când planul arată modificări neașteptate, compară starea reală cu fișierul de stare și codul.
3.  **Blocaj de stare:** Curăță blocajele de stare manual în backend-ul de stare (cu precauție!) sau rulează `terraform force-unlock`.

## 4. AI Interview Draft (Schită Interviu AI)

**Întrebări cheie la care să te aștepți:**
*   **Ce este DevOps pentru tine?** (Filozofie, colaborare, automatizare, ciclu continuu de livrare).
*   **Cum implementezi CI/CD?** (Exemple de tool-uri: Jenkins, GitLab CI, GitHub Actions; etape: build, test, deploy).
*   **Diferența dintre DevOps și SRE?** (DevOps este o cultură/filozofie, SRE este o implementare specifică a principiilor DevOps, cu focus pe fiabilitate și automatizare).
*   **Ce înseamnă Observabilitate?** (Colecția de metrici, log-uri, trace-uri pentru a înțelege starea sistemului).
*   **Cum asiguri securitatea în ciclul DevOps?** (Shift-left security, scanări de vulnerabilități, managementul secretelor, controlul accesului).
*   **Ai lucrat cu microservicii? Care sunt provocările?** (Managementul dependențelor, distribuție, monitorizare, consistența datelor).

**Cum să răspunzi - Puncte cheie:**
*   **Fii specific:** Folosește exemple din experiența ta (`"Am folosit X pentru a rezolva Y, rezultând Z"`).
*   **Demonstrează înțelegere profundă:** Nu doar nume de tool-uri, ci și de ce și cum le-ai folosit.
*   **Focus pe valoare:** Explică cum abordările tale aduc valoare (timp redus de lansare, stabilitate îmbunătățită, costuri reduse).
*   **Soft Skills:** Colaborare, comunicare, rezolvare de probleme, învățare continuă.

**Pregătire:**
*   **Revizuiește conceptele:** CI/CD, IaC, Cloud-Native, Containere, Orchestrare, Monitorizare.
*   **Gândește-te la scenarii:** Cum ai gestiona un rollout eșuat? Cum ai scala o aplicație? Cum ai aborda o problemă de performanță?
*   **Fii pregătit pentru întrebări comportamentale:** `"Povestește-mi despre o provocare tehnică și cum ai depășit-o."`

---
Acest handbook este un punct de plecare rapid. Adâncește-ți cunoștințele și exersează constant pentru a deveni un expert DevOps veritabil. Succes!