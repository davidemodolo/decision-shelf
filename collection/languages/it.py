"""Italian language pack: the spoken-Italian vocabulary, rules and prompts."""

from __future__ import annotations

import re

from .base import DeciderTexts, Language, Rule, SummaryTexts, number_token

_ART = r"(?:(?:il|lo|la|le|i|gli|l')\s*)?"
_BOX = r"(?:scatola|custodia|confezione|box|cover)"
_MAN = r"(?:istruzioni|manuale|libretto\s+di\s+istruzioni)"
_NEG_VERB = (
    r"(?:senza|manca(?:no)?|mancherebbe(?:ro)?|non\s+(?:ha|ho|c'?e|ci\s+sono|ce\s+l'?ho|c'?ha|ce\s+l'?ha|"
    r"abbiamo|hanno|include|ha\s+piu|ho\s+piu|c'?e\s+piu))"
)
_NEG_ADV = r"(?:(?:piu|neanche|nemmeno|neppure|anche)\s+)?"
_NEG_AFTER = r"(?:non\s+(?:c'?e|ci\s+sono|ce\s+l'?ho|l'?ho)|manca(?:no)?|mancant[ei]|assent[ei]|pers[oaie]|non\s+pervenut[oaie])"


_RULES: tuple[Rule, ...] = (
    # ---- 0. explicit negatives (must win over everything else) ----------
    Rule("has_box", False, (
        rf"\bsenza\s+{_ART}{_BOX}\s+(?:e|ne)\s+{_ART}{_MAN}\b",
        rf"\b{_NEG_VERB}\s+{_NEG_ADV}{_ART}{_BOX}\s+(?:e|ne)\s+{_ART}{_MAN}\b",
    ), 0.96, order=0, also=(("has_manual", False),)),
    Rule("has_box", False, (
        rf"\b{_NEG_VERB}\s+{_NEG_ADV}{_ART}{_BOX}\b",
        rf"\b{_ART}{_BOX}\s+{_NEG_AFTER}\b",
        r"\bno\s+(?:scatola|custodia|box)\b",
        r"\bsolo\s+(?:il\s+)?(?:disco|cd|dvd)\b",
        r"\bsolo\s+(?:la\s+)?cartuccia\b",
        r"\bsolo\s+(?:il\s+)?gioco\b",
        r"\bcartuccia\s+sciolta\b",
        r"\bdisco\s+sciolto\b",
        r"\bloose\b",
        r"\blos[oa]\b",
    ), 0.96, order=0),
    Rule("has_manual", False, (
        rf"\b{_NEG_VERB}\s+{_NEG_ADV}{_ART}{_MAN}\b",
        rf"\b{_ART}{_MAN}\s+{_NEG_AFTER}\b",
        r"\bno\s+(?:manuale|istruzioni)\b",
        r"\bprivo\s+di\s+(?:manuale|istruzioni)\b",
    ), 0.96, order=0),
    Rule("has_extras", False, (
        rf"\b{_NEG_VERB}\s+{_NEG_ADV}{_ART}(?:librett[oi]|extra|inserti|poster|mappa|adesivi)\b",
        rf"\b{_ART}(?:librett[oi]|extra|inserti)\s+{_NEG_AFTER}\b",
    ), 0.92, order=0),
    Rule("sealed", False, (
        r"\bnon\s+(?:e\s+)?(?:piu\s+)?sigill?at[oaie]\b",
        r"\bnon\s+(?:e\s+)?(?:piu\s+)?incellofanat[oaie]\b",
        r"\bgia\s+apert[oaie]\b",
        r"\b(?:e\s+)?stat[oaie]\s+apert[oaie]\b",
        r"\bsmontat[oaie]\s+dalla\s+pellicola\b",
    ), 0.94, order=0),
    Rule("has_game", False, (
        r"\bsolo\s+(?:la\s+)?scatola\b",
        r"\bscatola\s+vuota\b",
        r"\bsolo\s+(?:il\s+)?manuale\b",
        r"\bnon\s+c'?e\s+(?:il\s+)?(?:gioco|disco|cartuccia)\b",
        r"\bmanca\s+(?:il\s+)?(?:gioco|disco|cartuccia)\b",
    ), 0.99, order=0),

    # ---- 1. packaging positives ----------------------------------------
    Rule("sealed", True, (
        r"\bsigill?at[oaie]\b",
        r"\bsealed\b",
        r"\bincellofanat[oaie]\b",
        r"\bancora\s+imballat[oaie]\b",
        r"\bmai\s+apert[oaie]\b",
        r"\bnuovo\s+di\s+zecca\b",
    ), 0.96, order=1,
        also=(("has_box", True), ("has_manual", True))),
    Rule("has_box", True, (
        r"\b(?:scatola|box|confezione|custodia)\s+"
        r"(?:(?:e\s+)?(?:un\s+po'?|un\s+pochino|leggermente|abbastanza|molto|parecchio)\s+)?"
        r"(?:rovinat|ammaccat|strappat|graffiat|macchiat|sporcat|ingiallit|rott|crepat|segnat)\w*\b",
        r"\bbox\s+(?:slightly\s+)?(?:ruined|damaged)\b",
    ), 0.95, order=1,
        also=(("notes", "Box slightly ruined"),)),
    Rule("has_box", True, (
        rf"\bcon\s+{_ART}{_BOX}\s+e\s+{_ART}{_MAN}\b",
        rf"\b{_BOX}\s+e\s+{_ART}{_MAN}\b",
    ), 0.94, order=1, also=(("has_manual", True),)),
    Rule("complete", True, (
        r"\bcomplet[oaie]\b",
        r"\bcib\b",
        r"\bcon\s+tutto\b",
        r"\btutto\s+incluso\b",
        r"\bc'?e\s+tutto\b",
    ), 0.93, order=1,
        also=(("has_box", True), ("has_manual", True))),
    Rule("has_box", True, (
        rf"\b(?:con|ha|ho|aveva|c'?e|include|incluso|inclusa)\s+(?:anche\s+)?{_ART}{_BOX}\b",
        r"\bscatolat[oaie]\b",
        r"\bcon\s+(?:il\s+)?case\b",
        r"\bcon\s+(?:la\s+)?sleeve\b",
        r"\bin\s+scatola\b",
    ), 0.93, order=1),
    Rule("has_manual", True, (
        rf"\b(?:con|ha|ho|c'?e|ci\s+sono|include|incluso|inclusi)\s+(?:anche\s+)?{_ART}{_MAN}\b",
        r"\bmanuale\s+inclus[oa]\b",
        r"\bistruzioni\s+inclus[ei]\b",
        r"\bcon\s+(?:il\s+)?libretto\b",
    ), 0.93, order=1),
    Rule("has_extras", True, (
        r"\b(?:con|e|ha|ho|ci\s+sono|c'?e)\s+(?:anche\s+)?(?:i\s+|il\s+)?librett[oi]\b",
        r"\b(?:con|ha|ho|ci\s+sono|c'?e)\s+(?:anche\s+)?(?:gli?\s+)?(?:extra|inserti|gadget)\b",
        r"\bcon\s+(?:gli\s+)?adesivi\b",
        r"\bcon\s+(?:il\s+)?poster\b",
        r"\bcon\s+(?:le\s+)?cartoline\b",
        r"\bcon\s+(?:la\s+)?mappa\b",
        r"\bcon\s+(?:la\s+)?steelbook\s+in\s+piu\b",
    ), 0.92, order=1),

    # ---- 2. editions ---------------------------------------------------
    Rule("edition", "Steelbook Edition", (r"\bsteel\s*-?\s*book\b",), 0.96, order=2),
    Rule("edition", "Game of the Year", (
        r"\bgoty\b", r"\bgioco\s+dell'?anno\b", r"\bgame\s+of\s+the\s+year\b",
    ), 0.95, order=2),
    Rule("edition", "Collector's Edition", (
        r"\bcollector'?s?(?:\s+edition)?\b", r"\bda\s+collezione\b", r"\bedizione\s+(?:per\s+)?collezionisti\b",
    ), 0.95, order=2),
    Rule("edition", "Playstation Hits", (
        r"\bplay\s*station\s+hits\b", r"\bversione\s+hits\b",
    ), 0.95, order=2),
    Rule("edition", "Platinum", (r"\bplatinum\b", r"\bplatino\s+(?:edition|edizione)\b"), 0.94, order=2),
    Rule("edition", "Players Choice / Nintendo Selects", (
        r"\bplayers?\s*'?\s*choice\b", r"\bnintendo\s+selects\b", r"\bselects\b",
    ), 0.94, order=2),
    Rule("edition", "Classics", (r"\bclassics\b", r"\bessentials\b", r"\bbest\s+sellers?\b"), 0.92, order=2),
    Rule("edition", "Limited Edition", (
        r"\bedizione\s+limitata\b", r"\blimited\s+edition\b", r"\blimited\s+run\b",
    ), 0.92, order=2),
    Rule("edition", "Day One Edition", (r"\bday\s*-?\s*one\b",), 0.93, order=2),
    Rule("edition", "Deluxe Edition", (r"\bdeluxe\s+edition\b", r"\bedizione\s+deluxe\b"), 0.92, order=2),
    Rule("edition", "Special Edition", (
        r"\bedizione\s+speciale\b", r"\bspecial\s+edition\b",
    ), 0.92, order=2),
    Rule("edition", "Complete Edition", (
        r"\bcomplete\s+edition\b", r"\bedizione\s+completa\b",
    ), 0.92, order=2),

    # ---- 3. language / region -----------------------------------------
    Rule("language", "ITA", (
        r"\bin\s+italiano\b", r"\bitalian[oaie]\b", r"\bversione\s+italiana\b", r"\bita\b",
    ), 0.94, order=3),
    Rule("language", "JAP", (
        r"\bgiappones[ei]\b", r"\bin\s+giapponese\b", r"\bjap\b", r"\bjpn\b", r"\bntsc\s*-?\s*j\b",
    ), 0.94, order=3),
    Rule("language", "UK", (
        r"\binglese\b", r"\bregno\s+unito\b", r"\buk\b",
    ), 0.90, order=3),
    Rule("language", "ESP", (r"\bspagnol[oaie]\b", r"\besp\b"), 0.92, order=3),
    Rule("language", "FRA", (r"\bfrances[ei]\b", r"\bfra\b"), 0.92, order=3),
    Rule("language", "GER", (r"\btedesc[oaie]\b", r"\bger\b"), 0.92, order=3),
    Rule("language", "KOR", (r"\bcorean[oaie]\b",), 0.93, order=3),
    Rule("language", "CHN", (r"\bcines[ei]\b", r"\basiatic[oaie]\b"), 0.92, order=3),
    Rule("language", "PAL", (r"\bpal\b", r"\bversione\s+europea\b", r"\beurope[oaie]\b"), 0.88, order=3),
    Rule("language", "US", (
        r"\bamerican[oaie]\b", r"\bntsc\b", r"\bversione\s+usa\b", r"\busa\b", r"\bimportat[oaie]\s+dall?'?america\b",
    ), 0.90, order=3),


    # ---- 5. condition words -------------------------------------------
    Rule("condition_score", 10, (
        r"\bperfett[oaie]\b", r"\bcome\s+nuov[oaie]\b", r"\bmint\b",
        r"\bcondizioni\s+da\s+dieci\b", r"\bpari\s+al\s+nuovo\b",
    ), 0.92, order=5),
    Rule("condition_score", 9, (
        r"\bcondizioni\s+ottime\b", r"\bottime\s+condizioni\b", r"\bottim[oaie]\s+stat[oi]\b",
        r"\bin\s+ottimo\s+stato\b",
    ), 0.92, order=5),
    Rule("condition_score", 7, (
        r"\bcondizioni\s+buone\b", r"\bbuone\s+condizioni\b", r"\bbuon[oaie]?\s+stat[oi]\b",
        r"\bin\s+buono\s+stato\b",
    ), 0.92, order=5),
    Rule("condition_score", 6, (
        r"\bcondizioni\s+discrete\b", r"\bdiscret[oaie]\b",
    ), 0.90, order=5),
    Rule("condition_score", 4, (
        r"\bvissut[oaie]\b", r"\busurat[oaie]\b", r"\bmalconc[io]\w*\b",
    ), 0.85, order=5),
    Rule("condition_score", 3, (r"\brott[oaie]\b", r"\bdistrutt[oaie]\b", r"\bpessim[oaie]\b"), 0.85, order=5),
    Rule("notes", "Graffi", (
        r"\b(?:(?:un\s+po'?|leggermente|molto|tutto)\s+)?graffiat[oaie]\b",
        r"\b(?:ha\s+)?(?:qualche|dei|alcuni|un\s+po'?\s+di|un)\s+graffi[o]?\b",
    ), 0.85, order=5),

    # ---- 6. bare mentions (weakest; only after everything else) --------
    Rule("has_box", True, (rf"\b{_BOX}\b", r"\bscatola\b"), 0.80, order=6),
    Rule("has_manual", True, (r"\bistruzioni\b", r"\bmanuale\b"), 0.80, order=6),
    Rule("has_extras", True, (r"\blibretti\b", r"\binserti\b"), 0.78, order=6),
)


_NUMBER_WORDS = {
    "zero": 0,
    "un": 1,
    "uno": 1,
    "una": 1,
    "due": 2,
    "tre": 3,
    "quattro": 4,
    "cinque": 5,
    "sei": 6,
    "sette": 7,
    "otto": 8,
    "nove": 9,
    "dieci": 10,
}

_TRAILING_NUMBERS = {"due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6,
                     "sette": 7, "otto": 8, "nove": 9, "dieci": 10}

_NUMBER = number_token(_NUMBER_WORDS)

_SCORE_RE = re.compile(
    rf"(?:\b(?:condizioni?|voto|direi|direi\s+un|un|una|gli\s+do|darei|da)\s+)?"
    rf"({_NUMBER})\s*(?:su|/)\s*(?:10|dieci)\b"
    rf"|\b(?:condizioni?|voto|stato)\s+(?:da\s+)?({_NUMBER})\b"
    rf"|\b(?:direi|gli\s+do|darei|diamo)\s+(?:un\s+|una\s+)?({_NUMBER})\b"
)


_REGION_LABELS = {
    "ITA": "Italiano",
    "PAL": "PAL (Europa generico)",
    "UK": "Inglese / UK",
    "ESP": "Spagnolo",
    "FRA": "Francese",
    "GER": "Tedesco",
    "JAP": "Giapponese",
    "US": "Americano / NTSC",
    "KOR": "Coreano",
    "CHN": "Cinese / Asia",
}

_TITLE_ALIASES: dict[str, tuple[str, str | None, str, str | None]] = {
    "rosso": ("Pokemon Red", "GB", "Pokémon", "pokemon"),
    "blu": ("Pokemon Blue", "GB", "Pokémon", "pokemon"),
    "giallo": ("Pokemon Yellow", "GB", "Pokémon", "pokemon"),
    "oro": ("Pokemon Gold", "GBC", "Pokémon", "pokemon"),
    "argento": ("Pokemon Silver", "GBC", "Pokémon", "pokemon"),
    "cristallo": ("Pokemon Crystal", "GBC", "Pokémon", "pokemon"),
    "oro heartgold": ("Pokemon HeartGold Version", "DS", "Pokémon", "pokemon"),
    "argento soulsilver": ("Pokemon SoulSilver Version", "DS", "Pokémon", "pokemon"),
    "rubino omega": ("Pokemon Omega Ruby", "3DS", "Pokémon", "pokemon"),
    "zaffiro alpha": ("Pokemon Alpha Sapphire", "3DS", "Pokémon", "pokemon"),
    "smeraldo": ("Pokemon Emerald Version", "GBA", "Pokémon", "pokemon"),
    "rubino": ("Pokemon Ruby Version", "GBA", "Pokémon", "pokemon"),
    "zaffiro": ("Pokemon Sapphire Version", "GBA", "Pokémon", "pokemon"),
    "rosso fuoco": ("Pokemon FireRed Version", "GBA", "Pokémon", "pokemon"),
    "verde foglia": ("Pokemon LeafGreen Version", "GBA", "Pokémon", "pokemon"),
    "diamante": ("Pokemon Diamond Version", "DS", "Pokémon", "pokemon"),
    "perla": ("Pokemon Pearl Version", "DS", "Pokémon", "pokemon"),
    "platino": ("Pokemon Platinum Version", "DS", "Pokémon", "pokemon"),
    "nero": ("Pokemon Black Version", "DS", "Pokémon", "pokemon"),
    "bianco": ("Pokemon White Version", "DS", "Pokémon", "pokemon"),
    "nera 2": ("Pokemon Black Version 2", "DS", "Pokémon", "pokemon"),
    "bianca 2": ("Pokemon White Version 2", "DS", "Pokémon", "pokemon"),
    "sole": ("Pokemon Sun", "3DS", "Pokémon", "pokemon"),
    "luna": ("Pokemon Moon", "3DS", "Pokémon", "pokemon"),
    "ultrasole": ("Pokemon Ultra Sun", "3DS", "Pokémon", "pokemon"),
    "ultraluna": ("Pokemon Ultra Moon", "3DS", "Pokémon", "pokemon"),
    "spada": ("Pokemon Sword", "NSW", "Pokémon", "pokemon"),
    "scudo": ("Pokemon Shield", "NSW", "Pokémon", "pokemon"),
    "scarlatto": ("Pokemon Scarlet", "NSW", "Pokémon", "pokemon"),
    "violetto": ("Pokemon Violet", "NSW", "Pokémon", "pokemon"),
    "leggende arceus": ("Pokemon Legends Arceus", "NSW", "Pokémon", "pokemon"),
    "esploratori del cielo": ("Pokemon Mystery Dungeon Explorers of Sky", "DS", "Pokémon Mystery Dungeon", None),
    "esploratori dell'oscurita": ("Pokemon Mystery Dungeon Explorers of Darkness", "DS", "Pokémon Mystery Dungeon", None),
    "squadra di soccorso": ("Pokemon Mystery Dungeon Rescue Team DX", "NSW", "Pokémon Mystery Dungeon", None),
    "i portali sull'infinito": ("Pokemon Mystery Dungeon Gates To Infinity", "3DS", "Pokémon Mystery Dungeon", None),
    "richiamo dello spettro": ("Professor Layton and the Last Specter", "DS", "Professor Layton", None),
    "futuro perduto": ("Professor Layton and the Unwound Future", "DS", "Professor Layton", None),
    "scrigno di pandora": ("Professor Layton and The Diabolical Box", "DS", "Professor Layton", None),
    "eredita degli aslant": ("Professor Layton and the Azran Legacy", "3DS", "Professor Layton", None),
    "maschera dei miracoli": ("Professor Layton and the Miracle Mask", "3DS", "Professor Layton", None),
    "era calamita": ("Hyrule Warriors: Age of Calamity", "NSW", "", None),
    "l'era della calamita": ("Hyrule Warriors: Age of Calamity", "NSW", "", None),
}

_SPLIT_RE = re.compile(
    r"(?:^|\s+|,\s*)(?:e\s+poi|e\s+inoltre|inoltre|poi\s+ho|poi\s+c'?e|dopodiche|"
    r"secondo\s+gioco|seconda\s+carta|terzo\s+gioco|aggiungi\s+anche|"
    r"ho\s+anche|ci\s+sarebbe\s+anche|altro\s+gioco|passiamo\s+a|il\s+prossimo\s+e|poi\s+lo|poi\s+la)\s+",
)

_STOPWORDS = frozenset("""
a ad al allo alla alle ai agli all anche ancora allora altro altra anzi appena aspetta
avevo aveva avere bah be beh bene bello bella c ce ci cioe come comunque con copia
cosa credo d da dal dalla dai dei degli del della delle dello di diciamo direi dopo dunque
e ed eh ehm ecco era esatto fatto gia gioco giochi gli ha hai hanno ho i il in inoltre
insomma invece io l la le li lo ma mah me mi mia mie miei mio molto ne no non nuovo nuova
o ok okay ora per pero perche perfetto piu poi poco praticamente prima proprio pure qua
quale quello quella questo questa qui quindi registra salva sarebbe scusa se sembra si
sia sbagliato sbagliata sono sta stato stessa stesso sto su sul sulla tipo titolo tra
tutto tutti uh uhm un una uno usato usata va vabbe vediamo versione videogioco vorrei
edizione cartuccia disco cd dvd bluray blu ray aggiungi serve abbiamo avete
po pochino poco leggermente abbastanza parecchio graffiato graffiata graffiati graffiate
graffio graffi rovinato rovinata pulito pulita bello bella funzionante funziona testato
originale originali usurato usurata condizioni condizione stato voto copie esemplare
ce l c' cè c'e fra sopra sotto dentro fuori pezzo invece
prossimo prossima successivo successiva sempre iniziamo cominciamo partiamo continuiamo
andiamo passiamo adesso secondo seconda terzo terza dopodiche intanto altri altre etichetta sull sulla sullo qualche alcuni
trovato trovata trovati trovate ritrovato ritrovata comprato comprata acquistato acquistata preso presa
recuperato recuperata ricevuto ricevuta regalato regalata
""".split())

_PLATFORM_PATTERNS = {
    "N64": (r"\bnintendo\s+sessantaquattro\b",),
    "NSW2": (r"\bswitch\s+due\b",),
    "GW": (r"\bgame\s*e\s*watch\b",),
    "3DS": (r"\btre\s+ds\b",),
    "PS1": (r"\bplay\s*station\s*uno\b", r"\bprima\s+playstation\b"),
    "PS2": (r"\bplay\s*station\s*due\b",),
    "PS3": (r"\bplay\s*station\s*tre\b",),
    "PS4": (r"\bplay\s*station\s*quattro\b",),
    "PS5": (r"\bplay\s*station\s*cinque\b",),
    "X360": (r"\bxbox\s+trecentosessanta\b",),
    "ODY2": (r"\bodyssey\s*due\b",),
    "3DO": (r"\btre\s+d\s*o\b",),
    "PC": (r"\bper\s+pc\b", r"\bsu\s+pc\b", r"\bversione\s+pc\b"),
    "MAC": (r"\bper\s+mac\b", r"\bsu\s+mac\b"),
    "MOBILE": (r"\bcellulare\b",),
}

_COMMANDS = (
    ("undo", re.compile(
        r"(?:annulla|cancella|elimina|togli)\s+(?:l'?\s*|il\s+)?(?:ultimo|precedente)"
        r"(?:\s+(?:salvato|gioco|inserito|oggetto))?")),
    ("reopen", re.compile(
        r"(?:riapri|modifica|correggi|torna\s+(?:a|al|su))\s+(?:l'?\s*|il\s+|quello\s+)?"
        r"(?:ultimo|precedente|di\s+prima)(?:\s+gioco)?")),
    ("discard", re.compile(
        r"(?:scarta|cancella|elimina|annulla|butta(?:\s+via)?|lascia\s+(?:stare|perdere)|ricomincia)"
        r"(?:\s+(?:questo|quello|la\s+bozza|tutto|il\s+gioco|questa))?")),
    ("save", re.compile(
        r"(?:ok\s+|va\s+bene\s+|perfetto\s+)?(?:salva(?:lo|la)?|salvato|conferma|confermo|registra(?:lo)?|"
        r"fatto|fine|basta\s+cosi|ho\s+finito)(?:\s+(?:pure|questo|il\s+gioco))?")),
    ("next", re.compile(
        r"(?:(?:passiamo|vai|andiamo)\s+al\s+|il\s+)?(?:prossimo|successivo|avanti|next|"
        r"(?:altro|nuovo|un\s+altro)\s+gioco|gioco\s+successivo)(?:\s+gioco)?")),
)

ITALIAN = Language(
    code="it",
    name="Italiano",
    whisper_language="it",
    whisper_prompt=(
        "Videogiochi e carte: PlayStation, PS2, PS Vita, Xbox 360, Nintendo Switch, "
        "Game Boy Advance, Nintendo DS, 3DS, GameCube, Wii U, Mega Drive, Dreamcast, Pokémon."
    ),
    hallucinations=re.compile(
        r"sottotitoli|amara\.org|qtss|grazie\s+(?:a\s+tutti\s+)?per\s+(?:la\s+)?(?:visione|l'?ascolto)|"
        r"iscriviti\s+al\s+canale|alla\s+prossima|www\.|\.com\b",
        re.I,
    ),
    rules=_RULES,
    platform_patterns=_PLATFORM_PATTERNS,
    region_labels=_REGION_LABELS,
    title_aliases=_TITLE_ALIASES,
    number_words=_NUMBER_WORDS,
    trailing_numbers=_TRAILING_NUMBERS,
    title_one_word="uno",
    score_re=_SCORE_RE,
    quantity_re=re.compile(r"\b(\d+|due|tre|quattro|cinque|sei|sette|otto|nove|dieci)\s+copie\b"),
    split_re=_SPLIT_RE,
    sentence_re=re.compile(
        r"(?<=[.!?…])(?<!\bBros\.)(?<!\bbros\.)(?<!\bDr\.)(?<!\bMr\.)(?<!\bVol\.)(?<!\bvol\.)"
        r"(?<!\bSt\.)(?<!\bvs\.)(?<!\bn\.)(?<!\bN\.)\s+(?=\S)"
    ),
    stopwords=_STOPWORDS,
    title_leading_words=frozenset({"il", "lo", "la", "i", "gli", "le", "l", "un", "una", "uno"}),
    apostrophe_prefix_re=re.compile(r"^(?:l|dell|dall|nell|all|sull|un|quell|c|d|s)'", re.I),
    title_leading_word_anywhere=False,
    title_small_words=frozenset({
        "di", "da", "de", "del", "della", "dello", "delle", "dei", "degli", "e", "ed",
        "il", "la", "lo", "le", "i", "gli", "of", "the", "and", "a", "in", "su", "per",
    }),
    console_cue_re=re.compile(r"(?:per|su|versione|edizione|piattaforma|console)\s+$"),
    language_cue_re=re.compile(r"\bin\s+$"),
    commands=_COMMANDS,
    trailing_command_re=re.compile(
        r"[\s,.;]+(?:(?P<save>salva(?:lo|la)?)|(?P<next>prossimo|avanti))[\s.!]*$"
    ),
    correction_re=re.compile(
        r"^(?:no\s*[,.]?\s+)?(?:anzi|scusa(?:mi)?|correggo|correzione|mi\s+sono\s+sbagliat[oa]|"
        r"ho\s+sbagliato|intendevo|volevo\s+dire|cioe|no\s+aspetta|aspetta)\b|^no\s*[,.]"
    ),
    new_item_re=re.compile(
        r"^(?:e\s+)?(?:(?:poi|dopo|adesso|ora|allora)\s+)?(?:passiamo\s+a|il\s+prossimo|prossimo|"
        r"poi\s+ho|altro\s+gioco|nuovo\s+gioco|un\s+altro\s+gioco|un'?altra\s+carta|"
        r"(?:ho|abbiamo)\s+(?:poi|anche)\s+(?:un|una|il|lo|la))\b"
    ),
    clone_re=re.compile(
        r"\b(?:un'?\s*altra\s+copia|una\s+seconda\s+copia|stesso\s+gioco|lo\s+stesso\s+(?:gioco\s+)?"
        r"(?:per|su|anche)|ce\s+l'?ho\s+anche\s+(?:per|su|in)|anche\s+(?:per|su)\s+(?:la|il|l')?\s*\w)"
    ),
    card_hint_re=re.compile(
        r"\b(?:carta|carte|card|holo|reverse|foil|gradat[ae]|psa|bgs|cgc|"
        r"first\s+edition|prima\s+edizione|shadowless|full\s*art|fullart|alt\s+art)\b"
    ),
    card_number_re=re.compile(
        rf"\b(?:numero|num\.?|n\.?)\s*({_NUMBER})\s*(?:su|/|di)\s*({_NUMBER})\b"
        rf"|\b({_NUMBER})\s*/\s*({_NUMBER})\b"
    ),
    card_grade_word_re=re.compile(r"\b(?:gradat[ae]|gradazion[ei])\s+(\d{1,2}(?:[.,]\d)?)\b"),
    card_set_re=re.compile(
        r"\b(?:set|espansione|edizione|serie)\s+([a-z0-9'\-\s]{3,40}?)"
        r"(?=\s+(?:numero|num|in|per|con|carta|olotrasparente|holo|reverse|gradat|psa|bgs)\b|$)"
    ),
    card_variants=(
        (r"\bfirst\s*edition\b|\bprima\s+edizione\b", "1st Edition"),
        (r"\bshadowless\b", "Shadowless"),
        (r"\bfull\s*art\b|\bfullart\b", "Full Art"),
        (r"\balt\s*art\b", "Alt Art"),
        (r"\breverse\s*holo\b|\bolo\s*reverse\b|\breverse\b", "Reverse Holo"),
        (r"\bholo\b|\bolotrasparente\b|\bfoil\b|\bologramm?a\b|\bolografic[oa]\b", "Holo"),
    ),
    card_conditions=(
        (r"\bnear\s*mint\b|\bnm\b", "NM"),
        (r"\bexcellent\b|\bex\b", "EX"),
        (r"\blight\s*play\w*\b|\blp\b", "LP"),
        (r"\bgood\b|\bgd\b", "GD"),
        (r"\bplayed\b|\bpl\b", "PL"),
        (r"\bpoor\b|\bhp\b", "PO"),
    ),
    card_stopwords=frozenset({"carta", "carte", "card", "pokemon", "magic", "yugioh", "ygo", "olo"}),
    cues={
        "box": re.compile(r"scatol|custodi|sleeve|box\b|disco|cartucc|complet|confezion"),
        "manual": re.compile(r"manual|istruzion|librett|complet"),
        "extras": re.compile(r"librett|extra|adesiv|poster|mapp|cartolin|complet"),
        "sealed": re.compile(r"sigillat|sealed|incellofanat|imballat|nuov[oa]"),
        "edition": re.compile(
            r"edizion|steelbook|collector|deluxe|hits|special|goty|day\s*one|limitata|platinum|selects|classics"
        ),
        "language": re.compile(
            r"lingu|region|version|import|europ|\bpal\b|ntsc|stampat|giappo|americ|ingles|italian|"
            r"frances|tedesc|spagnol|corean|cines"
        ),
        "card_condition": re.compile(r"condizion|stato|usurat|rovinat|perfett|graffi"),
    },
    decider=DeciderTexts(
        card_language="In che lingua è stampata questa carta?",
        card_set="A quale espansione/set appartiene questa carta?",
        card_condition="In che condizioni è la carta (non gradata)?",
        console="Su quale console gira questo videogioco?",
        game_language="In che lingua/regione è questa copia del gioco?",
        has_box="La confezione include la scatola originale?",
        has_manual="Sono incluse le istruzioni / il manuale?",
        has_extras="Ci sono libretti o extra oltre al manuale?",
        sealed="La copia è ancora sigillata?",
        edition="Che edizione è?",
        standard_edition="Edizione standard",
        new_item_state=(
            "Sto catalogando la mia collezione a voce.\n"
            "Oggetto in bozza: {summary}\n"
            "Nuova frase detta: «{text}»"
        ),
        new_item_question=(
            "La nuova frase introduce un oggetto diverso da quello in bozza "
            "(e non sta aggiungendo o correggendo dettagli della bozza)?"
        ),
    ),
    summary=SummaryTexts(
        untitled="(senza titolo)", box="scatola", manual="istruzioni", sealed="sigillato", yes="sì", no="no",
    ),
    example_sentence="Dark Souls per Xbox 360, con scatola, senza istruzioni",
    voice_hints=(
        "salva", "prossimo", "scarta", "annulla l'ultimo", "riapri l'ultimo",
        "anzi… / mi sono sbagliato…", "ce l'ho anche per…",
    ),
)
