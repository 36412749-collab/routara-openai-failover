"""Offline SDK experiment, no account, network, gateway, or paid request required."""
import json, platform
import httpx2
import openai

CASES = {
    "429_then_ok": (429, "OK"),
    "503_twice_then_ok": (503, 503, "OK"),
    "503_until_stopped": (503, 503, 503),
    "bad_request": (400,),
    "empty_text": ("",),
    "valid_tool": ("TOOL",),
}
def exercise(name, retries):
    seq, attempts = CASES[name], []
    def handle(req):
        assert req.url.host == "fixture.invalid" and req.method == "POST"
        v = seq[min(len(attempts), len(seq)-1)]
        attempts.append(v if isinstance(v,int) else 200)
        if isinstance(v,int):
            return httpx2.Response(v,json={"error":{"message":"synthetic error","type":"test"}})
        msg={"role":"assistant","content":v}
        if v=="TOOL":
            msg={"role":"assistant","content":None,"tool_calls":[{"id":"call_fixture","type":"function","function":{"name":"ping","arguments":"{}"}}]}
        return httpx2.Response(200,json={"id":"test","object":"chat.completion","model":"fixed","created":1,"choices":[
            {"index":0,"message":msg,"finish_reason":"tool_calls" if v=="TOOL" else "stop"}]})
    args={} if retries is None else {"max_retries":retries}
    transport=httpx2.Client(transport=httpx2.MockTransport(handle),trust_env=False)
    with openai.OpenAI(api_key="offline-placeholder",base_url="https://fixture.invalid/v1",http_client=transport,**args) as client:
        options={}
        if name=="valid_tool":
            options["tools"]=[{"type":"function","function":{"name":"ping","parameters":{"type":"object","properties":{}}}}]
        try:
            response=client.chat.completions.create(model="fixed",stream=False,messages=[{"role":"user","content":"test"}],**options)
            msg=response.choices[0].message
            calls=msg.tool_calls or []
            valid_tool=(name=="valid_tool" and len(calls)==1 and calls[0].function.name=="ping" and json.loads(calls[0].function.arguments)=={})
            result="tool_request" if valid_tool else ("text" if (msg.content or "").strip()=="OK" else "no_text")
        except openai.APIStatusError as err:
            result="http_"+str(err.status_code)
    return dict(case=name,retries="default" if retries is None else retries,status=attempts,outcome=result)

if __name__=="__main__":
    rows=[exercise(name,n) for name in CASES for n in (None,0)]
    print(json.dumps(dict(python=platform.python_version(),openai=openai.__version__,httpx2=httpx2.__version__,results=rows),indent=2))