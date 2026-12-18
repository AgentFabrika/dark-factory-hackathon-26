"""Local checks only. Synthetic receipts never enter a run directory."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import recovery
import test_cycle

def sample(i, peak, over=1):
    return dict(revision=f"{i:040x}",built=True, isolated=True, measured=False,
                accepted=False, blocker="measured", probe=dict(probe_sha256="a"*64,
                calls=100, wrong=0, over=over, peak_ms=peak))

class Policy(unittest.TestCase):
    def test_plateau_change_method_then_stop(self):
        rows=[sample(i,2000) for i in range(5)]
        self.assertEqual([recovery.route(rows[:i],row)[0] for i,row in enumerate(rows)],
                         ["target","target","change","change","stop"])

    def test_oscillation_is_not_progress(self):
        rows=[sample(i,x) for i,x in enumerate([4000,2000,3000,2000,3100,2000])]
        self.assertEqual(recovery.route(rows[:-1],rows[-1]),("stop",False))

    def test_real_gain_resets_stall_count(self):
        rows=[sample(i,x) for i,x in enumerate([4000,4000,3900,1800,1180,901])]
        rows[-1]["probe"]["over"]=0
        self.assertEqual(recovery.route(rows[:3],rows[3]),("target",True))
        self.assertTrue(recovery.improved(rows[-2],rows[-1]))
        self.assertFalse(recovery.improved(rows[-1],rows[0]))
        self.assertEqual(recovery.route(rows,rows[-1]),("stop",False))

    def test_no_progress_credit_for_changed_probe_or_new_errors(self):
        a=sample(0,2000)
        for field,val in [("wrong",1),("over",2),("calls",99),("probe_sha256","b"*64)]:
            b=sample(1,800)
            b["probe"][field]=val
            self.assertFalse(recovery.improved(a,b))
        b=sample(1,1200)
        b["isolated"]=False
        self.assertFalse(recovery.improved(a,b))

    def test_machine_record(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            turn=root/"turns/s1-r0-measure/result.json"
            turn.parent.mkdir(parents=True)
            turn.write_text(json.dumps(dict(start="2025-01-01T00:00:00+00:00",
                                             finish="2099-01-01T00:00:00+00:00")))
            probe=root/"band-work/tune/checks/replay-1.py"
            probe.parent.mkdir(parents=True)
            probe.write_text("# fixture")
            db=root/"state/tune/data/opencode/opencode.db"
            db.parent.mkdir(parents=True)
            con=sqlite3.connect(db)
            con.execute("CREATE TABLE part(time_updated INTEGER, data TEXT)")
            row=dict(type="tool",tool="bash",state=dict(status="completed",metadata=dict(exit=0),
                input=dict(command=f"{recovery.PYTHON} -B checks/replay-1.py"),
                output="DF310 70 2 4 1670.53\n"))
            with patch.multiple(recovery,ROOT=root,OP=root):
                for i,valid in enumerate([True,False,False]):
                    if i==1:
                        row["state"]["output"]="DF310 70 77 2 1200"
                    if i==2:
                        row["state"]["output"]="misc text"
                    con.execute("INSERT INTO part VALUES(?,?)",(4000000000000+i,json.dumps(row)))
                    con.commit()
                    out=recovery.observed(1,"s1-r0")
                    self.assertEqual(bool(out),valid)
                    if valid:
                        self.assertEqual(out["peak_ms"],1670.53)
            con.close()


class RecoveryRun(test_cycle.Relay):
    def test_progress_does_not_grant_acceptance(self):
        self.reject=4
        replay=[sample(i,x)["probe"] for i,x in enumerate([4000,2800,2010,1520,690])]
        replay[-1]["over"]=0
        with patch.object(recovery,"observed",side_effect=replay):
            rev=self.run_trial()
        rec=self.op/"records"
        self.assertEqual(json.loads((rec/"s1-verified.json").read_text())["round"],4)
        self.assertEqual(json.loads((rec/"s1-verified.json").read_text())["revision"],rev)
        self.assertTrue(json.loads((rec/"s1-r3-repair.json").read_text())["evidence"]["improved"])

    def run_trial(self):
        import cycle
        return cycle.run_stage(1,{})
