"""Windows listener ownership and genuine loopback readiness regressions."""
import shutil,socket,tempfile,unittest,urllib.error
from pathlib import Path
from unittest.mock import Mock,patch
from skillspulse.desktop import launch_authenticated,DesktopHandshakeError,control_request,close_authenticated,start
from skillspulse.server import configure_listener
ROOT=Path(__file__).resolve().parents[1];DB=ROOT/'data/skillspulse.sqlite3'
class WindowsListener(unittest.TestCase):
 def test_windows_requires_exclusive_socket_and_disables_reuse(self):
  s=Mock();s.allow_reuse_address=True;s.allow_reuse_port=True
  with patch.object(socket,'SO_EXCLUSIVEADDRUSE',0x1234,create=True):configure_listener(s,'nt')
  self.assertFalse(s.allow_reuse_address);self.assertFalse(s.allow_reuse_port);s.socket.setsockopt.assert_called_once_with(socket.SOL_SOCKET,0x1234,1)
  other=Mock();configure_listener(other,'posix');other.socket.setsockopt.assert_not_called()
 def test_failed_handshake_closes_only_its_candidate(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'copy.sqlite3';shutil.copyfile(DB,db)
   with patch('skillspulse.desktop.control_request',side_effect=ValueError('wrong instance')):
    with self.assertRaises(DesktopHandshakeError):launch_authenticated(db,0,None)
   server,thread,state=launch_authenticated(db,0,None)
   try:self.assertEqual(control_request(state,'ping')['instance'],state['instance'])
   finally:close_authenticated(server,thread)
 def test_independent_instances_cannot_share_port_or_bearer(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);a=p/'a.sqlite3';b=p/'b.sqlite3';shutil.copyfile(DB,a);shutil.copyfile(DB,b);first,t1,s1=launch_authenticated(a,0,None)
   try:
    with self.assertRaises(OSError):launch_authenticated(b,s1['port'],None)
    second,t2,s2=launch_authenticated(b,0,None)
    try:
     self.assertNotEqual(s1['port'],s2['port']);self.assertNotEqual(s1['token'],s2['token']);self.assertEqual(control_request(s1,'ping')['instance'],s1['instance']);self.assertEqual(control_request(s2,'ping')['instance'],s2['instance'])
     with self.assertRaises(urllib.error.HTTPError) as e:control_request(dict(s1,port=s2['port']),'ping')
     self.assertEqual(e.exception.code,403);self.assertEqual(control_request(s2,'ping')['instance'],s2['instance'])
    finally:close_authenticated(second,t2)
    self.assertEqual(control_request(s1,'ping')['instance'],s1['instance'])
   finally:close_authenticated(first,t1)
 def test_real_normal_and_reuse_listener_cannot_be_displaced(self):
  for reuse in (False,True):
   with self.subTest(reuse=reuse),socket.socket() as dummy,tempfile.TemporaryDirectory() as d:
    if reuse:dummy.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    dummy.bind(('127.0.0.1',0));dummy.listen();occupied=dummy.getsockname()[1];db=Path(d)/'db.sqlite3';shutil.copyfile(DB,db)
    with self.assertRaises(OSError):launch_authenticated(db,occupied,None)
    with socket.create_connection(('127.0.0.1',occupied),timeout=2):
     conn,_=dummy.accept();conn.close()
 def test_unverified_preferred_and_dynamic_candidates_never_publish_ready(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);db=p/'db.sqlite3';shutil.copyfile(DB,db);directory=p/'test-state'
   with patch('skillspulse.desktop.launch_authenticated',side_effect=DesktopHandshakeError('unverified')) as attempt:
    with self.assertRaises(DesktopHandshakeError):start(directory,db,8765,no_browser=True)
   self.assertEqual([c.args[1] for c in attempt.call_args_list],[8765,0]);self.assertFalse((directory/'state.json').exists());self.assertNotIn('"event":"ready"',(directory/'desktop.log').read_text())
