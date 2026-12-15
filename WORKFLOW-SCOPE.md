# A+B delivery scope

The approved production case is a 42-second English Identity V update covering the Point of Divergence story, Roy Kafe, and Crossroads of Redemption. Both Identity V and Genshin Impact stay in the trend monitor.

## Workflow

1. Collect real discussions and show their source, language, and collection time. Propose evidence-backed topics and ask the operator to approve one. Show insufficient evidence when lifecycle coverage is inadequate.
2. The reference agent can analyze up to five clips per game session. It retains timestamped observations for hooks, pacing, and captions. Verify popularity separately before describing clips as high-performing references. If this optional stage has no input, the writer proposes an original hook.
3. The writer plans the hook and each shot before production footage is supplied. It lists what to film, the intended effect, narration, captions, and evidence. A separate review call checks the script after duration, language, and citation checks. A blocker can trigger one rewrite. A cleared draft unlocks the downloadable recording brief and production upload form.
4. After upload, the matching tool uses English terms and duration to shortlist source windows, then sends timestamped contact sheets to the model. It validates frame IDs and clip boundaries. Unmatched shots appear in the gap table. Sparse sampling can miss a short action, and the editor still checks the match.
5. FFmpeg renders English narration and subtitles, with an AI narration label and source credit. A reviewer checks the current cut before export. Editorial cards can appear in a preview. The export requires actual footage in each shot.

```mermaid
flowchart TD
    A[Trend analysis agent] --> H[Operator approves a topic]
    R[Reference analysis agent] --> W[Writer agent]
    H --> W
    W --> Q[Rule checks and independent review agent]
    Q -->|One revision if needed| W
    Q -->|Cleared| B[Recording brief and source upload]
    B --> M[Visual matching tool]
    L[Reusable source library] --> M
    M -->|Unmatched shot| G[Footage gap]
    M -->|Matched timeline| F[Narration, subtitles and rough cut]
    F --> T[Operator reviews and exports]
```

## Media intake and updates

- The Media library accepts reusable files with source, credit and usage basis. For a self-recorded file, select Self-recorded and provide the recorder credit. English titles and optional tags supply matching terms. Files and provenance persist in SQLite.
- A separate reference form accepts a publisher link from an official website, Bilibili, X, YouTube, or another source. The source manifest can import approved direct video files. A playback page can be shown as a reference.
- To refresh immediately, click Refresh configured media sources. For a scheduled collector, run one instance of `python asset_library.py all --interval 3600`. The whitelist discovery pass uses YouTube Data API metadata. Other platforms can use operator links and approved direct file entries in the source manifest. Update logs report source status and the number of new entries.
- Each eligible video is indexed as overlapping time windows from the original. The visual check inspects at most eight shortlisted windows per run. Persistent frame-level tags, semantic embeddings, and asynchronous rendering are future improvements.

## Verification and remaining work

As of December 15, the real refresh indexed five Identity V references and one Genshin Impact reference, with zero reusable game files. YouTube discovery was tested with a simulated API response and reported missing credentials in the live workspace.

An isolated test generated an FFmpeg test clip to verify persistence, duplicate prevention, clip windows, duration-aware matching, invalid video rejection and the missing-footage display. This test clip is outside the project library.

The multi-agent integration was verified through the Streamlit entry point with simulated model responses and a local FFmpeg video and audio fixture. Verification covered a blocked review, a successful rewrite, nonzero source in-points, rough-cut rendering, and the final approval gate. No live provider calls were used in this verification. The previous reference calibration and the recorded Tide narration remain available separately.

The approved case has an English storyboard, Tide narration, and timed subtitles. The export with game visuals still needs reusable source files for its three segments. The earlier editorial preview is a separate pipeline example. On the trend side, the live sources are Bluesky and Mastodon with English and Japanese examples. Bilibili evidence can be manually imported with its original post URL and timestamp; it is excluded from automatic lifecycle counts. YouTube comments remain gated on project approval.

Use an independently reviewed event-pair sample to compare grouping with the existing rules baseline. Log active human time and compute time separately when reliable time comparisons are available.
