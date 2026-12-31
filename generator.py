import os
import ai_helper

def genereaza_handbook(subiect, model="gemini-2.5-flash", api_key=None):
    try:
        # Folosim modelul configurat cu fallback automat în caz de supraîncărcare (503)
        prompt = f"""Actioneaza ca un expert DevOps. Fa un handbook scurt pentru: {subiect}

Structura obligatorie:
1. La început, imediat după un titlu scurt, include o secțiune intitulată exact **Cele mai importante 5 comenzi** (sau echivalent în engleză dacă subiectul e în engleză).
2. În acea secțiune, listează exact 5 comenzi (una per linie sau numerotate 1–5), cele mai critice pentru subiect, fiecare cu o explicație foarte scurtă (o linie).
3. Abia după această secțiune continuă cu restul handbook-ului (exemple, tips, troubleshooting), păstrând totul concis."""

        raspuns = ai_helper.generate_content_with_retry(
            model=model,
            contents=prompt,
            api_key=api_key,
        )

        return raspuns.text
    except Exception as e:
        return f"A aparut o eroare la generare: {e}"
