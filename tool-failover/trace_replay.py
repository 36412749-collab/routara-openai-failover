"""Replay one sanitized tool response through an instrumented OpenAI client.

Use a fresh Python process for each integration. No live provider calls or real
credentials. The local OTLP collector and the in-memory HTTP response are fixtures.
"""
import gzip
import json
import os
import http.server
import sys
import threading
import time
from importlib.metadata import version
from pathlib import Path

import httpx

root = Path(__file__).resolve().parent
tool = sys.argv[1]
mode = sys.argv[2]
assert mode in ("json", "sse")
case = json.loads((root / "recovery.json").read_text(encoding="utf8"))["cases"][mode]
params = case["request"]
expected = case["delivered"]
stream = params["stream"]
assert tool in ("mlflow", "langfuse")
assert "api_key" not in params
received = []
downloaded = []
for key in list(os.environ):
    if key.startswith(("LANGFUSE_", "OPENAI_", "OTEL_", "DATABRICKS_", "MLFLOW_")):
        del os.environ[key]
os.environ.update(
    NO_PROXY="localhost,127.0.0.1", no_proxy="localhost,127.0.0.1",
    MLFLOW_DISABLE_TELEMETRY="true", DO_NOT_TRACK="1",
    MLFLOW_TRACE_ENABLE_OTLP_DUAL_EXPORT="false",
    MLFLOW_ENABLE_OTLP_EXPORTER="true",
    OTEL_EXPORTER_OTLP_TRACES_PROTOCOL="http/protobuf",
    OTEL_EXPORTER_OTLP_PROTOCOL="http/protobuf",
    OTEL_BSP_SCHEDULE_DELAY="100",
)


class Collector(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
        blob = self.rfile.read(int(self.headers["Content-Length"]))
        if self.headers.get("Content-Encoding", "") == "gzip":
            blob = gzip.decompress(blob)
        parsed = ExportTraceServiceRequest.FromString(blob)
        for batch in parsed.resource_spans:
            for scope in batch.scope_spans:
                for span in scope.spans:
                    received.append((span.name, {x.key: str(x.value) for x in span.attributes}))
        self.send_response(200)
        self.send_header("Content-Type", "application/x-protobuf")
        self.end_headers()

    def log_message(self, *args):
        return


def deliver(req):
    assert req.method == "POST" and req.url.path == "/v1/chat/completions"
    assert req.url.host == "api.routara.ai"
    assert json.loads(req.content)["model"] == params["model"]
    downloaded.append(req.url.path)
    frames = [dict(item, id="chatcmpl-example", created=1798412511) for item in case["response"]]
    if stream:
        events = "".join("data: " + json.dumps(item) + "\n\n" for item in frames)
        return httpx.Response(200, text=events + "data: [DONE]\n\n",
                              headers={"content-type": "text/event-stream"})
    return httpx.Response(200, json=frames[0])


with http.server.HTTPServer(("127.0.0.1", 0), Collector) as receiver:
    t = threading.Thread(target=receiver.serve_forever, daemon=True)
    t.start()
    local = f"http://127.0.0.1:{receiver.server_port}"
    if tool == "mlflow":
        os.environ["OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"] = local + "/v1/traces"
        os.environ["MLFLOW_TRACKING_URI"] = local
        import mlflow
        import openai

        mlflow.openai.autolog()
    else:
        from langfuse import Langfuse
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

        recorder = InMemorySpanExporter()
        lf = Langfuse(public_key="example-public", secret_key="example-private",
                      base_url=local, span_exporter=recorder)
        from langfuse.openai import openai

    transport = httpx.MockTransport(deliver)
    with httpx.Client(transport=transport, trust_env=False) as http:
        sdk = openai.OpenAI(base_url="https://api.routara.ai/v1", api_key="fixture-only",
                            max_retries=0, http_client=http)
        result = sdk.chat.completions.create(**params)
        if stream:
            choices = [choice for chunk in result for choice in chunk.choices]
            pieces = [call for item in choices for call in (item.delta.tool_calls or [])]
        else:
            choices = result.choices
            pieces = choices[0].message.tool_calls
        assert [c.finish_reason for c in choices if c.finish_reason] == ["tool_calls"]
        args = json.loads("".join(x.function.arguments or "" for x in pieces))
        assert "".join(x.function.name or "" for x in pieces) == "weather" and args == expected
        assert len(downloaded) == 1
    if tool == "mlflow":
        for _ in range(60):
            if received:
                break
            time.sleep(.1)
        mlflow.flush_trace_async_logging()
    else:
        lf.flush()
        received.extend((s.name, dict(s.attributes or {})) for s in recorder.get_finished_spans())
        lf.shutdown()
    receiver.shutdown()

traces = []
for name, attrs in received:
    fields = [k for k in attrs if k in ("langfuse.observation.output", "mlflow.spanOutputs")]
    output = "\n".join(str(attrs[k]) for k in fields)
    traces.append({"name": name, "output_fields": fields,
                   "weather_in_output": "weather" in output,
                   "city_in_output": expected["city"] in output})
print(json.dumps({"wrapper": tool, "openai": version("openai"),
                  "wrapper_version": version("mlflow-tracing" if tool == "mlflow" else "langfuse"),
                  "client_requests": len(downloaded), "live_requests": 0,
                  "transport": "SSE" if stream else "JSON", "traces": traces}, sort_keys=True))
assert len(traces) == 1
assert any(s["weather_in_output"] and s["city_in_output"] for s in traces), "Missing recorded tool output"
