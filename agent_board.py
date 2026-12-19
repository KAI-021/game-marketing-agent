import streamlit as st

from interface import translate as t


AGENTS = (
    ("trends", "Trend Analyst"),
    ("hooks", "Hook Analyst"),
    ("writer", "Script Writer"),
    ("review", "Script Reviewer"),
    ("video", "Video Generator"),
)
STEP_DETAILS = (
    "Collect discussion",
    "Choose the hook",
    "Write the storyboard",
    "Review and export",
    "Generate the video",
)


def workflow_graph():
    selected = st.session_state.setdefault("workflow_node", AGENTS[0][0])
    st.markdown(
        """<style>
        @font-face {
            font-family: "Workspace Title";
            src: url("app/static/noto-title-700.woff2") format("woff2");
            font-weight: 700; font-style: normal; font-display: swap;
        }
        :root {
            --workspace-top-space: clamp(3.1rem, 5.6vw, 4.65rem);
            --masthead-blue: #F2F7FD;
            --control-blue: #F5F8FC;
            --selected-blue: #E8F1FC;
            --control-line: #DCE5EF;
            --active-line: #315F9E;
            --workspace-ink: #17283C;
            --muted-ink: #617187;
            --control-radius: .5rem;
        }
        [data-testid="stHeader"] {
            background: var(--masthead-blue);
        }
        [data-testid="stAppViewContainer"] { overflow-x: clip; }
        [data-testid="stAppViewContainer"] .block-container {
            max-width: 76rem; padding-top: var(--workspace-top-space);
        }
        .st-key-workspace-header {
            position: relative; isolation: isolate;
            padding: clamp(1.35rem, 3vw, 2rem) clamp(.2rem, 1.5vw, 1.15rem)
                     clamp(1.8rem, 3vw, 2.55rem) 0;
            margin-bottom: 1.65rem;
        }
        .st-key-workspace-header::before {
            content: ""; position: absolute; z-index: -1; pointer-events: none;
            top: calc(-1 * var(--workspace-top-space)); bottom: 0;
            left: 50%; width: 100vw; transform: translateX(-50%);
            background: var(--masthead-blue);
        }
        .st-key-workspace-header h1 {
            display: flex; align-items: center; gap: .78rem;
            font-family: "Workspace Title", Geist, "Microsoft YaHei UI", "PingFang SC", sans-serif;
            font-size: clamp(2.1rem, 4.2vw, 3.2rem); line-height: 1.12;
            font-weight: 700; letter-spacing: -.025em; padding: .15em 0; color: #123865;
        }
        .st-key-workspace-header h1::before {
            content: ""; flex: 0 0 auto; width: clamp(2.15rem, 4vw, 3rem); aspect-ratio: 1;
            border-radius: .72rem;
            background: linear-gradient(#315F9E 0 0) left 25% bottom 25% / 12% 23% no-repeat,
                        linear-gradient(#315F9E 0 0) left 50% bottom 25% / 12% 36% no-repeat,
                        linear-gradient(#315F9E 0 0) left 75% bottom 25% / 12% 50% no-repeat,
                        #E0EEFC;
        }
        .st-key-agent-heading h2 {
            font-size: 1.55rem; line-height: 1.2; letter-spacing: -.035em; font-weight: 700;
            margin-top: 1.7rem; padding-bottom: .35em; color: var(--workspace-ink);
        }
        .st-key-workflow-graph { padding-bottom: .45rem; }
        .st-key-workflow-graph [data-testid="stHorizontalBlock"] { align-items: flex-start; }
        .st-key-workflow-graph button {
            height: 4.1rem; min-height: 4.1rem; border-radius: var(--control-radius);
            background: #FFFFFF; color: #45566D; border: 1px solid var(--control-line);
            transition: background-color 150ms, border-color 150ms;
        }
        .st-key-workflow-graph button:hover, .st-key-workflow-graph button:focus-visible {
            background: var(--selected-blue); color: var(--workspace-ink); border-color: var(--active-line);
        }
        .st-key-workflow-graph button[data-testid="stBaseButton-primary"] {
            background: var(--active-line); color: #FFFFFF; border: 2px solid var(--active-line);
            box-shadow: 0 2px 5px #315F9E1C;
        }
        .st-key-workflow-graph button p {
            font-size: clamp(.9rem, 1.6vw, 1.04rem); font-weight: 680;
            letter-spacing: -.021em; line-height: 1.15;
        }
        .st-key-workflow-graph [data-testid="stCaptionContainer"] { text-align: center; color: var(--muted-ink); }
        .st-key-workflow-graph [data-testid="stCaptionContainer"] p { margin: 0; font-size: .78rem; }
        .flow-arrow { display: grid; height: 4.1rem; place-items: center; color: #A1B0C2; font-size: .95rem; }
        .st-key-trend-controls { max-width: 40rem; }
        .st-key-collect-action button { min-height: 2.6rem; }
        .st-key-trend-metrics { margin: .8rem 0 .1rem; }
        .st-key-trend-metrics [data-testid="stHorizontalBlock"] { gap: 1rem; }
        .st-key-trend-metrics [data-testid="stMetric"] {
            background: var(--control-blue); border: 1px solid #E8EEF5;
            border-radius: var(--control-radius); padding: 1.2rem 1.35rem; min-height: 7.5rem;
        }
        .st-key-trend-metrics [data-testid="stMetric"] > :has(> [data-testid="stMetricValue"]) {
            display: flex; flex-direction: column; gap: .25rem;
        }
        .st-key-trend-metrics [data-testid="stMetricLabel"] { order: 2; }
        .st-key-trend-metrics [data-testid="stMetricValue"] {
            font-size: clamp(1.8rem, 4.4vw, 3rem); font-weight: 750; line-height: 1.12;
            font-variant-numeric: tabular-nums; letter-spacing: -.04em; color: var(--active-line);
        }
        .st-key-trend-metrics [data-testid="stMetricLabel"] p { color: var(--muted-ink); font-size: .88rem; }
        [data-testid="stCaptionContainer"] p { color: var(--muted-ink); }
        [data-testid="stExpander"] details { border-color: var(--control-line); border-radius: var(--control-radius); }
        [data-testid="stExpander"] summary:hover { background: var(--control-blue); color: var(--active-line); }
        [data-baseweb="select"] > div, [data-baseweb="input"], [data-testid="stBaseButton-primary"],
        [data-testid="stBaseButton-secondary"] {
            border-radius: var(--control-radius); border-color: var(--control-line);
        }
        .st-key-game-picker { width: min(100%, 15rem); margin-left: auto; }
        .st-key-game-picker [data-testid="stButtonGroup"] { width: 100%; }
        .st-key-game-picker [data-baseweb="button-group"] {
            display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
            width: 100%; gap: .25rem; padding: .25rem;
            border: 1px solid #DCE8F6; border-radius: .75rem;
            background: #EAF2FC;
        }
        .st-key-game-picker [data-baseweb="button-group"] > * { min-width: 0; }
        .st-key-game-picker [data-baseweb="button-group"] button {
            width: 100%; min-height: 2.25rem; margin: 0; padding: .25rem .35rem;
            border: 1px solid transparent; border-radius: .5rem;
            background: transparent; color: var(--workspace-ink);
        }
        .st-key-game-picker button p {
            font-size: clamp(.76rem, 1.1vw, .88rem); font-weight: 620;
            line-height: 1.1; white-space: normal;
        }
        .st-key-game-picker [data-baseweb="button-group"] button:hover {
            background: #F7FAFF;
        }
        .st-key-game-picker [data-baseweb="button-group"] button:is(
            [aria-pressed="true"], [aria-checked="true"], [data-testid="stBaseButton-segmented_controlActive"]
        ) {
            background: var(--active-line); color: #FFFFFF;
        }
        .st-key-language-picker { width: fit-content; max-width: 100%; margin-left: auto; }
        .st-key-language-picker button {
            min-height: 2rem; padding: .2rem .45rem;
            border: 1px solid var(--control-line); border-radius: 999px;
            background: #FFFFFF; color: var(--workspace-ink); white-space: nowrap;
        }
        .st-key-language-picker button p { font-size: .8rem; font-weight: 580; }
        .st-key-language-picker button:is(:hover, :focus-visible) {
            color: var(--workspace-ink); border-color: var(--active-line);
        }
        .st-key-language-picker button:is(
            [aria-pressed="true"], [data-testid="stBaseButton-segmented_controlActive"]
        ) {
            background: var(--selected-blue); color: var(--workspace-ink); border-color: var(--active-line);
        }
        @media (max-width: 675px) {
            .st-key-workspace-header h1 { font-size: clamp(1.68rem, 6.5vw, 2.1rem); gap: .6rem; }
            .st-key-workspace-header [data-testid="stHorizontalBlock"] { flex-direction: column; gap: .8rem; }
            .st-key-workspace-header [data-testid="stColumn"] { width: 100% !important; min-width: 0; }
            .st-key-game-picker, .st-key-language-picker { margin-left: 0; }
            .st-key-workflow-graph [data-testid="stHorizontalBlock"] { flex-direction: column; gap: .25rem; }
            .st-key-workflow-graph [data-testid="stColumn"] { width: 100% !important; min-width: 0; }
            .st-key-workflow-graph button { height: 3rem; min-height: 3rem; }
            .flow-arrow { transform: rotate(90deg); height: 1rem; line-height: 1; }
            .st-key-trend-metrics [data-testid="stHorizontalBlock"] { gap: .55rem; }
            .st-key-trend-metrics [data-testid="stMetric"] { padding: .8rem; min-height: 5.5rem; }
        }
        </style>""",
        unsafe_allow_html=True,
    )
    with st.container(key="workflow-graph"):
        columns = st.columns([1, .18, 1, .18, 1, .18, 1, .18, 1], gap="small")
        for index, (key, name) in enumerate(AGENTS):
            with columns[index * 2], st.container(key=f"node-{key}"):
                st.button(t(name), key=f"open-node-{key}", use_container_width=True,
                          type="primary" if selected == key else "secondary",
                          on_click=toggle_node, args=(key,))
                st.caption(t(STEP_DETAILS[index]))
            if index < len(AGENTS) - 1:
                columns[index * 2 + 1].markdown('<div class="flow-arrow" aria-hidden="true">→</div>',
                                               unsafe_allow_html=True)
    selected_game = st.session_state.get("current_game")
    active_topic = st.session_state.get(selected_game, {}).get("topic") if selected_game else None
    if active_topic:
        title = active_topic.get("title_zh") or active_topic.get("title") or ""
        st.caption(t("Workflow topic · {title}", title=title))
    return selected


def toggle_node(key):
    current = st.session_state.get("workflow_node")
    st.session_state["workflow_node"] = None if current == key else key

