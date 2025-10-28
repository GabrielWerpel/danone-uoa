-- SQL script to create tables for Can Weight Report data in MSSQL (Interview Template)

CREATE TABLE Can (
    CanID INT IDENTITY(1,1) PRIMARY KEY,
    LineName NVARCHAR(100) NULL
);
-- TODO:
-- Create the Product table
-- CREATE TABLE Product (...)
CREATE TABLE Product (
    ProductID INT IDENTITY(1,1) PRIMARY KEY,
    ProductName NVARCHAR(255) NOT NULL,
    ProductCode NVARCHAR(100) NULL
);
GO

-- Create the Operator table
-- CREATE TABLE Operator (...)
CREATE TABLE Operator (
    OperatorID INT IDENTITY(1,1) PRIMARY KEY,
    OperatorName NVARCHAR(255) NOT NULL
);
GO

-- Create the WeightMeasurement table with foreign keys to Can, Product, and Operator
-- CREATE TABLE WeightMeasurement (...)
CREATE TABLE WeightMeasurement (
    MeasurementID INT IDENTITY(1,1) PRIMARY KEY,
    MeasuredAtUTC DATETIME NULL,
    ProductionOrder NVARCHAR(100) NULL,
    Denomination NVARCHAR(50) NULL,
    TareWeight DECIMAL(10,2) NULL,
    NetWeight DECIMAL(10,2) NULL,
    CanID INT NOT NULL,
    ProductID INT NOT NULL,
    OperatorID INT NOT NULL,
    FOREIGN KEY (CanID) REFERENCES Can(CanID),
    FOREIGN KEY (ProductID) REFERENCES Product(ProductID),
    FOREIGN KEY (OperatorID) REFERENCES Operator(OperatorID)
);
GO
--------------------------------------------END_of_TODO_#1-----------------------------------------