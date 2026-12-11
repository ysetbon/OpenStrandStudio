#define MyAppName "OpenStrand Studio"
#define MyAppVersion "2.1"
#define MyAppPublisher "Yonatan Setbon"
#define MyAppExeName "OpenStrandStudio.exe"
#define MyAppDate "11_Dec_2026"
; Paths are relative to this .iss file (src\inno setup\), so the installer
; compiles from any clone location.
#define SourcePath ".."
#define ExePath "..\dist"

[Setup]
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppContact=ysetbon@gmail.com
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
OutputDir=..\dist
OutputBaseFilename=OpenStrandStudioSetup_{#MyAppDate}_2_1
Compression=lzma2/ultra64
InternalCompressLevel=max
CompressionThreads=auto
LZMAUseSeparateProcess=yes
LZMANumBlockThreads=4
LZMABlockSize=65536
SolidCompression=yes
DiskSpanning=no
MinVersion=6.1sp1
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
UninstallDisplayIcon={app}\box_stitch.ico
SetupIconFile={#SourcePath}\box_stitch.ico

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"
Name: "german"; MessagesFile: "compiler:Languages\German.isl"
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "portuguese"; MessagesFile: "compiler:Languages\Portuguese.isl"
Name: "hebrew"; MessagesFile: "compiler:Languages\Hebrew.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "finnish"; MessagesFile: "compiler:Languages\Finnish.isl"
Name: "swedish"; MessagesFile: "compiler:Languages\Swedish.isl"
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"
Name: "chinese"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Files]
; OpenStrandStudio.exe is one file with everything inside (flags, icons, pictures,
; tutorial videos, samples, sounds, numpy): the app reads them from the exe itself
; (sys._MEIPASS), never from the install folder. So only the exe and the icon the
; shortcuts and .oss files use are installed; copying the folders again would only
; make the installer about 50 MB bigger.
Source: "{#ExePath}\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SourcePath}\box_stitch.ico"; DestDir: "{app}"; Flags: ignoreversion
; The OpenStrand agent's data (craft library, samples, guides): beside the exe, not inside it,
; so the app does not unpack it at every start. The spec writes it to dist\agent_data.
Source: "{#ExePath}\agent_data\*"; DestDir: "{app}\agent_data"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; The agent's data from an earlier install, so the folder holds this version's files only.
Type: filesandordirs; Name: "{app}\agent_data"
; Folders an older version (2.0 and before) installed next to the exe; 2.1 no longer uses them.
Type: filesandordirs; Name: "{app}\flags"
Type: filesandordirs; Name: "{app}\layer_panel_icons"
Type: filesandordirs; Name: "{app}\guide_images"
Type: filesandordirs; Name: "{app}\mp4"
Type: filesandordirs; Name: "{app}\samples"
Type: filesandordirs; Name: "{app}\images"
Type: files; Name: "{app}\settings_icon.png"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\box_stitch.ico"; MinVersion: 0,1
Name: "{userdesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\box_stitch.ico"; Tasks: desktopicon
Name: "{userprograms}\{#MyAppName}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\box_stitch.ico"
Name: "{userprograms}\{#MyAppName}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Registry]
Root: HKCU; Subkey: "Software\Classes\.oss"; ValueType: string; ValueData: "OpenStrandStudioFile"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\OpenStrandStudioFile"; ValueType: string; ValueData: "OpenStrand Studio Project"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\OpenStrandStudioFile\DefaultIcon"; ValueType: string; ValueData: "{app}\box_stitch.ico"
Root: HKCU; Subkey: "Software\Classes\OpenStrandStudioFile\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""

[UninstallDelete]
Type: filesandordirs; Name: "{userappdata}\OpenStrandStudio"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchAfterInstall}"; Flags: nowait postinstall skipifsilent

[CustomMessages]
english.WelcomeLabel2=This will install [name/ver] on your computer.%n%nWhat's New in Version 2.1:%n%n• Levels: Put strands on levels with New Level. A mask never cuts a strand on a higher level. The new Levels & Masks page in Settings shows when you need one.%n• Stretch Group: Pull a group's strands tight like a real knot. Every crossing keeps its over and under.%n• Strand Style: Shade strands with a lit and a shaded edge: Bevel, Tube, Soft or your own. Set it for a whole set or one layer from the right-click menu, or for the project in Settings, under Strands & Style.%n• Bigger Samples Page: 139 designs with pictures, found by any of their names. Many knots come with their tying steps.%n• Tabs: Tabs now fit the bar, scroll when there are many and can be dragged into a new order. Several tabs can be saved together in one file.%n• OpenStrand Agent: Describe a design and the agent draws it for you, or draws a knot step by step. Choose a model and add your key in Settings, under Models.%n• Interface Sounds: Buttons, menus, tabs and modes now play short sounds. Change them or turn them off in General Settings.%n• Rotate Mode: Triangles mark the ends you can rotate, and a dial shows how far you have turned.%n• Projects Keep Their Look: A project now saves its drawing settings, so it opens the way you saved it.%n%nThe program is brought to you by Yonatan Setbon. You can contact me at ysetbon@gmail.com.%n%nIt is recommended that you close all other applications before continuing.
english.LaunchAfterInstall=Launch {#MyAppName} after installation

french.WelcomeLabel2=Ceci va installer [name/ver] sur votre ordinateur.%n%nNouveautés de la version 2.1:%n%n• Niveaux: Placez les brins sur des niveaux avec Nouv. Niveau. Un masque ne coupe jamais un brin d'un niveau plus haut. La nouvelle page Niveaux et masques des Paramètres montre quand en ajouter un.%n• Étirer le groupe: Serrez les brins d'un groupe comme un vrai nœud. Chaque croisement garde son dessus et son dessous.%n• Style du brin: Ombrez les brins d'un bord éclairé et d'un bord ombré : Biseau, Tube, Doux ou le vôtre. Réglez-le pour un ensemble ou un calque par le clic droit, ou pour le projet dans les Paramètres, sous Brins et style.%n• Page Exemples agrandie: 139 motifs avec image, trouvés par n'importe lequel de leurs noms. Beaucoup de nœuds viennent avec leurs étapes.%n• Onglets: Les onglets tiennent dans la barre, défilent quand ils sont nombreux et se réordonnent par glisser. Plusieurs onglets peuvent être enregistrés ensemble dans un seul fichier.%n• Agent OpenStrand: Décrivez un motif et l'agent le dessine pour vous, ou dessine un nœud étape par étape. Choisissez un modèle et ajoutez votre clé dans les Paramètres, sous Modèles.%n• Sons de l'interface: Boutons, menus, onglets et modes jouent maintenant de courts sons. Réglez-les ou coupez-les dans les Paramètres généraux.%n• Mode Pivoter: Des triangles marquent les extrémités que vous pouvez faire pivoter, et un cadran montre de combien vous avez tourné.%n• Des projets fidèles: Un projet enregistre maintenant ses réglages de dessin et s'ouvre tel que vous l'avez enregistré.%n%nLe programme vous est proposé par Yonatan Setbon. Vous pouvez me contacter à ysetbon@gmail.com.%n%nIl est recommandé de fermer toutes les autres applications avant de continuer.
french.LaunchAfterInstall=Lancer {#MyAppName} après l'installation

german.WelcomeLabel2=Dies installiert [name/ver] auf Ihrem Computer.%n%nNeu in Version 2.1:%n%n• Stufen: Mit Neue Stufe legen Sie Stränge auf Stufen. Eine Maske schneidet nie einen Strang auf einer höheren Stufe. Die neue Seite Stufen & Masken in den Einstellungen zeigt, wann Sie eine brauchen.%n• Gruppe straffen: Ziehen Sie die Stränge einer Gruppe fest wie einen echten Knoten. Jede Kreuzung behält ihr Oben und Unten.%n• Strangstil: Schattieren Sie Stränge mit heller und dunkler Kante: Fase, Röhre, Weich oder eigene Werte. Für einen Satz oder eine Ebene im Rechtsklickmenü, für das ganze Projekt in den Einstellungen unter Stränge & Stil.%n• Größere Beispielseite: 139 Entwürfe mit Bild, auffindbar unter jedem ihrer Namen. Viele Knoten kommen mit ihren Knüpfschritten.%n• Tabs: Tabs passen jetzt in die Leiste, scrollen, wenn es viele sind, und lassen sich durch Ziehen neu ordnen. Mehrere Tabs lassen sich zusammen in einer Datei speichern.%n• OpenStrand-Agent: Beschreiben Sie einen Entwurf, und der Agent zeichnet ihn für Sie oder zeichnet einen Knoten Schritt für Schritt. Wählen Sie ein Modell und tragen Sie Ihren Schlüssel in den Einstellungen unter Modelle ein.%n• Oberflächenklänge: Schaltflächen, Menüs, Tabs und Modi spielen jetzt kurze Klänge. In den Einstellungen können Sie sie ändern oder ausschalten.%n• Modus Drehen: Dreiecke markieren die Enden, die Sie drehen können, und eine Skala zeigt, wie weit Sie gedreht haben.%n• Projekte behalten ihr Aussehen: Ein Projekt speichert jetzt seine Zeicheneinstellungen und öffnet sich so, wie Sie es gespeichert haben.%n%nDas Programm wird bereitgestellt von Yonatan Setbon. Kontakt: ysetbon@gmail.com.%n%nEs wird empfohlen, alle anderen Anwendungen zu schließen, bevor Sie fortfahren.
german.LaunchAfterInstall={#MyAppName} nach der Installation starten

italian.WelcomeLabel2=Questo installerà [name/ver] sul tuo computer.%n%nNovità della versione 2.1:%n%n• Piani: Con Nuovo Piano metti i trefoli su piani diversi. Una maschera non taglia mai un trefolo di un piano più alto. La nuova pagina Piani e maschere nelle Impostazioni mostra quando ne serve uno.%n• Tendi gruppo: Stringi i trefoli di un gruppo come un vero nodo. Ogni incrocio mantiene il suo sopra e sotto.%n• Stile del filo: Ombreggia i fili con un bordo chiaro e uno scuro: Smusso, Tubo, Morbido o il tuo. Sceglilo per un set o un livello dal clic destro, o per il progetto nelle Impostazioni, alla voce Fili e stile.%n• Pagina Esempi più grande: 139 disegni con immagine, che trovi con qualsiasi loro nome. Molti nodi hanno i passaggi per farli.%n• Schede: Le schede ora stanno nella barra, scorrono quando sono tante e si riordinano trascinandole. Più schede si possono salvare insieme in un solo file.%n• Agente OpenStrand: Descrivi un disegno e l'agente lo disegna per te, o disegna un nodo passo per passo. Scegli un modello e aggiungi la tua chiave nelle Impostazioni, alla voce Modelli.%n• Suoni dell'interfaccia: Pulsanti, menu, schede e modalità ora riproducono brevi suoni. Regolali o disattivali in Impostazioni Generali.%n• Modalità Ruota: Dei triangoli segnano le estremità che puoi ruotare, e un quadrante mostra di quanto hai girato.%n• Progetti fedeli: Un progetto ora salva le sue impostazioni di disegno e si apre come l'hai salvato.%n%nIl programma è offerto da Yonatan Setbon. Puoi contattarmi a ysetbon@gmail.com.%n%nSi raccomanda di chiudere tutte le altre applicazioni prima di continuare.
italian.LaunchAfterInstall=Avvia {#MyAppName} dopo l'installazione

spanish.WelcomeLabel2=Esto instalará [name/ver] en su computadora.%n%nNovedades de la versión 2.1:%n%n• Niveles: Con Nuevo Nivel colocas los cordones en niveles. Una máscara nunca corta un cordón de un nivel más alto. La nueva página Niveles y máscaras de la Configuración muestra cuándo necesitas uno.%n• Estirar grupo: Aprieta los cordones de un grupo como un nudo real. Cada cruce conserva lo que va arriba y lo que va abajo.%n• Estilo del cordón: Sombrea los cordones con un borde claro y uno oscuro: Bisel, Tubo, Suave o el tuyo. Elígelo para un conjunto o una capa con el clic derecho, o para el proyecto en la Configuración, en Cordones y estilo.%n• Página de Ejemplos más grande: 139 diseños con imagen, que encuentras por cualquiera de sus nombres. Muchos nudos traen sus pasos para atarlos.%n• Pestañas: Las pestañas ahora caben en la barra, se desplazan cuando hay muchas y se reordenan arrastrándolas. Puedes guardar varias pestañas juntas en un solo archivo.%n• Agente OpenStrand: Describe un diseño y el agente lo dibuja por ti, o dibuja un nudo paso a paso. Elige un modelo y añade tu clave en la Configuración, en Modelos.%n• Sonidos de la interfaz: Botones, menús, pestañas y modos reproducen ahora sonidos cortos. Ajústalos o apágalos en Configuración General.%n• Modo Rotar: Unos triángulos marcan los extremos que puedes girar, y un dial muestra cuánto has girado.%n• Proyectos fieles: Un proyecto guarda ahora sus ajustes de dibujo y se abre tal como lo guardaste.%n%nEl programa es presentado por Yonatan Setbon. Puede contactarme en ysetbon@gmail.com.%n%nSe recomienda que cierre todas las demás aplicaciones antes de continuar.
spanish.LaunchAfterInstall=Iniciar {#MyAppName} después de la instalación

portuguese.WelcomeLabel2=Isto instalará [name/ver] no seu computador.%n%nNovidades da versão 2.1:%n%n• Níveis: Com Novo Nível, as mechas ficam em níveis. Uma máscara nunca corta uma mecha de um nível mais alto. A nova página Níveis e máscaras nas Configurações mostra quando usar um.%n• Esticar grupo: Aperte as mechas de um grupo como um nó de verdade. Cada cruzamento mantém o que fica por cima e por baixo.%n• Estilo do fio: Sombreie os fios com uma borda clara e outra escura: Bisel, Tubo, Suave ou o seu. Escolha-o para um conjunto ou uma camada no clique direito, ou para o projeto nas Configurações, em Fios e estilo.%n• Página de Exemplos maior: 139 desenhos com imagem, encontrados por qualquer um dos seus nomes. Muitos nós vêm com os passos para atá-los.%n• Abas: As abas agora cabem na barra, rolam quando são muitas e podem ser arrastadas para mudar a ordem. Várias abas podem ser salvas juntas num só arquivo.%n• Agente OpenStrand: Descreva um desenho e o agente o desenha para você, ou desenha um nó passo a passo. Escolha um modelo e adicione a sua chave nas Configurações, em Modelos.%n• Sons da interface: Botões, menus, abas e modos tocam agora sons curtos. Ajuste-os ou desligue-os em Configurações Gerais.%n• Modo Girar: Triângulos marcam as pontas que pode girar, e um mostrador mostra quanto já girou.%n• Projetos fiéis: Um projeto agora salva as suas configurações de desenho e abre como foi salvo.%n%nO programa é oferecido por Yonatan Setbon. Você pode me contatar em ysetbon@gmail.com.%n%nRecomenda-se que você feche todos os outros aplicativos antes de continuar.
portuguese.LaunchAfterInstall=Iniciar {#MyAppName} após a instalação

hebrew.WelcomeLabel2=פעולה זו תתקין את [name/ver] על המחשב שלך.%n%nמה חדש בגרסה 2.1:%n%n• רמות: עם ״רמה חדשה״ מניחים חוטים ברמות. מסכה אף פעם לא חותכת חוט שנמצא ברמה גבוהה יותר. הדף החדש ״רמות ומסכות״ בהגדרות מראה מתי צריך רמה.%n• מתיחת קבוצה: מותחים את החוטים של קבוצה כמו קשר אמיתי. כל הצטלבות שומרת על מה שמעל ומה שמתחת.%n• סגנון חוט: מצללים חוטים עם קצה מואר וקצה מוצל: שיפוע, צינור, רך או שילוב משלכם. בוחרים אותו לסט שלם או לשכבה אחת מתפריט הקליק הימני, או לכל הפרויקט בהגדרות, תחת ״חוטים וסגנון״.%n• דף דוגמאות גדול יותר: 139 עיצובים עם תמונה, שאפשר למצוא בכל אחד מהשמות שלהם. לקשרים רבים יש גם שלבי קשירה.%n• לשוניות: הלשוניות נכנסות עכשיו בסרגל, נגללות כשיש הרבה, ואפשר לגרור אותן כדי לשנות את הסדר. אפשר לשמור כמה לשוניות יחד בקובץ אחד.%n• הסוכן של OpenStrand: מתארים עיצוב והסוכן מצייר אותו בשבילכם, או מצייר קשר שלב אחר שלב. בוחרים מודל ומוסיפים מפתח בהגדרות, תחת ״מודלים״.%n• צלילי ממשק: כפתורים, תפריטים, לשוניות ומצבים משמיעים עכשיו צלילים קצרים. אפשר לשנות או לכבות אותם בהגדרות הכלליות.%n• מצב סיבוב: משולשים מסמנים את הקצוות שאפשר לסובב, וחוגה מראה כמה סובבתם.%n• פרויקטים שומרים על המראה: פרויקט שומר עכשיו את הגדרות הציור שלו ונפתח בדיוק כפי ששמרתם אותו.%n%nהתוכנית מובאת אליכם על ידי יהונתן סטבון. ניתן ליצור איתי קשר בכתובת ysetbon@gmail.com.%n%nמומלץ לסגור את כל היישומים האחרים לפני שתמשיך.
hebrew.LaunchAfterInstall=הפעל את {#MyAppName} לאחר ההתקנה

russian.WelcomeLabel2=Эта программа установит [name/ver] на ваш компьютер.%n%nЧто нового в версии 2.1:%n%n• Уровни: Кнопкой «Новый уровень» пряди раскладываются по уровням. Маска никогда не режет прядь на более высоком уровне. Новая страница «Уровни и маски» в настройках показывает, когда нужен уровень.%n• Затянуть группу: Затяните пряди группы, как настоящий узел. Каждое пересечение сохраняет, что сверху и что снизу.%n• Стиль пряди: Придайте прядям освещённый и затенённый край: Фаска, Трубка, Мягкий или ваше собственное сочетание. Выберите его для целого набора или одного слоя в контекстном меню, или для всего проекта в настройках, в разделе «Пряди и стиль».%n• Больше примеров: 139 узоров с картинками, которые находятся по любому их названию. У многих узлов есть шаги завязывания.%n• Вкладки: Вкладки теперь помещаются на панели, прокручиваются, когда их много, и переставляются перетаскиванием. Несколько вкладок можно сохранить вместе в одном файле.%n• Агент OpenStrand: Опишите узор, и агент нарисует его за вас или нарисует узел шаг за шагом. Выберите модель и добавьте ключ в настройках, в разделе «Модели».%n• Звуки интерфейса: Кнопки, меню, вкладки и режимы теперь издают короткие звуки. Настроить или выключить их можно в общих настройках.%n• Режим «Вращать»: Треугольники отмечают концы, которые можно повернуть, а шкала показывает, на сколько вы повернули.%n• Проекты сохраняют вид: Проект теперь сохраняет свои настройки рисования и открывается таким, каким вы его сохранили.%n%nПрограмму создал Йонатан Сетбон. Связаться со мной можно по адресу ysetbon@gmail.com.%n%nРекомендуется закрыть все остальные приложения, прежде чем продолжить.
russian.LaunchAfterInstall=Запустить {#MyAppName} после установки

finnish.WelcomeLabel2=Tämä asentaa [name/ver] tietokoneellesi.%n%nMitä uutta versiossa 2.1:%n%n• Kerrokset: Uusi kerros -painikkeella säikeet sijoitetaan kerroksiin. Maski ei koskaan leikkaa ylemmän kerroksen säiettä. Asetusten uusi Kerrokset ja maskit -sivu näyttää, milloin kerros tarvitaan.%n• Kiristä ryhmä: Kiristä ryhmän säikeet kuin oikea solmu. Jokainen risteys säilyttää sen, mikä on päällä ja mikä alla.%n• Säikeen tyyli: Varjosta säikeet valaistulla ja varjostetulla reunalla: Viiste, Putki, Pehmeä tai oma. Valitse se joukolle tai tasolle hiiren oikean painikkeen valikosta, tai koko projektille asetuksissa, kohdassa Säikeet ja tyyli.%n• Laajempi esimerkkisivu: 139 kuviota kuvineen, ja ne löytyvät millä tahansa nimellään. Monessa solmussa on mukana sitomisen vaiheet.%n• Välilehdet: Välilehdet mahtuvat nyt palkkiin, vierivät kun niitä on paljon, ja niiden järjestystä voi muuttaa vetämällä. Useita välilehtiä voi tallentaa yhdessä samaan tiedostoon.%n• OpenStrand-agentti: Kuvaile kuvio, niin agentti piirtää sen puolestasi tai piirtää solmun vaihe vaiheelta. Valitse malli ja lisää avaimesi asetuksissa, kohdassa Mallit.%n• Käyttöliittymän äänet: Painikkeet, valikot, välilehdet ja tilat soittavat nyt lyhyitä ääniä. Säädä tai mykistä ne Yleisissä asetuksissa.%n• Kierrä-tila: Kolmiot merkitsevät päät, joita voit kiertää, ja asteikko näyttää, kuinka paljon olet kiertänyt.%n• Projektit säilyttävät ulkoasunsa: Projekti tallentaa nyt piirtoasetuksensa ja aukeaa sellaisena kuin sen tallensit.%n%nOhjelman on tehnyt Yonatan Setbon. Voit ottaa minuun yhteyttä osoitteessa ysetbon@gmail.com.%n%nOn suositeltavaa sulkea kaikki muut sovellukset ennen jatkamista.
finnish.LaunchAfterInstall=Käynnistä {#MyAppName} asennuksen jälkeen

swedish.WelcomeLabel2=Detta installerar [name/ver] på din dator.%n%nNyheter i version 2.1:%n%n• Nivåer: Med Ny nivå lägger du strängar på nivåer. En mask skär aldrig en sträng på en högre nivå. Den nya sidan Nivåer och masker i Inställningar visar när du behöver en.%n• Sträck gruppen: Dra åt en grupps strängar som en riktig knut. Varje korsning behåller vad som ligger över och under.%n• Strängstil: Skugga strängar med en belyst och en skuggad kant, som Fas, Rör, Mjuk eller din egen blandning. Välj den för en hel uppsättning eller ett enda lager i högerklicksmenyn, eller för hela projektet i Inställningar, under Strängar och stil.%n• Större exempelsida: 139 mönster med bild, som du hittar under vilket av deras namn som helst. Många knutar har med stegen för att knyta dem.%n• Flikar: Flikarna får nu plats i fältet, rullar när de är många och kan dras till en ny ordning. Flera flikar kan sparas tillsammans i en fil.%n• OpenStrand-agenten: Beskriv ett mönster så ritar agenten det åt dig, eller ritar en knut steg för steg. Välj en modell och lägg till din nyckel i Inställningar, under Modeller.%n• Gränssnittsljud: Knappar, menyer, flikar och lägen spelar nu korta ljud. Ändra eller stäng av dem i Allmänna inställningar.%n• Läget Rotera: Trianglar markerar ändarna du kan rotera, och en skala visar hur långt du har vridit.%n• Projekt behåller sitt utseende: Ett projekt sparar nu sina ritinställningar och öppnas som du sparade det.%n%nProgrammet kommer från Yonatan Setbon. Du kan kontakta mig på ysetbon@gmail.com.%n%nDet rekommenderas att du stänger alla andra program innan du fortsätter.
swedish.LaunchAfterInstall=Starta {#MyAppName} efter installationen

japanese.WelcomeLabel2=このプログラムは [name/ver] をお使いのコンピューターにインストールします。%n%nバージョン 2.1 の新機能:%n%n• レベル: 「新しいレベル」でストランドをレベルに分けられます。マスクが上のレベルのストランドを切ることはありません。設定の新しい「レベルとマスク」ページで、レベルが必要な場面を説明しています。%n• グループを引き締める: グループのストランドを本物の結び目のように引き締めます。どの交差も上下の順番を保ちます。%n• ストランドスタイル: ストランドに明るい縁と暗い縁の陰影を付けます。ベベル、チューブ、ソフト、または自分好みの組み合わせを選べます。右クリックメニューからセット全体または1つのレイヤーに、設定の「ストランドとスタイル」からプロジェクト全体に適用できます。%n• サンプルページの拡充: 画像付きの 139 のデザインを、どの呼び名でも検索できます。多くの結び目には結び方の手順も付いています。%n• タブ: タブがバーに収まり、多いときはスクロールでき、ドラッグで並べ替えられます。複数のタブを 1 つのファイルにまとめて保存できます。%n• OpenStrand エージェント: デザインを説明すると、エージェントが描いてくれます。結び目を手順ごとに描くこともできます。設定の「モデル」でモデルを選び、キーを追加してください。%n• インターフェース音: ボタン、メニュー、タブ、モードで短い音が鳴るようになりました。一般設定で変更やオフができます。%n• 回転モード: 回転できる端に三角形が表示され、ダイヤルで回した角度がわかります。%n• 見た目を保つプロジェクト: プロジェクトに描画設定が保存され、保存したときと同じ見た目で開きます。%n%nこのプログラムは Yonatan Setbon が提供しています。ysetbon@gmail.com までご連絡ください。%n%n続行する前に、他のすべてのアプリケーションを閉じることをお勧めします。
japanese.LaunchAfterInstall=インストール後に {#MyAppName} を起動する

chinese.WelcomeLabel2=本程序将在您的计算机上安装 [name/ver]。%n%n版本 2.1 的新功能:%n%n• 层级: 用“新建层级”把绳股放到不同层级上。遮罩永远不会切断更高层级上的绳股。设置中新增的“层级与遮罩”页面说明何时需要层级。%n• 拉紧组: 像拉紧真正的绳结一样拉紧一个组的绳股。每个交叉点都保持原来的上下关系。%n• 绳股样式: 为绳股加上亮边和暗边的阴影：斜面、圆管、柔和，或你自己的组合。可在右键菜单中为整个集合或单个图层设置，也可在设置的“绳股与样式”中为整个项目设置。%n• 更大的示例页面: 139 个带图片的设计，可以用任何名称搜索。许多绳结还附有打结步骤。%n• 标签页: 标签页现在会适应标签栏，过多时可以滚动，并可拖动调整顺序。多个标签页可以一起保存到一个文件中。%n• OpenStrand 智能体: 描述一个设计，智能体就会为你画出来，也可以一步一步画出一个绳结。在设置的“模型”中选择模型并添加你的密钥。%n• 界面音效: 按钮、菜单、标签页和模式现在都会播放简短的音效。可以在常规设置中调整或关闭。%n• 旋转模式: 三角形标出可以旋转的端点，表盘显示你转了多少。%n• 项目保持原样: 项目现在会保存自己的绘图设置，打开时与保存时一模一样。%n%n本程序由 Yonatan Setbon 提供。您可以通过 ysetbon@gmail.com 联系我。%n%n建议您在继续之前关闭所有其他应用程序。
chinese.LaunchAfterInstall=安装后启动 {#MyAppName}
