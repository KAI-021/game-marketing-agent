from time import perf_counter
import importlib
import precompute
import copy
import hashlib
import json
import logging
import os
from subprocess import TimeoutExpired
from collections import Counter
from urllib.parse import urlparse

import streamlit as st


from review_ui import install_styles, render_topic_review
from storyboard_translation import translate_scenes

import pipeline as p
from agent_board import AGENTS, workflow_graph
from asset_catalog import read_catalog
from asset_library import MAX_BATCH_BYTES, read_file, records, tokens, windows
from briefing import make_cards
import hook_patterns
importlib.reload(hook_patterns)
from hook_patterns import (HOOK_MECHANISMS, MECHANISMS_BY_TYPE, TYPE_LABELS, default_hooks,
                           generate_hooks, hook_event_with_official_sources, infer_type, revise_hook,
                           selected_preset, topic_type_eligible)
from interface import columns as labels_for, initial_language, language_name, remember_language, translate as t
from project_media import show as show_media_library, upload_source
from project_store import (backup_bytes, load_project, new_project_id, parse_backup,
                           read_video, remember_storyboard, restore_storyboard, save_project,
                           save_video, saved_videos,
                           valid_project_id)
from quality import summarize
from reference_video import MAX_BYTES as MAX_REFERENCE_BYTES, inspect_reference
import video as v
v = importlib.reload(v)
from visual_match import match_visual
from workflow import shot_brief, step

st.set_page_config(page_title="海外游戏营销助手", layout="wide")
st.session_state.setdefault("interface-language", initial_language())
HOT_TOPIC_REVISION = precompute.REVISION

game_options = {config["name"]: key for key, config in p.GAMES.items()}
game_labels = {name: t(name) for name in game_options}
linked_game = st.query_params.get("game")
if linked_game in p.GAMES and "current_game" not in st.session_state:
    linked_name = p.GAMES[linked_game]["name"]
    st.session_state["current_game"] = linked_name
    st.session_state["game-switch"] = linked_name
with st.container(key="workspace-header"):
    title, picker, language = st.columns([3.3, 1.7, 1], vertical_alignment="center", gap="small")
    with language, st.container(key="language-picker"):
        st.segmented_control("Language", ["zh", "en"], key="interface-language",
                             format_func=language_name, label_visibility="collapsed", on_change=remember_language)
    title.title(t("Game Marketing"), anchor=False)
    with picker, st.container(key="game-picker"):
        previous = st.session_state.get("current_game", next(iter(game_options)))
        if not st.session_state.get("game-switch"):
            st.session_state["game-switch"] = previous
        selected = st.segmented_control(t("Game"), list(game_options), key="game-switch",
                                        format_func=game_labels.__getitem__,
                                        label_visibility="collapsed")
        st.session_state["current_game"] = selected or previous
        game = game_options[st.session_state["current_game"]]
        if st.query_params.get("game") != game:
            st.query_params["game"] = game
state = st.session_state.setdefault(game, {})
project_param = f"project_{game}"
project_id = st.query_params.get(project_param)
if not valid_project_id(project_id):
    project_id = new_project_id()
    st.query_params[project_param] = project_id
    project_link_missing = False
else:
    project_link_missing = not state and load_project(project_id, game) is None
if state.get("_project_id") != project_id:
    recovered = load_project(project_id, game)
    if recovered:
        saved_state, saved_node = recovered
        state.clear()
        state.update(saved_state)
        st.session_state["workflow_node"] = saved_node
    elif state.get("_project_id"):
        state.clear()
    state["_project_id"] = project_id
remember_storyboard(state)
node = workflow_graph()
if not node:
    st.stop()

heading = next(name for key, name in AGENTS if key == node)
with st.container(key="agent-heading"):
    st.header(t(heading), anchor=False)
def report_error(exc):
    if isinstance(exc, ValueError):
        # Keep the actionable generator/quality-check reason visible.  Hiding it
        # behind a generic error made the retained previous draft look current.
        st.error(t(str(exc)))
    else:
        st.error(t("Unexpected processing error ({error})", error=type(exc).__name__))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def localized_event_field(event, field):
    language = st.session_state.get("interface-language")
    value = event.get(f"{field}_{language}") or event.get(f"{field}_zh") or event[field]
    if field == "demand" and str(value).strip().casefold() in {
        "no explicit request identified in this sample.", "unverified", "not verified",
        "当前样本中未发现明确诉求。", "样本中未见明确诉求",
    }:
        focus = event.get(f"angle_{language}") or event.get("angle_zh") or event.get("angle")
        if focus and str(focus).strip().casefold() not in {"unverified", "not verified"}:
            return t("Discussion focus: {focus}", focus=focus.strip())
    return t(value)


def localized_event_title(event):
    return localized_event_field(event, "title")


install_styles()

with st.expander(t("Saved project and storyboard versions")):
    st.caption(t("This project saves automatically to its current page link. Bookmark the link and download a JSON backup before filming."))
    st.caption(t("The server may lose saved projects after a redeploy; the downloaded backup can restore your script."))
    st.caption(t("Anyone with this project link can open its saved script."))
    if project_link_missing:
        st.warning(t("The server copy for this project link is unavailable. Restore a downloaded JSON backup below."))
    if st.button(t("Save project now"), key=f"save-project-{game}"):
        try:
            save_project(project_id, game, state, node)
            st.success(t("Project saved."))
        except (ValueError, OSError) as exc:
            report_error(exc)
    try:
        st.download_button(t("Download project backup (JSON)"), backup_bytes(game, state, node),
                           file_name=f"{game}-project-backup.json", mime="application/json",
                           key=f"backup-project-{game}")
    except ValueError as exc:
        report_error(exc)
    versions = list(reversed(state.get("draft_versions", [])))
    if versions:
        chosen_version = st.selectbox(t("Saved storyboard versions"), range(len(versions)),
                                      format_func=lambda index: f"{versions[index]['saved_at'][:16]} · {versions[index]['title']}",
                                      key=f"saved-version-{game}")
        if st.button(t("Restore selected storyboard"), key=f"restore-version-{game}"):
            restore_storyboard(state, versions[chosen_version]["id"])
            st.session_state["workflow_node"] = "writer"
            save_project(project_id, game, state, "writer")
            st.rerun()
    uploaded_backup = st.file_uploader(t("Restore project backup (JSON)"), type=["json"],
                                       key=f"project-backup-upload-{game}")
    if st.button(t("Import backup as a new project"), disabled=uploaded_backup is None,
                 key=f"import-project-{game}"):
        try:
            imported_state, imported_node = parse_backup(uploaded_backup.getvalue(), game)
            project_id = new_project_id()
            state.clear()
            state.update(imported_state)
            state["_project_id"] = project_id
            st.query_params[project_param] = project_id
            st.session_state["workflow_node"] = imported_node
            save_project(project_id, game, state, imported_node)
            st.rerun()
        except (ValueError, OSError) as exc:
            report_error(exc)

@st.cache_data(ttl=120, max_entries=8, show_spinner=False)
def read_window(game, age, stamp):
    started = perf_counter()
    posts = p.evidence(game, since=p.discussion_start(age))
    loaded = perf_counter()
    relevant, excluded = p.filter_relevant_posts(game, posts)
    key = precompute.signature(game, age, relevant)
    return posts, relevant, excluded, key, {"Read posts and detect language": loaded-started,
           "Filter and score posts": perf_counter()-loaded}


if node == "trends":
    with st.container(key="trend-controls"):
        filter_column, action_column = st.columns([3, 2], vertical_alignment="bottom")
        windows_available = list(p.DISCUSSION_WINDOWS)
        window_labels = {option: t(f"Last {option}") for option in windows_available}
        age = filter_column.selectbox(t("Discussion window"), windows_available,
                                      index=windows_available.index(state.get("discussion_window", "1 month")),
                                      format_func=window_labels.__getitem__, key=f"freshness-{game}")
        st.caption(t("YouTube samples public comments from official channels and recent gameplay or guide videos. Bluesky searches recent and top-ranked posts. Mastodon collects posts from configured hashtags."))
        with action_column, st.container(key="collect-action"):
            prepared_available = (p.ROOT / "prepared" / (game + ".json")).exists()
            if prepared_available and age == "1 month":
                if st.button(t("Read latest snapshot"), key=f"read-{game}", type="primary"):
                    state.pop("analysis_signature", None)
                collect_now = False
            else:
                collect_now = st.button(t("Collect public discussion"), key=f"collect-{game}", type="primary")
    result = []
    if collect_now:
        with st.spinner(t("Collecting public discussion")):
            result = p.collect(game)
    state["discussion_window"] = age
    window = p.discussion_start(age)
    history = p.runs(game)
    stamp = (history[0]["time"] if history else "", state.get("manual_stamp", 0))
    posts, analysis_posts, excluded_posts, cache_key, timings = read_window(game, age, stamp)
    if state.get("analysis_signature") != cache_key:
        saved = precompute.cached(cache_key)
        snapshot = p.ROOT / "prepared" / (game + ".json")
        if saved is None and age == "1 month" and snapshot.exists():
            prepared = json.loads(snapshot.read_text(encoding="utf8"))
            if prepared.get("revision") == HOT_TOPIC_REVISION:
                saved = prepared
        state.update(analysis_signature=cache_key, events=(saved or {}).get("events", []),
                     analysis_time=(saved or {}).get("time"), phase_times=(saved or {}).get("timings", {}),
                     event_window=age, event_revision=HOT_TOPIC_REVISION)
    if state.get("analysis_time"):
        st.caption(t("Analysis snapshot · {time}", time=p.utc(state["analysis_time"]).astimezone(p.BEIJING).strftime("%Y-%m-%d %H:%M (UTC+8)")))
    coverage = p.evidence_coverage(game, window)
    counts = Counter(str(post["lang"]).split(",", 1)[0].split("-", 1)[0].lower()
                     for post in posts if post.get("lang") and not post["lang"].startswith("und"))
    sources_count = len({post["source"] for post in posts if post["origin"] == "automatic"})
    last_collection = p.utc(history[0]["time"]).astimezone(p.BEIJING).strftime("%m-%d %H:%M") if history else "—"
    st.caption(t("{sources} sources · {posts} posts · Last collection {time}",
                 sources=sources_count, posts=len(posts), time=last_collection))
    if posts:
        if not analysis_posts:
            st.warning(t("No posts passed the game-relevance filter. Check aliases or source queries before analyzing."))
        if analysis_posts and st.button(t("Analyze and suggest topics"), type="primary", icon=":material/auto_awesome:", key=f"analyze-{game}"):
            try:
                with st.spinner(t("Grouping posts and checking exact quotes")):
                    saved = step(state, "Trend analysis agent", lambda: precompute.prepare(cache_key, analysis_posts))
                    state.update(events=saved["events"], analysis_time=saved["time"], phase_times=saved["timings"])
                    state["event_window"] = age
                    state["event_revision"] = HOT_TOPIC_REVISION
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                report_error(exc)
    elif not state.get("events"):
        st.info(t("Collect or import discussion to analyze topics."))
    events = (state.get("events", []) if state.get("event_window") == age and
              state.get("event_revision") == HOT_TOPIC_REVISION else [])
    recommendations, health_tab = st.tabs([t("Recommended topics"), t("Data health")])
    with recommendations:
        if events or state.get("analysis_time"):
            sidebar, details = st.columns([1, 2], gap="medium")
            active_key = f"active-topic-{game}-{cache_key}"
            groups = ("Recommended", "Manual candidate")
            with sidebar:
                automatic = [i for i, item in enumerate(events) if item.get("method") != "manual"][:8]
                st.caption(t("{count} recommended topic slots", count=len(automatic)))
                visible_groups = [group for group in groups if group == "Recommended" or any(item.get("method") == "manual" for item in events)]
                group = st.radio(t("Topic candidate"), visible_groups, format_func=t, horizontal=True,
                                 key=f"candidate-group-{game}-{cache_key}", label_visibility="collapsed") if len(visible_groups) > 1 else visible_groups[0]
                indices = automatic if group == "Recommended" else [i for i, item in enumerate(events) if item.get("method") == "manual"]
                parents = {events[i].get("title_zh") or events[i]["title"]: i for i in indices
                           if not events[i].get("subtopic_of")}
                if group != "Recommended":
                    indices.sort(key=lambda i: (parents.get(events[i].get("subtopic_of"), i),
                                                bool(events[i].get("subtopic_of")), i))
                if group == "Recommended":
                    indices = indices[:8]
                selected = st.session_state.get(active_key)
                if selected not in indices:
                    selected = indices[0] if indices else None
                for position, i in enumerate(indices, 1):
                    item = events[i]
                    family = item.get("recommendation_family") if group == "Recommended" else None
                    with st.container(border=True):
                        if family:
                            st.caption(t("Event family · {name}", name=family.split(":", 1)[-1])
                                       if family.startswith("identityv:") else t("Version {version} family", version=family))
                        if item.get("selection_group") in {"Observation", "Community insight"}:
                            st.caption(t("Early lead · verify evidence before production"))
                        if item.get("subtopic_of"):
                            st.caption(t("Part of {title}", title=item["subtopic_of"]))
                        label = localized_event_title(item)
                        if group == "Recommended":
                            label = f"{position}. {label}"
                        if st.button(label, key=f"topic-card-{game}-{i}",
                                     type="primary" if i == selected else "secondary", use_container_width=True):
                            st.session_state[active_key] = i
                            st.rerun()
                        badges = [t(item.get("event_type", "other")), t(item.get("material_availability", "unknown"))]
                        if item.get("attribution") == "official_trigger":
                            badges.append(t("official_trigger"))
                        st.caption(" · ".join(badges))
                        st.caption(t("{posts} posts · {platforms} platforms", posts=item.get("member_count", len(item["evidence"])),
                                     platforms=item.get("platform_count", 0)))
                        if "rank_score" in item:
                            st.caption(t("Recommendation score {score}", score=item.get("recommendation_score", item["rank_score"])))
            if selected is None:
                details.info(t("There is no supported topic to review for this selection."))
            if selected is not None:
                with details:
                    event = events[selected]
                    if event.get("family_angles"):
                        angles = [event, *event["family_angles"]]
                        chosen = st.selectbox(t("Choose a family angle"), range(len(angles)),
                                              format_func=lambda index: localized_event_title(angles[index]),
                                              key=f"family-angle-{game}-{cache_key}-{selected}")
                        event = angles[chosen]
                    source_rows = {post["id"]: post for post in posts}
                    event = {**event, "evidence": [
                        {**item, "url": item.get("url") or source_rows.get(item.get("id"), {}).get("url")}
                        for item in event["evidence"]
                    ]}
                    kind = {"event": "Possible shared event", "topic": "Discussion theme", "single": "Single-post lead"}.get(
                        event.get("kind"), "Manual candidate")
                    trend = p.trend_windows(event, history)
                    render_topic_review(event, trend, formatter=localized_event_field)
                    with st.container(key="topic-decision"):
                        language = st.session_state.get("interface-language", "zh")
                        angle = st.text_area(t("Edit the proposed angle"), height=110, value=localized_event_field(event, "angle"),
                                              key=f"angle-{game}-{language}-{sha(event['title'].encode())[:10]}")
                        review_note = st.text_input(t("Review note (optional)"), key=f"review-note-{game}-{selected}")
                        approve, reject = st.columns([3, 1], gap="small")
                        if approve.button(t("Approve and choose opening"), type="primary", icon=":material/arrow_forward:", use_container_width=True, key=f"choose-{game}", disabled=not angle.strip()):
                            p.log_topic_decision(game, event, "approved", review_note)
                            for key in ("draft", "revision", "voices", "rough", "before", "preview", "visual_matches"):
                                state.pop(key, None)
                            approved_event = {k: v for k, v in event.items() if k != "family_angles"}
                            approved_event["angle"] = angle.strip()
                            original_evidence = {row["id"]: row for row in event["evidence"]}
                            for row in event.get("video_brief", {}).get("references", []):
                                original_evidence.setdefault(row["id"], row)
                            approved_event["evidence"] = list(original_evidence.values())
                            if language == "zh":
                                approved_event["angle_zh"] = angle.strip()
                                approved_event["angle_en"] = event.get("angle_en") or event["angle"]
                            else:
                                approved_event["angle_en"] = angle.strip()
                                approved_event["angle_zh"] = event.get("angle_zh") or event["angle"]
                            state.update(events=events, event_window=age, topic=approved_event,
                                         approved_topic=copy.deepcopy(approved_event))
                            state.pop("hook_options", None)
                            state.pop("hook_options_type", None)
                            state.pop("chosen_hook", None)
                            state.pop("hook_topic", None)
                            st.session_state.pop(f"hook-type-{game}", None)
                            st.session_state.pop(f"selected-hook-{game}", None)
                            st.session_state["workflow_node"] = "hooks"
                            st.rerun()
                        if reject.button(t("Reject candidate"), icon=":material/close:", use_container_width=True, key=f"reject-{game}"):
                            p.log_topic_decision(game, event, "rejected", review_note)
                            root = events[selected]
                            candidates = [root, *root.get("family_angles", [])]
                            index = chosen if root.get("family_angles") else 0
                            candidates.pop(index)
                            remaining = list(events)
                            if candidates:
                                updated = {**candidates[0], "recommendation_family": root.get("recommendation_family"),
                                           "family_angles": candidates[1:]}
                                remaining[selected] = updated
                                remaining.sort(key=lambda item: item.get("recommendation_score", 0), reverse=True)
                            else:
                                remaining.pop(selected)
                            state["events"] = remaining
                            st.rerun()
        with st.container():
            with st.expander(t("Create a manual candidate"), expanded=False):
                st.caption(t("Enter a title and angle. Source posts are optional."))
                if state.get("topic"):
                    st.caption(t("The confirmed workflow topic stays unchanged while you add another candidate."))
                selectable = {f"{post['id']} · {post['text'][:65]}": post["id"] for post in posts}
                labels = st.multiselect(t("Source posts (optional)"), list(selectable), key=f"evidence-pick-{game}") if selectable else []
                marked = {selectable[label] for label in labels}
                manual_title = st.text_input(t("Candidate title"), key=f"human-title-{game}")
                manual_angle = st.text_input(t("Angle"), key=f"human-angle-{game}")
                if st.button(t("Add manual candidate"), key=f"human-add-{game}",
                             disabled=not (manual_title.strip() and manual_angle.strip())):
                    if state.get("event_window") != age or state.get("event_revision") != HOT_TOPIC_REVISION:
                        state["events"] = []
                    state["event_window"] = age
                    state["event_revision"] = HOT_TOPIC_REVISION
                    state.setdefault("events", []).append({
                        "title": manual_title.strip(), "angle": manual_angle.strip(),
                        "demand": "Manual candidate, pending review", "sentiment": "Manual candidate, pending review",
                        "method": "manual", "evidence": [
                            {**post, "quote": post["text"]} for post in posts if post["id"] in marked],
                    })
                    st.rerun()
        if state.get("topic"):
            st.success(t("Approved topic · {title}", title=localized_event_title(state["topic"])))
    with health_tab:
        with st.container(key="data-health"):
            st.subheader(t("Data health"), anchor=False)
            st.caption(t("Runtime version · {version}", version=HOT_TOPIC_REVISION))
            automatic_sources = {post["source"] for post in posts if post["origin"] == "automatic"}
            language_names = {"ja": "Japanese", "en": "English", "zh": "Chinese", "zh-cn": "Chinese",
                              "zh-tw": "Chinese", "zh-hans": "Chinese", "zh-hant": "Chinese"}
            source_languages = {}
            for post in posts:
                primary_lang = post["lang"].split(",", 1)[0].strip().lower()
                primary_lang = primary_lang.split("-", 1)[0]
                language_label = language_names.get(primary_lang, "Unidentified" if primary_lang.startswith("und") or not primary_lang else "Other")
                source_languages.setdefault(post["source"], Counter())[language_label] += 1
            if source_languages:
                st.caption(t("Language distribution by source · {distribution}", distribution=" · ".join(
                    f"{source}: " + ", ".join(f"{count} {t(lang)}" for lang, count in sorted(langs.items()))
                    for source, langs in sorted(source_languages.items()))))
                st.caption(t("Unidentified language includes short text, emoji-only posts and uncertain language detection. Percentages use all captured posts in the selected window."))
            with st.container(key="trend-metrics"):
                metrics = st.columns(3)
                metrics[0].metric(t("Captured posts in window"), coverage["total"])
                metrics[1].metric(t("Automatic sources in sample"), len(automatic_sources))
                top = counts.most_common(1)
                metrics[2].metric(t("Largest language share"), f"{t(language_names.get(top[0][0], top[0][0]))} {top[0][1]/len(posts):.0%}" if top else "—")
            if posts:
                st.caption(t("Language shares") + " · " + " / ".join(f"{t(language_names[code])} {counts[code]/len(posts):.1%}" for code in ("ja", "en", "zh")))
                st.caption(t("Source shares") + " · " + " / ".join(f"{src} {n/len(posts):.1%}" for src,n in Counter(pst["source"] for pst in posts).most_common()))
            if coverage["total"]:
                first, last = (p.utc(coverage[key]).astimezone(p.BEIJING).strftime("%Y-%m-%d %H:%M")
                               for key in ("earliest", "latest"))
                st.caption(t("Full window · {first} to {last} · {total} posts", first=first, last=last, total=len(posts)))
            else:
                st.caption(t("No captured posts fall within this window."))
            with st.expander(t("Collection status and timestamps"), expanded=bool(result or state.get("youtube_probe"))):
                if st.button(t("Test YouTube connection"), key=f"youtube-probe-{game}"):
                    with st.spinner(t("Testing access to public YouTube comments")):
                        state["youtube_probe"] = p.probe_youtube(game)
                if probe := state.get("youtube_probe"):
                    if probe["detail"]:
                        st.warning(t("YouTube connection check failed · {reason}", reason=t(probe["detail"])))
                    else:
                        st.success(t("Connected to YouTube · {count} comments returned. The probe did not save comments.",
                                     count=probe["count"]))
                if result:
                    st.dataframe([{"Source": source, "Status": t(status), "Received": count, "Details": t(details)}
                                  for source, status, count, details in result],
                                 hide_index=True, column_config=labels_for("Source", "Status", "Received", "Details"))
                if history:
                    st.dataframe(history[:20], hide_index=True, column_config=labels_for("source", "status", "count", "time"))
            with st.expander(t("Data quality and hourly counts")):
                quality = summarize(game)
                st.caption(t("Times are in Beijing. Counts reflect captured posts. The current hour is partial; zero indicates no captured posts."
                           "The primary platform language tag is used. Promotional flags are heuristic. Bot labels are unavailable."))
                st.dataframe([{
                    "Source": row["platform"],
                    "Priority": t("Primary candidate") if row["platform"] in p.SOURCES["primary_candidates"] else t("Supplemental"),
                    "Status": t(row["status"]), "Total samples": row["total"],
                    "Languages": ", ".join(f"{t(language_names.get(code, 'Unidentified' if code.startswith('und') else 'Other'))} {count}" for code, count in row["language_labels"].items()), "Suspected promotion / total": (
                        f"{row['suspected_promotion']}/{row['total']}" if row["total"] else "—"),
                    "In-batch duplicates / received": (
                        f"{row['batch_duplicates']}/{row['last_batch_received']}"
                        if row["batch_duplicates"] is not None and row["last_batch_received"] else "—"),
                    "Instance": ", ".join(row["instances"]),
                } for row in quality], hide_index=True,
                    column_config=labels_for("Source", "Priority", "Status", "Total samples", "Languages",
                                             "Suspected promotion / total", "In-batch duplicates / received", "Instance"))
                hour = t("Hour")
                hour_rows = [{hour: slot, **{row["platform"]: row["per_hour"][slot] for row in quality}}
                             for slot in quality[0]["per_hour"]]
                available = [row["platform"] for row in quality if row["total"]]
                if available:
                    series_colors = ["#315F9E", "#B45309", "#047857", "#9333EA"]
                    st.line_chart([{key: row[key] for key in [hour, *available]} for row in hour_rows],
                                  x=hour, y=available, color=series_colors[:len(available)])
                with st.expander(t("Hourly data table")):
                    st.dataframe(hour_rows, hide_index=True)
            if posts:
                if excluded_posts:
                    st.caption(t("Relevance filter · {kept} posts retained and {excluded} excluded from topic analysis; source records remain available below.",
                                 kept=len(analysis_posts), excluded=len(excluded_posts)))
                with st.expander(t("Source evidence and rules baseline")):
                    page = int(st.number_input(t("Source page (100 posts)"), min_value=1, max_value=max(1,(len(posts)+99)//100), value=1, key=f"source-page-{game}-{age}-{len(posts)}"))
                    st.dataframe([{k: row[k] for k in ("id", "source", "lang", "published", "text", "url")}
                                  | {"instance": row["instance"], "likes": row.get("likes"),
                                     "reposts": row.get("reposts"), "replies": row.get("replies")}
                                  for row in posts[(page-1)*100:page*100]], hide_index=True,
                                 column_config={**labels_for("id", "source", "lang", "published", "text", "instance"),
                                                **labels_for("likes", "reposts", "replies"),
                                                "url": st.column_config.LinkColumn(t("Original post"))})
                    if st.checkbox(t("Compare near-duplicate texts")):
                        groups = p.baseline(analysis_posts)
                        st.write(t("The rules baseline produced {total} groups and merged {merged} groups.",
                                   total=len(groups), merged=sum(len(group) > 1 for group in groups)))
                        st.json([group for group in groups if len(group) > 1])
        with st.expander(t("Processing times")):
            for phase, seconds in (timings | state.get("phase_times", {})).items():
                st.write(f"{t(phase)} · {seconds:.2f} s")
        if events:
            with st.expander(t("How candidates are ordered")):
                st.caption(t("Ranking prioritizes distinct discussion across accounts. Identical text after removing links, tags and punctuation counts once. Gameplay, updates and story lead among topics with similar coverage."))
                st.caption(t("A hot topic in this sample requires three independent accounts with distinct discussion and a supporting post with at least 50 observed interactions in its platform's top 10%, among at least five measured posts."))
                if p.GAMES[game].get("version_topics"):
                    version_topics = set(p.GAMES[game].get("version_topics", {}))
                    coverage_rows = {name: [0, 0, set(), 0] for name in version_topics}
                    for post in analysis_posts:
                        body = {key[0] for key in p.matching_families(post)}
                        title = {key[0] for key in p.matching_families(post, "video_title")}
                        for name in body.intersection(coverage_rows):
                            row = coverage_rows[name]
                            row[0] += 1
                            if post.get("author_id"):
                                row[2].add((post["source"], post.get("instance"), post["author_id"]))
                            row[3] = max(row[3], p.engagement_score(post) or 0)
                        for name in (title - body).intersection(coverage_rows):
                            coverage_rows[name][1] += 1
                    for name, (direct, context, authors, peak) in sorted(coverage_rows.items()):
                        st.caption(t("{name} · {direct} direct posts · {authors} accounts · {context} title-only links · peak observed interactions {peak}",
                                     name=t(name), direct=direct, authors=len(authors), context=context, peak=peak))
                if events[0].get("group_audit"):
                    st.caption(t("Grouping audit · {before} candidates, {after} event families, {pairs}/{total} pairs grouped together", **events[0]["group_audit"]))
                automatic = [item for item in events if "distribution" in item]
                if automatic:
                    counts = Counter(p.selection_group(item) for item in automatic)
                    st.caption(t("Showing {shown} of {total} candidates · {main} recommended · {insight} community insights",
                                 shown=len(automatic), total=automatic[0]["distribution"]["events"], main=counts["Recommended"],
                                 insight=counts["Community insight"]))

elif node == "hooks":
    topic = state.get("topic")
    if topic:
        hook_topic = hook_event_with_official_sources(game, topic)
        state["hook_topic"] = hook_topic
        with st.container(key="default-hook", border=True):
            st.subheader(t("Opening hook"))
            import genshin_hook_forms as promo_direction
            zh = st.session_state.get("interface-language", "zh") == "zh"
            scope = f"promo-{game}-{sha(topic['title'].encode())[:12]}"
            direction = "character" if game == "genshin" else "posts"
            st.caption(localized_event_title(topic))
            if direction != "posts":
                promo_direction.panel(game, topic, state, direction, zh, scope+direction)
            else:
                st.caption("热点用于选题，开场展示可实录的玩法。事实性描述仍需来源支持。"
                           if st.session_state.get("interface-language", "zh") == "zh" else
                           "Trends guide topic selection. Open with filmable gameplay and support factual claims with sources.")
                kind = st.selectbox(t("Topic type"), list(TYPE_LABELS),
                                    index=list(TYPE_LABELS).index(infer_type(topic)),
                                    format_func=lambda item: t(TYPE_LABELS[item]), key=f"hook-type-{game}")
                hook_topic_key = sha(json.dumps({"game": game, "title": topic.get("title"),
                                                 "evidence_ids": [row.get("id") for row in hook_topic.get("evidence", [])]},
                                                sort_keys=True, ensure_ascii=False).encode())
                if (state.get("hook_options_type") != kind or state.get("hook_options_topic") != hook_topic_key
                        or state.get("hook_schema_revision") != "mechanisms-v4"):
                    state.pop("hook_options", None)
                    state.pop("hook_diagnostics", None)
                    state.pop("chosen_hook", None)
                    state.pop("hook_revisions", None)
                    state["hook_options_type"] = kind
                    state["hook_options_topic"] = hook_topic_key
                    state["hook_schema_revision"] = "mechanisms-v4"
                st.caption(t("Available mechanisms: {names}", names=" · ".join(
                    HOOK_MECHANISMS[ident]["label_zh"] for ident in MECHANISMS_BY_TYPE[kind])))
                eligible = topic_type_eligible(hook_topic, kind)
                if not eligible:
                    st.warning(t("This topic has no cited banner or pull decision. Choose another topic type or add direct evidence."))
                regenerate = st.button(t("Generate evidence-based hooks"), type="primary",
                                       key=f"generate-hooks-{game}", disabled=not eligible)
                from solo_opening import solo_openings
                defaults = (solo_openings(hook_topic, kind) if game != "genshin" else []) or default_hooks(
                    game, hook_topic, kind)
                generation_key = f"{hook_topic_key}:{kind}:mechanisms-v4"
                if eligible and (regenerate or state.get("hook_autogenerated_key") != generation_key):
                    state["hook_autogenerated_key"] = generation_key
                    try:
                        hook_diagnostics = []
                        with st.spinner(t("Finding specific hook angles in the cited sources")):
                            state["hook_options"] = step(state, "Hook writer", lambda: generate_hooks(
                                game, hook_topic, kind, diagnostics=hook_diagnostics))
                        state["hook_diagnostics"] = hook_diagnostics
                        state["hook_options_type"] = kind
                        state["hook_options_topic"] = hook_topic_key
                        state["hook_schema_revision"] = "mechanisms-v4"
                        state.pop("chosen_hook", None)
                        state.pop("hook_revisions", None)
                        if not state["hook_options"] and not defaults:
                            st.warning(t("No source-specific hook passed. Add a concrete scene, character action, reward, or player question to the source material."))
                    except ValueError as exc:
                        if str(exc) in {"No opening passed the independent evidence check",
                                        "No hook passed evidence, English, and length checks"}:
                            st.warning(t("No source-specific hook passed. Add a concrete scene, character action, reward, or player question to the source material."))
                        else:
                            report_error(exc)
                    except (KeyError, TypeError, AttributeError, OSError, TimeoutExpired) as exc:
                        report_error(exc)
                if state.get("hook_diagnostics"):
                    with st.expander(t("Why some hook approaches were rejected")):
                        for item in state["hook_diagnostics"]:
                            label = HOOK_MECHANISMS.get(item["pattern_id"], {}).get("label_zh", item["pattern_id"])
                            stage = {"source": t("Missing source detail"), "format": t("Generation format failed"),
                                     "claim": t("Unsupported claim"), "review": t("Independent review rejected")}
                            st.write(f"**{label}** · {stage.get(item['stage'], item['stage'])}：{item['reason']}")
                generated = [row for row in state.get("hook_options", [])
                             if all(row.get(field) for field in ("on_screen_text_zh", "voiceover_zh", "first_shot_zh"))]
                options = [*generated, *defaults]
                if not options:
                    st.info(t("Add a source naming a specific character action, scene, change, or reward, then retry."))
                if options:
                    selected_hook = (st.radio(t("Choose an opening"), range(len(options)),
                                              format_func=lambda i: options[i].get("structure_label") or options[i]["on_screen_text"],
                                              key=f"selected-hook-{game}-{kind}-{sha(topic['title'].encode())[:8]}")
                                     if len(options) > 1 else 0)
                    proposal = options[selected_hook]
                    proposal = state.get("hook_revisions", {}).get(selected_hook, proposal)
                    if proposal.get("source_kind") == "editorial_default":
                        st.caption(t("Editorial draft · source IDs identify the topic; they do not verify every hook claim"))
                    elif proposal.get("source_kind") == "editorial_official":
                        st.caption(t("Draft based on the cited official announcement; confirm the in-game screen before filming."))
                    st.markdown(f"**{t('On-screen text')}** · {proposal['on_screen_text']}")
                    if st.session_state.get("interface-language") == "zh" and proposal.get("on_screen_text_zh"):
                        st.caption(t("Chinese translation · {text}", text=proposal["on_screen_text_zh"]))
                    st.markdown(f"**{t('First line')}** · {proposal['voiceover']}")
                    if st.session_state.get("interface-language") == "zh" and proposal.get("voiceover_zh"):
                        st.caption(t("Chinese translation · {text}", text=proposal["voiceover_zh"]))
                    st.markdown(f"**{t('First shot')}** · {t(proposal['first_shot'])}")
                    if st.session_state.get("interface-language") == "zh" and proposal.get("first_shot_zh"):
                        st.caption(t("Chinese translation · {text}", text=proposal["first_shot_zh"]))
                    st.caption(t("Source post IDs: {ids}", ids=", ".join(map(str, proposal["evidence_ids"]))))
                    with st.expander(t("Cited source excerpts")):
                        matching = [row for row in hook_topic.get("evidence", [])
                                    if row.get("id") in proposal.get("evidence_ids", [])]
                        for row in matching:
                            excerpt = str(row.get("quote") or row.get("text") or "").strip()
                            if excerpt:
                                source_label = t("Official announcement") if row.get("source_type") == "official" else t("Player post")
                                st.write(f"**{source_label} #{row['id']}** · {excerpt[:350]}")
                                if row.get("translation_zh") and st.session_state.get("interface-language") == "zh":
                                    st.caption(t("Chinese translation · {text}", text=row["translation_zh"]))
                            if row.get("url"):
                                st.link_button(t("Open original post"), row["url"], key=f"hook-source-{game}-{row['id']}")
                    with st.expander(t("Edit this opening or change its phrasing")):
                        with st.form(key=f"edit-hook-{game}-{kind}-{selected_hook}-{state.get('hook_edit_version', 0)}"):
                            edited_screen = st.text_input(t("On-screen text"), value=proposal["on_screen_text"])
                            edited_voice = st.text_input(t("First line"), value=proposal["voiceover"])
                            edited_shot = st.text_input(t("First shot"), value=proposal["first_shot"])
                            style_request = st.text_input(t("Change the phrasing (optional)"),
                                                          placeholder=t("More conversational; avoid a question"))
                            apply_edit = st.form_submit_button(t("Check and save edits"))
                            rephrase = st.form_submit_button(t("Rephrase with evidence"))
                        if apply_edit or rephrase:
                            try:
                                if rephrase and not style_request.strip():
                                    raise ValueError("Describe how you want the opening rephrased")
                                editing_base = {**proposal, "on_screen_text": edited_screen,
                                                "voiceover": edited_voice, "first_shot": edited_shot}
                                revised = step(state, "Hook editor", lambda: revise_hook(
                                    hook_topic, editing_base, style=style_request.strip() if rephrase else None,
                                    on_screen_text=edited_screen, voiceover=edited_voice, first_shot=edited_shot))
                                state.setdefault("hook_revisions", {})[selected_hook] = revised
                                state["hook_edit_version"] = state.get("hook_edit_version", 0) + 1
                                st.rerun()
                            except (ValueError, KeyError, TypeError, AttributeError, OSError, TimeoutExpired) as exc:
                                report_error(exc)
                    if st.button(t("Use this hook and open Script Writer"), type="primary", key=f"choose-hook-{game}"):
                        state["chosen_hook"] = proposal
                        st.session_state["workflow_node"] = "writer"
                        st.rerun()
    st.subheader(t("Analyze a reference video"))
    files = st.file_uploader(t("Reference videos for analysis"), type=["mp4", "mov", "mkv", "webm"],
                             accept_multiple_files=True, key=f"reference-{game}")
    if not files:
        st.caption(t("No hook reference video has been uploaded manually. You can choose a default hook above and continue."))
    st.caption(t("Up to five clips, 200 MB each and 500 MB per batch. The opening is sampled closely and the first 180 seconds are scanned for pacing."))
    st.caption(t("Upload only videos you have permission to analyze. A clip alone does not verify benchmark performance."))
    st.caption(t("Sampled frames and opening audio may be sent to the model provider."))
    valid_batch = len(files) <= 5 and sum(file.size for file in files) <= MAX_BATCH_BYTES
    valid_batch = valid_batch and all(0 < file.size <= MAX_REFERENCE_BYTES for file in files)
    if files and not valid_batch:
        st.warning(t("Choose up to five clips within the per-file and batch size limits."))
    references_to_analyze = []
    if valid_batch:
        for index, file in enumerate(files):
            link = st.text_input(t("Original URL for {filename} (optional)", filename=file.name),
                                 key=f"reference-url-{game}-{index}-{file.name}-{file.size}").strip()
            parsed = urlparse(link)
            if link and (parsed.scheme != "https" or not parsed.hostname):
                st.warning(t("Use an HTTPS source link for {filename}.", filename=file.name))
                valid_batch = False
            views = st.number_input(t("Views for {filename} (optional)", filename=file.name), min_value=0,
                                    value=0, key=f"reference-views-{game}-{index}-{file.name}")
            average = st.number_input(t("Account average views (optional)"), min_value=0,
                                      value=0, key=f"reference-average-{game}-{index}-{file.name}")
            references_to_analyze.append((file, link, views or None, average or None))
    if st.button(t("Analyze hook, pacing, and captions"), type="primary", icon=":material/auto_awesome:", key=f"inspect-{game}",
                 disabled=not files or not valid_batch):
        library = state.setdefault("reference_library", {})
        for file, link, views, average in references_to_analyze:
            content = file.getvalue()
            signature = (sha(content), file.name, link, views, average)
            try:
                breakdown = library.get(signature)
                if breakdown is None:
                    with st.spinner(t("Analyzing {filename}", filename=file.name)):
                        breakdown = step(state, "Reference analysis agent",
                                         lambda: inspect_reference(content, file.name, link, views, average))
                library.pop(signature, None)
                library[signature] = breakdown
                if len(library) > 5:
                    library.pop(next(iter(library)))
            except (ValueError, KeyError, TypeError, AttributeError, OSError, TimeoutExpired) as exc:
                st.caption(file.name)
                report_error(exc)

    references = list(state.get("reference_library", {}).values())
    if references:
        selected_reference = st.selectbox(t("Analyzed reference"), range(len(references)),
                                          index=len(references) - 1,
                                          format_func=lambda index: references[index]["reference"],
                                          key=f"analyzed-reference-{game}")
        report = references[selected_reference]
        for label, key in (("First three seconds", "hook"), ("Narrative pacing", "pace"), ("Caption style", "captions")):
            row = report[key]
            st.markdown(f"**{t(label)}** {row['observation']}")
            st.caption(t("Evidence frames {frames}", frames=", ".join(f"{time:.2f}s" for time in row["seconds"])))
        st.caption(t("Technique to reuse {technique}", technique=report["transfer"]))
        st.caption(t("Analysis limits {limits}. Reference performance has not been verified.",
                     limits=report["limitations"]))
        if report.get("performance_verified"):
            st.caption(t("Supplied views versus account average: {views} / {average}. These figures are user supplied and unverified.",
                         views=report["views"], average=report["account_average"]))
        if report["opening_audio"]["text"]:
            st.caption(t("Opening transcript {text}", text=report["opening_audio"]["text"]))
        else:
            st.caption(t(report["opening_audio"]["status"]))
    if references:
        st.caption(t("{count} analyzed reference clips in this session.", count=len(references)))
        if st.button(t("Clear analyzed references"), key=f"clear-references-{game}"):
            state.pop("reference_library", None)
            st.rerun()

else:
    topic = state.get("topic")
    if not topic:
        st.info(t("Approve a topic in Trend Analyst first."))
        st.stop()
    st.caption(localized_event_title(topic))

if node == "writer":
    if game == "genshin" and not state.get("legacy_solo_removed"):
        legacy = (state.get("draft") or {}).get("hook_preset") or {}
        if legacy.get("pattern_id") == "character-action-showcase":
            remember_storyboard(state)
            for key in ("draft", "ai_draft", "before", "preview", "visual_matches"):
                state.pop(key, None)
            if (state.get("chosen_hook") or {}).get("pattern_id") == "character-action-showcase":
                state.pop("chosen_hook", None)
            state["legacy_solo_removed"] = True
            save_project(project_id, game, state, "writer")
    references = list(state.get("reference_library", {}).values())
    preset = selected_preset(game, references, True, selected=state.get("chosen_hook"))
    if game == "genshin" and preset:
        import genshin_hook_forms as promo_direction
        if preset.get("pattern_id") == "creator-promo" and state.get("draft"):
            previous = (state.get("ai_draft") or state["draft"]).get("hook_preset") or {}
            if any(previous.get(k) != preset.get(k) for k in ("voiceover", "on_screen_text", "first_shot")):
                promo_direction.archive_other_opening(state, preset)
        if promo_direction.reaction_hook(preset):
            state.pop("chosen_hook", None)
            st.warning("已停用旧的玩家反应开场。请到「钩子拆解」重新选择，或直接按素材生成。"
                       if st.session_state.get("interface-language", "zh") == "zh" else
                       "Player reaction opening disabled. Choose a new hook or generate from footage.")
            preset = None
    if game == "genshin" and preset and preset.get("pattern_id") != "creator-promo":
        preset = None
        state.pop("chosen_hook", None)
    # Sessions can retain the older announcement-style built-in hook after a deploy.
    if (preset and preset.get("pattern_id") == "official-christmas-map"
            and preset.get("voiceover") in {"This Christmas map just opened.",
                                            "Come explore this Christmas map."}):
        current_event = state.get("hook_topic") or topic
        replacement = next((row for row in default_hooks(game, current_event, "reward")
                            if row["pattern_id"] == "official-christmas-map"), None)
        if replacement:
            preset = replacement
            state["chosen_hook"] = replacement
    if preset:
        st.caption(t("Opening template · {title}", title=t(preset["title"])))
    elif references:
        st.caption(t("Opening method · Analyzed references"))
    creative = (preset or {}).get("pattern_id") == "creator-promo"
    if game == "genshin" or creative:
        import genshin_hook_forms as promo_direction
    creative_text = ""
    if game == "genshin":
        creative_text = st.text_area(
            "创意提示词和可拍素材" if st.session_state.get("interface-language", "zh") == "zh"
            else "Creative direction and available footage",
            value=state.get("creator_prompt", ""), key=f"creator-prompt-{game}",
            placeholder="写下想展示的画面、风格和拍摄限制；分镜会按这些内容生成。" if
            st.session_state.get("interface-language", "zh") == "zh" else
            "Describe the visuals, style, and filming constraints for this storyboard.")
    if creative:
        if game == "genshin":
            zh_writer = st.session_state.get("interface-language", "zh") == "zh"
            st.subheader("第一幕 · 已选钩子" if zh_writer else "Shot 1 · Selected hook")
            for label, field in zip(("旁白", "字幕", "画面") if zh_writer else
                                    ("Voice", "Caption", "Visual"), ("voiceover", "on_screen_text", "first_shot")):
                st.write(f"{label} · {preset.get(field, '')}")
            if not state.get("draft"):
                st.info("第一幕已选定，点击下方按钮生成完整分镜。" if zh_writer else
                        "Opening selected. Generate the full storyboard below.")
        else:
            st.caption(preset["first_shot"])
        st.caption(preset["brief"]["footage"])
    if game != "genshin" and not preset and not creative_text.strip():
        st.info(t("Select an evidence-based opening in Hook Analyst first."))
    if game == "genshin" and not creative_text.strip():
        st.info("请填写创意提示词后生成分镜。" if st.session_state.get("interface-language", "zh") == "zh"
                else "Enter a creative brief to generate this storyboard.")
    if st.button(t("Generate storyboard and run checks"), type="primary", icon=":material/auto_awesome:",
                 key=f"draft-{game}", disabled=(not preset and not creative_text.strip()) or
                 (game == "genshin" and not creative_text.strip())):
        state["draft_is_previous"] = True
        generation_stage = "preparing project"
        try:
            if game == "genshin":
                state["creator_prompt"] = creative_text.strip()
            remember_storyboard(state)
            save_project(project_id, game, state, "writer")
            generation_stage = "writing and reviewing storyboard"
            with st.spinner(t("Generating the English storyboard")):
                draft = step(state, "Writer and script review agents",
                             lambda: promo_direction.build(topic, preset or {}, creative_text) if
                             game == "genshin" and creative_text.strip() else
                             promo_direction.build(topic, preset) if creative else
                             v.draft(state.get("hook_topic") or topic, references, [], hook_preset=preset))
            generation_stage = "saving storyboard"
            state.update(draft=draft, revision=state.get("revision", 0) + 1, voices={})
            state["draft_is_previous"] = False
            state["ai_draft"] = copy.deepcopy(draft)
            for key in ("rough", "before", "preview", "visual_matches"):
                state.pop(key, None)
        except (ValueError, KeyError, TypeError, AttributeError, OSError, TimeoutExpired) as exc:
            logging.exception("Storyboard generation failed during %s", generation_stage)
            if game == "genshin" and isinstance(exc, TypeError):
                st.error(f"Storyboard generation failed during {generation_stage} (TypeError).")
            else:
                report_error(exc)
    draft = state.get("draft")
    if draft:
        with st.form(f"writer-feedback-{game}-{state.get('revision', 0)}"):
            writer_feedback = st.text_area(
                "修改意见（基于当前分镜）" if st.session_state.get("interface-language", "zh") == "zh"
                else "Revision feedback for this storyboard",
                placeholder="说出要调整的地方；未提到的镜头会尽量保留。" if
                st.session_state.get("interface-language", "zh") == "zh" else
                "Describe the changes you want; other shots will be kept as close as possible.")
            revise_from_writer = st.form_submit_button(
                "按修改意见重新生成分镜" if st.session_state.get("interface-language", "zh") == "zh"
                else "Regenerate storyboard from feedback", type="primary")
        if revise_from_writer:
            if not writer_feedback.strip():
                st.warning("请先填写修改意见。" if st.session_state.get("interface-language", "zh") == "zh"
                           else "Enter revision feedback first.")
            else:
                try:
                    remember_storyboard(state)
                    save_project(project_id, game, state, "writer")
                    with st.spinner("正在按意见修改分镜" if st.session_state.get("interface-language", "zh") == "zh"
                                    else "Revising the storyboard"):
                        revised = step(state, "Human script revision review", lambda:
                            v.regenerate_from_description(draft, state.get("hook_topic") or topic,
                                                          draft["scenes"], writer_feedback))
                    state.setdefault("ai_draft", copy.deepcopy(draft))
                    state["draft"] = revised
                    state["revision"] = state.get("revision", 0) + 1
                    for item in ("rough", "before", "preview", "visual_matches"):
                        state.pop(item, None)
                    save_project(project_id, game, state, "writer")
                    st.rerun()
                except (ValueError, KeyError, TypeError, AttributeError, OSError, TimeoutExpired) as exc:
                    report_error(exc)
        st.caption(t("This storyboard is saved under the current project link. Open Saved project and storyboard versions to restore an earlier draft or download a backup."))
        if state.get("draft_is_previous"):
            st.info(t("Generation failed; the storyboard below is the previous draft."))
        if draft.get("blocked"):
            st.warning(t("This draft needs revision before filming or export."))
            for note in draft.get("review_notes") or draft.get("warnings", []):
                st.caption(note)
        last_edit = st.session_state.get(f"last-edit-{game}")
        if (last_edit and last_edit[:2] == (project_id, state.get("revision"))
                and last_edit[3] == draft["scenes"]):
            previous = {shot["scene"]: shot for shot in last_edit[2]}
            changes = [(previous[shot["scene"]], shot) for shot in draft["scenes"]
                       if shot["scene"] in previous and any(
                           previous[shot["scene"]].get(field) != shot.get(field)
                           for field in ("seconds", "narration", "subtitle", "visual"))]
            if changes:
                st.success(t("Storyboard saved. Check the changes below before opening script review."))
            else:
                st.info(t("Saved. No changes to shot length, narration, captions or visuals."))
            changes.sort(key=lambda pair: pair[0]["seconds"] == pair[1]["seconds"])
            for old, new in changes:
                before, after = [v.subtitle_sentences(shot["narration"], shot["seconds"])
                                 for shot in (old, new)]
                with st.container(border=True):
                    st.markdown("**" + t("Shot {id} · {a:g}s → {b:g}s · Sentences: {n} → {m}",
                                         id=new["scene"], a=float(old["seconds"]), b=float(new["seconds"]),
                                         n=len(before), m=len(after)) + "**")
                    for col, label, parts in zip(st.columns(2), ("Before edit", "After edit"), (before, after)):
                        col.caption(t(label))
                        for number, (_, _, line) in enumerate(parts, 1):
                            col.text(f"{number}. {line}")
                    if new["narration"] == old["narration"]:
                        st.caption(t("Narration unchanged."))
                    if any(old[k] != new[k] for k in ("subtitle", "visual")):
                        with st.expander(t("Compare captions and visuals")):
                            for col, shot in zip(st.columns(2), (old, new)):
                                col.text(shot["subtitle"])
                                col.text(shot["visual"])
        if state.get("ai_draft") and state["ai_draft"]["scenes"] != draft["scenes"]:
            with st.expander(t("Compare AI first draft")):
                st.dataframe([{"Shot": scene["scene"], "Narration": scene["narration"],
                               "Captions": scene["subtitle"], "What to film or find": scene["visual"]}
                              for scene in state["ai_draft"]["scenes"]], hide_index=True,
                             column_config=labels_for("Shot", "Narration", "Captions", "What to film or find"))
        st.dataframe([{"Shot": s["scene"], "Length (s)": s["seconds"], "Narration": s["narration"],
                       "Captions": s["subtitle"], "What to film or find": s["visual"],
                       "Intended effect": s.get("purpose", ""), "Evidence": s["evidence_ids"],
                       "Reference structure": s.get("structure_ids", [])}
                      for s in draft["scenes"]], hide_index=True,
                     column_config=labels_for("Shot", "Length (s)", "Narration", "Captions",
                                              "What to film or find", "Intended effect", "Evidence",
                                              "Reference structure"))
        if st.toggle(t("View Chinese translation"), key=f"storyboard-translation-{game}"):
            translation_key = sha(json.dumps(
                [{key: scene.get(key) for key in ("scene", "narration", "subtitle", "visual", "purpose")}
                 for scene in draft["scenes"]], ensure_ascii=False, sort_keys=True).encode())
            if state.get("storyboard_translation_key") != translation_key:
                try:
                    with st.spinner(t("Translating the storyboard")):
                        state["storyboard_translation"] = translate_scenes(draft["scenes"])
                    state["storyboard_translation_key"] = translation_key
                except (ValueError, KeyError, TypeError, AttributeError, OSError, TimeoutExpired) as exc:
                    report_error(exc)
            translated = state.get("storyboard_translation") if state.get("storyboard_translation_key") == translation_key else None
            if translated:
                st.caption(t("Machine translation for review only; the English script is used for production."))
                if any(str(value).startswith("未译（原文）：") for row in translated.values()
                       for value in row.values()):
                    st.warning(t("Some fields could not be translated and show the English original."))
                st.dataframe([{"Shot": scene["scene"], "Chinese narration": translated[scene["scene"]]["narration_zh"],
                               "Chinese captions": translated[scene["scene"]]["subtitle_zh"],
                               "Chinese visual direction": translated[scene["scene"]]["visual_zh"],
                               "Chinese intended effect": translated[scene["scene"]].get("purpose_zh", "")}
                              for scene in draft["scenes"]], hide_index=True,
                             column_config=labels_for("Shot", "Chinese narration", "Chinese captions",
                                                      "Chinese visual direction", "Chinese intended effect"))
        with st.expander(t("Edit the storyboard before filming")):
            import promo_timing
            if game == "genshin":
                timing_zh = st.session_state.get("interface-language", "zh") == "zh"
                st.markdown("**旁白节奏检查**" if timing_zh else "**Narration timing**")
                for shot in draft["scenes"]:
                    sec = float(shot["seconds"])
                    actual = len(v.subtitle_sentences(shot["narration"], sec))
                    target = promo_timing.beats(sec)
                    if actual != target:
                        st.caption(f"第{shot['scene']}镜 · {sec:g}秒 · 当前{actual}句 → 目标{target}句" if timing_zh
                                   else f"Shot {shot['scene']} · {sec:g}s · {actual} → {target} sentences")
            with st.form(f"timing-editor-{game}-{state.get('revision', 0)}"):
                edited_rows = st.data_editor(
                    [{key: scene[key] for key in ("scene", "seconds", "narration", "subtitle", "visual")}
                     for scene in draft["scenes"]], hide_index=True, num_rows="fixed",
                    disabled=["scene"], column_config=labels_for(
                        "scene", "seconds", "narration", "subtitle", "visual"),
                )
                revision_description = st.text_area(
                    t("Describe how to regenerate this storyboard"),
                    placeholder=t("Example: Make shot one 5 seconds. Give each 9-second shot three short spoken sentences."))
                st.caption(t("After changing seconds, save to rewrite narration and visuals for the new timing."))
                if game == "genshin":
                    st.caption("按约每 3 秒一句调整旁白和画面。6 秒 2 句，9 秒 3 句。"
                               if st.session_state.get("interface-language", "zh") == "zh"
                               else "About one sentence per 3 seconds, with matching visual beats.")
                save_label = t("Save edits and adapt narration")
                if game == "genshin":
                    save_label += ("（约 3 秒一句）" if st.session_state.get("interface-language", "zh") == "zh"
                                   else " (~3s per sentence)")
                save_revision = st.form_submit_button(save_label)
                regenerate_revision = st.form_submit_button(t("Regenerate from my description"), type="primary")
            if save_revision or regenerate_revision:
                try:
                    remember_storyboard(state)
                    save_project(project_id, game, state, "writer")
                    updated = [{**scene, **row} for scene, row in zip(copy.deepcopy(draft["scenes"]), edited_rows)]
                    duration_changed = any(float(old["seconds"]) != float(new["seconds"])
                                           for old, new in zip(draft["scenes"], updated))
                    timed_promo = game == "genshin"
                    if (timed_promo and not regenerate_revision and not revision_description.strip()
                            and (duration_changed or promo_timing.needs_timing(updated))):
                        execute_revision = lambda: promo_timing.adapt(
                            draft, state.get("hook_topic") or topic, updated)
                    elif regenerate_revision or duration_changed or (timed_promo and revision_description.strip()):
                        execute_revision = lambda: v.regenerate_from_description(
                            draft, state.get("hook_topic") or topic, updated, revision_description)
                    else:
                        execute_revision = lambda: v.review_human_revision(
                            draft, state.get("hook_topic") or topic, updated)
                    with st.spinner(t("Regenerating the storyboard and checking its evidence")):
                        revised = step(state, "Human script revision review", execute_revision)
                    state.setdefault("ai_draft", copy.deepcopy(draft))
                    state["draft"] = revised
                    state["revision"] = state.get("revision", 0) + 1
                    for key in ("rough", "before", "preview", "visual_matches"):
                        state.pop(key, None)
                    save_project(project_id, game, state, "writer")
                    st.session_state[f"last-edit-{game}"] = (
                        project_id, state["revision"], copy.deepcopy(draft["scenes"]),
                        copy.deepcopy(revised["scenes"]))
                    st.session_state["workflow_node"] = "writer"
                    st.rerun()
                except (ValueError, KeyError, TypeError, AttributeError, OSError, TimeoutExpired) as exc:
                    report_error(exc)
        if used := draft.get("hook_preset"):
            st.caption(t("Opening template used in this draft · {title}", title=t(used["title"])))
        elif not draft.get("breakdown"):
            st.caption(t("This draft proposes an original hook. No benchmark clip was analyzed for this draft."))
        st.button(t("Open script review"), key="go-to-review",
                  on_click=lambda: st.session_state.update(workflow_node="review"))

if node == "review" or node == "video":
    draft = state.get("draft")
    if not draft:
        st.info(t("Generate a storyboard in Script Writer first."))
    else:
        with st.expander(t("Reference analysis and script checks"), expanded=True):
            st.write(draft["title"])
            st.json(draft["breakdown"], expanded=False)
            st.write(draft["review_notes"])
            for warning in draft["warnings"]:
                st.warning(warning)
            if draft.get("agent_audit"):
                st.caption("下表是脚本生成与修改记录。‘详情’记录你提交的修改意见，不是视频画面或字幕。" if
                           st.session_state.get("interface-language", "zh") == "zh" else
                           "The table below is the generation and revision log. Details record editor feedback, not video frames or captions.")
                st.dataframe(draft["agent_audit"], hide_index=True,
                             column_config=labels_for("stage", "attempt", "status", "details"))
            if draft.get("review"):
                st.json(draft["review"], expanded=False)
        if draft.get("blocked"):
            st.error(t("Script review did not clear this draft. Review the findings and regenerate the storyboard."))
            st.stop()

        hook = draft["scenes"][0]
        st.markdown(f"**{t('Opening hook (first three seconds)')}**")
        st.write(hook["visual"], hook.get("purpose", ""))
        if used := draft.get("hook_preset"):
            st.caption(t("Opening template used in this draft · {title}", title=t(used["title"])))
        st.download_button(t("Download storyboard and recording brief"), shot_brief(draft, topic),
                           file_name="storyboard-and-recording-brief.md", mime="text/markdown")
        if node == "review":
            with st.form(f"review-rewrite-{game}-{state.get('revision', 0)}"):
                review_feedback = st.text_area("修改意见" if st.session_state.get("interface-language", "zh") == "zh"
                                               else "Revision feedback",
                                               placeholder="写下希望修改的旁白、画面或节奏。" if
                                               st.session_state.get("interface-language", "zh") == "zh" else
                                               "Describe what to improve in the storyboard.")
                rewrite_from_review = st.form_submit_button("按意见重新生成分镜" if
                    st.session_state.get("interface-language", "zh") == "zh" else
                    "Regenerate storyboard from feedback", type="primary")
            if rewrite_from_review and review_feedback.strip():
                try:
                    remember_storyboard(state)
                    save_project(project_id, game, state, "review")
                    with st.spinner("正在修改并质检分镜" if st.session_state.get("interface-language", "zh") == "zh"
                                    else "Revising and reviewing storyboard"):
                        revised = step(state, "Human script revision review", lambda:
                            v.regenerate_from_description(draft, state.get("hook_topic") or topic,
                                                          draft["scenes"], review_feedback))
                    state.setdefault("ai_draft", copy.deepcopy(draft))
                    state["draft"] = revised
                    state["revision"] = state.get("revision", 0) + 1
                    for item in ("rough", "before", "preview", "visual_matches"):
                        state.pop(item, None)
                    save_project(project_id, game, state, "review")
                    st.rerun()
                except (ValueError, KeyError, TypeError, AttributeError, OSError, TimeoutExpired) as exc:
                    report_error(exc)
            elif rewrite_from_review:
                st.warning("请先填写修改意见。" if st.session_state.get("interface-language", "zh") == "zh"
                           else "Enter revision feedback first.")
            st.info(t("Script checks are complete? Continue to Video Generator for media matching and rendering."))
            if st.button(t("Continue to Video Generator"), type="primary", key=f"go-to-video-{game}"):
                st.session_state["workflow_node"] = "video"
                save_project(project_id, game, state, "video")
                st.rerun()
            st.stop()
        st.subheader(t("2. Upload production footage"))
        st.caption(t("Film or source the shots above. Upload the original clips and keep their credits with the files."))
        st.info(t("Next: upload your gameplay clips, assign one clip to each shot, render a rough cut, then download the MP4."))
        import media_bin
        upload_source(game, "production", project=state)
        with st.expander(t("Manage the media library")):
            media_controls = st.container()
            show_media_library(game, allow_upload=False, project=state)
        items, listed_references, _ = records(game)
        items, trash = media_bin.split_media(items, state)
        library_clips = windows(items)
        assets = {}
        credits = {name: {key: clip[key] for key in ("source", "credit", "permission")}
                   for name, clip in library_clips.items()}
        available_references = {row["url"]: row["title"] for row in listed_references}
        try:
            for entry in read_catalog()["entries"]:
                if entry["game"] == game:
                    available_references.setdefault(entry["source_url"], entry["title"])
        except (ValueError, OSError):
            st.warning(t("The configured source manifest could not be read."))
        topic_terms = tokens(topic["title"] + " " + topic["angle"])
        linked = sorted(available_references.items(),
                        key=lambda row: len(topic_terms.intersection(tokens(row[1]))), reverse=True)
        if linked:
            with st.expander(t("Reference sources for this topic")):
                for url, title in linked[:5]:
                    st.link_button(title, url)
                st.caption(t("Reference links are kept separate from reusable files in the Media library."))
        st.subheader(t("3. Match footage and make a rough cut"))
        if not library_clips:
            st.info(t("Upload production footage to check the visual matches."))
        else:
            st.caption(t("You can assign clips manually in the Media column below; automatic matching is optional."))
        visual_scenes, visual_audit = state.get("visual_matches", (draft["scenes"], []))
        suggestions = copy.deepcopy(visual_scenes)
        if visual_audit:
            displayed_audit = [{**row, "Status": t(row["Status"]),
                                "Observation": t(row["Observation"])} for row in visual_audit]
            chosen_audit = st.data_editor(
                displayed_audit, hide_index=True, num_rows="fixed",
                disabled=["Shot", "Status", "Source start (s)", "Evidence (s)", "Observation"],
                column_config={**labels_for("Shot", "Status", "Source start (s)",
                                             "Evidence (s)", "Observation"),
                               "Asset": st.column_config.SelectboxColumn(
                                   t("Media"), options=["", *library_clips], required=False)},
                key=f"visual-audit-{game}-{state['revision']}")
            for scene, original, chosen in zip(suggestions, visual_audit, chosen_audit):
                selected_asset = chosen["Asset"]
                if selected_asset in library_clips and (selected_asset != original["Asset"] or not scene["asset"]):
                    scene["asset"] = selected_asset
                    scene["start"] = (original["Source start (s)"]
                                      if selected_asset == original["Asset"] and original["Source start (s)"] is not None
                                      else library_clips[selected_asset]["start"])
                elif not selected_asset:
                    scene["asset"] = ""
            if not any(row["Asset"] for row in visual_audit):
                st.info(t("Automatic matching found no verified shot. Your upload is still available: select its clip and start time in the rough-cut table below."))
        missing = [{"Shot": row["scene"], "Needed visual": row["visual"], "Duration (s)": row["seconds"]}
                   for row in suggestions if not row["asset"]]
        st.caption(t("Media selected for {matched} of {total} shots.",
                     matched=len(suggestions) - len(missing), total=len(suggestions)))
        if missing:
            st.dataframe(missing, hide_index=True, column_config=labels_for("Shot", "Needed visual", "Duration (s)"))
        if st.checkbox(t("Use original editorial cards for unmatched shots"), value=False, key=f"cards-{game}"):
            for name, image in make_cards(draft["scenes"], p.GAMES[game]["name"]).items():
                assets[name] = image
                credits[name] = {"source": "Original editorial graphic", "credit": "Game Marketing Agent",
                                 "permission": "Project-created graphic; no gameplay imagery"}
            for scene in suggestions:
                if not scene["asset"]:
                    scene["asset"] = f"Editorial card {scene['scene']}"
        if any(not row["asset"] for row in suggestions):
            st.caption(t("Select cleared media in the edit table to fill any gaps."))
        st.info(t("下一步：检查素材库并匹配到分镜，然后继续粗剪。"))
        if st.button(t("Check library footage against the storyboard"), type="primary",
                     icon=":material/search:", use_container_width=True,
                     key=f"visual-match-{game}",
                     disabled=not library_clips or bool(draft.get("blocked"))):
            try:
                with st.spinner(t("Checking timestamped source frames")):
                    state["visual_matches"] = step(state, "Visual matching",
                                                   lambda: match_visual(game, draft["scenes"], library_clips))
                st.rerun()
            except (ValueError, OSError, RuntimeError, KeyError, TypeError, TimeoutExpired) as exc:
                report_error(exc)
        initial = copy.deepcopy(state.get("before", suggestions))
        if state.get("before") and visual_audit:
            for row, original, chosen in zip(initial, visual_audit, chosen_audit):
                if chosen["Asset"] != original["Asset"] and (not chosen["Asset"] or chosen["Asset"] in library_clips):
                    row["asset"] = chosen["Asset"]
                    row["start"] = library_clips[chosen["Asset"]]["start"] if chosen["Asset"] else 0
        fields = ("scene", "order", "asset", "start", "seconds", "narration", "subtitle")
        label = "Review edit" if state.get("rough") else "Rough-cut timeline"
        st.markdown(f"**{t(label)}**")
        timeline_zh = st.session_state.get("interface-language", "zh") == "zh"
        st.caption("英文旁白控制配音和底部白字。清空顶部黄字只会隐藏黄字。"
                   if timeline_zh else "Narration controls voice and bottom captions. Clearing the yellow text hides only the top line.")
        edited = st.data_editor([{k: row[k] for k in fields} for row in initial],
                                disabled=["scene"], hide_index=True, num_rows="fixed",
                                column_config={**labels_for("scene", "order", "start", "seconds", "narration", "subtitle"),
                                               "subtitle": "顶部黄字（可留空）" if timeline_zh else "Top yellow text (optional)",
                                               "asset": st.column_config.SelectboxColumn(
                                    t("Media"), options=["", *credits], required=True)},
                                key=f"edit-{game}-{state['revision']}-{bool(state.get('rough'))}-{sha(json.dumps([row['asset'] for row in initial]).encode())[:10]}")
        current = [{**ref, **row} for ref, row in zip(initial, edited)]
        for row in current:
            for field in ("narration", "subtitle"):
                row[field] = (row[field] or "").strip()
        with media_controls:
            media_bin.panel(game, project_id, state, items, trash, current)
        held_tails = []
        timing_issues = []
        for row in current:
            name = row["asset"]
            if name not in library_clips:
                if name not in assets:
                    timing_issues.append(t("Shot {shot}: select media.", shot=row["scene"]))
                continue
            duration = float(library_clips[name]["duration"])
            length = float(row["seconds"])
            start = float(row["start"])
            if start < 0 or start >= duration:
                timing_issues.append(t("Shot {shot}: choose a start between 0 and {end:.2f}s.",
                                       shot=row["scene"], end=duration))
            elif start + length > duration + 0.05:
                held_tails.append(t("Shot {shot}: the final frame will hold for {extra:.2f}s; your {start:.2f}s start stays unchanged.",
                                    shot=row["scene"], extra=start + length - duration, start=start))
        if held_tails:
            st.info("\n\n".join(held_tails))
        if timing_issues:
            st.warning("\n\n".join(timing_issues))
        voice_provider = (os.getenv("CAPSTONE_VOICE_PROVIDER") or
                          os.getenv("CAPSTONE_TEXT_PROVIDER", "openai")).lower().strip()
        voice_options = ["stella", "tide"] if voice_provider == "deepseek" else ["shimmer", "nova", "alloy"]
        saved_voice = state.get("voice_choice")
        default_voice = "stella" if voice_provider == "deepseek" else "shimmer"
        voice_choice = st.selectbox(t("Narration voice"), voice_options,
                                    index=voice_options.index(saved_voice if saved_voice in voice_options else default_voice),
                                    format_func=lambda name: t({"shimmer": "Female voice · Shimmer",
                                                                "nova": "Female voice · Nova",
                                                                "alloy": "Voice · Alloy",
                                                                "stella": "Female voice · Stella",
                                                                "tide": "Male voice · Tide"}[name]),
                                    key=f"narration-voice-{game}")
        pace_options = [1.0, 1.15, 1.25, 1.4]
        pace_choice = st.select_slider(t("Narration speed"), options=pace_options,
                                       value=state.get("pace_choice", 1.25),
                                       key=f"narration-speed-{game}")
        state["voice_choice"], state["pace_choice"] = voice_choice, pace_choice
        music_file = st.file_uploader(t("Background music (optional)"),
                                      type=["mp3", "wav", "m4a", "aac", "ogg"],
                                      key=f"background-music-{game}")
        music_bytes = None
        if music_file is not None:
            if music_file.size > 20 * 1024 * 1024:
                st.warning(t("Background music must be 20 MB or less."))
            else:
                music_bytes = music_file.getvalue()
        music_volume = st.slider(t("Background music volume"), 0, 30, 14, 1,
                                 key=f"background-music-volume-{game}") / 100
        source_volume = st.slider("原视频音效音量" if st.session_state.get("interface-language", "zh") == "zh"
                                  else "Original clip audio volume", 0, 100, 35, 5,
                                  key=f"source-audio-volume-{game}") / 100
        st.caption(t("Use music you have permission to include. Leave this empty for voice only."))
        original_text = {row["scene"]: (row["narration"], row["subtitle"]) for row in draft["scenes"]}
        edited_text = {row["scene"]: (row["narration"], row["subtitle"]) for row in current}
        text_confirmed = True
        if edited_text != original_text:
            edit_id = sha(json.dumps(edited_text, ensure_ascii=True, sort_keys=True).encode())
            text_confirmed = st.checkbox(t("I checked the revised narration and captions against the cited sources."),
                                         key=f"verify-edited-script-{game}-{edit_id}")
        if draft.get("blocked", False):
            st.warning(t("The storyboard still has blocking script checks. Resolve them before rendering."))
        if not text_confirmed:
            st.warning(t("Confirm the revised narration and captions above before rendering."))
        all_approved = text_confirmed and not draft.get("blocked", False) and not timing_issues and all(
            row["asset"] in assets or (
                row["asset"] in library_clips
                and 0 <= float(row["start"]) < library_clips[row["asset"]]["duration"]
            )
            for row in current
        )

        def selected_assets():
            selected = dict(assets)
            for row in current:
                name = row["asset"]
                if name in library_clips:
                    digest = library_clips[name]["digest"]
                    selected[name] = ("library", game, digest)
            return selected

        selected_names = {row["asset"] for row in current}
        signature = sha(json.dumps({
            "layout": v.layout(current), "caption_version": 2,
            "voice_provider": voice_provider,
            "voice": voice_choice,
            "pace": pace_choice,
            "music": sha(music_bytes) if music_bytes else "",
            "music_volume": music_volume,
            "source_volume": source_volume,
            "credits": {name: credits[name] for name in selected_names if name in credits},
            "assets": {name: sha(assets[name]) for name in selected_names if name in assets},
            "library": {name: library_clips[name]["digest"] for name in selected_names if name in library_clips},
        }, ensure_ascii=True, sort_keys=True).encode())
        if state.get("before") and any(row["asset"] not in credits for row in current):
            st.warning(t("Some saved media is unavailable; reupload the original files before rendering."))
        if not state.get("rough"):
            if st.button(t("Render rough cut"), type="primary", icon=":material/movie:", key=f"rough-{game}", disabled=not all_approved):
                try:
                    with st.spinner(t("Generating narration, captions, and rough cut")):
                        rendered = step(state, "Narration, captions, and rough cut",
                                        lambda: v.render(current, selected_assets(), state.setdefault("voices", {}),
                                                         credits=credits, voice=voice_choice,
                                                         pace=pace_choice, background_music=music_bytes,
                                                         music_volume=music_volume, source_volume=source_volume))
                    state["rough"] = rendered
                    state["preview"] = (signature, rendered)
                    state["before"] = current
                    st.rerun()
                except (ValueError, RuntimeError, OSError, TimeoutExpired) as exc:
                    report_error(exc)
        else:
            st.caption(t("Change the narration, timing, subtitles, or music above, then regenerate the video."))
            if st.button(t("Regenerate video"), type="primary", icon=":material/movie:", key=f"preview-{game}", disabled=not all_approved):
                try:
                    with st.spinner(t("Rendering edited cut")):
                        finished = step(state, "Edited cut",
                                        lambda: v.render(current, selected_assets(), state.setdefault("voices", {}),
                                                         credits=credits, voice=voice_choice,
                                                         pace=pace_choice, background_music=music_bytes,
                                                         music_volume=music_volume, source_volume=source_volume))
                    state["preview"] = (signature, finished)
                    st.rerun()
                except (ValueError, RuntimeError, OSError, TimeoutExpired) as exc:
                    report_error(exc)
            with st.expander(t("Original rough cut")):
                st.video(state["rough"])
            if st.button(t("Save current video"), icon=":material/save:", key=f"save-rough-{signature}"):
                save_video(project_id, game, "rough", state["rough"])
                st.success(t("Video saved."))
            st.caption(t("The original rough cut is fixed. The regenerated video appears below."))
            if state.get("preview") and state["preview"][0] == signature:
                st.video(state["preview"][1])
                if st.button(t("Save current video"), icon=":material/save:", key=f"save-edited-{signature}"):
                    save_video(project_id, game, "edited", state["preview"][1])
                    st.success(t("Video saved."))
                note = st.text_input(t("Review note (optional)"), key=f"note-{signature}")
                reviewed = st.checkbox(t("I reviewed the visuals, subtitles, narration, evidence, and credits for this version."),
                                       key=f"review-{signature}")
                if reviewed and all_approved:
                    st.download_button(t("Download MP4"), state["preview"][1],
                                       file_name="game-marketing-short.mp4", mime="video/mp4")
                    package = v.export_package(state["preview"][1], state["before"], current,
                                               draft["breakdown"], {row["asset"]: credits[row["asset"]]
                                                                  for row in current}, note, topic,
                                               workflow={"stages": state.get("workflow_log", []),
                                                         "script_review": draft.get("agent_audit", []),
                                                         "human_revised_script": (edited_text != original_text
                                                                                  or state.get("ai_draft", draft)["scenes"] != draft["scenes"]),
                                                         "ai_first_draft": state.get("ai_draft", draft)["scenes"],
                                                         "hook_preset": draft.get("hook_preset"),
                                                         "visual_matching": visual_audit})
                    st.download_button(t("Download MP4 and production record"), package, file_name="capstone-final.zip")
    archived_videos = saved_videos(project_id, game)
    if archived_videos:
        with st.expander(t("Saved videos"), expanded=False):
            selected_video = st.selectbox(
                t("Choose a saved video"), archived_videos,
                format_func=lambda row: f"{row['saved_at'][:16]} · {t('Rough cut' if row['kind'] == 'rough' else 'Edited cut')} · {row['bytes'] / 1024 / 1024:.1f} MB",
                key=f"saved-video-{game}")
            st.download_button(t("Download saved MP4"),
                               read_video(project_id, game, selected_video["id"]),
                               file_name=f"game-marketing-{selected_video['id']}.mp4",
                               mime="video/mp4", key=f"download-saved-video-{selected_video['id']}")
    if state.get("workflow_log"):
        with st.expander(t("Workflow run log")):
            st.dataframe(state["workflow_log"], hide_index=True,
                         column_config=labels_for("Stage", "Status", "Seconds", "Time (UTC)"))

remember_storyboard(state)
try:
    save_project(project_id, game, state, st.session_state.get("workflow_node") or node)
except (ValueError, OSError) as exc:
    report_error(exc)
