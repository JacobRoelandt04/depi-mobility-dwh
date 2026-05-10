import os
import json
from groq import Groq
from dotenv import load_dotenv
from sqlalchemy import text
#load_dotenv(r"c:\HoGent\Jaar3\Sem2\DEP\data-engineering-project-i-2025-2026-dep-g07\.env",override=True # voor lid1's gebruik
load_dotenv('../../.env')

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

def bepaal_intentie(tekst: str) -> dict:
    # analyseert tekst en haalt intentie op via GROQ
    #returnt  dict met: model, locatie en dagen

    prompt = f"""
    Analyseer deze vraag en geef ENKEL een JSON terug, geen uitleg:

    Vraag: "{tekst}"

    Geef terug:
    {{
        "model": "fietsers" of "temperatuur" of "bluebike",
        "locatie": "naam van de locatie/telpaal/station",
        "dagen": getal tussen 1 en 7
    }}

    Regels:
    - "fietsers" als het over fietstellingen/telpaal gaat
    - "temperatuur" als het over weer/temperatuur gaat
    - "bluebike" als het over blue-bike/fietsen uitleen gaat
    - "dagen" = hoeveel dagen vooruit (standaard 1 als niet vermeld)
    - Geef ENKEL de JSON terug, geen uitleg
    """

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": prompt}],
        temperature=0 #consistent mogelijk
    )

    resultaat = response.choices[0].message.content.strip()

    try:
        intentie = json.loads(resultaat)
        # Zorg dat dagen tussen 1 en 7 blijft
        intentie["dagen"] = max(1, min(7, intentie.get("dagen", 1)))
        return intentie
    except json.JSONDecodeError:
        return {"model": None, "locatie": None, "dagen": 1}


if __name__ == "__main__":
    #test
    vragen = [
        "Geef de voorspelling voor het aantal fietsers aan telpaal Kruisem - Lange Aststraat voor de volgende 2 dagen",
    "Wat is de weersvoorspelling voor de volgende 3 dagen in Melle?",
    "Hoeveel blue bikes zijn er morgen beschikbaar aan Mechelen Station?"
    ]

    for vraag in vragen:
        print(f"\nVraag: {vraag}")
        print(f"Intentie: {bepaal_intentie(vraag)}")
