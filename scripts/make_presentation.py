"""Generate the five-minute presentation with python-pptx.

Run:
    python scripts/make_presentation.py

The deck uses the real screenshots in ``screenshots/`` and the verified test
results. It never invents a screenshot or an API result.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "screenshots"
OUTPUT = ROOT / "After_Sales_Support_Assistant.pptx"

# Palette
NAVY = RGBColor(15, 23, 42)
SLATE = RGBColor(51, 65, 85)
MUTED = RGBColor(100, 116, 139)
LIGHT = RGBColor(241, 245, 249)
WHITE = RGBColor(255, 255, 255)
TEAL = RGBColor(13, 148, 136)
TEAL_DARK = RGBColor(15, 118, 110)
AMBER = RGBColor(217, 119, 6)
RED = RGBColor(220, 38, 38)
BLUE = RGBColor(37, 99, 235)
GREEN = RGBColor(22, 163, 74)

FONT = "Segoe UI"
MONO = "Consolas"


def _slide(prs: Presentation):
    return prs.slides.add_slide(prs.slide_layouts[6])


def _bg(slide, color: RGBColor = WHITE) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _text(
    slide,
    text: str,
    left: float,
    top: float,
    width: float,
    height: float,
    size: int = 18,
    color: RGBColor = SLATE,
    bold: bool = False,
    font: str = FONT,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    anchor: MSO_ANCHOR = MSO_ANCHOR.TOP,
    line_spacing: float = 1.05,
):
    box = slide.shapes.add_textbox(
        Inches(left), Inches(top), Inches(width), Inches(height)
    )
    frame = box.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = 0
    frame.margin_right = 0
    frame.margin_top = 0
    frame.margin_bottom = 0
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    paragraph.line_spacing = line_spacing
    run = paragraph.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = font
    run.font.color.rgb = color
    return box


def _bullets(
    slide,
    items: list[str],
    left: float,
    top: float,
    width: float,
    height: float,
    size: int = 18,
    color: RGBColor = SLATE,
    bullet_color: RGBColor = TEAL,
    spacing: int = 8,
):
    box = slide.shapes.add_textbox(
        Inches(left), Inches(top), Inches(width), Inches(height)
    )
    frame = box.text_frame
    frame.word_wrap = True
    frame.margin_left = 0
    frame.margin_right = 0
    frame.margin_top = 0
    frame.margin_bottom = 0
    for index, item in enumerate(items):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.space_after = Pt(spacing)
        paragraph.line_spacing = 1.0
        marker = paragraph.add_run()
        marker.text = "•  "
        marker.font.size = Pt(size)
        marker.font.bold = True
        marker.font.name = FONT
        marker.font.color.rgb = bullet_color
        run = paragraph.add_run()
        run.text = item
        run.font.size = Pt(size)
        run.font.name = FONT
        run.font.color.rgb = color
    return box


def _rect(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    fill: RGBColor,
    line: RGBColor | None = None,
    radius: bool = True,
    line_width: float = 1.0,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(
        shape_type,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(line_width)
    if radius:
        try:
            shape.adjustments[0] = 0.08
        except Exception:
            pass
    shape.shadow.inherit = False
    return shape


def _box(
    slide,
    title: str,
    body: str,
    left: float,
    top: float,
    width: float,
    height: float,
    accent: RGBColor = TEAL,
    fill: RGBColor = LIGHT,
    title_size: int = 16,
    body_size: int = 12,
):
    _rect(slide, left, top, width, height, fill=fill, line=accent, line_width=1.2)
    _rect(slide, left, top, 0.09, height, fill=accent, radius=False)
    _text(
        slide,
        title,
        left + 0.22,
        top + 0.13,
        width - 0.35,
        0.36,
        size=title_size,
        color=NAVY,
        bold=True,
    )
    _text(
        slide,
        body,
        left + 0.22,
        top + 0.52,
        width - 0.35,
        height - 0.62,
        size=body_size,
        color=SLATE,
    )


def _header(slide, kicker: str, title: str, number: int) -> None:
    _rect(slide, 0, 0, 13.333, 0.12, fill=TEAL, radius=False)
    _text(slide, kicker.upper(), 0.62, 0.36, 7.0, 0.3, size=10, color=TEAL_DARK, bold=True)
    _text(slide, title, 0.62, 0.66, 11.9, 0.7, size=30, color=NAVY, bold=True)
    _text(slide, f"{number:02d}", 12.35, 7.02, 0.5, 0.3, size=10, color=MUTED, align=PP_ALIGN.RIGHT)
    _text(
        slide,
        "After-Sales Support Assistant  ·  SmartHub X2",
        0.62,
        7.02,
        7.0,
        0.3,
        size=9,
        color=MUTED,
    )


def _code(slide, code: str, left: float, top: float, width: float, height: float):
    _rect(slide, left, top, width, height, fill=NAVY, radius=True)
    box = slide.shapes.add_textbox(
        Inches(left + 0.22), Inches(top + 0.15), Inches(width - 0.4), Inches(height - 0.28)
    )
    frame = box.text_frame
    frame.word_wrap = True
    frame.margin_left = 0
    frame.margin_right = 0
    frame.margin_top = 0
    frame.margin_bottom = 0
    for index, line in enumerate(code.splitlines()):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.line_spacing = 0.98
        run = paragraph.add_run()
        run.text = line if line else " "
        run.font.name = MONO
        run.font.size = Pt(11)
        run.font.color.rgb = RGBColor(226, 232, 240)


def _picture_fit(slide, path: Path, left: float, top: float, width: float, height: float):
    if not path.exists():
        raise FileNotFoundError(f"Required screenshot is missing: {path}")
    with Image.open(path) as image:
        image_width, image_height = image.size
    scale = min(width / image_width, height / image_height)
    draw_width = image_width * scale
    draw_height = image_height * scale
    draw_left = left + (width - draw_width) / 2
    draw_top = top + (height - draw_height) / 2
    frame = _rect(
        slide,
        draw_left - 0.03,
        draw_top - 0.03,
        draw_width + 0.06,
        draw_height + 0.06,
        fill=WHITE,
        line=RGBColor(203, 213, 225),
        radius=False,
    )
    frame.shadow.inherit = False
    slide.shapes.add_picture(
        str(path),
        Inches(draw_left),
        Inches(draw_top),
        Inches(draw_width),
        Inches(draw_height),
    )


def _chip(slide, text: str, left: float, top: float, color: RGBColor = TEAL) -> float:
    width = 0.105 * len(text) + 0.5
    _rect(slide, left, top, width, 0.36, fill=WHITE, line=color, line_width=1.2)
    _text(
        slide,
        text,
        left,
        top + 0.055,
        width,
        0.26,
        size=11,
        color=color,
        bold=True,
        align=PP_ALIGN.CENTER,
    )
    return width


def build() -> Path:
    if not SHOTS.exists():
        raise FileNotFoundError(
            "The screenshots directory is missing. Run the Streamlit app and "
            "scripts/capture_screenshots.py first."
        )

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # ------------------------------------------------------------------ 1
    slide = _slide(prs)
    _bg(slide, NAVY)
    _rect(slide, 0, 0, 0.22, 7.5, fill=TEAL, radius=False)
    _text(slide, "FINAL PROJECT  ·  PYTHON AGENT APPLICATION", 0.85, 1.05, 10.5, 0.35, size=12, color=RGBColor(148, 163, 184), bold=True)
    _text(slide, "After-Sales Support\nAssistant", 0.82, 1.5, 10.8, 1.8, size=52, color=WHITE, bold=True, line_spacing=0.95)
    _text(
        slide,
        "Grounded document answers, real ticket tools and safety-first routing\nfor the SmartHub X2 home gateway.",
        0.88,
        3.55,
        8.6,
        0.9,
        size=20,
        color=RGBColor(203, 213, 225),
    )
    chip_x = 0.88
    for label, color in (
        ("Module A · Tool calling", TEAL),
        ("Module B · RAG", GREEN),
        ("Module D · Streamlit", BLUE),
    ):
        chip_x += _chip(slide, label, chip_x, 4.85, color) + 0.24
    _text(
        slide,
        "66 automated tests  ·  35 real ticket rows  ·  3 supplied PDFs",
        0.88,
        5.55,
        9.5,
        0.4,
        size=14,
        color=RGBColor(148, 163, 184),
    )
    _text(
        slide,
        "All documents and ticket rows are simulated training data.",
        0.88,
        6.55,
        9.5,
        0.3,
        size=10,
        color=RGBColor(100, 116, 139),
    )
    slide.notes_slide.notes_text_frame.text = (
        "Good morning. This is the After-Sales Support Assistant for the SmartHub X2. "
        "The goal is a support desk that answers from the supplied documents, looks up "
        "real tickets, refuses when evidence is missing, and escalates safety cases. "
        "It covers Module A, Module B and Module D; Module C was intentionally left out. "
        "The next five minutes show the architecture, the evidence, and the test results."
    )

    # ------------------------------------------------------------------ 2
    slide = _slide(prs)
    _bg(slide)
    _header(slide, "The problem", "Four behaviours the support desk must get right", 2)
    _box(
        slide,
        "Grounded document answers",
        "Answer only from the three supplied PDFs. Show the exact filename and page. "
        "Refuse the default Wi-Fi password question when the evidence is absent.",
        0.62,
        1.65,
        6.0,
        1.8,
        accent=GREEN,
    )
    _box(
        slide,
        "Real ticket tools",
        "Two ticket tools read service_tickets.csv on every call. The agent must use "
        "data, not memory: 35 tickets, 5 Open, 3 In progress, 27 Closed.",
        6.72,
        1.65,
        6.0,
        1.8,
        accent=BLUE,
    )
    _box(
        slide,
        "Safety comes first",
        "Smoke, burning smell or liquid is never ordinary troubleshooting. "
        "Escalate to a P1 case immediately and tell the customer to unplug the unit.",
        0.62,
        3.7,
        6.0,
        1.8,
        accent=RED,
    )
    _box(
        slide,
        "Honest human handoff",
        "The assistant cannot approve refunds, change accounts or file complaints. "
        "It says so and shows the real support channels instead of pretending.",
        6.72,
        3.7,
        6.0,
        1.8,
        accent=AMBER,
    )
    _text(
        slide,
        "Non-negotiable: never fabricate a ticket, a page number, a policy or a test result.",
        0.62,
        6.0,
        12.1,
        0.45,
        size=15,
        color=TEAL_DARK,
        bold=True,
    )
    slide.notes_slide.notes_text_frame.text = (
        "These are the four behaviours the assignment cares about. First, document answers "
        "must be grounded and cited. Second, ticket questions must use real tools over the CSV. "
        "Third, safety language must short-circuit ordinary troubleshooting. Fourth, the "
        "assistant must admit what it cannot do and hand those actions to a human. "
        "Everything else in the design supports these four rules."
    )

    # ------------------------------------------------------------------ 3
    slide = _slide(prs)
    _bg(slide)
    _header(slide, "Architecture", "A deterministic router in front of two real capabilities", 3)
    _rect(slide, 5.15, 1.55, 3.05, 0.6, fill=NAVY, radius=True)
    _text(slide, "User question", 5.15, 1.68, 3.05, 0.35, size=16, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
    _rect(slide, 4.85, 2.35, 3.65, 0.62, fill=TEAL, radius=True)
    _text(slide, "Deterministic router", 4.85, 2.47, 3.65, 0.38, size=17, color=WHITE, bold=True, align=PP_ALIGN.CENTER)

    branches = [
        (0.55, "Safety", "smoke / burning /\nliquid → P1", RED),
        (3.68, "Human handoff", "refund / complaint /\naccount → person", AMBER),
        (6.81, "Ticket route", "agent + 3 @tools\nover the CSV", BLUE),
        (9.94, "Documents", "RAG over Chroma\n+ page citations", GREEN),
    ]
    for left, title, body, color in branches:
        _rect(slide, left, 3.42, 2.85, 0.95, fill=WHITE, line=color, line_width=1.6)
        _text(slide, title, left + 0.15, 3.53, 2.55, 0.32, size=15, color=NAVY, bold=True)
        _text(slide, body, left + 0.15, 3.88, 2.55, 0.42, size=11, color=SLATE)
        connector = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Inches(6.67),
            Inches(2.97),
            Inches(left + 1.42),
            Inches(3.42),
        )
        connector.line.color.rgb = color
        connector.line.width = Pt(1.5)

    _box(
        slide,
        "Policy text + excerpt",
        "FAQ-TS-212 p.6 and WAR-POL-211 p.6. No model call.",
        0.55,
        4.65,
        2.85,
        1.35,
        accent=RED,
        title_size=13,
        body_size=11,
    )
    _box(
        slide,
        "create_agent + @tool",
        "search_service_ticket\ncount_tickets_by_status\nsearch_knowledge_base",
        3.68,
        4.65,
        2.85,
        1.35,
        accent=BLUE,
        title_size=13,
        body_size=11,
    )
    _box(
        slide,
        "Chroma + strict answer",
        "3 PDFs → 18 pages → 35 chunks. Sources built from metadata.",
        6.81,
        4.65,
        2.85,
        1.35,
        accent=GREEN,
        title_size=13,
        body_size=11,
    )
    _box(
        slide,
        "Streamlit UI",
        "Answer + sources + tool trace + route + warnings.",
        9.94,
        4.65,
        2.85,
        1.35,
        accent=TEAL,
        title_size=13,
        body_size=11,
    )
    _text(
        slide,
        "Why document questions bypass the agent: citations are assembled from Chroma metadata and cannot be paraphrased away.",
        0.62,
        6.35,
        12.1,
        0.4,
        size=12,
        color=MUTED,
    )
    slide.notes_slide.notes_text_frame.text = (
        "The router is deliberately deterministic. Safety runs first, then human handoff, "
        "then ticket lookup, then statistics, then the knowledge base. Ticket questions go "
        "to create_agent, which chooses among three tools. Document questions bypass the "
        "agent and go straight to RAG, because that guarantees the Sources block is built "
        "from Chroma metadata rather than from model text."
    )

    # ------------------------------------------------------------------ 4
    slide = _slide(prs)
    _bg(slide)
    _header(slide, "Module A · Tool calling", "Three @tools, one real agent, visible evidence", 4)
    _box(
        slide,
        "search_service_ticket",
        "Exact ticket ID or serial number. Validates empty, too-long and not-found inputs. "
        "Returns the CSV row plus safety/refund/goodwill notices.",
        0.62,
        1.65,
        5.9,
        1.25,
        accent=BLUE,
        title_size=14,
        body_size=11,
    )
    _box(
        slide,
        "count_tickets_by_status",
        "Open, In progress, Closed or all. Reports each status and the combined active count. "
        "Verified 5 / 3 / 27.",
        0.62,
        3.05,
        5.9,
        1.2,
        accent=GREEN,
        title_size=14,
        body_size=11,
    )
    _box(
        slide,
        "search_knowledge_base",
        "Document questions through Chroma. Returns page citations, or refuses when the "
        "evidence is insufficient.",
        0.62,
        4.4,
        5.9,
        1.2,
        accent=TEAL,
        title_size=14,
        body_size=11,
    )
    _text(slide, "The agent is built with", 6.85, 1.6, 5.7, 0.35, size=15, color=NAVY, bold=True)
    _code(
        slide,
        "create_agent(\n"
        "    model=model,\n"
        "    tools=AGENT_TOOLS,\n"
        "    system_prompt=SYSTEM_PROMPT,\n"
        '    name="after_sales_support_agent",\n'
        ")",
        6.85,
        2.0,
        5.75,
        1.75,
    )
    _text(slide, "Every call is captured as evidence", 6.85, 4.0, 5.7, 0.35, size=15, color=NAVY, bold=True)
    _code(
        slide,
        "ToolExecution(\n"
        '    tool="count_tickets_by_status",\n'
        '    args={"status": "all"},\n'
        '    output="Total tickets: 35\\nOpen: 5\\n...",\n'
        ")",
        6.85,
        4.4,
        5.75,
        1.55,
    )
    _text(
        slide,
        "The real create_agent graph is tested with a scripted model that performs a real CSV tool call.",
        6.85,
        6.2,
        5.75,
        0.5,
        size=10,
        color=MUTED,
    )
    slide.notes_slide.notes_text_frame.text = (
        "Module A has three custom tools. search_service_ticket handles an exact ticket ID or "
        "serial number. count_tickets_by_status answers the statistics questions. "
        "search_knowledge_base is available to the agent for mixed questions. The agent is "
        "created with LangChain create_agent. We capture tool name, arguments and raw output "
        "by pairing tool calls with tool messages, and the UI displays that trace. The test "
        "suite runs the real agent graph with a scripted model and a real CSV tool call."
    )

    # ------------------------------------------------------------------ 5
    slide = _slide(prs)
    _bg(slide)
    _header(slide, "Module B · RAG", "From PDF pages to cited answers — and a refusal path", 5)
    steps = [
        ("1", "Load", "3 PDFs\nwith pypdf"),
        ("2", "Extract", "one Document\nper page"),
        ("3", "Chunk", "900 chars\n150 overlap"),
        ("4", "Embed", "Chroma + cosine\nMiniLM or OpenAI"),
        ("5", "Answer", "retrieve top-k\nthen cite"),
    ]
    for index, (number, title, body) in enumerate(steps):
        left = 0.62 + index * 2.5
        color = [BLUE, TEAL, GREEN, AMBER, RED][index]
        _rect(slide, left, 1.75, 2.25, 1.35, fill=WHITE, line=color, line_width=1.4)
        _text(slide, number, left + 0.15, 1.86, 0.35, 0.3, size=16, color=color, bold=True)
        _text(slide, title, left + 0.5, 1.86, 1.6, 0.3, size=15, color=NAVY, bold=True)
        _text(slide, body, left + 0.15, 2.25, 1.95, 0.7, size=11, color=SLATE)
        if index < 4:
            connector = slide.shapes.add_connector(
                MSO_CONNECTOR.STRAIGHT,
                Inches(left + 2.25),
                Inches(2.42),
                Inches(left + 2.5),
                Inches(2.42),
            )
            connector.line.color.rgb = RGBColor(203, 213, 225)
            connector.line.width = Pt(1.5)

    metrics = [("3", "PDFs"), ("18", "pages"), ("35", "chunks"), ("0.30 / 0.22", "threshold")]
    for index, (value, label) in enumerate(metrics):
        left = 0.62 + index * 3.12
        _rect(slide, left, 3.55, 2.75, 1.0, fill=LIGHT, line=None)
        _text(slide, value, left + 0.15, 3.68, 2.45, 0.42, size=22, color=TEAL_DARK, bold=True)
        _text(slide, label, left + 0.15, 4.13, 2.45, 0.25, size=10, color=MUTED)

    _box(
        slide,
        "Citations come from metadata",
        "The model returns used_sources indices. The app converts them to the original "
        "chunks and writes the Sources block itself: filename + page.",
        0.62,
        4.95,
        5.9,
        1.25,
        accent=GREEN,
        title_size=14,
        body_size=11,
    )
    _box(
        slide,
        "Refusal is a feature",
        "Low relevance, missing attribute, insufficient evidence or no valid citation → "
        "refuse. Example: default Wi-Fi password.",
        6.72,
        4.95,
        5.9,
        1.25,
        accent=RED,
        title_size=14,
        body_size=11,
    )
    _text(
        slide,
        "Document code, source filename, page and chunk index are preserved through the splitter.",
        0.62,
        6.4,
        12.0,
        0.35,
        size=11,
        color=MUTED,
    )
    slide.notes_slide.notes_text_frame.text = (
        "Module B starts with the three supplied PDFs: eighteen pages, split into thirty-five "
        "chunks of nine hundred characters with one hundred fifty overlap. Every chunk keeps "
        "source, page, document code and chunk index. Chroma stores the vectors with cosine "
        "space. Retrieval returns top-k chunks; the model must answer only from them and must "
        "list the evidence numbers it used. The application builds the Sources block from the "
        "stored metadata, so a model cannot invent a filename or page. If evidence is weak or "
        "an attribute is missing, the answer is refused."
    )

    # ------------------------------------------------------------------ 6
    slide = _slide(prs)
    _bg(slide)
    _header(slide, "Safety & routing", "Priority is fixed before any model is involved", 6)
    priorities = [
        ("1", "Safety escalation", "Smoke, burning smell, liquid, sparks, fire. Stop troubleshooting, unplug, P1.", RED),
        ("2", "Human handoff", "Refund approval, complaint, account/payment change, cancel ticket.", AMBER),
        ("3", "Ticket lookup", "Explicit ticket ID or serial number → search_service_ticket.", BLUE),
        ("4", "Ticket statistics", "Count/status questions → count_tickets_by_status.", TEAL),
        ("5", "Knowledge base", "Everything else → Chroma retrieval + grounded answer.", GREEN),
    ]
    for index, (number, title, body, color) in enumerate(priorities):
        top = 1.62 + index * 0.93
        _rect(slide, 0.62, top, 0.55, 0.55, fill=color, radius=True)
        _text(slide, number, 0.62, top + 0.1, 0.55, 0.32, size=16, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
        _text(slide, title, 1.35, top + 0.02, 3.6, 0.3, size=16, color=NAVY, bold=True)
        _text(slide, body, 4.85, top + 0.02, 7.85, 0.55, size=12, color=SLATE)

    _box(
        slide,
        "Safety beats everything",
        "Ticket T-2025-1026 + burning smell + refund → safety escalation.",
        0.62,
        5.95,
        6.0,
        0.95,
        accent=RED,
        title_size=12,
        body_size=10,
    )
    _box(
        slide,
        "Evidence-backed policy",
        "Safety cites FAQ-TS-212 p.6; handoff cites WAR-POL-211 p.6.",
        6.72,
        5.95,
        6.0,
        0.95,
        accent=AMBER,
        title_size=12,
        body_size=10,
    )
    slide.notes_slide.notes_text_frame.text = (
        "The router is a safety guard. Safety always wins, even when the same message mentions "
        "a ticket or a refund. Human-only actions come next. Then ticket lookup, ticket "
        "statistics, and finally the knowledge base. Safety and handoff messages are fixed "
        "policy text, not model output, and they quote real pages. This is why the burning-smell "
        "ticket cannot accidentally become ordinary Wi-Fi troubleshooting."
    )

    # ------------------------------------------------------------------ 7
    slide = _slide(prs)
    _bg(slide)
    _header(slide, "Module D · Interface", "The UI shows the answer, the evidence and the mode", 7)
    _picture_fit(slide, SHOTS / "02_warranty_sources.png", 0.5, 1.55, 8.35, 5.15)
    _text(slide, "What the user sees", 9.15, 1.6, 3.6, 0.35, size=17, color=NAVY, bold=True)
    _bullets(
        slide,
        [
            "Route and execution mode",
            "Filename + page for every source",
            "Relevance score and real excerpt",
            "Tool trace under ticket answers",
            "Red refusal / safety warnings",
        ],
        9.15,
        2.05,
        3.55,
        2.7,
        size=12,
        spacing=9,
    )
    _box(
        slide,
        "Honest offline mode",
        "No API key in this environment → answers are labelled extractive; no LLM claim is made.",
        9.15,
        5.0,
        3.55,
        1.45,
        accent=AMBER,
        title_size=12,
        body_size=10,
    )
    slide.notes_slide.notes_text_frame.text = (
        "This is a real screenshot, not a mock-up. The user asked for the warranty period. "
        "The answer shows twenty-four months and the Sources block lists the warranty PDF page "
        "one, then page four as corroboration. Under the answer the UI shows the route and mode, "
        "then an expandable source panel with the exact excerpt. The sidebar shows the embedding "
        "provider and index size. In this environment there is no working API key, so the mode "
        "is clearly labelled extractive instead of pretending an LLM answered."
    )

    # ------------------------------------------------------------------ 8
    slide = _slide(prs)
    _bg(slide)
    _header(slide, "Evidence", "Tool trace and ticket policy flags are visible to the user", 8)
    _picture_fit(slide, SHOTS / "03b_tool_output.png", 0.45, 1.55, 6.15, 4.55)
    _text(slide, "Real tool call over the CSV", 0.55, 6.15, 6.0, 0.3, size=12, color=TEAL_DARK, bold=True)
    _picture_fit(slide, SHOTS / "05b_ticket_safety_flag.png", 6.75, 1.55, 6.15, 4.55)
    _text(slide, "Safety flag derived from a real row", 6.85, 6.15, 6.0, 0.3, size=12, color=RED, bold=True)
    _text(
        slide,
        "The trace shows the tool name, JSON arguments and raw output. The ticket flag comes from the CSV plus FAQ-TS-212 p.6.",
        0.55,
        6.55,
        12.1,
        0.35,
        size=11,
        color=MUTED,
    )
    slide.notes_slide.notes_text_frame.text = (
        "Two pieces of evidence. On the left, the statistics question executed "
        "count_tickets_by_status with status all. The trace shows the exact JSON arguments and "
        "the raw output: thirty-five total, five open, three in progress, twenty-seven closed. "
        "On the right, ticket T-2025-1026 is looked up in the Tickets tab. The row contains a "
        "burning smell and is open, so the application derives a SAFETY ESCALATION flag and a "
        "red warning. Both panels are generated from real execution, not written by hand."
    )

    # ------------------------------------------------------------------ 9
    slide = _slide(prs)
    _bg(slide)
    _header(slide, "Results", "Verified facts, automated tests and honest limitations", 9)
    stats = [
        ("66", "tests passed"),
        ("35", "ticket rows"),
        ("5 / 3 / 27", "Open / In progress / Closed"),
        ("18 / 35", "pages / Chroma chunks"),
    ]
    for index, (value, label) in enumerate(stats):
        left = 0.62 + index * 3.12
        _rect(slide, left, 1.7, 2.8, 1.15, fill=LIGHT, line=None)
        _text(slide, value, left + 0.15, 1.82, 2.5, 0.5, size=26, color=TEAL_DARK, bold=True)
        _text(slide, label, left + 0.15, 2.36, 2.5, 0.3, size=10, color=MUTED)

    _text(slide, "What the tests cover", 0.62, 3.15, 6.0, 0.35, size=15, color=NAVY, bold=True)
    _bullets(
        slide,
        [
            "CSV facts: 35 rows, 5/3/27, 8 missing codes",
            "Ticket tools: lookup, counts, validation, flags",
            "Agent: create_agent, real graph, tool trace",
            "RAG: load, chunk, Chroma, citations, refusal",
            "Router: safety > human > ticket > documents",
            "Streamlit AppTest: chat, metrics, lookup, citations",
        ],
        0.62,
        3.55,
        6.0,
        2.7,
        size=11,
        spacing=4,
    )
    _box(
        slide,
        "Limitation that is documented, not hidden",
        "The available OpenAI key was expired (HTTP 401). Live LLM answers could not be "
        "demonstrated. Offline answers are labelled extractive; the real agent graph and "
        "tools are still tested with a scripted model.",
        6.9,
        3.2,
        5.75,
        2.0,
        accent=RED,
        title_size=13,
        body_size=11,
    )
    _text(
        slide,
        "No test result, ticket or API response in this deck is invented.",
        6.9,
        5.55,
        5.75,
        0.4,
        size=12,
        color=TEAL_DARK,
        bold=True,
    )
    slide.notes_slide.notes_text_frame.text = (
        "The verified results are: sixty-five tests pass, thirty-five ticket rows, five open, "
        "three in progress, twenty-seven closed, eighteen PDF pages and thirty-five Chroma "
        "chunks. The tests cover the CSV facts, the tools, the real create_agent graph with a "
        "scripted model, RAG retrieval and citations, the router, and the Streamlit UI. One "
        "limitation is important: the available OpenAI key was expired, so live LLM answers "
        "could not be shown. The app labels its offline extractive mode clearly, and the README "
        "and final report say the same thing. Nothing is presented as a success that did not happen."
    )

    # ------------------------------------------------------------------ 10
    slide = _slide(prs)
    _bg(slide, NAVY)
    _rect(slide, 0, 0, 0.22, 7.5, fill=TEAL, radius=False)
    _text(slide, "CONCLUSION", 0.9, 1.0, 8.0, 0.35, size=12, color=RGBColor(148, 163, 184), bold=True)
    _text(slide, "A support desk that\nshows its evidence", 0.88, 1.45, 10.5, 1.6, size=44, color=WHITE, bold=True, line_spacing=0.95)
    takeaways = [
        ("Tool calling", "Real CSV tools; tool name, arguments and output are visible."),
        ("RAG", "3 PDFs, 18 pages, 35 chunks; citations from metadata; refusal when evidence is missing."),
        ("Safety & honesty", "Safety escalates first; human actions hand off; limitations are stated plainly."),
    ]
    for index, (title, body) in enumerate(takeaways):
        top = 3.4 + index * 0.95
        _rect(slide, 0.9, top, 0.45, 0.45, fill=TEAL, radius=True)
        _text(slide, str(index + 1), 0.9, top + 0.08, 0.45, 0.28, size=13, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
        _text(slide, title, 1.55, top, 2.4, 0.32, size=16, color=WHITE, bold=True)
        _text(slide, body, 3.95, top, 8.5, 0.45, size=12, color=RGBColor(203, 213, 225))
    _text(
        slide,
        "Demo: warranty citation → ticket statistics → burning-smell escalation → default password refusal",
        0.9,
        6.55,
        11.8,
        0.4,
        size=12,
        color=RGBColor(148, 163, 184),
    )
    slide.notes_slide.notes_text_frame.text = (
        "To conclude: the project delivers real tool calling, grounded RAG with page citations, "
        "and safety-first routing. The interface shows the answer, the sources and the execution "
        "trace. The demo path is: ask the warranty question and show the citation, ask the ticket "
        "statistics and show the tool trace, report a burning smell to show the P1 escalation, and "
        "finally ask for the default Wi-Fi password to show a correct refusal. Thank you."
    )

    prs.save(OUTPUT)
    return OUTPUT


if __name__ == "__main__":
    try:
        path = build()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
    print(f"Presentation written to {path}")
    print(f"Slides: {len(Presentation(str(path)).slides)}")
