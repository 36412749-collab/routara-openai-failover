"""Watch a real SDK retry a simulated transient error. No network, API keys or external dependencies beyond the named client packages."""
import json
import sys
import httpx2
import openai


def run(status, retries):
    calls = []
    def reply(req):
        calls.append(req.url.path)
        assert req.url.host == 'fixture.invalid'
        if len(calls) == 1:
            return httpx2.Response(status, json={'error': {'message': 'synthetic', 'type': 'test'}})
        return httpx2.Response(200, json={
            'id': 'synthetic', 'object': 'chat.completion', 'model': 'fixed-model',
            'created': 0, 'choices': [{'index': 0, 'finish_reason': 'stop',
                                      'message': {'role': 'assistant', 'content': 'OK'}}]
        })

    h = httpx2.Client(transport=httpx2.MockTransport(reply), trust_env=False)
    opts = {} if retries is None else {'max_retries': retries}
    with openai.OpenAI(api_key='offline-fixture', base_url='https://fixture.invalid/v1',
                       http_client=h, **opts) as client:
        try:
            r = client.chat.completions.create(model='fixed-model', stream=False,
                                               messages=[{'role':'user','content':'OK'}])
            outcome = r.choices[0].message.content
        except openai.APIStatusError as err:
            outcome = str(err.status_code)
    return {'first': status, 'retries': 'default' if retries is None else retries,
            'http_attempts':len(calls),'outcome':outcome}


if __name__ == '__main__':
    rows = [run(s,r) for s in (429,503,400) for r in (None,0)]
    print(json.dumps({'environment':{'python':sys.version.split()[0], 'openai':openai.__version__,
                                    'httpx2':httpx2.__version__},'rows':rows},indent=2))
