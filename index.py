from fastapi import FastAPI
from nicegui import run, ui
from firebase_config import APP_STORAGE_SECRET
import main  # noqa: F401 (@ui.page("/") register hota hai)

# Vercel par process pool nahi ban sakta, is liye band kar diya
run.setup = lambda: None

app = FastAPI()

ui.run_with(
    app,
    title="HomeCare — Services Marketplace",
    storage_secret=APP_STORAGE_SECRET,
)
