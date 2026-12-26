"""Offline tests of the exact rows in the SQL Server and Oracle examples."""
import re
from pathlib import Path
from decimal import Decimal
import pandas as pd
from fpa_db import frame, TYPES, AGG, BINARY, SCALED

def run(rows):
    return frame(pd.DataFrame(rows)).set_index("JOB_ID")

for script in ["oracle.sql","sqlserver.sql"]:
    source = Path(__file__).with_name(script).read_text(encoding="utf-8-sig")
    rows = re.findall(r"\('([^']+)', '([^']+)', '([^']+)', ('[^']*'|NULL), ('[^']*'|NULL)\)",source)
    assert len(rows)==56
    result = run([[None if x=="NULL" else x.strip("'") for x in row] for row in rows])
    assert len(result)==40
    for fmt,T in TYPES.items():
        assert result.loc[fmt+"_cast","WORD_HEX"]=="0x"+T("1.25").hex()
        assert Decimal(result.loc[fmt+"_avg","VALUE_TEXT"])==2
        assert result.loc[fmt+"_add","WORD_HEX"]=="0x"+(T("0.1")+T("0.2")).hex()
        for name,ref in [("pi","3.14159"),("sqrt","1.41421")]:
            assert abs(Decimal(result.loc[fmt+"_"+name,"VALUE_TEXT"])-Decimal(ref))<Decimal(".002")
    print(script, "40 jobs passed")

for fmt in TYPES:
    rows=[]
    for name in AGG:
        rows.extend((name,fmt,name,x,None) for x in ["1","3",None])
    for name in BINARY | SCALED | set("abs sign square sqrt exp log ln log10 sin cos tan cot asin acos atan degrees radians floor ceiling ceil not byteswap popcount rand random".split()):
        rows.append((name,fmt,name,"0.5","1"))
    values=run(rows).VALUE_TEXT
    assert not values.isna().any()
    assert [Decimal(values[k]) for k in ("sum","var","stddev_pop","count","count_all")]==[4,2,1,2,3]
    assert pd.isna(run([("n",fmt,"add",None,"2")]).loc["n","VALUE_TEXT"])
print("Eight formats passed shared adapter tests")
