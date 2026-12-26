"""SQLite integration tests for constructors, precision, math, rows and persistence."""
from fractions import Fraction as Q
from pathlib import Path
import sqlite3
import sys
import tempfile
import fpa as f
from fpa_sql import register, unpack, pack

SCHEMA = Path(__file__).with_name("formats.sql").read_text(encoding="utf8")


def check(db, T):
    name = T.__name__
    def value(expr, *args):
        return db.execute("SELECT "+expr, args).fetchone()[0]

    def test(fn, args, expected):
        sql = f"fp_{fn}("+",".join(["?"]*len(args))+")"
        params = [pack(x) if isinstance(x,f.Number) else x for x in args]
        got = value(sql, *params)
        if isinstance(expected, f.Number):
            assert type(unpack(got)) is T and unpack(got) == expected, (name, fn, unpack(got), expected)
        else:
            assert got == expected, (name,fn,got,expected)
        for i in range(len(args)):
            with_null = params.copy()
            with_null[i] = None
            assert value(sql,*with_null) is None

    a,b = T("-1.25"),T("0.5")
    assert value(f"{name}(NULL)") is None
    test("type", [a], name)
    test("hex", [a], a.hex())
    test("text", [a], str(a))
    test("fixed", [a,3], "-1.250")
    test("from_hex", [name,a.hex()], a)
    test("const", [name,"e"], f.constant(T,"e"))
    for fn, expected in {"add":"-0.75","sub":"-1.75","mul":"-0.625",
                          "div":"-2.5","mod":"-0.25"}.items():
        test(fn,[a,b],T(expected))
    for fn, expected in {"abs":"1.25","sign":"-1","neg":"1.25","floor":"-2",
                          "ceil":"-1","ceiling":"-1","square":"1.5625"}.items():
        test(fn,[a],T(expected))
    for fn in ("trunc","truncate","round"):
        test(fn,[a],T(-1))
        test(fn,[a,1],T("-1.3" if fn=="round" else "-1.2"))
        test(fn,[T(125),-1],T(130 if fn=="round" else 120))
    for fn in ("power","pow"): test(fn,[b,T(2)],T("0.25"))
    for fn in ("atan2","atn2"): test(fn,[b,a],f.atan2(b,a))
    for fn in "sqrt exp log log10 sin cos tan asin acos atan radians degrees".split():
        test(fn,[b],getattr(f,fn)(b))
    test("ln",[b],f.log(b))
    test("cot",[b],T("1.8304877217124519192680194389688166237581079480161340043664159467854612241963551601121464878"))
    test("pi",[name],f.constant(T,"pi"))
    for fn in ("rand","random"):
        v = unpack(value(f"fp_{fn}(?)",name))
        assert type(v) is T and 0 <= v < 1
        test(fn,[name,42],f.sample(T,1,42)[0])
    for fn, expected in {"and":a&b,"or":a|b,"xor":a^b}.items():
        assert value(f"fp_{fn}(?,?)",pack(a),pack(b)) == pack(expected)
    for fn, expected in {"not":~a,"byteswap":a.byteswap()}.items():
        assert value(f"fp_{fn}(?)",pack(a)) == pack(expected)
    for fn, expected in {"shl":a<<2,"shr":a>>2,"rotl":a.rotl(2),"rotr":a.rotr(2)}.items():
        assert value(f"fp_{fn}(?,2)",pack(a)) == pack(expected)
    test("popcount",[a],a.popcount())
    if T.p > (53 if T.radix==2 else 16):
        # A host double would lose this unit.
        x = "9007199254740993"
        assert unpack(value(f"fp_sub({name}(?),{name}('9007199254740992'))",x)) == 1
    one = T(1)
    step = T(Q(T.radix)**(1-T.p))
    assert unpack(value("fp_sub(fp_add(?,?),?)",pack(one),pack(step),pack(one))) == step
    for special in ["-0","inf","-inf","nan"]:
        x = T(special)
        assert value("fp_hex(fp_from_hex(?,?))",name,x.hex())==x.hex()
    assert unpack(value(f"fp_div({name}(1),{name}(0))")).isinf()
    assert unpack(value(f"fp_sqrt({name}(-1))")).isnan()
    sql = "SELECT * FROM fp_summary WHERE format=?"
    result = db.execute(sql,(name,)).fetchone()
    assert result[:3] == (name,4,3)
    assert tuple(map(unpack,result[3:])) == (6,2,1,3,1,1,T(Q(2,3)),T("0.816496580927726032732428024901963797321982493552223376144230855750320125819"))
    for op in ("sum","min","max","avg","var","variance","stddev","var_samp","stddev_samp","var_pop","stddev_pop"):
        assert value(f"fp_{op}(NULL)") is None
        assert db.execute(f"SELECT fp_{op}(v_{name}) FROM fp_values WHERE 0").fetchone()[0] is None
    for op in ("var","variance","stddev","var_samp","stddev_samp"):
        assert value(f"fp_{op}({name}(1))") is None
        assert unpack(db.execute(f"SELECT fp_{op}(v_{name}) FROM fp_values").fetchone()[0]) == 1
    for op in ("var_pop","stddev_pop"):
        assert unpack(value(f"fp_{op}({name}(1))"))==0


def compare_arb(db):
    """Audit computed SQL BLOBs using the actual stored inputs and Arb intervals."""
    from flint import arb, ctx
    from accuracy import ratio, nearest, function, reference_constant
    total = 0
    worst = Q(0)
    with ctx.workprec(640):
        for T in f.formats:
            fmt = T.__name__
            for token in ("0.01","0.1","0.3","0.5","0.9","1.25","2.5","3.75","5.125"):
                x = unpack(db.execute(f"SELECT {fmt}(?)",(token,)).fetchone()[0])
                a,b = x.as_integer_ratio()
                arg = arb(a)/b
                for key in "sqrt exp log log10 sin cos tan cot asin acos atan atan2 radians degrees pow".split():
                    if key in ("asin","acos") and x>1:
                        continue
                    other = {"atan2":"0.75", "pow":"1.25"}.get(key)
                    suffix = f", {fmt}('{other}')" if other else ""
                    got = unpack(db.execute(f"SELECT fp_{key}(?{suffix})",(pack(x),)).fetchone()[0])
                    target = arg.cot() if key=="cot" else function(key,arg)
                    lo,hi = ratio(target.lower()),ratio(target.upper())
                    expected,ulp = nearest(lo,T)
                    assert expected==nearest(hi,T)[0]==got.fraction(), (T,token,key)
                    worst=max(worst,max(abs(expected-lo),abs(expected-hi))/ulp)
                    total+=1
            for key in ("pi","e","tau","ln2","ln10","sqrt2","sqrt3","phi","egamma"):
                target = reference_constant(key)
                got = unpack(db.execute("SELECT fp_const(?,?)",(fmt,key)).fetchone()[0])
                lo,hi = ratio(target.lower()),ratio(target.upper())
                expected,ulp = nearest(lo,T)
                assert expected==nearest(hi,T)[0]==got.fraction()
                worst=max(worst,max(abs(expected-lo),abs(expected-hi))/ulp)
                total+=1
    print(total,"SQL nearest-value matches, maximum ULP bound",float(worst))



def main():
    if not __debug__: raise RuntimeError("enable assertions")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"fp.sqlite"
        db = register(sqlite3.connect(path))
        db.executescript(SCHEMA)
        columns = ",".join("v_"+T.__name__ for T in f.formats)
        args = ",".join(T.__name__+"(?)" for T in f.formats)
        for n in ("1","2",None,"3"):
            db.execute(f"INSERT INTO fp_values({columns}) VALUES({args})",[n]*8)
        db.commit()
        db.close()
        db = register(sqlite3.connect(path))
        try:
            assert len(db.execute("SELECT * FROM fp_results").fetchall()) == 8
            for row in db.execute("SELECT * FROM fp_functions"):
                assert all(type(unpack(b)).__name__ == row[0] for b in row[1:])
            for T in f.formats:
                check(db,T)
                print(T.__name__,"SQL passed")
            for sql in ("SELECT fp_add(binary16(1),decimal32(2))",
                        "INSERT INTO fp_values(v_binary32) VALUES(decimal32(1))",
                        "SELECT fp_type(x'00')"):
                try: db.execute(sql).fetchall()
                except sqlite3.DatabaseError: pass
                else: raise AssertionError(sql)
            if "--accuracy" in sys.argv: compare_arb(db)
            print("SQLite",sqlite3.sqlite_version,"persistence, NULL and type checks passed")
        finally:
            db.close()


if __name__ == "__main__":
    main()

