"""
The marketplace taxonomy: 23 leaf categories of a DIY, home and garden catalogue, the attributes each one carries,
the values those attributes take, and the words sellers use for them in five languages.

Everything a seller writes is rendered from this file, and everything the resolver may publish is checked against it.
Key facets (`key=True`) drive the filters customers use and decide whether two listings can be the same product.
"""
from __future__ import annotations

from dataclasses import dataclass, field

LANGS = ("fr", "es", "it", "de", "en")


@dataclass(frozen=True)
class Attr:
    name: str
    dim: str            # what kind of quantity: voltage, length, count, enum ...
    values: tuple       # canonical values (numbers in canonical units, or enum codes)
    key: bool = False   # a filter facet and a matching key
    in_text: float = 0.85  # how often a seller who writes attributes writes this one
    visual: bool = False   # visible in the product image


@dataclass(frozen=True)
class Category:
    code: str
    parent: str
    nouns: dict
    attrs: tuple
    confusable: tuple = field(default=())


def A(name, dim, values, key=False, in_text=0.85, visual=False):
    return Attr(name, dim, tuple(values), key, in_text, visual)


COLOURS = ("black", "white", "grey", "chrome", "green", "blue", "red", "yellow")

CATEGORIES: tuple[Category, ...] = (
    Category("cordless_drill", "power_tools", {
        "fr": ["perceuse-visseuse sans fil", "perceuse visseuse"], "en": ["cordless drill driver", "drill driver"],
        "de": ["Akku-Bohrschrauber", "Bohrschrauber"], "es": ["taladro atornillador", "taladro inalambrico"],
        "it": ["trapano avvitatore", "avvitatore a batteria"]},
        (A("voltage_v", "voltage", (10.8, 12, 18, 36), True), A("battery_ah", "charge", (1.5, 2.0, 4.0, 5.0), True),
         A("chuck_mm", "length", (10, 13)), A("torque_nm", "torque", (30, 45, 60, 80)),
         A("colour", "colour", ("green", "blue", "yellow", "black"), in_text=0.25, visual=True)),
        ("impact_driver",)),
    Category("impact_driver", "power_tools", {
        "fr": ["visseuse a chocs", "visseuse impact"], "en": ["impact driver"], "de": ["Akku-Schlagschrauber", "Schlagschrauber"],
        "es": ["atornillador de impacto"], "it": ["avvitatore a impulsi"]},
        (A("voltage_v", "voltage", (10.8, 12, 18), True), A("battery_ah", "charge", (2.0, 4.0, 5.0), True),
         A("torque_nm", "torque", (110, 160, 180, 200), True),
         A("colour", "colour", ("green", "blue", "yellow", "black"), in_text=0.25, visual=True)),
        ("cordless_drill",)),
    Category("angle_grinder", "power_tools", {
        "fr": ["meuleuse d'angle", "meuleuse"], "en": ["angle grinder"], "de": ["Winkelschleifer"],
        "es": ["amoladora angular", "radial"], "it": ["smerigliatrice angolare", "flex"]},
        (A("power_w", "power", (750, 900, 1200, 2000, 2200), True), A("disc_mm", "length", (115, 125, 230), True),
         A("colour", "colour", ("green", "blue", "yellow"), in_text=0.25, visual=True)),
        ("circular_saw",)),
    Category("circular_saw", "power_tools", {
        "fr": ["scie circulaire"], "en": ["circular saw"], "de": ["Handkreissaege", "Kreissaege"],
        "es": ["sierra circular"], "it": ["sega circolare"]},
        (A("power_w", "power", (1200, 1400, 1600, 1800), True), A("blade_mm", "length", (165, 184, 190, 210), True)),
        ("jigsaw", "angle_grinder")),
    Category("jigsaw", "power_tools", {
        "fr": ["scie sauteuse"], "en": ["jigsaw"], "de": ["Stichsaege"], "es": ["sierra de calar"], "it": ["seghetto alternativo"]},
        (A("power_w", "power", (500, 650, 710, 800), True),
         A("colour", "colour", ("green", "blue", "yellow"), in_text=0.25, visual=True)),
        ("circular_saw",)),
    Category("hammer", "hand_tools", {
        "fr": ["marteau de menuisier", "marteau"], "en": ["claw hammer", "hammer"], "de": ["Schlosserhammer", "Hammer"],
        "es": ["martillo"], "it": ["martello"]},
        (A("weight_g", "mass", (300, 500, 600, 800, 1000), True),
         A("material", "material", ("steel", "fibreglass", "wood"), in_text=0.6, visual=True)),
        ()),
    Category("spirit_level", "hand_tools", {
        "fr": ["niveau a bulle"], "en": ["spirit level"], "de": ["Wasserwaage"], "es": ["nivel de burbuja"], "it": ["livella a bolla"]},
        (A("length_mm", "length", (400, 600, 800, 1000, 1200, 2000), True),
         A("colour", "colour", ("yellow", "red", "blue"), in_text=0.2, visual=True)),
        ("tape_measure",)),
    Category("tape_measure", "hand_tools", {
        "fr": ["metre ruban"], "en": ["tape measure"], "de": ["Massband", "Rollmeter"], "es": ["cinta metrica", "flexometro"],
        "it": ["metro a nastro", "flessometro"]},
        (A("length_mm", "length", (3000, 5000, 8000, 10000), True),),
        ("spirit_level",)),
    Category("wood_screw", "fixings", {
        "fr": ["vis a bois", "vis agglomere"], "en": ["wood screws", "chipboard screws"], "de": ["Holzschrauben", "Spanplattenschrauben"],
        "es": ["tornillos para madera"], "it": ["viti per legno"]},
        (A("diameter_mm", "length", (3.0, 3.5, 4.0, 5.0, 6.0), True), A("length_mm", "length", (16, 20, 30, 40, 50, 60, 80, 100), True),
         A("pieces", "count", (50, 100, 200, 500), True),
         A("material", "material", ("zinc_plated", "stainless", "steel"), True, in_text=0.7, visual=True)),
        ("bolt", "wall_plug")),
    Category("wall_plug", "fixings", {
        "fr": ["chevilles nylon", "chevilles"], "en": ["wall plugs"], "de": ["Duebel"], "es": ["tacos de nylon", "tacos"],
        "it": ["tasselli"]},
        (A("diameter_mm", "length", (5.0, 6.0, 8.0, 10.0, 12.0), True), A("length_mm", "length", (25, 30, 40, 50, 60)),
         A("pieces", "count", (20, 50, 100, 200), True)),
        ("wood_screw",)),
    Category("bolt", "fixings", {
        "fr": ["boulons", "vis metaux"], "en": ["hex bolts", "machine bolts"], "de": ["Sechskantschrauben", "Maschinenschrauben"],
        "es": ["tornillos hexagonales", "pernos"], "it": ["bulloni", "viti a testa esagonale"]},
        (A("thread_m", "thread", (4, 5, 6, 8, 10, 12), True), A("length_mm", "length", (16, 20, 30, 40, 50, 60, 80), True),
         A("pieces", "count", (10, 25, 50, 100), True),
         A("material", "material", ("zinc_plated", "stainless", "steel"), True, in_text=0.7, visual=True)),
        ("wood_screw",)),
    Category("mixer_tap", "plumbing", {
        "fr": ["mitigeur lavabo", "robinet mitigeur"], "en": ["basin mixer tap", "mixer tap"], "de": ["Einhebelmischer", "Mischbatterie"],
        "es": ["grifo monomando"], "it": ["miscelatore lavabo", "rubinetto miscelatore"]},
        (A("colour", "colour", ("chrome", "black", "white"), True, in_text=0.55, visual=True),
         A("material", "material", ("brass", "stainless"), in_text=0.6, visual=True)),
        ("shower_head",)),
    Category("pvc_pipe", "plumbing", {
        "fr": ["tube PVC", "tuyau PVC evacuation"], "en": ["PVC pipe"], "de": ["PVC-Rohr", "Abflussrohr"], "es": ["tubo PVC"],
        "it": ["tubo in PVC"]},
        (A("diameter_mm", "length", (32, 40, 50, 100), True), A("length_mm", "length", (1000, 2000, 3000, 4000), True)),
        ("garden_hose",)),
    Category("shower_head", "plumbing", {
        "fr": ["pomme de douche"], "en": ["shower head"], "de": ["Regenbrause", "Duschkopf"], "es": ["rociador de ducha", "alcachofa de ducha"],
        "it": ["soffione doccia"]},
        (A("diameter_mm", "length", (100, 200, 250, 300), True),
         A("colour", "colour", ("chrome", "black", "white"), True, in_text=0.5, visual=True)),
        ("mixer_tap",)),
    Category("led_bulb", "electrical", {
        "fr": ["ampoule LED"], "en": ["LED bulb"], "de": ["LED-Lampe", "LED Leuchtmittel"], "es": ["bombilla LED"], "it": ["lampadina LED"]},
        (A("socket", "socket", ("E27", "E14", "GU10"), True), A("power_w", "power", (4, 5, 7, 9, 12), True),
         A("lumen", "flux", (350, 470, 806, 1055)), A("colour_temp_k", "temperature", (2700, 4000, 6500), True)),
        ()),
    Category("extension_lead", "electrical", {
        "fr": ["multiprise", "rallonge multiprise"], "en": ["extension lead"], "de": ["Steckdosenleiste", "Mehrfachsteckdose"],
        "es": ["regleta", "base multiple"], "it": ["multipresa", "ciabatta"]},
        (A("sockets", "outlets", (3, 4, 5, 6), True), A("length_mm", "length", (1500, 3000, 5000), True),
         A("colour", "colour", ("white", "black"), in_text=0.4, visual=True)),
        ("electric_cable",)),
    Category("electric_cable", "electrical", {
        "fr": ["cable electrique", "cable R2V"], "en": ["electrical cable"], "de": ["Mantelleitung", "Stromkabel"],
        "es": ["cable electrico", "manguera electrica"], "it": ["cavo elettrico"]},
        (A("section_mm2", "section", (1.5, 2.5, 6.0), True), A("length_mm", "length", (10000, 25000, 50000, 100000), True),
         A("colour", "colour", ("grey", "black", "blue"), in_text=0.3, visual=True)),
        ("extension_lead",)),
    Category("garden_hose", "garden", {
        "fr": ["tuyau d'arrosage"], "en": ["garden hose"], "de": ["Gartenschlauch"], "es": ["manguera de jardin"],
        "it": ["tubo da giardino", "tubo per irrigazione"]},
        (A("diameter_mm", "length", (13, 15, 19), True), A("length_mm", "length", (15000, 20000, 25000, 50000), True),
         A("colour", "colour", ("green", "yellow", "grey"), in_text=0.3, visual=True)),
        ("pvc_pipe",)),
    Category("lawn_mower", "garden", {
        "fr": ["tondeuse a gazon electrique", "tondeuse"], "en": ["electric lawn mower", "lawnmower"], "de": ["Elektro-Rasenmaeher", "Rasenmaeher"],
        "es": ["cortacesped electrico"], "it": ["tosaerba elettrico", "rasaerba"]},
        (A("power_w", "power", (1000, 1300, 1600, 1800), True), A("cut_width_mm", "length", (320, 340, 370, 420, 460), True)),
        ("hedge_trimmer",)),
    Category("hedge_trimmer", "garden", {
        "fr": ["taille-haie sans fil", "taille-haie"], "en": ["cordless hedge trimmer", "hedge trimmer"], "de": ["Akku-Heckenschere", "Heckenschere"],
        "es": ["cortasetos"], "it": ["tagliasiepi"]},
        (A("voltage_v", "voltage", (18, 36), True), A("blade_mm", "length", (450, 520, 550, 600), True)),
        ("lawn_mower",)),
    Category("pressure_washer", "garden", {
        "fr": ["nettoyeur haute pression"], "en": ["pressure washer"], "de": ["Hochdruckreiniger"], "es": ["hidrolimpiadora"],
        "it": ["idropulitrice"]},
        (A("power_w", "power", (1400, 1800, 2100), True), A("pressure_bar", "pressure", (110, 130, 140, 160), True)),
        ()),
    Category("wall_paint", "paint_decor", {
        "fr": ["peinture mur et plafond", "peinture murale"], "en": ["emulsion wall paint", "wall paint"], "de": ["Innenfarbe", "Wandfarbe"],
        "es": ["pintura plastica", "pintura para paredes"], "it": ["idropittura", "pittura murale"]},
        (A("volume_ml", "volume", (1000, 2500, 5000, 10000), True),
         A("colour", "colour", ("white", "grey", "green", "blue", "yellow"), True, in_text=0.6, visual=True),
         A("finish", "finish", ("matte", "satin", "gloss"), True, in_text=0.75)),
        ()),
    Category("floor_tile", "paint_decor", {
        "fr": ["carrelage sol", "carreau gres cerame"], "en": ["porcelain floor tile", "floor tile"], "de": ["Feinsteinzeug Bodenfliese", "Bodenfliese"],
        "es": ["baldosa porcelanica", "azulejo de suelo"], "it": ["gres porcellanato", "piastrella"]},
        (A("width_mm", "length", (300, 450, 600), True), A("height_mm", "length", (300, 600, 1200), True),
         A("material", "material", ("porcelain", "ceramic"), True, in_text=0.7),
         A("colour", "colour", ("grey", "white", "black"), in_text=0.45, visual=True)),
        ()),
)

BY_CODE = {c.code: c for c in CATEGORIES}
CODES = tuple(c.code for c in CATEGORIES)

# Words for attribute labels in descriptions ("Tension : 18 V").
LABELS = {
    "voltage_v": {"fr": "Tension", "en": "Voltage", "de": "Spannung", "es": "Voltaje", "it": "Tensione"},
    "battery_ah": {"fr": "Batterie", "en": "Battery", "de": "Akku", "es": "Bateria", "it": "Batteria"},
    "chuck_mm": {"fr": "Mandrin", "en": "Chuck", "de": "Bohrfutter", "es": "Portabrocas", "it": "Mandrino"},
    "torque_nm": {"fr": "Couple", "en": "Torque", "de": "Drehmoment", "es": "Par", "it": "Coppia"},
    "power_w": {"fr": "Puissance", "en": "Power", "de": "Leistung", "es": "Potencia", "it": "Potenza"},
    "disc_mm": {"fr": "Disque", "en": "Disc", "de": "Scheibe", "es": "Disco", "it": "Disco"},
    "blade_mm": {"fr": "Lame", "en": "Blade", "de": "Blatt", "es": "Hoja", "it": "Lama"},
    "weight_g": {"fr": "Poids", "en": "Weight", "de": "Gewicht", "es": "Peso", "it": "Peso"},
    "length_mm": {"fr": "Longueur", "en": "Length", "de": "Laenge", "es": "Longitud", "it": "Lunghezza"},
    "diameter_mm": {"fr": "Diametre", "en": "Diameter", "de": "Durchmesser", "es": "Diametro", "it": "Diametro"},
    "thread_m": {"fr": "Filetage", "en": "Thread", "de": "Gewinde", "es": "Rosca", "it": "Filettatura"},
    "pieces": {"fr": "Quantite", "en": "Quantity", "de": "Menge", "es": "Cantidad", "it": "Quantita"},
    "section_mm2": {"fr": "Section", "en": "Cross-section", "de": "Querschnitt", "es": "Seccion", "it": "Sezione"},
    "cut_width_mm": {"fr": "Largeur de coupe", "en": "Cutting width", "de": "Schnittbreite", "es": "Ancho de corte", "it": "Larghezza di taglio"},
    "pressure_bar": {"fr": "Pression", "en": "Pressure", "de": "Druck", "es": "Presion", "it": "Pressione"},
    "volume_ml": {"fr": "Contenance", "en": "Volume", "de": "Inhalt", "es": "Capacidad", "it": "Capacita"},
    "lumen": {"fr": "Flux lumineux", "en": "Luminous flux", "de": "Lichtstrom", "es": "Flujo luminoso", "it": "Flusso luminoso"},
    "colour_temp_k": {"fr": "Temperature de couleur", "en": "Colour temperature", "de": "Farbtemperatur", "es": "Temperatura de color", "it": "Temperatura colore"},
    "socket": {"fr": "Culot", "en": "Cap", "de": "Sockel", "es": "Casquillo", "it": "Attacco"},
    "sockets": {"fr": "Prises", "en": "Sockets", "de": "Steckdosen", "es": "Tomas", "it": "Prese"},
    "width_mm": {"fr": "Largeur", "en": "Width", "de": "Breite", "es": "Ancho", "it": "Larghezza"},
    "height_mm": {"fr": "Hauteur", "en": "Height", "de": "Hoehe", "es": "Alto", "it": "Altezza"},
    "colour": {"fr": "Couleur", "en": "Colour", "de": "Farbe", "es": "Color", "it": "Colore"},
    "material": {"fr": "Matiere", "en": "Material", "de": "Material", "es": "Material", "it": "Materiale"},
    "finish": {"fr": "Finition", "en": "Finish", "de": "Glanzgrad", "es": "Acabado", "it": "Finitura"},
}

# Enum words per language. The first word is the one sellers use most.
ENUM_WORDS = {
    "colour": {
        "black": {"fr": ["noir"], "en": ["black"], "de": ["schwarz"], "es": ["negro"], "it": ["nero"]},
        "white": {"fr": ["blanc"], "en": ["white"], "de": ["weiss"], "es": ["blanco"], "it": ["bianco"]},
        "grey": {"fr": ["gris"], "en": ["grey", "gray"], "de": ["grau"], "es": ["gris"], "it": ["grigio"]},
        "chrome": {"fr": ["chrome", "chromé"], "en": ["chrome"], "de": ["chrom", "verchromt"], "es": ["cromado"], "it": ["cromato"]},
        "green": {"fr": ["vert"], "en": ["green"], "de": ["gruen"], "es": ["verde"], "it": ["verde"]},
        "blue": {"fr": ["bleu"], "en": ["blue"], "de": ["blau"], "es": ["azul"], "it": ["blu"]},
        "red": {"fr": ["rouge"], "en": ["red"], "de": ["rot"], "es": ["rojo"], "it": ["rosso"]},
        "yellow": {"fr": ["jaune"], "en": ["yellow"], "de": ["gelb"], "es": ["amarillo"], "it": ["giallo"]},
    },
    "material": {
        "steel": {"fr": ["acier"], "en": ["steel"], "de": ["stahl"], "es": ["acero"], "it": ["acciaio"]},
        "stainless": {"fr": ["inox"], "en": ["stainless steel", "stainless"], "de": ["edelstahl"], "es": ["inoxidable"], "it": ["inox"]},
        "zinc_plated": {"fr": ["zingue"], "en": ["zinc plated"], "de": ["verzinkt"], "es": ["zincado"], "it": ["zincato"]},
        "brass": {"fr": ["laiton"], "en": ["brass"], "de": ["messing"], "es": ["laton"], "it": ["ottone"]},
        "fibreglass": {"fr": ["fibre de verre"], "en": ["fibreglass"], "de": ["fiberglas"], "es": ["fibra de vidrio"], "it": ["fibra di vetro"]},
        "wood": {"fr": ["bois"], "en": ["wooden"], "de": ["holz"], "es": ["madera"], "it": ["legno"]},
        "porcelain": {"fr": ["gres cerame"], "en": ["porcelain"], "de": ["feinsteinzeug"], "es": ["porcelanico"], "it": ["gres porcellanato"]},
        "ceramic": {"fr": ["ceramique"], "en": ["ceramic"], "de": ["keramik"], "es": ["ceramica"], "it": ["ceramica"]},
    },
    "finish": {
        "matte": {"fr": ["mat"], "en": ["matt", "matte"], "de": ["matt"], "es": ["mate"], "it": ["opaco"]},
        "satin": {"fr": ["satin", "satine"], "en": ["satin", "silk"], "de": ["seidenmatt"], "es": ["satinado"], "it": ["satinato"]},
        "gloss": {"fr": ["brillant"], "en": ["gloss"], "de": ["glaenzend"], "es": ["brillante"], "it": ["lucido"]},
    },
    # Colour temperature words: "warm white" is 2700 K. Sellers write either the number or the words.
    "temperature": {
        2700: {"fr": ["blanc chaud"], "en": ["warm white"], "de": ["warmweiss"], "es": ["luz calida"], "it": ["luce calda"]},
        4000: {"fr": ["blanc neutre"], "en": ["cool white"], "de": ["neutralweiss"], "es": ["luz neutra"], "it": ["luce naturale"]},
        6500: {"fr": ["lumiere du jour"], "en": ["daylight"], "de": ["tageslicht"], "es": ["luz dia"], "it": ["luce diurna"]},
    },
}

# Pack-size words: "lot de 100", "100 Stueck".
COUNT_WORDS = {"fr": ("lot de", "pieces"), "en": ("pack of", "pcs"), "de": ("Packung", "Stueck"), "es": ("caja de", "uds"), "it": ("confezione da", "pz")}
OUTLET_WORDS = {"fr": "prises", "en": "way", "de": "fach", "es": "tomas", "it": "prese"}
FILLER = {
    "fr": ["professionnel", "haute qualite", "livraison rapide", "garantie 2 ans", "pas cher"],
    "en": ["professional", "heavy duty", "fast delivery", "2 year warranty", "best price"],
    "de": ["Profi", "hochwertig", "schneller Versand", "2 Jahre Garantie", "guenstig"],
    "es": ["profesional", "alta calidad", "envio rapido", "garantia 2 anos", "barato"],
    "it": ["professionale", "alta qualita", "spedizione veloce", "garanzia 2 anni", "economico"],
}
KIT_WORDS = {"fr": "avec 2 batteries et chargeur", "en": "with 2 batteries and charger", "de": "mit 2 Akkus und Ladegeraet",
             "es": "con 2 baterias y cargador", "it": "con 2 batterie e caricabatterie"}

BRANDS = {
    "power_tools": ["Voltrex", "Kraftmann", "Ferrona", "Atelio", "Brikor", "Toolmark"],
    "hand_tools": ["Ferrona", "Atelio", "Stahlwerk", "Precisa"],
    "fixings": ["Fixano", "Stahlwerk", "Vissa", "Ancora"],
    "plumbing": ["Aquelle", "Rivolo", "Hydrova"],
    "electrical": ["Luminex", "Elektra", "Volto"],
    "garden": ["Verdano", "Gartenhof", "Voltrex", "Kraftmann"],
    "paint_decor": ["Colorine", "Pigmenta", "Terrano", "Ceramo"],
}

# Numbers some sellers spell out in descriptions ("vingt-cinq metres"). The parser deliberately does not read these;
# the validation step does, so a model that reads them can be checked against the text.
NUMBER_WORDS = {
    "fr": {2: "deux", 3: "trois", 4: "quatre", 5: "cinq", 6: "six", 10: "dix", 12: "douze", 18: "dix-huit", 20: "vingt",
           25: "vingt-cinq", 36: "trente-six", 50: "cinquante", 100: "cent", 200: "deux cents", 500: "cinq cents"},
    "en": {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 10: "ten", 12: "twelve", 18: "eighteen", 20: "twenty",
           25: "twenty-five", 36: "thirty-six", 50: "fifty", 100: "one hundred", 200: "two hundred", 500: "five hundred"},
    "de": {2: "zwei", 3: "drei", 4: "vier", 5: "fuenf", 6: "sechs", 10: "zehn", 12: "zwoelf", 18: "achtzehn", 20: "zwanzig",
           25: "fuenfundzwanzig", 36: "sechsunddreissig", 50: "fuenfzig", 100: "hundert", 200: "zweihundert", 500: "fuenfhundert"},
    "es": {2: "dos", 3: "tres", 4: "cuatro", 5: "cinco", 6: "seis", 10: "diez", 12: "doce", 18: "dieciocho", 20: "veinte",
           25: "veinticinco", 36: "treinta y seis", 50: "cincuenta", 100: "cien", 200: "doscientos", 500: "quinientos"},
    "it": {2: "due", 3: "tre", 4: "quattro", 5: "cinque", 6: "sei", 10: "dieci", 12: "dodici", 18: "diciotto", 20: "venti",
           25: "venticinque", 36: "trentasei", 50: "cinquanta", 100: "cento", 200: "duecento", 500: "cinquecento"},
}
UNIT_WORDS = {
    "metre": {"fr": "metres", "en": "metres", "de": "Meter", "es": "metros", "it": "metri"},
    "volt": {"fr": "volts", "en": "volts", "de": "Volt", "es": "voltios", "it": "volt"},
    "piece": {"fr": "pieces", "en": "pieces", "de": "Stueck", "es": "unidades", "it": "pezzi"},
    "outlet": {"fr": "prises", "en": "sockets", "de": "Steckdosen", "es": "tomas", "it": "prese"},
    "litre": {"fr": "litres", "en": "litres", "de": "Liter", "es": "litros", "it": "litri"},
}
