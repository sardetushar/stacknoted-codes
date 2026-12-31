import sqlite3,subprocess,sys,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
ROOT=Path(__file__).parent
class ReplayTest(unittest.TestCase):
    def test_worker_exit_and_handoff(self):
        with TemporaryDirectory() as temp:
            def call(*args):return subprocess.run([sys.executable,str(ROOT/"reservation_lab.py"),*args,"--directory",temp],capture_output=True,text=True,timeout=35)
            self.assertEqual(call("prefer","--user","day").returncode,0)
            self.assertEqual(call("start","--user","day").returncode,0)
            self.assertEqual(call("resume","--user","day","--crash-after-write").returncode,75)
            self.assertEqual(call("start","--user","night").returncode,0)
            self.assertIn("receipt=RES-1",call("resume","--user","night").stdout)
            self.assertIn("receipt=RES-1",call("retry","--user","day").stdout)
            self.assertEqual(call("start","--user","supervisor","--quantity","2").returncode,0)
            self.assertNotEqual(call("resume","--user","supervisor").returncode,0)
            with closing(sqlite3.connect(Path(temp)/"reservations.sqlite")) as db:
                self.assertEqual(db.execute("SELECT receipt,quantity FROM reservations").fetchall(),[(1,1)])
