--                                                 eerst dit 1
CREATE DATABASE fietsDWH;
GO

--                                                2de copy pasten
USE fietsDWH;
CREATE SCHEMA Staging;
GO
CREATE SCHEMA DWH;
GO



--                                             3de copy paste

USE fietsDWH;
GO
-- DIMENSIES

-- 1. Dimensie Tijd
CREATE TABLE DWH.DimTime (
    time_key INT IDENTITY(1,1) PRIMARY KEY,
    fullTime TIME,
    hour INT,
    minute INT,
    AM_PM VARCHAR(2),
    hour12 INT
);

-- 2. Dimensie Datum
CREATE TABLE DWH.DimDate (
    DateKey INT PRIMARY KEY, -- Vaak formaat YYYYMMDD (bijv 20240101), dus geen IDENTITY nodig
    fullDate_alternate_key DATE,
    day_of_month INT,
    english_dayname_of_week VARCHAR(20),
    dutch_dayname_of_week VARCHAR(20),
    day_of_week INT,
    day_of_week_in_month INT,
    day_of_week_in_year INT,
    day_of_quarter INT,
    day_of_year INT,
    week_of_month INT,
    week_of_quarter INT,
    week_of_year INT,
    month INT,
    english_month_name VARCHAR(20),
    dutch_month_name VARCHAR(20),
    month_of_quarter INT,
    quarter INT,
    quarter_name VARCHAR(10),
    Year INT,
    month_year VARCHAR(20),
    MMYYYY VARCHAR(10)
);

-- 3. Dimensie Weerstation
CREATE TABLE DWH.DimWeatherStation (
    WeatherStationKey INT IDENTITY(1,1) PRIMARY KEY,
    WeatherStationID VARCHAR(50),
    Name VARCHAR(100),
    Point VARCHAR(100),
    Latitude FLOAT,
    Longtitude FLOAT,
    Altitude FLOAT
);

-- 4. Dimensie BlueBike Station
CREATE TABLE DWH.DimBlueBikeStation (
    BlueBikeStationKey INT IDENTITY(1,1) PRIMARY KEY,
    Naam VARCHAR(150),
    Addres VARCHAR(255),
    Latitude FLOAT,
    Longtitude FLOAT,
    PostCode VARCHAR(20),
    Gemeente VARCHAR(100),
    Provincie VARCHAR(100)
);

-- 5. Dimensie Telpaal
CREATE TABLE DWH.DimCountingPoint (
    Counting_point_key INT IDENTITY(1,1) PRIMARY KEY,
    counting_point_id VARCHAR(50) NOT NULL,
    custom_id VARCHAR(50),
    counting_point_name VARCHAR(255),
    Latitude FLOAT,
    Longtitude FLOAT,
    First_data DATETIME,
    Granularity VARCHAR(20),
    Directional BIT,
    Direction_name_in VARCHAR(100),
    Direction_name_out VARCHAR(100),
    Domain_id VARCHAR(50),
    Domain_name VARCHAR(255),
    Description VARCHAR(MAX),
    PostalCode VARCHAR(20),
    Municipality VARCHAR(100),
    Main_municipality VARCHAR(100),
    Province VARCHAR(100)
);

-- 6. Dimensie Personeel
CREATE TABLE DWH.DimPersoneel (
    personeelKey INT IDENTITY(1,1) PRIMARY KEY,
    personeelID VARCHAR(50),
    Entiteit VARCHAR(100),
    Hoofd_Campus VARCHAR(100),
    PostCode VARCHAR(20)
);

-- 7. Dimensie Student
CREATE TABLE DWH.DimStudent (
    studentKey INT IDENTITY(1,1) PRIMARY KEY,
    RecordDate DATE, -- Kan ook verwijzen naar DimDate, maar dit mag
    ResponseID VARCHAR(50),
    Longtitude FLOAT,
    Latitude FLOAT,
    WerkPlaats VARCHAR(100),
    reistijd INT,
    reisafstand FLOAT,
    reisType VARCHAR(50),
    postCode VARCHAR(20),
    provincie VARCHAR(100),
    gemeente VARCHAR(100)
);


--                                                        4de copypaste

-- FACTTABLES



USE FietsflowDWH;
GO

-- 1. Feiten Tellingen (Fietsers)
CREATE TABLE DWH.FactCountings (
    FactKey BIGINT IDENTITY(1,1) PRIMARY KEY,
    Counting_point_key INT FOREIGN KEY REFERENCES DWH.DimCountingPoint(Counting_point_key),
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey),
    Direction_in_counts INT,
    Direction_out_counts INT,
    Total_counts INT
);

-- 2. Feiten Weer (Meteo)
CREATE TABLE DWH.FactMeteo (
    MeteoKey BIGINT IDENTITY(1,1) PRIMARY KEY,
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey),
    TimeKey INT FOREIGN KEY REFERENCES DWH.DimTime(time_key),
    WeatherStationKey INT FOREIGN KEY REFERENCES DWH.DimWeatherStation(WeatherStationKey),
    PrecipQuantity FLOAT,
    TempAVG FLOAT,
    TempMax FLOAT,
    TempMin FLOAT,
    TempGrassPt100AVG FLOAT,
    TempSoilAVG FLOAT,
    TempSoilAVG5cm FLOAT,
    TempSoilAVG10cm FLOAT,
    TempSoilAVG20cm FLOAT,
    TempSoilAVG50cm FLOAT,
    WindSpeed10m FLOAT,
    WindSpeed30m FLOAT,
    WindGustsSpeed FLOAT,
    HumidityRelShelterAvg FLOAT,
    Pressure FLOAT,
    SunDuration FLOAT,
    ShortWaveFromSkyAVG FLOAT,
    SunIntAVG FLOAT
);

-- 3. Feiten BlueBike Beschikbaarheid
CREATE TABLE DWH.FactBlueBikeBeschikbaarheid (
    BlueBikeFactKey BIGINT IDENTITY(1,1) PRIMARY KEY,
    BlueBikeStationKey INT FOREIGN KEY REFERENCES DWH.DimBlueBikeStation(BlueBikeStationKey),
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey),
    TimeKey INT FOREIGN KEY REFERENCES DWH.DimTime(time_key),
    BeschikbareFietsen INT
);

-- 4. Feiten Personeel Pendelen
CREATE TABLE DWH.FactPersoneelPendelen (
    PersoneelPendelKey BIGINT IDENTITY(1,1) PRIMARY KEY,
    PersoneelKey INT FOREIGN KEY REFERENCES DWH.DimPersoneel(personeelKey),
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey),
    isVerified BIT -- Boolean in SQL is BIT (1 of 0)
);

-- 5. Feiten Student Mobiliteit
CREATE TABLE DWH.FactStudentMobiliteit (
    StudentMobiliteitKey BIGINT IDENTITY(1,1) PRIMARY KEY,
    StudentKey INT FOREIGN KEY REFERENCES DWH.DimStudent(studentKey),
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey),
    TimeKey INT FOREIGN KEY REFERENCES DWH.DimTime(time_key),
    reisafstand FLOAT,
    reistijd INT
);