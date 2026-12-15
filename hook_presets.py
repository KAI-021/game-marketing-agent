PRESETS = {
    "identityv": {
        "id": "identityv-action-first",
        "title": "Show the moment first",
        "opening_line": "Did you catch what changed?",
        "first_three_seconds": "Open on the clearest real shot of the approved moment. Put the question on screen before explaining it.",
        "payoff": "Replay or contextualize that moment, then explain one verified reason it matters to a player.",
    },
    "genshin": {
        "id": "genshin-player-impact",
        "title": "Show what changes for players",
        "opening_line": "What changes for players?",
        "first_three_seconds": "Open on one genuine gameplay or interface detail tied to the topic. Compare two shots only when the change is verified.",
        "payoff": "Explain the practical impact on one player decision, using the cited post or announcement.",
    },
}


def selected_preset(game, references, prefer_preset=False):
    return PRESETS.get(game) if prefer_preset or not references else None
