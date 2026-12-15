# Source media catalog

The B workflow downloads direct video files from an operator-managed catalog. The shipped `media_sources.json` lists public references for Genshin Impact and Identity V. The two Point of Divergence videos are available to watch on the publisher's channel. The publisher restricts reposting, so those entries are reference links.

## Add reusable media

Set `CAPSTONE_ASSET_CATALOG` to a JSON file accessible to the application. With Docker, make the catalog available inside the container. The custom catalog extends the shipped list and can replace an entry with the same ID. The following values are placeholders.

```json
{
  "download_hosts": ["media.example.org"],
  "entries": [
    {
      "id": "identityv-scene-example",
      "game": "identityv",
      "mode": "approved_download",
      "title": "Identity V scene example",
      "source_url": "https://media.example.org/press/scene",
      "download_url": "https://media.example.org/files/scene.mp4",
      "credit": "Required creator or publisher attribution",
      "permission": "Applicable license or other verifiable permission covering editing and export",
      "tags": "manor manuscript sculptor",
      "sha256": "replace-with-the-direct-file-sha256"
    }
  ]
}
```

Use `reference_only` for stream or source pages. For `approved_download`, use a direct HTTPS video, record the applicable terms and attribution, and pin the expected file hash. The downloader checks the host, response type, file signature, and checksum before caching the file. It tries up to three downloads per run and caps each file at 48 MB.

In **Media library**, use **Refresh configured media sources** to import the catalog, or upload an approved file. The library persists files, references, and run logs. B shortlists clip windows using English terms and duration, then samples candidate frames to match what is visibly on screen. A vision request sends contact sheets to the configured model provider. The export records source, credit, usage terms, in-point and visual match evidence. For unattended updates run `python asset_library.py all --interval 3600`. See [Workflow scope](WORKFLOW-SCOPE.md) for the current implementation and limits.
