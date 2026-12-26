-- SQLite 3.37+ with fpa_sql.register(connection). Version 2.
-- The storage checks use only SQLite built-ins. A payload starts with
-- 46 50 01, a stable format ID, then the big-endian IEEE interchange word.
-- Each column can contain NULL. INSERT decimal inputs as quoted strings.
CREATE TABLE IF NOT EXISTS fp_values (
    id INTEGER PRIMARY KEY,
    v_binary16 BLOB CHECK (v_binary16 IS NULL OR
        (length(v_binary16) = 6 AND hex(substr(v_binary16,1,4)) = '46500101')),
    v_binary32 BLOB CHECK (v_binary32 IS NULL OR
        (length(v_binary32) = 8 AND hex(substr(v_binary32,1,4)) = '46500102')),
    v_binary64 BLOB CHECK (v_binary64 IS NULL OR
        (length(v_binary64) = 12 AND hex(substr(v_binary64,1,4)) = '46500103')),
    v_binary128 BLOB CHECK (v_binary128 IS NULL OR
        (length(v_binary128) = 20 AND hex(substr(v_binary128,1,4)) = '46500104')),
    v_binary256 BLOB CHECK (v_binary256 IS NULL OR
        (length(v_binary256) = 36 AND hex(substr(v_binary256,1,4)) = '46500105')),
    v_decimal32 BLOB CHECK (v_decimal32 IS NULL OR
        (length(v_decimal32) = 8 AND hex(substr(v_decimal32,1,4)) = '46500106')),
    v_decimal64 BLOB CHECK (v_decimal64 IS NULL OR
        (length(v_decimal64) = 12 AND hex(substr(v_decimal64,1,4)) = '46500107')),
    v_decimal128 BLOB CHECK (v_decimal128 IS NULL OR
        (length(v_decimal128) = 20 AND hex(substr(v_decimal128,1,4)) = '46500108'))
) STRICT;

-- A read-only demonstration with exactly one set of inputs per format.
CREATE VIEW IF NOT EXISTS fp_inputs(format, a, b, c) AS
    SELECT 'binary16', binary16('0.1'), binary16('0.2'), binary16('0.3')
    UNION ALL
    SELECT 'binary32', binary32('0.1'), binary32('0.2'), binary32('0.3')
    UNION ALL
    SELECT 'binary64', binary64('0.1'), binary64('0.2'), binary64('0.3')
    UNION ALL
    SELECT 'binary128', binary128('0.1'), binary128('0.2'), binary128('0.3')
    UNION ALL
    SELECT 'binary256', binary256('0.1'), binary256('0.2'), binary256('0.3')
    UNION ALL
    SELECT 'decimal32', decimal32('0.1'), decimal32('0.2'), decimal32('0.3')
    UNION ALL
    SELECT 'decimal64', decimal64('0.1'), decimal64('0.2'), decimal64('0.3')
    UNION ALL
    SELECT 'decimal128', decimal128('0.1'), decimal128('0.2'), decimal128('0.3');

CREATE VIEW IF NOT EXISTS fp_results AS
SELECT format,
       fp_hex(a) AS first_word,
       fp_text(fp_sub(fp_add(a,b),c)) AS residual,
       fp_text(fp_sqrt(b)) AS root,
       fp_text(fp_pi(format)) AS pi_value
FROM fp_inputs;

-- Each non-NULL column of fp_values becomes one typed observation.
CREATE VIEW IF NOT EXISTS fp_observations(id, format, x) AS
    SELECT id, 'binary16', v_binary16 FROM fp_values
    UNION ALL
    SELECT id, 'binary32', v_binary32 FROM fp_values
    UNION ALL
    SELECT id, 'binary64', v_binary64 FROM fp_values
    UNION ALL
    SELECT id, 'binary128', v_binary128 FROM fp_values
    UNION ALL
    SELECT id, 'binary256', v_binary256 FROM fp_values
    UNION ALL
    SELECT id, 'decimal32', v_decimal32 FROM fp_values
    UNION ALL
    SELECT id, 'decimal64', v_decimal64 FROM fp_values
    UNION ALL
    SELECT id, 'decimal128', v_decimal128 FROM fp_values;

CREATE VIEW IF NOT EXISTS fp_summary AS
SELECT format, count(*) AS rows_seen, count(x) AS observed,
       fp_sum(x) AS total, fp_avg(x) AS mean_value,
       fp_min(x) AS smallest, fp_max(x) AS largest,
       fp_var_samp(x) AS sample_variance, fp_stddev_samp(x) AS sample_deviation,
       fp_var_pop(x) AS population_variance, fp_stddev_pop(x) AS population_deviation
FROM fp_observations
GROUP BY format;

-- All columns in this view except the format retain their binary payloads.
CREATE VIEW IF NOT EXISTS fp_functions AS
SELECT format, fp_add(a,b) AS addition, fp_sub(a,b) AS subtraction,
       fp_mul(a,b) AS product, fp_div(a,b) AS quotient, fp_mod(a,b) AS residue,
       fp_abs(a) AS magnitude, fp_sign(a) AS polarity, fp_round(a,2) AS rounded,
       fp_floor(a) AS lower_integer, fp_ceil(a) AS upper_integer, fp_trunc(a,1) AS chopped,
       fp_power(a,b) AS power_value, fp_square(a) AS squared, fp_sqrt(a) AS root,
       fp_exp(a) AS exponential, fp_ln(a) AS natural_log, fp_log10(a) AS decimal_log,
       fp_sin(a) AS sine, fp_cos(a) AS cosine, fp_tan(a) AS tangent, fp_cot(a) AS cotangent,
       fp_asin(a) AS arcsine, fp_acos(a) AS arccosine, fp_atan(a) AS arctangent,
       fp_atan2(a,b) AS angle, fp_radians(a) AS rad, fp_degrees(a) AS deg,
       fp_pi(format) AS circle_constant, fp_rand(format,754) AS seeded_sample,
       fp_and(a,b) AS word_and, fp_or(a,b) AS word_or, fp_xor(a,b) AS word_xor,
       fp_not(a) AS complement, fp_shl(a,1) AS shifted_left, fp_shr(a,1) AS shifted_right
FROM fp_inputs;
