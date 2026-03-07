import pandas as pd
from datetime import datetime

def fill_FactCountings(engine, df_master_telpalen):
    print("start FactCountings opvullen...")


    #haal nodige keys uit dimensies: (hebben counting_point_key nodig op basis van counting_point_id (id uit csv) )
    df_dim_counting = pd.read_sql("SELECT Counting_point_key, counting_point_id FROM DimCountingPoint", engine)

    #voorbereid bron dataa
    df_fact = df_master_telpalen.copy()

    #kunnen geen negatieve waarden
    df_fact = df_fact[df_fact['totalCounts'] >= 0]

    #data in de toekomst kan ook niet
    df_fact['date_registration'] = pd.to_datetime(df_fact['date_registration'])
    vandaag = pd.to_datetime(datetime.now().date())
    df_fact = df_fact[df_fact['date_registration'] <= vandaag]

    #omzetten van datum naar datekey
    df_fact['DateKey'] = df_fact['date_registration'].dt.strftime('%Y%m%d').astype(int)

    #koppelen met dimcountingpoint om surrogaat key te krijgen
    #datatypes moeten overeenkomen voor merge
    df_fact['id'] = df_fact['id'].astype(str)
    df_dim_counting['counting_point_id'] = df_dim_counting['counting_point_id'].astype(str)

    df_fact = df_fact.merge(df_dim_counting, left_on='id', right_on='counting_point_id', how='inner')


    #hernoem kolommen naar ddl namen
    df_fact = df_fact[[
        'Counting_point_key', 
        'DateKey', 
        'directionINCounts', 
        'directionOUTCounts', 
        'totalCounts'
    ]]
    #hernoem naar ddl namen hier
    df_fact.columns = [
        'Counting_point_key', 
        'DateKey', 
        'Direction_in_counts', 
        'Direction_out_counts', 
        'Total_counts'
    ]


    #check dubbels in db
    try:
        bestaande_data = pd.read_sql("SELECT Counting_point_key, DateKey FROM FactCountings", engine)

        #voeg hulp kolom vr check
        df_fact = df_fact.merge(bestaande_data, on=['Counting_point_key', 'DateKey'], how='left', indicator=True)

        #enkel rijen die niet in db zitten (left-only):
        df_fact = df_fact[df_fact['_merge'] == 'left_only'].drop(columns=['_merge'])
    
    except Exception as e:
        print(f"Geen bestaande data gevonden of tabel is leeg: {e}")


    #wegschrijven naar db
    if not df_fact.empty:
        df_fact.to_sql('FactCountings', con=engine, if_exists='append', index=False)
        print(f"Succes: {len(df_fact)} nieuwe tellingen toegevoegd aan FactCountings.")
    else:
        print("Geen nieuwe tellingen om toe te voegen (alles is al up-to-date of ongeldig).")