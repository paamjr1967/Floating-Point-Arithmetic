-- One-time setup in an empty on-premises OML4Py test schema.
CREATE VIEW FPA_PROBE_FORMATS AS
SELECT 'binary16' AS fmt FROM dual
UNION ALL
SELECT 'binary32' AS fmt FROM dual
UNION ALL
SELECT 'binary64' AS fmt FROM dual
UNION ALL
SELECT 'binary128' AS fmt FROM dual
UNION ALL
SELECT 'binary256' AS fmt FROM dual
UNION ALL
SELECT 'decimal32' AS fmt FROM dual
UNION ALL
SELECT 'decimal64' AS fmt FROM dual
UNION ALL
SELECT 'decimal128' AS fmt FROM dual;

BEGIN
  sys.pyqScriptCreate('fpa_probe_v21',
    'def fpa_probe_v21(data):
    from fpa_probe import server
    return server(data)', FALSE, FALSE);
END;
/
