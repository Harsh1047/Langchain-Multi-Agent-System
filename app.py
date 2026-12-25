import builtins
import html
import importlib
import os
import json
import re
import threading
from pathlib import Path

import streamlit as st



def find_pipeline():
    """Import whichever project file defines run_research_pipeline()."""
    root = Path(__file__).resolve().parent
    skip = {"venv", "env", "site-packages", "node_modules", "__pycache__"}
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs
                   if d not in skip and not d.startswith(".") and not Path(folder, d, "pyvenv.cfg").exists()]
        for name in files:
            path = Path(folder, name)
            if path.suffix == ".py" and re.search(r"^def run_research_pipeline\b",
                                                  path.read_text(encoding="utf-8", errors="ignore"), re.M):
                return importlib.import_module(".".join(path.relative_to(root).with_suffix("").parts))
    raise ModuleNotFoundError(f"No .py file under {root} defines run_research_pipeline()")


research = find_pipeline()

st.set_page_config(page_title="Research Assistant", page_icon="⬢", layout="wide",
                   initial_sidebar_state="expanded")

HISTORY_FILE = Path(__file__).with_name("history.json")
SUGGESTIONS = ["Solid-state batteries", "AI agents in healthcare", "India's semiconductor push"]
STEPS = ["Search", "Read", "Write", "Critique"]

# Palette: Jet Black, Ghost White, Periwinkle, Twilight Indigo
THEMES = {
    "dark": {"bg": "#30343F", "side": "#242630", "card": "#383D49", "text": "#FAFAFF",
             "muted": "#C3C3D6", "line": "#4C5162", "accent": "#E4D9FF",
             "btn": "#E4D9FF", "btn_text": "#273469"},
    "light": {"bg": "#FAFAFF", "side": "#E4D9FF", "card": "#FFFFFF", "text": "#30343F",
              "muted": "#5B6075", "line": "#D5CCF0", "accent": "#273469",
              "btn": "#273469", "btn_text": "#FAFAFF"},
}


# ---------- state ----------
def load_history() -> list:
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def save_history() -> None:
    HISTORY_FILE.write_text(json.dumps(st.session_state.history, indent=2), encoding="utf-8")


ss = st.session_state
ss.setdefault("theme", "dark")
ss.setdefault("history", load_history())
ss.setdefault("active", None)    # index into history
ss.setdefault("pending", None)   # topic waiting to run
ss.setdefault("error", None)


def start(topic: str) -> None:
    topic = topic.strip()
    if topic:
        ss.pending, ss.active, ss.error = topic, None, None


def submit() -> None:
    start(ss.topic_input)


def new_research() -> None:
    ss.active, ss.pending, ss.error, ss.topic_input = None, None, None, ""


def open_report(index: int) -> None:
    ss.active, ss.pending, ss.error = index, None, None


def toggle_theme() -> None:
    ss.theme = "light" if ss.theme == "dark" else "dark"


def as_text(value) -> str:
    """Accept plain strings, LangChain messages, or lists of content blocks."""
    value = getattr(value, "content", value)
    if isinstance(value, list):
        return "\n".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in value)
    return str(value)


# ---------- progress ----------
@st.cache_resource
def progress_hook():
    """A print() that also reports the pipeline's "step N - ..." messages to the UI."""
    local = threading.local()    # keeps each browser session's progress separate

    def tracking_print(*args, **kwargs):
        builtins.print(*args, **kwargs)
        match = re.match(r"step (\d)", str(args[0])) if args else None
        callback = getattr(local, "callback", None)
        if match and callback:
            callback(int(match[1]) - 1)

    return local, tracking_print


progress, research.print = progress_hook()


# ---------- styling ----------
def inject_css() -> None:
    variables = "".join(f"--{k.replace('_', '-')}:{v};" for k, v in THEMES[ss.theme].items())
    st.markdown(f"<style>:root{{{variables}}}</style>", unsafe_allow_html=True)
    st.markdown("""
<style>
.stApp, [data-testid="stHeader"] { background: var(--bg); color: var(--text); }
[data-testid="stDecoration"], footer { display: none; }
.stApp p, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
.stApp td, .stApp th { color: var(--text); }
.block-container { max-width: 940px; padding-top: 3rem; }

/* sidebar */
[data-testid="stSidebar"] { background: var(--side); color: var(--text); }
[data-testid="stSidebar"] [data-testid="stElementContainer"],
[data-testid="stSidebar"] [data-testid="stElementContainer"] > div,
[data-testid="stSidebar"] .stButton { width: 100% !important; }
[data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"] { min-height: calc(100vh - 7rem); }
[data-testid="stSidebarUserContent"] .st-key-theme_btn { margin-top: auto; }
[data-testid="stSidebar"] button { justify-content: flex-start; background: transparent;
  border: 0; border-radius: 10px; width: 100%; }
[data-testid="stSidebar"] button > div { justify-content: flex-start; }
[data-testid="stSidebar"] button p { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
[data-testid="stSidebar"] button:hover, [data-testid="stSidebar"] button[kind="primary"] {
  background: color-mix(in srgb, var(--accent) 16%, transparent); }
[data-testid="stSidebarCollapseButton"] span, [data-testid="stExpandSidebarButton"] span {
  color: var(--text) !important; }
.brand { font-size: 1.25rem; font-weight: 700; margin-bottom: .8rem; }
.brand span, .hero span { color: var(--accent); }
.label { font-size: .85rem; color: var(--muted); margin: 1.2rem 0 .2rem .7rem; }

/* home */
.hero { text-align: center; font-size: 2.5rem; font-weight: 700; letter-spacing: -.02em;
  margin: 18vh 0 1.4rem; color: var(--text); }
[data-testid="stForm"] { background: var(--card); border: 1px solid var(--accent);
  border-radius: 16px; padding: 14px 16px;
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent) 18%, transparent); }
[data-testid="stForm"] [data-baseweb="textarea"], [data-testid="stForm"] [data-baseweb="base-input"],
[data-testid="stForm"] [data-testid="stTextAreaRootElement"] {
  background: transparent !important; border: 0 !important; box-shadow: none !important; }
[data-testid="stForm"] textarea { background: transparent !important; color: var(--text) !important;
  caret-color: var(--text); font-size: 1.1rem; resize: none; }
[data-testid="stForm"] textarea::placeholder { color: var(--muted); opacity: .75; }
[data-testid="InputInstructions"] { display: none; }
.flow { color: var(--muted); font-size: .92rem; }
[data-testid="stFormSubmitButton"] button { background: var(--btn); border: 0;
  border-radius: 12px; width: 42px; height: 42px; }
[data-testid="stForm"] [data-testid="stColumn"]:last-child [data-testid="stElementContainer"] { margin-left: auto; width: auto !important; }
[data-testid="stFormSubmitButton"] button p { color: var(--btn-text); font-size: 1.3rem; font-weight: 700; }
[data-testid="stFormSubmitButton"] button:hover { filter: brightness(1.08); }
.st-key-chips { justify-content: center; }
.st-key-chips button { background: var(--card); border: 1px solid var(--line);
  border-radius: 999px; padding: .35rem 1rem; }
.st-key-chips button:hover { border-color: var(--accent); }

/* progress */
.step { display: flex; align-items: center; gap: .8rem; padding: .85rem 1rem; margin: .5rem 0;
  background: var(--card); border: 1px solid var(--line); border-radius: 12px; }
.dot { width: 26px; height: 26px; border-radius: 50%; display: grid; place-items: center;
  font-size: .8rem; border: 2px solid var(--line); }
.step.done .dot { background: var(--btn); border-color: var(--btn); color: var(--btn-text); }
.step.active { border-color: var(--accent); }
.step.active .dot { border-color: var(--accent); border-top-color: transparent;
  animation: spin .9s linear infinite; }
.step.todo { opacity: .55; }
@keyframes spin { to { transform: rotate(360deg); } }

/* results */
.title { font-size: 1.9rem; font-weight: 700; margin-bottom: .8rem; }
[data-testid="stTabs"] button p { font-weight: 600; }
[data-baseweb="tab-highlight"], .react-aria-SelectionIndicator { background: var(--accent) !important; }
[data-testid="stDownloadButton"] button { background: var(--card);
  border: 1px solid var(--line); border-radius: 10px; }
.stApp pre, .stApp code { background: var(--card) !important; color: var(--text) !important; }
</style>""", unsafe_allow_html=True)


# ---------- views ----------
def sidebar() -> None:
    with st.sidebar:
        st.markdown('<div class="brand"><span>⬢</span> Research Assistant</div>',
                    unsafe_allow_html=True)
        st.button("＋ New research", key="new", on_click=new_research)
        if ss.history:
            st.markdown('<div class="label">Recents</div>', unsafe_allow_html=True)
            for i in reversed(range(len(ss.history))):
                st.button(ss.history[i]["topic"], key=f"recent_{i}", on_click=open_report,
                          args=(i,), type="primary" if ss.active == i else "secondary")
        st.button("◐ Toggle theme", key="theme_btn", on_click=toggle_theme)


def home() -> None:
    st.markdown('<div class="hero"><span>⬢</span> What should we research?</div>',
                unsafe_allow_html=True)
    if ss.error:
        st.error(ss.error)
    with st.form("search", border=True):
        st.text_area("Topic", key="topic_input", placeholder="Enter a research topic...",
                     label_visibility="collapsed", height=80)
        left, right = st.columns([9, 1], vertical_alignment="center")
        left.markdown('<div class="flow">' + " → ".join(STEPS) + "</div>", unsafe_allow_html=True)
        right.form_submit_button("↑", on_click=submit, help="Start research (Ctrl+Enter)")
    with st.container(key="chips", horizontal=True, horizontal_alignment="center"):
        for i, suggestion in enumerate(SUGGESTIONS):
            st.button(suggestion, key=f"chip_{i}", on_click=start, args=(suggestion,))


def running(topic: str) -> None:
    st.markdown(f'<div class="title">{html.escape(topic)}</div>', unsafe_allow_html=True)
    # hide leftovers from the home screen while the pipeline blocks the script
    st.markdown("<style>.st-key-chips, [data-testid='stMain'] [data-stale='true'] "
                "{ display: none !important; }</style>", unsafe_allow_html=True)
    box = st.empty()

    def show(current: int) -> None:
        rows = []
        for i, name in enumerate(STEPS):
            status = "done" if i < current else "active" if i == current else "todo"
            mark = "✓" if status == "done" else "" if status == "active" else str(i + 1)
            rows.append(f'<div class="step {status}"><div class="dot">{mark}</div>{name}</div>')
        box.markdown("".join(rows), unsafe_allow_html=True)

    show(0)
    try:
        progress.callback = show
        result = research.run_research_pipeline(topic)
    except Exception as exc:
        ss.pending, ss.error = None, f"Research failed: {exc}"
        ss.topic_input = topic
        st.rerun()

    ss.history.append({"topic": topic, **{k: as_text(v) for k, v in result.items()}})
    ss.active, ss.pending = len(ss.history) - 1, None
    save_history()
    st.rerun()


def results(item: dict) -> None:
    st.markdown(f'<div class="title">{html.escape(item["topic"])}</div>', unsafe_allow_html=True)
    report, critique, search, scraped = st.tabs(["Report", "Critique", "Search results", "Scraped content"])
    with report:
        st.markdown(item["report"])
        filename = re.sub(r"[^\w-]+", "_", item["topic"]).strip("_") or "report"
        st.download_button("Download report", item["report"], f"{filename}.md", "text/markdown")
    with critique:
        st.markdown(item["feedback"])
    with search:
        st.markdown(item["search_results"])
    with scraped:
        st.markdown(item["scraped_content"])


inject_css()
sidebar()
slot = st.empty()
with slot.container():
    if ss.pending:
        running(ss.pending)
    elif ss.active is not None:
        results(ss.history[ss.active])
    else:
        home()
