"""The models of every provider: the requests each client sends (endpoint, key,
payload) and how their answers come back to the agent, against a local stand-in
for the providers' APIs (a real HTTP server on this computer, no network)."""
import contextlib
import dataclasses
import json
import os
import re
import subprocess
import sys
import threading
import types
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / "src", ROOT / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from openstrand import agent, providers  # noqa: E402


@pytest.fixture(autouse=True)
def nothing_forbidden(monkeypatch):
    """These tests are about the clients themselves. What Settings > Models forbids
    (providers.POLICY, set once agent_settings is imported) has tests of its own."""
    monkeypatch.setattr(providers, "POLICY", None)


@pytest.fixture
def server(monkeypatch):
    """A local API: answers queued in .answers ((status, body)), requests kept in .seen."""
    seen, answers = [], []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()},
                         "body": body})
            status, reply = answers.pop(0)
            out = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def do_GET(self):  # a model list
            seen.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": None})
            status, reply = answers.pop(0)
            out = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *args):
            pass
    http = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    yield type("Server", (), {"url": f"http://127.0.0.1:{http.server_port}", "seen": seen, "answers": answers})
    http.shutdown()


def local(provider, server, path=""):
    """The provider, its API on the local server."""
    return dataclasses.replace(providers.PROVIDERS[provider], base_url=server.url + path)


def test_every_model_has_a_provider_a_price_and_an_alias_that_resolves():
    assert providers.resolve("sonnet") == "claude-sonnet-5-5" and providers.resolve("grok") == "grok-4.7"
    assert providers.resolve("kimi") == "kimi-k3.1-pro" and providers.resolve("deepseek") == "deepseek-flash"
    assert providers.resolve("qwen") == "qwen3.8-max" and providers.resolve("gpt") == "gpt-6.1-terra"
    assert providers.resolve("gemini") == providers.resolve("neon") == "gemini-4-neon"
    assert [providers.resolve(a) for a in ("carbon", "argon", "hydrogen")] == [
        "gemini-4-carbon", "gemini-4-argon", "gemini-4-hydrogen"]
    for model in providers.MODELS.values():
        assert model.provider in providers.PROVIDERS and len(model.prices) == 4 and model.id in agent.PRICES
    with pytest.raises(ValueError, match="unknown model"):
        providers.resolve("gpt-9")
    endpoints = {p.key: (p.api, p.base_url, p.env) for p in providers.PROVIDERS.values()}
    assert endpoints["openai"] == ("responses", "https://api.openai.com/v1", "OPENAI_API_KEY")
    assert endpoints["xai"] == ("responses", "https://api.x.ai/v1", "XAI_API_KEY")
    assert endpoints["google"] == ("gemini", "https://generativelanguage.googleapis.com/v1beta", "GEMINI_API_KEY")
    assert endpoints["moonshot"] == ("anthropic-compatible", "https://api.moonshot.ai/anthropic", "MOONSHOT_API_KEY")
    assert endpoints["deepseek"] == ("anthropic-compatible", "https://api.deepseek.com/anthropic", "DEEPSEEK_API_KEY")
    assert endpoints["qwen"] == ("anthropic-compatible", "https://dashscope-intl.aliyuncs.com/apps/anthropic",
                                 "DASHSCOPE_API_KEY")


def test_the_key_comes_from_the_environment_then_the_settings(monkeypatch):
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="set XAI_API_KEY, or add it in OpenStrand Studio under Settings > Models"):
        providers.api_key("xai", {})
    assert providers.api_key("xai", {"xai": "xai-saved"}) == "xai-saved"
    monkeypatch.setenv("XAI_API_KEY", "xai-env")
    assert providers.api_key("xai", {"xai": "xai-saved"}) == "xai-env"


# ------------------------------------------------------------ Responses API
def test_grok_runs_the_agent_loop_on_the_responses_api(tmp_path, server):
    server.answers[:] = [
        (200, {"id": "resp_1", "status": "completed", "model": "grok-4.7", "output": [
            {"type": "reasoning", "id": "rs_1", "summary": [{"type": "summary_text", "text": "Look at the knots."}],
             "encrypted_content": "gAAAA-secret"},
            {"type": "function_call", "id": "fc_1", "call_id": "call_1", "name": "knot_library", "arguments": "{}"}],
            "usage": {"input_tokens": 1200, "output_tokens": 80, "input_tokens_details": {"cached_tokens": 200}}}),
        (200, {"id": "resp_2", "status": "completed", "model": "grok-4.7", "output": [
            {"type": "message", "id": "msg_2", "role": "assistant", "status": "completed",
             "content": [{"type": "output_text", "text": "I know five knots.", "annotations": []}]}],
            "usage": {"input_tokens": 1500, "output_tokens": 20, "input_tokens_details": {"cached_tokens": 1000}}}),
    ]
    client = providers.ResponsesClient(local("xai", server, "/v1"), "xai-test")
    seen = server.seen
    events = []
    runner = agent.Agent(client, tmp_path, model="grok-4.7", on_event=events.append, effort="max")
    done = runner.run("which knots can you tie?")
    assert done["ok"] and done["text"] == "I know five knots." and len(seen) == 2
    first, second = seen[0], seen[1]
    assert first["path"] == "/v1/responses" and first["headers"]["authorization"] == "Bearer xai-test"
    body = first["body"]
    assert body["model"] == "grok-4.7" and body["store"] is False and body["include"] == ["reasoning.encrypted_content"]
    assert body["reasoning"]["effort"] == "xhigh" and "OpenStrand Studio" in body["instructions"]
    assert body["input"] == [{"role": "user", "content": [{"type": "input_text", "text": "which knots can you tie?"}]}]
    assert body["tools"].pop() == {"type": "web_search"}  # xAI's own search, beside the agent's tools
    names = {t["name"] for t in body["tools"]}
    assert "knot_library" in names and "web_search" not in names
    assert all(t["type"] == "function" and "parameters" in t for t in body["tools"])
    # The second request: the reasoning and the call sent back as they came, then the tool's output.
    items = second["body"]["input"]
    assert items[1]["type"] == "reasoning" and items[1]["encrypted_content"] == "gAAAA-secret"
    assert items[2] == {"type": "function_call", "id": "fc_1", "call_id": "call_1", "name": "knot_library",
                        "arguments": "{}"}
    assert items[3]["type"] == "function_call_output" and items[3]["call_id"] == "call_1"
    assert "Overhand" in items[3]["output"]
    assert any(e["type"] == "thinking" and e["text"] == "Look at the knots." for e in events)
    # Cost at Grok's prices: input less what was cached, cached, output.
    expected = ((1000 + 500) * 2.00 + (200 + 1000) * 0.50 + (80 + 20) * 6.00) / 1_000_000
    assert abs(done["cost"] - round(expected, 4)) < 1e-6 and done["model"] == "grok-4.7"


def test_gpt_sends_tool_pictures_as_the_next_message_and_retries_an_effort_it_lacks(server):
    messages = [{"role": "user", "content": "make a heart"},
                {"role": "assistant", "content": [{"type": "text", "text": "Rendering."},
                                                  {"type": "tool_use", "id": "call_9", "name": "render", "input": {}}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "call_9", "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "iVBOR"}},
                    {"type": "text", "text": "rendered"}]}]}]
    items = providers.responses_input(messages)
    assert items[1] == {"role": "assistant", "content": "Rendering."}
    assert items[2]["type"] == "function_call" and items[2]["call_id"] == "call_9"
    assert items[3]["type"] == "function_call_output" and "rendered" in items[3]["output"]
    assert items[4]["role"] == "user" and items[4]["content"][1] == {
        "type": "input_image", "image_url": "data:image/png;base64,iVBOR"}
    # An effort the model does not take: asked again at high.
    seen = server.seen
    server.answers[:] = [(400, {"error": {"message": "Unsupported value: 'xhigh' for reasoning effort"}}),
                         (200, {"status": "completed", "output": [{"type": "message", "content": [
                             {"type": "output_text", "text": "ok"}]}], "usage": {"input_tokens": 10,
                                                                                  "output_tokens": 2}})]
    client = providers.ResponsesClient(local("openai", server, "/v1"), "sk-test")
    message = client.messages.create(model="gpt-6.1-terra", max_tokens=1000, system=[{"type": "text", "text": "hi"}],
                                     tools=[], messages=[{"role": "user", "content": "hi"}],
                                     output_config={"effort": "xhigh"})
    assert [s["body"]["reasoning"]["effort"] for s in seen] == ["xhigh", "high"]
    assert seen[0]["path"] == "/v1/responses" and message.stop_reason == "end_turn"
    # A refused key: the provider's own message, with its status.
    server.answers[:] = [(401, {"error": {"message": "Incorrect API key provided"}})]
    client = providers.ResponsesClient(local("openai", server, "/v1"), "sk-bad")
    with pytest.raises(providers.ProviderError, match="401: Incorrect API key"):
        client.messages.create(model="gpt-6.1-terra", messages=[{"role": "user", "content": "hi"}])


# ------------------------------------------------ Anthropic-compatible APIs
@pytest.mark.parametrize("model, path", [
    ("kimi-k3.1-pro", "/anthropic"), ("deepseek-flash", "/anthropic"), ("qwen3.8-max", "/apps/anthropic")])
def test_kimi_deepseek_and_qwen_use_their_anthropic_compatible_endpoints(model, path, server, tmp_path):
    anthropic = pytest.importorskip("anthropic")
    real = providers.client_for(model, "sk-test-key")  # the provider's own endpoint
    assert str(real._client.base_url).rstrip("/") == providers.provider_of(model).base_url
    server.answers[:] = [(200, {"id": "msg_1", "type": "message", "role": "assistant", "model": model,
                                "stop_reason": "end_turn", "stop_sequence": None,
                                "content": [{"type": "text", "text": "done"}],
                                "usage": {"input_tokens": 10, "output_tokens": 3}})]
    client = providers.CompatClient(providers.compatible_sdk(anthropic, "sk-test-key", server.url + path))
    runner = agent.Agent(client, tmp_path, model=model)
    params = dict(model=model, max_tokens=20000, system=runner.system(), tools=runner.tools(),
                  messages=[{"role": "user", "content": "hi"}], thinking={"type": "adaptive", "display": "summarized"},
                  output_config={"effort": "medium"})
    answer = client.messages.create(**params)
    assert answer.content[0].text == "done" and len(server.seen) == 1
    sent = server.seen[0]
    assert sent["path"] == path + "/v1/messages"
    assert sent["headers"]["x-api-key"] == "sk-test-key" and sent["headers"]["authorization"] == "Bearer sk-test-key"
    body = sent["body"]
    assert body["model"] == model and "output_config" not in body
    assert body["thinking"] == {"type": "enabled", "budget_tokens": 8000}
    # DeepSeek's endpoint runs web_search itself. Kimi's and Qwen's have none: there it is a tool of
    # the agent's, offered when the client can ask the provider's other API (this one cannot).
    own = [t for t in body["tools"] if "input_schema" not in t]
    assert own == ([providers.WEB_SEARCH] if model == "deepseek-flash" else [])
    assert runner.web is (model == "deepseek-flash")
    assert (real.searcher is not None) is (model != "deepseek-flash")


def compat_answer(model):
    return (200, {"id": "msg_1", "type": "message", "role": "assistant", "model": model, "stop_reason": "end_turn",
                  "stop_sequence": None, "content": [{"type": "text", "text": "done"}],
                  "usage": {"input_tokens": 10, "output_tokens": 3}})


PICTURE = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "iVBOR"}}


@pytest.mark.parametrize("model, refusal, leave_out", [
    # Kimi K3.1 always thinks: a thinking setting may be refused.
    ("kimi-k3.1-pro", "thinking.budget_tokens is not supported for this model", "thinking"),
    # Alibaba lists Qwen3.8 Max as text only: a picture may be refused.
    ("qwen3.8-max", "The model does not support image input.", "pictures"),
])
def test_a_compatible_endpoint_that_refuses_thinking_or_pictures_is_asked_again_without(model, refusal, leave_out,
                                                                                        server):
    anthropic = pytest.importorskip("anthropic")
    server.answers[:] = [(400, {"type": "error", "error": {"type": "invalid_request_error", "message": refusal}}),
                         compat_answer(model), compat_answer(model)]
    client = providers.CompatClient(providers.compatible_sdk(anthropic, "sk-test-key", server.url + "/anthropic"))
    messages = [{"role": "user", "content": [PICTURE, {"type": "text", "text": "make this knot"}]},
                {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "render", "input": {}}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1",
                                              "content": [PICTURE, {"type": "text", "text": "rendered"}]}]}]
    params = dict(model=model, max_tokens=20000, messages=messages, output_config={"effort": "high"},
                  thinking={"type": "adaptive", "display": "summarized"})
    assert client.messages.create(**params).content[0].text == "done"
    first, second = (s["body"] for s in server.seen)
    assert first["thinking"]["type"] == "enabled" and first["messages"][0]["content"][0]["type"] == "image"
    if leave_out == "thinking":
        assert "thinking" not in second and second["messages"] == first["messages"]
    else:
        assert second["thinking"] == first["thinking"]
        assert second["messages"][0]["content"][0] == {"type": "text", "text": providers.NO_PICTURE}
        assert second["messages"][2]["content"][0]["content"][0] == {"type": "text", "text": providers.NO_PICTURE}
        assert second["messages"][1] == first["messages"][1]  # the model's own turn: as it was
    # Remembered: the next request is sent without it at once.
    client.messages.create(**params)
    assert len(server.seen) == 3 and server.seen[2]["body"] == second
    assert client.leave_out == {leave_out} and messages[0]["content"][0] is PICTURE  # the history is not changed


@pytest.mark.parametrize("message, what", [
    ("thinking.budget_tokens is not supported for this model", "thinking"),
    ("This model does not support thinking", "thinking"),
    ("The model does not support image input.", "pictures"),
    ("qwen3.8-max is a text-only model", "pictures"),
    ("Image input is not supported", "pictures"),
    # A wrong value, not a feature the endpoint lacks: raised, nothing left out.
    ("image exceeds the maximum allowed size of 5 MB", None),
    ("thinking.budget_tokens: must be less than max_tokens", None),
    ("budget_tokens must be between 1024 and 32000", None),
    ("image format not supported: image/webp", None),
    ("Invalid image: could not decode", None),
    # One picture's type the endpoint does not take: the rest (PNGs) are still sent.
    ("Unsupported image type: image/webp", None),
    ("Error code: 400 - {'type': 'error', 'error': {'type': 'invalid_request_error', "
     "'message': 'Unsupported image type: image/webp'}}", None),
    ("webp images are not supported", None),
    ("unsupported media type", None),
    ("Error code: 400 - {'type': 'error', 'error': {'type': 'invalid_request_error', "
     "'message': 'The model does not support image input.'}}", "pictures"),
    ("max_tokens: must be at most 8192", None),
])
def test_only_a_feature_the_endpoint_does_not_take_is_left_out(message, what):
    request = {"thinking": {"type": "enabled", "budget_tokens": 8000},
               "messages": [{"role": "user", "content": [PICTURE, {"type": "text", "text": "hi"}]}]}
    assert providers.refused(message, request) == what


def test_a_compatible_endpoint_error_about_something_else_is_not_retried(server):
    anthropic = pytest.importorskip("anthropic")
    server.answers[:] = [(400, {"type": "error", "error": {"type": "invalid_request_error",
                                                           "message": "max_tokens: must be at most 8192"}})]
    client = providers.CompatClient(providers.compatible_sdk(anthropic, "sk-test-key", server.url + "/anthropic"))
    with pytest.raises(anthropic.BadRequestError):
        client.messages.create(model="deepseek-flash", max_tokens=20000, thinking={"type": "adaptive"},
                               messages=[{"role": "user", "content": [PICTURE]}])
    assert len(server.seen) == 1 and client.leave_out == set()
    # A refusal of pictures when none were sent: not something to leave out either.
    server.answers[:] = [(400, {"type": "error", "error": {"type": "invalid_request_error",
                                                           "message": "image input is not supported"}})]
    with pytest.raises(anthropic.BadRequestError):
        client.messages.create(model="deepseek-flash", max_tokens=20000, messages=[{"role": "user", "content": "hi"}])
    assert len(server.seen) == 2 and client.leave_out == set()


def test_agent_still_uses_anthropic_itself():
    anthropic = pytest.importorskip("anthropic")
    client = providers.client_for("claude-sonnet-5-5", "sk-ant-test")
    assert type(client) is anthropic.Anthropic and "api.anthropic.com" in str(client.base_url)
    assert isinstance(providers.client_for("gpt-6-astra", "sk"), providers.ResponsesClient)
    assert isinstance(providers.client_for("kimi", "sk"), providers.CompatClient)
    assert isinstance(providers.client_for("neon", "AIza-test"), providers.GeminiClient)


# ------------------------------------------------------------ the Gemini API
def gemini_answer(parts, finish="STOP", usage=None):
    return {"candidates": [{"content": {"role": "model", "parts": parts}, "finishReason": finish}],
            "usageMetadata": usage or {"promptTokenCount": 10, "candidatesTokenCount": 2},
            "modelVersion": "gemini-4-neon", "responseId": "r1"}


# ------------------------------------------------------- web search, every model
def test_every_offered_model_has_a_web_search():
    for model in providers.BUILTIN.values():
        assert agent.web_tools(model.id), model.id
        p = providers.PROVIDERS[model.provider]
        assert all(providers.host_of(u) == providers.host_of(p.base_url) for u in p.search_urls)  # the key stays home
        assert bool(p.search_urls) is (p.web == "ask")


def searches_of(events):
    return [(e["type"], e["name"], e.get("query"), [p["url"] for p in e.get("pages", [])]) for e in events
            if e["type"] in ("search", "search_result")]


def test_gpt_searches_the_web_and_the_search_goes_back_counted_and_shown(tmp_path, server):
    search = {"type": "web_search_call", "id": "ws_1", "status": "completed",
              "action": {"type": "search", "query": "zeppelin bend"}}
    opened = {"type": "web_search_call", "id": "ws_2", "status": "completed",
              "action": {"type": "open_page", "url": "https://example.org/zeppelin"}}
    usage = {"input_tokens": 100, "output_tokens": 10}
    server.answers[:] = [
        (200, {"status": "completed", "usage": usage, "output": [search, opened, {
            "type": "function_call", "id": "fc", "call_id": "c1", "name": "knot_library", "arguments": "{}"}]}),
        (200, {"status": "completed", "usage": usage, "output": [{"type": "message", "content": [
            {"type": "output_text", "text": "Two loops.", "annotations": [
                {"type": "url_citation", "url": "https://example.org/zeppelin", "title": "Zeppelin"}]}]}]})]
    events = []
    client = providers.ResponsesClient(local("openai", server, "/v1"), "sk-test")
    runner = agent.Agent(client, tmp_path, model="gpt-6.1-terra", on_event=events.append)
    done = runner.run("what is a zeppelin bend?")
    assert done["ok"] and {"type": "web_search"} in server.seen[0]["body"]["tools"]
    assert server.seen[1]["body"]["input"][1:3] == [search, opened]
    assert searches_of(events) == [("search", "web_search", "zeppelin bend", []), ("search_result", "web_search", None, []),
                                   ("search", "web_fetch", "https://example.org/zeppelin", []),
                                   ("search_result", "web_fetch", None, ["https://example.org/zeppelin"])]
    assert done["cost"] == pytest.approx((200 * 1 + 20 * 5) / 1e6 + 0.01, abs=1e-4)  # opening a page is free
    system = server.seen[0]["body"]["instructions"]
    assert "search the web and read a good page" in system and "web_fetch" not in system


def test_gemini_searches_are_counted_and_its_pages_shown(server):
    call = {"toolCall": {"id": "t1", "toolType": "GOOGLE_SEARCH_WEB", "args": {"queries": ["box stitch", "gimp"]}},
            "thoughtSignature": "s"}
    done = {"toolResponse": {"id": "t1", "toolType": "GOOGLE_SEARCH_WEB", "response": {}}}
    function = {"functionCall": {"id": "f1", "name": "render", "args": {}}}
    message = providers.gemini_message(gemini_answer([call, done, function], usage={
        "promptTokenCount": 10, "toolUsePromptTokenCount": 90, "candidatesTokenCount": 1}), "gemini-4-neon")
    assert message.usage.server_tool_use.web_search_requests == 2 and message.usage.input_tokens == 100
    assert message.content[0].input == {"query": "box stitch · gimp"} and message.stop_reason == "tool_use"
    assert message.content[-1].items == [call, done, function]  # sent back as they came
    answer = gemini_answer([{"text": "A square stitch."}])
    answer["candidates"][0].update(
        groundingMetadata={"webSearchQueries": ["box stitch"], "groundingChunks": [
            {"web": {"uri": "https://example.org/a", "title": "Box stitch"}}]},
        urlContextMetadata={"urlMetadata": [
            {"retrievedUrl": "https://example.org/b", "urlRetrievalStatus": "URL_RETRIEVAL_STATUS_SUCCESS"},
            {"retrievedUrl": "https://example.org/c", "urlRetrievalStatus": "URL_RETRIEVAL_STATUS_ERROR"}]})
    message = providers.gemini_message(answer, "gemini-4-neon")
    pages = [p for b in message.content if b.type.endswith("tool_result") for p in agent.pages_of(b.content)]
    assert pages == [{"title": "Box stitch", "url": "https://example.org/a"},
                     {"title": "https://example.org/b", "url": "https://example.org/b"}]


def answered(output, **more):
    return dict({"status": "completed", "usage": {}, "output": output}, **more)


SEARCH = {"type": "web_search_call", "action": {"type": "search", "query": "box stitch"}}
OPENED = {"type": "web_search_call", "action": {"type": "open_page", "url": "https://example.org/a"}}


def test_only_the_searches_a_provider_charges_for_are_paid():
    paid = lambda data, model: providers.responses_message(data, model).usage.server_tool_use.web_search_requests
    both = [SEARCH, OPENED]
    assert paid(answered(both), "gpt-6.1-terra") == 1
    assert paid(answered(both + [SEARCH], tool_usage={"web_search": {"num_requests": 1}}), "gpt-6.1-terra") == 1
    assert paid(answered(both, tool_usage={"web_search": {"num_requests": 0}}), "gpt-6.1-terra") == 0
    assert paid(answered(both), "grok-4.7") == 2  # it does not say: counted whole


def test_the_pages_cited_stay_when_the_last_step_opened_one():
    said = {"type": "message", "content": [{"type": "output_text", "text": "x", "annotations": [
        {"type": "url_citation", "url": "https://example.org/a", "title": "Page A"},
        {"type": "url_citation", "url": "https://example.org/b", "title": "Page B"}]}]}
    pages = lambda output: [[p["title"] for p in agent.pages_of(b.content)] for b in
                            providers.responses_message(answered(output), "gpt-6.1-terra").content
                            if b.type.endswith("tool_result")]
    assert pages([SEARCH, OPENED, said]) == [["Page A", "Page B"], ["Page A"]]
    assert pages([OPENED, said]) == [["Page A", "Page B"]]
    assert pages([SEARCH, OPENED]) == [[], ["https://example.org/a"]]


SUGGESTIONS = """<style>.chip { display: inline-block; }</style><div class="container"><svg><path d="M0"/></svg>
<div class="carousel"><a class="chip" href="https://vertexaisearch.cloud.google.com/x?a=1&amp;b=2">box
 stitch &amp; gimp</a><a class="chip" href="javascript:alert(1)">no</a></div></div>"""


def test_the_searches_google_offers_come_with_its_answer():
    answer = gemini_answer([{"text": "A square stitch."}])
    answer["candidates"][0]["groundingMetadata"] = {
        "webSearchQueries": ["box stitch"], "searchEntryPoint": {"renderedContent": SUGGESTIONS}}
    events = []
    runner = agent.Agent(object(), ".", model="gemini-4-neon", on_event=events.append)
    for block in providers.gemini_message(answer, "gemini-4-neon").content:
        runner.report(block)
    (found,) = [e for e in events if e["type"] == "search_result"]
    assert found["suggestions"] == [{"title": "box stitch & gimp",
                                     "url": "https://vertexaisearch.cloud.google.com/x?a=1&b=2"}]


def test_kimi_is_asked_to_name_the_pages_it_found(server):
    found = answered([{"type": "web_search_call", "action": {
        "type": "search", "query": "pipa", "sources": [{"type": "url", "url": "https://example.org/pipa"}]}},
        {"type": "message", "content": [{"type": "output_text", "text": "Four wraps."}]}])
    search = lambda key, model: providers.WebSearcher(dataclasses.replace(
        local(key, server), search_urls=(server.url,)), "k", model).search("pipa")
    server.answers[:] = [(200, found), (200, found), (400, {"error": {"message": "unknown field include"}}), (200, found)]
    message = search("moonshot", "kimi-k3.1-pro")
    assert [p["url"] for b in message.content if b.type.endswith("tool_result")
            for p in agent.pages_of(b.content)] == ["https://example.org/pipa"]
    search("qwen", "qwen3.8-max")
    search("moonshot", "kimi-k3.1-pro")  # an address that does not know it is asked without
    assert [s["body"].get("include") for s in server.seen] == [["web_search_call.action.sources"], None,
                                                               ["web_search_call.action.sources"], None]


@pytest.mark.parametrize("model, client, refusal, good", [
    ("gemini-4-neon", lambda s: providers.GeminiClient(local("google", s), "k"),
     "Built-in tools ({google_search}) and Function Calling cannot be combined in the same request.",
     gemini_answer([{"text": "ok"}])),
    ("grok-4.7", lambda s: providers.ResponsesClient(local("xai", s), "k"), "tool type web_search is not enabled",
     {"status": "completed", "output": [{"type": "message", "content": [{"type": "output_text", "text": "ok"}]}]})])
def test_an_api_that_refuses_its_web_search_is_asked_again_without_it(model, client, refusal, good, tmp_path, server):
    server.answers[:] = [(400, {"error": {"message": refusal}}), (200, good)]
    events = []
    runner = agent.Agent(client(server), tmp_path, model=model, on_event=events.append)
    assert runner.run("hi")["ok"] and runner.web is False and len(server.seen) == 2
    assert not re.search("web_search|googleSearch|toolConfig", json.dumps(server.seen[1]["body"]["tools"]))
    assert [e for e in events if e["type"] == "note" and "continuing without it" in e["text"]
            and "Anthropic" not in e["text"]]


def compat_reply(model, content, stop):
    status, body = compat_answer(model)
    return status, dict(body, content=content, stop_reason=stop)


@pytest.mark.parametrize("model", ["kimi-k3.1-pro", "qwen3.8-max"])
def test_kimi_and_qwen_search_through_their_other_api(model, server, tmp_path, monkeypatch):
    pytest.importorskip("anthropic")
    monkeypatch.setenv("OPENSTRAND_TEST_API", server.url)
    ask = [{"type": "tool_use", "id": "tu1", "name": "web_search", "input": {"query": "pipa knot"}}]
    found = {"status": "completed", "usage": {"input_tokens": 1000, "output_tokens": 100}, "output": [
        {"type": "web_search_call", "id": "w", "action": {"type": "search", "query": "pipa knot"}},
        {"type": "message", "content": [{"type": "output_text", "text": "Four figure-eight wraps.", "annotations": [
            {"type": "url_citation", "url": "https://example.org/pipa", "title": "Pipa"}]}]}]}
    server.answers[:] = [compat_reply(model, ask, "tool_use"), (200, found),
                         compat_reply(model, [{"type": "text", "text": "Done."}], "end_turn"),
                         ]
    events = []
    runner = agent.Agent(providers.client_for(model, "sk-key"), tmp_path, model=model, on_event=events.append)
    done = runner.run("tell me of the pipa knot, my secret project")
    assert done["ok"] and [s["path"] for s in server.seen] == ["/v1/messages", "/responses", "/v1/messages"]
    searched = server.seen[1]
    assert searched["headers"]["authorization"] == "Bearer sk-key" and searched["body"]["tools"] == [{"type": "web_search"}]
    assert "pipa knot" in searched["body"]["input"] and "secret project" not in json.dumps(searched["body"])
    result = server.seen[2]["body"]["messages"][-1]["content"][0]
    assert result["tool_use_id"] == "tu1" and "Four figure-eight wraps." in json.dumps(result["content"])
    assert searches_of(events) == [("search", "web_search", "pipa knot", []),
                                   ("search_result", "web_search", None, ["https://example.org/pipa"])]
    price = providers.provider_of(model).search_price
    assert runner.searches == 1 and runner.cost == pytest.approx(
        price + (1020 * agent.PRICES[model][0] + 106 * agent.PRICES[model][1]) / 1e6)


def test_a_search_that_fails_does_not_end_the_request_and_qwen_tries_its_second_address(server, tmp_path):
    p = dataclasses.replace(local("qwen", server), search_urls=(server.url + "/one", server.url + "/two"))
    searcher = providers.WebSearcher(p, "k", "qwen3.8-max")
    good = {"status": "completed", "output": [{"type": "message", "content": [{"type": "output_text", "text": "yes"}]}]}
    server.answers[:] = [(404, {"error": {"message": "Not Found"}}), (400, {"error": {"message": "unknown field store"}}),
                         (200, good), (200, good)]
    assert searcher.search("a") and searcher.search("b")
    assert [s["path"] for s in server.seen] == ["/one/responses"] + ["/two/responses"] * 3
    assert "store" in server.seen[1]["body"] and "store" not in server.seen[2]["body"]
    events = []
    client = type("Client", (), {"searcher": searcher})()
    runner = agent.Agent(client, tmp_path, model="qwen3.8-max", on_event=events.append)
    block = type("Block", (), {"id": "t", "name": "web_search", "input": {"query": "x"}})()
    server.answers[:] = [(500, {"error": {"message": "busy"}})]
    result = runner.tool(block)
    assert result["is_error"] and "work with what you know" in result["content"] and events[-1]["ok"] is False
    runner.asked_web = agent.MAX_ASKED
    assert "the most there are" in runner.tool(block)["content"]


def test_no_search_is_paid_for_once_the_money_limit_is_passed(server, tmp_path):
    searcher = providers.WebSearcher(dataclasses.replace(local("qwen", server), search_urls=(server.url,)), "k",
                                     "qwen3.8-max")
    runner = agent.Agent(type("Client", (), {"searcher": searcher})(), tmp_path, model="qwen3.8-max", max_cost=0.5)
    block = type("Block", (), {"id": "t", "name": "web_search", "input": {"query": "x"}})()
    server.answers[:] = [(200, answered([{"type": "message", "content": [{"type": "output_text", "text": "yes"}]}]))]
    assert runner.tool(block)["content"] == "yes"
    runner.cost = 0.51  # the answer that asked for the next one took it past the limit
    result = runner.tool(block)
    assert result["is_error"] and "$0.50 limit" in result["content"] and len(server.seen) == 1


@pytest.mark.parametrize("model", ["gemini-4-neon", "gemini-4-carbon", "gemini-4-argon", "gemini-4-hydrogen"])
def test_gemini_4_runs_the_agent_loop_on_the_gemini_api(model, tmp_path, server):
    server.answers[:] = [
        (200, gemini_answer([
            {"text": "Look at the knots.", "thought": True},
            {"functionCall": {"id": "fc-1", "name": "knot_library", "args": {}}, "thoughtSignature": "sig-AAA"}],
            usage={"promptTokenCount": 1200, "cachedContentTokenCount": 200, "candidatesTokenCount": 30,
                   "thoughtsTokenCount": 50})),
        (200, gemini_answer([{"text": "I know five knots.", "thoughtSignature": "sig-BBB"}],
                            usage={"promptTokenCount": 1500, "cachedContentTokenCount": 1000,
                                   "candidatesTokenCount": 20})),
    ]
    client = providers.GeminiClient(local("google", server, "/v1beta"), "AIza-test")
    events = []
    runner = agent.Agent(client, tmp_path, model=model, on_event=events.append, effort="max")
    done = runner.run("which knots can you tie?")
    assert done["ok"] and done["text"] == "I know five knots." and len(server.seen) == 2
    first, second = server.seen
    assert first["path"] == f"/v1beta/models/{model}:generateContent"  # the key is not in the URL
    assert first["headers"]["x-goog-api-key"] == "AIza-test" and "authorization" not in first["headers"]
    body = first["body"]
    assert "OpenStrand Studio" in body["systemInstruction"]["parts"][0]["text"]
    assert body["contents"] == [{"role": "user", "parts": [{"text": "which knots can you tie?"}]}]
    assert body["generationConfig"]["thinkingConfig"] == {"includeThoughts": True, "thinkingLevel": "high"}
    # Its thinking counts against its output limit: room for that as well as the answer.
    assert body["generationConfig"]["maxOutputTokens"] == providers.GEMINI_OUTPUT > 20000
    declarations, *web = body["tools"]
    names = {f["name"] for f in declarations["functionDeclarations"]}
    assert "knot_library" in names and "web_search" not in names
    # Google's own search and page reader; beside functions the API wants the flag.
    assert web == [{"googleSearch": {}}, {"urlContext": {}}]
    assert body["toolConfig"] == {"includeServerSideToolInvocations": True} and runner.web is True
    # The second request: the model's parts back as they came (its thought signature with them),
    # then the tool's output as a function response naming the call.
    contents = second["body"]["contents"]
    assert contents[1] == {"role": "model", "parts": [
        {"text": "Look at the knots.", "thought": True},
        {"functionCall": {"id": "fc-1", "name": "knot_library", "args": {}}, "thoughtSignature": "sig-AAA"}]}
    (response,) = contents[2]["parts"]
    assert response["functionResponse"]["name"] == "knot_library" and response["functionResponse"]["id"] == "fc-1"
    assert "Overhand" in response["functionResponse"]["response"]["output"]
    assert any(e["type"] == "thinking" and e["text"] == "Look at the knots." for e in events)
    # Cost at the model's prices: thinking is billed as output.
    p_in, p_out, _, p_read = providers.PRICES[model]
    expected = ((1000 + 500) * p_in + (200 + 1000) * p_read + (30 + 50 + 20) * p_out) / 1_000_000
    assert abs(done["cost"] - round(expected, 4)) < 1e-6 and done["model"] == model


def test_gemini_gets_tool_pictures_and_answers_without_call_ids(server):
    messages = [{"role": "user", "content": "make a heart"},
                {"role": "assistant", "content": [{"type": "text", "text": "Rendering."},
                                                  {"type": "tool_use", "id": "gemini_call_1", "name": "render",
                                                   "input": {"scale": 2}}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "gemini_call_1", "is_error": True,
                                              "content": [{"type": "image", "source": {
                                                  "type": "base64", "media_type": "image/png", "data": "iVBOR"}},
                                                  {"type": "text", "text": "rendered"}]}]}]
    contents = providers.gemini_contents(messages)
    assert contents[1] == {"role": "model", "parts": [{"text": "Rendering."},
                                                      {"functionCall": {"name": "render", "args": {"scale": 2}}}]}
    parts = contents[2]["parts"]
    assert parts[0] == {"functionResponse": {"name": "render", "response": {
        "error": "(the picture follows the tool results)\nrendered"}}}
    assert parts[-1] == {"inlineData": {"mimeType": "image/png", "data": "iVBOR"}}
    # A model that cannot see: the picture said in words, none sent.
    blind = providers.gemini_contents(messages, vision=False)
    assert not any("inlineData" in p for c in blind for p in c["parts"])
    # Calls without ids get ours, which never go back to the API.
    message = providers.gemini_message(gemini_answer([{"functionCall": {"name": "render", "args": {}}},
                                                      {"functionCall": {"name": "check", "args": None}}]), "neon")
    calls = [b for b in message.content if b.type == "tool_use"]
    assert [c.id for c in calls] == ["gemini_call_1", "gemini_call_2"] and calls[1].input == {}
    assert message.stop_reason == "tool_use"
    assert providers.gemini_message(gemini_answer([], finish="SAFETY"), "neon").stop_reason == "refusal"
    assert providers.gemini_message(gemini_answer([{"text": "abc"}], finish="MAX_TOKENS"),
                                    "neon").stop_reason == "max_tokens"


def test_gemini_retries_a_thinking_level_it_lacks_and_reports_a_refused_key(server):
    server.answers[:] = [(400, {"error": {"code": 400, "message": "thinking_level 'low' is not supported",
                                          "status": "INVALID_ARGUMENT"}}),
                         (200, gemini_answer([{"text": "ok"}]))]
    client = providers.GeminiClient(local("google", server, "/v1beta"), "AIza-test")
    message = client.messages.create(model="gemini-4-hydrogen", max_tokens=1000, messages=[
        {"role": "user", "content": "hi"}], output_config={"effort": "low"})
    assert message.content[0].text == "ok" and message.stop_reason == "end_turn"
    levels = [s["body"]["generationConfig"]["thinkingConfig"].get("thinkingLevel") for s in server.seen]
    assert levels == ["low", None]
    assert "systemInstruction" not in server.seen[0]["body"] and "tools" not in server.seen[0]["body"]
    # An output limit past what the model writes: asked again at its own.
    server.seen.clear()
    server.answers[:] = [(400, {"error": {"code": 400, "message": "The requested max output tokens (32768) "
                                          "exceeds the model limit (8192).", "status": "INVALID_ARGUMENT"}}),
                         (200, gemini_answer([{"text": "ok"}]))]
    client.messages.create(model="gemini-4-hydrogen", max_tokens=1000, messages=[{"role": "user", "content": "hi"}])
    assert [s["body"]["generationConfig"].get("maxOutputTokens") for s in server.seen] == [32768, None]
    server.answers[:] = [(400, {"error": {"code": 400, "message": "API key not valid. Please pass a valid API key.",
                                          "status": "INVALID_ARGUMENT"}})]
    client = providers.GeminiClient(local("google", server, "/v1beta"), "AIza-bad")
    with pytest.raises(providers.ProviderError, match="400: API key not valid"):
        client.messages.create(model="gemini-4-neon", messages=[{"role": "user", "content": "hi"}])


# ------------------------------------------------------------ safe requests
MESSAGE = {"id": "msg_1", "type": "message", "role": "assistant", "model": "m", "stop_reason": "end_turn",
           "stop_sequence": None, "content": [{"type": "text", "text": "done"}],
           "usage": {"input_tokens": 1, "output_tokens": 1}}


@pytest.fixture
def start(monkeypatch):
    """start(answer=..., redirect_to=...): a local server that keeps every request it gets (its
    headers as sent, repeats included); it answers with a JSON body, or redirects elsewhere."""
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    servers = []

    def start_server(answer=None, redirect_to=None):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def reply(self):
                length = int(self.headers.get("Content-Length") or 0)
                if length:
                    self.rfile.read(length)
                seen.append({"path": self.path, "headers": [(k.lower(), v) for k, v in self.headers.items()]})
                out = json.dumps(answer or {}).encode()
                if redirect_to:  # 302: what a client following it would send on, key and all
                    self.send_response(302)
                    self.send_header("Location", redirect_to + self.path)
                else:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

            do_GET = do_POST = reply

            def log_message(self, *args):
                pass
        http = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        servers.append(http)
        return f"http://127.0.0.1:{http.server_port}", http.server_port, seen
    yield start_server
    for http in servers:
        http.shutdown()


def credentials(request):
    return [(k, v) for k, v in request["headers"] if k in ("authorization", "x-api-key")]


def test_every_endpoint_is_https_and_lists_its_models_on_its_own_api_host():
    for p in providers.PROVIDERS.values():
        assert p.base_url.startswith("https://") and p.models_url.startswith("https://"), p.key
        assert providers.host_of(p.models_url) == providers.host_of(p.base_url), p.key
    context = providers.tls_context()
    import ssl
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    assert context.minimum_version >= ssl.TLSVersion.TLSv1_2


def test_a_key_goes_over_https_to_its_own_host_only():
    providers.check_url("https://api.x.ai/v1/responses", "api.x.ai")
    providers.check_url("http://127.0.0.1:8123/v1", "127.0.0.1")  # this computer itself: the tests
    for url in ("http://api.x.ai/v1/responses", "https://api.x.ai.evil.example/v1", "https://evil.example/v1",
                "ftp://api.x.ai/v1"):
        with pytest.raises(providers.UnsafeRequest):
            providers.check_url(url, "api.x.ai")
    # Refused before anything is sent: no connection is even tried.
    plain = dataclasses.replace(providers.PROVIDERS["xai"], base_url="http://api.x.ai/v1")
    with pytest.raises(providers.UnsafeRequest, match="https://api.x.ai only"):
        providers.ResponsesClient(plain, "xai-secret").messages.create(
            model="grok-4.7", messages=[{"role": "user", "content": "hi"}])
    anthropic = pytest.importorskip("anthropic")
    client = providers.sdk_client(anthropic, "http://api.anthropic.com", "sk-ant-secret").with_options(max_retries=0)
    with pytest.raises(anthropic.APIConnectionError) as refused:
        client.messages.create(model="claude-sonnet-5-5", max_tokens=10, messages=[{"role": "user", "content": "hi"}])
    assert isinstance(refused.value.__cause__, providers.UnsafeRequest)


def test_a_redirect_never_carries_a_key_to_another_host(start, monkeypatch):
    elsewhere, port, taken = start()
    front, _, asked = start(redirect_to=f"http://localhost:{port}")  # another host name, as a redirect would be
    # The SDK (Claude, and Kimi, DeepSeek and Qwen's endpoints): the 302 is the answer, not followed.
    anthropic = pytest.importorskip("anthropic")
    client = providers.compatible_sdk(anthropic, "sk-secret", front + "/anthropic").with_options(max_retries=0)
    with pytest.raises(anthropic.APIStatusError) as answer:
        client.messages.create(model="kimi-k3.1-pro", max_tokens=10, messages=[{"role": "user", "content": "hi"}])
    assert answer.value.status_code == 302
    # The Responses API (GPT, Grok): a 302 would be followed as a GET, its Authorization header with it.
    responses = providers.ResponsesClient(dataclasses.replace(providers.PROVIDERS["openai"], base_url=front + "/v1"),
                                          "sk-secret")
    with pytest.raises(providers.ProviderError, match="returned 302"):
        responses.messages.create(model="gpt-6.1-terra", messages=[{"role": "user", "content": "hi"}])
    # Refresh models.
    monkeypatch.setitem(providers.PROVIDERS, "deepseek",
                        dataclasses.replace(providers.PROVIDERS["deepseek"], models_url=front + "/models"))
    with pytest.raises(providers.ProviderError, match="returned 302"):
        providers.list_models("deepseek", "sk-secret")
    # The Gemini API.
    gemini = providers.GeminiClient(dataclasses.replace(providers.PROVIDERS["google"], base_url=front + "/v1beta"),
                                    "AIza-secret")
    with pytest.raises(providers.ProviderError, match="returned 302"):
        gemini.messages.create(model="gemini-4-neon", messages=[{"role": "user", "content": "hi"}])
    assert len(asked) == 4 and taken == []  # the key reached the provider's own host only


def test_environment_variables_neither_move_a_client_nor_add_a_credential(start, monkeypatch):
    anthropic = pytest.importorskip("anthropic")
    # Set for Claude Code by people who use DeepSeek's or Kimi's endpoint with it.
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://api.deepseek.com/anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-from-env")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "sk-other-from-env")
    monkeypatch.setenv("ANTHROPIC_CUSTOM_HEADERS",
                       "X-Api-Key: sk-ant-from-env\nAuthorization: Bearer sk-other-from-env\nX-Note: kept")
    claude = providers.client_for("claude-sonnet-5-5", "sk-ant-mine")
    assert str(claude.base_url).rstrip("/") == "https://api.anthropic.com"
    assert str(providers.client_for("deepseek", "sk-ds")._client.base_url).rstrip("/") == \
        "https://api.deepseek.com/anthropic"
    url, _, seen = start(answer=MESSAGE)
    for client, key in ((providers.sdk_client(anthropic, url, "sk-ant-mine"), "sk-ant-mine"),
                        (providers.compatible_sdk(anthropic, "sk-kimi-mine", url + "/anthropic"), "sk-kimi-mine")):
        client.messages.create(model="m", max_tokens=10, messages=[{"role": "user", "content": "hi"}])
        sent = credentials(seen[-1])
        assert sent and all(value in (key, f"Bearer {key}") for _, value in sent), sent
        assert len({name for name, _ in sent}) == len(sent)  # one value each, no repeats
        assert ("x-note", "kept") in seen[-1]["headers"]  # what is not a credential stays


def test_what_the_settings_forbid_is_never_sent(start, monkeypatch):
    anthropic = pytest.importorskip("anthropic")
    url, _, seen = start(answer=MESSAGE)
    forbidden = {"deepseek", "xai", "google", None}  # None: a share with the developer
    monkeypatch.setattr(providers, "POLICY", lambda p: "turned off in Settings > Models" if p in forbidden else None)
    with pytest.raises(anthropic.APIConnectionError) as refused:
        providers.compatible_sdk(anthropic, "sk-ds", url + "/anthropic", provider="deepseek").with_options(
            max_retries=0).messages.create(model="m", max_tokens=10, messages=[{"role": "user", "content": "hi"}])
    assert isinstance(refused.value.__cause__, providers.NotAllowed)
    grok = providers.ResponsesClient(dataclasses.replace(providers.PROVIDERS["xai"], base_url=url + "/v1"), "xai-k")
    with pytest.raises(providers.NotAllowed, match="turned off"):
        grok.messages.create(model="grok-4.7", messages=[{"role": "user", "content": "hi"}])
    gemini = providers.GeminiClient(dataclasses.replace(providers.PROVIDERS["google"], base_url=url + "/v1beta"), "AIza")
    with pytest.raises(providers.NotAllowed, match="turned off"):
        gemini.messages.create(model="gemini-4-neon", messages=[{"role": "user", "content": "hi"}])
    monkeypatch.setitem(providers.PROVIDERS, "deepseek",
                        dataclasses.replace(providers.PROVIDERS["deepseek"], models_url=url + "/models"))
    with pytest.raises(providers.NotAllowed):
        providers.list_models("deepseek", "sk-ds")
    assert providers.refresh({"deepseek": "sk-ds"})["providers"]["deepseek"] == {
        "error": "turned off in Settings > Models"}
    assert seen == []  # not one byte left
    providers.sdk_client(anthropic, url, "sk-ant", provider="anthropic").messages.create(
        model="m", max_tokens=10, messages=[{"role": "user", "content": "hi"}])
    assert len(seen) == 1  # what is allowed still goes


def test_each_provider_says_where_its_company_is_based():
    assert {p.key: p.country for p in providers.PROVIDERS.values()} == {
        "anthropic": "US", "openai": "US", "xai": "US", "google": "US", "moonshot": "CN", "deepseek": "CN", "qwen": "CN"}


def test_the_tests_own_stand_in_api_must_be_on_this_computer(monkeypatch):
    pytest.importorskip("anthropic")
    monkeypatch.setenv("OPENSTRAND_TEST_API", "http://127.0.0.1:8123")
    assert str(providers.client_for("claude-sonnet-5-5", "sk-ant-x").base_url).startswith("http://127.0.0.1:8123")
    assert providers.client_for("grok", "xai-x").provider.base_url == "http://127.0.0.1:8123"
    for elsewhere in ("https://api.deepseek.com/anthropic", "http://10.0.0.5:8123"):
        monkeypatch.setenv("OPENSTRAND_TEST_API", elsewhere)
        with pytest.raises(providers.UnsafeRequest, match="must be on this computer"):
            providers.client_for("claude-sonnet-5-5", "sk-ant-x")


# ------------------------------------------------------------ Refresh models
def listing(provider, server, monkeypatch, path="/models"):
    """The provider's model list on the local server."""
    monkeypatch.setitem(providers.PROVIDERS, provider,
                        dataclasses.replace(providers.PROVIDERS[provider], models_url=server.url + path))


def test_each_provider_lists_its_chat_models(server, monkeypatch):
    # Anthropic: two pages, its own names, a deprecated model.
    listing("anthropic", server, monkeypatch, "/v1/models")
    server.answers[:] = [
        (200, {"data": [{"id": "claude-opus-5-5", "display_name": "Claude Opus 5.5"},
                        {"id": "claude-sonnet-5-5", "display_name": "Claude Sonnet 5.5"}],
               "has_more": True, "last_id": "claude-sonnet-5-5"}),
        (200, {"data": [{"id": "claude-haiku-5-5", "display_name": "Claude Haiku 5.5",
                         "deprecated_at": "2026-12-01T00:00:00Z"}], "has_more": False})]
    rows = providers.list_models("anthropic", "sk-ant-test")
    assert [r["id"] for r in rows] == ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]
    assert rows[0]["label"] == "Claude Opus 5.5" and rows[2]["retiring"] == "2026-12-01"
    assert server.seen[0]["headers"]["x-api-key"] == "sk-ant-test" and "anthropic-version" in server.seen[0]["headers"]
    assert server.seen[1]["path"] == "/v1/models?limit=100&after_id=claude-sonnet-5-5"
    # OpenAI: only chat models, no snapshots, no image or speech ids; a shutdown date passed is retired.
    listing("openai", server, monkeypatch)
    server.answers[:] = [(200, {"data": [
        {"id": "gpt-6.1-terra"}, {"id": "gpt-6.1-terra-2026-10-26"}, {"id": "gpt-image-2"},
        {"id": "text-embedding-4"}, {"id": "gpt-realtime-2"}, {"id": "gpt-6.2-terra"},
        {"id": "gpt-6.1-sol", "shutdown_date": "2026-01-01"}]})]
    rows = providers.list_models("openai", "sk-test")
    assert [r["id"] for r in rows] == ["gpt-6.1-terra", "gpt-6.2-terra", "gpt-6.1-sol"]
    assert rows[1]["label"] == "GPT-6.2 Terra" and rows[2]["retired"] is True
    assert server.seen[-1]["headers"]["authorization"] == "Bearer sk-test"
    # xAI: its prices, in USD cents per 100 million tokens.
    listing("xai", server, monkeypatch, "/v1/language-models")
    server.answers[:] = [(200, {"models": [
        {"id": "grok-4.8", "input_modalities": ["text", "image"], "output_modalities": ["text"],
         "prompt_text_token_price": 25000, "cached_prompt_text_token_price": 5000,
         "completion_text_token_price": 80000},
        {"id": "grok-imagine-2", "output_modalities": ["image"]}]})]
    (grok,) = providers.list_models("xai", "xai-test")
    assert grok["id"] == "grok-4.8" and grok["prices"] == (2.5, 8.0, 2.5, 0.5) and grok["vision"] is True
    # Google: two pages, the key in its header (never the URL), chat models only.
    listing("google", server, monkeypatch, "/v1beta/models")
    chat = ["generateContent", "countTokens"]
    server.answers[:] = [
        (200, {"models": [
            {"name": "models/gemini-4-neon", "displayName": "Gemini 4 Neon", "supportedGenerationMethods": chat},
            {"name": "models/gemini-4-neon-001", "supportedGenerationMethods": chat},
            {"name": "models/gemini-embedding-002", "supportedGenerationMethods": ["embedContent"]},
            {"name": "models/gemini-4-carbon", "displayName": "Gemini 4 Carbon", "supportedGenerationMethods": chat}],
            "nextPageToken": "p2"}),
        (200, {"models": [
            {"name": "models/gemini-4-hydrogen", "supportedGenerationMethods": chat},
            {"name": "models/gemini-3.8-flash-image", "supportedGenerationMethods": chat},
            {"name": "models/gemini-nano-banana-2.1", "displayName": "Nano Banana 2.1", "supportedGenerationMethods": chat},
            {"name": "models/gemini-flash-latest", "supportedGenerationMethods": chat},
            {"name": "models/imagen-5", "supportedGenerationMethods": ["predict"]}]})]
    rows = providers.list_models("google", "AIza-test")
    assert [r["id"] for r in rows] == ["gemini-4-neon", "gemini-4-carbon", "gemini-4-hydrogen"]
    assert [r["label"] for r in rows] == ["Gemini 4 Neon", "Gemini 4 Carbon", "Gemini 4 Hydrogen"]
    assert server.seen[-2]["path"] == "/v1beta/models?pageSize=1000"
    assert server.seen[-1]["path"] == "/v1beta/models?pageSize=1000&pageToken=p2"
    assert all(s["headers"]["x-goog-api-key"] == "AIza-test" for s in server.seen[-2:])
    # A provider that refuses: its own message.
    listing("deepseek", server, monkeypatch)
    server.answers[:] = [(401, {"error": {"message": "Authentication Fails"}})]
    with pytest.raises(providers.ProviderError, match="Authentication Fails"):
        providers.list_models("deepseek", "sk-bad")


def test_a_refresh_adds_new_models_marks_retiring_ones_and_hides_what_is_gone():
    try:
        hidden = providers.use_catalog({"providers": {
            "anthropic": {"models": [
                {"id": "claude-opus-5-5", "label": "Claude Opus 5.5", "prices": None, "vision": True},
                {"id": "claude-sonnet-5-5", "label": "Claude Sonnet 5.5", "retiring": "2027-03-01"}]},
            "xai": {"models": [{"id": "grok-4.7"}, {"id": "grok-4.8", "label": "Grok 4.8",
                                                     "prices": [2.5, 8.0, 2.5, 0.5]}]},
            "openai": {"error": "cannot reach it"}}})
        assert hidden == ["claude-haiku-5-5"]  # Anthropic answered without it
        assert "claude-haiku-5-5" not in providers.MODELS and "claude-haiku-5-5" not in agent.PRICES
        opus = providers.MODELS["claude-opus-5-5"]
        assert opus.new and opus.estimated and opus.prices == tuple(v * 2.5 for v in providers.PRICES["claude-sonnet-5-5"])
        assert providers.MODELS["claude-sonnet-5-5"].retiring == "2027-03-01"
        grok = providers.MODELS["grok-4.8"]
        assert grok.new and not grok.estimated and agent.PRICES["grok-4.8"] == (2.5, 8.0, 2.5, 0.5)
        assert providers.resolve("grok-4.8") == "grok-4.8" and providers.provider_of("grok-4.8").key == "xai"
        assert "gpt-6.1-terra" in providers.MODELS  # OpenAI did not answer: its models stay
        assert providers.resolve("haiku") != "claude-haiku-5-5" if "haiku" in providers.ALIASES else True
    finally:
        providers.use_catalog({})
    assert "claude-haiku-5-5" in providers.MODELS and "grok-4.8" not in providers.MODELS


def test_the_saved_model_moves_on_when_its_provider_no_longer_offers_it(tmp_path, monkeypatch):
    import agent_settings
    monkeypatch.setenv("APPDATA", str(tmp_path))
    try:
        agent_settings.save(model="claude-haiku-5-5")
        result = agent_settings.apply_catalog({"refreshed": "2026-11-07 10:00", "providers": {
            "anthropic": {"models": [{"id": "claude-sonnet-5-5"}, {"id": "claude-opus-5-5", "label": "Claude Opus 5.5"}]}}})
        assert result["hidden"] == ["claude-haiku-5-5"] and result["new"] == ["claude-opus-5-5"]
        assert result["switched"] == "claude-sonnet-5-5"
        saved = agent_settings.load()
        assert saved["model"] == "claude-sonnet-5-5" and saved["catalog"]["refreshed"] == "2026-11-07 10:00"
        offered = dict(agent_settings.models())
        assert offered["claude-opus-5-5"] == "Claude Opus 5.5" and "claude-haiku-5-5" not in offered
        agent_settings.save(model="claude-opus-5-5")  # a refreshed model can be chosen and is kept
        assert agent_settings.load()["model"] == "claude-opus-5-5"
    finally:
        providers.use_catalog({})


def test_a_model_generation_is_read_from_its_id():
    assert providers.version("gemini-3.8-flash") == (3, 8)
    assert providers.version("gemini-4-neon") == (4, 0)
    assert providers.version("claude-sonnet-5-5") == (5, 5)
    assert providers.version("kimi-k3.1-pro") == (3, 1)
    assert providers.version("grok-4-1-fast-reasoning") == (4, 1)
    assert providers.version("qwen3.8-max") == (3, 8) and providers.version("qwen3-max") == (3, 0)
    assert providers.version("deepseek-flash") is None


@pytest.mark.parametrize("provider, model, is_old", [
    ("google", "gemini-2.5-flash", True), ("google", "gemini-2.5-pro", True), ("google", "gemini-2.0-flash", True),
    ("google", "gemini-3.5-flash", True), ("google", "gemini-3.7-flash", True),
    ("google", "gemini-3.8-flash", False), ("google", "gemini-3.5-flash-lite", False), ("google", "gemini-4-neon", False),
    ("openai", "gpt-5", True), ("openai", "gpt-5-mini", True), ("openai", "gpt-4o", True), ("openai", "gpt-4.1", True),
    ("openai", "gpt-6.2-sol", False), ("openai", "gpt-6-luna", False),
    ("xai", "grok-3", True), ("xai", "grok-4-1-fast-reasoning", True), ("xai", "grok-4.7", False),
    ("moonshot", "kimi-k2-thinking", True), ("moonshot", "kimi-k3.1-pro", False),
    ("deepseek", "deepseek-chat", True), ("deepseek", "deepseek-v4-flash", True), ("deepseek", "deepseek-flash", False),
    ("qwen", "qwen3-max", True), ("qwen", "qwen3.8-max", False), ("qwen", "qwen4-max", False),
    ("anthropic", "claude-opus-5-5", False)])
def test_old_and_shut_down_models_are_known(provider, model, is_old):
    assert providers.old(provider, model) is is_old


def test_every_built_in_model_is_current():
    assert not [m.id for m in providers.BUILTIN.values() if providers.old(m.provider, m.id)]


def test_a_refresh_leaves_out_old_models_google_still_lists():
    """Google's list keeps models it shut down (gemini-2.5-flash answers 404): a Refresh,
    and a catalog saved before this check, never offers them."""
    try:
        hidden = providers.use_catalog({"providers": {
            "google": {"models": [{"id": m} for m in (
                "gemini-4-neon", "gemini-4-carbon", "gemini-4-argon", "gemini-4-hydrogen", "gemini-3.8-flash",
                "gemini-3.5-flash-lite", "gemini-3.7-flash", "gemini-3.5-flash", "gemini-2.5-pro", "gemini-2.5-flash",
                "gemini-2.0-flash")] + [{"id": "gemini-3.6-flash", "retiring": "2027-01-20"}]},
            "openai": {"models": [{"id": m} for m in ("gpt-6.1-terra", "gpt-6.1-sol", "gpt-6-astra", "gpt-6.2-sol",
                                                       "gpt-5", "gpt-5-mini", "gpt-4o", "gpt-4.1")]}}})
        assert sorted(hidden) == sorted(["gemini-3.7-flash", "gemini-3.5-flash", "gemini-2.5-pro", "gemini-2.5-flash",
                                         "gemini-2.0-flash", "gemini-3.6-flash", "gpt-5", "gpt-5-mini", "gpt-4o",
                                         "gpt-4.1"])
        google = [m.id for m in providers.MODELS.values() if m.provider == "google"]
        assert google == ["gemini-4-neon", "gemini-4-carbon", "gemini-4-argon", "gemini-4-hydrogen",
                          "gemini-3.8-flash", "gemini-3.5-flash-lite"]
        assert providers.MODELS["gemini-3.8-flash"].new and "gpt-6.2-sol" in providers.MODELS
    finally:
        providers.use_catalog({})


def test_a_model_a_request_found_gone_stays_off_the_list():
    try:
        hidden = providers.use_catalog({"providers": {"google": {"models": [{"id": "gemini-4-neon"},
                                                                            {"id": "gemini-3.8-flash"}]}},
                                        "gone": {"gemini-3.8-flash": "404", "gpt-6-astra": "404"}})
        assert sorted(hidden) == ["gemini-3.8-flash", "gemini-4-argon", "gemini-4-carbon", "gemini-4-hydrogen",
                                  "gpt-6-astra"]
        assert "gemini-3.8-flash" not in providers.MODELS and "gpt-6-astra" not in providers.MODELS
    finally:
        providers.use_catalog({})


@pytest.mark.parametrize("status, message, model, is_gone", [
    (404, "models/gemini-2.5-flash is not found for API version v1beta, or is not supported for generateContent. "
          "Call ListModels to see the list of available models and their supported methods.", "gemini-2.5-flash", True),
    (404, "model: claude-opus-4-1", "claude-opus-4-1", True),
    # A veto word inside the model's own id is its name, not a parameter.
    (404, "model: grok-4.8-fast-reasoning", "grok-4.8-fast-reasoning", True),
    (404, "models/gemini-3.8-flash-thinking is not found for API version v1beta", "gemini-3.8-flash-thinking", True),
    (400, "reasoning effort is not supported by grok-4.8-fast-reasoning", "grok-4.8-fast-reasoning", False),
    (410, "The model gemini-3.7-flash has been retired", "gemini-3.7-flash", True),
    (410, "gemini-3.7-flash: Gone", "gemini-3.7-flash", False),  # the model is not the subject of what is gone
    (400, "The model gemini-3.7-flash is no longer available. Use gemini-3.8-flash.", "gemini-3.7-flash", True),
    # Not the model itself: a parameter, the request's shape, or what the key may use.
    (400, "This parameter is no longer supported by this model.", "gemini-3.8-flash", False),
    (400, "max_output_tokens is no longer supported by gpt-6-astra.", "gpt-6-astra", False),
    (404, "File not found for model gemini-4-neon.", "gemini-4-neon", False),
    (400, "Image input is no longer supported by model gemini-4-neon.", "gemini-4-neon", False),
    (404, "models/gemini-4-neon-pro is not found for API version v1beta", "gemini-4-neon", False),  # another model
    (400, "model gemini-4-neon is temporarily unavailable", "gemini-4-neon", False),
    (400, "max_tokens is no longer supported by gpt-6.1-sol: use max_output_tokens", "gpt-6.1-sol", False),
    (400, "Thinking level MINIMAL is not supported for gemini-3.8-flash", "gemini-3.8-flash", False),
    (400, "* GenerateContentRequest.tools[0].function_declarations[3].parameters.properties: should be non-empty "
          "for OBJECT type (gemini-3.8-flash)", "gemini-3.8-flash", False),
    (404, "The model `gpt-6-astra` does not exist or you do not have access to it.", "gpt-6-astra", False),
    (404, "gemini-4-neon is not available in your country", "gemini-4-neon", False),
    (400, "Your organization must be verified to use the model gpt-6-astra", "gpt-6-astra", False),
    (404, "page not found", "gemini-4-neon", False), (404, "model not found", "", False),
    (429, "gemini-4-neon is busy", "gemini-4-neon", False), (500, "Internal error", "gemini-4-neon", False)])
def test_an_error_saying_the_model_is_not_served_is_told_apart(status, message, model, is_gone):
    assert providers.gone(status, message, model) is is_gone


def test_gemini_gets_tool_parameters_it_accepts():
    """Gemini's 'parameters' refuse an object with no properties (400 "should be non-empty
    for OBJECT type"): a tool that takes nothing sends none, an open-ended object goes as
    full JSON Schema."""
    assert providers.gemini_function({"name": "undo", "description": "d",
                                      "input_schema": {"type": "object", "properties": {}}}) == \
        {"name": "undo", "description": "d"}
    plain = {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}
    assert providers.gemini_function({"name": "a", "input_schema": plain})["parameters"] == plain
    open_ended = {"type": "object", "properties": {"values": {"type": "object", "description": "any"}}}
    declared = providers.gemini_function({"name": "b", "input_schema": open_ended})
    assert declared["parametersJsonSchema"] == open_ended and "parameters" not in declared
    from openstrand.app import APP_TOOLS
    from openstrand import skills

    def objects_without_properties(schema):
        if isinstance(schema, dict):
            return (schema.get("type") == "object" and not schema.get("properties")) or \
                any(objects_without_properties(v) for v in schema.values())
        return isinstance(schema, list) and any(objects_without_properties(v) for v in schema)
    for tool in list(agent.TOOLS) + list(APP_TOOLS) + [skills.LOAD_SKILL]:
        declared = providers.gemini_function(tool)
        assert not objects_without_properties(declared.get("parameters")), tool["name"]


def test_a_model_found_gone_leaves_the_list_and_the_saved_model_moves_on(tmp_path, monkeypatch):
    import agent_settings
    monkeypatch.setenv("APPDATA", str(tmp_path))
    try:
        agent_settings.apply_catalog({"refreshed": "2026-12-15 09:00", "providers": {
            "google": {"models": [{"id": "gemini-4-neon"}, {"id": "gemini-3.8-flash", "label": "Gemini 3.8 Flash"}]}}})
        agent_settings.save(model="gemini-3.8-flash")
        assert agent_settings.mark_gone("gemini-3.8-flash", "404: not found") == \
            {"saved": True, "switched": "gemini-4-neon"}
        saved = agent_settings.load()
        assert saved["model"] == "gemini-4-neon" and "gemini-3.8-flash" in saved["catalog"]["gone"]
        assert "gemini-3.8-flash" not in dict(agent_settings.models())
        # A later Refresh that lists it again (Google lists what it shut down) keeps it out.
        agent_settings.apply_catalog({"refreshed": "2026-12-16 09:00", "providers": {
            "google": {"models": [{"id": "gemini-4-neon"}, {"id": "gemini-3.8-flash"}]}}})
        assert "gemini-3.8-flash" not in dict(agent_settings.models())
        assert "gemini-3.8-flash" in agent_settings.load()["catalog"]["gone"]
    finally:
        providers.use_catalog({})


def test_the_agent_says_a_model_is_gone_and_which_one_the_app_moved_to():
    from openstrand import cli
    marked = []

    def settings(result):
        return type("Settings", (), {"mark_gone": staticmethod(lambda model, why: marked.append(model) or result)})
    google = providers.PROVIDERS["google"]
    gone = "models/gemini-4-argon is not found for API version v1beta"
    with pytest.raises(ValueError, match=r"no longer serves Gemini 4 Argon \(gemini-4-argon\).*taken off the model "
                                         r"list; OpenStrand Studio now uses Gemini 4 Neon"):
        cli._model_gone(settings({"saved": True, "switched": "gemini-4-neon"}), google, "gemini-4-argon", 404, gone)
    assert marked == ["gemini-4-argon"]
    cli._model_gone(settings({}), google, "gemini-4-neon", 503, "The model is overloaded")  # not gone: nothing said
    cli._model_gone(settings({}), google, "gemini-4-neon", 400, "This parameter is no longer supported by this model.")
    assert marked == ["gemini-4-argon"]
    with pytest.raises(ValueError, match="taken off the model list: pick another model"):
        cli._model_gone(settings({"saved": True, "switched": None}), google, "gemini-4-argon", 404, gone)
    # Not saved (no app settings here, settings unreadable, or saving failed): never said to be taken off.
    for broken in (None, settings({"saved": False, "switched": None})):
        with pytest.raises(ValueError, match="could not be updated: pick another model") as said:
            cli._model_gone(broken, google, "gemini-4-argon", 410, "The model gemini-4-argon has been retired")
        assert "taken off" not in str(said.value)

    def fails(model, why):
        raise OSError("disk full")
    with pytest.raises(ValueError, match="could not be updated"):
        cli._model_gone(type("Settings", (), {"mark_gone": staticmethod(fails)}), google, "gemini-4-argon", 404, gone)


def test_cost_is_counted_when_the_default_model_has_left_the_list():
    """Claude Sonnet found gone (or not listed): a request on any other model still prices
    an unknown model at the built-in default's price, never fails on a missing PRICES entry."""
    usage = type("Usage", (), {"input_tokens": 1_000_000, "output_tokens": 0, "cache_creation_input_tokens": 0,
                               "cache_read_input_tokens": 0, "server_tool_use": None})()
    try:
        providers.use_catalog({"gone": {"claude-sonnet-5-5": "404"}})
        assert "claude-sonnet-5-5" not in agent.PRICES
        assert agent.cost_of("gemini-4-neon", usage) == pytest.approx(3.00)
        assert agent.cost_of("no-such-model", usage) == pytest.approx(providers.BUILTIN["claude-sonnet-5-5"].prices[0])
    finally:
        providers.use_catalog({})


def test_a_saved_old_model_moves_to_its_own_provider_not_to_claude(tmp_path, monkeypatch):
    """An upgrade where the saved model (gemini-2.5-flash, from an earlier Refresh) is now
    old: the app moves to a Gemini model, not to the default Claude one."""
    import agent_settings
    monkeypatch.setenv("APPDATA", str(tmp_path))
    path = Path(agent_settings.settings_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"model": "gemini-2.5-flash", "catalog": {"refreshed": "2026-11-01 10:00", "providers": {
        "google": {"models": [{"id": "gemini-4-neon"}, {"id": "gemini-2.5-flash"}]}}}}), encoding="utf-8")
    try:
        assert agent_settings.load()["model"] == "gemini-4-neon"
        # Not in the saved catalog at all: its provider from the look of its id.
        path.write_text(json.dumps({"model": "gpt-5-mini"}), encoding="utf-8")
        assert agent_settings.provider_of(agent_settings.load()["model"]) == "openai"
    finally:
        providers.use_catalog({})


@pytest.mark.parametrize("catalog, ruled_out", [
    ({}, False),  # nothing read
    ({"providers": {"google": {"error": "timed out"}}}, False),  # its provider did not answer
    ({"providers": {"google": {"models": [{"id": "gemini-3.8-flash"}]}}}, False),
    ({"providers": {"google": {"models": [{"id": "gemini-3.8-flash", "retiring": "2027-03-01"}]}}}, True),
    ({"providers": {"google": {"models": [{"id": "gemini-3.8-flash", "retired": True}]}}}, True),
    ({"providers": {"google": {"models": [{"id": "gemini-4-neon"}]}}}, True),  # Google no longer lists it
    ({"gone": {"gemini-3.8-flash": "404: model not found"}}, True),
    ({"providers": {"openai": {"models": []}}}, False),  # another provider's list
])
def test_a_saved_list_that_rules_a_model_out_keeps_it_from_being_run_by_its_id(catalog, ruled_out):
    assert providers.excluded(catalog, "gemini-3.8-flash") is ruled_out


def test_reading_the_settings_again_keeps_a_model_run_by_its_id(monkeypatch):
    """cli.api_key (the saved keys) and skills.saved_shelf (the skills switched off) read the
    settings through agent_settings.load(), which offers the models again from the saved list:
    the model this run adopted must still be there after either, unless the list now rules
    it out (a request found it gone)."""
    from openstrand import cli, skills
    fake = types.SimpleNamespace(load=lambda: (providers.use_catalog({}), {"keys": {}})[1],
                                 skills_directory=lambda: "")
    monkeypatch.setitem(sys.modules, "agent_settings", fake)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    providers.adopt("gemini-3.8-flash")
    with contextlib.suppress(Exception):  # no key: that is not what is asked here
        cli.api_key("google")
    skills.saved_shelf()
    providers.use_catalog({"providers": {"openai": {"models": []}}})  # another provider's list
    assert "gemini-3.8-flash" in providers.MODELS and "gemini-3.8-flash" in providers.PRICES
    assert providers.provider_of("gemini-3.8-flash").key == "google"
    # Found gone by a request (agent_settings.mark_gone): out, and not back with the next read.
    assert "gemini-3.8-flash" in providers.use_catalog({"gone": {"gemini-3.8-flash": "404"}})
    providers.use_catalog({})
    assert "gemini-3.8-flash" not in providers.MODELS and "gemini-3.8-flash" not in providers.PRICES


def test_a_saved_list_that_cannot_be_read_is_told_apart_from_none(tmp_path, monkeypatch):
    agent_settings = pytest.importorskip("agent_settings")
    path = tmp_path / "claude.json"
    monkeypatch.setattr(agent_settings, "settings_path", lambda: str(path))
    assert agent_settings.read_catalog() == ({}, None)  # nothing saved yet: no problem
    path.write_text("{not json", encoding="utf-8")
    found, problem = agent_settings.read_catalog()
    assert found == {} and problem.split(":")[0] in ("ValueError", "JSONDecodeError")
    assert agent_settings.catalog() == {}
    path.write_text(json.dumps({"catalog": {"gone": {"x": "404"}}}), encoding="utf-8")
    assert agent_settings.read_catalog() == ({"gone": {"x": "404"}}, None)
    path.write_text(json.dumps({"models_on": True}), encoding="utf-8")
    assert agent_settings.read_catalog() == ({}, None)  # settings, but no Refresh yet
    for data, what in (({"catalog": ["gemini-3.8-flash"]}, "the saved model list is a list"),
                       ([1, 2], "the settings are a list")):
        path.write_text(json.dumps(data), encoding="utf-8")
        found, problem = agent_settings.read_catalog()
        assert found == {} and problem.startswith("TypeError: " + what), problem
        assert agent_settings.catalog() == {}


def test_the_log_says_a_model_run_by_its_id_was_not_found_by_refresh():
    from openstrand import cli
    saved = dict(providers.MODELS)
    try:
        providers.adopt("gemini-3.8-flash")
        # The saved list was read but did not have it: not "found by Refresh models".
        notes = cli._model_notes("gemini-3.8-flash", [], None, True)
        assert notes[0] == "models found by Refresh models: none"
        assert notes[1].startswith("gemini-3.8-flash: not in the model list here; run by its id (a Google (Gemini)")
        assert "found by Refresh" not in notes[1]
        notes = cli._model_notes("gemini-3.8-flash", [], "OSError: denied", True)
        assert notes[0] == "the saved model list (Refresh models) could not be read: OSError: denied"
        assert "found by Refresh" not in notes[1]
        # Found by Refresh, and in the list here.
        notes = cli._model_notes("gemini-3.8-flash", ["gemini-3.8-flash"], None, False)
        assert notes == ["models found by Refresh models: gemini-3.8-flash",
                         "gemini-3.8-flash: found by Refresh models, price estimated"]
        assert cli._model_notes("claude-sonnet-5-5", [], None, False) == ["models found by Refresh models: none"]
    finally:
        providers.MODELS.clear()
        providers.MODELS.update(saved)
        providers.PRICES.pop("gemini-3.8-flash", None)


def test_a_model_refresh_found_runs_even_where_the_saved_list_is_not_read():
    """The app offered gemini-3.8-flash (Refresh found it), but the agent it started did
    not read that list ("unknown model gemini-3.8-flash"): a current id of a provider's
    family is taken as it is, at an estimated price; an old or unknown one never."""
    try:
        assert "gemini-3.8-flash" not in providers.MODELS
        assert providers.adopt("gemini-3.8-flash") == "gemini-3.8-flash"
        model = providers.MODELS["gemini-3.8-flash"]
        assert model.provider == "google" and model.label == "Gemini 3.8 Flash" and model.new and model.estimated
        assert agent.PRICES["gemini-3.8-flash"] == providers.estimate("google", "gemini-3.8-flash")
        assert providers.provider_of("gemini-3.8-flash").key == "google"
        assert providers.adopt("gemini-4-neon") == "gemini-4-neon"  # already offered: as it is
        for refused in ("gemini-2.5-flash", "gemini-3.7-flash", "gpt-5", "gemini-embedding-002", "llama-5", ""):
            with pytest.raises(ValueError, match="unknown model"):
                providers.adopt(refused)
    finally:
        providers.ADOPTED.clear()
        providers.use_catalog({})
    assert "gemini-3.8-flash" not in providers.MODELS


def test_the_app_runs_a_model_refresh_found_with_skills_on(tmp_path, server):
    """The agent the app starts (--json-events) with a model its own list does not have
    (gemini-3.8-flash, found by Refresh models): it runs it by its id, and reading the
    skills switched off (agent_settings.load(), which offers the models again) must not
    take it away before the first request ("unknown model gemini-3.8-flash")."""
    answer = gemini_answer([{"text": "A heart, coming up."}])
    server.answers[:] = [(200, answer)] * 6  # the answer, and any guesses at the next message
    env = dict(os.environ, APPDATA=str(tmp_path), GEMINI_API_KEY="AIza-test", OPENSTRAND_TEST_API=server.url,
               QT_QPA_PLATFORM="offscreen", OPENSTRAND_KEYCHAIN="off")
    if sys.platform.startswith("darwin"):  # settings_directory() reads ~/Library there, not APPDATA
        env["HOME"] = str(tmp_path)
    run = subprocess.run([sys.executable, "-m", "openstrand", "agent", "a heart", "--model", "gemini-3.8-flash",
                          "--json-events", "--log", "--out-dir", str(tmp_path / "out")],
                         cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
    events = [json.loads(line) for line in run.stdout.splitlines() if line.startswith("{")]
    assert run.returncode == 0 and events and events[-1]["type"] == "done", run.stdout[-3000:] + run.stderr[-3000:]
    assert "skills: " in run.stderr + run.stdout  # the skills were read: not --no-skills
    first = next(s for s in server.seen if s["body"] and "tools" in s["body"])
    assert first["path"].endswith("/models/gemini-3.8-flash:generateContent")
    assert first["headers"]["x-goog-api-key"] == "AIza-test"
