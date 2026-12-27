"""Tavily search integration tests with Groq-generated answers."""
import io
import json
import unittest
import urllib.error
from unittest.mock import patch
import main

class FakeResp:
    def __init__(self, data): self.data=data
    def read(self): return json.dumps(self.data).encode()
    def __enter__(self): return self
    def __exit__(self,*args): return False

RESULTS={"results":[
 {"title":"Kolkata weather","url":"https://wx.example/kol","content":"31C and humid"},
 {"title":"Duplicate","url":"https://wx.example/kol","content":"duplicate"},
 {"title":"Invalid","url":"ftp://bad.example","content":"ignored"}]}
CONTENTS=[{"role":"user","parts":[{"text":"weather in Kolkata today"}]}]

class TavilyTests(unittest.TestCase):
 def setUp(self):
  self.key=main.TAVILY_API_KEY
  main.TAVILY_API_KEY="tavily-test"
 def tearDown(self): main.TAVILY_API_KEY=self.key
 def test_search_filters_duplicates_and_invalid_urls(self):
  with patch.object(main.urllib.request,"urlopen",return_value=FakeResp(RESULTS)):
   hits=main.tavily_search("weather")
  self.assertEqual(len(hits),1)
  self.assertEqual(hits[0]["url"],"https://wx.example/kol")
 def test_search_requires_key(self):
  main.TAVILY_API_KEY=""
  with self.assertRaisesRegex(RuntimeError,"TAVILY_API_KEY"): main.tavily_search("q")
 def test_search_results_are_passed_to_groq(self):
  main.GROQ_API_KEY="groq-test"
  captured={}
  def fake_urlopen(req,timeout=None): return FakeResp(RESULTS)
  def fake_provider(base,key,model,messages,temp,tokens,provider):
   captured["messages"]=messages
   return "Current answer"
  with patch.object(main.urllib.request,"urlopen",side_effect=fake_urlopen), patch.object(main,"_provider_chat_completion",side_effect=fake_provider):
   answer,sources=main.aether_generate(CONTENTS,system_instruction="SYS",web_search=True,with_sources=True)
  self.assertEqual(answer,"Current answer")
  self.assertEqual(len(sources),1)
  self.assertIn("https://wx.example/kol",captured["messages"][0]["content"])
 def test_tavily_failure_is_disclosed_and_does_not_claim_sources(self):
  main.GROQ_API_KEY="groq-test"
  with patch.object(main,"tavily_search",side_effect=urllib.error.URLError("offline")), patch.object(main,"_provider_chat_completion",return_value="General answer"):
   answer,sources=main.aether_generate(CONTENTS,web_search=True,with_sources=True)
  self.assertEqual(sources,[])
  self.assertIn("I couldn't verify this with live web results",answer)
 def test_transient_tavily_http_error_retries_once(self):
  error=urllib.error.HTTPError("https://api.tavily.com/search",503,"temporarily unavailable",{},io.BytesIO(b""))
  with patch.object(main.urllib.request,"urlopen",side_effect=[error,FakeResp(RESULTS)]) as request, patch.object(main.time,"sleep"):
   hits=main.tavily_search("weather")
  self.assertEqual(len(hits),1)
  self.assertEqual(request.call_count,2)
 def test_plain_chat_does_not_search(self):
  main.GROQ_API_KEY="groq-test"
  with patch.object(main,"tavily_search",side_effect=AssertionError("unexpected search")), patch.object(main,"_provider_chat_completion",return_value="hello"):
   self.assertEqual(main.aether_generate(CONTENTS),"hello")

if __name__=="__main__": unittest.main()
