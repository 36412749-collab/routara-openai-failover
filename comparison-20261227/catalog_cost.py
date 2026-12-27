"""Recalculate the frozen public catalog example, or get fresh records with --live.
Python 3.10+ standard library only. No provider key or inference requests."""
import json,sys,urllib.request,datetime
from pathlib import Path
from decimal import Decimal as D

URLS=["https://api.routara.ai/v1/models/routing-catalog","https://openrouter.ai/api/v1/models"]
PAIRS=[("GPT-5.4 mini","openai-gpt-5-4-mini","openai/gpt-5.4-mini"),
       ("Claude Sonnet 4.6","anthropic-claude-sonnet-4-6","anthropic/claude-sonnet-4.6"),
       ("Gemini 3.5 Flash","google-gemini-3-5-flash","google/gemini-3.5-flash")]
def fetch(u):
    req=urllib.request.Request(u,headers={"User-Agent":"public-catalog-comparison/1","Accept":"application/json"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.load(resp,parse_float=D)
def make(r,o,time):
    rows=[]
    for name,a,b in PAIRS:
        x,y=([z for z in src if z["id"]==key] for src,key in [(r["models"],a),(o["data"],b)])
        if len(x)!=1 or len(y)!=1 or x[0].get("pricing_unit")!="per_million_tokens":
            raise ValueError("Inspect missing, duplicate or incompatible price units for "+name)
        x=x[0];y=y[0]["pricing"]
        rates=[D(str(x["input_price_1m"])),D(str(x["output_price_1m"])),D(y["prompt"])*10**6,D(y["completion"])*10**6]
        if min(rates)<=0:raise ValueError("Check nonpositive rates")
        rows.append({"name":name,"routara":a,"openrouter":b,"prices":[format(n.quantize(D("0.000001")),"f")for n in rates],
                     "routara_listed_available":x.get("route_available")})
    return {"at":time,"urls":URLS,"routara_zone":r.get("detected_zone"),"usd_per_million":"Routara in/out, OpenRouter in/out","rows":rows}
def cost(pin,pout,n=1000,inp=2000,out=500):
    return n*(D(pin)*inp+D(pout)*out)/D(1000000)
if __name__=="__main__":
    src=make(*[fetch(u)for u in URLS],datetime.datetime.now(datetime.timezone.utc).isoformat()) if "--live" in sys.argv else json.loads(Path(__file__).with_name("prices.json").read_text(encoding="utf-8"))
    print(src["at"],src.get("routara_zone"))
    for row in src["rows"]:
        a,b,c,d=row["prices"]
        r,o=cost(a,b),cost(c,d)
        print(row["name"],"Routara",r,"OpenRouter",o,"ratio",r/o)
