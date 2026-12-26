-- Run with psql -v ON_ERROR_STOP=1 after postgresql.sql.
DO $$
DECLARE fmt text; op text; a bytea; b bytea; v bytea;
BEGIN
 FOREACH fmt IN ARRAY ARRAY['binary16','binary32','binary64','binary128','binary256','decimal32','decimal64','decimal128'] LOOP
  EXECUTE format('SELECT fpa.%I($1),fpa.%I($2)',fmt,fmt) INTO a,b USING '0.5'::text,'1.5'::text;
  IF fpa.fp_text(fpa.fp_add(a,b))::numeric IS DISTINCT FROM 2
     OR fpa.fp_add(a,NULL) IS NOT NULL OR fpa.fp_not(fpa.fp_not(a)) IS DISTINCT FROM a
     OR fpa.fp_pi(fmt) IS NULL OR fpa.fp_rand(fmt) IS NULL
     OR fpa.fp_random(fmt,5) IS DISTINCT FROM fpa.fp_random(fmt,5)
  THEN RAISE EXCEPTION 'basic %',fmt; END IF;
  FOREACH op IN ARRAY string_to_array('abs neg sign square sqrt exp log ln log10 sin cos tan cot asin acos atan radians degrees ceil ceiling floor not byteswap',' ') LOOP
   EXECUTE format('SELECT fpa.fp_%s($1)',op) INTO STRICT v USING a;
   IF v IS NULL THEN RAISE EXCEPTION '% %',fmt,op; END IF;
  END LOOP;
  FOREACH op IN ARRAY string_to_array('add sub mul div mod pow power atan2 atn2 and or xor',' ') LOOP
   EXECUTE format('SELECT fpa.fp_%s($1,$2)',op) INTO v USING a,b;
   IF v IS NULL THEN RAISE EXCEPTION '% %',fmt,op; END IF;
  END LOOP;
  FOREACH op IN ARRAY string_to_array('round trunc truncate shl shr rotl rotr',' ') LOOP
   EXECUTE format('SELECT fpa.fp_%s($1,1)',op) INTO v USING a;
   IF v IS NULL THEN RAISE EXCEPTION '% %',fmt,op; END IF;
  END LOOP;
  FOREACH op IN ARRAY string_to_array('avg sum min max var variance stddev var_pop stddev_pop var_samp stddev_samp',' ') LOOP
   EXECUTE format('SELECT fpa.fp_%s(x) FROM (VALUES ($1),($2),(NULL)) t(x)',op) INTO v USING a,b;
   IF fpa.fp_text(v)::numeric IS DISTINCT FROM (CASE op WHEN 'avg' THEN 1 WHEN 'sum' THEN 2 WHEN 'max' THEN 1.5 WHEN 'var_pop' THEN 0.25 ELSE 0.5 END) AND op NOT IN ('stddev','stddev_samp') THEN RAISE EXCEPTION '% %',fmt,op; END IF;
   IF v IS NULL THEN RAISE EXCEPTION '% %',fmt,op; END IF;
  END LOOP;
 END LOOP;
 RAISE NOTICE 'All eight formats passed';
END $$;
