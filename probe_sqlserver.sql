-- Single result set. Requires Machine Learning Services and the probe modules.
SET NOCOUNT ON;
EXEC sys.sp_execute_external_script
    @language = N'Python',
    @script = N'from fpa_probe import server
OutputDataSet = server(InputDataSet)',
    @input_data_1 = N'SELECT fmt FROM (VALUES (''binary16''),(''binary32''),(''binary64''),(''binary128''),(''binary256''),(''decimal32''),(''decimal64''),(''decimal128'')) AS formats(fmt)'
WITH RESULT SETS ((
    FMT varchar(10), JOB_ID varchar(80), VALUE_TEXT varchar(4000),
    WORD_HEX varchar(66), BATCH_NS varchar(32), RSS_BEFORE varchar(32),
    RSS_AFTER varchar(32), PEAK_B varchar(32), WORKER_PID varchar(32)
));
