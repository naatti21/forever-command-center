import concurrent.futures
import http.client
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest

from local_bridge.anywhere_db import Database, Conflict, encode
from local_bridge.db_tools import restore
from local_bridge.server import make_server
from local_bridge.snapshot import SnapshotStore

CHAR="realm:4:Testname:5:FeralDruid"
PROFILE='["Test","Feral","Druid"]'


def profile():
    return dict(role="cat",items={},prices={"Copper":30},decisions={})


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

    def op(self, op="first", base=0, value=None, kind="profile", key=PROFILE):
        return dict(operationId=op,generation=self.generation,kind=kind,key=key,baseRevision=base,
                    value=profile() if value is None else value)

    def test_weight_scope_matches_profile_class_spec_and_simulated_level(self):
        from local_bridge.anywhere_db import valid_entity
        entry = {"at": 123, "w": {"1": 1}}
        data = {**profile(), "statWeights": {"cat": entry}}
        self.assertTrue(valid_entity("profile", PROFILE, data))  # Existing unscoped profile.
        scope = dict(character=CHAR, spec="cat", level=60, classFile="DRUID", job="fixture")
        entry["scope"] = scope
        self.assertTrue(valid_entity("profile", PROFILE, data))
        for change in (dict(level=25), dict(classFile="MAGE"), dict(spec="bear"),
                       dict(character=CHAR.replace("Test", "Else"))):
            entry["scope"] = {**scope, **change}
            self.assertFalse(valid_entity("profile", PROFILE, data))

    def test_persistence_incremental_and_idempotency(self):
        first=self.db.mutate(self.op())
        self.assertEqual(self.db.mutate(self.op()),first)
        with self.assertRaises(ValueError):
            self.db.mutate(self.op(value={**profile(),"prices":{"Copper":60}}))
        reopened=Database(self.db.path)
        self.assertEqual(reopened.sync(0,self.generation)["entities"],[first])
        self.assertEqual(reopened.sync(first["revision"],self.generation)["entities"],[])

    def test_concurrent_conflict_and_interrupted_transaction(self):
        first=self.db.mutate(self.op())
        def race(n):
            try: return self.db.mutate(self.op(op=f"op{n}",base=first["revision"],value={**profile(),"prices":{"Copper":n}}))
            except Conflict: return None
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(r is not None for r in pool.map(race,(15,60))),1)
        with self.assertRaises(RuntimeError), self.db.transaction(write=True) as db:
            self.db.put(db,"profile","should-rollback",profile())
            raise RuntimeError("interrupted")
        self.assertEqual(len(self.db.sync(0,"")["entities"]),1)

    def test_backup_restore_generation_and_future_operations(self):
        first=self.db.mutate(self.op())
        backup=self.root/"backup.db"
        self.db.backup(backup)
        self.db.mutate(self.op("new",first["revision"],{**profile(),"prices":{"Copper":120}}))
        restore(self.db.path,backup,self.root/"before.db")
        state=self.db.sync(0,self.generation)
        self.assertTrue(state["reset"])
        self.assertEqual(state["entities"][0]["value"]["prices"]["Copper"],30)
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
        store=SnapshotStore(source,self.db.observe)
        store.refresh()
        self.assertEqual(Database(self.db.path).observations()[0]["level"],20)
        source.write_text("invalid partial update")
        store.refresh()
        self.assertEqual(store.payload()["status"],"stale")
        self.assertEqual(Database(self.db.path).observations()[0]["level"],20)

    def test_retired_sessions_are_exported_without_sync_or_mutation(self):
        with self.db.transaction(write=True) as db:
            old = self.db.put(db,"session","old-plan",session())
            db.execute("INSERT INTO quick_notes VALUES (?,?)", ("note1",encode({"note":"Preserved"})))
            db.execute("INSERT INTO addon_events VALUES (?,?,?)", ("event1","conflict",encode({"status":"done"})))
        sync=self.db.sync(0,self.generation)
        self.assertEqual(sync["cursor"],old["revision"])
        self.assertEqual(sync["entities"],[])
        with self.assertRaises(ValueError):
            self.db.mutate(self.op(kind="session",key="old-plan",value=session()))
        archive=self.db.retired_sessions()
        self.assertEqual(archive["sessions"][0]["value"],session())
        self.assertEqual(archive["notes"][0]["value"]["note"],"Preserved")
        self.assertEqual(archive["events"][0]["status"],"conflict")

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
        for headers, remote in ((identity, True), ({}, False)):
            client=http.client.HTTPConnection(*server.server_address,timeout=4)
            client.request("GET","/connected",headers=headers)
            response=client.getresponse()
            self.assertEqual(response.status,200)
            self.assertEqual("https://www.googleapis.com/drive/v3/files/" in response.getheader("Content-Security-Policy"), remote)
            response.read()
            client.close()
        self.assertEqual(call("/api/v1/sync",identity),200)
        client=http.client.HTTPConnection(*server.server_address,timeout=4)
        client.request("GET","/api/v1/sync",headers=identity)
        self.assertEqual(json.loads(client.getresponse().read())["appVersion"],(Path(__file__).parents[1]/"VERSION").read_text().strip())
        client.close()
        self.assertEqual(call("/api/v1/sync",{"Host":host}),403)
        self.assertEqual(call("/api/v1/sync",{**identity,"Tailscale-User-Login":"other@example.com"}),403)
        self.assertEqual(call("/api/v1/sync",{"X-Forwarded-Proto":"https"}),403)
        self.assertEqual(call("/health",identity),404)
        self.assertEqual(call("/api/v1/retired-sessions",identity),404)
        self.assertEqual(call("/api/v1/retired-sessions",{}),200)
        self.assertEqual(call("/api/v1/sync",{**identity,"Origin":"https://other.invalid"}),403)
        write={**identity,"Origin":"https://"+host,"X-FCC-Request":"1","Content-Type":"application/json"}
        self.assertEqual(call("/api/v1/operations",identity,"POST","{}"),403)
        self.assertEqual(call("/api/v1/operations",write,"POST","a"*262145),413)
        self.assertEqual(call("/api/v1/migrate-browser",write,"POST","{}"),404)
        self.assertEqual(call("/api/v1/operations",write,"POST",json.dumps(self.op())),200)


if __name__=="__main__":
    unittest.main()
