import streamlit as st
import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from speech import luister
from intent import bepaal_intentie
from models.model_fietsers import voorspel_fietsers
from models.model_temperatuur import voorspel_temperatuur
from models.model_bluebike import voorspel_bluebike
from db import get_engine, get_telpalen, get_weerstations, get_bluebike_stations

from difflib import get_close_matches #beter matches voor zoals hoofdletters en zo streepjes enzo

from bluebike_forecaster_class import BlueBikeForecaster #classe van analyse bluebikes


#state
if "intentie" not in st.session_state:  #streamlit herlaad volledige pagina bij elk interractie (knop klik enzo) dus dan alle vars gereset
    st.session_state.intentie = None  #session_state ==> geheugen dat streamlit bijhoudt tussen herladingen (eerste keer op NONE  want intentie bestaat niet)
if "tekst" not in st.session_state:
    st.session_state.tekst = ""  #zelfde voor tekst eerste keer lege string




def beste_match(locatie: str, opties: list) -> int:
    """Zoekt de beste match voor een locatienaam."""
    if not locatie:
        return 0  #geen locatie geef eerste optie terug
    
    # Eerst exacte match proberen (hoofdletterongevoelig)
    locatie_lower = locatie.lower()
    for i, optie in enumerate(opties):
        if locatie_lower == optie.lower():  #vergelijkt alles in kleine letters
            return i
    
    # Dan fuzzy match
    matches = get_close_matches(locatie.lower(),  #vergelijkt hoe gelijkaardig de strings zijn
                                [o.lower() for o in opties], 
                                n=1, cutoff=0.3)  # cutoff laag = toleranter  #30% is al genoeg (laag voor tekens enzo)
    if matches:
        return [o.lower() for o in opties].index(matches[0])    #vooral voor: "kruisem lange aststraat" → matcht met "kruisem - lange aststraat"
    
    # Dan gedeeltelijke match (woorden vergelijken)
    woorden = set(locatie_lower.split())
    beste_score = 0
    beste_index = 0
    for i, optie in enumerate(opties): #enumerate geeft ook zo de index die getallen (weet index en waarde)
        optie_woorden = set(optie.lower().split())
        score = len(woorden & optie_woorden)  # gemeenschappelijke woorden
        if score > beste_score:
            beste_score = score
            beste_index = i
    
    return beste_index  #splitst beide strigns in losse woorden en tel hvl overlappen





#dashbord config
st.set_page_config(page_title="DEP Mobiliteitsdashboard", page_icon=":)", layout="centered")

st.title("DEP Mobiliteitsdashboard")
st.write("Stel een vraag via de microfoon of typ je vraag hieronder.")


#input via tekst of microfoon
col1, col2 = st.columns([3, 1])

with col1:
    tekst_input = st.text_input("Typ je vraag:", placeholder="bv. Geef de voorspelling voor fietsers aan Kruisem - Lange Aststraat voor de volgende 2 dagen")

with col2:
    st.write("")
    st.write("")
    spraak_knop = st.button("Spreek")

#spraak input
if spraak_knop:
    with st.spinner("luisteren ..."):
        tekst_input = luister()
    st.info(f"Transcript: {tekst_input}")

#verwerken
if tekst_input:
    st.session_state.tekst = tekst_input
    with st.spinner("Intentie bepalen via GROQ"):
        st.session_state.intentie = bepaal_intentie(tekst_input)

if st.session_state.intentie:
    intentie = st.session_state.intentie
    
    st.write("---")
    st.subheader("Gedetecteerde intentie")
    col1, col2, col3 = st.columns(3)
    col1.metric("Model", intentie.get("model", "?"))
    col2.metric("Locatie", intentie.get("locatie", "?"))
    col3.metric("Dagen", intentie.get("dagen", 1))

    model = intentie.get("model")
    locatie = intentie.get("locatie")
    dagen = max(1, min(7, intentie.get("dagen", 1))) #max 7

    st.write("---")
    st.subheader("voorspelling")


    if model == "fietsers":
        opties = get_telpalen()
        # Selecteer automatisch de dichtstbijzijnde naam
        default = 0
        if locatie:
            # Zoek beste match
            default = beste_match(locatie, opties)
        locatie = st.selectbox("Bevestig telpaal:", opties, index=default)

        #knop voor confirm
        if st.button("Bereken voorspelling"):
            with st.spinner("Model berekent voorspelling..."):
                try:
                    df = voorspel_fietsers(locatie, dagen)
                    st.success(f"Voorspelling fietsers voor **{locatie}**")
                    st.dataframe(df, use_container_width=True)
                    st.bar_chart(df.set_index("datum")["voorspelling_fietsers"])
                except ValueError as e:
                    st.error(f"{e}")


    elif model == "temperatuur":
        from models.model_temperatuur import BESCHIKBARE_STATIONS
        default = beste_match(locatie, BESCHIKBARE_STATIONS)
        locatie = st.selectbox("Bevestig weerstation:", BESCHIKBARE_STATIONS, index=default)

        if st.button("Bereken voorspelling"):
            with st.spinner("Model berekent voorspelling..."):
                try:
                    df = voorspel_temperatuur(locatie, dagen)
                    st.success(f"Voorspelling temperatuur voor **{locatie}**")
                    st.dataframe(df, use_container_width=True)
                    st.line_chart(df.set_index("datum")["voorspelling_temperatuur"])
                except Exception as e:
                    st.error(f"{e}")

    elif model == "bluebike":
        opties = get_bluebike_stations()
        default = beste_match(locatie, opties)
        locatie = st.selectbox("Bevestig blue bike station:", opties, index=default)

        if st.button("Bereken voorspelling"):
            with st.spinner("Model berekent voorspelling..."):
                try:
                    df = voorspel_bluebike(locatie, dagen)
                    st.success("Voorspelling blue bikes voor **{locatie}**")
                    st.dataframe(df, use_container_width=True)
                    st.bar_chart(df.set_index("datum")["voorspelling_bluebikes"])
                except Exception as e:
                    st.error(f"{e}")
            

    else:
        st.error("Intentie niet herkend. Probeer opnieuw.")