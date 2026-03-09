import pandas as pd
from sqlalchemy import create_engine

class DimLocationInterface:
    def __init__(self, host, port, user, password, database):
        connection_url = f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}"
        self.engine = create_engine(connection_url)

    def import_csv_to_db(self, csv_file_path):
        df = pd.read_csv(csv_file_path, dtype={'Postcode': str})
        df_mapped = df.rename(columns={
            'Postcode': 'Zipcode',
            'Provincie': 'Province',
            'Hoofdgemeente': 'MainMunicipality',
            'Plaatsnaam': 'Municipality'
        })

        df_to_insert = df_mapped[['Zipcode', 'Province', 'MainMunicipality', 'Municipality']]
        df_to_insert.to_sql(
            name='DimLocation', 
            con=self.engine, 
            if_exists='append',
            index=False
        )
        print(f"Succesvol {len(df_to_insert)} rijen toegevoegd aan DimLocation.")

    def get_location_keys_by_zipcodes(self, zipcode_list):
        if not zipcode_list:
            return pd.DataFrame(columns=['LocationKey', 'Zipcode'])

        zipcode_list = [str(z) for z in zipcode_list]

        placeholders = ', '.join(['%s'] * len(zipcode_list))
        query = f"SELECT LocationKey, Zipcode FROM DimLocation WHERE Zipcode IN ({placeholders})"

        result_df = pd.read_sql(
            sql=query, 
            con=self.engine, 
            params=tuple(zipcode_list)
        )
        
        return result_df

    def get_location_key_mapping(self, zipcode_list):
        """
        Handige helper-functie die een dictionary teruggeeft.
        Bv: {'1000': 2, '1020': 10} -> Makkelijker voor andere scripts om in te zoeken.
        """
        df = self.get_location_keys_by_zipcodes(zipcode_list)
        return dict(zip(df['Zipcode'], df['LocationKey']))