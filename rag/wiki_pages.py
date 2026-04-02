"""
Curated list of Wikipedia articles that form the F1 knowledge base.
Organised by topic so it is easy to extend.
"""

WIKI_PAGES: list[dict] = [
    # ── Rules & Regulations ───────────────────────────────────────────────
    {"title": "Formula One regulations",             "category": "regulations"},
    {"title": "Formula One technical regulations",   "category": "regulations"},
    {"title": "Formula One sporting regulations",    "category": "regulations"},
    {"title": "Formula One budget cap",              "category": "regulations"},
    {"title": "FIA",                                 "category": "regulations"},
    {"title": "Penalty (motorsport)",                "category": "regulations"},
    {"title": "Track limits",                        "category": "regulations"},
    {"title": "Drive-through penalty",               "category": "regulations"},
    {"title": "Safety car",                          "category": "regulations"},
    {"title": "Virtual safety car",                  "category": "regulations"},
    {"title": "Red flag (motorsport)",               "category": "regulations"},
    {"title": "DRS (Formula One)",                   "category": "regulations"},
    {"title": "Parc fermé",                          "category": "regulations"},

    # ── Sport History ─────────────────────────────────────────────────────
    {"title": "Formula One",                         "category": "history"},
    {"title": "History of Formula One",              "category": "history"},
    {"title": "Formula One World Championship",      "category": "history"},
    {"title": "List of Formula One World Drivers' Champions", "category": "history"},
    {"title": "List of Formula One World Constructors' Champions", "category": "history"},

    # ── Race Format & Procedures ──────────────────────────────────────────
    {"title": "Formula One race weekend",            "category": "format"},
    {"title": "Formula One qualifying",              "category": "format"},
    {"title": "Sprint race (Formula One)",           "category": "format"},
    {"title": "Pit stop",                            "category": "format"},
    {"title": "Formation lap",                       "category": "format"},
    {"title": "Flag (motorsport)",                   "category": "format"},

    # ── Car & Technology ──────────────────────────────────────────────────
    {"title": "Formula One car",                     "category": "technical"},
    {"title": "Ground effect (cars)",                "category": "technical"},
    {"title": "KERS",                                "category": "technical"},
    {"title": "MGU-K",                               "category": "technical"},
    {"title": "MGU-H",                               "category": "technical"},
    {"title": "Power unit (Formula One)",            "category": "technical"},
    {"title": "Tyre regulations in Formula One",     "category": "technical"},
]
