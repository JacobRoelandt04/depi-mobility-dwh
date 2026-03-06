-- ==========================================
-- SCRIPT: INITIALISEER FIETSDWH VOOR SPRINT 1
-- Volledig gebaseerd op het vernieuwde, 100% Engelse sterschema
-- ==========================================

-- 1. Maak Database aan (indien nodig)
IF NOT EXISTS (SELECT * FROM sys.databases WHERE name = 'fietsDWH')
BEGIN
    CREATE DATABASE fietsDWH;
END
GO

USE fietsDWH;
GO

-- 2. Maak Schema's aan (indien nodig)
IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'Staging')
    EXEC('CREATE SCHEMA Staging');
GO
IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'DWH')
    EXEC('CREATE SCHEMA DWH');
GO

-- ==========================================
-- 3. DE SUPER-BULLDOZER: Oude tabellen weggooien
-- (Zowel oude als nieuwe namen weggooien om FK locks te voorkomen)
-- ==========================================

-- 3A. ALLE FEITENTABELLEN EERST DROPPEN (Oud én Nieuw)
IF OBJECT_ID('DWH.FactStudentMobiliteit', 'U') IS NOT NULL DROP TABLE DWH.FactStudentMobiliteit;
IF OBJECT_ID('DWH.FactStudentMobility', 'U') IS NOT NULL DROP TABLE DWH.FactStudentMobility;

IF OBJECT_ID('DWH.FactPersoneelPendelen', 'U') IS NOT NULL DROP TABLE DWH.FactPersoneelPendelen;
IF OBJECT_ID('DWH.FactBikeKilometersEmployee', 'U') IS NOT NULL DROP TABLE DWH.FactBikeKilometersEmployee;
IF OBJECT_ID('DWH.FactEmployeeTravel', 'U') IS NOT NULL DROP TABLE DWH.FactEmployeeTravel;

IF OBJECT_ID('DWH.FactBlueBikeBeschikbaarheid', 'U') IS NOT NULL DROP TABLE DWH.FactBlueBikeBeschikbaarheid;
IF OBJECT_ID('DWH.FactBlueBikeCounts', 'U') IS NOT NULL DROP TABLE DWH.FactBlueBikeCounts;
IF OBJECT_ID('DWH.FactBlueBikeAvailability', 'U') IS NOT NULL DROP TABLE DWH.FactBlueBikeAvailability;

IF OBJECT_ID('DWH.FactMeteo', 'U') IS NOT NULL DROP TABLE DWH.FactMeteo;
IF OBJECT_ID('DWH.FactCountings', 'U') IS NOT NULL DROP TABLE DWH.FactCountings;

IF OBJECT_ID('DWH.FactDepartmentHeadcount', 'U') IS NOT NULL DROP TABLE DWH.FactDepartmentHeadcount;
IF OBJECT_ID('DWH.FactDepartment', 'U') IS NOT NULL DROP TABLE DWH.FactDepartment;

IF OBJECT_ID('DWH.FactNMBSArrivals', 'U') IS NOT NULL DROP TABLE DWH.FactNMBSArrivals;

-- 3B. ALLE AFHANKELIJKE DIMENSIES DROPPEN (Oud én Nieuw)
IF OBJECT_ID('DWH.DimStudent', 'U') IS NOT NULL DROP TABLE DWH.DimStudent;
IF OBJECT_ID('DWH.DimPersoneel', 'U') IS NOT NULL DROP TABLE DWH.DimPersoneel;
IF OBJECT_ID('DWH.DimEmployee', 'U') IS NOT NULL DROP TABLE DWH.DimEmployee;
IF OBJECT_ID('DWH.DimCountingPoint', 'U') IS NOT NULL DROP TABLE DWH.DimCountingPoint;
IF OBJECT_ID('DWH.DimBlueBikeStation', 'U') IS NOT NULL DROP TABLE DWH.DimBlueBikeStation;
IF OBJECT_ID('DWH.DimNMBSStation', 'U') IS NOT NULL DROP TABLE DWH.DimNMBSStation;
IF OBJECT_ID('DWH.DimWeatherStation', 'U') IS NOT NULL DROP TABLE DWH.DimWeatherStation;
IF OBJECT_ID('DWH.DimDepartment', 'U') IS NOT NULL DROP TABLE DWH.DimDepartment;
IF OBJECT_ID('DWH.DimTransportMode', 'U') IS NOT NULL DROP TABLE DWH.DimTransportMode;
IF OBJECT_ID('DWH.DimTransport', 'U') IS NOT NULL DROP TABLE DWH.DimTransport;

-- 3C. BASIS DIMENSIES DROPPEN ALS ALLERLAATSTE
IF OBJECT_ID('DWH.DimDate', 'U') IS NOT NULL DROP TABLE DWH.DimDate;
IF OBJECT_ID('DWH.DimTime', 'U') IS NOT NULL DROP TABLE DWH.DimTime;
IF OBJECT_ID('DWH.DimLocation', 'U') IS NOT NULL DROP TABLE DWH.DimLocation;
GO

-- ==========================================
-- 4. DIMENSIES AANMAKEN (Exact volgens je XML)
-- ==========================================

CREATE TABLE DWH.DimLocation (
    LocationKey INT IDENTITY(1,1) PRIMARY KEY,
    PostalCode VARCHAR(20),
    Province VARCHAR(100),
    MainMunicipality VARCHAR(100), 
    Municipality VARCHAR(100)      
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

CREATE TABLE DWH.DimWeatherStation (
    WeatherStationKey INT IDENTITY(1,1) PRIMARY KEY,
    WeatherStationID VARCHAR(50),
    Name VARCHAR(100),
    Point VARCHAR(100),
    Latitude FLOAT,
    Longitude FLOAT,
    Altitude FLOAT
);

CREATE TABLE DWH.DimBlueBikeStation (
    BlueBikeStationKey INT IDENTITY(1,1) PRIMARY KEY,
    Name VARCHAR(150),
    Address VARCHAR(255), 
    Latitude FLOAT,
    Longitude FLOAT,
    LocationKey INT FOREIGN KEY REFERENCES DWH.DimLocation(LocationKey) 
);

CREATE TABLE DWH.DimCountingPoint (
    Counting_point_key INT IDENTITY(1,1) PRIMARY KEY,
    counting_point_id VARCHAR(50) NOT NULL,
    custom_id VARCHAR(50),
    counting_point_name VARCHAR(255),
    Latitude FLOAT,
    Longitude FLOAT,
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

CREATE TABLE DWH.DimEmployee (
    EmployeeKey INT IDENTITY(1,1) PRIMARY KEY,
    EmployeeID VARCHAR(50),
    Faculty_Department VARCHAR(100),
    Main_Campus VARCHAR(100),
    LocationKey INT FOREIGN KEY REFERENCES DWH.DimLocation(LocationKey)
);

CREATE TABLE DWH.DimStudent (
    studentKey INT IDENTITY(1,1) PRIMARY KEY,
    RecordDate DATE,
    ResponseID VARCHAR(50),
    Workplace VARCHAR(100),
    travelType VARCHAR(100),
    LocationKey INT FOREIGN KEY REFERENCES DWH.DimLocation(LocationKey) 
);

CREATE TABLE DWH.DimDepartment (
    departmentKey INT IDENTITY(1,1) PRIMARY KEY,
    departmentName VARCHAR(150)
);

CREATE TABLE DWH.DimTransport (
    transportKey INT IDENTITY(1,1) PRIMARY KEY,
    name VARCHAR(100),
    CO2perKm FLOAT
);

CREATE TABLE DWH.DimNMBSStation (
    NMBSStationKey INT IDENTITY(1,1) PRIMARY KEY,
    StationName VARCHAR(150),
    LocationKey INT FOREIGN KEY REFERENCES DWH.DimLocation(LocationKey) 
);
GO

-- ==========================================
-- 5. FEITENTABELLEN AANMAKEN (Exact volgens je XML)
-- ==========================================

CREATE TABLE DWH.FactCountings (
    FactKey BIGINT IDENTITY(1,1) PRIMARY KEY,  --er uit
    Counting_point_key INT FOREIGN KEY REFERENCES DWH.DimCountingPoint(Counting_point_key), --pk combo
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey), -- pk combo
    Direction_in_counts INT,
    Direction_out_counts INT,
    Total_counts INT
);

CREATE TABLE DWH.FactMeteo (
    MeteoKey BIGINT IDENTITY(1,1) PRIMARY KEY, --er uit
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey), -- pk combo
    TimeKey INT FOREIGN KEY REFERENCES DWH.DimTime(time_key), --er uit
    WeatherStationKey INT FOREIGN KEY REFERENCES DWH.DimWeatherStation(WeatherStationKey), --pk combo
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

CREATE TABLE DWH.FactBlueBikeAvailability (
    BlueBikeFactKey BIGINT IDENTITY(1,1) PRIMARY KEY, --er uit
    BlueBikeStationKey INT FOREIGN KEY REFERENCES DWH.DimBlueBikeStation(BlueBikeStationKey), --pk combo
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey), --pk combo
    TimeKey INT FOREIGN KEY REFERENCES DWH.DimTime(time_key), -- pk combo
    AvailableBikes INT,
    RentedBikes INT   
    --nog available e bikes enzo
);

CREATE TABLE DWH.FactEmployeeTravel (
    FactEmployeeTravelKey BIGINT IDENTITY(1,1) PRIMARY KEY, --er uit
    EmployeeKey INT FOREIGN KEY REFERENCES DWH.DimEmployee(EmployeeKey),
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey),
    transportKey INT FOREIGN KEY REFERENCES DWH.DimTransport(transportKey),
    KmAmount FLOAT 
);

CREATE TABLE DWH.FactStudentMobility (
    StudentMobilityKey BIGINT IDENTITY(1,1) PRIMARY KEY,
    StudentKey INT FOREIGN KEY REFERENCES DWH.DimStudent(studentKey),
    transportKey INT FOREIGN KEY REFERENCES DWH.DimTransport(transportKey),
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey),
    TimeKey INT FOREIGN KEY REFERENCES DWH.DimTime(time_key),
    travelDistance FLOAT,
    travelTime INT
);

CREATE TABLE DWH.FactDepartment (
    FactDepartmentKey BIGINT IDENTITY(1,1) PRIMARY KEY, -- er uit
    departmentKey INT FOREIGN KEY REFERENCES DWH.DimDepartment(departmentKey), --combo pk
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey), -- combo pk
    NumberOfEmployees INT
);

CREATE TABLE DWH.FactNMBSArrivals (
    NMBSFactKey BIGINT IDENTITY(1,1) PRIMARY KEY, -- er uit
    NMBSStationKey INT FOREIGN KEY REFERENCES DWH.DimNMBSStation(NMBSStationKey), --combo pk
    DateKey INT FOREIGN KEY REFERENCES DWH.DimDate(DateKey), -- combo pk
    TimeKey INT FOREIGN KEY REFERENCES DWH.DimTime(time_key), -- combo pk
    TrainArrival INT 
    --bluebike station key
);
GO