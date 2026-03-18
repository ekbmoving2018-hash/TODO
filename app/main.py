from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Literal, Optional

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates


FilterValue = Literal["all", "active", "completed"]


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    completed: bool


app = FastAPI()

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
DATA_FILE = BASE_DIR / "data.json"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

_lock = Lock()


def _load_tasks() -> list[Task]:
    if not DATA_FILE.exists():
        return []
    try:
        raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            return []
        tasks: list[Task] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            task_id = str(item.get("id", "")).strip()
            title = str(item.get("title", "")).strip()
            completed = bool(item.get("completed", False))
            if not task_id or not title:
                continue
            tasks.append(Task(id=task_id, title=title, completed=completed))
        return tasks
    except Exception:
        return []


def _save_tasks(tasks: list[Task]) -> None:
    DATA_FILE.write_text(
        json.dumps([task.__dict__ for task in tasks], ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )


def _parse_filter(value: Optional[str]) -> FilterValue:
    if value in ("all", "active", "completed"):
        return value
    return "all"


def _filtered(tasks: list[Task], flt: FilterValue) -> list[Task]:
    if flt == "active":
        return [t for t in tasks if not t.completed]
    if flt == "completed":
        return [t for t in tasks if t.completed]
    return tasks


def _back_to_list(request: Request, flt: FilterValue) -> RedirectResponse:
    url = request.url_for("index")
    return RedirectResponse(url=f"{url}?filter={flt}", status_code=303)


@app.get("/", name="index")
def index(request: Request, filter: Optional[str] = None):  # noqa: A002
    flt = _parse_filter(filter)
    with _lock:
        tasks = _load_tasks()

    context = {
        "request": request,
        "filter": flt,
        "tasks": _filtered(tasks, flt),
        "count_all": len(tasks),
        "count_active": sum(1 for t in tasks if not t.completed),
        "count_completed": sum(1 for t in tasks if t.completed),
        "app_title": "Tasks",
        "page_title": "My Tasks",
        "ui_theme": os.getenv("UI_THEME", "light"),
        "ui_density": os.getenv("UI_DENSITY", "comfortable"),
    }
    return templates.TemplateResponse("index.html", context)


@app.post("/tasks")
def add_task(
    request: Request,
    title: str = Form(...),
    filter: Optional[str] = Form(None),  # noqa: A002
):
    flt = _parse_filter(filter)
    title = title.strip()
    if not title:
        return _back_to_list(request, flt)

    with _lock:
        tasks = _load_tasks()
        task_id = str(max((int(t.id) for t in tasks if t.id.isdigit()), default=0) + 1)
        tasks.insert(0, Task(id=task_id, title=title, completed=False))
        _save_tasks(tasks)

    return _back_to_list(request, flt)


@app.post("/tasks/{task_id}/toggle")
def toggle_task(
    task_id: str,
    request: Request,
    filter: Optional[str] = Form(None),  # noqa: A002
):
    flt = _parse_filter(filter)
    with _lock:
        tasks = _load_tasks()
        found = False
        updated: list[Task] = []
        for t in tasks:
            if t.id == task_id:
                found = True
                updated.append(Task(id=t.id, title=t.title, completed=not t.completed))
            else:
                updated.append(t)
        if not found:
            raise HTTPException(status_code=404, detail="Task not found")
        _save_tasks(updated)
    return _back_to_list(request, flt)


@app.post("/tasks/{task_id}/delete")
def delete_task(
    task_id: str,
    request: Request,
    filter: Optional[str] = Form(None),  # noqa: A002
):
    flt = _parse_filter(filter)
    with _lock:
        tasks = _load_tasks()
        remaining = [t for t in tasks if t.id != task_id]
        if len(remaining) == len(tasks):
            raise HTTPException(status_code=404, detail="Task not found")
        _save_tasks(remaining)
    return _back_to_list(request, flt)
