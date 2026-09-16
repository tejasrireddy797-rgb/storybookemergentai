web: cd backend && pip install -r requirements.txt && gunicorn -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:$PORT server:app
