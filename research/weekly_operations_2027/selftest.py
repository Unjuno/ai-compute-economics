"""CP58 deterministic offline integration tests. No market data or network."""
import copy
import datetime as dt
from pathlib import Path
import tempfile
import urllib.error

from src import prospective as p, prospective_gpu as g
from research.private_archive_2027 import archive as a
from research.pilot_rehearsal_2027 import rehearse as r
from research.weekly_operations_2027 import run as q

def reject(fn, reason):
    try:
        fn()
    except ValueError as error:
        assert reason in str(error), str(error)
        return
    raise AssertionError("expected rejection: " + reason)

def main():
    calls = []
    def core_capture(store, source, week, *, clock):
        calls.append((source,week))
        if source == q.SOURCES[0]:
            fetch = r.fake_fetch(*r.aws_payload())
        elif source == q.SOURCES[1]:
            fetch = r.fake_fetch(r.btc_payload(week, 1, partial=True))
        else:
            fetch = r.fake_fetch(*r.token_payload(week, 1))
        return p.capture(store, source, week, clock=clock, fetch=fetch)
    def gpu_capture(store, week, *, clock):
        calls.append((q.SOURCES[-1],week))
        return g.capture(store, week, clock=clock, fetch=r.fake_fetch(*r.gpu_payload(week,1)), wait=lambda _:None)
    with tempfile.TemporaryDirectory(prefix="cp58-synthetic-") as d:
        root=Path(d);core=root/"core";gpu=root/"gpu";core.mkdir();gpu.mkdir()
        w=q.WEEKS[0]; cutoff, deadline=p.week_window(w)
        kwargs={"core_capture":core_capture,"gpu_capture":gpu_capture}
        reject(lambda:q.operate(core,gpu,w,clock=r.Clock(cutoff+dt.timedelta(microseconds=500000)),**kwargs),"no fully closed")
        assert calls==[]
        first=q.operate(core,gpu,w,clock=r.clock_for(w),**kwargs)
        assert len(calls)==4 and len(first["receipt_index"])==4
        assert [x["action"] for x in first["actions"]]==["CAPTURE_ONCE"]*4
        assert sum(s["state"]=="complete" for s in first["slots"])==3
        assert next(s for s in first["slots"] if s["source"]==q.SOURCES[1] and s["week_label_utc"]==w)["state"]=="open"
        # All four attempts, including the partial BTC receipt, suppress a retry.
        again=q.operate(core,gpu,w,clock=r.clock_for(w,9),**kwargs)
        assert len(calls)==4 and again["receipt_index"]==first["receipt_index"]
        assert all(x["action"]=="SKIP_EXISTING_ATTEMPT" for x in again["actions"])
        late=q.operate(core,gpu,w,clock=r.Clock(deadline+dt.timedelta(seconds=2)),**kwargs)
        assert len(calls)==4 and len(late["receipt_index"])==5
        assert sum(s["missing_receipt_recorded"] for s in late["slots"])==1
        assert sum(s["state"]=="complete" for s in late["slots"])==3
        # A skipped entire second week closes four slots without HTTP.
        w2=q.WEEKS[1];late2=q.operate(core,gpu,w2,clock=r.Clock(p.week_window(w2)[1]+dt.timedelta(seconds=2)),**kwargs)
        assert len(calls)==4 and len(late2["receipt_index"])==9
        assert sum(s["state"]=="missed" for s in late2["slots"])==5
        # Future or stale week and prior archive continuity.
        reject(lambda:q.operate(core,gpu,w,clock=r.clock_for(w2),**kwargs),"not latest")
        reject(lambda:q.operate(core,gpu,w2,clock=r.clock_for(w2),**kwargs),"future receipt")
        packed=a.pack(core,gpu,root/"saved.zip")
        record={"schema_version":1,"kind":"CP58_STAGE","archive":packed,**late2,
                "production_enabled":False,"production_predictions":0}
        sha=packed["archive_sha256"]
        q.prior_gate(sha,record)
        q.compare_predecessor(q.verified_index(core,gpu),record)
        reject(lambda:q.prior_gate(sha,None),"preceding")
        reject(lambda:q.prior_gate("0"*64,record),"mismatch")
        changed=copy.deepcopy(record);changed["receipt_index"].pop()
        reject(lambda:q.compare_predecessor(q.verified_index(core,gpu),changed),"index mismatch")
        copycheck=q.verify_copy(root/"saved.zip",record,root/"recovered",
                                clock=r.Clock(p.week_window(w2)[1]+dt.timedelta(hours=1)))
        assert copycheck["status"]=="PASS" and copycheck["receipts"]==9
        assert not copycheck["remote_persistence_attested_by_code"]
        reject(lambda:q.verify_copy(root/"saved.zip",changed,root/"bad-recovered",
                     clock=r.Clock(p.week_window(w2)[1]+dt.timedelta(hours=1))),"index mismatch")
        changed=copy.deepcopy(record);changed["slots"][0]["attempts"]+=1
        reject(lambda:q.verify_copy(root/"saved.zip",changed,root/"bad-status",
                     clock=r.Clock(p.week_window(w2)[1]+dt.timedelta(hours=1))),"slot status mismatch")
        assert r.snapshot(core,gpu)==r.snapshot(root/"recovered"/a.PREFIXES[0],root/"recovered"/a.PREFIXES[1])
    print("PASS CP58: fully closed calendar; 4 one-shot source attempts; partial retry suppressed; 5 missing closures; predecessor and copied archive checks; no live HTTP or production forecasts")

if __name__ == "__main__":
    main()
