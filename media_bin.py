"""Project-local recycle bin for the shared editing library."""
from copy import deepcopy

import streamlit as st

from asset_library import windows
from project_store import save_project


def split_media(items, state):
    removed = set(state.get("removed_media", []))
    return ([item for item in items if item["digest"] not in removed],
            [item for item in items if item["digest"] in removed])


def change_media(state, item, current, restore=False):
    removed = set(state.get("removed_media", []))
    digest = item["digest"]
    if restore:
        removed.discard(digest)
    else:
        removed.add(digest)
    result = dict(state, removed_media=sorted(removed))
    if restore:
        return result
    names = set(windows([item]))
    matches, audit = state.get("visual_matches", ([], []))
    draft = state.get("draft", {})
    affected = any(row.get("asset") in names for rows in
                   (current, matches, draft.get("scenes", []), state.get("before", []))
                   for row in rows) or any(row.get("Asset") in names for row in audit)
    if not affected:
        return result

    def detach(rows):
        return [dict(row, asset="", start=0.0) if row.get("asset") in names else dict(row)
                for row in rows]

    result["draft"] = dict(draft, scenes=detach(draft["scenes"]))
    result["before"] = detach(current)
    if "visual_matches" in state:
        updated = deepcopy(audit)
        for row in updated:
            if row.get("Asset") in names:
                row.update({"Asset": "", "Status": "Missing visual match", "Source start (s)": None,
                            "Evidence (s)": "", "Observation": ""})
        result["visual_matches"] = (detach(matches), updated)
    result.pop("preview", None)
    result.pop("rough", None)
    result["revision"] = state.get("revision", 0) + 1
    return result


def panel(game, project_id, state, items, trash, current):
    zh = st.session_state.get("interface-language", "zh") == "zh"
    prefix = f"media-bin-{game}-{project_id}"
    message = st.session_state.pop(prefix + "-message", None)
    if message:
        st.success(message)
    st.subheader("删除素材 / 回收站" if zh else "Delete footage / Trash")
    if not items and not trash:
        st.caption("暂无已上传素材。" if zh else "No footage uploaded yet.")
        return
    st.caption("只影响当前项目。删除后可从回收站恢复素材，其他项目和已保存的视频不变。"
               if zh else "Only this project changes. Restore files from Trash. Other projects and saved videos are unaffected.")

    def label(item):
        return f"{item['title']} · {item['duration']:.1f}s · {item['digest'][:8]}"

    def apply(item, restore):
        changed = change_media(state, item, current, restore)
        try:
            save_project(project_id, game, changed, "video")
        except (ValueError, OSError) as exc:
            st.error(str(exc))
            return
        state.clear()
        state.update(changed)
        action = ("已恢复" if zh else "Restored") if restore else ("已移入回收站" if zh else "Moved to Trash")
        st.session_state[prefix + "-message"] = f"{action} · {item['title']}"
        st.rerun()

    if items:
        choices = {item["digest"]: item for item in items}
        selected = st.selectbox("选择要删除的素材" if zh else "Choose footage to delete",
                                list(choices), index=None, format_func=lambda key: label(choices[key]),
                                placeholder="按标题搜索" if zh else "Search by title", key=prefix+"-select")
        if selected in choices:
            item = choices[selected]
            names = set(windows([item]))
            shots = [str(row["scene"]) for row in current if row.get("asset") in names]
            if shots:
                st.warning(("删除后需要重新匹配的镜头 " if zh else "Shots needing new footage ") + ", ".join(shots))
            confirm = st.checkbox(("确认删除 " if zh else "Confirm deletion of ") + label(item),
                                  key=prefix+"-confirm-"+selected)
            if st.button("删除素材" if zh else "Delete footage", disabled=not confirm,
                         key=prefix+"-delete-"+selected):
                apply(item, False)
    if trash:
        st.markdown(f"**{'回收站' if zh else 'Trash'} ({len(trash)})**")
        st.caption("恢复后可重新匹配镜头。" if zh else "Reassign restored footage to shots as needed.")
        for item in trash:
            if st.button(("恢复 " if zh else "Restore ") + label(item), key=prefix+"-restore-"+item["digest"]):
                apply(item, True)
