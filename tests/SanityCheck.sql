-- ------------------------------------------------------------------------------
-- DimLocation
-- ------------------------------------------------------------------------------
-- Aantal records
SELECT COUNT(DISTINCT Zipcode) AS Unieke_Postcodes 
FROM DimLocation;

-- Volledigheid (missende data)
SELECT COUNT(*) AS Onvolledige_Locaties 
FROM DimLocation 
WHERE Province IS NULL OR Municipality IS NULL;

-- Data distributie (locaties per provincie)
SELECT Province, COUNT(*) AS Aantal_Locaties 
FROM DimLocation 
GROUP BY Province 
ORDER BY Aantal_Locaties DESC;

-- +========================+
-- | ╔╗ ╦  ╦ ╦╔═╗╔╗ ╦╦╔═╔═╗ |
-- | ╠╩╗║  ║ ║║╣ ╠╩╗║╠╩╗║╣  |
-- | ╚═╝╩═╝╚═╝╚═╝╚═╝╩╩ ╩╚═╝ |
-- +========================+
-- ------------------------------------------------------------------------------
-- DimBlueBikeStation
-- ------------------------------------------------------------------------------
-- Aantal records
SELECT COUNT(*) AS Aantal_BlueBikeStations 
FROM DimBlueBikeStation;

-- Extremen
SELECT MIN(Capacity) AS Min_Capaciteit, MAX(Capacity) AS Max_Capaciteit, AVG(Capacity) AS Gemiddelde_Capaciteit 
FROM DimBlueBikeStation;

-- Integriteit (ontbrekende data)
SELECT COUNT(*) AS Stations_Zonder_Locatie 
FROM DimBlueBikeStation 
WHERE LocationKey IS NULL OR Latitude = 0 OR Longitude = 0;

-- ------------------------------------------------------------------------------
-- FactBlueBikeAvailability
-- ------------------------------------------------------------------------------
-- Logische limieten
SELECT COUNT(*) AS Foutieve_Negatieve_Metingen 
FROM FactBlueBikeAvailability 
WHERE AvailableBikes < 0 OR RentedBikes < 0 OR AvailableEBikes < 0;

-- Consistente tijdstippen
SELECT DateKey, COUNT(*) AS Aantal_Metingen 
FROM FactBlueBikeAvailability 
GROUP BY DateKey 
ORDER BY DateKey DESC 
LIMIT 5;

-- Realistische data omtrent capaciteit (klopt al niet maar dat is de shuld van de brondata)
SELECT f.BlueBikeStationKey, f.AvailableBikes, d.Capacity 
FROM FactBlueBikeAvailability f
JOIN DimBlueBikeStation d ON f.BlueBikeStationKey = d.BlueBikeStationKey
WHERE f.AvailableBikes > d.Capacity;

-- +==============+
-- | ╔╗╔╔╦╗╔╗ ╔═╗ |
-- | ║║║║║║╠╩╗╚═╗ |
-- | ╝╚╝╩ ╩╚═╝╚═╝ |
-- +==============+
-- ------------------------------------------------------------------------------
-- DimNMBSStation
-- ------------------------------------------------------------------------------
-- Aantal records
SELECT COUNT(*) AS Aantal_Gefilterde_NMBS_Stations 
FROM DimNMBSStation;

-- Dubbele stationsnamen?
SELECT StationName, COUNT(*) AS Aantal_Keer 
FROM DimNMBSStation 
GROUP BY StationName 
HAVING COUNT(*) > 1;

-- Integriteit (alle treinstations gekoppeld aan een DimLocation?)
SELECT COUNT(*) AS NMBS_Stations_Zonder_Postcode 
FROM DimNMBSStation 
WHERE LocationKey IS NULL;


-- ------------------------------------------------------------------------------
-- FactNMBSArrivals
-- ------------------------------------------------------------------------------
-- Uitschieters
SELECT MAX(ArrivalCount) AS Max_Aankomsten_Tegelijk, AVG(ArrivalCount) AS Gemiddeld_Aankomsten 
FROM FactNMBSArrivals;

-- Bevat tabel volledige duplicaten? (enkel als script manueel, kort op elkaat word uitgevoerd)
SELECT NMBSStationKey, DateKey, TimeKey, BlueBikeStationKey, COUNT(*) AS Duplicaten
FROM FactNMBSArrivals
GROUP BY NMBSStationKey, DateKey, TimeKey, BlueBikeStationKey
HAVING COUNT(*) > 1;

-- Geldigheid tijdsleutels
SELECT COUNT(*) AS Ongeldige_TijdSleutels
FROM FactNMBSArrivals
WHERE TimeKey < 0 OR TimeKey > 235959;