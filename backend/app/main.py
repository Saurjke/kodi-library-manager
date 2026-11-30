from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import router
from app.core.config import settings
from app.db.sqlite import init_local_db
from app.services.duplicates import schedule_scan
app=FastAPI(title='Kodi Library Manager API',version='1.9.0')
app.add_middleware(CORSMiddleware,allow_origins=['*'],allow_credentials=False,allow_methods=['*'],allow_headers=['*'])
app.include_router(router,prefix='/api')
@app.on_event('startup')
def startup():
    init_local_db()
    schedule_scan()
@app.get('/')
def root(): return {'application':'Kodi Library Manager','version':app.version,'status':'ok'}
