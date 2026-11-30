"""
Deutscher Wortarten-Klassifizierer (Schweizer Schulgrammatik + Korpuslinguistik).

Unterscheidet sauber zwischen:
  INHALTSWÖRTERN (Autosemantika):
    - NOMEN      (Nomen / Substantive & Eigennamen)
    - VERB       (Vollverben)
    - ADJEKTIV   (Adjektive & adjektivische Partizipien)
  FUNKTIONSWÖRTERN (Synsemantika):
    - PRONOMEN   (Personal-, Reflexiv-, Possessiv-, Demonstrativ-, Indefinit-, Interrogativ-, Relativpronomen + Artikel)
    - PARTIKEL   (Unflektierbare: Präpositionen, Konjunktionen, Adverbien, Interjektionen/Modalpartikeln)
    - HILFSVERB  (Hilfs- und Modalverben: sein, haben, werden, können, müssen, wollen, sollen, dürfen, mögen)
    - ZAHLWORT   (Kardinal- und Ordinalzahlen)
"""

import re

# 1. Artikel (im Schweizer 5-Wortarten-Modell oft bei Pronomen / Artikelwörter; separat markierbar)
ARTIKEL = {
    "der", "die", "das", "den", "dem", "des",
    "ein", "eine", "einen", "einem", "einer", "eines",
    "eins", "nen", "ne", "'ne", "'nen",
}

# 2. Pronomen (Stellvertreter & Begleiter)
PRONOMEN = {
    # Personalpronomen
    "ich", "du", "er", "sie", "es", "wir", "ihr",
    "mich", "dich", "ihn", "uns", "euch",
    "mir", "dir", "ihm", "ihnen", "meiner", "deiner", "seiner", "ihrer", "unser", "euer",
    # Reflexivpronomen
    "sich", "selbst", "selber", "einander",
    # Possessivpronomen
    "mein", "meine", "meinen", "meinem", "meines", "meins",
    "dein", "deine", "deinen", "deinem", "deines", "deins",
    "sein", "seine", "seinen", "seinem", "seines", "seins",
    "ihre", "ihren", "ihrem", "ihres",
    "unsere", "unseren", "unserem", "unserer", "unseres", "unsre", "unsern", "unsren", "unsrer", "unsres",
    "eure", "euren", "eurem", "eurer", "eures", "euern", "euerer",
    # Demonstrativ-, Relativ-, Interrogativpronomen
    "dieser", "diese", "dieses", "diesen", "diesem", "dies",
    "jener", "jene", "jenes", "jenen", "jenem",
    "derselbe", "dieselbe", "dasselbe", "denselben", "demselben", "derselben",
    "solch", "solche", "solchen", "solcher", "solches", "solchem",
    "welcher", "welche", "welches", "welchen", "welchem",
    "wer", "was", "wen", "wem", "wessen", "deren", "dessen", "denen",
    # Indefinitpronomen
    "man", "alle", "alles", "allen", "allem", "aller", "all",
    "jeder", "jede", "jedes", "jeden", "jedem", "jeglicher", "jegliche", "jegliches",
    "kein", "keine", "keinen", "keinem", "keiner", "keines", "keins",
    "nichts", "niemand", "niemanden", "niemandem", "jemand", "jemanden", "jemandem",
    "etwas", "irgendetwas", "irgendjemand", "irgendwer", "irgendwas", "irgendwelche",
    "manche", "manchen", "mancher", "manches", "manchem",
    "einige", "einigen", "einiger", "einiges", "einigem",
    "mehrere", "mehreren", "mehrerer", "viele", "vielen", "vieler", "vieles", "viel",
    "wenige", "wenigen", "weniger", "wenig",
    "beide", "beiden", "beides", "beider",
    "andere", "anderen", "andern", "anderer", "anderes", "anderem", "andres", "andern",
    "sämtliche", "sämtlichen", "etliche", "etlichen",
    # Umgangssprachliche / poetische Pronomen-Kontraktionen
    "wie's", "du's", "ihr's", "er's", "sie's", "es's", "man's", "ich's", "mir's", "dir's", "uns's",
    "'s", "s", "derselben", "denselben", "jenem", "jener", "jeglichem", "jeglichen", "manchem",
    "allerlei", "mancherlei", "keinerlei", "einerlei", "zweierlei", "dreierlei", "diesem",
}

# 3. Partikeln (Unflektierbare: Präpositionen, Konjunktionen, Adverbien, Interjektionen/Modalpartikeln)
PRAEPOSITIONEN = {
    "in", "im", "ins", "an", "am", "ans", "auf", "aufs", "aus", "bei", "beim",
    "mit", "nach", "von", "vom", "vor", "vorm", "vors", "zu", "zum", "zur",
    "für", "fürs", "über", "übers", "überm", "übern", "unter", "unterm", "untern", "unters",
    "durch", "durchs", "um", "ums", "gegen", "gegenüber", "ohne", "bis", "seit",
    "während", "wegen", "trotz", "zwischen", "hinter", "hinterm", "hintern", "hinters",
    "neben", "statt", "anstatt", "außer", "ausser", "samt", "mitsamt", "binnen",
    "entlang", "gemäß", "gemäss", "halber", "infolge", "innerhalb", "außerhalb",
    "oberhalb", "unterhalb", "diesseits", "jenseits", "längs", "mittels", "mangels",
    "nebst", "unweit", "vis-à-vis", "zufolge", "zugunsten", "zwecks", "per", "pro", "à",
}

KONJUNKTIONEN = {
    "und", "oder", "aber", "doch", "denn", "sondern", "weil", "dass", "daß", "ob",
    "wenn", "als", "wie", "falls", "sofern", "obwohl", "obgleich", "obschon", "obzwar",
    "damit", "bevor", "ehe", "nachdem", "sobald", "solange", "seitdem", "indem",
    "sodass", "sodaß", "während", "wohingegen", "wenngleich", "weder",
    "entweder", "sowohl", "sowie", "desto", "je", "umso", "jedoch", "allein",
}

ADVERBIEN = {
    # Negation & Grad-/Modaladverbien
    "nicht", "nie", "niemals", "nimmer", "nimmermehr", "kaum", "fast", "beinahe",
    "sehr", "mehr", "meist", "meistens", "höchst", "äußerst", "äusserst", "besonders",
    "ganz", "völlig", "vollkommen", "gänzlich", "durchaus", "überhaupt", "eigentlich",
    "sogar", "selbst", "nur", "bloß", "bloss", "lediglich", "allein", "etwa", "ungefähr",
    "ziemlich", "recht", "genug", "genauso", "ebenso", "ebenfalls", "gleichfalls",
    "auch", "so", "also", "zwar", "allerdings", "immerhin", "jedenfalls", "übrigens",
    "schließlich", "schliesslich", "endlich", "tatsächlich", "wirklich", "freilich",
    "vielleicht", "wahrscheinlich", "vermutlich", "offenbar", "anscheinend", "bestimmt",
    "sicherlich", "gewiss", "gewiß", "natürlich", "selbstverständlich", "leider",
    "gern", "gerne", "lieber", "am", "anders", "sonst", "überdies", "außerdem", "ausserdem",
    "trotzdem", "dennoch", "deshalb", "deswegen", "darum", "daher", "folglich", "mithin",
    "somit", "demnach", "indessen", "unterdessen", "hingegen", "vielmehr", "immer",
    "stets", "wieder", "wiederum", "nochmals", "abermals", "oft", "öfters", "häufig",
    "selten", "manchmal", "bisweilen", "zuweilen", "gelegentlich", "einmal", "zweimal",
    "dreimal", "mal", "erst", "schon", "bereits", "noch", "gleich", "sogleich", "sofort",
    "bald", "alsbald", "demnächst", "später", "früher", "einst", "damals", "vorher",
    "nachher", "danach", "daraufhin", "dann", "nun", "jetzt", "heute", "gestern", "morgen",
    "vorgestern", "übermorgen", "abend", "abends", "morgens", "nachts", "mittags", "tagsüber",
    "heutzutage", "derzeit", "gegenwärtig", "augenblicklich", "plötzlich", "auf", "einmal",
    "gerade", "eben", "soeben", "längst", "lange", "kurz", "vorläufig", "einstweilen",
    # Lokaladverbien (vgl. KSH-Blatt «Wortarten im Überblick»!)
    "hier", "dort", "da", "drüben", "hüben", "überall", "nirgends", "nirgendwo", "irgendwo",
    "links", "rechts", "oben", "unten", "vorne", "vorn", "hinten", "außen", "aussen",
    "innen", "drinnen", "draußen", "draussen", "mitten", "mittendrin", "ringsum", "ringsherum",
    "vornüber", "rückwärts", "vorwärts", "seitwärts", "aufwärts", "abwärts", "bergab", "bergauf",
    "heimwärts", "weg", "fort", "hin", "her", "hinaus", "herein", "heraus", "hinein",
    "hinauf", "hinunter", "herauf", "herunter", "hinüber", "herüber", "hinweg", "vorbei",
    "vorüber", "herum", "umher", "zurück", "zusammen", "auseinander", "aneinander",
    "nebeneinander", "hintereinander", "beisammen", "ab", "an", "auf", "aus", "ein", "los",
    "weiter", "entgegen", "empor", "nieder", "heim", "zu",
    # Pronominal- & Frageadverbien + klassisch/poetische Adverbien (Goethe, Schiller, 18./19. Jh.)
    "wo", "woher", "wohin", "wann", "warum", "wieso", "weshalb", "weswegen", "wieviel",
    "dazu", "davon", "dafür", "darauf", "daran", "darin", "darüber", "darunter", "davor",
    "dabei", "daraus", "dagegen", "damit", "dadurch", "dahinter", "daneben", "darum",
    "hierzu", "hiervon", "hierfür", "hierauf", "hierbei", "hiermit", "hierin", "hierher", "hierhin",
    "wozu", "wovon", "wofür", "worauf", "woran", "worin", "worüber", "womit", "wodurch",
    "wobei", "woraus", "wogegen", "usw", "bzw", "ca", "etc",
    "gar", "drum", "drauf", "drin", "dran", "drüber", "drunter", "drein", "drob", "droben",
    "dahin", "dorthin", "dorther", "herab", "heran", "herbei", "hervor", "hinab", "hinan",
    "hindurch", "hernach", "hienieden", "allda", "allhier", "alsdann", "sodann", "indes", "indeß",
    "gleichwohl", "fürwahr", "wahrlich", "traun", "fortan", "immerfort", "zuvor", "zuletzt",
    "zuerst", "zumeist", "zugleich", "zumal", "beiseite", "entzwei", "umsonst", "vergebens",
    "fürbaß", "fürbass", "rings", "ringsher", "auf's", "an's", "in's", "vor's", "durch's",
    "für's", "um's", "über's", "unter's", "hinter's", "bei'm", "zu'm", "zu'r", "vo'm",
    "sofort", "sogleich", "alsbald", "dereinst", "ehemals", "vormals", "damals", "niemehr",
    "irgend", "nirgend", "überaus", "durchweg", "geradezu", "ohnehin", "sowieso", "allzu",
    "beisammen", "miteinander", "füreinander", "voneinander", "zueinander", "durcheinander",
    "nacheinander", "übereinander", "untereinander", "nebeneinander", "hintereinander",
}

INTERJEKTIONEN = {
    "ja", "jawohl", "nein", "nee", "ach", "oh", "o", "ah", "aha", "na", "hm", "hmm",
    "eh", "ei", "pfui", "hurra", "bravo", "hallo", "he", "hey", "psst", "pst", "au",
    "aua", "oho", "oh", "tja", "nanu", "naja", "bitte", "danke", "halt", "wohl", "ja",
    "doch", "eben", "mal", "fein", "gell", "grüß", "grüss", "servus", "adieu", "ade",
    "prost", "amen", "pardon", "merci", "voilà", "c'est",
    "weh", "wehe", "ha", "hei", "heisa", "juchhe", "juchhei", "holla", "wohlan", "topp", "potz", "pfuy", "hm",
}

ALL_PARTIKELN = PRAEPOSITIONEN | KONJUNKTIONEN | ADVERBIEN | INTERJEKTIONEN

# 4. Hilfs- & Modalverben (geschlossene funktionale Verbklasse)
HILFS_MODALVERBEN = {
    "sein", "bin", "bist", "ist", "sind", "seid", "war", "warst", "waren", "wart",
    "wäre", "wärest", "wärst", "wären", "wäret", "wär", "sei", "seiest", "seien", "seiet", "gewesen",
    "war's", "ist's", "bin's", "wär's", "sei's", "sind's", "s'ist", "s'war", "seyn", "sey",
    "haben", "habe", "hab", "hast", "hat", "habt", "hatte", "hattest", "hatten", "hattet",
    "hätte", "hättest", "hätten", "hättet", "hätt", "gehabt", "hab's", "hat's", "hätt's", "hatt's", "hab'",
    "werden", "werde", "wirst", "wird", "werdet", "wurde", "wurdest", "wurden", "wurdet",
    "ward", "wardst", "würde", "würdest", "würden", "würdet", "worden", "geworden",
    "wird's", "werden's", "ward's", "würd's", "würd",
    "können", "kann", "kannst", "könnt", "konnte", "konntest", "konnten", "konntet",
    "könnte", "könntest", "könnten", "könntet", "gekonnt", "kann's", "könnt's",
    "müssen", "muss", "muß", "musst", "mußt", "müsst", "müßt", "musste", "mußte",
    "musstest", "mußtest", "mussten", "mußten", "musstet", "mußtet", "müsste", "müßte",
    "müsstest", "müßtest", "müssten", "müßten", "gemusst", "gemußt", "muß's", "muss's",
    "wollen", "will", "willst", "wollt", "wollte", "wolltest", "wollten", "wolltet", "gewollt", "will's",
    "sollen", "soll", "sollst", "sollt", "sollte", "solltest", "sollten", "solltet", "gesollt", "soll's",
    "dürfen", "darf", "darfst", "dürft", "durfte", "durftest", "durften", "durftet",
    "dürfte", "dürftest", "dürften", "dürftet", "gedurft", "darf's",
    "mögen", "mag", "magst", "mögt", "mochte", "mochtest", "mochten", "mochtet",
    "möchte", "möchtest", "möchten", "möchtet", "gemocht", "mag's",
}

ZAHLWOERTER = {
    "null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun",
    "zehn", "elf", "zwölf", "dreizehn", "vierzehn", "fünfzehn", "sechzehn", "siebzehn",
    "achtzehn", "neunzehn", "zwanzig", "dreißig", "dreissig", "vierzig", "fünfzig",
    "sechzig", "siebzig", "achtzig", "neunzig", "hundert", "zweihundert", "dreihundert",
    "vierhundert", "fünfhundert", "tausend", "zweitausend", "zehnmal", "hundertmal",
    "erste", "ersten", "erster", "erstes", "erstem",
    "zweite", "zweiten", "zweiter", "zweites", "zweitem",
    "dritte", "dritten", "dritter", "drittes", "drittem",
    "vierte", "vierten", "vierter", "viertes", "viertem",
    "fünfte", "fünften", "fünfter", "sechste", "sechsten", "siebte", "siebten",
    "siebente", "achte", "achten", "neunte", "neunten", "zehnte", "zehnten",
    "einzige", "einzigen", "einziger", "einziges", "halb", "halbe", "halben", "halber", "halbes",
    "elfuhrsiebenundzwanzig",
}

# 5. Kuratierte Kernlexika für häufige deutsche Adjektive & Vollverben (Stämme / Formen)
ADJ_STEMS = {
    "gnädig", "neu", "alt", "schön", "ganz", "gut", "besser", "best", "gelb", "schwarz",
    "weiß", "weiss", "rot", "grün", "blau", "grau", "braun", "bunt", "hell", "dunkel",
    "groß", "gross", "größer", "grösser", "größt", "grösst", "klein", "lang", "länger", "längst",
    "kurz", "kürzer", "hoch", "hoh", "höher", "höchst", "tief", "breit", "schmal", "eng", "weit",
    "dick", "dünn", "schwer", "leicht", "stark", "stärker", "schwach", "hart", "weich",
    "arm", "ärmer", "ärmst", "reich", "teuer", "teur", "billig", "kostbar", "wertvoll",
    "blind", "taub", "stumm", "lahm", "krank", "gesund", "tot", "lebendig", "jung", "jünger",
    "müde", "wach", "nüchtern", "betrunken", "besoffen", "ruhig", "still", "leise", "laut",
    "langsam", "schnell", "rasch", "plötzlich", "ewig", "letzt", "nächst", "vorig", "ehemalig",
    "wahr", "echt", "rein", "klar", "deutlich", "offen", "frei", "falsch", "böse", "bös",
    "lieb", "treu", "fein", "edel", "vornehm", "elegant", "modern", "sauber", "schmutzig",
    "prächtig", "herrlich", "wunderbar", "großartig", "grossartig", "furchtbar", "schrecklich",
    "entsetzlich", "erbärmlich", "elend", "jämmerlich", "verwahrlost", "ruiniert", "zerfallen",
    "kahl", "leer", "voll", "satt", "hungrig", "durstig", "kalt", "warm", "heiß", "heiss", "kühl",
    "süß", "süss", "bitter", "sauer", "scharf", "mild", "frisch", "faul", "stinkend",
    "gerecht", "ungerecht", "schuldig", "unschuldig", "menschlich", "unmenschlich", "sittlich",
    "moralisch", "anständig", "ehrlich", "verehrt", "verehrungswürdig", "heilig", "göttlich",
    "fromm", "christlich", "schändlich", "verflucht", "unanständig", "schamlos", "grotesk",
    "komisch", "tragisch", "ernst", "merkwürdig", "seltsam", "sonderbar", "eigenartig",
    "verrückt", "wahnsinnig", "blöd", "dumm", "klug", "weise", "gescheit", "gelehrt",
    "einfach", "schwierig", "möglich", "unmöglich", "nötig", "notwendig", "wichtig",
    "richtig", "recht", "eigen", "fremd", "bekannt", "unbekannt", "berühmt", "gewöhnlich",
    "außergewöhnlich", "besonder", "allgemein", "öffentlich", "privat", "persönlich",
    "politisch", "wirtschaftlich", "finanziell", "juristisch", "historisch", "natürlich",
    "künstlich", "hölzern", "eisern", "golden", "silbern", "steinern", "rotgelockt",
    "glücklich", "unglücklich", "fröhlich", "lustig", "heiter", "traurig", "ernsthaft",
    "stolz", "bescheiden", "höflich", "freundlich", "nett", "charmant", "rührend", "zärtlich",
    "grausam", "brutal", "wild", "zahm", "mutig", "feige", "ängstlich", "furchtsam", "hilflos",
    "machtlos", "ratlos", "trostlos", "ahnungslos", "gedankenlos", "namenlos", "regungslos",
    "unbeweglich", "unmerklich", "unaufdringlich", "diskret", "exakt", "positiv", "negativ",
    "gemischt", "geschlossen", "geöffnet", "geladen", "verloren", "gerettet", "verheiratet",
    "geschieden", "verlobt", "schwanger", "nackt", "gekleidet", "wohlbeschuht", "zufrieden",
    "unzufrieden", "dankbar", "erfreulich", "bedauerlich", "peinlich", "lächerlich",
    "abendländisch", "europäisch", "griechisch", "griechisch-orthodox", "russisch", "amerikanisch",
    "todsicher", "sicher", "unsicher", "gefährlich", "harmlos", "grundsätzlich", "ursprünglich",
    "streng", "sanft", "zart", "zierlich", "feurig", "glänzend", "blitzend", "blitzblank",
    "appetitlich", "verschmiert", "windig", "schmierig", "fett", "mager", "rund", "krumm",
    "gerade", "kerzengerade", "schief", "schräg", "steif", "starr", "bleich", "blass", "blaß",
    "männlich", "weiblich", "kindlich", "jugendlich", "väterlich", "mütterlich", "bürgerlich",
    "städtisch", "ländlich", "festlich", "feierlich", "erhaben", "würdig", "unwürdig",
    "emsig", "fleißig", "fleissig", "tüchtig", "wacker", "tapfer", "brav", "bieder",
    "klassisch", "antik", "gotisch", "naturalistisch", "humanistisch", "sportlich", "soigniert",
    "arriviert", "unbeschreiblich", "halbzerrissen", "verrostet", "zerfetzt", "fensterlos",
    "grüngekachelt", "neuerstanden", "sonnenhaft", "brotbringend", "völkerverbindend",
    "lernbegierig", "schweigend", "sausend", "stampfend", "rollend", "vorbeirasend",
    "kaugummikauend", "schwankend", "lächelnd", "weinend", "schreiend", "zitternd", "träumend",
    "goldig", "herzig", "reizend", "entzückend", "grandios", "tiefblau", "urgesund",
    "kleinstädtisch", "wohlsituiert", "einstimmig", "schuldbewusst", "misstrauisch", "mißtrauisch",
    "tatsächlich", "wörtlich", "buchstäblich", "völlig", "beinahe", "sogenannt",
    "bereit", "fertig", "kaputt", "quitt", "schuld", "wert", "lieb", "egal", "einerlei",
    "überzeugt", "entschlossen", "entsetzt", "erschrocken", "erstaunt", "verwirrt", "verlegen",
    "verzweifelt", "aufgeregt", "begeistert", "gerührt", "beleidigt", "empört", "wütend",
    "zornig", "neidisch", "eifersüchtig", "geizig", "gierig", "habgierig", "korrupt",
}

ADJ_EXACT = set()
for st in ADJ_STEMS:
    ADJ_EXACT.add(st)
    for suf in ("e", "en", "er", "es", "em"):
        ADJ_EXACT.add(st + suf)
    if st.endswith("e"):
        for suf in ("n", "r", "s", "m"):
            ADJ_EXACT.add(st + suf)
# Add common irregular comparatives/superlatives & standalone adjectives
ADJ_EXACT.update({
    "bessere", "besseren", "besserer", "besseres", "besserem",
    "beste", "besten", "bester", "bestes", "bestem",
    "größte", "größten", "größter", "größtes", "grösste", "grössten",
    "höchste", "höchsten", "höchster", "höchstes", "höhere", "höheren",
    "ältere", "älteren", "älterer", "älteste", "ältesten",
    "jüngere", "jüngeren", "jüngste", "jüngsten", "näher", "nähere", "nächste", "nächsten",
    "teure", "teuren", "teurer", "teures", "dunkle", "dunklen", "dunkler", "dunkles",
    "edle", "edlen", "edler", "edles", "eitle", "eitlen", "üble", "üblen",
    "munter", "muntere", "finster", "finstere", "finsteren", "tapfere", "tapferen",
    "heiter", "heitere", "saubere", "sauberen", "bittere", "bitteren",
    "wahre", "wahren", "wahrer", "wahres", "hohe", "hohen", "hoher", "hohes",
    "liebe", "lieben", "lieber", "liebes", "liebem",
    "ganze", "ganzen", "ganzer", "ganzes", "ganzem",
    "neue", "neuen", "neuer", "neues", "neuem", "neuste", "neusten", "neueste", "neuesten",
    "alte", "alten", "alter", "altes", "altem",
    "arme", "armen", "armer", "armes", "armem", "ärmer", "ärmere", "ärmsten",
    "gute", "guten", "guter", "gutes", "gutem",
    "große", "großen", "großer", "großes", "großem", "grosse", "grossen",
    "kleine", "kleinen", "kleiner", "kleines", "kleinem",
    "schöne", "schönen", "schöner", "schönes", "schönem", "schönste", "schönsten",
    "gelbe", "gelben", "gelber", "gelbes", "gelbem",
    "rote", "roten", "roter", "rotes", "schwarze", "schwarzen", "schwarzer", "schwarzes",
    "weiße", "weißen", "weißer", "weißes", "weisse", "weissen",
    "tote", "toten", "toter", "totes", "totem",
    "todt", "todte", "todten", "todter", "todtes", "roth", "rothe", "rothen", "werth", "theuer", "theure", "theuren",
})

# Common German strong/weak full verbs (exact forms)
COMMON_VERBS = {
    # kommen, gehen, stehen, nehmen, geben, bleiben, sitzen, liegen, sehen, sagen, wissen, tun, machen, lassen
    "kommen", "komme", "kommst", "kommt", "kam", "kamst", "kamen", "käme", "kämen", "gekommen", "komm",
    "gehen", "gehe", "gehst", "geht", "ging", "gingst", "gingen", "ginge", "gegangen", "geh", "geht's",
    "stehen", "stehe", "stehst", "steht", "stand", "standst", "standen", "stände", "gestanden", "steh",
    "nehmen", "nehme", "nimmst", "nimmt", "nahm", "nahmen", "nähme", "genommen", "nimm",
    "geben", "gebe", "gibst", "gibt", "gab", "gabst", "gaben", "gäbe", "gegeben", "gib",
    "bleiben", "bleibe", "bleibst", "bleibt", "blieb", "blieben", "bliebe", "geblieben", "bleib",
    "sitzen", "sitze", "sitzt", "saß", "sass", "saßen", "sassen", "gesessen",
    "liegen", "liege", "liegst", "liegt", "lag", "lagen", "läge", "gelegen",
    "sehen", "sehe", "siehst", "sieht", "sah", "sahst", "sahen", "sähe", "gesehen", "sieh", "siehe",
    "sagen", "sage", "sagst", "sagt", "sagte", "sagtest", "sagten", "gesagt", "sag",
    "wissen", "weiß", "weiss", "weißt", "weisst", "wisst", "wißt", "wusste", "wußte", "wussten", "wußten", "wüsste", "wüßte", "gewusst", "gewußt",
    "tun", "tue", "tust", "tut", "tat", "tatst", "taten", "täte", "täten", "getan", "tu",
    "machen", "mache", "machst", "macht", "machte", "machten", "gemacht", "mach",
    "lassen", "lasse", "laß", "lass", "lässt", "läßt", "lasst", "laßt", "ließ", "liess", "ließen", "liessen", "ließet", "gelassen", "ließen's", "ließet's",
    "sprechen", "spreche", "sprichst", "spricht", "sprach", "sprachen", "spräche", "gesprochen", "sprich",
    "reden", "rede", "redest", "redet", "redete", "redeten", "geredet",
    "fragen", "frage", "fragst", "fragt", "fragte", "fragten", "gefragt",
    "antworten", "antworte", "antwortet", "antwortete", "geantwortet",
    "rufen", "rufe", "rufst", "ruft", "rief", "riefen", "gerufen", "ruf",
    "schreien", "schreie", "schreist", "schreit", "schrie", "schrien", "geschrien",
    "flüstern", "flüstere", "flüstert", "flüsterte", "geflüstert",
    "schweigen", "schweige", "schweigst", "schweigt", "schwieg", "schwiegen", "geschwiegen", "schweig",
    "hören", "höre", "hörst", "hört", "hörte", "hörten", "gehört", "hör",
    "schauen", "schaue", "schaust", "schaut", "schaute", "schauten", "geschaut", "schau",
    "blicken", "blicke", "blickt", "blickte", "blickten", "geblickt",
    "starren", "starrt", "starrte", "starrten",
    "betrachten", "betrachtet", "betrachtete", "betrachteten",
    "beobachten", "beobachtet", "beobachtete",
    "finden", "finde", "findest", "findet", "fand", "fanden", "fände", "gefunden",
    "suchen", "suche", "suchst", "sucht", "suchte", "suchten", "gesucht",
    "denken", "denke", "denkst", "denkt", "dachte", "dachten", "dächte", "gedacht", "denk",
    "glauben", "glaube", "glaubst", "glaubt", "glaubte", "glaubten", "geglaubt", "glaub",
    "meinen", "meine", "meinst", "meint", "meinte", "meinten", "gemeint",
    "kennen", "kenne", "kennst", "kennt", "kannte", "kannten", "gekannt",
    "verstehen", "verstehe", "verstehst", "versteht", "verstand", "verstanden",
    "begreifen", "begreife", "begreifst", "begreift", "begriff", "begriffen",
    "erkennen", "erkenne", "erkennst", "erkennt", "erkannte", "erkannt",
    "vergessen", "vergesse", "vergisst", "vergißt", "vergaß", "vergaßen",
    "erinnern", "erinnere", "erinnert", "erinnerte", "erinnerten",
    "hoffen", "hoffe", "hoffst", "hofft", "hoffte", "gehofft",
    "fürchten", "fürchte", "fürchtest", "fürchtet", "fürchtete", "gefürchtet",
    "lieben", "liebst", "liebt", "liebte", "liebten", "geliebt",
    "hassen", "hasse", "hasst", "haßt", "hasste", "haßte", "gehasst", "gehaßt",
    "leben", "lebe", "lebst", "lebt", "lebte", "lebten", "gelebt",
    "sterben", "sterbe", "stirbst", "stirbt", "starb", "starben", "stürbe", "gestorben",
    "töten", "töte", "tötest", "tötet", "tötete", "töteten", "getötet",
    "ermorden", "ermordet", "ermordete",
    "fliehen", "fliehe", "fliehst", "flieht", "floh", "flohen", "geflohen", "flieh",
    "laufen", "laufe", "läufst", "läuft", "lief", "liefen", "gelaufen",
    "rennen", "renne", "rennst", "rennt", "rannte", "rannten", "gerannt",
    "fahren", "fahre", "fährst", "fährt", "fuhr", "fuhren", "gefahren", "fahr",
    "reisen", "reise", "reist", "reiste", "gereist",
    "fliegen", "fliege", "fliegt", "flog", "flogen", "geflogen",
    "treten", "trete", "trittst", "tritt", "trat", "traten", "getreten",
    "setzen", "setze", "setzt", "setzte", "setzten", "gesetzt",
    "stellen", "stelle", "stellst", "stellt", "stellte", "stellten", "gestellt",
    "legen", "lege", "legst", "legt", "legte", "legten", "gelegt",
    "halten", "halte", "hältst", "hält", "hielt", "hielten", "gehalten", "halt",
    "tragen", "trage", "trägst", "trägt", "trug", "trugen", "getragen", "trag", "tragt",
    "bringen", "bringe", "bringst", "bringt", "brachte", "brachten", "gebracht", "bring",
    "holen", "hole", "holst", "holt", "holte", "geholt", "hol",
    "ziehen", "ziehe", "ziehst", "zieht", "zog", "zogen", "gezogen", "zieh", "ziehet",
    "drücken", "drückt", "drückte", "drückten", "gedrückt",
    "stoßen", "stossen", "stößt", "stoßt", "stieß", "stießen", "gestoßen",
    "schlagen", "schlage", "schlägst", "schlägt", "schlug", "schlugen", "geschlagen",
    "werfen", "werfe", "wirfst", "wirft", "warf", "warfen", "geworfen",
    "greifen", "greife", "greift", "griff", "griffen", "gegriffen",
    "fassen", "fasse", "fasst", "faßt", "fasste", "faßte", "gefasst", "gefaßt",
    "heben", "hebe", "hebt", "hob", "hoben", "gehoben",
    "fallen", "falle", "fällst", "fällt", "fiel", "fielen", "gefallen",
    "stürzen", "stürzt", "stürzte", "gestürzt",
    "steigen", "steige", "steigt", "stieg", "stiegen", "gestiegen",
    "sinken", "sinkt", "sank", "sanken", "gesunken",
    "öffnen", "öffnet", "öffnete", "geöffnet",
    "schließen", "schliessen", "schließt", "schloss", "schloß", "geschlossen",
    "kaufen", "kaufe", "kaufst", "kauft", "kaufte", "kauften", "gekauft",
    "verkaufen", "verkaufe", "verkauft", "verkaufte",
    "zahlen", "zahle", "zahlst", "zahlt", "zahlte", "zahlten", "gezahlt",
    "bezahlen", "bezahle", "bezahlst", "bezahlt", "bezahlte",
    "kosten", "kostet", "kostete", "gekostet",
    "verdienen", "verdiene", "verdient", "verdiente",
    "schenken", "schenke", "schenkt", "schenkte", "geschenkt", "beschenkte",
    "stiften", "stiftet", "stiftete", "gestiftet",
    "schreiben", "schreibe", "schreibst", "schreibt", "schrieb", "schrieben", "geschrieben", "schreib", "schreiben's", "schreib's",
    "aufschreiben", "aufgeschrieben", "lesen", "lese", "liest", "las", "lasen", "gelesen",
    "essen", "esse", "isst", "ißt", "aß", "aßen", "gegessen", "essend",
    "trinken", "trinke", "trinkst", "trinkt", "trank", "tranken", "getrunken", "trink",
    "rauchen", "rauche", "raucht", "rauchte", "geraucht",
    "schlafen", "schlafe", "schläfst", "schläft", "schlief", "schliefen", "geschlafen",
    "lachen", "lache", "lachst", "lacht", "lachte", "lachten", "gelacht",
    "lächeln", "lächelt", "lächelte",
    "weinen", "weine", "weint", "weinte", "geweint",
    "singen", "singe", "singt", "sang", "sangen", "gesungen",
    "spielen", "spiele", "spielst", "spielt", "spielte", "spielten", "gespielt",
    "tanzen", "tanzt", "tanzte", "getanzt",
    "arbeiten", "arbeite", "arbeitet", "arbeitete", "gearbeitet",
    "bauen", "baue", "baut", "baute", "gebaut",
    "helfen", "helfe", "hilfst", "hilft", "half", "halfen", "geholfen", "hilf",
    "retten", "rette", "rettet", "rettete", "gerettet",
    "schützen", "schütze", "schützt", "schützte", "geschützt",
    "bewahren", "bewahre", "bewahrt", "bewahrte",
    "verlangen", "verlange", "verlangt", "verlangte",
    "bitten", "bitte", "bittest", "bittet", "bat", "baten", "gebeten",
    "danken", "danke", "dankt", "dankte", "gedankt",
    "wünschen", "wünsche", "wünschst", "wünscht", "wünschte", "gewünscht",
    "brauchen", "brauche", "brauchst", "braucht", "brauchte", "gebraucht",
    "besitzen", "besitze", "besitzt", "besaß", "besaßen", "besessen",
    "gehören", "gehöre", "gehörst", "gehört", "gehörte", "gehörten",
    "bedeuten", "bedeutet", "bedeutete",
    "scheinen", "scheine", "scheint", "schien", "schienen", "geschienen",
    "geschehen", "geschieht", "geschah", "geschehen",
    "passieren", "passiert", "passierte",
    "beginnen", "beginne", "beginnt", "begann", "begannen", "begonnen",
    "anfangen", "fängt", "fing", "angefangen",
    "enden", "endet", "endete", "aufhören", "hört",
    "warten", "warte", "wartest", "wartet", "wartete", "gewartet",
    "dauern", "dauert", "dauerte",
    "reichen", "reicht", "reichte", "überreicht",
    "zeigen", "zeige", "zeigst", "zeigt", "zeigte", "gezeigt",
    "weisen", "weist", "wies", "gewiesen", "beweisen", "bewiesen",
    "erklären", "erkläre", "erklärt", "erklärte",
    "erzählen", "erzähle", "erzählst", "erzählt", "erzählte", "erzählten",
    "melden", "meldet", "meldete", "angezeigt", "anzeigen",
    "warnen", "warne", "warnt", "warnte",
    "drohen", "droht", "drohte", "bedroht", "bedrohen",
    "kämpfen", "kämpfe", "kämpfst", "kämpft", "kämpfte", "gekämpft",
    "schießen", "schiessen", "schießt", "schoss", "schoß", "geschossen", "schieß",
    "jagen", "jagt", "jagte", "gejagt",
    "fangen", "fängt", "fing", "gefangen",
    "richten", "richtet", "richtete", "gerichtet",
    "urteilen", "verurteilen", "verurteilt",
    "strafen", "bestrafen", "bestraft",
    "lügen", "lügt", "log", "gelogen",
    "verraten", "verrät", "verriet",
    "betrügen", "betrog", "betrogen",
    "stehlen", "stiehlt", "stahl", "gestohlen",
    "heiraten", "heirate", "heiratet", "heiratete", "geheiratet",
    "küssen", "küsst", "küßt", "küsste", "küßte", "geküsst", "geküßt",
    "umarmen", "umarmt", "umarmte", "umklammert",
    "grüßen", "grüssen", "grüßt", "grüßt", "grüßte",
    "läuten", "läutet", "läutete",
    "klingeln", "klingelt", "klingelte",
    "klopfen", "klopft", "klopfte",
    "schwanken", "schwankt", "schwankte",
    "zittern", "zittert", "zitterte",
    "atmen", "atmet", "atmete",
    "riechen", "riecht", "roch", "riechen's",
    "schmecken", "schmeckt", "schmeckte",
    "fühlen", "fühle", "fühlst", "fühlt", "fühlte", "gefühlt",
    "spüren", "spüre", "spürt", "spürte",
    "führen", "führe", "führt", "führte", "geführt", "führ",
    "folgen", "folge", "folgt", "folgte", "gefolgt", "befolgt",
    "wenden", "wendet", "wandte", "gewandt",
    "drehen", "dreht", "drehte", "gedreht",
    "nicken", "nickt", "nickte",
    "schütteln", "schüttelt", "schüttelte",
    "winken", "winkt", "winkte",
    "klatschen", "klatscht", "klatschte",
    "stehlen", "stahlen", "verführen", "verführte",
    "zurückhalten", "verlieren", "verliere", "verliert", "verlor", "verloren",
    "gewinnen", "gewinnt", "gewann", "gewonnen",
    "schaffen", "schafft", "schaffte", "schuf", "geschaffen", "angeschafft",
    "wachsen", "wächst", "wuchs", "gewachsen",
    "blühen", "blüht", "blühte",
    "brennen", "brennt", "brannte", "gebrannt",
    "leuchten", "leuchtet", "leuchtete",
    "tönen", "tönt", "tönt's", "klingen", "klingt", "klang",
    "strömen", "strömt", "strömt's",
    "schmauchen", "schmaucht", "berstet", "dampft", "türmt", "ernähret",
    "genießen", "geniessen", "genießt", "genoss", "verdunkele",
    "respektieren", "respektiere", "respektiert",
    "akzeptieren", "annehmen", "angenommen", "ablehnen", "abgelehnt",
    "stimmen", "stimmt", "stimmt's", "abstimmen", "abgestimmt",
    "markieren", "markiert", "operiert", "salutierend", "probier's", "probiert",
    "verschwinden", "verschwindet", "verschwand", "verschwunden",
    "erscheinen", "erscheint", "erschien", "erschienen",
    "treffen", "treffe", "trifft", "traf", "getroffen",
    "begegnen", "begegnet", "begegnete",
    "verlassen", "verlässt", "verläßt", "verließ",
    "verändern", "verändert", "veränderte", "verwandeln", "verwandelt",
    "entschuldigen", "entschuldige", "entschuldigt",
    "verzeihen", "verzeihe", "verzeiht", "verzieh",
    "bedauern", "bedaure", "bedauert",
    "erlauben", "erlaube", "erlaubt", "erlaubte",
    "verbieten", "verbiete", "verbietet", "verbot", "verboten",
    "befehlen", "befehle", "befiehlt", "befahl", "befohlen",
    "gehorchen", "gehorcht", "gehorchte",
    "dienen", "diene", "dient", "diente", "gedient",
    "pfänden", "gepfändet", "rechnen", "rechnet", "gerechnet",
    "zählen", "zähle", "zählt", "zählte", "gezählt",
    "wiegen", "wiegt", "wog", "gewogen",
    "messen", "misst", "mißt", "maß", "gemessen",
    "packen", "packt", "packte", "gepackt",
    "decken", "deckt", "deckte", "deck",
    "einsammeln", "einsammelt", "sammeln", "sammelt",
    "bloßstellen", "schwatzen", "schwatzt", "einschreiten", "unterwerfe", "unterwerfen",
    "aufdecken", "zudecken", "hinlegen", "aufstehen", "einsteigen", "aussteigen",
    "abfahren", "ankommen", "zurückkehren", "vorbeigehen", "vorbeifahren",
    "kugeln", "komponiert", "erfunden", "übernachtet", "gestiftet", "besucht", "treibe", "treiben",
    # Klassisch-poetische Verbformen (Goethe, Schiller, Büchner, 18./19. Jh. – Synkope/Apokope)
    "gehn", "stehn", "sehn", "geschehn", "ziehn", "fliehn", "drehn", "wehn", "blühn", "glühn",
    "mühn", "ruhn", "thun", "thu", "thut", "that", "thaten", "gethan",
    "seh", "geh", "steh", "mach", "sag", "frag", "hör", "fühl", "glaub", "denk", "bring",
    "bleib", "find", "schau", "ruf", "schweig", "lauf", "fahr", "trag", "schlag", "zieh",
    "flieh", "leb", "lieb", "kenn", "nenn", "führ", "spür", "rühr", "trau", "bau", "schreib",
    "lies", "iß", "iss", "trink", "schlaf", "lach", "wein", "sing", "spiel", "hilf", "rett",
    "rette", "gieb", "giebt", "gibt's", "geht's", "steht's", "kommt's", "macht's", "tut's", "thut's",
    "wirkt", "wirken", "paßt", "passt", "passen", "lernt", "lernen", "lernte", "gelernt",
    "gabst", "nahmst", "kamst", "sahst", "sprachst", "gingst", "standst", "bliebst",
    "brach", "brachen", "brechen", "bricht", "verbirgt", "verbergen", "verbarg",
    "wächst", "dringt", "drang", "klingt", "singt", "springt", "sprang", "schwingt",
    "glüht", "blüht", "fließt", "fliesst", "floß", "floss", "schwebt", "bebt", "strebt",
    "schafft", "schuf", "greift", "schleift", "pfeift", "reißt", "reisst", "riß", "riss",
    "beißt", "beisst", "biß", "biss", "scheint", "weint", "meint", "dient", "sühnt",
}

# Suffix hints
NOMEN_SUFFIXES = (
    "ung", "ungen", "heit", "heiten", "keit", "keiten", "schaft", "schaften",
    "tion", "tionen", "ität", "itäten", "ismus", "ling", "linge", "nis", "nisse",
    "tum", "chen", "lein", "werk", "werke", "stadt", "städte", "wald", "meister",
    "mann", "männer", "frau", "frauen", "haus", "häuser", "zug", "züge", "bahn",
    "ton", "not", "zeit", "zeiten", "geld", "gelder", "recht", "gericht", "pflicht",
    "schuld", "schulden", "liebe", "angst", "furcht", "stille", "musik", "kunst",
    "welt", "leben", "tod", "mord", "krieg", "frieden", "freiheit", "wahrheit",
    "milliarde", "milliarden", "million", "millionen", "stiftung", "versamml",
    "direktion", "kommission", "station", "aktion", "emotion", "religion",
)

ADJ_SUFFIXES = (
    "lich", "liche", "lichen", "licher", "liches", "lichem",
    "isch", "ische", "ischen", "ischer", "isches", "ischem",
    "ig", "ige", "igen", "iger", "iges", "igem",
    "bar", "bare", "baren", "barer", "bares", "barem",
    "sam", "same", "samen", "samer", "sames", "samem",
    "haft", "hafte", "haften", "hafter", "haftes", "haftem",
    "los", "lose", "losen", "loser", "loses", "losem",
    "voll", "volle", "vollen", "voller", "volles", "vollem",
    "end", "ende", "enden", "ender", "endes", "endem",
    "iv", "ive", "iven", "iver", "ives",
    "ell", "elle", "ellen", "eller", "elles",
)

VERB_PREFIXES = (
    "ab", "an", "auf", "aus", "be", "bei", "durch", "ein", "ent", "er", "fort",
    "ge", "her", "hin", "los", "mit", "nach", "über", "um", "unter", "ver",
    "vor", "weg", "weiter", "wieder", "zer", "zu", "zurück", "zusammen",
)


EN_ART_PRON = {
    "the", "a", "an", "i", "you", "he", "she", "it", "we", "they", "me", "him", "her", "us", "them",
    "my", "your", "his", "its", "our", "their", "mine", "yours", "hers", "ours", "theirs",
    "myself", "yourself", "himself", "herself", "itself", "ourselves", "themselves",
    "this", "that", "these", "those", "who", "whom", "whose", "which", "what", "thou", "thee", "thy", "thine", "ye",
    "all", "some", "any", "no", "none", "each", "every", "both", "few", "many", "most", "other", "another", "such", "one", "nothing", "something", "someone", "anyone", "nobody",
}
EN_PARTICLES = {
    "and", "or", "but", "nor", "for", "yet", "so", "if", "because", "although", "though", "while", "when", "where", "as", "than", "unless", "until", "before", "after", "since",
    "in", "on", "at", "to", "from", "by", "with", "of", "about", "into", "through", "during", "above", "below", "between", "under", "over", "out", "up", "down", "off", "against", "without", "within", "upon", "unto",
    "not", "never", "now", "then", "here", "there", "very", "too", "also", "just", "only", "still", "even", "well", "more", "less", "again", "ever", "always", "often", "soon", "away", "back", "forth", "thus", "hence", "therefore", "however", "nay", "aye", "oh", "o", "ah", "yes", "no", "alas", "pray", "well",
}
EN_AUX = {
    "be", "am", "is", "are", "was", "were", "been", "being", "art", "wert",
    "have", "has", "had", "having", "hast", "hath", "hadst",
    "do", "does", "did", "done", "doing", "dost", "doth", "didst",
    "will", "would", "shall", "should", "can", "could", "may", "might", "must", "wilt", "shalt", "canst", "wouldst", "shouldst",
    "don't", "doesn't", "didn't", "won't", "wouldn't", "can't", "couldn't", "isn't", "aren't", "wasn't", "weren't", "haven't", "hasn't", "hadn't", "i'm", "i've", "i'll", "i'd", "it's", "that's", "there's", "'tis", "'twas",
    "t", "s", "d", "ll", "re", "ve", "m",
}
EN_VERBS = {
    "come", "comes", "came", "go", "goes", "went", "gone", "make", "makes", "made", "take", "takes", "took", "taken",
    "give", "gives", "gave", "given", "see", "sees", "saw", "seen", "know", "knows", "knew", "known",
    "think", "thinks", "thought", "say", "says", "said", "tell", "tells", "told", "let", "lets",
    "speak", "speaks", "spoke", "spoken", "hear", "hears", "heard", "look", "looks", "love", "loves",
    "die", "dies", "live", "lives", "keep", "keeps", "kept", "find", "finds", "found", "hold", "holds", "held",
    "stand", "stands", "stood", "sit", "sits", "sat", "turn", "turns", "bring", "brings", "brought",
    "call", "calls", "leave", "leaves", "left", "feel", "feels", "felt", "seem", "seems", "ask", "asks",
    "play", "plays", "run", "runs", "ran", "move", "moves", "show", "shows", "mean", "means", "meant",
    "set", "sets", "put", "puts", "follow", "follows", "believe", "believes", "fear", "fears", "kill", "kills",
    "sleep", "sleeps", "slept", "weep", "weeps", "wept", "swear", "swears", "swore", "send", "sends", "sent",
    "read", "write", "wrote", "written", "bear", "bore", "born", "fall", "falls", "fell", "fallen",
    "drink", "drank", "eat", "ate", "fight", "fought", "meet", "met", "pay", "paid", "buy", "bought",
    "lose", "lost", "win", "won", "grow", "grew", "break", "broke", "broken", "draw", "drew", "drawn",
}
EN_ADJS = {
    "good", "great", "noble", "fair", "sweet", "true", "dear", "dead", "old", "young", "mad", "foul",
    "poor", "rich", "bad", "ill", "long", "little", "small", "big", "large", "own", "high", "deep",
    "dark", "light", "cold", "hot", "warm", "black", "white", "red", "blue", "green", "yellow", "pale",
    "wild", "strange", "false", "free", "full", "empty", "heavy", "hard", "soft", "kind", "gentle",
    "brave", "wise", "wicked", "bloody", "sad", "merry", "happy", "proud", "strong", "weak", "right",
    "wrong", "best", "better", "worst", "worse", "last", "first", "next", "new", "same", "whole",
    "deadly", "honest", "worthy", "mighty", "royal", "horrible", "terrible", "silent", "quiet", "sure",
    "certain", "clear", "pure", "clean", "blind", "sick", "alive", "alone", "ready", "late", "early",
}
FR_ART_PRON = {
    "le", "la", "les", "un", "une", "des", "du", "au", "aux", "l", "d", "j", "m", "t", "s", "c", "n", "qu",
    "je", "tu", "il", "elle", "on", "nous", "vous", "ils", "elles", "me", "te", "se", "lui", "leur", "moi", "toi", "eux",
    "mon", "ma", "mes", "ton", "ta", "tes", "son", "sa", "ses", "notre", "nos", "votre", "vos", "leurs",
    "ce", "cet", "cette", "ces", "cela", "ça", "ceci", "qui", "que", "quoi", "dont", "où", "tout", "tous", "toute", "toutes", "rien", "personne", "quelque", "même", "autre", "autres",
}
FR_PARTICLES = {
    "et", "ou", "mais", "donc", "or", "ni", "car", "si", "comme", "quand", "lorsque", "puisque", "parce",
    "de", "à", "en", "dans", "sur", "sous", "avec", "sans", "pour", "par", "chez", "vers", "entre", "contre", "avant", "après", "depuis", "pendant",
    "ne", "pas", "plus", "point", "jamais", "très", "bien", "mal", "peu", "trop", "aussi", "encore", "déjà", "toujours", "ici", "là", "alors", "ainsi", "oui", "non", "ah", "oh", "eh", "hélas", "voilà", "voici", "enfin", "pourtant", "cependant",
}
FR_AUX = {
    "être", "suis", "es", "est", "sommes", "êtes", "sont", "étais", "était", "étions", "étaient", "fus", "fut", "sera", "serai", "serait", "sois", "soit", "été",
    "avoir", "ai", "as", "a", "avons", "avez", "ont", "avais", "avait", "avions", "avaient", "eus", "eut", "aura", "aurait", "aie", "ait", "eu",
    "faire", "fais", "fait", "font", "pouvoir", "peux", "peut", "pouvons", "peuvent", "vouloir", "veux", "veut", "voulons", "veulent", "devoir", "dois", "doit", "falloir", "faut",
}


def detect_language(word_counts: dict) -> str:
    de_s = sum(word_counts.get(w, 0) for w in ("der", "die", "das", "und", "nicht", "ich", "ist"))
    en_s = sum(word_counts.get(w, 0) for w in ("the", "and", "of", "to", "that", "not", "with"))
    fr_s = sum(word_counts.get(w, 0) for w in ("le", "la", "les", "de", "et", "que", "pas", "vous"))
    if en_s > de_s * 1.3 and en_s >= fr_s:
        return "en"
    if fr_s > de_s * 1.3 and fr_s > en_s:
        return "fr"
    return "de"


def classify_word(word_lower: str, display_form: str = None, cap_ratio: float = None, lang: str = "de") -> tuple[str, str]:
    """
    Returns (major_pos, sub_pos):
      major_pos in {"NOMEN", "VERB", "ADJEKTIV", "PRONOMEN", "PARTIKEL", "HILFSVERB", "ZAHLWORT"}
    """
    w = word_lower.lower().strip()
    disp = display_form or word_lower
    is_cap = (cap_ratio >= 0.55) if cap_ratio is not None else (disp[0].isupper() if disp else False)

    if lang == "en":
        if w in ("the", "a", "an"):
            return ("PRONOMEN", "Artikel")
        if w in EN_ART_PRON:
            return ("PRONOMEN", "Pronomen")
        if w in EN_AUX or len(w) == 1:
            return ("HILFSVERB", "Hilfs-/Modalverb")
        if w in EN_PARTICLES:
            return ("PARTIKEL", "Partikel")
        if w in EN_VERBS and not is_cap:
            return ("VERB", "Vollverb")
        if w in EN_ADJS and not is_cap:
            return ("ADJEKTIV", "Adjektiv")
        if w.endswith(("ly",)) and len(w) > 4:
            return ("PARTIKEL", "Adverb")
        if w.endswith(("ed", "ing", "eth", "est")) and len(w) > 4 and not is_cap:
            return ("VERB", "Vollverb")
        if w.endswith(("ful", "less", "ous", "ive", "able", "ible", "al", "ic", "ish", "ary", "ory")) and not is_cap:
            return ("ADJEKTIV", "Adjektiv")
        return ("NOMEN", "Nomen")

    if lang == "fr":
        if w in ("le", "la", "les", "un", "une", "des", "du", "au", "aux"):
            return ("PRONOMEN", "Artikel")
        if w in FR_ART_PRON:
            return ("PRONOMEN", "Pronomen")
        if w in FR_AUX:
            return ("HILFSVERB", "Hilfs-/Modalverb")
        if w in FR_PARTICLES:
            return ("PARTIKEL", "Partikel")
        if w.endswith(("er", "ir", "re", "ons", "ez", "ent", "ait", "ais", "aient", "é", "ée")) and len(w) > 4 and not is_cap:
            return ("VERB", "Vollverb")
        if w.endswith(("eux", "euse", "if", "ive", "able", "ique", "aire", "el", "elle")) and not is_cap:
            return ("ADJEKTIV", "Adjektiv")
        return ("NOMEN", "Nomen")

    # 1. Exact closed function-word classes first (even if capitalized at sentence start!)
    if w in ARTIKEL:
        return ("PRONOMEN", "Artikel")
    if w in PRONOMEN:
        return ("PRONOMEN", "Pronomen")
    if w in HILFS_MODALVERBEN:
        return ("HILFSVERB", "Hilfs-/Modalverb")
    if w in ZAHLWOERTER:
        return ("ZAHLWORT", "Zahlwort")

    # Watch out for capitalized nouns that collide with closed-class words or adjectives/verbs!
    # Examples: "Morgen" (noun vs adverb), "Recht" (noun vs adverb), "Arm" (noun vs adj),
    # "Leben" (noun vs verb), "Schweigen" (noun vs verb), "Essen", "Wesen", "Leiden", "Sein", "Wohl", "Gut"
    NOUN_OVERRIDES_IF_CAP = {
        "morgen", "abend", "nacht", "mittag", "recht", "arm", "arme", "leben", "schweigen",
        "essen", "trinken", "sterben", "leiden", "wesen", "wohl", "gut", "güter", "schuld",
        "liebe", "ruhe", "stille", "furcht", "angst", "dank", "bitte", "frage", "antwort",
        "rede", "sprache", "stimme", "blick", "schritt", "sprung", "fall", "halt", "stand",
        "gang", "lauf", "flug", "zug", "schuss", "schuß", "schlag", "stich", "stoß", "griff",
        "druck", "klang", "ton", "laut", "ruf", "schrei", "lachen", "weinen", "singen",
        "spiel", "tanz", "arbeit", "kauf", "verkauf", "zahl", "preis", "wert", "lohn",
        "zorn", "hass", "haß", "neid", "stolz", "mut", "ernst", "scherz", "spass", "spaß",
        "glück", "pech", "not", "elend", "hunger", "durst", "frost", "hitze", "kälte",
        "licht", "dunkel", "schatten", "sonne", "mond", "stern", "himmel", "erde", "welt",
        "zeit", "stunde", "minute", "sekunde", "tag", "woche", "monat", "jahr", "alter",
        "jugend", "kind", "mann", "frau", "herr", "dame", "mensch", "leute", "volk", "stadt",
        "dorf", "land", "heimat", "haus", "tür", "türe", "fenster", "wand", "mauer", "dach",
        "weg", "straße", "strasse", "platz", "gasse", "brücke", "wald", "baum", "blume",
        "tier", "vogel", "hund", "katze", "panther", "pferd", "kuh", "hand", "fuß", "fuss",
        "kopf", "herz", "auge", "ohr", "mund", "nase", "haar", "blut", "leib", "körper",
        "seele", "geist", "sinn", "gedanke", "traum", "wunsch", "wille", "kraft", "macht",
        "gott", "teufel", "engel", "hölle", "himmel", "kirche", "pfarrer", "glocke",
        "geld", "gold", "silber", "eisen", "stein", "holz", "glas", "papier", "buch", "brief",
        "name", "wort", "satz", "lied", "musik", "kunst", "bild", "farbe", "kleid", "schuh",
        "hut", "mantel", "rock", "hose", "hemd", "ring", "uhr", "messer", "beil", "gewehr",
        "sarg", "grab", "kreuz", "fahne", "wagen", "auto", "schiff", "boot", "bahnhof",
        "gleis", "fahrplan", "laden", "geschäft", "ware", "wein", "bier", "schnaps", "milch",
        "brot", "fleisch", "wurst", "käse", "kaffee", "tee", "schokolade", "zigarre", "zigarette",
        "gast", "wirt", "arzt", "lehrer", "richter", "polizist", "butler", "maler", "krämer",
        "bürger", "bürgermeister", "gemeinde", "schule", "gericht", "gesetz", "urteil", "strafe",
        "tat", "mord", "verbrechen", "rache", "sühne", "gewissen", "moral", "ehre", "freiheit",
        "wahrheit", "lüge", "gerechtigkeit", "menschlichkeit", "humanität", "armut", "reichtum",
        "wohlstand", "luxus", "kredit", "stiftung", "milliarde", "million", "milliardärin",
        "prothese", "sänfte", "goldzahn", "balkon", "scheune", "apostel", "chor", "presse",
        "bühne", "hintergrund", "vorhang", "mitte", "seite", "ecke", "rand", "ende", "anfang",
        "schluss", "schluß", "teil", "stück", "ding", "sache", "grund", "folge", "ziel",
        "zweck", "mittel", "art", "weise", "form", "bild", "zeichen", "spur", "schatten",
        "vorschlag", "angebot", "entscheid", "beschluss", "beschluß", "abfahrt", "ankunft",
        "besuch", "abschied", "hochzeit", "ehe", "familie", "tochter", "sohn", "mutter", "vater",
        "gatte", "gattin", "bruder", "schwester", "freund", "feind", "nachbar", "zeuge",
    }

    if is_cap and w in NOUN_OVERRIDES_IF_CAP:
        return ("NOMEN", "Nomen")

    # Partikeln (Präpositionen, Konjunktionen, Adverbien, Interjektionen)
    if w in PRAEPOSITIONEN:
        return ("PARTIKEL", "Präposition")
    if w in KONJUNKTIONEN:
        return ("PARTIKEL", "Konjunktion")
    if w in ADVERBIEN:
        return ("PARTIKEL", "Adverb")
    if w in INTERJEKTIONEN:
        return ("PARTIKEL", "Interjektion/Modalpartikel")

    # Exact Verbs & Adjectives when NOT primarily capitalized as a noun
    if not is_cap:
        if w in COMMON_VERBS:
            return ("VERB", "Vollverb")
        if w in ADJ_EXACT:
            return ("ADJEKTIV", "Adjektiv")

    # Capitalized words in German (after removing closed classes) -> Nomen / Eigenname!
    # Exception: sentence-initial imperative/verb/adj that only occurred once at start of sentence!
    if is_cap:
        if w in COMMON_VERBS and not w.endswith(("en", "ung", "heit", "keit")):
            # e.g. "Flieh", "Laß", "Komm", "Schreib's", "Grüß", "Probier's" -> Verb!
            return ("VERB", "Vollverb")
        if w in ADJ_EXACT and w not in NOUN_OVERRIDES_IF_CAP:
            # e.g. "Vornehm", "Stolz", "Schön", "Exakt", "Charmant", "Richtig" (single-word replies!)
            # Check if it's clearly a substantivized noun (e.g. "Güllener", "Alte", "Unschuldigen", "Gute")
            if w in {"güllener", "unschuldigen", "alten", "armen", "reichen", "toten", "blinden", "fremden", "schweigenden", "lernbegierigen"}:
                return ("NOMEN", "Nomen")
            return ("ADJEKTIV", "Adjektiv")
        return ("NOMEN", "Nomen")

    # Lowercase fallback heuristics (morphology)
    if w.endswith("'s"):
        base = w[:-2]
        if base in HILFS_MODALVERBEN:
            return ("HILFSVERB", "Hilfs-/Modalverb")
        if base in PRAEPOSITIONEN or base in KONJUNKTIONEN or base in ADVERBIEN:
            return ("PARTIKEL", "Partikel")
        if base in PRONOMEN:
            return ("PRONOMEN", "Pronomen")
        return ("VERB", "Vollverb")
    if w.endswith("'") or "'" in w:
        base = w.rstrip("'")
        if base in HILFS_MODALVERBEN:
            return ("HILFSVERB", "Hilfs-/Modalverb")
        return ("VERB", "Vollverb")
    if w.endswith("hn") and len(w) >= 4:
        # Poetic syncopated infinitives: gehn, stehn, sehn, vergehn, bestehn, entfliehn...
        return ("VERB", "Vollverb")
    if w.endswith(ADJ_SUFFIXES) and not w.startswith("ge"):
        return ("ADJEKTIV", "Adjektiv")
    if w.startswith("ge") and (w.endswith("t") or w.endswith("en")) and len(w) >= 5:
        return ("VERB", "Vollverb")
    if w.endswith(("ieren", "iert", "ierte", "ierten", "en", "ern", "eln", "te", "ten", "test", "tet", "st", "t")):
        # Distinguish adjectives ending in -en/-er vs verbs
        if w.endswith(("ten", "te", "tet", "test", "ieren", "iert", "st")) or any(w.startswith(p) and len(w) > len(p) + 3 for p in VERB_PREFIXES):
            return ("VERB", "Vollverb")
        if w.endswith("en") and len(w) >= 4:
            return ("VERB", "Vollverb")
        if w.endswith("t") and len(w) >= 4:
            return ("VERB", "Vollverb")
    if w.endswith(("e", "er", "es", "em")):
        return ("ADJEKTIV", "Adjektiv")
    return ("ADJEKTIV", "Adjektiv")


if __name__ == "__main__":
    import json, os
    from collections import Counter

    SCRATCH = r"C:\Users\Simon\.gemini\antigravity\brain\19d1c526-a309-41cc-81af-8d2428d0942a\scratch"
    with open(os.path.join(SCRATCH, "full_payload.json"), encoding="utf-8") as f:
        P = json.load(f)

    pos_tok = Counter()
    sub_tok = Counter()
    pos_types = Counter()
    by_pos = {}

    for row in P["words"]:
        disp, low, tot, dia, stg, a1, a2, a3, is_stop = row
        # Fix display for 'er' (sentence-initial in stage directions)
        if low in ("er", "sie", "ihr", "ihnen", "aber"):
            disp_c = low
        else:
            disp_c = disp
        major, sub = classify_word(low, disp_c)
        pos_tok[major] += tot
        sub_tok[sub] += tot
        pos_types[major] += 1
        by_pos.setdefault(major, []).append((disp_c, low, tot, dia, stg, a1, a2, a3, sub))

    N = P["totals"]["drama_tokens"]
    print("=== WORTARTEN-VERTEILUNG (DER BESUCH DER ALTEN DAME) ===")
    for k, v in pos_tok.most_common():
        print(f"  {k:<12s}: {v:6d} Tokens ({v/N*100:5.2f}%) | {pos_types[k]:4d} Types")
    print("\n--- Feinaufschlüsselung ---")
    for k, v in sub_tok.most_common():
        print(f"  {k:<28s}: {v:6d} Tokens ({v/N*100:5.2f}%)")

    content_sum = pos_tok["NOMEN"] + pos_tok["VERB"] + pos_tok["ADJEKTIV"]
    func_sum = pos_tok["PRONOMEN"] + pos_tok["PARTIKEL"] + pos_tok["HILFSVERB"] + pos_tok["ZAHLWORT"]
    print(f"\n  INHALTSWÖRTER (Nomen + Vollverben + Adjektive): {content_sum:,} ({content_sum/N*100:.1f}%)")
    print(f"  FUNKTIONSWÖRTER (Pronomen/Artikel + Partikeln + Hilfsverben + Zahlw.): {func_sum:,} ({func_sum/N*100:.1f}%)")

    for cat in ("NOMEN", "VERB", "ADJEKTIV", "PRONOMEN", "PARTIKEL"):
        print(f"\n=== TOP 25 {cat} ===")
        for idx, item in enumerate(by_pos.get(cat, [])[:25], 1):
            print(f"  {idx:2d}. {item[0]:<20s} {item[2]:4d} (D:{item[3]:3d} R:{item[4]:3d} | A1:{item[5]:3d} A2:{item[6]:3d} A3:{item[7]:3d}) [{item[8]}]")
