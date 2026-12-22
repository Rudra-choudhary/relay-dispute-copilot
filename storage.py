"""Keep synthetic payment queries in SQLite. Store review and live history separately."""
from contextlib import contextmanager
import os,sqlite3


class Store:
    def __init__(self,db,pg):
        self.db=db
        self.pg=pg

    def execute(self,sql,args=()):
        return self.db.execute(sql.replace('?','%s') if self.pg else sql,args)


@contextmanager
def connect(path,write=False):
    url=os.getenv('DATABASE_URL')
    if url:
        import psycopg
        from psycopg.rows import dict_row
        db=psycopg.connect(url,row_factory=dict_row,connect_timeout=8)
    else:
        db=sqlite3.connect(path,timeout=5)
        db.row_factory=sqlite3.Row
    try:
        con=Store(db,bool(url))
        if write:
            if url:con.execute('SELECT pg_advisory_xact_lock(763491)')
            else:con.execute('BEGIN IMMEDIATE')
        yield con
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:db.close()


def initialize(path):
    with connect(path,True) as con:
        seq='BIGSERIAL' if con.pg else 'INTEGER'
        con.execute(f"""CREATE TABLE IF NOT EXISTS events (
        seq {seq} PRIMARY KEY, cid TEXT NOT NULL, action TEXT NOT NULL,
        note TEXT NOT NULL, route TEXT NOT NULL, created TEXT NOT NULL)""")
        con.execute(f"""CREATE TABLE IF NOT EXISTS runs (
        seq {seq} PRIMARY KEY, cid TEXT NOT NULL, payload TEXT NOT NULL)""")
