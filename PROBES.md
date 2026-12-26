# Precision, time and memory of the SQL Server and Oracle adapters

Version 2.1.0 includes separate local and connected tests. Only the local
test has been executed in the recorded environment. No database instance
with the required Python runtime was available. The offline results do
not predict SQL Server or Oracle performance.

## Local check

Use Python 3.12 with requirements.txt, pandas and python-flint. Run in the
repository root. The recorded Windows x64 run used CPython 3.12.14, pandas
3.0.1, gmpy2 2.3.2 and python-flint 0.9.0 on an Intel Core i5-12600HX.

```sh
python test_adapters.py
python test_probe.py
python verify_probe.py offline > local.csv
```

The first test reads the 40 example jobs in each installation script.
The second exercises the worker and rejects duplicate or missing jobs,
wrong words, damaged text and invalid timing data. The last command starts
one fresh process per format. It measures fpa_db.frame with the input
DataFrame already allocated. The reported time includes conversion, arithmetic,
serialization and output DataFrame construction. It excludes startup, imports
and client verification. The benchmark retains the last batch for verification.

### Recorded local measurements

All 1,376 jobs passed. Each time is the median of seven batches of 172 jobs
after one warm-up. RSS is resident memory in MiB, measured before warm-up
and after the last batch. Peak covers the process lifetime, including Python,
pandas, libraries and their shared pages. Memory values are process totals.

|Format|Matches|Max error bound (ULP)|Batch (ms)|RSS before|RSS after|Peak|
|---|---:|---:|---:|---:|---:|---:|
|binary16|172|0.500000|4.753|68.02|68.66|69.57|
|binary32|172|0.500000|4.957|69.18|69.82|70.19|
|binary64|172|0.500000|5.293|68.32|68.96|69.64|
|binary128|172|0.500000|5.682|68.05|68.70|69.58|
|binary256|172|0.500000|6.125|68.36|69.00|69.84|
|decimal32|172|0.496096|6.481|68.06|68.66|69.87|
|decimal64|172|0.493894|6.851|68.21|68.83|69.66|
|decimal128|172|0.497757|8.069|69.06|69.65|69.87|

The nine operands are 0.01, 0.1, 0.3, 0.5, 0.9, 1.25, 2.5, 3.75 and
5.125. Each format has 36 basic arithmetic jobs with 0.75 as the second
operand, 127 real function jobs and nine constants. Inverse sine and cosine
skip inputs above one. The second argument is 0.75 for atan2 and 1.25 for pow.
See fpa_probe.jobs for the full list.

The client rounds input decimals to the target grid using fractions. It then
computes exact rational results or 640-bit Arb intervals. Both endpoints must
round to one target value. The returned hexadecimal word and parsed decimal
text must both give this value. Error bounds use local spacing, with nearest
ties to even. The table rounds the bounds to six decimal places. These are
finite examples. They cannot establish correct rounding for every input.

## Direct execution in a test database

The live modes have no offline fallback. Install fpa.py, fpa_sql.py,
fpa_db.py, fpa_probe.py and bench.py in the external Python environment
with pandas and gmpy2. The worker reads Windows working set counters or
Linux /proc/self/status. The client additionally needs python-flint and
the appropriate database driver. Use administrator-approved test instances.
See [database prerequisites](DATABASES.md). The probes use a dedicated list
of eight format names and do not read or change application data. Each
worker builds the fixed inputs and calls the same frame function as the
application. The probes do not test the application's staging table.

* **SQL Server** requires configured Python Machine Learning Services.
  Install pyodbc on the client and set FPA_ODBC to the test ODBC connection
  string, preferably with integrated authentication. The client executes
  probe_sqlserver.sql via sp_execute_external_script.
* **Oracle Database** requires on-premises OML4Py embedded execution.
  In a dedicated empty schema run probe_oracle_setup.sql once in script
  mode to create a view and private Python script. Install oracledb on the
  client. Supply FPA_ORACLE_DSN, FPA_ORACLE_USER and FPA_ORACLE_PASSWORD
  through the process environment using a local secret manager. The query
  in probe_oracle.sql uses pyqTableEval. Run it through the driver.

```sh
python verify_probe.py sqlserver > sqlserver-results.csv
python verify_probe.py oracle > oracle-results.csv
```

A connection or validation failure stops the run. Check exit status before
using a CSV. Each successful live run audits eight complete query results
including warm-up. Each query returns the final batch per format. Jobs
are checked by format and ID regardless of result order. Later formats may
reuse a worker. The driver records the following quantities.

* batch_ns gives the median of the seven worker medians for each format.
  rss_before_B and rss_after_B give median resident bytes. peak_B gives
  the largest lifetime peak observed. worker_count counts distinct process
  IDs seen in the seven queries. Peak values can include earlier formats.
* all_formats_query_ns gives the median wall time for executing and fetching
  the full query, excluding connection setup, warm-up and verification.
  It includes transport and all worker repetitions. The same value appears
  on every row. Do not add it across formats.
* session_start_B and session_end_B describe the whole session before and
  after the eight queries. SQL Server uses
  [memory_usage](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-exec-sessions-transact-sql)
  in 8 KiB pages. Oracle uses session PGA memory in bytes from V$MYSTAT
  and V$STATNAME. These counters have different scopes. They do not measure
  peak engine memory. Missing counters leave blank fields and a permissions
  error is reported on standard error. Offline session and query fields
  remain empty. Never sum session and worker memory as a total.
