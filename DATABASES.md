# Floating-point arithmetic in SQL

All five adapters use the format names binary16, binary32, binary64, binary128,
binary256, decimal32, decimal64 and decimal128. Preserve input digits by
passing quoted text. A floating-point literal evaluated by the database first
can lose digits permanently. Decimal words use BID. Choose one format per
operation and group. The adapters use functions for arithmetic. Native +,
ORDER BY, comparisons and aggregates on encoded values do not implement the
format's numeric semantics. Use a dedicated test database for setup.

## Operation names

|Names|Inputs and result|
|---|---|
|add, sub, mul, div, mod|x and y for +, −, ×, ÷ and the truncated-quotient remainder|
|abs, neg, sign, square|Magnitude, negation, sign or x times x|
|floor, ceil, ceiling|Round down or up to an integer in the same format|
|round, trunc, truncate|x and integer decimal places. Ties away from zero for round. Truncation toward zero. Negative places affect the integer part.|
|pow, power, sqrt, exp|Two inputs for powers. One for square root and the natural exponential.|
|ln, log, log10|Natural log for the first two, base ten for the third|
|sin, cos, tan, cot, asin, acos, atan|Angles in radians. Use real-domain arguments.|
|atan2, atn2|Vertical coordinate first, horizontal second|
|degrees, radians|Convert from radians or from degrees, respectively|
|pi, rand, random|Typed π or pseudorandom draw in [0,1). An optional seed repeats within one backend.|
|and, or, xor, not, shl, shr|Raw IEEE words, with an integer count for shifts|
|sum, avg, min, max|Group operations on typed values|
|var, variance, var_samp, stddev, stddev_samp|Sample variance or standard deviation with divisor n−1|
|var_pop, stddev_pop|Population statistics with divisor n|

A required NULL argument gives NULL. Aggregates skip NULL and return NULL
for insufficient data. Use COUNT(x) and COUNT(*) for row counts. NaN is a
floating-point datum. Restrict statistical comparisons to finite data.
Python adapters accumulate finite sums and squares as rational numbers and
use MPFR for the final square root. MySQL uses 640-bit MPFR and Welford's
recurrence. Cancellation can affect the final digits. The implementations
can differ in exceptional cases and in the low bits of composite results.
Limit group sizes and validate inputs before passing them to external runtimes.

## SQLite

Install requirements.txt and run the following from this directory.

```python
import sqlite3
from pathlib import Path
from fpa_sql import register
db = register(sqlite3.connect(":memory:"))
db.executescript(Path("formats.sql").read_text(encoding="utf-8"))
print(db.execute("SELECT fp_text(fp_add(decimal128('0.1'), decimal128('0.2')))").fetchone())
```

Register on every connection. Each constructor returns a BLOB beginning
with 46 50 01 in hex, then one byte 01 through 08 in the order above,
then a big-endian word. The sample table checks lengths and tags.
Prefix operations with fp_. Pass the format name to fp_pi and fp_rand.
Use fp_type(x), fp_hex(x), fp_from_hex(format,hex), fp_text(x),
fp_fixed(x,places) and fp_const(format,name) for conversion and constants.
Hex here has no 0x prefix. fp_rotl, fp_rotr, fp_byteswap and fp_popcount
operate directly on the word. Scales range from −300000 to 300000.

Run python test_sql.py --accuracy with python-flint. SQLite 3.53.1 passed
the storage and function checks and 1,088 interval comparisons. On Windows,
python bench_sql.py measures SELECT and fetchall on 2,000 rows per batch
after inserting 100,000 rows in memory. See [measurements](ROUTINES.md).
[SQLite application functions](https://www.sqlite.org/appfunc.html)

## PostgreSQL

Install gmpy2 and place fpa.py, fpa_sql.py and fpa_db.py on the server
Python path for the matching [PL/Python](https://www.postgresql.org/docs/current/plpython.html)
installation. A database administrator must review and install the untrusted
language and functions. Restrict access to the schema. Run once in a fresh
database with psql -v ON_ERROR_STOP=1 -f postgresql.sql and then run
psql -v ON_ERROR_STOP=1 -f test_postgresql.sql. Tested on PostgreSQL 18.7.

```sql
CREATE TEMP TABLE samples(v fpa.binary256_value);
INSERT INTO samples VALUES (fpa.binary256('1')), (NULL), (fpa.binary256('3'));
SELECT fpa.fp_text(fpa.fp_avg(v)), count(v) FROM samples;
```

The eight domains use the same tagged bytes as SQLite. Qualify constructors
and fp_ functions with fpa. Pass text to constructors. Functions producing
encoded results return bytea. Domain assignment checks the tag. Aggregate
state stores an array of inputs, so memory grows with group size.

## MySQL 8.4

Build mysql_udf.cpp with matching MySQL headers, thread-local MPFR, GMP and
libmpdec. Example for the tested Windows UCRT64 environment follows.

```sh
g++ -std=c++23 -O2 -shared -I"$MYSQL_HOME/include" mysql_udf.cpp -lmpfr -lgmp -lmpdec -o fpa_mysql.dll
```

A server administrator deploys the reviewed library in plugin_dir and makes
its runtime dependencies available to mysqld. Run mysql.sql once, then
test_mysql.sql. On Unix use -fPIC -shared and update the two SONAMEs.
[MySQL loadable functions](https://dev.mysql.com/doc/extending-mysql/8.4/en/adding-loadable-function.html)
execute inside the server. Test a matching build in isolation before deployment.

```sql
SELECT fp_eval('binary128','text',fp_eval('binary128','sqrt','2'));
SELECT fp_reduce('decimal64','avg',x) FROM
  (SELECT '1' AS x UNION ALL SELECT NULL UNION ALL SELECT '3') AS t;
```

fp_eval(format,operation[,x[,y]]) returns a 0x-prefixed word except for
text. Use cast to encode a literal. Store the format together with the word
in two columns, for example VARCHAR(10) and VARCHAR(66). Supply seeds as
a third argument. fp_reduce(format,operation,x) buffers at most one million
non-NULL values per group. Use at most 4096 bytes per argument and scales
from −10000 through 10000. Invalid operations can produce SQL NULL with a
UDF error flag. MySQL Community 8.4.11 passed the eight-row smoke test,
including non-NULL checks for the listed functions and selected exact results.

## Microsoft SQL Server and Oracle Database

Install the same three Python files as for PostgreSQL, pandas and gmpy2 in
the database's Python environment. Test imports there first. The scripts
create a permanent input table and insert 56 example rows. Use a private
empty schema or database. Each call reads the entire table into memory.

* SQL Server requires configured Machine Learning Services with external
  Python execution. Run sqlserver.sql with a client that handles GO.
  EXEC dbo.fpa_run reads dbo.fpa_input using
  [sp_execute_external_script](https://learn.microsoft.com/en-us/sql/relational-databases/system-stored-procedures/sp-execute-external-script-transact-sql).
* Oracle on premises requires OML4Py embedded execution and script repository
  privileges. Run oracle.sql in script mode. It commits the examples and
  registers fpa_compute_v2. Repeat the final
  [pyqTableEval](https://docs.oracle.com/en/database/oracle/machine-learning/oml4py/2/mlpug/pyqtableeval-function-premises-database-2.0.html)
  query after adding jobs.

Use a unique job_id per scalar call. Repeat it with the same fmt and op
for an aggregate. Inputs x and y are decimal text or a 0x-prefixed word.
The second column of operands holds the scale, shift or optional random
seed. Use cast to encode x, pi with no operands, count or count_all
for counts. Output columns are JOB_ID, VALUE_TEXT and WORD_HEX. Preserve
fmt with the job for later reuse. A count has no floating-point word.
Invalid jobs can fail the batch.

```sql
INSERT INTO fpa_input(job_id,fmt,op,x,y)
VALUES ('example_1','decimal128','mul','1.25','2');
```

Run python test_adapters.py locally with pandas. It checks the actual example
data from both scripts (40 jobs each) and exercises the shared calculation
module across all eight formats. SQL Server and Oracle execution, privileges,
type mappings and external runtime configuration remain unverified.
