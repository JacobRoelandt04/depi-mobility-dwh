-- ==========================================
-- SCRIPT: INITIALISEER FIETSDWH VANAF NUL
-- Doel: Volledige creatie van de database, schema's en tabellen inclusief DimLocation.
-- ==========================================

-- 1. Maak de Database aan (als deze nog niet bestaat)
IF NOT EXISTS (SELECT * FROM sys.databases WHERE name = 'fietsDWH')
BEGIN
    CREATE DATABASE fietsDWH;
END
GO

-- Activeer de nieuwe database
USE fietsDWH;
GO

-- 2. Maak Schema's aan (als deze nog niet bestaan)
IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'Staging')
    EXEC('CREATE SCHEMA Staging');
GO
IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'DWH')
    EXEC('CREATE SCHEMA DWH');
GO

-- ==========================================
-- 3. SCHOONMAAK: Gooi tabellen weg als het script opnieuw gerund wordt
-- ==========================================
-- Feiten (Hebben Foreign Keys, dus moeten eerst weg)
IF OBJECT_ID('DWH.FactStudentMobiliteit', 'U') IS NOT NULL DROP TABLE DWH.FactStudentMobiliteit;
IF OBJECT_ID('DWH.FactPersoneelPendelen', 'U') IS NOT NULL DROP TABLE DWH.FactPersoneelPendelen;
IF OBJECT_ID('DWH.FactBlueBikeBeschikbaarheid', 'U') IS NOT NULL DROP TABLE DWH.FactBlueBikeBeschikbaarheid; 
IF OBJECT_ID('DWH.FactBlueBikeCounts', 'U') IS NOT NULL DROP TABLE DWH.FactBlueBikeCounts; 
IF OBJECT_ID('DWH.FactMeteo', 'U') IS NOT NULL DROP TABLE DWH.FactMeteo;
IF OBJECT_ID('DWH.FactCountings', 'U') IS NOT NULL DROP TABLE DWH.FactCountings;
IF OBJECT_ID('DWH.FactDepartmentHeadcount', 'U') IS NOT NULL DROP TABLE DWH.FactDepartmentHeadcount;
IF OBJECT_ID('DWH.FactNMBSArrivals', 'U') IS NOT NULL DROP TABLE DWH.FactNMBSArrivals;

-- Dimensies met een LocationKey
IF OBJECT_ID('DWH.DimStudent', 'U') IS NOT NULL DROP TABLE DWH.DimStudent;
IF OBJECT_ID('DWH.DimPersoneel', 'U') IS NOT NULL DROP TABLE DWH.DimPersoneel;
IF OBJECT_ID('DWH.DimCountingPoint', 'U') IS NOT NULL DROP TABLE DWH.DimCountingPoint;
IF OBJECT_ID('DWH.DimBlueBikeStation', 'U') IS NOT NULL DROP TABLE DWH.DimBlueBikeStation;
IF OBJECT_ID('DWH.DimNMBSStation', 'U') IS NOT NULL DROP TABLE DWH.DimNMBSStation;

-- Basis Dimensies
IF OBJECT_ID('DWH.DimLocation', 'U') IS NOT NULL DROP TABLE DWH.DimLocation;
IF OBJECT_ID('DWH.DimWeatherStation', 'U') IS NOT NULL DROP TABLE DWH.DimWeatherStation;
IF OBJECT_ID('DWH.DimDate', 'U') IS NOT NULL DROP TABLE DWH.DimDate;
IF OBJECT_ID('DWH.DimTime', 'U') IS NOT NULL DROP TABLE DWH.DimTime;
IF OBJECT_ID('DWH.DimDepartment', 'U') IS NOT NULL DROP TABLE DWH.DimDepartment;
IF OBJECT_ID('DWH.DimTransportMode', 'U') IS NOT NULL DROP TABLE DWH.DimTransportMode;
GO

-- ==========================================
-- 4. FUNDERING: Maak de Dimensies aan
-- ==========================================

-- 4A. Onafhankelijke Dimensies (Hebben geen andere FK's nodig)
CREATE TABLE DWH.DimLocation (
    LocationKey INT IDENTITY(1,1) PRIMARY KEY,
    PostalCode VARCHAR(20),
    Municipality VARCHAR(100),
    MainMunicipality VARCHAR(100),
    Province VARCHAR(100)
);

CREATE TABLE DWH.DimTime (
    time_key INT IDENTITY(1,1) PRIMARY KEY,
    fullTime TIME,
    hour INT,
    minute INT,
    AM_PM VARCHAR(2),
    hour12 INT
);

CREATE TABLE DWH.DimDate (
    DateKey INT PRIMARY KEY, 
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
    MMYYYY VARCHAR(10),
    is_holiday BIT 
);

CREATE TABLE DWH.DimDepartment (
    DepartmentKey INT IDENTITY(1,1) PRIMARY KEY,
    DepartmentName VARCHAR(150)
);

CREATE TABLE DWH.DimTransportMode (
    TransportKey INT IDENTITY(1,1) PRIMARY KEY,
    Name VARCHAR(100),
    CO2perKm FLOAT,
    ValidFrom DATE, 
    ValidTo DATE,   
    IsCurrent BIT   
);

CREATE TABLE DWH.DimWeatherStation (
    WeatherStationKey INT IDENTITY(1,1) PRIMARY KEY,
    WeatherStationID VARCHAR(50),
    Name VARCHAR(100),
    Point VARCHAR(100),
    Latitude FLOAT,
    Longtitude FLOAT,
    Altitude FLOAT,
    PostCode VARCHAR(20),
    Gemeente VARCHAR(100),
    Provincie VARCHAR(100)
);

-- 4B. Afhankelijke Dimensies (Verwijzen naar DimLocation via LocationKey)
CREATE TABLE DWH.DimBlueBikeStation (
    BlueBikeStationKey INT IDENTITY(1,1) PRIMARY KEY,
    Naam VARCHAR(150),
    Addres VARCHAR(255),
    Latitude FLOAT,
    Longtitude FLOAT,
    LocationKey INT FOREIGN KEY REFERENCES DWH.DimLocation(LocationKey)
);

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
    LocationKey INT FOREIGN KEY REFERENCES DWH.DimLocation(LocationKey)
);

CREATE TABLE DWH.DimPersoneel (
    personeelKey INT IDENTITY(1,1) PRIMARY KEY,
    personeelID VARCHAR(50),
    Entiteit VARCHAR(100),
    Hoofd_Campus VARCHAR(100),
    LocationKey INT FOREIGN KEY REFERENCES DWH.DimLocation(LocationKey), 
    ValidFrom DATE, 
    ValidTo DATE,   
    IsCurrent BIT   
);

CREATE TABLE DWH.DimStudent (
    studentKey INT IDENTITY(1,1) PRIMARY KEY,
    ResponseID VARCHAR(50),
    Longtitude FLOAT,
    Latitude FLOAT,
    WerkPlaats VARCHAR(100),
    LocationKey INT FOREIGN KEY REFERENCES DWH.DimLocation(LocationKey)
);

CREATE TABLE DWH.DimNMBSStation (
    NMBSStationKey INT IDENTITY(1,1) PRIMARY KEY,
    StationNaam VARCHAR(150),
    Latitude FLOAT,
    Longtitude FLOAT,
    LocationKey INT FOREIGN KEY REFERENCES DWH.DimLocation(LocationKey)
);
GO

-- ==========================================
-- 5. HET DAK: Maak de Feitentabellen aan
-- ==========================================
CREATE TABLE DWH.FactCountings (
    FactKey BIGINT IDENTITY(1,1) PRIMARY KEY,
    Counting_point_key INT FOREIGN KEY REFERENCES DWH.DimCountingPoint(Counting_point_key),
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey),
    Direction_in_counts INT,
    Direction_out_counts INT,
    Total_counts INT
);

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

CREATE TABLE DWH.FactBlueBikeCounts (
    BlueBikeFactKey BIGINT IDENTITY(1,1) PRIMARY KEY,
    BlueBikeStationKey INT FOREIGN KEY REFERENCES DWH.DimBlueBikeStation(BlueBikeStationKey),
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey),
    TimeKey INT FOREIGN KEY REFERENCES DWH.DimTime(time_key),
    BeschikbareFietsen INT,
    OntleendeFietsen INT 
);

CREATE TABLE DWH.FactPersoneelPendelen (
    PersoneelPendelKey BIGINT IDENTITY(1,1) PRIMARY KEY,
    PersoneelKey INT FOREIGN KEY REFERENCES DWH.DimPersoneel(personeelKey),
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey),
    FietsKilometers FLOAT 
);

CREATE TABLE DWH.FactStudentMobiliteit (
    StudentMobiliteitKey BIGINT IDENTITY(1,1) PRIMARY KEY,
    StudentKey INT FOREIGN KEY REFERENCES DWH.DimStudent(studentKey),
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey),
    TimeKey INT FOREIGN KEY REFERENCES DWH.DimTime(time_key),
    TransportKey INT FOREIGN KEY REFERENCES DWH.DimTransportMode(TransportKey), 
    reisafstand FLOAT,
    reistijd INT
);

CREATE TABLE DWH.FactDepartmentHeadcount (
    HeadcountKey BIGINT IDENTITY(1,1) PRIMARY KEY,
    DepartmentKey INT FOREIGN KEY REFERENCES DWH.DimDepartment(DepartmentKey),
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey),
    AantalWerknemers INT
);

CREATE TABLE DWH.FactNMBSArrivals (
    NMBSFactKey BIGINT IDENTITY(1,1) PRIMARY KEY,
    NMBSStationKey INT FOREIGN KEY REFERENCES DWH.DimNMBSStation(NMBSStationKey),
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey),
    TimeKey INT FOREIGN KEY REFERENCES DWH.DimTime(time_key),
    AantalTreinen INT
);
GO