"""Check fallback and tool contracts on loopback. The only upstream is a fixture."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json, os, sys, time, socket, threading, subprocess, shutil, urllib.request, urllib.error
from importlib.metadata import version

ROOT = Path(__file__).resolve().parent
GATEWAY = Path(os.getenv('PORTKEY_PACKAGE', ROOT / 'node_modules/@portkey-ai/gateway'))
MODEL = 'gpt-4o-mini'  # A wire identifier only. No OpenAI account or model is used.
HOST = '127.0.0.1'
TASK = {'messages':[{'role':'user','content':'Look up the weather in Oslo with the weather tool.'}],
        'tools':[{'type':'function','function':{'name':'weather','description':'Weather by city',
                  'parameters':{'type':'object','properties':{'city':{'type':'string','enum':['Oslo']}},
                                'required':['city'],'additionalProperties':False}}}],
        'tool_choice':{'type':'function','function':{'name':'weather'}}, 'stream':False}
CASES = ['good', '503', '429', '400', 'empty', 'missing', 'wrong', 'malformed']
trace = []
case = None

class Provider(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        route = self.path.split('/')[1]
        assert route in ('A','B') and self.path.endswith('/chat/completions'), self.path
        result = case if route == 'A' else 'good'
        status = int(result) if result.isdigit() else 200
        trace.append({'target':route, 'http':status, 'model':req.get('model'),
                      'schema':req.get('tools') == TASK['tools'],
                      'choice':req.get('tool_choice') == TASK['tool_choice']})
        if status != 200:
            body = {'error':{'code':str(status),'message':'fixture error','type':
                             {400:'invalid_request_error',429:'rate_limit_error',503:'server_error'}[status]}}
        else:
            args = {'good':'{"city":"Oslo"}', 'wrong':'{"city":"Lima"}',
                    'malformed':'{"city":', 'missing':'{}'}
            message = {'role':'assistant', 'content': '' if result=='empty' else None}
            if result!='empty':
                message['tool_calls'] = [{'id':'call_fixture','type':'function',
                                         'function':{'name':'weather','arguments':args[result]}}]
            body = {'id':'chatcmpl-fixture','object':'chat.completion','created':1700000000,
                    'model':MODEL, 'choices':[{'index':0, 'message':message,
                    'finish_reason':'stop' if result=='empty' else 'tool_calls'}],
                    'usage':{'prompt_tokens':20,'completion_tokens':8,'total_tokens':28}}
        buf = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(buf)))
        self.end_headers()
        self.wfile.write(buf)

def check(body):
    try:
        ch = body['choices'][0]
        calls = ch['message'].get('tool_calls') or []
        if len(calls)!=1 or ch['finish_reason']!='tool_calls': return 'no call'
        t = calls[0]
        if t['type']!='function' or t['function']['name']!='weather' or not t.get('id'):
            return 'bad envelope'
        args = json.loads(t['function']['arguments'])
        return 'valid' if args=={'city':'Oslo'} else 'invalid args'
    except (KeyError,IndexError,TypeError,ValueError):
        return 'unparseable'

def start_portkey():
    # Restrict the HTTP listener to loopback, including on multi-homed laptops.
    js = """import net from 'node:net'
import { pathToFileURL } from 'node:url'
const listen = net.Server.prototype.listen
net.Server.prototype.listen = function(port, host, callback) {
  if (!Number.isInteger(port)) throw Error('Expected a TCP port')
  return listen.call(this, port, '127.0.0.1', callback)
}
await import(pathToFileURL(process.argv[1]).href)
"""
    with socket.socket() as sock:
        sock.bind((HOST,0))
        port = sock.getsockname()[1]
    env = {k:v for k,v in os.environ.items() if k.upper() in (
        'SYSTEMROOT','WINDIR','PATH','TMP','TEMP','TMPDIR','HOME','USERPROFILE','LANG','NO_PROXY')}
    proc = subprocess.Popen([shutil.which('node'),'--input-type=module','-e',js,
        str(GATEWAY / 'build/start-server.js'), '--headless','--port='+str(port)], env=env,
        stdout=subprocess.DEVNULL)
    for _ in range(100):
        if proc.poll() is not None: raise RuntimeError('Portkey failed to start')
        try:
            with socket.create_connection((HOST,port),timeout=.1): return proc, port
        except OSError: time.sleep(.1)
    proc.terminate()
    raise TimeoutError('Portkey startup')

def portkey(port, base):
    cfg = {'strategy':{'mode':'fallback','on_status_codes':[429,503]},
           'targets':[{'provider':'openai','api_key':'fixture','custom_host':base+'/'+x+'/v1'}
                      for x in ('A','B')]}
    req = urllib.request.Request(f'http://{HOST}:{port}/v1/chat/completions',
        data=json.dumps(dict(TASK,model=MODEL)).encode(),
        headers={'Content-Type':'application/json','x-portkey-config':json.dumps(cfg)})
    try:
        resp = urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=10)
    except urllib.error.HTTPError as exc: resp=exc
    with resp: return resp.status, json.load(resp)

def lite(base):
    import litellm
    routes = [{'model_name':x,'litellm_params':{'model':'openai/'+MODEL,'api_key':'fixture',
               'api_base':base+'/'+x+'/v1','max_retries':0}} for x in ('A','B')]
    router = litellm.Router(model_list=routes, num_retries=0, fallbacks=[{'A':['B']}],
                            timeout=10, disable_cooldowns=True)
    try:
        res = router.completion(model='A',**TASK)
        return 200, res.model_dump()
    except Exception as exc:
        if getattr(exc,'status_code',None): return int(exc.status_code),{}
        raise
def validate(log):
    expected = {'good':('A',200,'valid'),'429':('AB',200,'valid'),'503':('AB',200,'valid'),
                'empty':('A',200,'no call'),'missing':('A',200,'invalid args'),
                'wrong':('A',200,'invalid args'),'malformed':('A',200,'unparseable')}
    for row in log['runs']:
        key=row['case']
        if key=='400':
            want=('A',400,'HTTP error') if row['route']=='portkey' else ('AB',200,'valid')
        else:
            want=expected[key]
        actual=(''.join(x['target'] for x in row['trace']),row['http'],row['verdict'])
        if actual!=want or not all(t['choice'] and t['schema'] and t['model']==MODEL for t in row['trace']):
            raise RuntimeError(f"Trace differs from the published result: {row}")

def run():
    global trace,case
    os.environ['LITELLM_LOCAL_MODEL_COST_MAP']='True'
    os.environ['LITELLM_TELEMETRY']='False'
    os.environ['NO_PROXY']='127.0.0.1,localhost'
    os.environ['DO_NOT_TRACK']='1'
    log = {'litellm':version('litellm'),'portkey':json.loads((GATEWAY/'package.json').read_text())['version'],
           'model_id': MODEL, 'runs':[]}
    with ThreadingHTTPServer((HOST,0),Provider) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        base=f'http://{HOST}:{server.server_port}'
        proc,port = start_portkey()
        try:
            for name,send in [('portkey',lambda:portkey(port,base)),('litellm',lambda:lite(base))]:
                for case in CASES:
                    trace=[]
                    http, body = send()
                    verdict = check(body) if http==200 else 'HTTP error'
                    print(name,case,','.join(x['target']+str(x['http']) for x in trace),http,verdict)
                    if not trace: print(str(body)[:258])
                    assert trace and all(t['model']==MODEL for t in trace), 'Unexpected upstream'
                    log['runs'].append(dict(route=name,case=case,trace=trace,http=http,verdict=verdict))
        finally:
            proc.terminate()
            proc.wait(timeout=4)
            server.shutdown()
    validate(log)
    print(json.dumps(log,indent=2)) if len(sys.argv)<2 else Path(sys.argv[1]).write_text(
        json.dumps(log,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__': run()
