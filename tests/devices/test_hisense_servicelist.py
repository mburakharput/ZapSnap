import sqlite3
import unittest
from src.devices.hisense_servicelist import read_servicelist

def make_db():
    c=sqlite3.connect(':memory:')
    try:
        c.executescript("""
            CREATE TABLE Service(Pid INTEGER,Name TEXT,MediaType INTEGER,Encrypted INTEGER, URI TEXT);
            CREATE TABLE Tuner(TunerId INTEGER,Frontend INTEGER,Frequency INTEGER,Oid INTEGER,Tid INTEGER);
            CREATE TABLE DigitalService(ServiceId INTEGER,TunerId INTEGER,Sid INTEGER);
            CREATE TABLE ServiceList(Pid INTEGER,Name TEXT);
            CREATE TABLE ServiceItem(ServiceListId INTEGER,ServiceId INTEGER,ChannelNumber INTEGER,ServiceItem6 INTEGER);
            INSERT INTO Service VALUES(1,'TV',1,0,'private'),(2,'Radio',2,1,'private');
            INSERT INTO Tuner VALUES(1,6,650000,1,2);
            INSERT INTO DigitalService VALUES(1,1,101),(2,1,102);
            INSERT INTO ServiceList VALUES(1,'Antenna'),(2,'FAV1'),(3,'$all');
            INSERT INTO ServiceItem VALUES(1,1,1,0),(1,2,2,0),(2,2,1,0),(3,2,1,0);
        """)
        return c
    except Exception:
        c.close()
        raise

class HisenseServiceListTests(unittest.TestCase):
    def test_terrestrial_favorites_and_privacy(self):
        c=make_db()
        try:
            rows=read_servicelist(c.serialize())
        finally:
            c.close()
        self.assertEqual(len(rows),2)
        self.assertFalse(rows[0]['favorite'])
        self.assertTrue(rows[1]['favorite'])
        self.assertEqual(rows[1]['attrs']['service_type'],2)
        self.assertEqual(rows[1]['attrs']['delivery_system'],'DVB-T2')
        self.assertNotIn('private',str(rows))
    def test_unknown_frontend_and_duplicate_membership_fail(self):
        for sql in ('UPDATE Tuner SET Frontend=99','INSERT INTO ServiceItem VALUES(1,1,2,0)'):
            c=make_db()
            try:
                c.execute(sql)
                with self.assertRaises(ValueError):
                    read_servicelist(c.serialize())
            finally:
                c.close()
