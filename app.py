import asyncio
import json
import os
import queue
import threading
from pathlib import Path

import uvicorn
from crewai.events import crewai_event_bus
from crewai.events.types.crew_events import (
    CrewKickoffFailedEvent,
    CrewKickoffCompletedEvent,
)
from crewai.events.types.task_events import (
    TaskCompletedEvent,
    TaskFailedEvent,
    TaskStartedEvent,
)
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agents import create_agents
from crew import build_crew
from llm import get_llm
from tasks import create_tasks

load_dotenv()

app = FastAPI(title="multi-agent")

STATIC_DIR = Path(__file__).parent / "static"

# The four CrewAI tasks, in the order the crew runs them.
STEPS = ["research", "analysis", "specialist", "review"]


class RunRequest(BaseModel):
    task: str


class RunStreamer:
    """Listens to the CrewAI event bus and forwards progress to one run."""

    def __init__(self, tasks: list) -> None:
        self.queue: "queue.Queue[dict]" = queue.Queue()
        self.step_by_task = {str(t.id): i for i, t in enumerate(tasks)}
        self._handlers = [
            (TaskStartedEvent, self._on_task_started),
            (TaskCompletedEvent, self._on_task_completed),
            (TaskFailedEvent, self._on_task_failed),
            (CrewKickoffFailedEvent, self._on_crew_failed),
            (CrewKickoffCompletedEvent, self._on_crew_completed),
        ]
        for event_type, handler in self._handlers:
            crewai_event_bus.register_handler(event_type, handler)

    def _step_of(self, source) -> int | None:
        task_id = str(getattr(source, "id", ""))
        return self.step_by_task.get(task_id)

    def _on_task_started(self, source, _event) -> None:
        step = self._step_of(source)
        if step is not None:
            self.queue.put({"type": "step_start", "step": step})

    def _on_task_completed(self, source, _event) -> None:
        step = self._step_of(source)
        if step is not None:
            self.queue.put({"type": "step_done", "step": step})

    def _on_task_failed(self, _source, event) -> None:
        self.queue.put({"type": "error", "error": f"An agent failed: {event.error}"})

    def _on_crew_failed(self, _source, event) -> None:
        self.queue.put({"type": "error", "error": str(event.error or event)})

    def _on_crew_completed(self, _source, _event) -> None:
        # Real work is delivered via the worker thread; this only marks the end.
        pass

    def close(self) -> None:
        for event_type, handler in self._handlers:
            crewai_event_bus.off(event_type, handler)


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/run")
async def api_run(request: RunRequest):
    task_text = request.task.strip()
    if not task_text:
        return JSONResponse(
            {"error": "Please describe a task for the agents."}, status_code=400
        )
    if not os.getenv("OPENAI_API_KEY") and not os.getenv("GROQ_API_KEY"):
        return JSONResponse(
            {
                "error": (
                    "No API key found. Copy .env.example to .env and set "
                    "OPENAI_API_KEY (or GROQ_API_KEY for the Groq option)."
                )
            },
            status_code=500,
        )

    llm = get_llm()
    agents = create_agents(llm)
    tasks = create_tasks(agents, task_text)
    crew = build_crew(agents, tasks)

    streamer = RunStreamer(tasks)

    def work() -> None:
        try:
            result = crew.kickoff(inputs={"user_request": task_text})
            raw = result.raw if hasattr(result, "raw") else str(result)
            streamer.queue.put({"type": "result", "result": raw})
        except Exception as exc:  # noqa: BLE001 - report any failure to the UI
            streamer.queue.put({"type": "error", "error": str(exc)})
        finally:
            streamer.queue.put({"type": "done"})

    threading.Thread(target=work, daemon=True).start()

    async def generator():
        try:
            yield b'{"type":"start"}\n'
            while True:
                try:
                    item = await asyncio.to_thread(streamer.queue.get, timeout=30)
                except queue.Empty:
                    yield b'{"type":"ping"}\n'
                    continue
                yield (json.dumps(item) + "\n").encode()
                if item.get("type") == "done":
                    break
        finally:
            streamer.close()

    return StreamingResponse(generator(), media_type="application/x-ndjson")


# ---------------------------------------------------------------
# Download the final answer as a PDF or Word (.docx) file
# ---------------------------------------------------------------

class DownloadRequest(BaseModel):
    format: str  # "pdf" or "docx"
    text: str


def _text_to_segments(text: str) -> list[dict]:
    """Split raw agent markdown into styled segments.

    Each segment is a dict: {"type": "heading", "level": 2, "text": ...},
    {"type": "bullet", "text": ...} or {"type": "paragraph", "text": ...}.
    Inline ``**bold**`` markers are left in the text for the DOCX builder
    and stripped for the PDF builder.
    """
    segments: list[dict] = []
    for line in str(text).replace("\r\n", "\n").split("\n"):
        stripped = line.strip()
        if not stripped:
            continue
        heading = None
        for level in (1, 2, 3):
            prefix = "#" * level + " "
            if stripped.startswith(prefix):
                heading = level
                stripped = stripped[len(prefix):]
                break
        if heading is not None:
            segments.append({"type": "heading", "level": heading, "text": stripped})
        elif stripped.startswith(("- ", "* ")):
            segments.append({"type": "bullet", "text": stripped[2:]})
        else:
            segments.append({"type": "paragraph", "text": stripped})
    if not segments:
        segments.append({"type": "paragraph", "text": ""})
    return segments


def _strip_bold(text: str) -> str:
    return text.replace("**", "")


def _make_pdf(text: str) -> bytes:
    from fpdf import FPDF  # local import: keeps startup light

    class AnswerPDF(FPDF):
        def footer(self):
            self.set_y(-16)
            self.set_font("Helvetica", size=8)
            self.set_text_color(163, 149, 139)
            self.cell(0, 8, "multi-agent · let your ideas think together", align="C")

    pdf = AnswerPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()
    pdf.set_margins(22, 22, 22)

    # title
    pdf.set_font("Times", "I", 11)
    pdf.set_text_color(182, 158, 149)
    pdf.cell(0, 7, "multi-agent", align="L")
    pdf.ln(10)
    pdf.set_font("Times", "B", 26)
    pdf.set_text_color(59, 50, 43)
    pdf.cell(0, 12, "your answer", align="L")
    pdf.ln(16)
    pdf.set_draw_color(230, 185, 172)
    pdf.set_line_width(0.5)
    pdf.line(22, pdf.get_y(), 190, pdf.get_y())
    pdf.ln(10)

    ink = (59, 50, 43)
    soft = (111, 98, 89)
    for segment in _text_to_segments(text):
        if segment["type"] == "heading":
            pdf.ln(3)
            size = {1: 17, 2: 14, 3: 12}.get(segment["level"], 12)
            pdf.set_font("Times", "B", size)
            pdf.set_text_color(182, 122, 104)
            pdf.multi_cell(0, 7.5, _strip_bold(segment["text"]))
            pdf.ln(2)
        elif segment["type"] == "bullet":
            pdf.set_font("Helvetica", "", 10.5)
            pdf.set_text_color(*ink)
            pdf.multi_cell(0, 6.5, "  •  " + _strip_bold(segment["text"]))
        else:
            pdf.set_font("Helvetica", "", 10.5)
            pdf.set_text_color(*soft)
            pdf.multi_cell(0, 6.5, _strip_bold(segment["text"]))
            pdf.ln(2)

    return bytes(pdf.output())


def _make_docx(text: str) -> bytes:
    import io

    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    INK = RGBColor(0x3B, 0x32, 0x2B)
    SOFT = RGBColor(0x6F, 0x62, 0x59)
    ACCENT = RGBColor(0xB6, 0x7A, 0x68)

    doc = Document()

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.font.color.rgb = SOFT

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("your answer")
    run.font.name = "Georgia"
    run.font.size = Pt(26)
    run.font.bold = True
    run.font.color.rgb = INK

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    srun = subtitle.add_run("multi-agent · let your ideas think together")
    srun.font.name = "Georgia"
    srun.font.italic = True
    srun.font.size = Pt(9)
    srun.font.color.rgb = ACCENT

    def add_segment(segment: dict) -> None:
        if segment["type"] == "heading":
            p = doc.add_heading(level=min(segment["level"] + 1, 4))
            p.clear()
            r = p.add_run(_strip_bold(segment["text"]))
            r.font.name = "Georgia"
            r.font.color.rgb = ACCENT
            r.font.size = Pt(max(18 - segment["level"] * 2, 12))
        elif segment["type"] == "bullet":
            p = doc.add_paragraph(style="List Bullet")
            _add_rich(p, segment["text"])
        else:
            p = doc.add_paragraph()
            _add_rich(p, segment["text"])

    def _add_rich(paragraph, text: str) -> None:
        for i, part in enumerate(text.split("**")):
            if not part:
                continue
            run = paragraph.add_run(part)
            run.font.color.rgb = INK
            # every other segment of the ** split is bold
            if i % 2 == 1:
                run.font.bold = True

    for segment in _text_to_segments(text):
        add_segment(segment)

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


@app.post("/api/download")
async def api_download(request: DownloadRequest):
    text = request.text.strip()
    if not text:
        return JSONResponse({"error": "There is nothing to download yet."}, status_code=400)
    if request.format not in ("pdf", "docx"):
        return JSONResponse(
            {"error": "format must be 'pdf' or 'docx'."}, status_code=400
        )

    try:
        if request.format == "pdf":
            content = await asyncio.to_thread(_make_pdf, text)
            media_type = "application/pdf"
        else:
            content = await asyncio.to_thread(_make_docx, text)
            media_type = (
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )

        filename = f"multi-agent-answer.{request.format}"
        return Response(
            content=content,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except Exception as exc:  # noqa: BLE001 - report any failure to the UI
        return JSONResponse(
            {"error": f"Could not build the file: {exc}"}, status_code=500
        )


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


if __name__ == "__main__":
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=False)