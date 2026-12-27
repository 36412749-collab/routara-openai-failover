import urllib.request,json,datetime
def snapshot(model):
    url='https://openrouter.ai/api/v1/models/'+model+'/endpoints'
    req=urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'Routara-public-gateway-compare/1.0'})
    with urllib.request.urlopen(req,timeout=12) as res:
        rows=json.load(res)['data']['endpoints']
    fields={'tools','tool_choice'}
    return {'when_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
            'model':model,'source':url,'entries':[{
                'provider':e.get('provider_name'),'name':e.get('name'),
                'parameter_list':e.get('supported_parameters'),'tools':('tools' in (e.get('supported_parameters') or [])),
                'tool_choice':('tool_choice' in (e.get('supported_parameters') or [])),
                'both':fields.issubset(e.get('supported_parameters') or [])} for e in rows]}
if __name__=='__main__':
    print(json.dumps([snapshot(m) for m in ('openai/gpt-4o-mini','openai/gpt-5.4')],indent=2))