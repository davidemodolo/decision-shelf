"""English language pack: spoken English about physical video games and trading cards.

Patterns run on text folded by ``text.fold`` (lowercase, no accents, straight apostrophes).
"""

from __future__ import annotations

import re

from .base import NEVER_MATCHES, DeciderTexts, Language, Rule, SummaryTexts, number_token

_ART = r"(?:(?:the|a|an|its|original)\s+)*"
_BOX = r"(?:box|case|cover|packaging|jewel\s+case)"
_MAN = r"(?:instruction\s+(?:booklet|manual)|instructions?|manual|handbook|booklet)"
_EXTRA = r"(?:booklets|extras?|inserts?|posters?|maps?|stickers?|postcards?|goodies|bonus\s+(?:content|items?))"
_QUALIFIER = r"(?:(?:a\s+(?:little(?:\s+bit)?|bit)|slightly|somewhat|very|really|quite|pretty)\s+)?"
_NEG_VERB = (
    r"(?:without|missing|lacks?|lacking|no|(?:is|are|was|were)\s+missing|"
    r"(?:doesn't|does\s+not|don't|do\s+not|didn't|did\s+not)\s+(?:have|come\s+with|include|came\s+with)|"
    r"(?:has|have|had)\s+no|(?:there\s+is|there's|there\s+are|there\s+was)\s+no|(?:comes|came)\s+without|"
    r"never\s+(?:had|came\s+with))"
)
_NEG_ADV = r"(?:(?:any|even|also|either)\s+)?"
_NEG_AFTER = (
    r"(?:(?:\s+is|\s+are|\s+was|\s+were|'s)?\s+(?:missing|gone|lost|absent|went\s+missing|got\s+lost|"
    r"not\s+(?:included|there|present|here|with\s+it)|"
    r"(?:isn't|aren't|wasn't|weren't)\s+(?:included|there|present|here|with\s+it)))"
)
_HAS_VERB = r"(?:with|has|have|had|includes?|included|comes\s+with|came\s+with|there\s+is|there's|there\s+are|got)"
_BOX_DAMAGE = (
    r"(?:damaged|ruined|dented|torn|scratched|scuffed|stained|yellowed|cracked|crushed|broken|worn|"
    r"banged\s+up|beat\s+up|dinged)"
)

_RULES: tuple[Rule, ...] = (
    # ---- 0. explicit negatives (must win over everything else) ----------
    Rule("has_box", False, (
        rf"\b{_NEG_VERB}\s+{_NEG_ADV}{_ART}{_BOX}\s+(?:and|or|nor|and\s+no|or\s+any)\s+{_ART}{_MAN}\b",
    ), 0.96, order=0, also=(("has_manual", False),)),
    Rule("has_box", False, (
        rf"\b{_NEG_VERB}\s+{_NEG_ADV}{_ART}{_BOX}\b",
        rf"\b{_ART}{_BOX}{_NEG_AFTER}\b",
        r"\b(?:disc|disk|cd|dvd|cartridge|cart|game)\s+only\b(?!\s+(?:has|have|had|works|plays|came))",
        r"\b(?:just|only)\s+(?:the\s+)?(?:disc|disk|cd|dvd|cartridge|cart|game)\b"
        r"(?!\s+(?:has|have|had|works|plays|came))",
        r"\bloose\b",
    ), 0.96, order=0),
    Rule("has_manual", False, (
        rf"\b{_NEG_VERB}\s+{_NEG_ADV}{_ART}{_MAN}\b",
        rf"\b{_ART}{_MAN}{_NEG_AFTER}\b",
    ), 0.96, order=0),
    Rule("has_extras", False, (
        rf"\b{_NEG_VERB}\s+{_NEG_ADV}{_ART}{_EXTRA}\b",
        rf"\b{_ART}{_EXTRA}{_NEG_AFTER}\b",
    ), 0.92, order=0),
    Rule("sealed", False, (
        r"\b(?:not|isn't|wasn't|no\s+longer)\s+(?:(?:been|still|factory|anymore)\s+)*"
        r"(?:sealed|shrink\s*wrapped|wrapped)\b",
        r"\bunsealed\b",
        r"\bunwrapped\b",
        r"\balready\s+(?:been\s+)?opened\b",
        r"\b(?:has|have)\s+been\s+opened\b",
        r"\b(?:was|is)\s+opened\b",
        r"\bshrink\s*wrap\s+(?:is\s+)?(?:removed|gone|off)\b",
        r"\bout\s+of\s+(?:the\s+)?shrink\s*wrap\b",
    ), 0.94, order=0),
    Rule("has_game", False, (
        r"\b(?:just|only)\s+(?:the\s+)?(?:box|case|manual|instructions)\b",
        r"\b(?:box|case|manual)\s+only\b",
        r"\bempty\s+(?:box|case)\b",
        r"\b(?:no|without|missing)\s+(?:the\s+)?(?:game|disc|disk|cartridge|cart)\b",
        r"\b(?:game|disc|disk|cartridge|cart)\s+(?:is\s+)?missing\b",
    ), 0.99, order=0),

    # ---- 1. packaging positives ----------------------------------------
    Rule("sealed", True, (
        r"\b(?:still\s+)?(?:factory\s+)?sealed\b",
        r"\b(?:brand\s+)?new\s+(?:and|&)\s+(?:factory\s+)?sealed\b",
        r"\bbrand\s+new\b",
        r"\bnew\s+in\s+(?:the\s+)?(?:box|shrink\s*wrap|wrap|plastic)\b",
        r"\bnib\b",
        r"\bunopened\b",
        r"\bnever\s+(?:been\s+)?opened\b",
        r"\bstill\s+(?:in\s+)?(?:the\s+)?(?:shrink\s*wrap|shrink|plastic|cellophane|wrapped)\b",
        r"\bshrink\s*wrap(?:ped)?\b",
    ), 0.96, order=1,
        also=(("has_box", True), ("has_manual", True))),
    Rule("has_box", True, (
        rf"\b{_BOX}\s+(?:is\s+|are\s+)?{_QUALIFIER}{_BOX_DAMAGE}\b",
        rf"\b{_QUALIFIER}{_BOX_DAMAGE}\s+{_BOX}\b",
    ), 0.95, order=1,
        also=(("notes", "Box slightly ruined"),)),
    Rule("has_box", True, (
        rf"\bwith\s+(?:both\s+)?{_ART}{_BOX}\s+(?:and|&)\s+{_ART}{_MAN}\b",
        rf"\b{_BOX}\s+and\s+{_ART}{_MAN}\b",
    ), 0.94, order=1, also=(("has_manual", True),)),
    Rule("complete", True, (
        r"\bfully\s+complete\b",
        r"\bcomplete\b(?!\s+(?:edition|collection|series|saga|trilogy|bundle|pack)\b)",
        r"\bcib\b",
        r"\bwith\s+everything\b",
        r"\bhas\s+everything\b",
        r"\beverything\s+(?:is\s+)?(?:included|there|here|present|with\s+it)\b",
    ), 0.93, order=1,
        also=(("has_box", True), ("has_manual", True))),
    Rule("has_box", True, (
        rf"\b{_HAS_VERB}\s+(?:also\s+|both\s+)?{_ART}{_BOX}\b",
        rf"\b{_BOX}\s+(?:is\s+)?(?:included|there|present)\b",
        r"\bboxed\b",
        r"\bin\s+(?:the\s+|its\s+)?(?:original\s+)?box\b",
        r"\bwith\s+(?:the\s+)?sleeve\b",
    ), 0.93, order=1),
    Rule("has_manual", True, (
        rf"\b{_HAS_VERB}\s+(?:also\s+|both\s+)?{_ART}{_MAN}\b",
        rf"\b{_MAN}\s+(?:is\s+|are\s+)?(?:included|there|present|with\s+it)\b",
    ), 0.93, order=1),
    Rule("has_extras", True, (
        rf"\b{_HAS_VERB}\s+(?:also\s+|both\s+)?(?:all\s+the\s+|any\s+)?{_ART}{_EXTRA}\b",
        r"\bwith\s+(?:an?\s+)?(?:extra|bonus)\s+steelbook\b",
        rf"\b(?:and|plus)\s+{_ART}{_EXTRA}\b",
    ), 0.92, order=1),
    Rule("copy_phrase", True, (
        r"\b(?:a\s+)?(?:second|third|extra|spare|duplicate)\s+copy\b",
        r"\banother\s+copy\b",
        r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+cop(?:ies|y)\b",
    ), 0.90, order=1),
    Rule("new_item_cue", True, (
        r"\b(?:the\s+)?next\s+(?:one\s+)?(?:is|up)\b",
        r"\b(?:moving|move)\s+on\s+to\b",
        r"\blet's\s+(?:move|go)\s+(?:on\s+)?to\b",
        r"\bon\s+to\s+the\s+next\b",
    ), 0.90, order=1),

    # ---- 2. editions ---------------------------------------------------
    Rule("edition", "Steelbook Edition", (r"\bsteel\s*-?\s*book\b",), 0.96, order=2),
    Rule("edition", "Game of the Year", (
        r"\bgoty\b", r"\bgame\s+of\s+the\s+year(?:\s+edition)?\b",
    ), 0.95, order=2),
    Rule("edition", "Collector's Edition", (r"\bcollector'?s?(?:\s+edition)?\b",), 0.95, order=2),
    Rule("edition", "Playstation Hits", (
        r"\bplay\s*station\s+hits\b", r"\bgreatest\s+hits\b", r"\bhits\s+(?:version|edition|range)\b",
    ), 0.95, order=2),
    Rule("edition", "Platinum", (r"\bplatinum\s+(?:edition|hits|range|collection)\b",), 0.94, order=2),
    Rule("edition", "Players Choice / Nintendo Selects", (
        r"\bplayers?\s*'?\s*choice\b", r"\bnintendo\s+selects\b", r"\bselects\b",
    ), 0.94, order=2),
    Rule("edition", "Classics", (r"\bclassics\b", r"\bessentials\b", r"\bbest\s+sellers?\b"), 0.92, order=2),
    Rule("edition", "Limited Edition", (r"\blimited\s+(?:edition|run)\b",), 0.92, order=2),
    Rule("edition", "Day One Edition", (r"\bday\s*-?\s*one(?:\s+edition)?\b",), 0.93, order=2),
    Rule("edition", "Deluxe Edition", (r"\bdeluxe\s+edition\b",), 0.92, order=2),
    Rule("edition", "Special Edition", (r"\bspecial\s+edition\b",), 0.92, order=2),
    Rule("edition", "Complete Edition", (r"\bcomplete\s+edition\b",), 0.92, order=2),

    # ---- 3. language / region -----------------------------------------
    Rule("language", "ITA", (
        r"\bin\s+italian\b", r"\bitalian(?:\s+(?:version|copy|edition|release))?\b", r"\bita\b",
    ), 0.94, order=3),
    Rule("language", "JAP", (
        r"\bin\s+japanese\b", r"\bjapanese(?:\s+(?:version|copy|edition|release|import))?\b",
        r"\bjap\b", r"\bjpn\b", r"\bntsc\s*-?\s*j\b",
    ), 0.94, order=3),
    Rule("language", "UK", (
        r"\buk(?:\s+(?:version|copy|edition|release))?\b", r"\bbritish\b", r"\bunited\s+kingdom\b",
    ), 0.90, order=3),
    Rule("language", "UK", (
        r"\bin\s+english\b", r"\benglish(?:\s+(?:version|copy|edition|language))?\b",
    ), 0.80, order=3),
    Rule("language", "ESP", (r"\bin\s+spanish\b", r"\bspanish\b", r"\besp\b"), 0.92, order=3),
    Rule("language", "FRA", (r"\bin\s+french\b", r"\bfrench\b", r"\bfra\b"), 0.92, order=3),
    Rule("language", "GER", (r"\bin\s+german\b", r"\bgerman\b", r"\bger\b"), 0.92, order=3),
    Rule("language", "KOR", (r"\bin\s+korean\b", r"\bkorean\b"), 0.93, order=3),
    Rule("language", "CHN", (r"\bin\s+chinese\b", r"\bchinese\b", r"\basian\b"), 0.92, order=3),
    Rule("language", "PAL", (
        r"\bpal\b", r"\beuropean(?:\s+(?:version|copy|edition|release))?\b", r"\beu\s+(?:version|copy|release)\b",
    ), 0.88, order=3),
    Rule("language", "US", (
        r"\bnorth\s+american?\b", r"\bamerican\b", r"\bntsc(?:\s*-?\s*u(?:/c)?)?\b", r"\busa\b",
        r"\bus\s+(?:version|copy|release|edition|import)\b",
        r"\bimported\s+from\s+(?:the\s+)?(?:us|usa|america|united\s+states)\b",
    ), 0.90, order=3),

    # ---- 5. condition words -------------------------------------------
    Rule("condition_score", 10, (
        r"(?:\bin\s+)?(?<!near\s)\bmint(?:\s+condition)?\b", r"\bperfect(?:\s+condition)?\b", r"\blike\s+new\b",
        r"\bas\s+good\s+as\s+new\b", r"\bpristine\b", r"\bflawless\b",
    ), 0.92, order=5),
    Rule("condition_score", 9, (
        r"\bnear\s+mint\b", r"\bexcellent(?:\s+(?:condition|shape))?\b",
        r"\b(?:in\s+)?(?:great|very\s+good)\s+(?:shape|condition)\b", r"\bvery\s+good\b",
    ), 0.92, order=5),
    Rule("condition_score", 7, (
        r"\b(?:in\s+)?good\s+(?:shape|condition)\b", r"\bcondition\s+(?:is\s+)?good\b",
    ), 0.92, order=5),
    Rule("condition_score", 6, (
        r"\bfair(?:\s+condition)?\b", r"\bdecent(?:\s+(?:shape|condition))?\b", r"\bokay\s+(?:shape|condition)\b",
    ), 0.90, order=5),
    Rule("condition_score", 4, (
        r"\bwell\s+(?:used|played|loved|worn)\b", r"\bheavily\s+(?:used|played|worn)\b",
        rf"\b{_QUALIFIER}worn(?:\s+out)?\b", r"\bbeat\s*-?\s*up\b", r"\bbattered\b",
    ), 0.85, order=5),
    Rule("condition_score", 3, (
        r"\bbroken\b", r"\bdestroyed\b", r"\bterrible\b", r"\bawful\b",
        r"\bin\s+(?:bad|poor|terrible)\s+(?:shape|condition)\b",
    ), 0.85, order=5),
    Rule("notes", "Scratches", (
        rf"\b{_QUALIFIER}scratched\b",
        r"\b(?:(?:has|have|with)\s+)?(?:some|a\s+few|a\s+couple\s+of|few|minor|light|a)\s+scratch(?:es)?\b",
        r"\bscratches\b",
    ), 0.85, order=5),

    # ---- 6. bare mentions (weakest; only after everything else) --------
    Rule("has_box", True, (rf"\b{_BOX}\b",), 0.80, order=6),
    Rule("has_manual", True, (r"\bmanual\b", r"\binstructions?\b"), 0.80, order=6),
    Rule("has_extras", True, (r"\bbooklets\b", r"\binserts\b"), 0.78, order=6),
)

_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
_TRAILING_NUMBERS = {word: value for word, value in _NUMBER_WORDS.items() if value >= 2}
_NUMBER = number_token(_NUMBER_WORDS)

_OUT_OF_TEN = r"(?!\s*(?:out\s+of|/|over)\s*(?:10|ten)\b)"

_SCORE_RE = re.compile(
    rf"(?:\b(?:condition|grade|rating|score|rated|about|around|like|an?)\s+)?"
    rf"({_NUMBER})\s*(?:out\s+of|/|over)\s*(?:10|ten)\b"
    rf"|\b(?:condition|grade|rating|score)\s+(?:is\s+|of\s+|at\s+)?(?:an?\s+)?({_NUMBER}){_OUT_OF_TEN}\b"
    rf"|\b(?:(?:i'd|i\s+would|i'll|i\s+will|let's|we'd|we\s+would)\s+)?"
    rf"(?:say|give\s+it|rate\s+it|call\s+it|rated)\s+(?:it'?s\s+|it\s+is\s+)?(?:an?\s+)?({_NUMBER}){_OUT_OF_TEN}\b"
)

_SPLIT_RE = re.compile(
    r"(?:^|\s+|,\s*)(?:and\s+then|and\s+also|and\s+after\s+that|after\s+that|afterwards|additionally|"
    r"then\s+i\s+have|then\s+i've\s+got|i\s+also\s+have|i've\s+also\s+got|also\s+have|there's\s+also|"
    r"there\s+is\s+also|the\s+next\s+(?:one\s+)?is|next\s+(?:one\s+)?is|next\s+up|moving\s+on\s+to|"
    r"let's\s+move\s+on\s+to|second\s+game|second\s+card|third\s+game|another\s+game)\s+",
)

_STOPWORDS = frozenset("""
a an the and or but so well no uh um uhm er erm ah oh hmm mm mhm okay ok yeah yep yes nope nah alright
then now next also too actually sorry wait hold oops whoops correction mean meant same another other
i i'm im i've i'd i'll me my we we've our you your it it's its that that's this these those there there's here
is are was were be been am have has had having got
of for on in at with by about around approximately roughly maybe probably guess think say says said
please thanks thank game games copy copies cartridge cart disc disk cd dvd bluray blu ray
version edition import imported used condition
found bought purchased picked up grabbed received gifted
""".split())

_COMMANDS = (
    ("undo", re.compile(
        r"(?:undo|delete|remove|cancel)\s+(?:that\s+|the\s+)?(?:last|previous)"
        r"(?:\s+(?:one|saved|game|item|entry|card))?|undo(?:\s+(?:that|it))?")),
    ("reopen", re.compile(
        r"(?:reopen|re\s*-?\s*open|edit|open|fix|correct|go\s+back\s+to|back\s+to)\s+(?:the\s+)?(?:last|previous)"
        r"(?:\s+(?:one|saved|game|item|entry|card))?|re\s*-?\s*open(?:\s+(?:that|it))?")),
    ("discard", re.compile(
        r"(?:discard|scrap|trash|throw\s+(?:it\s+)?away|forget|drop|delete|cancel|never\s*mind|start\s+over|clear|"
        r"scratch\s+that)(?:\s+(?:this|that|it|the\s+draft|everything|the\s+game|this\s+one|this\s+game))?")),
    ("save", re.compile(
        r"(?:ok(?:ay)?\s+|alright\s+|all\s+right\s+|good\s+|perfect\s+)?"
        r"(?:save(?:\s+(?:it|this|that|the\s+game|this\s+game|game))?|saved|confirm(?:ed)?|register(?:\s+it)?|"
        r"record\s+(?:it|that)|done|finished|that's\s+it|that\s+is\s+it|that's\s+all|i'm\s+done|i\s+am\s+done|"
        r"i'm\s+finished)(?:\s+(?:please|now))?")),
    ("next", re.compile(
        r"(?:(?:let's\s+go\s+to|go\s+to|move\s+on\s+to|moving\s+on\s+to|on\s+to|let's\s+move\s+on\s+to)\s+"
        r"(?:the\s+)?)?(?:next(?:\s+(?:one|game|item|card))?|another(?:\s+(?:one|game|card))?|"
        r"new\s+(?:game|one|item)|following\s+one)(?:\s+please)?")),
)

_ALIASES: dict[str, tuple[str, str | None, str, str | None]] = {
    "pokemon red": ("Pokemon Red", "GB", "Pokémon", None),
    "pokemon blue": ("Pokemon Blue", "GB", "Pokémon", None),
    "pokemon yellow": ("Pokemon Yellow", "GB", "Pokémon", None),
    "pokemon gold": ("Pokemon Gold", "GBC", "Pokémon", None),
    "pokemon silver": ("Pokemon Silver", "GBC", "Pokémon", None),
    "pokemon crystal": ("Pokemon Crystal", "GBC", "Pokémon", None),
    "pokemon heartgold": ("Pokemon HeartGold Version", "DS", "Pokémon", None),
    "pokemon heart gold": ("Pokemon HeartGold Version", "DS", "Pokémon", None),
    "pokemon soulsilver": ("Pokemon SoulSilver Version", "DS", "Pokémon", None),
    "pokemon soul silver": ("Pokemon SoulSilver Version", "DS", "Pokémon", None),
    "pokemon omega ruby": ("Pokemon Omega Ruby", "3DS", "Pokémon", None),
    "pokemon alpha sapphire": ("Pokemon Alpha Sapphire", "3DS", "Pokémon", None),
    "pokemon emerald": ("Pokemon Emerald Version", "GBA", "Pokémon", None),
    "pokemon ruby": ("Pokemon Ruby Version", "GBA", "Pokémon", None),
    "pokemon sapphire": ("Pokemon Sapphire Version", "GBA", "Pokémon", None),
    "pokemon firered": ("Pokemon FireRed Version", "GBA", "Pokémon", None),
    "pokemon fire red": ("Pokemon FireRed Version", "GBA", "Pokémon", None),
    "pokemon leafgreen": ("Pokemon LeafGreen Version", "GBA", "Pokémon", None),
    "pokemon leaf green": ("Pokemon LeafGreen Version", "GBA", "Pokémon", None),
    "pokemon diamond": ("Pokemon Diamond Version", "DS", "Pokémon", None),
    "pokemon pearl": ("Pokemon Pearl Version", "DS", "Pokémon", None),
    "pokemon platinum": ("Pokemon Platinum Version", "DS", "Pokémon", None),
    "pokemon black": ("Pokemon Black Version", "DS", "Pokémon", None),
    "pokemon white": ("Pokemon White Version", "DS", "Pokémon", None),
    "pokemon black 2": ("Pokemon Black Version 2", "DS", "Pokémon", None),
    "pokemon white 2": ("Pokemon White Version 2", "DS", "Pokémon", None),
    "pokemon sun": ("Pokemon Sun", "3DS", "Pokémon", None),
    "pokemon moon": ("Pokemon Moon", "3DS", "Pokémon", None),
    "pokemon ultra sun": ("Pokemon Ultra Sun", "3DS", "Pokémon", None),
    "pokemon ultra moon": ("Pokemon Ultra Moon", "3DS", "Pokémon", None),
    "pokemon sword": ("Pokemon Sword", "NSW", "Pokémon", None),
    "pokemon shield": ("Pokemon Shield", "NSW", "Pokémon", None),
    "pokemon scarlet": ("Pokemon Scarlet", "NSW", "Pokémon", None),
    "pokemon violet": ("Pokemon Violet", "NSW", "Pokémon", None),
    "pokemon legends arceus": ("Pokemon Legends Arceus", "NSW", "Pokémon", None),
    "explorers of sky": ("Pokemon Mystery Dungeon Explorers of Sky", "DS", "Pokémon Mystery Dungeon", None),
    "explorers of darkness": ("Pokemon Mystery Dungeon Explorers of Darkness", "DS", "Pokémon Mystery Dungeon", None),
    "rescue team dx": ("Pokemon Mystery Dungeon Rescue Team DX", "NSW", "Pokémon Mystery Dungeon", None),
    "gates to infinity": ("Pokemon Mystery Dungeon Gates To Infinity", "3DS", "Pokémon Mystery Dungeon", None),
    "age of calamity": ("Hyrule Warriors: Age of Calamity", "NSW", "", None),
}

_PLATFORM_PATTERNS = {
    "N64": (r"\bnintendo\s+sixty\s*-?\s*four\b",),
    "NSW2": (r"\bswitch\s+two\b",),
    "3DS": (r"\bthree\s+ds\b",),
    "PS1": (r"\bfirst\s+playstation\b",),
    "PS2": (r"\bplay\s*station\s*two\b",),
    "PS3": (r"\bplay\s*station\s*three\b",),
    "PS4": (r"\bplay\s*station\s*four\b",),
    "PS5": (r"\bplay\s*station\s*five\b",),
    "X360": (r"\bxbox\s+three\s*-?\s*sixty\b",),
    "ODY2": (r"\bodyssey\s*two\b",),
    "3DO": (r"\bthree\s+d\s*o\b",),
    "PC": (r"\bfor\s+pc\b", r"\bon\s+pc\b", r"\bpc\s+version\b"),
    "MAC": (r"\bfor\s+mac\b", r"\bon\s+mac\b"),
    "MOBILE": (r"\bmobile\s+phone\b", r"\bcell\s*phone\b", r"\bsmartphone\b"),
}

ENGLISH = Language(
    code="en",
    name="English",
    whisper_language="en",
    whisper_prompt=(
        "Video games and cards: PlayStation, PS2, PS Vita, Xbox 360, Nintendo Switch, "
        "Game Boy Advance, Nintendo DS, 3DS, GameCube, Wii U, Mega Drive, Dreamcast, Pokémon."
    ),
    hallucinations=re.compile(
        r"thanks\s+for\s+watching|thank\s+you\s+for\s+(?:watching|listening)|please\s+subscribe|"
        r"subscribe\s+to\s+(?:my|the)\s+channel|like\s+and\s+subscribe|subtitles\s+by|amara\.org|"
        r"see\s+you\s+(?:next\s+time|in\s+the\s+next)|www\.|\.com\b|^(?:thank\s+you|thanks|you|bye)$",
        re.I,
    ),
    rules=_RULES,
    platform_patterns=_PLATFORM_PATTERNS,
    region_labels={
        "ITA": "Italian",
        "PAL": "PAL (generic Europe)",
        "UK": "English / UK",
        "ESP": "Spanish",
        "FRA": "French",
        "GER": "German",
        "JAP": "Japanese",
        "US": "American / NTSC",
        "KOR": "Korean",
        "CHN": "Chinese / Asia",
    },
    title_aliases=_ALIASES,
    number_words=_NUMBER_WORDS,
    trailing_numbers=_TRAILING_NUMBERS,
    title_one_word="one",
    score_re=_SCORE_RE,
    quantity_re=re.compile(r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+copies\b"),
    split_re=_SPLIT_RE,
    sentence_re=re.compile(
        r"(?<=[.!?…])(?<!\bBros\.)(?<!\bbros\.)(?<!\bDr\.)(?<!\bMr\.)(?<!\bMrs\.)(?<!\bJr\.)(?<!\bVol\.)"
        r"(?<!\bvol\.)(?<!\bSt\.)(?<!\bvs\.)\s+(?=\S)"
    ),
    stopwords=_STOPWORDS,
    title_leading_words=frozenset({"the", "a", "an", "no"}),
    title_leading_word_anywhere=True,
    apostrophe_prefix_re=NEVER_MATCHES,
    title_small_words=frozenset({
        "of", "the", "and", "a", "an", "in", "on", "for", "to", "at", "vs", "or", "with", "from", "by",
    }),
    console_cue_re=re.compile(r"(?:for|on|version|edition|platform|console)\s+$"),
    language_cue_re=re.compile(r"\bin\s+$"),
    commands=_COMMANDS,
    trailing_command_re=re.compile(
        r"(?:[\s,.;]+(?P<save>save(?:\s+(?:it|this))?)|[,.;]\s*(?P<next>next(?:\s+one)?))[\s.!]*$"
    ),
    correction_re=re.compile(
        r"^(?:no\s*[,.]?\s+)?(?:actually|sorry|i\s+mean|i\s+meant|correction|my\s+bad|my\s+mistake|oops|whoops|"
        r"wait|hold\s+on|scratch\s+that|let\s+me\s+correct|make\s+that|that's\s+wrong|that\s+was\s+wrong|"
        r"i\s+was\s+wrong|it's\s+actually|it\s+is\s+actually)\b|^no\s*[,.]"
    ),
    new_item_re=re.compile(
        r"^(?:and\s+)?(?:(?:then|now|okay|ok|so|alright|after\s+that)\s+)?"
        r"(?:next(?:\s+one)?(?:\s+is|\s+up)?|the\s+next\s+(?:one\s+)?(?:is|up)|moving\s+on\s+to|"
        r"let's\s+(?:move|go)\s+(?:on\s+)?to|on\s+to|then\s+(?:i|we)\s+have|"
        r"(?:i|we)\s+(?:also\s+)?have\s+another|(?:i|we)\s+also\s+have\s+(?:a|an|the)|"
        r"another\s+(?:game|card|one)|a\s+(?:new|different)\s+(?:game|card))\b"
    ),
    clone_re=re.compile(
        r"\b(?:another\s+copy|(?:a\s+)?(?:second|third|extra|spare|duplicate)\s+copy|(?:the\s+)?same\s+game|"
        r"(?:the\s+)?same\s+one\s+(?:for|on)|i\s+(?:also\s+)?(?:have|got|own)\s+(?:it|this|that)|"
        r"(?:have|got)\s+it\s+(?:for|on)\s+[\w\s]{1,20}?\s+(?:too|as\s+well)|also\s+(?:for|on)\s+(?:the\s+)?\w)"
    ),
    card_hint_re=re.compile(
        r"\b(?:card|cards|trading\s+card|holo|reverse|foil|graded|psa|bgs|cgc|first\s+edition|1st\s+edition|"
        r"shadowless|full\s*art|fullart|alt\s+art)\b"
    ),
    card_number_re=re.compile(
        rf"(?:\bnumber|\bno\.?|\bnum\.?|#)\s*({_NUMBER})\s*(?:out\s+of|of|/|over)\s*({_NUMBER})\b"
        rf"|\b({_NUMBER})\s*/\s*({_NUMBER})\b"
    ),
    card_grade_word_re=re.compile(r"\b(?:graded|grade|grading)\s+(?:at\s+|a\s+|of\s+)?(\d{1,2}(?:[.,]\d)?)\b"),
    card_set_re=re.compile(
        r"(?<!\bbase\s)\b(?:set|expansion|series)\s+(?!in\b)([a-z0-9'\-\s]{3,40}?)"
        r"(?=\s+(?:number|num|in|for|with|card|holo|reverse|graded|psa|bgs|cgc)\b|[,.]|$)"
    ),
    card_variants=(
        (r"\bfirst\s*edition\b|\b1st\s+edition\b", "1st Edition"),
        (r"\bshadowless\b", "Shadowless"),
        (r"\bfull\s*art\b|\bfullart\b", "Full Art"),
        (r"\balt\s*art\b", "Alt Art"),
        (r"\breverse\s*holo(?:foil)?\b|\bholo\s*reverse\b|\breverse\b", "Reverse Holo"),
        (r"\bholo(?:graphic|foil)?\b|\bfoil\b", "Holo"),
    ),
    card_conditions=(
        (r"\bnear\s*mint\b|\bnm\b|\bmint\b", "NM"),
        (r"\bexcellent\b|\bex\b", "EX"),
        (r"\blight(?:ly)?\s*play\w*\b|\blp\b", "LP"),
        (r"\bgood\b|\bgd\b", "GD"),
        (r"\b(?:moderately\s+)?played\b|\bpl\b|\bmp\b", "PL"),
        (r"\bpoor\b|\bhp\b|\bheavily\s+played\b|\bdamaged\b", "PO"),
    ),
    card_stopwords=frozenset({"card", "cards", "trading", "pokemon", "magic", "yugioh", "ygo"}),
    cues={
        "box": re.compile(r"box|case|cover|sleeve|disc|disk|cartridge|\bcart\b|complete|cib|packag|loose"),
        "manual": re.compile(r"manual|instruction|booklet|complete|cib|everything"),
        "extras": re.compile(r"booklet|extra|sticker|poster|map|postcard|insert|bonus|complete|cib|everything"),
        "sealed": re.compile(r"sealed|unopened|shrink|wrapped|brand\s+new|factory|\bnib\b"),
        "edition": re.compile(
            r"edition|steelbook|collector|deluxe|hits|special|goty|game\s+of\s+the\s+year|day\s*one|"
            r"limited|platinum|selects|classics|choice"
        ),
        "language": re.compile(
            r"language|region|version|import|europe|\bpal\b|ntsc|printed|japan|american|english|italian|"
            r"french|german|spanish|korean|chinese|\buk\b|\bus\b|\busa\b"
        ),
        "card_condition": re.compile(r"condition|shape|worn|damaged|perfect|scratch|played|mint"),
    },
    decider=DeciderTexts(
        card_language="What language is this card printed in?",
        card_set="Which set or expansion does this card belong to?",
        card_condition="What condition is the card in (ungraded)?",
        console="Which console is this video game for?",
        game_language="Which language or region is this copy of the game?",
        has_box="Does the item include the original box?",
        has_manual="Is the manual or instruction booklet included?",
        has_extras="Are there booklets or extras besides the manual?",
        sealed="Is this copy still sealed?",
        edition="Which edition is it?",
        standard_edition="Standard edition",
        new_item_state=(
            "I am cataloguing my collection by voice.\n"
            "Item in the draft: {summary}\n"
            "New sentence spoken: \"{text}\""
        ),
        new_item_question=(
            "Does the new sentence introduce a different item from the one in the draft "
            "(and is not adding or correcting details of the draft)?"
        ),
    ),
    summary=SummaryTexts(
        untitled="(untitled)", box="box", manual="manual", sealed="sealed", yes="yes", no="no",
    ),
    example_sentence="Dark Souls for Xbox 360, with the box, no manual",
    voice_hints=(
        "save", "next", "discard", "undo last", "reopen last",
        "actually… / sorry, I meant…", "I also have it for…",
    ),
)
