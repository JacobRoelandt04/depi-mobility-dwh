import pandas as pd
import numpy as np
import os
import sys
import argparse
from pyprojroot import here
from db_config import get_engine


engine = get_engine()


def load_fact_studentMobility(path:str,engine ):
    #haal data op
    df = pd.read_excel(path)

    # data opkuisen
    df = df[['Name', 'Start time', 'Vervoermiddel', 'Aantal km']]
    df = df.rename(columns={'Name': 'StudentName', 'Vervoermiddel': 'name', 'Aantal km': 'Distance', 'Start time': 'DateKey'})

    data_mapping = {
    'Fiets': 'Fiets',
    'Openbaar vervoer - trein': 'Trein',
    'Auto': 'Auto',
    'Te voet': 'Te voet',
    'Openbaar vervoer - bus': 'Bus',
    'Openbaar vervoer - tram': 'Tram',
    'Elektrische wagen': 'Elektrische wagen',
    'Elektrische fiets / step': 'Elektrische fiets / step'
    }

    df['name'] = df['name'].map(data_mapping)

    df['DateKey'] = pd.to_datetime(df['DateKey'])
    df['DateKey'] = df['DateKey'].dt.strftime('%Y%m%d')
    df['DateKey'] = df['DateKey'].astype(int)

    # lees databank
    df_students=pd.read_sql_table('DimStudent', engine, columns=['StudentKey', 'StudentName'])
    df_transport=pd.read_sql_table('DimTransport', engine,columns=['transportKey', 'name'])
    df_transport=df_transport.rename(columns={'transportKey': 'TransportKey'})

    #krijg de keys van student en transport
    df = pd.merge(df, df_students, on='StudentName', how='left')
    df = pd.merge(df, df_transport, on='name', how='left')

    # verwijder onnodige colommen
    df = df[['Distance', 'StudentKey', 'DateKey', 'TransportKey']]

    df_existing = pd.read_sql_table('FactStudentMobility',engine)

    # verwijder dubbele data
    df_merged = df.merge(df_existing, on=['StudentKey', 'DateKey', 'TransportKey', 'Distance'], how='left', indicator=True)

    df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])

    df_new=df_new.drop(columns='Id')

    # steek in databank
    df_new.to_sql('FactStudentMobility', engine, if_exists='append', index=False)


def load_dim_student(path: str, engine):
    # haal data op
    df = pd.read_excel(path)
    df = df[['Name', 'Email']]
    df = df.rename(columns={'Name': 'StudentName'})
    df = df.drop_duplicates(keep='first')

    # lees databank
    df_existing = pd.read_sql_table('DimStudent', engine, columns=[ 'StudentName', 'Email'])

    df_merged = df.merge(df_existing, on=['StudentName', 'Email'], how='left', indicator=True)

    #check dubbele
    df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])

    # insert
    df_new.to_sql('DimStudent', engine, if_exists='append', index=False)

path='../../data/vervoerStudenten.xlsx'
if __name__ == '__main__':
    load_fact_studentMobility(path,engine )
