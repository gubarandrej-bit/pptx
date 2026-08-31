import os
from fastapi import FastAPI, Request, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware

from app.init_db import init_db
from app.routers import users, ntd, audit

# Initialize DB
init_db()

app = FastAPI(
    title="Инженерный Аудит и Проверка РД (НТД РФ)",
    description="Система анализа и проверки рабочей документации по инженерным системам на соответствие нормативно-техническим документам и законодательству РФ",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Static Files & Templates
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

# Include Routers
app.include_router(users.router)
app.include_router(ntd.router)
app.include_router(audit.router)

@app.get("/")
def read_root(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
