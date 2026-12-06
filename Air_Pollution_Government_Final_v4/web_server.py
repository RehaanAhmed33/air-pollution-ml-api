"""Windows-friendly launcher for the Government-only HTML/FastAPI dashboard.
Run: python web_server.py    then http://127.0.0.1:8000
"""
import os
import uvicorn

if __name__ == '__main__':
    uvicorn.run('web_api:app', host=os.getenv('HOST','127.0.0.1'),
                port=int(os.getenv('PORT','8000')), log_level='info')
