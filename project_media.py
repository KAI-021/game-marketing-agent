import subprocess

import streamlit as st

from asset_catalog import read_catalog
from asset_library import (MAX_BATCH_BYTES, MAX_UPLOAD_BYTES, discover_youtube, records, refresh_catalog,
                           save_media, save_reference, windows)
from interface import columns as labels_for, translate as t


def upload_source(game, location, *, project=None):
    prefix = f"media-upload-{game}-{location}"
    generation_key = f"{prefix}-generation"
    generation = st.session_state.setdefault(generation_key, 0)
    files = st.file_uploader(t("Reusable video files"), type=["mp4", "mov", "mkv", "webm"],
                             accept_multiple_files=True, key=f"{prefix}-batch-{generation}")
    st.caption(t("Up to 200 MB per file and 500 MB per upload batch."))
    if not files:
        return
    if any(file.size > MAX_UPLOAD_BYTES for file in files) or sum(file.size for file in files) > MAX_BATCH_BYTES:
        st.error(t("Split the upload into batches of up to 500 MB, with each file at most 200 MB."))
        return
    with st.form(f"{prefix}-details"):
        entries = []
        for index, file in enumerate(files):
            key = f"{prefix}-{index}-{file.name}-{file.size}"
            with st.expander(file.name, expanded=index == 0):
                title = st.text_input(t("Descriptive English title"),
                                      value=file.name.rsplit(".", 1)[0].replace("_", " ").replace("-", " "),
                                      key=f"{key}-title")
                local = st.checkbox(t("Self-recorded footage"), key=f"{key}-local")
                if local:
                    st.session_state.setdefault(f"{key}-credit", "Uploader's own gameplay recording")
                    st.session_state.setdefault(f"{key}-permission", "Self-recorded for this production")
                    if not st.session_state[f"{key}-credit"]:
                        st.session_state[f"{key}-credit"] = "Uploader's own gameplay recording"
                    if not st.session_state[f"{key}-permission"]:
                        st.session_state[f"{key}-permission"] = "Self-recorded for this production"
                source = st.text_input(t("Original source URL"), key=f"{key}-source",
                                       disabled=local)
                credit = st.text_input(t("Creator or publisher credit"),
                                       key=f"{key}-credit")
                permission = st.text_input(t("Usage basis"),
                                           key=f"{key}-permission")
                tags = st.text_input(t("Optional English matching tags"), key=f"{key}-tags")
            entries.append((file, title, "Self-recorded" if local else source, credit, permission, tags))
        submitted = st.form_submit_button(t("Save files to editing library"))
    if submitted:
        results = {"received": len(entries), "saved": 0, "duplicates": [], "failed": []}
        for file, *details in entries:
            try:
                added = save_media(game, file.getvalue(), *(value.strip() for value in details))
                if project is not None and project.get("removed_media"):
                    from hashlib import sha256
                    digest = sha256(file.getvalue()).hexdigest()
                    if digest in project["removed_media"]:
                        project["removed_media"].remove(digest)
                        added = True
                if added:
                    results["saved"] += 1
                else:
                    results["duplicates"].append(file.name)
            except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
                results["failed"].append(f"{file.name}: {exc}")
        st.session_state[f"{prefix}-results"] = results
        st.session_state[generation_key] = generation + 1
        st.rerun()
    results = st.session_state.get(f"{prefix}-results")
    if results:
        st.info(t("Upload batch: {received} received, {saved} saved, {duplicates} duplicates, {failed} failed.",
                  received=results["received"], saved=results["saved"],
                  duplicates=len(results["duplicates"]), failed=len(results["failed"])))
        for name in results["duplicates"]:
            st.caption(t("{name}: identical video content is already in the editing library.", name=name))
        for error in results["failed"]:
            st.error(error)


def show(game, *, allow_upload=True, project=None):
    if allow_upload:
        upload_source(game, "library")
    with st.form(f"media-reference-{game}", clear_on_submit=True):
        url = st.text_input(t("Reference page URL"), key=f"media-ref-url-{game}")
        label = st.text_input(t("Reference title"), key=f"media-ref-title-{game}")
        publisher = st.text_input(t("Publisher"), key=f"media-ref-publisher-{game}")
        platforms = {name: t(name) for name in ("Official website", "Bilibili", "X", "YouTube", "Other")}
        platform = st.selectbox(t("Platform"), list(platforms), format_func=platforms.__getitem__,
                                key=f"media-ref-platform-{game}")
        if st.form_submit_button(t("Save reference link")):
            try:
                added = save_reference(game, url.strip(), label.strip(), publisher.strip(), platform)
                st.success(t("Reference saved." if added else "Reference updated."))
            except (ValueError, OSError) as exc:
                st.error(str(exc))

    if st.button(t("Refresh configured media sources"), key=f"media-refresh-{game}"):
        try:
            with st.spinner(t("Checking the source manifest and channel uploads")):
                refresh_catalog(game, read_catalog())
                discover_youtube(game)
        except (ValueError, OSError) as exc:
            st.error(str(exc))
    items, references, runs = records(game)
    if project is not None:
        from media_bin import split_media
        items, _ = split_media(items, project)
    clips = windows(items)
    sources = ", ".join(sorted({item["source"].split("/")[2] if item["source"].startswith("https://")
                                else t(item["source"]) for item in items})) or t("None yet")
    st.caption(t("{files} reusable source files · {clips} candidate clip windows · "
                 "{references} reference links · Sources: {sources}", files=len(items), clips=len(clips),
                 references=len(references), sources=sources))
    if items:
        st.dataframe([{key: row[key] for key in ("title", "source", "credit", "tags", "duration", "added")}
                      for row in items], hide_index=True,
                     column_config=labels_for("title", "source", "credit", "tags", "duration", "added"))
    if references:
        st.dataframe(references, hide_index=True,
                     column_config={**labels_for("title", "publisher", "platform", "published", "checked"),
                                    "url": st.column_config.LinkColumn(t("Reference"))})
    if runs:
        st.dataframe(runs, hide_index=True, column_config=labels_for("time", "source", "status", "count", "details"))
    return clips, references
