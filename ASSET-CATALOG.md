# 视频素材目录

短视频制作模块可从运营维护的目录下载已获授权的视频。随附的 `media_sources.json` 列出《原神》和《第五人格》的公开参考资料。《分歧点》的两支官方视频受转载限制，目录仅提供观看链接。

## 添加可复用素材

将环境变量 `CAPSTONE_ASSET_CATALOG` 指向应用可读取的 JSON 文件。使用 Docker 时，须将目录文件挂载到容器内。自定义目录可新增条目，也可按相同标识覆盖原有条目。以下为配置示例。

```json
{
  "download_hosts": ["media.example.org"],
  "entries": [
    {
      "id": "identityv-scene-example",
      "game": "identityv",
      "mode": "approved_download",
      "title": "第五人格场景示例",
      "source_url": "https://media.example.org/press/scene",
      "download_url": "https://media.example.org/files/scene.mp4",
      "credit": "按授权要求填写作者或发行方署名",
      "permission": "填写允许剪辑和导出的许可或可核实授权",
      "tags": "庄园 手稿 雕刻家",
      "sha256": "替换为视频文件的 SHA-256 校验值"
    }
  ]
}
```

## 下载和校验

播放页和出处页使用 `reference_only`。可下载条目使用 `approved_download`，须提供 HTTPS 视频直链、授权依据、署名和校验值。下载器核对域名、响应类型、文件签名及校验值后才缓存。每轮最多尝试下载 3 个文件，单文件上限为 48 MB。此限制适用于目录自动下载。

## 素材匹配

在素材库中刷新已配置的来源，或手动上传获准文件。系统保存文件、来源和运行日志，先按英文关键词和时长筛选候选片段，再向配置的视觉模型提交候选帧拼图。导出记录包括出处、署名、使用条件、入点和画面匹配依据。

定时更新可运行 `python asset_library.py all --interval 3600`。详见[工作流范围](WORKFLOW-SCOPE.md)。
