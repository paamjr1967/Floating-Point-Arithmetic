-- Register once per server after deploying the compiled library.
-- On Unix change both library names to fpa_mysql.so.
CREATE FUNCTION fp_eval RETURNS STRING SONAME 'fpa_mysql.dll';
CREATE AGGREGATE FUNCTION fp_reduce RETURNS STRING SONAME 'fpa_mysql.dll';
