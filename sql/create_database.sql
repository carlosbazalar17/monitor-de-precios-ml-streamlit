CREATE DATABASE MonitorPreciosDB;
GO

USE MonitorPreciosDB;
GO

CREATE TABLE productos (
    id_producto INT IDENTITY(1,1) PRIMARY KEY,
    titulo VARCHAR(300) NOT NULL,
    precio DECIMAL(10,2),
    disponibilidad VARCHAR(100),
    rating VARCHAR(50),
    url VARCHAR(500) UNIQUE,
    fecha_extraccion DATETIME DEFAULT GETDATE()
);
GO