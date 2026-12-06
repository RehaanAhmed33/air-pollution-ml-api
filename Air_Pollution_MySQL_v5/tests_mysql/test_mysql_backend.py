import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import mysql_store as m
import station_notes_db as n

class Cursor:
    def __init__(self,con):
        self.con=con
        self.rowcount=1
        self.lastrowid=23
    def execute(self,sql,params=()):
        self.con.writes.append((sql,params))
    def close(self): pass

class FakeConnection:
    def __init__(self):
        self.writes=[]
        self.commits=0
        self.rollbacks=0
    def cursor(self,**kwargs): return Cursor(self)
    def commit(self): self.commits+=1
    def rollback(self): self.rollbacks+=1
    def close(self): pass

class MySQLTests(unittest.TestCase):
    def test_password_not_optional(self):
        with patch.dict(os.environ,{'MYSQL_USER':'','MYSQL_PASSWORD':''}):
            with self.assertRaisesRegex(RuntimeError,'MYSQL_USER'):
                m.mysql_settings()

    def test_settings(self):
        with patch.dict(os.environ,{'MYSQL_USER':'testuser','MYSQL_PASSWORD':'secret',
                                    'MYSQL_DATABASE':'air_pollution_monitoring','MYSQL_PORT':'3306'}):
            result=m.mysql_settings()
        self.assertEqual(result['port'],3306)
        self.assertEqual(result['user'],'testuser')
        self.assertNotIn('sqlite',str(result))

    def test_schema_has_four_tables_and_fks(self):
        self.assertEqual(len(m.DDL),4)
        text=' '.join(m.DDL).lower()
        for name in ('snapshots','stations','readings','research_notes'):
            self.assertIn('create table if not exists '+name,text)
        self.assertIn('foreign key (station_id)',text)
        self.assertIn('on delete restrict',text)
        self.assertIn('unique key uq_reading',text)

    def test_csv_has_original_required_columns(self):
        csv=('country,state,city,station,last_update,latitude,longitude,pollutant_id,pollutant_min,pollutant_max,pollutant_avg\n'
             'India,Telangana,Hyderabad,Station A,26-11-2026 12:00:00,17.385,78.48,PM2.5,1,5,3\n').encode()
        frame=m.parse_csv(csv)
        self.assertEqual(frame.iloc[0]['pollutant_avg'],'3')

    def test_csv_rejects_missing_columns(self):
        with self.assertRaisesRegex(ValueError,'Missing columns'):
            m.parse_csv(b'pollutant_id,station\nPM2.5,abc\n')

    def test_count_table_disallows_sql_injection(self):
        with self.assertRaises(ValueError):
            m.count_table(None,'stations; DROP TABLE stations')

    def test_notes_validation(self):
        with self.assertRaises(ValueError):n._validate('Unknown','Note')
        with self.assertRaises(ValueError):n._validate('Observation',' ')

    def test_create_update_delete_notes_parameterized_and_committed(self):
        fake=FakeConnection()
        idx=n.create_note(fake,1,'Observation','First note')
        self.assertEqual(idx,23)
        self.assertTrue(n.update_note(fake,idx,'Follow-up','Reviewed'))
        self.assertTrue(n.delete_note(fake,idx))
        self.assertEqual(fake.commits,3)
        self.assertEqual(fake.rollbacks,0)
        self.assertTrue(all('%s' in sql for sql,_ in fake.writes))
        self.assertFalse(any('First note' in sql or 'Reviewed' in sql for sql,_ in fake.writes))

    def test_schema_initialization_commits(self):
        fake=FakeConnection()
        m.initialize(fake)
        self.assertEqual(len(fake.writes),4)
        self.assertEqual(fake.commits,1)

    def test_original_db_has_3990_records_for_migration(self):
        import sqlite3
        source=Path(__file__).resolve().parents[1]/'migration'/'legacy_sqlite_backup.db'
        self.assertTrue(source.is_file())
        with sqlite3.connect(source) as con:
            self.assertEqual(con.execute('SELECT count(*) FROM stations').fetchone()[0],570)
            self.assertEqual(con.execute('SELECT count(*) FROM readings').fetchone()[0],3990)
            self.assertEqual(con.execute('SELECT count(*) FROM snapshots').fetchone()[0],1)

if __name__=='__main__':unittest.main()
