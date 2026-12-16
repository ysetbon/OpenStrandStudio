"""Example requests for the agent's empty box, in every language of the app.

The box shows one at random, greyed, with "Press Tab to accept" after it, as in
Claude Code and Codex: Tab puts it in the box to send or change. A new one is
drawn for each request, so the box does not say the same thing every time.

Each language has COUNT different requests, made from the kinds of design the
agent builds (bracelet weaves, Turk's heads, rings, Chinese knots, knots tied
step by step...), their sizes and the color names the agent knows. They are
made the same way every time (a fixed seed), so a language's list never
changes between runs, and every kind of design takes its turn in the list.
"""

import random

COUNT = 2000  # requests per language

# Sizes the agent builds: m x n stitches (each 1 to 8), Turk's heads whose leads
# and bights share no factor, braids of three to seven strands.
MXN = ((2, 2), (3, 2), (2, 3), (3, 3), (4, 3), (3, 4), (5, 3), (4, 4), (5, 4), (6, 3),
       (5, 5), (6, 4), (7, 3), (6, 6), (8, 4), (7, 5))
TURKS = ((2, 3), (3, 2), (2, 5), (2, 7), (3, 4), (3, 5), (4, 3), (4, 5), (3, 7), (5, 4),
         (5, 6), (4, 7), (5, 7), (6, 5), (7, 4))
STRANDS = (3, 4, 5, 6, 7)

# The designs: (sizes, how many colors). The phrases, per language, are in the
# same order; {c} is where the colors go, {m} {n}, {leads} {bights} and {k} the size.
DESIGNS = (
    ('mxn', 2), ('mxn', 2), ('mxn', 2),
    ('turks', 1), ('turks', 1), ('turks', 1),
    ('strands', 2),
    (None, 2), (None, 2), (None, 1), (None, 1), (None, 2), (None, 3), (None, 2), (None, 2),
    (None, 2), (None, 1), (None, 1), (None, 2), (None, 2), (None, 1), (None, 1), (None, 2),
    (None, 2), (None, 2), (None, 2), (None, 2), (None, 1), (None, 1), (None, 1),
)

# The color names the agent knows (teal, gold, rose, violet, jade, copper,
# crimson, sky blue, red, yellow, orange, green, blue, purple, pink, brown,
# black, white, grey), in this order in every language.
COLORS = {
    'en': ('teal', 'gold', 'rose', 'violet', 'jade', 'copper', 'crimson', 'sky blue', 'red', 'yellow',
           'orange', 'green', 'blue', 'purple', 'pink', 'brown', 'black', 'white', 'grey'),
    'fr': ('sarcelle', 'or', 'vieux rose', 'violet', 'jade', 'cuivre', 'cramoisi', 'bleu ciel', 'rouge',
           'jaune', 'orange', 'vert', 'bleu', 'pourpre', 'rose', 'marron', 'noir', 'blanc', 'gris'),
    'de': ('Petrol', 'Gold', 'Altrosa', 'Violett', 'Jade', 'Kupfer', 'Karminrot', 'Himmelblau', 'Rot',
           'Gelb', 'Orange', 'Grün', 'Blau', 'Lila', 'Rosa', 'Braun', 'Schwarz', 'Weiß', 'Grau'),
    'it': ('verde acqua', 'oro', 'rosa antico', 'viola', 'giada', 'rame', 'cremisi', 'azzurro', 'rosso',
           'giallo', 'arancione', 'verde', 'blu', 'porpora', 'rosa', 'marrone', 'nero', 'bianco', 'grigio'),
    'es': ('verde azulado', 'dorado', 'rosa palo', 'violeta', 'jade', 'cobre', 'carmesí', 'celeste', 'rojo',
           'amarillo', 'naranja', 'verde', 'azul', 'morado', 'rosa', 'marrón', 'negro', 'blanco', 'gris'),
    'pt': ('azul-petróleo', 'dourado', 'rosa antigo', 'violeta', 'jade', 'cobre', 'carmesim', 'azul-celeste',
           'vermelho', 'amarelo', 'laranja', 'verde', 'azul', 'roxo', 'rosa', 'marrom', 'preto', 'branco',
           'cinza'),
    'he': ('טורקיז', 'זהב', 'ורוד עתיק', 'לילך', 'ירקן', 'נחושת', 'ארגמן', 'תכלת', 'אדום', 'צהוב', 'כתום',
           'ירוק', 'כחול', 'סגול', 'ורוד', 'חום', 'שחור', 'לבן', 'אפור'),
    'ru': ('бирюзовый', 'золотой', 'пыльно-розовый', 'сиреневый', 'нефритовый', 'медный', 'малиновый',
           'небесно-голубой', 'красный', 'жёлтый', 'оранжевый', 'зелёный', 'синий', 'фиолетовый', 'розовый',
           'коричневый', 'чёрный', 'белый', 'серый'),
    'fi': ('petrooli', 'kulta', 'vanha roosa', 'violetti', 'jade', 'kupari', 'karmiininpunainen',
           'taivaansininen', 'punainen', 'keltainen', 'oranssi', 'vihreä', 'sininen', 'purppura',
           'vaaleanpunainen', 'ruskea', 'musta', 'valkoinen', 'harmaa'),
    'sv': ('petrol', 'guld', 'gammelrosa', 'violett', 'jade', 'koppar', 'karmosinrött', 'himmelsblått', 'rött',
           'gult', 'orange', 'grönt', 'blått', 'lila', 'rosa', 'brunt', 'svart', 'vitt', 'grått'),
    'ja': ('ティール', 'ゴールド', 'ローズ', 'すみれ色', '翡翠色', '銅色', '深紅', '空色', '赤', '黄色', 'オレンジ',
           '緑', '青', '紫', 'ピンク', '茶色', '黒', '白', 'グレー'),
    'zh': ('蓝绿色', '金色', '玫瑰色', '紫罗兰色', '玉绿色', '铜色', '深红色', '天蓝色', '红色', '黄色', '橙色',
           '绿色', '蓝色', '紫色', '粉色', '棕色', '黑色', '白色', '灰色'),
}

# How the colors join: (one color, two or more: before, between, before the last, after).
JOIN = {
    'en': ('in {}', 'in ', ', ', ' and ', ''),
    'fr': ('en {}', 'en ', ', ', ' et ', ''),
    'de': ('in {}', 'in ', ', ', ' und ', ''),
    'it': ('in {}', 'in ', ', ', ' e ', ''),
    'es': ('en {}', 'en ', ', ', ' y ', ''),
    'pt': ('em {}', 'em ', ', ', ' e ', ''),
    'he': ('בצבע {}', 'בצבעי ', ', ', ' ו', ''),
    'ru': ('цвет: {}', 'цвета: ', ', ', ' и ', ''),
    'fi': ('väri: {}', 'värit: ', ', ', ' ja ', ''),
    'sv': ('i {}', 'i ', ', ', ' och ', ''),
    'ja': ('{}の', '', '、', 'と', 'の'),
    'zh': ('{}的', '', '、', '和', '的'),
}

PHRASES = {
    'en': (
        '{m}×{n} bracelet weave {c}', '{m}×{n} left-hand stitch {c}', 'a tight {m}×{n} right-hand weave {c}',
        "a {leads}-lead {bights}-bight Turk's head {c}", 'a round mat, {leads} leads and {bights} bights, {c}',
        "a {leads}×{bights} Turk's head ring {c}",
        'a {k}-strand braid {c}',
        'a box stitch {c}', 'a brick stitch {c}', 'a Carrick mat {c}', 'a ribbon heart {c}',
        'two linked rings {c}', 'Borromean rings {c}', 'a chain of five rings {c}', "Solomon's knot {c}",
        'a double coin knot {c}', 'a mystic knot {c}', 'a good luck knot {c}',
        'a square knot {c}, step by step', 'a sheet bend {c}, a tab per step',
        'a figure-eight knot {c}, step by step', 'a bowline {c}, one tab per step',
        'a cobra knot sennit {c}', 'a half knot spiral {c}', 'a Josephine knot {c}',
        "a fisherman's knot joining two yarns {c}", 'a snake knot {c}', 'a chrysanthemum knot {c}',
        'an alpine butterfly loop {c}', 'a trefoil knot {c}',
    ),
    'fr': (
        'tissage de bracelet {m}×{n} {c}', 'point {m}×{n} main gauche {c}',
        'tissage serré {m}×{n} main droite {c}',
        'tête de Turc à {leads} brins et {bights} ganses {c}', 'tapis rond, {leads} brins et {bights} ganses, {c}',
        'anneau tête de Turc {leads}×{bights} {c}',
        'tresse à {k} brins {c}',
        'point carré {c}', 'point brique {c}', 'tapis de Carrick {c}', 'cœur en ruban {c}',
        'deux anneaux entrelacés {c}', 'anneaux borroméens {c}', 'chaîne de cinq anneaux {c}',
        'nœud de Salomon {c}', 'nœud de la double pièce {c}', 'nœud mystique {c}', 'nœud porte-bonheur {c}',
        'nœud plat {c}, étape par étape', "nœud d'écoute {c}, un onglet par étape",
        'nœud en huit {c}, étape par étape', 'nœud de chaise {c}, un onglet par étape',
        'tresse de nœuds cobra {c}', 'spirale de demi-nœuds {c}', 'nœud de Joséphine {c}',
        'nœud de pêcheur pour joindre deux fils {c}', 'nœud serpent {c}', 'nœud chrysanthème {c}',
        'nœud papillon alpin {c}', 'nœud de trèfle {c}',
    ),
    'de': (
        '{m}×{n}-Armbandgeflecht {c}', '{m}×{n}-Stich, linkshändig, {c}', 'dichtes {m}×{n}-Geflecht, rechtshändig, {c}',
        'Türkenbund mit {leads} Parten und {bights} Buchten {c}',
        'runde Matte, {leads} Parten und {bights} Buchten, {c}', 'Türkenbund-Ring {leads}×{bights} {c}',
        '{k}-strängiger Zopf {c}',
        'Kastenstich {c}', 'Ziegelstich {c}', 'Carrick-Matte {c}', 'Herz aus Band {c}',
        'zwei verschlungene Ringe {c}', 'Borromäische Ringe {c}', 'Kette aus fünf Ringen {c}',
        'Salomonsknoten {c}', 'Doppelmünzknoten {c}', 'mystischer Knoten {c}', 'Glücksknoten {c}',
        'Kreuzknoten {c}, Schritt für Schritt', 'Schotstek {c}, ein Tab pro Schritt',
        'Achtknoten {c}, Schritt für Schritt', 'Palstek {c}, ein Tab pro Schritt',
        'Kette aus Kobraknoten {c}', 'Spirale aus Halbknoten {c}', 'Josephinenknoten {c}',
        'Fischerknoten, der zwei Garne verbindet, {c}', 'Schlangenknoten {c}', 'Chrysanthemenknoten {c}',
        'Alpiner Schmetterlingsknoten {c}', 'Kleeblattknoten {c}',
    ),
    'it': (
        'intreccio per bracciale {m}×{n} {c}', 'punto {m}×{n} mancino {c}', 'intreccio stretto {m}×{n} destrorso {c}',
        'testa di turco da {leads} passate e {bights} anse {c}',
        'tappetino rotondo, {leads} passate e {bights} anse, {c}', 'anello a testa di turco {leads}×{bights} {c}',
        'treccia a {k} capi {c}',
        'punto quadrato {c}', 'punto mattone {c}', 'tappetino di Carrick {c}', 'cuore di nastro {c}',
        'due anelli intrecciati {c}', 'anelli borromei {c}', 'catena di cinque anelli {c}',
        'nodo di Salomone {c}', 'nodo doppia moneta {c}', 'nodo mistico {c}', 'nodo portafortuna {c}',
        'nodo piano {c}, passo dopo passo', 'nodo di scotta {c}, una scheda per passo',
        'nodo Savoia {c}, passo dopo passo', "gassa d'amante {c}, una scheda per passo",
        'catena di nodi cobra {c}', 'spirale di mezzi nodi {c}', 'nodo Giuseppina {c}',
        'nodo del pescatore per unire due filati {c}', 'nodo serpente {c}', 'nodo crisantemo {c}',
        'nodo farfalla alpino {c}', 'nodo trifoglio {c}',
    ),
    'es': (
        'tejido de pulsera {m}×{n} {c}', 'puntada {m}×{n} a la izquierda {c}',
        'tejido apretado {m}×{n} a la derecha {c}',
        'cabeza de turco de {leads} pasadas y {bights} senos {c}',
        'alfombrilla redonda, {leads} pasadas y {bights} senos, {c}', 'anillo cabeza de turco {leads}×{bights} {c}',
        'trenza de {k} cabos {c}',
        'puntada cuadrada {c}', 'puntada ladrillo {c}', 'alfombrilla de Carrick {c}', 'corazón de cinta {c}',
        'dos anillos entrelazados {c}', 'anillos de Borromeo {c}', 'cadena de cinco anillos {c}',
        'nudo de Salomón {c}', 'nudo de doble moneda {c}', 'nudo místico {c}', 'nudo de la buena suerte {c}',
        'nudo llano {c}, paso a paso', 'vuelta de escota {c}, una pestaña por paso',
        'nudo en ocho {c}, paso a paso', 'as de guía {c}, una pestaña por paso',
        'cadena de nudos cobra {c}', 'espiral de medios nudos {c}', 'nudo Josefina {c}',
        'nudo de pescador para unir dos hilos {c}', 'nudo serpiente {c}', 'nudo crisantemo {c}',
        'lazo mariposa alpino {c}', 'nudo trébol {c}',
    ),
    'pt': (
        'trama de pulseira {m}×{n} {c}', 'ponto {m}×{n} para a esquerda {c}',
        'trama apertada {m}×{n} para a direita {c}',
        'cabeça de turco com {leads} voltas e {bights} seios {c}',
        'tapete redondo, {leads} voltas e {bights} seios, {c}', 'anel cabeça de turco {leads}×{bights} {c}',
        'trança de {k} cordões {c}',
        'ponto quadrado {c}', 'ponto tijolo {c}', 'tapete de Carrick {c}', 'coração de fita {c}',
        'dois anéis entrelaçados {c}', 'anéis borromeanos {c}', 'corrente de cinco anéis {c}',
        'nó de Salomão {c}', 'nó de moeda dupla {c}', 'nó místico {c}', 'nó da boa sorte {c}',
        'nó direito {c}, passo a passo', 'nó de escota {c}, uma aba por passo',
        'nó oito {c}, passo a passo', 'lais de guia {c}, uma aba por passo',
        'corrente de nós cobra {c}', 'espiral de meios nós {c}', 'nó Josefina {c}',
        'nó de pescador para unir dois fios {c}', 'nó serpente {c}', 'nó crisântemo {c}',
        'volta borboleta alpina {c}', 'nó trevo {c}',
    ),
    'he': (
        'אריגת צמיד {m}×{n} {c}', 'תפר {m}×{n} שמאלי {c}', 'אריגה צפופה {m}×{n} ימנית {c}',
        'ראש טורקי עם {leads} סיבובים ו־{bights} לולאות {c}', 'מחצלת עגולה, {leads} סיבובים ו־{bights} לולאות, {c}',
        'טבעת ראש טורקי {leads}×{bights} {c}',
        'צמה של {k} חוטים {c}',
        'תפר קופסה {c}', 'תפר לבנים {c}', 'מחצלת קאריק {c}', 'לב מסרט {c}',
        'שתי טבעות שלובות {c}', 'טבעות בורומאו {c}', 'שרשרת של חמש טבעות {c}',
        'קשר שלמה {c}', 'קשר מטבע כפול {c}', 'קשר מיסטי {c}', 'קשר מזל טוב {c}',
        'קשר שטוח {c}, צעד אחר צעד', 'קשר יריעה {c}, לשונית לכל שלב',
        'קשר שמונה {c}, צעד אחר צעד', 'קשר בוליין {c}, לשונית לכל שלב',
        'שרשרת קשרי קוברה {c}', 'ספירלת חצאי קשר {c}', "קשר ז'וזפין {c}",
        'קשר דייגים שמחבר שני חוטים {c}', 'קשר נחש {c}', 'קשר חרצית {c}',
        'לולאת פרפר אלפינית {c}', 'קשר תלתן {c}',
    ),
    'ru': (
        'плетение браслета {m}×{n}, {c}', 'плетение {m}×{n}, левое, {c}', 'плотное плетение {m}×{n}, правое, {c}',
        'турецкий узел, ходов: {leads}, петель: {bights}, {c}', 'круглый коврик, ходов: {leads}, петель: {bights}, {c}',
        'кольцо «турецкий узел» {leads}×{bights}, {c}',
        '{k}-прядная косичка, {c}',
        'квадратное плетение, {c}', 'кирпичное плетение, {c}', 'коврик Каррика, {c}', 'сердце из ленты, {c}',
        'два сцепленных кольца, {c}', 'кольца Борромео, {c}', 'цепочка из пяти колец, {c}',
        'узел Соломона, {c}', 'узел «двойная монета», {c}', 'мистический узел, {c}', 'узел удачи, {c}',
        'прямой узел, {c}, шаг за шагом', 'шкотовый узел, {c}, по вкладке на шаг',
        'узел-восьмёрка, {c}, шаг за шагом', 'беседочный узел, {c}, по вкладке на шаг',
        'цепочка узлов «кобра», {c}', 'спираль из полуузлов, {c}', 'узел Жозефины, {c}',
        'рыбацкий узел для соединения двух нитей, {c}', 'узел «змейка», {c}', 'узел «хризантема», {c}',
        'альпийская бабочка, {c}', 'узел-трилистник, {c}',
    ),
    'fi': (
        '{m}×{n}-rannekorupunos, {c}', '{m}×{n}-pisto, vasenkätinen, {c}', 'tiivis {m}×{n}-punos, oikeakätinen, {c}',
        'turkinpääsolmu, {leads} kierrosta ja {bights} silmukkaa, {c}',
        'pyöreä matto, {leads} kierrosta ja {bights} silmukkaa, {c}', 'turkinpääsormus {leads}×{bights}, {c}',
        '{k} säikeen palmikko, {c}',
        'laatikkopisto, {c}', 'tiilipisto, {c}', 'Carrick-matto, {c}', 'nauhasydän, {c}',
        'kaksi toisiinsa kietoutunutta rengasta, {c}', 'Borromeon renkaat, {c}', 'viiden renkaan ketju, {c}',
        'Salomonin solmu, {c}', 'kaksoiskolikkosolmu, {c}', 'mystinen solmu, {c}', 'onnensolmu, {c}',
        'merimiessolmu, {c}, vaihe vaiheelta', 'jalussolmu, {c}, välilehti per vaihe',
        'kahdeksikkosolmu, {c}, vaihe vaiheelta', 'paalusolmu, {c}, välilehti per vaihe',
        'kobrasolmuketju, {c}', 'puolisolmuspiraali, {c}', 'Josefiinan solmu, {c}',
        'kalastajansolmu kahden langan yhdistämiseen, {c}', 'käärmesolmu, {c}', 'krysanteemisolmu, {c}',
        'alppiperhossilmukka, {c}', 'apilasolmu, {c}',
    ),
    'sv': (
        '{m}×{n} armbandsvävning {c}', '{m}×{n}-stygn, vänsterhänt, {c}', 'tät {m}×{n}-vävning, högerhänt, {c}',
        'turkknop med {leads} varv och {bights} bukter {c}', 'rund matta, {leads} varv och {bights} bukter, {c}',
        'turkknopsring {leads}×{bights} {c}',
        'fläta med {k} parter {c}',
        'lådstygn {c}', 'tegelstygn {c}', 'Carrickmatta {c}', 'hjärta av band {c}',
        'två länkade ringar {c}', 'borromeiska ringar {c}', 'kedja av fem ringar {c}',
        'Salomos knut {c}', 'dubbelmyntsknut {c}', 'mystisk knut {c}', 'lyckoknut {c}',
        'råbandsknop {c}, steg för steg', 'skotstek {c}, en flik per steg',
        'åttaknop {c}, steg för steg', 'pålstek {c}, en flik per steg',
        'kedja av kobraknutar {c}', 'spiral av halvknutar {c}', 'Josefinknop {c}',
        'fiskarknop som skarvar två garner {c}', 'ormknut {c}', 'krysantemumknut {c}',
        'alpin fjärilsknop {c}', 'klöverbladsknut {c}',
    ),
    'ja': (
        '{c}{m}×{n} ブレスレット編み', '{c}{m}×{n} 左手ステッチ', '{c}{m}×{n} 右手の詰め編み',
        '{c}{leads}リード {bights}バイトのタークスヘッド', '{c}丸いマット（{leads}リード、{bights}バイト）',
        '{c}{leads}×{bights} タークスヘッドリング',
        '{c}{k}本編みのブレード',
        '{c}ボックスステッチ', '{c}ブリックステッチ', '{c}キャリックマット', '{c}リボンのハート',
        '{c}つながった2つの輪', '{c}ボロミアンリング', '{c}5つの輪のチェーン',
        '{c}ソロモンノット', '{c}あわじ結び', '{c}ミスティックノット', '{c}グッドラックノット',
        '{c}本結び、ステップごとに', '{c}一重つなぎ、ステップごとにタブ',
        '{c}8の字結び、ステップごとに', '{c}もやい結び、ステップごとにタブ',
        '{c}コブラ編み', '{c}ねじり編み', '{c}ジョセフィンノット',
        '{c}2本の糸をつなぐフィッシャーマンズノット', '{c}スネークノット', '{c}菊結び',
        '{c}アルパインバタフライループ', '{c}三つ葉結び',
    ),
    'zh': (
        '{c}{m}×{n} 手链编织', '{c}{m}×{n} 左手针法', '{c}{m}×{n} 紧密右手编织',
        '{c}{leads} 圈 {bights} 耳的土耳其结', '{c}圆垫（{leads} 圈、{bights} 耳）',
        '{c}{leads}×{bights} 土耳其结戒指',
        '{c}{k} 股辫',
        '{c}四方编', '{c}砖块编', '{c}卡里克垫', '{c}丝带爱心',
        '{c}两个相扣的环', '{c}博罗梅安环', '{c}五环链',
        '{c}所罗门结', '{c}双钱结', '{c}盘长结', '{c}吉祥结',
        '{c}平结，分步演示', '{c}接绳结，每步一个标签页',
        '{c}八字结，分步演示', '{c}称人结，每步一个标签页',
        '{c}眼镜蛇结编绳', '{c}半结螺旋', '{c}约瑟芬结',
        '{c}连接两根毛线的渔人结', '{c}蛇结', '{c}菊花结',
        '{c}高山蝴蝶结', '{c}三叶结',
    ),
}

SIZES = {'mxn': [dict(m=m, n=n) for m, n in MXN],
         'turks': [dict(leads=l, bights=b) for l, b in TURKS],
         'strands': [dict(k=k) for k in STRANDS],
         None: [{}]}


def colors_text(language, names):
    one, before, between, last, after = JOIN[language]
    if len(names) == 1:
        return one.format(names[0])
    return before + between.join(names[:-1]) + last + names[-1] + after


def make_examples(language, count=COUNT):
    """count different requests in the language, every design in turn, the same list every time."""
    phrases, colors = PHRASES[language], COLORS[language]
    rng = random.Random(1735)
    seen, examples = set(), []
    tries = 0
    while len(examples) < count and tries < 50 * count:
        for (sizes, how_many), phrase in zip(DESIGNS, phrases):
            tries += 1
            size = rng.choice(SIZES[sizes])
            picked = rng.sample(range(len(colors)), how_many)
            text = phrase.format(c=colors_text(language, [colors[i] for i in picked]), **size)
            if text not in seen:
                seen.add(text)
                examples.append(text)
                if len(examples) == count:
                    break
    return examples


_cache = {}


def examples(language):
    """The language's requests (English for a language that has none)."""
    language = language if language in PHRASES else 'en'
    if language not in _cache:
        _cache[language] = make_examples(language)
    return _cache[language]


def random_example(language, other_than=None):
    """One of the language's requests at random, not other_than (the one shown now)."""
    pool = examples(language)
    while True:
        pick = random.choice(pool)
        if pick != other_than or len(pool) < 2:
            return pick
