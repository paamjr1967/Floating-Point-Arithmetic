-- Oracle Database on premises with OML4Py and the embedded Python engine.
-- Use an empty schema with the OML script repository privileges.
CREATE TABLE fpa_input (
    job_id VARCHAR2(80) NOT NULL,
    fmt VARCHAR2(10) NOT NULL CHECK(fmt IN ('binary16','binary32','binary64','binary128','binary256','decimal32','decimal64','decimal128')),
    op VARCHAR2(20) NOT NULL,
    x VARCHAR2(4000),
    y VARCHAR2(4000)
);

BEGIN
  sys.pyqScriptCreate('fpa_compute_v2',
    'def fpa_compute_v2(data):
    from fpa_db import frame
    return frame(data)', FALSE, FALSE);
END;
/

INSERT ALL
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary16_cast', 'binary16', 'cast', '1.25', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary16_add', 'binary16', 'add', '0.1', '0.2')
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary16_sqrt', 'binary16', 'sqrt', '2', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary16_pi', 'binary16', 'pi', '0', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary16_avg', 'binary16', 'avg', '1', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary16_avg', 'binary16', 'avg', '3', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary16_avg', 'binary16', 'avg', NULL, NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary32_cast', 'binary32', 'cast', '1.25', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary32_add', 'binary32', 'add', '0.1', '0.2')
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary32_sqrt', 'binary32', 'sqrt', '2', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary32_pi', 'binary32', 'pi', '0', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary32_avg', 'binary32', 'avg', '1', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary32_avg', 'binary32', 'avg', '3', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary32_avg', 'binary32', 'avg', NULL, NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary64_cast', 'binary64', 'cast', '1.25', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary64_add', 'binary64', 'add', '0.1', '0.2')
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary64_sqrt', 'binary64', 'sqrt', '2', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary64_pi', 'binary64', 'pi', '0', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary64_avg', 'binary64', 'avg', '1', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary64_avg', 'binary64', 'avg', '3', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary64_avg', 'binary64', 'avg', NULL, NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary128_cast', 'binary128', 'cast', '1.25', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary128_add', 'binary128', 'add', '0.1', '0.2')
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary128_sqrt', 'binary128', 'sqrt', '2', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary128_pi', 'binary128', 'pi', '0', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary128_avg', 'binary128', 'avg', '1', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary128_avg', 'binary128', 'avg', '3', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary128_avg', 'binary128', 'avg', NULL, NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary256_cast', 'binary256', 'cast', '1.25', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary256_add', 'binary256', 'add', '0.1', '0.2')
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary256_sqrt', 'binary256', 'sqrt', '2', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary256_pi', 'binary256', 'pi', '0', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary256_avg', 'binary256', 'avg', '1', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary256_avg', 'binary256', 'avg', '3', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('binary256_avg', 'binary256', 'avg', NULL, NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal32_cast', 'decimal32', 'cast', '1.25', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal32_add', 'decimal32', 'add', '0.1', '0.2')
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal32_sqrt', 'decimal32', 'sqrt', '2', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal32_pi', 'decimal32', 'pi', '0', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal32_avg', 'decimal32', 'avg', '1', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal32_avg', 'decimal32', 'avg', '3', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal32_avg', 'decimal32', 'avg', NULL, NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal64_cast', 'decimal64', 'cast', '1.25', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal64_add', 'decimal64', 'add', '0.1', '0.2')
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal64_sqrt', 'decimal64', 'sqrt', '2', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal64_pi', 'decimal64', 'pi', '0', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal64_avg', 'decimal64', 'avg', '1', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal64_avg', 'decimal64', 'avg', '3', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal64_avg', 'decimal64', 'avg', NULL, NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal128_cast', 'decimal128', 'cast', '1.25', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal128_add', 'decimal128', 'add', '0.1', '0.2')
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal128_sqrt', 'decimal128', 'sqrt', '2', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal128_pi', 'decimal128', 'pi', '0', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal128_avg', 'decimal128', 'avg', '1', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal128_avg', 'decimal128', 'avg', '3', NULL)
    INTO fpa_input(job_id,fmt,op,x,y) VALUES ('decimal128_avg', 'decimal128', 'avg', NULL, NULL)
SELECT 1 FROM dual;
COMMIT;

SELECT * FROM TABLE(pyqTableEval(
    'FPA_INPUT',
    '{"oml_input_type":"pandas.DataFrame"}',
    '{"JOB_ID":"VARCHAR2(80)","VALUE_TEXT":"VARCHAR2(4000)","WORD_HEX":"VARCHAR2(66)"}',
    'fpa_compute_v2'
)) ORDER BY job_id;
