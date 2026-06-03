USE MonitorPreciosDB;
GO

IF OBJECT_ID('historial_precios', 'U') IS NOT NULL DROP TABLE historial_precios;
IF OBJECT_ID('productos', 'U') IS NOT NULL DROP TABLE productos;
GO

CREATE TABLE productos (
    id_producto INT IDENTITY(1,1) PRIMARY KEY,
    nombre VARCHAR(500) NOT NULL,
    tienda VARCHAR(100) NOT NULL,
    categoria VARCHAR(100),
    marca VARCHAR(100),
    url VARCHAR(700) UNIQUE,
    fecha_registro DATETIME DEFAULT GETDATE()
);
GO

CREATE TABLE historial_precios (
    id_historial INT IDENTITY(1,1) PRIMARY KEY,
    id_producto INT NOT NULL,
    precio DECIMAL(10,2) NOT NULL,
    moneda VARCHAR(20) DEFAULT 'PEN',
    fecha_extraccion DATETIME DEFAULT GETDATE(),

    CONSTRAINT FK_historial_productos
    FOREIGN KEY (id_producto) REFERENCES productos(id_producto)
);
GO