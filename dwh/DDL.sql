-- 1. Creëer de database en gebruik deze
CREATE DATABASE IF NOT EXISTS DWH;
USE DWH;

-- ==========================================
-- DROP TABLES (Om het script herbruikbaar te maken)
-- Zorg ervoor dat tabellen in de juiste (omgekeerde) volgorde worden verwijderd
-- ==========================================
DROP TABLE IF EXISTS FactNMBSArrivals;
DROP TABLE IF EXISTS FactDepartment;
DROP TABLE IF EXISTS FactMeteo;
DROP TABLE IF EXISTS FactCountings;
DROP TABLE IF EXISTS FactBlueBikeAvailability;
DROP TABLE IF EXISTS FactStudentMobility;
DROP TABLE IF EXISTS FactEmployeeTravel;

DROP TABLE IF EXISTS DimNMBSStation;
DROP TABLE IF EXISTS DimBlueBikeStation;
DROP TABLE IF EXISTS DimStudent;
DROP TABLE IF EXISTS DimEmployee;
DROP TABLE IF EXISTS DimCountingPoint;

DROP TABLE IF EXISTS DimLocation;
DROP TABLE IF EXISTS DimDate;
DROP TABLE IF EXISTS DimTime;
DROP TABLE IF EXISTS DimTransport;
DROP TABLE IF EXISTS DimDepartment;
DROP TABLE IF EXISTS DimWeatherStation;


-- ==========================================
-- DIMENSIES (Zonder Foreign Keys)
-- ==========================================

CREATE TABLE DimLocation (
    LocationKey INT AUTO_INCREMENT PRIMARY KEY,
    Zipcode VARCHAR(20),
    Province VARCHAR(100),
    MainMunicipality VARCHAR(100),
    Municipality VARCHAR(100)
);

CREATE TABLE DimDate (
    DateKey INT PRIMARY KEY, -- Vaak een INT in formaat YYYYMMDD
    fullDate_alternate_key DATE,
    day_of_month INT,
    english_dayname_of_week VARCHAR(50),
    dutch_dayname_of_week VARCHAR(50),
    day_of_week INT,
    day_of_week_in_month INT,
    day_of_week_in_year INT,
    day_of_quarter INT,
    day_of_year INT,
    week_of_month INT,
    week_of_quarter INT,
    week_of_year INT,
    month INT,
    english_month_name VARCHAR(50),
    dutch_month_name VARCHAR(50),
    month_of_quarter INT,
    quarter INT,
    quarter_name VARCHAR(10),
    Year INT,
    month_year VARCHAR(20),
    MMYYYY VARCHAR(10),
    is_holiday BOOLEAN
);

CREATE TABLE DimTime (
    time_key INT PRIMARY KEY, -- Vaak formaat HHMMSS of vergelijkbaar
    fullTime TIME,
    hour INT,
    minute INT,
    AM_PM VARCHAR(2),
    hour12 INT
);

CREATE TABLE DimTransport (
    transportKey INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100),
    CO2perKm DECIMAL(10, 4)
);

CREATE TABLE DimDepartment (
    departmentKey INT AUTO_INCREMENT PRIMARY KEY,
    departmentName VARCHAR(255)
);

CREATE TABLE DimWeatherStation (
    WeatherStationKey INT AUTO_INCREMENT PRIMARY KEY,
    WeatherStationID VARCHAR(50),
    Name VARCHAR(255),
    Point VARCHAR(100),
    Latitude DECIMAL(9, 6),
    Longitude DECIMAL(9, 6),
    Altitude DECIMAL(8, 2),
    LocationKey INT,
    FOREIGN KEY (LocationKey) REFERENCES DimLocation(LocationKey)
);


-- ==========================================
-- DIMENSIES (Met Foreign Keys naar bijv. DimLocation)
-- ==========================================

CREATE TABLE DimNMBSStation (
    NMBSStationKey INT PRIMARY KEY,
    StationName VARCHAR(255),
    LocationKey INT,
    FOREIGN KEY (LocationKey) REFERENCES DimLocation(LocationKey)
);

CREATE TABLE DimBlueBikeStation (
    BlueBikeStationKey INT PRIMARY KEY,
    Name VARCHAR(255),
    Address VARCHAR(255),
    Latitude DECIMAL(9, 6),
    Longitude DECIMAL(9, 6),
    Capacity INT,
    MinRate DECIMAL(10, 2),
    MinRateEbike DECIMAL(10, 2),
    LocationKey INT,
    FOREIGN KEY (LocationKey) REFERENCES DimLocation(LocationKey)
);

CREATE TABLE DimEmployee (
    EmployeeKey INT AUTO_INCREMENT PRIMARY KEY,
    EmployeeID VARCHAR(50),
    `Faculty/Departement` VARCHAR(255),
    `Main Campus` VARCHAR(255),
    LocationKey INT,
    FOREIGN KEY (LocationKey) REFERENCES DimLocation(LocationKey)
);

CREATE TABLE DimStudent (
    studentKey INT AUTO_INCREMENT PRIMARY KEY,
    `RecordDate (datekey)` INT, -- Exacte naam overgenomen uit model
    ResponseID VARCHAR(100),
    Workplace VARCHAR(255),
    travelType VARCHAR(100),
    LocationKey INT,
    FOREIGN KEY (LocationKey) REFERENCES DimLocation(LocationKey)
);

CREATE TABLE DimCountingPoint (
    Counting_point_key INT AUTO_INCREMENT PRIMARY KEY,
    counting_point_id VARCHAR(50),
    custom_id VARCHAR(50),
    counting_point_name VARCHAR(255),
    Latitude DECIMAL(9, 6),
    Longitude DECIMAL(9, 6),
    First_data DATE,
    Granularity VARCHAR(50),
    Directional BOOLEAN,
    Direction_name_in VARCHAR(100),
    Direction_name_out VARCHAR(100),
    Domain_id VARCHAR(50),
    Domain_name VARCHAR(255),
    Description TEXT,
    LocationKey INT,
    FOREIGN KEY (LocationKey) REFERENCES DimLocation(LocationKey)
);


-- ==========================================
-- FEITENTABELLEN
-- ==========================================

CREATE TABLE FactEmployeeTravel (
    EmployeeKey INT,
    DateKey INT,
    KmAmount DECIMAL(10, 2),
    transportKey INT,
    FOREIGN KEY (EmployeeKey) REFERENCES DimEmployee(EmployeeKey),
    FOREIGN KEY (DateKey) REFERENCES DimDate(DateKey),
    FOREIGN KEY (transportKey) REFERENCES DimTransport(transportKey)
);

CREATE TABLE FactStudentMobility (
    StudentKey INT,
    transportKey INT,
    DateKey INT,
    TimeKey INT,
    travelDistance DECIMAL(10, 2),
    travelTime DECIMAL(10, 2),
    FOREIGN KEY (StudentKey) REFERENCES DimStudent(studentKey),
    FOREIGN KEY (transportKey) REFERENCES DimTransport(transportKey),
    FOREIGN KEY (DateKey) REFERENCES DimDate(DateKey),
    FOREIGN KEY (TimeKey) REFERENCES DimTime(time_key)
);

CREATE TABLE FactBlueBikeAvailability (
    BlueBikeStationKey INT,
    DateKey INT,
    TimeKey INT,
    AvailableBikes INT,
    AvailableEBikes INT,
    RentedBikes INT,
    FOREIGN KEY (BlueBikeStationKey) REFERENCES DimBlueBikeStation(BlueBikeStationKey),
    FOREIGN KEY (DateKey) REFERENCES DimDate(DateKey),
    FOREIGN KEY (TimeKey) REFERENCES DimTime(time_key)
);

CREATE TABLE FactCountings (
    Counting_point_key INT,
    DateKey INT,
    Direction_in_counts INT,
    Direction_out_counts INT,
    Total_counts INT,
    FOREIGN KEY (Counting_point_key) REFERENCES DimCountingPoint(Counting_point_key),
    FOREIGN KEY (DateKey) REFERENCES DimDate(DateKey)
);

CREATE TABLE FactMeteo (
    MeteoKey INT AUTO_INCREMENT PRIMARY KEY,
    FID varchar(255),
    DateKey INT,
    WeatherStationKey INT,
    PrecipQuantity DECIMAL(8, 2),
    TempAVG DECIMAL(5, 2),
    TempMax DECIMAL(5, 2),
    TempMin DECIMAL(5, 2),
    TempGrassPt100AVG DECIMAL(5, 2),
    TempSoilAVG DECIMAL(5, 2),
    TempSoilAVG5cm DECIMAL(5, 2),
    TempSoilAVG10cm DECIMAL(5, 2),
    TempSoilAVG20cm DECIMAL(5, 2),
    TempSoilAVG50cm DECIMAL(5, 2),
    WindSpeed10m DECIMAL(8, 2),
    WindSpeed30m DECIMAL(8, 2),
    WindGustsSpeed DECIMAL(8, 2),
    HumidityRelShelterAvg DECIMAL(5, 2),
    Pressure DECIMAL(8, 2),
    SunDuration DECIMAL(8, 2),
    ShortWaveFromSkyAVG DECIMAL(8, 2),
    SunIntAVG DECIMAL(8, 2),
    FOREIGN KEY (DateKey) REFERENCES DimDate(DateKey),
    FOREIGN KEY (WeatherStationKey) REFERENCES DimWeatherStation(WeatherStationKey)
);

CREATE TABLE FactDepartment (
    departmentKey INT,
    DateKey INT,
    NumberOfEmployees INT,
    FOREIGN KEY (departmentKey) REFERENCES DimDepartment(departmentKey),
    FOREIGN KEY (DateKey) REFERENCES DimDate(DateKey)
);

CREATE TABLE FactNMBSArrivals (
    NMBSStationKey INT,
    DateKey INT,
    TimeKey INT,
    BlueBikeStationKey INT,
    ArrivalCount INT,
    FOREIGN KEY (NMBSStationKey) REFERENCES DimNMBSStation(NMBSStationKey),
    FOREIGN KEY (DateKey) REFERENCES DimDate(DateKey),
    FOREIGN KEY (TimeKey) REFERENCES DimTime(time_key),
    FOREIGN KEY (BlueBikeStationKey) REFERENCES DimBlueBikeStation(BlueBikeStationKey),
    CONSTRAINT UNIQUE_Arrival UNIQUE (NMBSStationKey, DateKey, TimeKey, BlueBikeStationKey)
);