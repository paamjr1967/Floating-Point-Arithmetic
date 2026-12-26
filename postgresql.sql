-- PostgreSQL with PL/Python 3. Run once in a new schema as an authorized DBA.
-- Install fpa.py, fpa_sql.py, fpa_db.py and gmpy2 in the server Python environment.
BEGIN;
CREATE EXTENSION IF NOT EXISTS plpython3u;
CREATE SCHEMA fpa;

CREATE DOMAIN fpa.binary16_value AS bytea CHECK (octet_length(VALUE)=6
 AND substring(VALUE from 1 for 4)=decode('46500101','hex'));

CREATE DOMAIN fpa.binary32_value AS bytea CHECK (octet_length(VALUE)=8
 AND substring(VALUE from 1 for 4)=decode('46500102','hex'));

CREATE DOMAIN fpa.binary64_value AS bytea CHECK (octet_length(VALUE)=12
 AND substring(VALUE from 1 for 4)=decode('46500103','hex'));

CREATE DOMAIN fpa.binary128_value AS bytea CHECK (octet_length(VALUE)=20
 AND substring(VALUE from 1 for 4)=decode('46500104','hex'));

CREATE DOMAIN fpa.binary256_value AS bytea CHECK (octet_length(VALUE)=36
 AND substring(VALUE from 1 for 4)=decode('46500105','hex'));

CREATE DOMAIN fpa.decimal32_value AS bytea CHECK (octet_length(VALUE)=8
 AND substring(VALUE from 1 for 4)=decode('46500106','hex'));

CREATE DOMAIN fpa.decimal64_value AS bytea CHECK (octet_length(VALUE)=12
 AND substring(VALUE from 1 for 4)=decode('46500107','hex'));

CREATE DOMAIN fpa.decimal128_value AS bytea CHECK (octet_length(VALUE)=20
 AND substring(VALUE from 1 for 4)=decode('46500108','hex'));

CREATE FUNCTION fpa.binary16(text) RETURNS fpa.binary16_value
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('binary16',*args)
$f$;

CREATE FUNCTION fpa.binary32(text) RETURNS fpa.binary32_value
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('binary32',*args)
$f$;

CREATE FUNCTION fpa.binary64(text) RETURNS fpa.binary64_value
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('binary64',*args)
$f$;

CREATE FUNCTION fpa.binary128(text) RETURNS fpa.binary128_value
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('binary128',*args)
$f$;

CREATE FUNCTION fpa.binary256(text) RETURNS fpa.binary256_value
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('binary256',*args)
$f$;

CREATE FUNCTION fpa.decimal32(text) RETURNS fpa.decimal32_value
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('decimal32',*args)
$f$;

CREATE FUNCTION fpa.decimal64(text) RETURNS fpa.decimal64_value
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('decimal64',*args)
$f$;

CREATE FUNCTION fpa.decimal128(text) RETURNS fpa.decimal128_value
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('decimal128',*args)
$f$;

CREATE FUNCTION fpa.fp_type(bytea) RETURNS text
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_type',*args)
$f$;

CREATE FUNCTION fpa.fp_text(bytea) RETURNS text
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_text',*args)
$f$;

CREATE FUNCTION fpa.fp_hex(bytea) RETURNS text
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_hex',*args)
$f$;

CREATE FUNCTION fpa.fp_from_hex(text,text) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_from_hex',*args)
$f$;

CREATE FUNCTION fpa.fp_fixed(bytea,integer) RETURNS text
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_fixed',*args)
$f$;

CREATE FUNCTION fpa.fp_const(text,text) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_const',*args)
$f$;

CREATE FUNCTION fpa.fp_pi(text) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_pi',*args)
$f$;

CREATE FUNCTION fpa.fp_rand(text) RETURNS bytea
 LANGUAGE plpython3u VOLATILE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_rand',*args)
$f$;

CREATE FUNCTION fpa.fp_rand(text,bigint) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_rand',*args)
$f$;

CREATE FUNCTION fpa.fp_random(text) RETURNS bytea
 LANGUAGE plpython3u VOLATILE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_random',*args)
$f$;

CREATE FUNCTION fpa.fp_random(text,bigint) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_random',*args)
$f$;

CREATE FUNCTION fpa.fp_abs(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_abs',*args)
$f$;

CREATE FUNCTION fpa.fp_neg(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_neg',*args)
$f$;

CREATE FUNCTION fpa.fp_sign(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_sign',*args)
$f$;

CREATE FUNCTION fpa.fp_square(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_square',*args)
$f$;

CREATE FUNCTION fpa.fp_cot(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_cot',*args)
$f$;

CREATE FUNCTION fpa.fp_ln(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_ln',*args)
$f$;

CREATE FUNCTION fpa.fp_not(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_not',*args)
$f$;

CREATE FUNCTION fpa.fp_byteswap(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_byteswap',*args)
$f$;

CREATE FUNCTION fpa.fp_sqrt(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_sqrt',*args)
$f$;

CREATE FUNCTION fpa.fp_exp(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_exp',*args)
$f$;

CREATE FUNCTION fpa.fp_log(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_log',*args)
$f$;

CREATE FUNCTION fpa.fp_log10(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_log10',*args)
$f$;

CREATE FUNCTION fpa.fp_sin(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_sin',*args)
$f$;

CREATE FUNCTION fpa.fp_cos(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_cos',*args)
$f$;

CREATE FUNCTION fpa.fp_tan(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_tan',*args)
$f$;

CREATE FUNCTION fpa.fp_asin(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_asin',*args)
$f$;

CREATE FUNCTION fpa.fp_acos(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_acos',*args)
$f$;

CREATE FUNCTION fpa.fp_atan(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_atan',*args)
$f$;

CREATE FUNCTION fpa.fp_radians(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_radians',*args)
$f$;

CREATE FUNCTION fpa.fp_degrees(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_degrees',*args)
$f$;

CREATE FUNCTION fpa.fp_floor(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_floor',*args)
$f$;

CREATE FUNCTION fpa.fp_ceil(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_ceil',*args)
$f$;

CREATE FUNCTION fpa.fp_ceiling(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_ceiling',*args)
$f$;

CREATE FUNCTION fpa.fp_add(bytea,bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_add',*args)
$f$;

CREATE FUNCTION fpa.fp_sub(bytea,bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_sub',*args)
$f$;

CREATE FUNCTION fpa.fp_mul(bytea,bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_mul',*args)
$f$;

CREATE FUNCTION fpa.fp_div(bytea,bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_div',*args)
$f$;

CREATE FUNCTION fpa.fp_mod(bytea,bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_mod',*args)
$f$;

CREATE FUNCTION fpa.fp_power(bytea,bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_power',*args)
$f$;

CREATE FUNCTION fpa.fp_pow(bytea,bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_pow',*args)
$f$;

CREATE FUNCTION fpa.fp_atan2(bytea,bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_atan2',*args)
$f$;

CREATE FUNCTION fpa.fp_atn2(bytea,bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_atn2',*args)
$f$;

CREATE FUNCTION fpa.fp_and(bytea,bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_and',*args)
$f$;

CREATE FUNCTION fpa.fp_or(bytea,bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_or',*args)
$f$;

CREATE FUNCTION fpa.fp_xor(bytea,bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_xor',*args)
$f$;

CREATE FUNCTION fpa.fp_shl(bytea,integer) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_shl',*args)
$f$;

CREATE FUNCTION fpa.fp_shr(bytea,integer) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_shr',*args)
$f$;

CREATE FUNCTION fpa.fp_rotl(bytea,integer) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_rotl',*args)
$f$;

CREATE FUNCTION fpa.fp_rotr(bytea,integer) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_rotr',*args)
$f$;

CREATE FUNCTION fpa.fp_popcount(bytea) RETURNS integer
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_popcount',*args)
$f$;

CREATE FUNCTION fpa.fp_round(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_round',*args)
$f$;

CREATE FUNCTION fpa.fp_round(bytea,integer) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_round',*args)
$f$;

CREATE FUNCTION fpa.fp_trunc(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_trunc',*args)
$f$;

CREATE FUNCTION fpa.fp_trunc(bytea,integer) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_trunc',*args)
$f$;

CREATE FUNCTION fpa.fp_truncate(bytea) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_truncate',*args)
$f$;

CREATE FUNCTION fpa.fp_truncate(bytea,integer) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE STRICT AS $f$
from fpa_db import ops
return ops.call('fp_truncate',*args)
$f$;

CREATE FUNCTION fpa.collect(state bytea[], v bytea) RETURNS bytea[]
 LANGUAGE SQL IMMUTABLE AS $f$ SELECT CASE WHEN v IS NULL THEN state ELSE array_append(state,v) END $f$;

CREATE FUNCTION fpa.finish_fp_sum(bytea[]) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE AS $f$
from fpa_db import ops
return ops.reduce('fp_sum',args[0] or [])
$f$;
CREATE AGGREGATE fpa.fp_sum(bytea) (SFUNC=fpa.collect, STYPE=bytea[], INITCOND='{}', FINALFUNC=fpa.finish_fp_sum);

CREATE FUNCTION fpa.finish_fp_avg(bytea[]) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE AS $f$
from fpa_db import ops
return ops.reduce('fp_avg',args[0] or [])
$f$;
CREATE AGGREGATE fpa.fp_avg(bytea) (SFUNC=fpa.collect, STYPE=bytea[], INITCOND='{}', FINALFUNC=fpa.finish_fp_avg);

CREATE FUNCTION fpa.finish_fp_min(bytea[]) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE AS $f$
from fpa_db import ops
return ops.reduce('fp_min',args[0] or [])
$f$;
CREATE AGGREGATE fpa.fp_min(bytea) (SFUNC=fpa.collect, STYPE=bytea[], INITCOND='{}', FINALFUNC=fpa.finish_fp_min);

CREATE FUNCTION fpa.finish_fp_max(bytea[]) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE AS $f$
from fpa_db import ops
return ops.reduce('fp_max',args[0] or [])
$f$;
CREATE AGGREGATE fpa.fp_max(bytea) (SFUNC=fpa.collect, STYPE=bytea[], INITCOND='{}', FINALFUNC=fpa.finish_fp_max);

CREATE FUNCTION fpa.finish_fp_var_pop(bytea[]) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE AS $f$
from fpa_db import ops
return ops.reduce('fp_var_pop',args[0] or [])
$f$;
CREATE AGGREGATE fpa.fp_var_pop(bytea) (SFUNC=fpa.collect, STYPE=bytea[], INITCOND='{}', FINALFUNC=fpa.finish_fp_var_pop);

CREATE FUNCTION fpa.finish_fp_var_samp(bytea[]) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE AS $f$
from fpa_db import ops
return ops.reduce('fp_var_samp',args[0] or [])
$f$;
CREATE AGGREGATE fpa.fp_var_samp(bytea) (SFUNC=fpa.collect, STYPE=bytea[], INITCOND='{}', FINALFUNC=fpa.finish_fp_var_samp);

CREATE FUNCTION fpa.finish_fp_stddev_pop(bytea[]) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE AS $f$
from fpa_db import ops
return ops.reduce('fp_stddev_pop',args[0] or [])
$f$;
CREATE AGGREGATE fpa.fp_stddev_pop(bytea) (SFUNC=fpa.collect, STYPE=bytea[], INITCOND='{}', FINALFUNC=fpa.finish_fp_stddev_pop);

CREATE FUNCTION fpa.finish_fp_stddev_samp(bytea[]) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE AS $f$
from fpa_db import ops
return ops.reduce('fp_stddev_samp',args[0] or [])
$f$;
CREATE AGGREGATE fpa.fp_stddev_samp(bytea) (SFUNC=fpa.collect, STYPE=bytea[], INITCOND='{}', FINALFUNC=fpa.finish_fp_stddev_samp);

CREATE FUNCTION fpa.finish_fp_var(bytea[]) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE AS $f$
from fpa_db import ops
return ops.reduce('fp_var',args[0] or [])
$f$;
CREATE AGGREGATE fpa.fp_var(bytea) (SFUNC=fpa.collect, STYPE=bytea[], INITCOND='{}', FINALFUNC=fpa.finish_fp_var);

CREATE FUNCTION fpa.finish_fp_variance(bytea[]) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE AS $f$
from fpa_db import ops
return ops.reduce('fp_variance',args[0] or [])
$f$;
CREATE AGGREGATE fpa.fp_variance(bytea) (SFUNC=fpa.collect, STYPE=bytea[], INITCOND='{}', FINALFUNC=fpa.finish_fp_variance);

CREATE FUNCTION fpa.finish_fp_stddev(bytea[]) RETURNS bytea
 LANGUAGE plpython3u IMMUTABLE AS $f$
from fpa_db import ops
return ops.reduce('fp_stddev',args[0] or [])
$f$;
CREATE AGGREGATE fpa.fp_stddev(bytea) (SFUNC=fpa.collect, STYPE=bytea[], INITCOND='{}', FINALFUNC=fpa.finish_fp_stddev);

COMMIT;
