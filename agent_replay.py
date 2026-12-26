"""Simulated approval-bound, idempotent agent execution. No external API or money."""
import hashlib, json, sqlite3, tempfile, argparse, unittest
from pathlib import Path
def digest(a):
    return hashlib.sha256(json.dumps(a,sort_keys=True,separators=(",",":")).encode()).hexdigest()

class Ledger:
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS operations(key TEXT PRIMARY KEY, approved_hash TEXT NOT NULL, result TEXT NOT NULL)")
        self.db.commit()
    def execute(self,key,action,approved_hash,crash=False):
        if digest(action)!=approved_hash:raise ValueError("Approval no longer matches exact action")
        # No model permission: deterministic policy controls supported fields and range.
        if set(action)!={"case_id","operation","amount_cents","currency"} or action["operation"]!="SIMULATED_REFUND" or action["currency"]!="EUR" or type(action["amount_cents"]) is not int or not 1<=action["amount_cents"]<=2000:
            raise ValueError("Outside simulated policy")
        with self.db:
            row=self.db.execute("SELECT approved_hash,result FROM operations WHERE key=?",(key,)).fetchone()
            if row:
                if row[0]!=approved_hash:raise ValueError("Idempotency key reused for different action")
                result=json.loads(row[1]); replay=True
            else:
                result={"status":"SIMULATED_ONLY","receipt_id":hashlib.sha256(key.encode()).hexdigest()[:12],"amount_cents":action["amount_cents"]}
                self.db.execute("INSERT INTO operations VALUES (?,?,?)",(key,approved_hash,json.dumps(result)));replay=False
        # Simulates executor committing a result, then worker crashing before acknowledgement.
        if crash: raise RuntimeError("Simulated worker crash after ledger commit")
        return {"result":result,"replayed":replay}
    def count(self):return self.db.execute("SELECT COUNT(*) FROM operations").fetchone()[0]
    def close(self):self.db.close()
ACTION={"case_id":"DEMO-01","operation":"SIMULATED_REFUND","amount_cents":1200,"currency":"EUR"}
def experiment():
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"ledger.sqlite";events=[];l=Ledger(path); key="DEMO-01-operation-01";h=digest(ACTION)
        events.append({"state":"approved","hash":h[:12]})
        try:l.execute(key,ACTION,h,crash=True)
        except RuntimeError as err:events.append({"state":"crashed_after_commit","message":str(err),"ledger_rows":l.count()})
        l.close();l=Ledger(path)
        resumed=l.execute(key,ACTION,h);events.append({"state":"resumed","reply":resumed,"ledger_rows":l.count()})
        try:l.execute(key,{**ACTION,"amount_cents":1500},h)
        except ValueError as err:events.append({"state":"changed_action_blocked","message":str(err)})
        events.append({"state":"complete","ledger_rows":l.count()});l.close();return events
class Tests(unittest.TestCase):
    def setUp(self):self.d=tempfile.TemporaryDirectory();self.path=Path(self.d.name)/"test.sqlite";self.l=Ledger(self.path);self.h=digest(ACTION)
    def tearDown(self):self.l.close();self.d.cleanup()
    def test_exact_action(self):self.assertFalse(self.l.execute("x",ACTION,self.h)["replayed"])
    def test_replay(self):
        a=self.l.execute("x",ACTION,self.h);b=self.l.execute("x",ACTION,self.h);self.assertEqual(a["result"],b["result"]);self.assertEqual(self.l.count(),1)
    def test_crash_recovery(self):
        with self.assertRaises(RuntimeError):self.l.execute("x",ACTION,self.h,crash=True)
        self.l.close();self.l=Ledger(self.path);self.assertTrue(self.l.execute("x",ACTION,self.h)["replayed"]);self.assertEqual(self.l.count(),1)
    def test_changed_approval(self):
        with self.assertRaises(ValueError):self.l.execute("x",{**ACTION,"amount_cents":1500},self.h)
        self.assertEqual(self.l.count(),0)
    def test_key_conflict(self):
        self.l.execute("x",ACTION,self.h);b={**ACTION,"amount_cents":1500}
        with self.assertRaises(ValueError):self.l.execute("x",b,digest(b))
        self.assertEqual(self.l.count(),1)
    def test_limit(self):
        b={**ACTION,"amount_cents":3000}
        with self.assertRaises(ValueError):self.l.execute("x",b,digest(b))
        self.assertEqual(self.l.count(),0)
    def test_invalid_operation(self):
        b={**ACTION,"operation":"REAL_REFUND"}
        with self.assertRaises(ValueError):self.l.execute("x",b,digest(b))
        self.assertEqual(self.l.count(),0)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--test",action="store_true");a=p.parse_args()
    if a.test:unittest.main(argv=["agent_replay"],verbosity=2)
    else:print(json.dumps(experiment(),indent=2))
