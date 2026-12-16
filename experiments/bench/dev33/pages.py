"""Count logged bytes for 600 transactions of 300 rows. No physical latency inference."""
import sqlite3
import tempfile
from pathlib import Path

source = Path('stage-1/exposure/store.py').read_text()
schema = source[source.index("CREATE TABLE IF NOT EXISTS exposures("):source.index('CREATE TABLE IF NOT EXISTS plans(')]
for pagesize, mode in [(4096,'original'),(4096,'cover'),(4096,'one'),(1024,'one')]:
    with tempfile.TemporaryDirectory() as tmp:
        c = sqlite3.connect(str(Path(tmp)/'db'), isolation_level=None)
        c.execute(f'PRAGMA page_size={pagesize}')
        c.execute('PRAGMA journal_mode=WAL')
        c.execute('PRAGMA synchronous=FULL')
        c.execute('PRAGMA wal_autocheckpoint=0')
        c.executescript(schema)
        if mode == 'cover':
            c.execute('CREATE INDEX exposures_planner_open ON exposures(closed_day, deployment_id, advisory_id, package, version, opened_day, fix_by)')
        if mode == 'one':
            c.execute('DROP INDEX exposures_deployment_open')
        c.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        frames = 0
        for a in range(600):
            c.execute('BEGIN IMMEDIATE')
            c.executemany('INSERT INTO exposures(deployment_id,advisory_id,package,version,opened_day,fix_by) VALUES(?,?,?,?,?,?)',
                          [(f'd{i:03}',f'A{a:03}','p000','1.0.0',0,30)for i in range(300)])
            c.execute('COMMIT')
            if a % 12 == 11:
                busy, logged, done = c.execute('PRAGMA wal_checkpoint(PASSIVE)').fetchone()
                assert not busy and logged == done
                frames += logged
        assert c.execute('SELECT count(*) FROM exposures').fetchone()[0] == 180000
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        print(pagesize,mode,frames,frames*(24+pagesize),flush=True)
        c.close()
