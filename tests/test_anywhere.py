import concurrent.futures
import http.client
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest

from local_bridge.anywhere_db import Database, Conflict
from local_bridge.db_tools import restore
from local_bridge.server import make_server
from local_bridge.snapshot import SnapshotStore
from local_bridge.session import export_session

CHAR="realm:4:Testname:5:FeralDruid"
PROFILE='["Test","Feral","Druid"]'


def session():
    return dict(characterId=CHAR, objective="Quest rewards", minutes=30, researchVersion="2026.12.06.1",
                tasks=[dict(id="task1",label="Check Bonecrusher",kind="gear",status="pending",itemId=18420)], notes="")


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.db=Database(self.root/"main.db")
        self.generation=self.db.sync(0,"")["generation"]

    def op(self, op="first", base=0, value=None, kind="session", key="session1"):
        return dict(operationId=op,generation=self.generation,kind=kind,key=key,baseRevision=base,
                    value=session() if value is None else value)

    def test_persistence_incremental_and_idempotency(self):
        first=self.db.mutate(self.op())
        self.assertEqual(self.db.mutate(self.op()),first)
        with self.assertRaises(ValueError):
            self.db.mutate(self.op(value={**session(),"minutes":60}))
        reopened=Database(self.db.path)
        self.assertEqual(reopened.sync(0,self.generation)["entities"],[first])
        self.assertEqual(reopened.sync(first["revision"],self.generation)["entities"],[])

    def test_concurrent_conflict_and_interrupted_transaction(self):
        first=self.db.mutate(self.op())
        def race(n):
            try: return self.db.mutate(self.op(op=f"op{n}",base=first["revision"],value={**session(),"minutes":n}))
            except Conflict: return None
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(r is not None for r in pool.map(race,(15,60))),1)
        with self.assertRaises(RuntimeError), self.db.transaction(write=True) as db:
            self.db.put(db,"session","should-rollback",session())
            raise RuntimeError("interrupted")
        self.assertEqual(len(self.db.sync(0,"")["entities"]),1)

    def test_backup_restore_generation_and_future_operations(self):
        first=self.db.mutate(self.op())
        backup=self.root/"backup.db"
        self.db.backup(backup)
        self.db.mutate(self.op("new",first["revision"],{**session(),"minutes":120}))
        restore(self.db.path,backup,self.root/"before.db")
        state=self.db.sync(0,self.generation)
        self.assertTrue(state["reset"])
        self.assertEqual(state["entities"][0]["value"]["minutes"],30)
        with self.assertRaises(Conflict):
            self.db.mutate(self.op("stale",first["revision"]))

    def test_idempotent_browser_migration_and_protected_observations(self):
        original=dict(role="cat",items={"18420":"Target"},prices={},decisions={})
        data=dict(profiles={PROFILE:original},history=[dict(id=PROFILE,capturedAt=100,facts={"level":6})])
        self.assertTrue(self.db.migrate_browser(data)["verified"])
        self.db.migrate_browser(data)
        self.assertEqual(len(self.db.observations(history=True)["legacyImported"]),1)
        self.assertEqual(self.db.observations(),[])
        data["profiles"][PROFILE]={**original,"role":"bear"}
        with self.assertRaises(Conflict):
            self.db.migrate_browser(data)
        with self.assertRaises(ValueError):
            self.db.mutate(self.op(kind="observation",key=CHAR,value={"level":60}))

    def test_stable_file_sidecar_while_browser_closed(self):
        epoch=int(time.time())
        source=self.root/"SavedVariables.lua"
        source.write_text(f'FCCDB={{schemaVersion=2,characters={{["{CHAR}"]={{firstName="Feral",surname="Druid",name="Feral Druid",realm="Test",level=20,capturedAt={epoch}}}}}}}')
        store=SnapshotStore(source,lambda rows,progress,notes:self.db.observe(rows))
        store.refresh()
        self.assertEqual(Database(self.db.path).observations()[0]["level"],20)
        source.write_text("invalid partial update")
        store.refresh()
        self.assertEqual(store.payload()["status"],"stale")
        self.assertEqual(Database(self.db.path).observations()[0]["level"],20)

    def test_addon_progress_merge_repeat_old_generation_and_notes(self):
        first=self.db.mutate(self.op())
        self.assertTrue(export_session(first,self.generation).startswith("FCCSESSION1:"))
        update=dict(sessionId="session1",characterId=CHAR,revision=first["revision"],generation=self.generation,
                    taskId="task1",label="Check Bonecrusher",baseStatus="pending",baseNote="",status="done",note="Checked",at=int(time.time()))
        self.db.record_progress({"event1":update},{CHAR})
        self.db.record_progress({"event1":update},{CHAR})
        second=self.db.sync(first["revision"],self.generation)["entities"][0]
        self.assertEqual(second["value"]["tasks"][0]["status"],"done")
        self.db.record_progress({"event2":{**update,"status":"deferred"}},{CHAR})
        self.db.record_progress({"event3":{**update,"generation":"previous"}},{CHAR})
        self.assertEqual(len(self.db.progress_conflicts()),2)
        self.db.record_notes({"note1":dict(characterId=CHAR,note="A note",at=int(time.time()))},{CHAR})
        self.assertEqual(self.db.quick_notes()[0]["note"],"A note")

    def test_loopback_remote_origin_requests_and_bounds(self):
        snapshot=SnapshotStore(self.root/"missing")
        server=make_server(snapshot,0,self.db,"pc.mesh.ts.net","player@example.com")
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        host="pc.mesh.ts.net"
        identity={"Host":host,"Tailscale-User-Login":"player@example.com","X-Forwarded-Proto":"https"}
        def call(path,headers,method="GET",body=None):
            client=http.client.HTTPConnection(*server.server_address,timeout=4)
            try:
                client.request(method,path,body=body,headers=headers)
                response=client.getresponse();response.read();return response.status
            finally:
                client.close()
        self.assertEqual(call("/api/v1/sync",identity),200)
        self.assertEqual(call("/api/v1/sync",{"Host":host}),403)
        self.assertEqual(call("/api/v1/sync",{**identity,"Tailscale-User-Login":"other@example.com"}),403)
        self.assertEqual(call("/api/v1/sync",{"X-Forwarded-Proto":"https"}),403)
        self.assertEqual(call("/health",identity),404)
        self.assertEqual(call("/api/v1/sync",{**identity,"Origin":"https://other.invalid"}),403)
        write={**identity,"Origin":"https://"+host,"X-FCC-Request":"1","Content-Type":"application/json"}
        self.assertEqual(call("/api/v1/operations",identity,"POST","{}"),403)
        self.assertEqual(call("/api/v1/operations",write,"POST","a"*262145),413)
        self.assertEqual(call("/api/v1/migrate-browser",write,"POST","{}"),404)
        self.assertEqual(call("/api/v1/operations",write,"POST",json.dumps(self.op())),200)


if __name__=="__main__":
    unittest.main()
