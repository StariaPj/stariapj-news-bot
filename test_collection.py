import ast, datetime as dt, email.utils, html, io, json, re, time, urllib.parse, unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
from datetime import datetime, timedelta, timezone

source=Path(__file__).with_name("main.py").read_text()
tree=ast.parse(source)
names={'fetch_google_news_rss_realtime','collection_notice','section_empty_message','shorts_empty_message','generate_html_email_body'}
env=dict(globals())
env.update(requests=NS(get=Mock()),feedparser=NS(parse=Mock()),
           is_banned_title=lambda t:not t, is_banned_domain=lambda u:False,
           decode_google_news_url=lambda url,title:url,translate_to_korean=lambda t:t,
           detect_country_tag=lambda *a:'ZA',format_display_title=lambda tag,t:f'[{tag}] {t}')
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]),'main.py','exec'), env)

class TestCollection(unittest.TestCase):
    def setUp(self):
        env['requests'].get.reset_mock(side_effect=True)
        env['feedparser'].parse.reset_mock(side_effect=True)
        env['requests'].get.return_value=NS(content=b'rss',raise_for_status=lambda:None)
        env['feedparser'].parse.return_value=NS(version='rss20',bozo=False,entries=[])
        self.fetch=env['fetch_google_news_rss_realtime']
    def test_valid_empty(self):
        items,health=self.fetch('test')
        self.assertEqual(items,[])
        self.assertTrue(health['ok'])
    @patch('time.sleep')
    def test_total_timeout(self,_):
        env['requests'].get.side_effect=TimeoutError()
        items,health=self.fetch('test')
        self.assertEqual(items,[])
        self.assertFalse(health['ok'])
        self.assertEqual(len(health['failures']),3)
    @patch('time.sleep')
    def test_retry_and_fallback(self,_):
        env['requests'].get.side_effect=[TimeoutError(),TimeoutError(),env['requests'].get.return_value]
        items,health=self.fetch('test')
        self.assertTrue(health['ok'])
        self.assertEqual(health['source'],'Bing')
    @patch('time.sleep')
    def test_invalid_feed(self,_):
        env['feedparser'].parse.return_value=NS(version='',bozo=True,entries=[])
        self.assertFalse(self.fetch('test')[1]['ok'])
    def test_strict_24h(self):
        now=datetime.now(timezone.utc)
        def item(t): return NS(title=str(t),link='https://example.com',published=email.utils.format_datetime(t))
        env['feedparser'].parse.return_value.entries=[item(now-timedelta(hours=2)),item(now-timedelta(hours=25)),item(now+timedelta(hours=2))]
        items,health=self.fetch('test')
        self.assertTrue(health['ok'])
        self.assertEqual(len(items),1)
    def test_status_text(self):
        for states,match in [([False,False],'수집 실패'),([False,True],'일부 수집 실패'),([True,True],'유효한 소식이 없습니다')]:
            data={'now_kst_str':'2026-12-17 08:23:00','shorts_top3':[],'collection_health':{'breaking':{'KR':{'ok':states[0]},'ZA':{'ok':states[1]}}}}
            self.assertIn(match,env['section_empty_message'](data,'breaking'))
            self.assertIn(match,env['generate_html_email_body'](data) if '실패' in match else env['section_empty_message'](data,'breaking'))

if __name__=='__main__': unittest.main()
