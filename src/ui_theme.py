"""Pixel service-bench theme for the Streamlit UI.

The visual language is deliberately low-tech: an industrial after-sales
diagnostic console built from hard 1-pixel borders, offset shadows, phosphor
colours and a pixel-art gateway.  All styling lives here so ``app.py`` stays
focused on behaviour and real data.

Nothing in this module invents application data: helpers only turn values that
already came from the CSV, the Chroma index or the chat service into HTML.
"""

from __future__ import annotations

import html

# ---------------------------------------------------------------------------
# Theme stylesheet
# ---------------------------------------------------------------------------
PIXEL_CSS = r"""
@import url('https://fonts.googleapis.com/css2?family=Silkscreen:wght@400;700&family=IBM+Plex+Mono:ital,wght@0,400;0,500;0,600;1,400&display=swap');

:root {
  --px-bg: #070b0a;
  --px-bg-2: #050807;
  --px-panel: #0d1714;
  --px-panel-2: #101d18;
  --px-line: #22362e;
  --px-line-bright: #3d5b4e;
  --px-lime: #b6ff3b;
  --px-lime-dim: #7da82c;
  --px-cyan: #4ee8d0;
  --px-amber: #ffb02e;
  --px-red: #ff5d5d;
  --px-cream: #f2eeda;
  --px-muted: #8ba599;
  --px-ink: #050807;
  --px-head: "IBM Plex Mono", "Cascadia Mono", Consolas, monospace;
  --px-display: "Silkscreen", "IBM Plex Mono", monospace;
  --px-body: "IBM Plex Mono", "Cascadia Mono", Consolas, monospace;
}

/* ---------- app shell ---------- */
[data-testid="stAppViewContainer"] {
  background:
    radial-gradient(1100px 520px at 12% -8%, rgba(78, 232, 208, .06), transparent 62%),
    radial-gradient(900px 480px at 102% 0%, rgba(182, 255, 59, .055), transparent 58%),
    var(--px-bg);
  color: var(--px-cream);
  font-family: var(--px-body);
}

[data-testid="stAppViewContainer"]::before {
  content: "";
  position: fixed;
  inset: 0;
  background-image:
    linear-gradient(rgba(182, 255, 59, .028) 1px, transparent 1px),
    linear-gradient(90deg, rgba(182, 255, 59, .028) 1px, transparent 1px);
  background-size: 32px 32px;
  pointer-events: none;
  z-index: 0;
}

[data-testid="stHeader"] {
  background: transparent;
}

#MainMenu, footer, [data-testid="stDecoration"], [data-testid="stStatusWidget"] {
  visibility: hidden;
}

[data-testid="stMainBlockContainer"] {
  position: relative;
  z-index: 1;
  max-width: 1180px;
  padding-top: 1.3rem;
  padding-bottom: 6rem;
}

[data-testid="stSidebar"] {
  background: #08100d;
  border-right: 2px solid var(--px-line);
}

[data-testid="stSidebar"] > div:first-child {
  padding-top: 1.2rem;
}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
  font-size: .76rem;
}

/* ---------- typography ---------- */
h1, h2, h3, h4 {
  font-family: var(--px-head) !important;
  text-transform: uppercase;
  letter-spacing: .015em;
  color: var(--px-cream) !important;
}

h1 {
  font-size: clamp(1.55rem, 3.5vw, 2.55rem) !important;
  line-height: 1.08 !important;
  margin: .2rem 0 .55rem !important;
  font-weight: 600 !important;
}

h3 {
  font-size: .98rem !important;
  margin: 1.1rem 0 .5rem !important;
  color: var(--px-lime) !important;
}

h4 {
  font-size: .78rem !important;
  color: var(--px-cyan) !important;
}

[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li {
  line-height: 1.55;
}

[data-testid="stMarkdownContainer"] strong {
  color: #ffffff;
}

a {
  color: var(--px-cyan) !important;
  text-decoration-color: rgba(78, 232, 208, .45) !important;
}

hr {
  border-color: var(--px-line) !important;
}

code {
  font-family: var(--px-body) !important;
  background: #08110e !important;
  color: var(--px-lime) !important;
  border: 1px solid var(--px-line) !important;
  border-radius: 0 !important;
  padding: .08em .32em !important;
}

pre {
  background: #040907 !important;
  border: 1px solid var(--px-line) !important;
  border-radius: 0 !important;
  box-shadow: 3px 3px 0 #000 !important;
}

/* ---------- hero ---------- */
.st-key-px-hero {
  position: relative;
  margin-top: .45rem;
  padding: 1.15rem 1.35rem 1.05rem;
  background: linear-gradient(180deg, rgba(19, 34, 29, .97), rgba(9, 17, 14, .97));
  border: 2px solid var(--px-line-bright);
  box-shadow: 8px 8px 0 #020403;
  overflow: hidden;
}

.st-key-px-hero::before {
  content: "";
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 4px;
  background: repeating-linear-gradient(90deg, var(--px-lime) 0 10px, transparent 10px 17px);
}

.st-key-px-hero::after {
  content: "";
  position: absolute;
  inset: 0;
  background: repeating-linear-gradient(0deg, rgba(0, 0, 0, .16) 0 1px, transparent 1px 3px);
  opacity: .28;
  pointer-events: none;
}

.px-kicker {
  display: flex;
  align-items: center;
  gap: .55rem;
  font-family: var(--px-display);
  font-size: .58rem;
  letter-spacing: .12em;
  text-transform: uppercase;
  color: var(--px-lime);
  margin-bottom: .35rem;
}

.px-kicker::before {
  content: "";
  width: 9px;
  height: 9px;
  background: var(--px-lime);
  box-shadow: 0 0 0 2px #000;
}

.px-lede {
  max-width: 66ch;
  margin: 0;
  color: var(--px-muted);
  font-size: .86rem;
  line-height: 1.6;
}

.px-chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: .38rem;
  margin-top: .85rem;
}

.px-chip {
  display: inline-flex;
  align-items: center;
  gap: .35rem;
  border: 1px solid var(--px-line-bright);
  background: rgba(5, 10, 8, .75);
  padding: .22rem .5rem;
  font-size: .59rem;
  letter-spacing: .09em;
  text-transform: uppercase;
  color: var(--px-muted);
  white-space: nowrap;
}

.px-chip b {
  color: var(--px-cream);
  font-weight: 600;
}

.px-chip--lime { border-color: rgba(182, 255, 59, .5); color: var(--px-lime); }
.px-chip--cyan { border-color: rgba(78, 232, 208, .5); color: var(--px-cyan); }
.px-chip--amber { border-color: rgba(255, 176, 46, .55); color: var(--px-amber); }
.px-chip--red { border-color: rgba(255, 93, 93, .55); color: var(--px-red); }

/* ---------- ticker ---------- */
.px-ticker {
  display: flex;
  overflow: hidden;
  margin: .95rem 0 1.05rem;
  border-top: 1px solid var(--px-line);
  border-bottom: 1px solid var(--px-line);
  background: #050b09;
  font-size: .6rem;
  letter-spacing: .08em;
  text-transform: uppercase;
  color: var(--px-muted);
}

.px-ticker__item {
  padding: .42rem .75rem;
  border-right: 1px solid var(--px-line);
  white-space: nowrap;
}

.px-ticker__item:last-child {
  border-right: none;
}

.px-ticker__item b {
  color: var(--px-lime);
  font-weight: 600;
}

/* ---------- pixel art ---------- */
.px-art {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: .35rem;
  padding: .2rem 0;
}

.px-art svg {
  width: 100%;
  max-width: 205px;
  height: auto;
  image-rendering: pixelated;
  filter: drop-shadow(4px 4px 0 #000);
}

.px-art__caption {
  font-family: var(--px-display);
  font-size: .5rem;
  letter-spacing: .1em;
  color: var(--px-muted);
  text-transform: uppercase;
}

.px-blink { animation: px-blink 1.15s steps(1, end) infinite; }
@keyframes px-blink { 0%, 48% { opacity: 1; } 49%, 100% { opacity: .12; } }
@media (prefers-reduced-motion: reduce) { .px-blink { animation: none; } }

/* ---------- sections ---------- */
.px-section {
  display: flex;
  align-items: baseline;
  gap: .6rem;
  margin: .15rem 0 .85rem;
  padding-bottom: .4rem;
  border-bottom: 1px solid var(--px-line);
}

.px-section__num {
  font-family: var(--px-display);
  font-size: .6rem;
  color: var(--px-lime);
}

.px-section__title {
  font-family: var(--px-head);
  font-size: .95rem;
  font-weight: 600;
  letter-spacing: .06em;
  text-transform: uppercase;
  color: var(--px-cream);
}

.px-section__note {
  margin-left: auto;
  font-size: .58rem;
  letter-spacing: .08em;
  text-transform: uppercase;
  color: var(--px-muted);
}

/* ---------- tabs ---------- */
[data-testid="stTabs"] { margin-top: .1rem; }

[data-testid="stTabs"] [role="tablist"] {
  gap: .35rem;
  border-bottom: 2px solid var(--px-line);
  padding-bottom: 0;
  background: transparent;
}

[data-testid="stTabs"] [data-testid="stTab"] {
  display: flex;
  align-items: center;
  height: auto;
  padding: .54rem .72rem;
  background: #0a1310;
  border: 1px solid var(--px-line);
  border-bottom: 2px solid transparent;
  border-radius: 0;
  color: var(--px-muted) !important;
  font-family: var(--px-body);
  font-size: .66rem;
  font-weight: 600;
  letter-spacing: .075em;
  text-transform: uppercase;
  cursor: pointer;
}

[data-testid="stTabs"] [data-testid="stTab"] p {
  font-size: inherit !important;
  color: inherit !important;
}

[data-testid="stTabs"] [data-testid="stTab"]:hover {
  color: var(--px-lime) !important;
  border-color: var(--px-line-bright);
}

[data-testid="stTabs"] [data-testid="stTab"][aria-selected="true"] {
  color: var(--px-ink) !important;
  background: var(--px-lime);
  border-color: var(--px-lime);
  box-shadow: 3px 3px 0 #000;
}

[data-testid="stTabs"] .react-aria-SelectionIndicator,
[data-testid="stTabs"] [data-baseweb="tab-highlight"],
[data-testid="stTabs"] [data-baseweb="tab-border"] {
  display: none !important;
}

[data-testid="stTabs"] [role="tabpanel"] {
  padding-top: 1rem;
}

/* ---------- buttons, forms, inputs ---------- */
.stButton button,
.stFormSubmitButton button,
[data-testid="stBaseButton-secondary"],
[data-testid="stBaseButton-primary"] {
  border-radius: 0 !important;
  font-family: var(--px-body) !important;
  font-weight: 600 !important;
  letter-spacing: .02em !important;
  transition: none !important;
}

.stButton button,
.stFormSubmitButton button,
[data-testid="stBaseButton-secondary"] {
  background: #0b1512 !important;
  color: var(--px-cream) !important;
  border: 1px solid var(--px-line-bright) !important;
  box-shadow: 3px 3px 0 #050a08 !important;
  padding: .48rem .78rem !important;
}

.stButton button:hover,
.stFormSubmitButton button:hover,
[data-testid="stBaseButton-secondary"]:hover {
  border-color: var(--px-lime) !important;
  color: var(--px-lime) !important;
  transform: translate(-1px, -1px);
  box-shadow: 4px 4px 0 #050a08 !important;
}

.stButton button:active,
.stFormSubmitButton button:active,
[data-testid="stBaseButton-secondary"]:active {
  transform: translate(2px, 2px);
  box-shadow: 1px 1px 0 #050a08 !important;
}

.stButton button[kind="primary"],
.stFormSubmitButton button[kind="primary"],
[data-testid="stBaseButton-primary"] {
  background: var(--px-lime) !important;
  color: var(--px-ink) !important;
  border: 1px solid var(--px-lime) !important;
  box-shadow: 3px 3px 0 #000 !important;
}

.stButton button[kind="primary"]:hover,
.stFormSubmitButton button[kind="primary"]:hover,
[data-testid="stBaseButton-primary"]:hover {
  color: var(--px-ink) !important;
  background: #c9ff6a !important;
  transform: translate(-1px, -1px);
  box-shadow: 4px 4px 0 #000 !important;
}

.stButton button p,
.stFormSubmitButton button p {
  font-size: .72rem !important;
  line-height: 1.35 !important;
}

[data-testid="stForm"] {
  border: 1px dashed var(--px-line-bright);
  background: #08110e;
  padding: 1rem;
  box-shadow: 4px 4px 0 #000;
}

.stTextInput input,
.stNumberInput input {
  background: #08110e !important;
  color: var(--px-cream) !important;
  border: 1px solid var(--px-line-bright) !important;
  border-radius: 0 !important;
  font-family: var(--px-body) !important;
  font-size: .82rem !important;
}

.stTextInput input:focus,
.stNumberInput input:focus {
  border-color: var(--px-lime) !important;
  box-shadow: 0 0 0 2px rgba(182, 255, 59, .12) !important;
}

.stTextInput label,
.stSelectbox label,
.stFileUploader label {
  font-size: .62rem !important;
  letter-spacing: .1em;
  text-transform: uppercase;
  color: var(--px-muted) !important;
}

[data-baseweb="select"] > div {
  background: #08110e !important;
  border: 1px solid var(--px-line-bright) !important;
  border-radius: 0 !important;
  color: var(--px-cream) !important;
  font-family: var(--px-body) !important;
  font-size: .8rem !important;
}

[data-baseweb="popover"] [role="listbox"] {
  background: #0b1512 !important;
  border: 1px solid var(--px-line-bright) !important;
  border-radius: 0 !important;
}

[data-baseweb="popover"] [role="option"] {
  font-family: var(--px-body) !important;
  font-size: .78rem !important;
}

/* ---------- chat ---------- */
[data-testid="stChatMessage"] {
  background: #0b1512;
  border: 1px solid var(--px-line);
  border-left: 3px solid var(--px-line-bright);
  border-radius: 0;
  box-shadow: 5px 5px 0 #000;
  padding: .8rem .95rem;
  margin-bottom: .85rem;
}

[data-testid="stChatMessage"] [data-testid="stChatMessageAvatar"] {
  border-radius: 0;
}

[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]),
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
  border-left-color: var(--px-cyan);
  background: #0a1513;
}

[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]),
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) {
  border-left-color: var(--px-lime);
}

[data-testid="stChatInput"] {
  background: #08110e !important;
  border: 2px solid var(--px-line-bright) !important;
  border-radius: 0 !important;
  box-shadow: 5px 5px 0 #000;
}

[data-testid="stChatInput"] textarea {
  color: var(--px-cream) !important;
  font-family: var(--px-body) !important;
  font-size: .84rem !important;
}

[data-testid="stChatInput"] button {
  color: var(--px-lime) !important;
}

[data-testid="stBottomBlockContainer"] {
  background: linear-gradient(180deg, rgba(7, 11, 10, 0), var(--px-bg) 38%) !important;
}

/* ---------- metrics, expanders, alerts, data ---------- */
[data-testid="stMetric"] {
  background: linear-gradient(180deg, #101b17, #0b1411);
  border: 1px solid var(--px-line);
  border-top: 3px solid var(--px-lime);
  box-shadow: 4px 4px 0 #000;
  padding: .62rem .72rem;
}

[data-testid="stMetricLabel"] {
  color: var(--px-muted) !important;
  font-size: .58rem !important;
  letter-spacing: .12em;
  text-transform: uppercase;
}

[data-testid="stMetricValue"] {
  color: var(--px-lime) !important;
  font-family: var(--px-display) !important;
  font-size: 1.4rem !important;
  line-height: 1.2;
}

[data-testid="stMetricDelta"] {
  font-size: .62rem !important;
}

[data-testid="stExpander"] {
  background: #0a1310 !important;
  border: 1px solid var(--px-line) !important;
  border-radius: 0 !important;
  box-shadow: 4px 4px 0 #000;
}

[data-testid="stExpander"] summary {
  font-family: var(--px-body) !important;
  font-size: .7rem !important;
  letter-spacing: .05em;
  text-transform: uppercase;
  color: var(--px-cream) !important;
}

[data-testid="stExpander"] summary:hover {
  color: var(--px-lime) !important;
}

[data-testid="stAlert"] {
  border-radius: 0 !important;
  border: 1px solid var(--px-line-bright) !important;
  box-shadow: 3px 3px 0 #000;
}

[data-testid="stAlert"] p {
  font-size: .78rem !important;
}

[data-testid="stDataFrame"] {
  border: 1px solid var(--px-line-bright);
  box-shadow: 4px 4px 0 #000;
}

[data-testid="stCode"] {
  border-radius: 0 !important;
}

/* ---------- sidebar components ---------- */
.px-side-brand {
  font-family: var(--px-display);
  font-size: 1.25rem;
  letter-spacing: .02em;
  color: var(--px-lime);
  line-height: 1;
}

.px-side-brand span {
  display: inline-block;
  margin-left: .28rem;
  padding: .05rem .28rem;
  background: var(--px-lime);
  color: var(--px-ink);
}

.px-side-sub {
  margin: .4rem 0 .9rem;
  font-size: .58rem;
  letter-spacing: .13em;
  text-transform: uppercase;
  color: var(--px-muted);
}

.px-status {
  display: grid;
  grid-template-columns: 1fr auto;
  align-items: center;
  gap: .5rem;
  padding: .38rem 0;
  border-bottom: 1px dashed var(--px-line);
}

.px-status__label {
  font-size: .56rem;
  letter-spacing: .13em;
  text-transform: uppercase;
  color: var(--px-muted);
}

.px-status__value {
  font-size: .62rem;
  font-weight: 600;
  letter-spacing: .03em;
  text-align: right;
  color: var(--px-cream);
}

.px-status__value::before {
  content: "";
  display: inline-block;
  width: 6px;
  height: 6px;
  margin-right: .35rem;
  background: currentColor;
  vertical-align: 1px;
}

.px-status__value.ok { color: var(--px-lime); }
.px-status__value.warn { color: var(--px-amber); }
.px-status__value.bad { color: var(--px-red); }
.px-status__value.off { color: var(--px-muted); }

.px-rule {
  height: 1px;
  margin: .9rem 0;
  background: repeating-linear-gradient(90deg, var(--px-line-bright) 0 6px, transparent 6px 11px);
}

.px-note {
  border: 1px solid var(--px-line);
  background: #08110e;
  padding: .6rem .7rem;
  font-size: .62rem;
  line-height: 1.55;
  color: var(--px-muted);
}

.px-note b { color: var(--px-cream); }

/* ---------- route badges ---------- */
.px-route {
  display: inline-flex;
  align-items: center;
  gap: .38rem;
  border: 1px solid var(--px-line-bright);
  background: #07100d;
  padding: .2rem .48rem;
  font-size: .58rem;
  letter-spacing: .08em;
  text-transform: uppercase;
  color: var(--px-muted);
}

.px-route b {
  color: var(--px-cream);
  font-weight: 600;
}

.px-route--lime { border-color: rgba(182, 255, 59, .55); color: var(--px-lime); }
.px-route--cyan { border-color: rgba(78, 232, 208, .55); color: var(--px-cyan); }
.px-route--amber { border-color: rgba(255, 176, 46, .6); color: var(--px-amber); }
.px-route--red { border-color: rgba(255, 93, 93, .65); color: var(--px-red); }

/* ---------- source cards ---------- */
.px-source {
  display: grid;
  grid-template-columns: 2.1rem 1fr;
  gap: .65rem;
  margin-bottom: .55rem;
  padding: .62rem .7rem;
  border: 1px solid var(--px-line);
  border-left: 3px solid var(--px-cyan);
  background: #08110e;
  box-shadow: 3px 3px 0 #000;
}

.px-source--refused { border-left-color: var(--px-amber); }

.px-source__idx {
  font-family: var(--px-display);
  font-size: .62rem;
  color: var(--px-cyan);
  padding-top: .05rem;
}

.px-source__file {
  font-size: .72rem;
  font-weight: 600;
  color: var(--px-cream);
  word-break: break-word;
}

.px-source__meta {
  margin-top: .15rem;
  font-size: .58rem;
  letter-spacing: .05em;
  text-transform: uppercase;
  color: var(--px-muted);
}

.px-source__excerpt {
  margin-top: .35rem;
  font-size: .72rem;
  line-height: 1.5;
  color: #c9d8d1;
}

.px-bar {
  height: 5px;
  margin-top: .4rem;
  background: #14231e;
}

.px-bar span {
  display: block;
  height: 100%;
  background: repeating-linear-gradient(90deg, var(--px-lime) 0 5px, transparent 5px 8px);
}

/* ---------- trace ---------- */
.px-trace {
  margin: .35rem 0 .5rem;
  padding-left: .95rem;
  border-left: 2px dashed var(--px-line-bright);
}

.px-trace__step {
  position: relative;
  margin-bottom: .75rem;
}

.px-trace__step::before {
  content: "";
  position: absolute;
  left: -1.23rem;
  top: .22rem;
  width: 7px;
  height: 7px;
  background: var(--px-lime);
  box-shadow: 0 0 0 2px #000;
}

.px-trace__tool {
  font-size: .68rem;
  font-weight: 600;
  letter-spacing: .04em;
  color: var(--px-lime);
}

/* ---------- empty state ---------- */
.px-empty {
  display: flex;
  align-items: center;
  gap: 1rem;
  margin-bottom: .9rem;
  padding: 1.05rem 1.1rem;
  border: 1px dashed var(--px-line-bright);
  background:
    repeating-linear-gradient(135deg, #0a1310 0 6px, #0b1512 6px 12px);
  box-shadow: 4px 4px 0 #000;
}

.px-empty__glyph {
  font-family: var(--px-display);
  font-size: 1.7rem;
  color: var(--px-lime);
  line-height: 1;
}

.px-empty b {
  display: block;
  font-family: var(--px-head);
  font-size: .82rem;
  letter-spacing: .06em;
  text-transform: uppercase;
  color: var(--px-cream);
}

.px-empty span {
  display: block;
  margin-top: .3rem;
  font-size: .7rem;
  line-height: 1.5;
  color: var(--px-muted);
}

/* ---------- ticket distribution ---------- */
.px-statbar {
  display: flex;
  height: 12px;
  margin: .45rem 0 .35rem;
  border: 1px solid var(--px-line);
  background: #08110e;
}

.px-statbar span { display: block; height: 100%; }
.px-statbar .open { background: var(--px-amber); }
.px-statbar .progress { background: var(--px-cyan); }
.px-statbar .closed { background: var(--px-line-bright); }

.px-legend {
  display: flex;
  flex-wrap: wrap;
  gap: .75rem;
  font-size: .58rem;
  letter-spacing: .06em;
  text-transform: uppercase;
  color: var(--px-muted);
}

.px-legend i {
  display: inline-block;
  width: 7px;
  height: 7px;
  margin-right: .28rem;
  vertical-align: 0;
}

.px-legend .open { background: var(--px-amber); }
.px-legend .progress { background: var(--px-cyan); }
.px-legend .closed { background: var(--px-line-bright); }
.px-legend b { color: var(--px-cream); }

/* ---------- document cards ---------- */
.px-doc {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: .5rem .65rem;
  margin-bottom: .4rem;
  border: 1px solid var(--px-line);
  background: #08110e;
  font-size: .7rem;
}

.px-doc b { color: var(--px-cream); font-weight: 600; }
.px-doc span { color: var(--px-muted); font-size: .6rem; white-space: nowrap; }

/* ---------- misc ---------- */
.px-footer {
  margin-top: 1.4rem;
  padding-top: .7rem;
  border-top: 1px solid var(--px-line);
  font-size: .58rem;
  letter-spacing: .08em;
  text-transform: uppercase;
  color: var(--px-muted);
}

.px-mono { font-family: var(--px-body); }
.px-lime { color: var(--px-lime); }
.px-cyan { color: var(--px-cyan); }
.px-amber { color: var(--px-amber); }
.px-red { color: var(--px-red); }

/* ---------- responsive ---------- */
@media (max-width: 820px) {
  .st-key-px-hero { padding: .9rem 1rem; }
  [data-testid="stTabs"] button[role="tab"] { padding: .45rem .55rem; font-size: .58rem; }
  .px-section__note { display: none; }
  .px-ticker { overflow-x: auto; }
}
"""


# ---------------------------------------------------------------------------
# HTML helpers
# ---------------------------------------------------------------------------
def esc(value: object) -> str:
    """Escape a value for safe insertion into the custom HTML."""
    return html.escape(str(value), quote=True)


def inject_theme() -> None:
    """Insert the stylesheet once at the top of the page."""
    import streamlit as st

    st.markdown(f"<style>{PIXEL_CSS}</style>", unsafe_allow_html=True)


def chip(label: str, value: str | None = None, tone: str = "lime") -> str:
    """Return one small status chip."""
    body = f"<b>{esc(label)}</b>" if value is None else (
        f"{esc(label)} <b>{esc(value)}</b>"
    )
    return f'<span class="px-chip px-chip--{esc(tone)}">{body}</span>'


def chip_row(items: list[str]) -> str:
    return '<div class="px-chip-row">' + "".join(items) + "</div>"


def ticker(items: list[tuple[str, object]]) -> str:
    """Return the horizontal fact strip under the hero."""
    cells = "".join(
        f'<div class="px-ticker__item">{esc(label)} <b>{esc(value)}</b></div>'
        for label, value in items
    )
    return f'<div class="px-ticker">{cells}</div>'


def pixel_gateway_svg() -> str:
    """A 16x16 pixel-art SmartHub gateway, drawn with crisp SVG rectangles."""
    return """
<div class="px-art">
  <svg viewBox="0 0 16 16" shape-rendering="crispEdges" role="img"
       aria-label="Pixel-art SmartHub X2 gateway">
    <rect x="0" y="0" width="16" height="16" fill="none"/>
    <!-- shadow -->
    <rect x="2" y="14" width="12" height="1" fill="#030605"/>
    <!-- antennas -->
    <rect x="3" y="2" width="1" height="5" fill="#4ee8d0"/>
    <rect x="12" y="2" width="1" height="5" fill="#4ee8d0"/>
    <rect x="2" y="1" width="1" height="1" fill="#4ee8d0" class="px-blink"/>
    <rect x="1" y="2" width="1" height="1" fill="#4ee8d0"/>
    <rect x="13" y="1" width="1" height="1" fill="#4ee8d0" class="px-blink"/>
    <rect x="14" y="2" width="1" height="1" fill="#4ee8d0"/>
    <!-- body -->
    <rect x="1" y="7" width="14" height="6" fill="#13211c"/>
    <rect x="1" y="6" width="14" height="1" fill="#b6ff3b"/>
    <rect x="2" y="8" width="12" height="4" fill="#08110e"/>
    <!-- status LEDs -->
    <rect x="3" y="9" width="1" height="1" fill="#b6ff3b" class="px-blink"/>
    <rect x="5" y="9" width="1" height="1" fill="#4ee8d0"/>
    <rect x="7" y="9" width="1" height="1" fill="#ffb02e" class="px-blink"/>
    <rect x="9" y="9" width="1" height="1" fill="#ff5d5d"/>
    <!-- vents / ports -->
    <rect x="3" y="11" width="3" height="1" fill="#22362e"/>
    <rect x="10" y="11" width="3" height="1" fill="#22362e"/>
    <rect x="4" y="12" width="1" height="1" fill="#3d5b4e"/>
    <rect x="6" y="12" width="1" height="1" fill="#3d5b4e"/>
    <rect x="9" y="12" width="1" height="1" fill="#3d5b4e"/>
    <rect x="11" y="12" width="1" height="1" fill="#3d5b4e"/>
  </svg>
  <div class="px-art__caption">UNIT SHX2 // LINK READY</div>
</div>
"""


def section(number: str, title: str, note: str = "") -> str:
    note_html = f'<span class="px-section__note">{esc(note)}</span>' if note else ""
    return (
        f'<div class="px-section"><span class="px-section__num">{esc(number)}</span>'
        f'<span class="px-section__title">{esc(title)}</span>{note_html}</div>'
    )


def status_row(label: str, value: str, tone: str = "ok") -> str:
    return (
        f'<div class="px-status"><span class="px-status__label">{esc(label)}</span>'
        f'<span class="px-status__value {esc(tone)}">{esc(value)}</span></div>'
    )


def note(body: str) -> str:
    return f'<div class="px-note">{body}</div>'


def rule() -> str:
    return '<div class="px-rule"></div>'


def route_badge(label: str, mode: str, tone: str = "cyan") -> str:
    return (
        f'<span class="px-route px-route--{esc(tone)}">ROUTE // <b>{esc(label)}</b>'
        f' · MODE <b>{esc(mode or "unknown")}</b></span>'
    )


def source_cards(sources: list[dict], refused: bool = False) -> str:
    """Render real Chroma metadata as pixel source cards."""
    cards: list[str] = []
    for index, source in enumerate(sources, start=1):
        relevance = float(source.get("relevance") or 0.0)
        width = max(0.0, min(100.0, relevance * 100.0))
        refused_class = " px-source--refused" if refused else ""
        excerpt = esc(source.get("excerpt") or "No excerpt stored for this chunk.")
        cards.append(
            f'<article class="px-source{refused_class}">'
            f'<div class="px-source__idx">[{index:02d}]</div>'
            f'<div>'
            f'<div class="px-source__file">{esc(source.get("filename", "unknown"))}</div>'
            f'<div class="px-source__meta">PAGE {esc(source.get("page", "?"))} · '
            f'{esc(source.get("doc_code", ""))} · SCORE {relevance:.3f}</div>'
            f'<div class="px-source__excerpt">{excerpt}</div>'
            f'<div class="px-bar"><span style="width:{width:.1f}%"></span></div>'
            f'</div></article>'
        )
    return "".join(cards)


def empty_state(title: str, body: str, glyph: str = "[?]") -> str:
    return (
        f'<div class="px-empty"><div class="px-empty__glyph">{esc(glyph)}</div>'
        f'<div><b>{esc(title)}</b><span>{esc(body)}</span></div></div>'
    )


def stat_bar(counts: dict[str, int], total: int) -> str:
    """A tiny stacked bar for the real ticket status counts."""
    total = total or 1

    def pct(value: int) -> float:
        return max(0.0, min(100.0, value / total * 100.0))

    return (
        f'<div class="px-statbar">'
        f'<span class="open" style="width:{pct(counts.get("Open", 0)):.1f}%"></span>'
        f'<span class="progress" style="width:{pct(counts.get("In progress", 0)):.1f}%"></span>'
        f'<span class="closed" style="width:{pct(counts.get("Closed", 0)):.1f}%"></span>'
        f'</div>'
        f'<div class="px-legend">'
        f'<span><i class="open"></i>OPEN <b>{counts.get("Open", 0)}</b></span>'
        f'<span><i class="progress"></i>IN PROGRESS <b>{counts.get("In progress", 0)}</b></span>'
        f'<span><i class="closed"></i>CLOSED <b>{counts.get("Closed", 0)}</b></span>'
        f'</div>'
    )


def doc_card(name: str, size: int | None = None) -> str:
    size_html = f"<span>{size:,} B</span>" if size is not None else ""
    return f'<div class="px-doc"><b>{esc(name)}</b>{size_html}</div>'


def footer(text: str) -> str:
    return f'<div class="px-footer">{esc(text)}</div>'
