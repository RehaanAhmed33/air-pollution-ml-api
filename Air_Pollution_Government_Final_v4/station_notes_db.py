"""MySQL CRUD for user-created station notes; imported government readings are read-only."""
from datetime import datetime, timezone
from mysql_store import connect, initialize, fetch_all

CATEGORIES=('Observation','Data quality','Follow-up')


def init_notes(con):
    initialize(con)


def station_options(con):
    return fetch_all(con,'SELECT id,name,city,state FROM stations ORDER BY state,city,name')


def read_notes(con, station_id=None):
    sql='''SELECT n.id,n.station_id,s.name AS station,s.city,s.state,n.category,
      n.note,n.created_at_utc,n.updated_at_utc
      FROM research_notes n JOIN stations s ON s.id=n.station_id'''
    if station_id is None:
        return fetch_all(con,sql+' ORDER BY n.id DESC')
    return fetch_all(con,sql+' WHERE n.station_id=%s ORDER BY n.id DESC',(int(station_id),))


def _validate(category,note):
    category,note=str(category).strip(),str(note).strip()
    if category not in CATEGORIES:
        raise ValueError('Invalid research-note category.')
    if not 1 <= len(note) <= 2000:
        raise ValueError('Write a note of 1–2000 characters.')
    return category,note


def _write(con,sql,params):
    cur=con.cursor()
    try:
        cur.execute(sql,params)
        ident,count=cur.lastrowid,cur.rowcount
        con.commit()
        return ident,count
    except Exception:
        con.rollback()
        raise
    finally:
        cur.close()


def create_note(con,station_id,category,note):
    category,note=_validate(category,note)
    now=datetime.now(timezone.utc).isoformat(timespec='seconds')
    return _write(con,'''INSERT INTO research_notes
      (station_id,category,note,created_at_utc,updated_at_utc)
      VALUES (%s,%s,%s,%s,%s)''',(int(station_id),category,note,now,now))[0]


def update_note(con,ident,category,note):
    category,note=_validate(category,note)
    now=datetime.now(timezone.utc).isoformat(timespec='seconds')
    return _write(con,'''UPDATE research_notes SET category=%s,note=%s,updated_at_utc=%s
      WHERE id=%s''',(category,note,now,int(ident)))[1] == 1


def delete_note(con,ident):
    return _write(con,'DELETE FROM research_notes WHERE id=%s',(int(ident),))[1] == 1
