import os,sys,tempfile
from pathlib import Path
from sqlalchemy import text
with tempfile.TemporaryDirectory() as d:
 os.environ.update(KODI_DB_HOST='localhost',KODI_DB_USER='test',KODI_DB_PASSWORD='test',SQLITE_DATABASE=str(Path(d)/'klm.db'))
 sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
 from app.db.sqlite import init_local_db,sqlite_engine
 import types
 sys.modules["app.db.kodi"]=types.SimpleNamespace(kodi_engine=None)
 from app.services import catalog_v4
 init_local_db()
 with sqlite_engine.begin() as c:
  for mid in (711,712):c.execute(text('INSERT INTO movies(id,title) VALUES (:id,:title)'),{'id':mid,'title':'Грешники' if mid==711 else 'Сохранённый фильм'})
  c.execute(text("INSERT INTO shows(id,title) VALUES (7,'Сериал')"))
  c.execute(text("INSERT INTO seasons_local(id,show_id,number) VALUES (8,7,1)"))
  c.execute(text("INSERT INTO episodes_local(id,show_id,season_id,season_number) VALUES (9,7,8,1)"))
  for mid in (711,712):
   c.execute(text("INSERT INTO dubbings(media_type,media_id,name) VALUES ('movie',:id,'Озвучка')"),{'id':mid})
   c.execute(text("INSERT INTO audio_tracks(media_type,media_id,track_index,source) VALUES ('movie',:id,0,'manual')"),{'id':mid})
   c.execute(text("INSERT INTO scan_info(media_type,media_id) VALUES ('movie',:id)"),{'id':mid})
  c.execute(text("INSERT INTO season_dubbings(show_id,season_number,name) VALUES (7,1,'Озвучка сериала')"))
  c.execute(text("INSERT INTO season_dubbing_migrations(show_id) VALUES (7)"))
  c.execute(text('DELETE FROM movies WHERE id=711')) # main sync already replaced movies from Kodi
 # Stub Kodi queries: existing series and episode retained; deleted movie 711 absent.
 def fake(sql):
  if 'FROM tvshow t' in sql:return [{'id':7,'title':'Сериал','plot':'','premiered':'2020-01-01','age_rating':'','date_added':None,'in_progress':0,'genres':'','rating':None,'poster':None,'fanart':None}]
  if 'FROM seasons s' in sql:return [{'id':8,'show_id':7,'number':1,'name':'S1','plot':'','poster':None}]
  if 'FROM episode e LEFT JOIN files' in sql:return [{'id':9,'show_id':7,'season_id':8,'season_number':1,'number':1,'title':'E1','plot':'','premiered':'2020-01-01','idFile':1,'date_added':None,'resume_seconds':None,'rating':None,'thumb':None,'file_path':'test.mkv','height':1080,'video_codec':'h264','hdr':None}]
  return []
 catalog_v4.query_all=fake
 result=catalog_v4.sync_extended()
 with sqlite_engine.connect() as c:
  def ids(table,kind='movie'):return [r[0] for r in c.execute(text(f"SELECT media_id FROM {table} WHERE media_type=:kind ORDER BY media_id"),{'kind':kind})]
  assert ids('dubbings')==[712],ids('dubbings')
  assert ids('audio_tracks')==[712],ids('audio_tracks')
  assert ids('scan_info')==[712],ids('scan_info')
  assert c.execute(text('SELECT COUNT(*) FROM season_dubbings')).scalar_one()==1
  assert c.execute(text('SELECT COUNT(*) FROM season_dubbing_migrations')).scalar_one()==1
  assert c.execute(text('SELECT COUNT(*) FROM movies WHERE id=711')).scalar_one()==0
  assert c.execute(text('SELECT COUNT(*) FROM movies WHERE id=712')).scalar_one()==1
 print('PASS: deleted movie 711 and its orphan metadata removed; movie 712 and series metadata retained; result:',result)
