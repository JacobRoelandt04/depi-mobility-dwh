-- ==========================================
-- SCRIPT: INITIALISEER FIETSDWH VOOR SPRINT 1
-- Aangepast naar Composite Primary Keys voor Feitentabellen
-- Vertaald naar MariaDB
-- AANGEPAST VOOR SCRIPT-INTEGRATIE (Bluebike & NMBS)
-- ==========================================

-- 1. Maak Database aan (indien nodig)
CREATE DATABASE IF NOT EXISTS DWH;
USE DWH;

-- ==========================================
-- 3. DE SUPER-BULLDOZER: Oude tabellen weggooien
-- ==========================================

-- Voorkom foreign key restrictie fouten tijdens het droppen
SET FOREIGN_KEY_CHECKS = 0;

-- 3A. ALLE FEITENTABELLEN EERST DROPPEN
DROP TABLE IF EXISTS DWH_FactStudentMobiliteit;
DROP TABLE IF EXISTS DWH_FactStudentMobility;
DROP TABLE IF EXISTS DWH_FactPersoneelPendelen;
DROP TABLE IF EXISTS DWH_FactBikeKilometersEmployee;
DROP TABLE IF EXISTS DWH_FactEmployeeTravel;
DROP TABLE IF EXISTS DWH_FactBlueBikeBeschikbaarheid;
DROP TABLE IF EXISTS DWH_FactBlueBikeCounts;
DROP TABLE IF EXISTS DWH_FactBlueBikeCount;
DROP TABLE IF EXISTS DWH_FactMeteo;
DROP TABLE IF EXISTS DWH_FactCountings;
DROP TABLE IF EXISTS DWH_FactDepartmentHeadcount;
DROP TABLE IF EXISTS DWH_FactDepartment;
DROP TABLE IF EXISTS DWH_FactNMBSArrivals;

-- 3B. ALLE AFHANKELIJKE DIMENSIES DROPPEN
DROP TABLE IF EXISTS DWH_DimStudent;
DROP TABLE IF EXISTS DWH_DimPersoneel;
DROP TABLE IF EXISTS DWH_DimEmployee;
DROP TABLE IF EXISTS DWH_DimCountingPoint;
DROP TABLE IF EXISTS DWH_DimBlueBikeStation;
DROP TABLE IF EXISTS DWH_DimNMBSStation;
DROP TABLE IF EXISTS DWH_DimWeatherStation;
DROP TABLE IF EXISTS DWH_DimDepartment;
DROP TABLE IF EXISTS DWH_DimTransportMode;
DROP TABLE IF EXISTS DWH_DimTransport;

-- 3C. BASIS DIMENSIES DROPPEN ALS ALLERLAATSTE
DROP TABLE IF EXISTS DWH_DimDate;
DROP TABLE IF EXISTS DWH_DimTime;
DROP TABLE IF EXISTS DWH_DimLocation;

-- Zet restricties weer aan
SET FOREIGN_KEY_CHECKS = 1;

-- ==========================================
-- 4. DIMENSIES AANMAKEN
-- ==========================================

CREATE TABLE DWH_DimLocation (
    LocationKey INT IDENTITY(1,1) PRIMARY KEY,
    Zipcode VARCHAR(10),
    Province VARCHAR(100)
    MainMunicipality VARCHAR(100),
    Municipality VARCHAR(100),
);

CREATE TABLE DWH_DimTime (
    time_key INT IDENTITY(1,1) PRIMARY KEY,
    fullTime TIME,
    hour INT,
    minute INT,
    AM_PM VARCHAR(2),
    hour12 INT
);

CREATE TABLE DWH_DimDate (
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
    is_holiday BOOLEAN 
);

CREATE TABLE DWH_DimWeatherStation (
    WeatherStationKey INT AUTO_INCREMENT PRIMARY KEY,
    WeatherStationID VARCHAR(50),
    Name VARCHAR(100),
    Point VARCHAR(100),
    Latitude FLOAT,
    Longitude FLOAT,
    Altitude FLOAT
);

CREATE TABLE DWH_DimBlueBikeStation (
    BlueBikeStationKey INT IDENTITY(1,1) PRIMARY KEY,
    Name VARCHAR(255) NOT NULL,
    Address VARCHAR(255),
    Latitude FLOAT
    Longitude FLOAT,
    MinRate FLOAT,
    MinRateEbike FLOAT,
    Capacity INT,
    LocationKey INT FOREIGN KEY REFERENCES DWH_DimLocation(LocationKey),
);

CREATE TABLE DWH_DimCountingPoint (
    Counting_point_key INT IDENTITY(1,1) PRIMARY KEY,
    counting_point_id VARCHAR(50) NOT NULL,
    custom_id VARCHAR(50),
    counting_point_name VARCHAR(255),
    Latitude FLOAT,
    Longitude FLOAT,
    First_data DATETIME,
    Granularity VARCHAR(20),
    Directional BOOLEAN,
    Direction_name_in VARCHAR(100),
    Direction_name_out VARCHAR(100),
    Domain_id VARCHAR(50),
    Domain_name VARCHAR(255),
    Description TEXT,
    LocationKey INT FOREIGN KEY REFERENCES DWH_DimLocation(LocationKey) 
);

CREATE TABLE DWH_DimEmployee (
    EmployeeKey INT IDENTITY(1,1) PRIMARY KEY,
    EmployeeID VARCHAR(50),
    Faculty_Department VARCHAR(100),
    Main_Campus VARCHAR(100),
    LocationKey INT FOREIGN KEY REFERENCES DWH_DimLocation(LocationKey)
);

CREATE TABLE DWH_DimStudent (
    studentKey INT IDENTITY(1,1) PRIMARY KEY,
    RecordDate DATE,
    ResponseID VARCHAR(50),
    Workplace VARCHAR(100),
    travelType VARCHAR(100),
    LocationKey INT FOREIGN KEY REFERENCES DWH_DimLocation(LocationKey)
);

CREATE TABLE DWH_DimDepartment (
    departmentKey INT IDENTITY(1,1) PRIMARY KEY,
    departmentName VARCHAR(150)
);

CREATE TABLE DWH_DimTransport (
    transportKey INT IDENTITY(1,1) PRIMARY KEY,
    name VARCHAR(100),
    CO2perKm FLOAT
);

CREATE TABLE DWH_DimNMBSStation (
    NMBSStationKey INT IDENTITY(1,1) PRIMARY KEY,
    StationName VARCHAR(150) NOT NULL,
    LocationKey INT FOREIGN KEY REFERENCES DWH_DimLocation(LocationKey)
);

-- ==========================================
-- 5. FEITENTABELLEN AANMAKEN
-- ==========================================

CREATE TABLE DWH_FactCountings (
    Counting_point_key INT,
    DateKey INT,
    Direction_in_counts INT,
    Direction_out_counts INT,
    Total_counts INT,
    PRIMARY KEY (Counting_point_key, DateKey),
    FOREIGN KEY (Counting_point_key) REFERENCES DWH_DimCountingPoint(Counting_point_key),
    FOREIGN KEY (DateKey) REFERENCES DWH_DimDate(DateKey)
);

CREATE TABLE DWH_FactMeteo (
    DateKey INT,
    WeatherStationKey INT,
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
    SunIntAVG FLOAT,
    PRIMARY KEY (DateKey, WeatherStationKey),
    FOREIGN KEY (DateKey) REFERENCES DWH_DimDate(DateKey),
    FOREIGN KEY (WeatherStationKey) REFERENCES DWH_DimWeatherStation(WeatherStationKey)
);

CREATE TABLE DWH_FactBlueBikeCount (
    FactId INT AUTO_INCREMENT PRIMARY KEY,
    StationKey VARCHAR(50) NOT NULL,
    Timestamp DATETIME NOT NULL,
    BikesAvailable INT NOT NULL,
    BikesInUse INT NOT NULL,
    CONSTRAINT FK_FactBlueBike_Station FOREIGN KEY (StationKey) REFERENCES DWH_DimBlueBikeStation(StationKey),
    CONSTRAINT UQ_FactBlueBike_Record UNIQUE (StationKey, Timestamp)
);

CREATE TABLE DWH_FactEmployeeTravel (
    EmployeeKey INT,
    DateKey INT,
    transportKey INT,
    KmAmount FLOAT,
    PRIMARY KEY (EmployeeKey, DateKey, transportKey),
    FOREIGN KEY (EmployeeKey) REFERENCES DWH_DimEmployee(EmployeeKey),
    FOREIGN KEY (DateKey) REFERENCES DWH_DimDate(DateKey),
    FOREIGN KEY (transportKey) REFERENCES DWH_DimTransport(transportKey)
);

CREATE TABLE DWH_FactStudentMobility (
    StudentKey INT,
    transportKey INT,
    DateKey INT,
    TimeKey INT,
    travelDistance FLOAT,
    travelTime INT,
    PRIMARY KEY (StudentKey, DateKey, TimeKey, transportKey),
    FOREIGN KEY (StudentKey) REFERENCES DWH_DimStudent(studentKey),
    FOREIGN KEY (transportKey) REFERENCES DWH_DimTransport(transportKey),
    FOREIGN KEY (DateKey) REFERENCES DWH_DimDate(DateKey),
    FOREIGN KEY (TimeKey) REFERENCES DWH_DimTime(time_key)
);

CREATE TABLE DWH_FactDepartment (
    departmentKey INT,
    DateKey INT,
    NumberOfEmployees INT,
    PRIMARY KEY (departmentKey, DateKey),
    FOREIGN KEY (departmentKey) REFERENCES DWH_DimDepartment(departmentKey),
    FOREIGN KEY (DateKey) REFERENCES DWH_DimDate(DateKey)
);

CREATE TABLE DWH_FactNMBSArrivals (
    FactId INT AUTO_INCREMENT PRIMARY KEY,
    StationKey VARCHAR(50) NOT NULL,
    Date VARCHAR(8) NOT NULL,
    Time VARCHAR(8) NOT NULL,
    ArrivalCount INT NOT NULL,
    CONSTRAINT FK_FactNMBS_Station FOREIGN KEY (StationKey) REFERENCES DWH_DimNMBSStation(StationKey),
    CONSTRAINT UQ_FactNMBS_Record UNIQUE (StationKey, Date, Time)
);