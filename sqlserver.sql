-- SQL Server with Python Machine Learning Services, in a fresh database.
-- Install the project modules, pandas and gmpy2 in the external runtime first.
-- The procedure reads a dedicated staging table. Use quoted decimal or 0x text.
CREATE TABLE dbo.fpa_input (
    job_id varchar(80) NOT NULL,
    fmt varchar(10) NOT NULL CHECK(fmt IN ('binary16','binary32','binary64','binary128','binary256','decimal32','decimal64','decimal128')),
    op varchar(20) NOT NULL,
    x varchar(4000) NULL,
    y varchar(4000) NULL
);
GO
CREATE PROCEDURE dbo.fpa_run
AS
BEGIN
    SET NOCOUNT ON;
    EXEC sys.sp_execute_external_script
        @language = N'Python',
        @script = N'from fpa_db import frame
OutputDataSet = frame(InputDataSet)',
        @input_data_1 = N'SELECT job_id, fmt, op, x, y FROM dbo.fpa_input'
    WITH RESULT SETS ((job_id varchar(80), value_text varchar(4000), word_hex varchar(66)));
END;
GO
-- Example jobs. The repeated avg job tests NULL exclusion.
INSERT INTO dbo.fpa_input (job_id,fmt,op,x,y) VALUES
('binary16_cast', 'binary16', 'cast', '1.25', NULL),
('binary16_add', 'binary16', 'add', '0.1', '0.2'),
('binary16_sqrt', 'binary16', 'sqrt', '2', NULL),
('binary16_pi', 'binary16', 'pi', '0', NULL),
('binary16_avg', 'binary16', 'avg', '1', NULL),
('binary16_avg', 'binary16', 'avg', '3', NULL),
('binary16_avg', 'binary16', 'avg', NULL, NULL),
('binary32_cast', 'binary32', 'cast', '1.25', NULL),
('binary32_add', 'binary32', 'add', '0.1', '0.2'),
('binary32_sqrt', 'binary32', 'sqrt', '2', NULL),
('binary32_pi', 'binary32', 'pi', '0', NULL),
('binary32_avg', 'binary32', 'avg', '1', NULL),
('binary32_avg', 'binary32', 'avg', '3', NULL),
('binary32_avg', 'binary32', 'avg', NULL, NULL),
('binary64_cast', 'binary64', 'cast', '1.25', NULL),
('binary64_add', 'binary64', 'add', '0.1', '0.2'),
('binary64_sqrt', 'binary64', 'sqrt', '2', NULL),
('binary64_pi', 'binary64', 'pi', '0', NULL),
('binary64_avg', 'binary64', 'avg', '1', NULL),
('binary64_avg', 'binary64', 'avg', '3', NULL),
('binary64_avg', 'binary64', 'avg', NULL, NULL),
('binary128_cast', 'binary128', 'cast', '1.25', NULL),
('binary128_add', 'binary128', 'add', '0.1', '0.2'),
('binary128_sqrt', 'binary128', 'sqrt', '2', NULL),
('binary128_pi', 'binary128', 'pi', '0', NULL),
('binary128_avg', 'binary128', 'avg', '1', NULL),
('binary128_avg', 'binary128', 'avg', '3', NULL),
('binary128_avg', 'binary128', 'avg', NULL, NULL),
('binary256_cast', 'binary256', 'cast', '1.25', NULL),
('binary256_add', 'binary256', 'add', '0.1', '0.2'),
('binary256_sqrt', 'binary256', 'sqrt', '2', NULL),
('binary256_pi', 'binary256', 'pi', '0', NULL),
('binary256_avg', 'binary256', 'avg', '1', NULL),
('binary256_avg', 'binary256', 'avg', '3', NULL),
('binary256_avg', 'binary256', 'avg', NULL, NULL),
('decimal32_cast', 'decimal32', 'cast', '1.25', NULL),
('decimal32_add', 'decimal32', 'add', '0.1', '0.2'),
('decimal32_sqrt', 'decimal32', 'sqrt', '2', NULL),
('decimal32_pi', 'decimal32', 'pi', '0', NULL),
('decimal32_avg', 'decimal32', 'avg', '1', NULL),
('decimal32_avg', 'decimal32', 'avg', '3', NULL),
('decimal32_avg', 'decimal32', 'avg', NULL, NULL),
('decimal64_cast', 'decimal64', 'cast', '1.25', NULL),
('decimal64_add', 'decimal64', 'add', '0.1', '0.2'),
('decimal64_sqrt', 'decimal64', 'sqrt', '2', NULL),
('decimal64_pi', 'decimal64', 'pi', '0', NULL),
('decimal64_avg', 'decimal64', 'avg', '1', NULL),
('decimal64_avg', 'decimal64', 'avg', '3', NULL),
('decimal64_avg', 'decimal64', 'avg', NULL, NULL),
('decimal128_cast', 'decimal128', 'cast', '1.25', NULL),
('decimal128_add', 'decimal128', 'add', '0.1', '0.2'),
('decimal128_sqrt', 'decimal128', 'sqrt', '2', NULL),
('decimal128_pi', 'decimal128', 'pi', '0', NULL),
('decimal128_avg', 'decimal128', 'avg', '1', NULL),
('decimal128_avg', 'decimal128', 'avg', '3', NULL),
('decimal128_avg', 'decimal128', 'avg', NULL, NULL);
EXEC dbo.fpa_run;
GO
