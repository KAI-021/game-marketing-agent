"""Presentation helpers for topic review. No collection or model calls."""
from datetime import timedelta, timezone
from html import escape
import json
import re
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import streamlit as st
from interface import translate as t


def install_styles():
    st.html("""<style>
    [data-testid="stAppViewContainer"] .block-container { max-width: 71rem; }
    [data-testid="stMain"] { overflow-x: hidden; }
    [data-testid="stAppViewContainer"] button[data-testid="stBaseButton-primary"] {
        background: #315F9E; border: 1px solid #315F9E; color: #fff;
        min-height: 2.8rem; border-radius: .7rem; padding: .65rem 1.1rem;
        box-shadow: 0 3px 8px #234b7c14;
        transition: background 150ms, box-shadow 150ms, transform 150ms;
    }
    [data-testid="stAppViewContainer"] button[data-testid="stBaseButton-primary"]:hover {
        background: #244d85; border-color: #244d85;
        box-shadow: 0 5px 12px #234b7c24; transform: translateY(-1px);
    }
    [data-testid="stAppViewContainer"] button[data-testid="stBaseButton-secondary"] {
        min-height: 2.65rem; border-radius: .65rem; border-color: #cbd9e8;
        background: #fff; color: #334f70; padding: .55rem 1rem;
    }
    [data-testid="stAppViewContainer"] button[data-testid="stBaseButton-secondary"]:hover {
        background: #edf4fd; border-color: #6f94c2; color: #244d85;
    }
    [data-testid="stAppViewContainer"] :is(button,a):focus-visible {
        outline: 3px solid #8bb7ec; outline-offset: 3px;
    }
    [data-testid="stAppViewContainer"] button:disabled {
        box-shadow: none; transform: none; opacity: .48;
    }
    [data-testid="stFileUploaderDropzone"] {
        background: #f7faff; border: 1.5px dashed #9eb7d4;
        border-radius: .9rem; padding: 1.35rem;
    }
    [data-testid="stFileUploaderDropzone"]:hover {
        background: #eef5ff; border-color: #315F9E;
    }
    [data-testid="stFileUploaderDropzone"] button { box-shadow: 0 2px 5px #315f9e0a; }
    .st-key-topic-overview {
        background: #f8fafc; border: 1px solid #dce5ef; border-radius: 1rem;
        padding: 1.5rem; margin: .65rem 0 1.25rem;
    }
    .st-key-topic-overview h3 { font-size: 1.3rem; line-height: 1.45; padding-top: 0; }
    .review-kind { display: inline-block; margin-bottom: .65rem; background: #e8f0fc;
        color: #315f9e; border-radius: 999px; padding: .2rem .7rem; font-size: .8rem; }
    .review-field { margin: .25rem 0 1rem; }
    .review-field-label { color: #617187; font-size: .82rem; margin-bottom: .3rem; }
    .review-field-value { color: #20364e; font-size: .96rem; line-height: 1.8;
        overflow-wrap: anywhere; white-space: pre-wrap; }
    .topic-hashtags { display: flex; flex-wrap: wrap; gap: .45rem; margin: .15rem 0 1rem; }
    .topic-hashtag { border-radius: 999px; background: #edf3fb; border: 1px solid #d8e4f2;
        color: #345577; padding: .26rem .65rem; font-size: .82rem; }
    .st-key-topic-signal { border-left: 1px solid #dce5ef; padding-left: 1.4rem; }
    .signal-name { font-size: .8rem; color: #617187; margin: .3rem 0 .4rem; }
    .signal-value { font-size: 1rem; font-weight: 650; color: #315f9e; line-height: 1.65; }
    .signal-counts { display: flex; flex-wrap: wrap; gap: 1.7rem; margin: .9rem 0; }
    .signal-count { font-size: 1.6rem; font-weight: 700; color: #20364e; line-height: 1.2; }
    .signal-count small { display: block; color: #617187; font-size: .74rem;
        font-weight: 400; margin-top: .5rem; }
    .st-key-topic-evidence h3 { font-size: 1.12rem; padding-bottom: .25rem; }
    [class*="st-key-review-evidence-"] {
        border: 1px solid #dce5ef; border-radius: .85rem; padding: 1.15rem 1.25rem;
        margin: .2rem 0 .85rem; background: #fff;
    }
    .evidence-meta { display: flex; align-items: center; flex-wrap: wrap; gap: .6rem;
        font-size: .8rem; color: #617187; padding-top: .55rem; }
    .evidence-platform { background: #eef3f8; color: #35516e; border-radius: .35rem;
        padding: .12rem .5rem; font-weight: 600; }
    .evidence-quote { margin: .6rem 0 .3rem; border-left: 3px solid #d2e2f5;
        padding: .5rem 0 .5rem 1rem; white-space: pre-wrap; overflow-wrap: anywhere;
        color: #20364e; font-size: .97rem; line-height: 1.85; }
    [data-testid="stAppViewContainer"] .evidence-quote,
    [data-testid="stAppViewContainer"] .evidence-quote p {
        color: #20364e; font-size: .97rem; line-height: 1.85; margin-bottom: 0; opacity: 1;
    }
    [class*="st-key-review-evidence-"] [data-testid="stLinkButton"] a {
        border-radius: .6rem; border: 1px solid #bdd0e8;
        background: #eaf2fe; color: #254f85; min-height: 2.55rem; padding: .5rem .85rem;
        font-weight: 600; transition: background 150ms, border-color 150ms;
    }
    [class*="st-key-review-evidence-"] [data-testid="stLinkButton"] a:hover {
        background: #dceafd; border-color: #6b92c4;
    }
    [class*="st-key-review-comment-"] [data-testid="stLinkButton"] a {
        background: #fff; border-color: #d1dce8; color: #47617e; font-weight: 500;
    }
    [class*="st-key-review-evidence-"] [data-testid="stCaptionContainer"] p { font-size: .76rem; }
    .st-key-topic-decision { border-top: 1px solid #dce5ef; padding-top: 1.3rem; margin-top: 1rem; }
    .st-key-topic-decision textarea { background: #f8fafc; line-height: 1.7; }
    .st-key-topic-decision [data-testid="stHorizontalBlock"] { gap: .75rem; }
    @media (max-width: 750px) {
        .st-key-topic-overview { padding: 1rem; }
        .st-key-topic-overview [data-testid="stHorizontalBlock"],
        [class*="st-key-review-evidence-"] [data-testid="stHorizontalBlock"] {
            flex-direction: column; gap: .6rem;
        }
        .st-key-topic-overview [data-testid="stColumn"],
        [class*="st-key-review-evidence-"] [data-testid="stColumn"] {
            min-width: 0; width: 100% !important;
        }
        .st-key-topic-signal { border-left: 0; border-top: 1px solid #dce5ef;
            padding-left: 0; padding-top: .85rem; }
        [class*="st-key-review-evidence-"] { padding: 1rem; }
    }
    </style>""")


def event_text(event, field):
    lang = st.session_state.get("interface-language", "zh")
    return t(event.get(f"{field}_{lang}") or event.get(f"{field}_zh") or event.get(field, ""))


def source_actions(post):
    """Preserve the comment permalink and expose its parent video separately."""
    url = str(post.get("url", ""))
    if not post.get("url") and post.get("source") == "Bluesky":
        uri = urlparse(str(post.get("post_id") or ""))
        collection, _, key = uri.path.strip("/").partition("/")
        if uri.scheme == "at" and uri.netloc and collection == "app.bsky.feed.post" and key:
            url = f"https://bsky.app/profile/{uri.netloc}/post/{key}"
    parsed = urlparse(url)
    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        return None
    host = parsed.hostname.casefold()
    youtube = host in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}
    params = parse_qsl(parsed.query, keep_blank_values=True)
    if youtube:
        video = urlunparse(parsed._replace(query=urlencode([(k, v) for k, v in params if k != "lc"])))
        comment = url if any(k == "lc" for k, _ in params) else None
        return {"label": "Open original video", "url": video, "icon": ":material/play_circle:",
                "comment": comment, "platform": "YouTube"}
    return {"label": "Open original post · {platform}", "url": url, "icon": ":material/open_in_new:",
            "comment": None, "platform": post.get("source", host)}


def field(label, value):
    st.markdown(f'<div class="review-field"><div class="review-field-label">{escape(label)}</div>'
                f'<div class="review-field-value">{escape(str(value))}</div></div>', unsafe_allow_html=True)


def hashtag_counts(evidence):
    counts = {}
    for post in evidence:
        raw = post.get("hashtags", "[]")
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except json.JSONDecodeError:
                raw = []
        for tag in raw if isinstance(raw, list) else []:
            label = str(tag).strip().lstrip("#")
            if label:
                counts[label.casefold()] = counts.get(label.casefold(), 0) + 1
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


def render_topic_review(event, trend, formatter=None):
    text = formatter or event_text
    kind = {"event": "Possible shared event", "topic": "Discussion theme", "single": "Single-post lead"}.get(
        event.get("kind"), "Manual candidate")
    request_type = event.get("request_type")
    if request_type not in {"explicit", "inferred", "none"}:
        request_type = "none" if str(event.get("demand", "")).strip().casefold() in {
            "unverified", "not verified", "no explicit request identified in this sample."
        } else "explicit"
    request_label = {"explicit": "Player request", "inferred": "Possible player preference",
                     "none": "Discussion focus"}[request_type]
    with st.container(key="topic-overview"):
        st.markdown(f'<span class="review-kind">{escape(t(kind))}</span>', unsafe_allow_html=True)
        st.subheader(text(event, "title"), anchor=False)
        if event.get("player_speculation"):
            st.warning(t("Player speculation · unverified"))
        if brief := event.get("video_brief"):
            st.markdown(f"**{t('Video hook')}** · {brief['hook']}")
            for label, key in (("Video format", "format"), ("Target audience", "audience"),
                               ("Footage lead", "footage"), ("Why now", "why_now")):
                field(t(label), brief[key])
            with st.expander(t("Brief evidence")):
                for row in brief["references"]:
                    st.text(f"{row['number']}. {row['quote']}")
                    if row.get("url"):
                        st.link_button(t("Open source post"), row["url"])
        if "international_discussion" in event:
            st.caption(t("Non-Chinese discussion in collected samples · {posts} posts · {platforms} platforms",
                         posts=event["international_discussion"], platforms=event["international_platforms"]))
        if trend.get("last_discussion"):
            local = timezone(timedelta(hours=8))
            latest = trend["last_discussion"].astimezone(local).strftime("%m-%d %H:%M")
            peak = trend.get("peak_day")
            st.caption(t("Last discussion {latest} · {count} posts in 7 days · peak day {peak} (UTC+8)",
                         latest=latest, count=trend["week_posts"], peak=peak.strftime("%m-%d") if peak else "—"))
        heat_label = event.get("heat_label")
        if heat_label and heat_label != "Weak signal":
            st.caption(t(heat_label))
        if event.get("hot_post_stats"):
            source, interactions, percentile = event["hot_post_stats"]
            if ratio := event.get("hot_relative_engagement"):
                st.caption(t("YouTube · {count} interactions · {ratio}× the sampled average for that video",
                             count=interactions, ratio=f"{ratio:.1f}"))
            else:
                st.caption(t("Qualifying post · {source} · {count} interactions · percentile {percentile}",
                             source=source, count=interactions, percentile=percentile))
        if event.get("event_type"):
            st.caption(t("Topic type · {type}", type=t(event["event_type"])))
        if event.get("material_availability"):
            st.caption(t("Material lead · {value}", value=t(event["material_availability"])))
        if event.get("attribution"):
            st.caption(t("Trigger attribution · {value}", value=t(event["attribution"])))
        if event.get("content_label"):
            st.caption(t(event["content_label"]))
        summary = event.get("language_summary", [])
        language_names = {"ja": "Japanese", "en": "English", "zh": "Chinese"}
        language_counts = {}
        for language, count in summary:
            label = language_names.get(language, "Other")
            language_counts[label] = language_counts.get(label, 0) + count
        language_text = " / ".join(f"{t(language)} {count}" for language, count in language_counts.items()) or t("Language summary unavailable")
        st.caption(t("Evidence breadth · {posts} posts · {authors} identified authors · {platforms} platforms · languages {languages}",
                     posts=event.get("member_count", len(event.get("evidence", []))), authors=event.get("distinct_authors", 0),
                     platforms=event.get("platform_count", 0), languages=language_text))
        if "context_ids" in event:
            st.caption(t("Body evidence: {direct} posts. Additional comments linked only by video title: {context}.",
                         direct=event["member_count"], context=len(event["context_ids"])))
        if "distinct_discussion_texts" in event:
            st.write(t("{raw} original posts → {unique} distinct texts → 1 topic",
                       raw=event["member_count"], unique=event["distinct_discussion_texts"]))
        model = event.get("model_classification")
        if model:
            counts = model["counts"]
            total = sum(counts.values())
            st.write(t("Model / rules · matched sample"))
            st.caption(t("Model validated {count} of {total} sampled posts", count=total, total=model["sample_size"]))
            for label, count in counts.items():
                st.progress(count / total, text=f"{t(label)} · {count}/{total} ({count / total:.0%})")
            if model["requests"]:
                st.write(" · ".join(f"{t(label)} {count}" for label, count in model["requests"]))
            with st.expander(t("Sample evidence and rules baseline")):
                baseline = event["classification_baseline"]
                st.write(" · ".join(f"{t(label)} {count}" for label, count in baseline["sentiment"].items()))
                st.write(" · ".join(f"{t(label)} {count}" for label, count in baseline["requests"]))
                for row in model["evidence"]:
                    st.text(f"{row['number']}. {row['quote']}")
        elif counts := event.get("sentiment_counts"):
            total = sum(counts.values())
            if total:
                st.write(t("Sentiment in distinct posts"))
                for label, count in counts.items():
                    st.progress(count / total, text=f"{t(label)} · {count}/{total} ({count / total:.0%})")
                st.caption(t("Rule-based estimates. Mixed and unrecognized wording falls under neutral or unclear."))
                st.write(t("Top requests"))
                requests = event.get("top_requests", [])
                if requests:
                    st.write(" · ".join(f"{t(label)} {count}" for label, count in requests))
                else:
                    st.caption(t("No explicit request matched the rules."))
        mentions = {}
        for number, post in enumerate(event.get("evidence", []), 1):
            excerpt = str(post.get("quote") or post.get("text") or "").strip()
            if excerpt and len(re.findall(r"\w", excerpt)) >= 5 and not re.search(
                    r"please come home|wanters.{0,24}havers|^応援してるよ[!！。]*$", excerpt, re.I):
                label = "What commenters mentioned" if post.get("source") == "YouTube" else "What posts and quote posts mentioned"
                mentions.setdefault(label, []).append((number, excerpt[:180]))
        if mentions:
            with st.expander(t("What people mentioned"), expanded=True):
                for label, excerpts in mentions.items():
                    st.caption(t(label))
                    for number, excerpt in excerpts:
                        st.text(f"{number}. {excerpt}")
                        if translated := event["evidence"][number - 1].get("quote_zh_machine"):
                            st.caption(f"{t('Machine translation')} · {translated}")
                st.caption(t("Repost counts measure sharing. Quote-post commentary appears when its text was captured."))
        if event.get("selection_group") == "Community insight":
            st.info(t("Use fan discussion for audience insight. Use cleared material for the video."))
        if "material_score" in event:
            st.caption(t("Production feasibility {score}/2", score=event["material_score"]))
        if event.get("score_breakdown"):
            parts = {"evidence": 0, **event["score_breakdown"]}
            with st.expander(t("Score breakdown")):
                if ranking := event.get("recommendation_parts"):
                    maximum = max(1, *(abs(value) for value in ranking.values()))
                    for name, value in ranking.items():
                        st.progress(abs(value) / maximum, text=f"{t(name)} · {value:+d}")
                st.caption(t("Evidence {evidence}/8 · heat {heat}/3 · growth {growth}/2 · material {material}/2 · type {type}/2 · event anchor {anchor}/4", **parts))
        if event.get("daily"):
            st.caption(t("Daily discussion in the sample") + " · " + t(event["daily_stage"]))
            import altair as alt
            data = alt.Data(values=[{"date": day, "posts": count} for day, count in event["daily"].items()])
            chart = alt.Chart(data).mark_line(point=True).encode(
                x=alt.X("date:T", title=t("Trend date"), axis=alt.Axis(format="%m-%d", tickCount=6, labelAngle=0)),
                y=alt.Y("posts:Q", title=t("Sampled posts"), axis=alt.Axis(tickMinStep=1)),
                tooltip=[alt.Tooltip("date:T", title=t("Trend date"), format="%Y-%m-%d"),
                         alt.Tooltip("posts:Q", title=t("Sampled posts"))],
            ).properties(height=180)
            st.altair_chart(chart, use_container_width=True)
        if event.get("span"):
            st.caption(t("Showing {n} excerpts · {start} to {end}", n=len(event["evidence"]), start=event["span"][0], end=event["span"][1]))
        if event.get("percentile_note"):
            platform, percentile, size = event["percentile_note"]
            if platform != "YouTube":
                st.caption(t("{platform} · peak interaction percentile {value} ({n} measured posts)",
                             platform=platform, value=percentile, n=size))
        for topic in event.get("subtopics_zh" if st.session_state.get("interface-language", "zh") == "zh" else "subtopics", []):
            if topic != text(event, "title"):
                st.write("• " + topic)
        if event.get("distinct_authors", 0) < len(event.get("evidence", [])):
            st.caption(t("Author counts include only accounts exposed by the source; missing identities are not counted as separate people."))
        if event.get("source_type") == "official":
            st.info(t("This is an official announcement, not organic player discussion."))
        metrics = [post for post in event.get("evidence", [])
                   if any(post.get(key) is not None for key in ("likes", "reposts", "replies", "quotes"))]
        if metrics:
            interactions_by_source = {}
            for post in metrics:
                totals = interactions_by_source.setdefault(
                    post["source"], {key: 0 for key in ("likes", "reposts", "replies", "quotes")})
                for key in totals:
                    totals[key] += int(post.get(key) or 0)
            for source, totals in sorted(interactions_by_source.items()):
                st.caption(t("Observed interactions · {source}: {likes} likes · {reposts} reposts · {replies} replies · {quotes} quotes",
                             source=source, **totals))
        if not event.get("hot_post_qualified") and event.get("member_count", len(event.get("evidence", []))) < 3 and event.get("source_type") != "official":
            st.caption(t("Early lead only · fewer than 3 matching posts; not classified as a hot topic."))
        topic_terms = event.get("topic_terms", [])
        if topic_terms:
            st.caption(t("Named topic keywords · found in cited posts"))
            chips = "".join(f'<span class="topic-hashtag">{escape(str(term))}</span>'
                            for term in topic_terms[:8])
            st.markdown(f'<div class="topic-hashtags">{chips}</div>', unsafe_allow_html=True)
        tags = hashtag_counts(event.get("evidence", []))
        st.caption(t("Observed hashtags · counted by posts"))
        if tags:
            chips = "".join(f'<span class="topic-hashtag">#{escape(tag)} · {count}</span>'
                            for tag, count in tags[:12])
            st.markdown(f'<div class="topic-hashtags">{chips}</div>', unsafe_allow_html=True)
        else:
            st.caption(t("No hashtags were captured for these source posts; the theme was grouped from post content."))
        evidence_numbers = {post["id"]: i for i, post in enumerate(event.get("evidence", []), 1) if "id" in post}
        demand, sentiment, angle = st.columns(3)
        for column, label, name in ((demand, request_label, "demand"), (sentiment, "Sentiment", "sentiment")):
            with column:
                references = event.get("claim_refs", {}).get(name, [])
                numbers = [evidence_numbers[ref] for ref in references if isinstance(ref, (str, int)) and ref in evidence_numbers] if isinstance(references, list) else []
                if numbers or event.get("method") == "manual":
                    if name == "sentiment" and len(set(numbers)) == 1 and event.get("method") != "manual":
                        excerpt = event["evidence"][numbers[0] - 1]
                        field(t("Individual player reaction"), excerpt.get("quote") or excerpt.get("text") or "")
                    else:
                        field(t(label), text(event, name))
                    if numbers:
                        st.caption(t("Supporting excerpts {numbers}", numbers=", ".join(map(str, sorted(set(numbers))))))
        with angle:
            field(t("Angle"), text(event, "angle"))
        signal = st.container()
        with signal, st.container(key="topic-signal"):
            st.markdown(f'<div class="signal-name">{escape(t("Lifecycle"))}</div>'
                        f'<div class="signal-value">{escape(t(trend["status"]))}</div>'
                        '<div class="signal-counts">'
                        f'<div class="signal-count">{escape(str(trend["previous_24h"]))}'
                        f'<small>{escape(t("Previous 24 hours"))}</small></div>'
                        f'<div class="signal-count">{escape(str(trend["latest_24h"]))}'
                        f'<small>{escape(t("Latest 24 hours"))}</small></div></div>', unsafe_allow_html=True)
            st.caption(t(trend["reason"]))
    if not event.get("evidence") and event.get("method") == "manual":
        return
    with st.expander(t("Source evidence")):
        evidence_sources = {post.get("source") for post in event.get("evidence", [])}
        if "YouTube" in evidence_sources:
            st.info(t("YouTube excerpts are player comments from official or creator videos."))
        if evidence_sources & {"Bluesky", "Mastodon"}:
            st.caption(t("Bluesky and Mastodon results come from public search or tags; account ownership is not verified."))
        if event.get("method") == "manual":
            st.caption(t("This manual candidate uses the selected source posts."))
        else:
            st.caption(t("Exact quotes were checked. Review whether the sources support the grouping and interpretation."))
        st.caption(t("Original source · opens in a new tab"))
        for index, post in enumerate(event.get("evidence", []), 1):
            with st.container(key=f"review-evidence-{index}"):
                link = source_actions(post)
                if link and link["comment"]:
                    meta, action, comment = st.columns([3.6, 1.7, 1.7], vertical_alignment="center", gap="small")
                else:
                    meta, action = st.columns([3.6, 1.7], vertical_alignment="center", gap="small")
                source = str(post.get("source", ""))
                language = str(post.get("lang", ""))
                with meta:
                    if source == "YouTube":
                        st.caption(t("Creator video comments" if post.get("video_channel_kind") == "discovered" else "Official channel comments"))
                    st.markdown('<div class="evidence-meta">'
                                f'<span class="evidence-platform">{escape(source)}</span>'
                                f'<span>{escape(t("Evidence {number}", number=index))}</span>'
                                f'<span>{escape(language)}</span></div>', unsafe_allow_html=True)
                with action:
                    if link:
                        st.link_button(t(link["label"], platform=link["platform"]), link["url"], icon=link["icon"],
                                       help=t("Opens the original source in a new tab"), use_container_width=True)
                    else:
                        st.caption(t("Original link unavailable"))
                if link and link["comment"]:
                    with comment, st.container(key=f"review-comment-{index}"):
                        st.link_button(t("Locate this comment"), link["comment"], icon=":material/forum:",
                                       help=t("Opens the comment permalink on YouTube"), use_container_width=True)
                if post.get("video_title"):
                    st.caption(t("Configured channel video context · {title}", title=post["video_title"]))
                st.markdown(f'<blockquote class="evidence-quote">{escape(str(post.get("quote", "")))}</blockquote>',
                            unsafe_allow_html=True)
