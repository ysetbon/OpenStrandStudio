#!/bin/bash

################################################################################
# OpenStrand Studio macOS PKG Installer Builder TEMPLATE
# Date: Created June 1, 2026
#
# LOGIC EXPLANATION:
# ==================
# This script creates a macOS .pkg installer with full multilingual support
# for 12 languages: English, French, German, Italian, Spanish, Portuguese, Hebrew, Russian, Finnish, Swedish, Japanese, Chinese
#
# MULTILINGUAL STRUCTURE:
# -----------------------
# macOS installer uses .lproj folders for localization. Each language needs:
# 1. A license.html file in its own *.lproj folder (e.g., fr.lproj/license.html)
# 2. A welcome.html file in its own *.lproj folder (e.g., fr.lproj/welcome.html)
#
# CRITICAL: Each language's welcome.html contains ALL 12 languages, BUT the
# order is different - the target language appears FIRST, followed by others.
# This ensures users see their preferred language at the top when they select it.
#
# LANGUAGE ORDER IN EACH FILE:
# -----------------------------
# Base (en.lproj):  English, German, French, Italian, Spanish, Portuguese, Hebrew, Russian, Finnish, Swedish, Japanese, Chinese
# fr.lproj:         French, English, German, Italian, Spanish, Portuguese, Hebrew, Russian, Finnish, Swedish, Japanese, Chinese
# de.lproj:         German, English, French, Italian, Spanish, Portuguese, Hebrew, Russian, Finnish, Swedish, Japanese, Chinese
# it.lproj:         Italian, English, German, French, Spanish, Portuguese, Hebrew, Russian, Finnish, Swedish, Japanese, Chinese
# es.lproj:         Spanish, English, French, German, Italian, Portuguese, Hebrew, Russian, Finnish, Swedish, Japanese, Chinese
# pt.lproj:         Portuguese, English, French, German, Italian, Spanish, Hebrew, Russian, Finnish, Swedish, Japanese, Chinese
# he.lproj:         Hebrew, English, French, German, Italian, Spanish, Portuguese, Russian, Finnish, Swedish, Japanese, Chinese
# ru.lproj:         Russian, English, German, French, Italian, Spanish, Portuguese, Hebrew, Finnish, Swedish, Japanese, Chinese
# fi.lproj:         Finnish, English, German, French, Italian, Spanish, Portuguese, Hebrew, Russian, Swedish, Japanese, Chinese
# sv.lproj:         Swedish, English, German, French, Italian, Spanish, Portuguese, Hebrew, Russian, Finnish, Japanese, Chinese
# ja.lproj:         Japanese, English, German, French, Italian, Spanish, Portuguese, Hebrew, Russian, Finnish, Swedish, Chinese
# zh-Hans.lproj:    Chinese, English, German, French, Italian, Spanish, Portuguese, Hebrew, Russian, Finnish, Swedish, Japanese
#
# TEMPLATE USAGE:
# ---------------
# This is a template file. To create a new version installer:
# 1. Copy this file to build_installer_1_XXX.sh (replace XXX with version number)
# 2. Search for "#todo" to find all places where version-specific content is needed
# 3. Replace "#todo What's New message" with the actual "What's New" header for each language
# 4. Replace each "#todo feature description" with actual feature descriptions
# 5. Update VERSION and APP_DATE variables at the top
#
# BUILD PROCESS:
# --------------
# 1. Creates temporary directories for scripts and resources
# 2. Generates postinstall script (creates desktop icon, offers to launch app)
# 3. Creates Distribution.xml (installer configuration)
# 4. Creates base license.html and welcome.html
# 5. Creates localized license files for each language (.lproj folders)
# 6. Creates localized welcome files for each language (with language-specific ordering)
# 7. Builds component package with pkgbuild
# 8. Builds final product package with productbuild
# 9. Cleans up temporary files
################################################################################

# Set variables
APP_NAME="OpenStrandStudio"
VERSION="2.1"
APP_DATE="19_October_2026"
PUBLISHER="Yonatan Setbon"
IDENTIFIER="com.yonatan.openstrandstudio"

# All paths are relative to this script's own directory (the src folder), so
# the build works from any clone location.
SRC_DIR="$(cd "$(dirname "$0")" && pwd)"

# Create directories
WORKING_DIR="$(mktemp -d)"
SCRIPTS_DIR="$WORKING_DIR/scripts"
RESOURCES_DIR="$WORKING_DIR/resources"
# Use underscores instead of dots in the output filename (2.1 -> 2_1) so the
# version dot is never mistaken for a file extension. VERSION itself stays dotted
# for the installer title and pkg metadata.
VERSION_FILE="${VERSION//./_}"
PKG_PATH="$SRC_DIR/installer_output/${APP_NAME}_${VERSION_FILE}.pkg"
mkdir -p "$SRC_DIR/installer_output"

mkdir -p "$SCRIPTS_DIR" "$RESOURCES_DIR"

# Create postinstall script
cat > "$SCRIPTS_DIR/postinstall" << 'EOF'
#!/bin/bash

# Get the user's home directory
USER_HOME=$HOME

# Create Desktop icon
cp -f "/Applications/OpenStrand Studio.app/Contents/Resources/box_stitch.icns" "$USER_HOME/Desktop/OpenStrandStudio.icns"

# Create Launch Agent for auto-start (optional)
LAUNCH_AGENT_DIR="$USER_HOME/Library/LaunchAgents"
mkdir -p "$LAUNCH_AGENT_DIR"

# Ensure all dependencies are properly accessible
# This can help with dependency issues like missing PyQt5
if [ -d "/Applications/OpenStrand Studio.app/Contents/Resources/lib/python3.9/site-packages" ]; then
    chmod -R 755 "/Applications/OpenStrand Studio.app/Contents/Resources/lib/python3.9/site-packages"
fi

# Ask if user wants to launch the app now
osascript <<EOD
    tell application "System Events"
        activate
        set launch_now to button returned of (display dialog "Installation Complete! Would you like to launch OpenStrandStudio now?" buttons {"Launch Now", "Later"} default button "Launch Now")
        if launch_now is "Launch Now" then
            tell application "OpenStrandStudio" to activate
        end if
    end tell
EOD

exit 0
EOF

# Make postinstall script executable
chmod +x "$SCRIPTS_DIR/postinstall"

# Create Distribution.xml
cat > "$WORKING_DIR/Distribution.xml" << EOF
<?xml version="1.0" encoding="utf-8"?>
<installer-gui-script minSpecVersion="1">
    <title>$APP_NAME $VERSION</title>
    <organization>$PUBLISHER</organization>
    <domains enable_localSystem="true"/>
    <options customize="allow" require-scripts="true" allow-external-scripts="no"/>
    <welcome file="welcome.html"/>
    <license file="license.html"/>
    <choices-outline>
        <line choice="default">
            <line choice="com.yonatan.openstrandstudio"/>
        </line>
    </choices-outline>
    <choice id="default"/>
    <choice id="com.yonatan.openstrandstudio" visible="false">
        <pkg-ref id="com.yonatan.openstrandstudio"/>
    </choice>
    <pkg-ref id="com.yonatan.openstrandstudio" version="$VERSION" onConclusion="none">OpenStrandStudio.pkg</pkg-ref>
</installer-gui-script>
EOF

# Create welcome.html (English + localized sections). Template with #todo placeholders.
cat > "$RESOURCES_DIR/welcome.html" << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
</head>
<body>
    <!-- English -->
    <h2 dir="ltr">Welcome to OpenStrandStudio 2.1</h2>
    <p>This will install OpenStrandStudio on your computer. You will be guided through the steps necessary to install this software.</p>
    <p>What's New in Version 2.1:</p>
    <ul>
        <li><b>Levels:</b> Put strands on levels with New Level. A mask never cuts a strand on a higher level. The new Levels &amp; Masks page in Settings shows when you need one.</li>
        <li><b>Stretch Group:</b> Pull a group's strands tight like a real knot. Every crossing keeps its over and under.</li>
        <li><b>Bigger Samples Page:</b> 139 designs with pictures, found by any of their names. Many knots come with their tying steps.</li>
        <li><b>Tabs:</b> Tabs now fit the bar, scroll when there are many and can be dragged into a new order. Several tabs can be saved together in one file.</li>
        <li><b>OpenStrand Agent:</b> Describe a design and the agent draws it for you, or draws a knot step by step. Choose a model and add your key in Settings, under Models.</li>
        <li><b>Interface Sounds:</b> Buttons, menus, tabs and modes now play short sounds. Change them or turn them off in General Settings.</li>
        <li><b>Rotate Mode:</b> Triangles mark the ends you can rotate, and a dial shows how far you have turned.</li>
        <li><b>Projects Keep Their Look:</b> A project now saves its drawing settings, so it opens the way you saved it.</li>
        <li><b>Masks:</b> Erased parts of a mask now move with their crossing, and Edit Mask works in every mode.</li>
        <li><b>Duplicate Group:</b> The copy now keeps its levels, stacking order and every layer property.</li>
        <li><b>Fixes:</b> Strand ends no longer fold back at a high Control Point Influence, and shadows next to masks are more accurate.</li>
    </ul>
    <hr>
    <!-- German -->
    <h2 dir="ltr">Willkommen bei OpenStrandStudio 2.1</h2>
    <p>Dies installiert OpenStrandStudio auf Ihrem Computer. Sie werden durch die notwendigen Schritte geführt.</p>
    <p>Neu in Version 2.1:</p>
    <ul>
        <li><b>Stufen:</b> Mit Neue Stufe legen Sie Stränge auf Stufen. Eine Maske schneidet nie einen Strang auf einer höheren Stufe. Die neue Seite Stufen &amp; Masken in den Einstellungen zeigt, wann Sie eine brauchen.</li>
        <li><b>Gruppe straffen:</b> Ziehen Sie die Stränge einer Gruppe fest wie einen echten Knoten. Jede Kreuzung behält ihr Oben und Unten.</li>
        <li><b>Größere Beispielseite:</b> 139 Entwürfe mit Bild, auffindbar unter jedem ihrer Namen. Viele Knoten kommen mit ihren Knüpfschritten.</li>
        <li><b>Tabs:</b> Tabs passen jetzt in die Leiste, scrollen, wenn es viele sind, und lassen sich durch Ziehen neu ordnen. Mehrere Tabs lassen sich zusammen in einer Datei speichern.</li>
        <li><b>OpenStrand-Agent:</b> Beschreiben Sie einen Entwurf, und der Agent zeichnet ihn für Sie oder zeichnet einen Knoten Schritt für Schritt. Wählen Sie ein Modell und tragen Sie Ihren Schlüssel in den Einstellungen unter Modelle ein.</li>
        <li><b>Oberflächenklänge:</b> Schaltflächen, Menüs, Tabs und Modi spielen jetzt kurze Klänge. In den Einstellungen können Sie sie ändern oder ausschalten.</li>
        <li><b>Modus Drehen:</b> Dreiecke markieren die Enden, die Sie drehen können, und eine Skala zeigt, wie weit Sie gedreht haben.</li>
        <li><b>Projekte behalten ihr Aussehen:</b> Ein Projekt speichert jetzt seine Zeicheneinstellungen und öffnet sich so, wie Sie es gespeichert haben.</li>
        <li><b>Masken:</b> Radierte Stellen einer Maske bewegen sich jetzt mit ihrer Kreuzung, und Maske bearbeiten funktioniert in jedem Modus.</li>
        <li><b>Gruppe duplizieren:</b> Die Kopie behält jetzt ihre Stufen, die Stapelreihenfolge und alle Ebeneneigenschaften.</li>
        <li><b>Fehlerbehebungen:</b> Strangenden klappen bei hohem Kontrollpunkt-Einfluss nicht mehr zurück, und Schatten neben Masken sind genauer.</li>
    </ul>
    <hr>
    <!-- French -->
    <h2 dir="ltr">Bienvenue dans OpenStrandStudio 2.1</h2>
    <p>Ceci va installer OpenStrandStudio sur votre ordinateur. Vous serez guidé à travers les étapes nécessaires.</p>
    <p>Nouveautés de la version 2.1 :</p>
    <ul>
        <li><b>Niveaux:</b> Placez les brins sur des niveaux avec Nouv. Niveau. Un masque ne coupe jamais un brin d'un niveau plus haut. La nouvelle page Niveaux et masques des Paramètres montre quand en ajouter un.</li>
        <li><b>Étirer le groupe:</b> Serrez les brins d'un groupe comme un vrai nœud. Chaque croisement garde son dessus et son dessous.</li>
        <li><b>Page Exemples agrandie:</b> 139 motifs avec image, trouvés par n'importe lequel de leurs noms. Beaucoup de nœuds viennent avec leurs étapes.</li>
        <li><b>Onglets:</b> Les onglets tiennent dans la barre, défilent quand ils sont nombreux et se réordonnent par glisser. Plusieurs onglets peuvent être enregistrés ensemble dans un seul fichier.</li>
        <li><b>Agent OpenStrand:</b> Décrivez un motif et l'agent le dessine pour vous, ou dessine un nœud étape par étape. Choisissez un modèle et ajoutez votre clé dans les Paramètres, sous Modèles.</li>
        <li><b>Sons de l'interface:</b> Boutons, menus, onglets et modes jouent maintenant de courts sons. Réglez-les ou coupez-les dans les Paramètres généraux.</li>
        <li><b>Mode Pivoter:</b> Des triangles marquent les extrémités que vous pouvez faire pivoter, et un cadran montre de combien vous avez tourné.</li>
        <li><b>Des projets fidèles:</b> Un projet enregistre maintenant ses réglages de dessin et s'ouvre tel que vous l'avez enregistré.</li>
        <li><b>Masques:</b> Les parties effacées d'un masque suivent maintenant leur croisement, et Éditer Masque fonctionne dans tous les modes.</li>
        <li><b>Dupliquer Groupe:</b> La copie garde maintenant ses niveaux, l'ordre d'empilement et toutes les propriétés des couches.</li>
        <li><b>Corrections:</b> Les extrémités des brins ne se replient plus avec une forte Influence du Point de Contrôle, et les ombres près des masques sont plus justes.</li>
    </ul>
    <hr>
    <!-- Italian -->
    <h2 dir="ltr">Benvenuto in OpenStrandStudio 2.1</h2>
    <p>Questa procedura installerà OpenStrandStudio sul tuo computer.</p>
    <p>Novità della versione 2.1:</p>
    <ul>
        <li><b>Piani:</b> Con Nuovo Piano metti i trefoli su piani diversi. Una maschera non taglia mai un trefolo di un piano più alto. La nuova pagina Piani e maschere nelle Impostazioni mostra quando ne serve uno.</li>
        <li><b>Tendi gruppo:</b> Stringi i trefoli di un gruppo come un vero nodo. Ogni incrocio mantiene il suo sopra e sotto.</li>
        <li><b>Pagina Esempi più grande:</b> 139 disegni con immagine, che trovi con qualsiasi loro nome. Molti nodi hanno i passaggi per farli.</li>
        <li><b>Schede:</b> Le schede ora stanno nella barra, scorrono quando sono tante e si riordinano trascinandole. Più schede si possono salvare insieme in un solo file.</li>
        <li><b>Agente OpenStrand:</b> Descrivi un disegno e l'agente lo disegna per te, o disegna un nodo passo per passo. Scegli un modello e aggiungi la tua chiave nelle Impostazioni, alla voce Modelli.</li>
        <li><b>Suoni dell'interfaccia:</b> Pulsanti, menu, schede e modalità ora riproducono brevi suoni. Regolali o disattivali in Impostazioni Generali.</li>
        <li><b>Modalità Ruota:</b> Dei triangoli segnano le estremità che puoi ruotare, e un quadrante mostra di quanto hai girato.</li>
        <li><b>Progetti fedeli:</b> Un progetto ora salva le sue impostazioni di disegno e si apre come l'hai salvato.</li>
        <li><b>Maschere:</b> Le parti cancellate di una maschera ora seguono il loro incrocio, e Modifica Maschera funziona in ogni modalità.</li>
        <li><b>Duplica Gruppo:</b> La copia ora mantiene i piani, l'ordine di sovrapposizione e tutte le proprietà dei livelli.</li>
        <li><b>Correzioni:</b> Le estremità dei trefoli non si ripiegano più con un'alta Influenza Punto di Controllo, e le ombre vicino alle maschere sono più precise.</li>
    </ul>
    <hr>
    <!-- Spanish -->
    <h2 dir="ltr">Bienvenido a OpenStrandStudio 2.1</h2>
    <p>Este asistente instalará OpenStrandStudio en su equipo.</p>
    <p>Novedades de la versión 2.1:</p>
    <ul>
        <li><b>Niveles:</b> Con Nuevo Nivel colocas los cordones en niveles. Una máscara nunca corta un cordón de un nivel más alto. La nueva página Niveles y máscaras de la Configuración muestra cuándo necesitas uno.</li>
        <li><b>Estirar grupo:</b> Aprieta los cordones de un grupo como un nudo real. Cada cruce conserva lo que va arriba y lo que va abajo.</li>
        <li><b>Página de Ejemplos más grande:</b> 139 diseños con imagen, que encuentras por cualquiera de sus nombres. Muchos nudos traen sus pasos para atarlos.</li>
        <li><b>Pestañas:</b> Las pestañas ahora caben en la barra, se desplazan cuando hay muchas y se reordenan arrastrándolas. Puedes guardar varias pestañas juntas en un solo archivo.</li>
        <li><b>Agente OpenStrand:</b> Describe un diseño y el agente lo dibuja por ti, o dibuja un nudo paso a paso. Elige un modelo y añade tu clave en la Configuración, en Modelos.</li>
        <li><b>Sonidos de la interfaz:</b> Botones, menús, pestañas y modos reproducen ahora sonidos cortos. Ajústalos o apágalos en Configuración General.</li>
        <li><b>Modo Rotar:</b> Unos triángulos marcan los extremos que puedes girar, y un dial muestra cuánto has girado.</li>
        <li><b>Proyectos fieles:</b> Un proyecto guarda ahora sus ajustes de dibujo y se abre tal como lo guardaste.</li>
        <li><b>Máscaras:</b> Las partes borradas de una máscara ahora se mueven con su cruce, y Editar Máscara funciona en todos los modos.</li>
        <li><b>Duplicar Grupo:</b> La copia conserva ahora sus niveles, el orden de apilado y todas las propiedades de las capas.</li>
        <li><b>Correcciones:</b> Los extremos de los cordones ya no se doblan con una Influencia del Punto de Control alta, y las sombras junto a las máscaras son más precisas.</li>
    </ul>
    <hr>
    <!-- Portuguese -->
    <h2 dir="ltr">Bem-vindo ao OpenStrandStudio 2.1</h2>
    <p>Este assistente instalará o OpenStrandStudio no seu computador.</p>
    <p>Novidades da versão 2.1:</p>
    <ul>
        <li><b>Níveis:</b> Com Novo Nível, as mechas ficam em níveis. Uma máscara nunca corta uma mecha de um nível mais alto. A nova página Níveis e máscaras nas Configurações mostra quando usar um.</li>
        <li><b>Esticar grupo:</b> Aperte as mechas de um grupo como um nó de verdade. Cada cruzamento mantém o que fica por cima e por baixo.</li>
        <li><b>Página de Exemplos maior:</b> 139 desenhos com imagem, encontrados por qualquer um dos seus nomes. Muitos nós vêm com os passos para atá-los.</li>
        <li><b>Abas:</b> As abas agora cabem na barra, rolam quando são muitas e podem ser arrastadas para mudar a ordem. Várias abas podem ser salvas juntas num só arquivo.</li>
        <li><b>Agente OpenStrand:</b> Descreva um desenho e o agente o desenha para você, ou desenha um nó passo a passo. Escolha um modelo e adicione a sua chave nas Configurações, em Modelos.</li>
        <li><b>Sons da interface:</b> Botões, menus, abas e modos tocam agora sons curtos. Ajuste-os ou desligue-os em Configurações Gerais.</li>
        <li><b>Modo Girar:</b> Triângulos marcam as pontas que pode girar, e um mostrador mostra quanto já girou.</li>
        <li><b>Projetos fiéis:</b> Um projeto agora salva as suas configurações de desenho e abre como foi salvo.</li>
        <li><b>Máscaras:</b> As partes apagadas de uma máscara agora acompanham o seu cruzamento, e Editar Máscara funciona em todos os modos.</li>
        <li><b>Duplicar Grupo:</b> A cópia agora mantém os níveis, a ordem de empilhamento e todas as propriedades das camadas.</li>
        <li><b>Correções:</b> As pontas das mechas já não se dobram com uma Influência do Ponto de Controle alta, e as sombras junto às máscaras estão mais precisas.</li>
    </ul>
    <hr>
    <!-- Hebrew -->
    <div dir="rtl">
    <h2>&#x05D1;&#x05E8;&#x05D5;&#x05DB;&#x05D9;&#x05DD; &#x05D4;&#x05D1;&#x05D0;&#x05D9;&#x05DD; &#x05DC;-OpenStrandStudio 2.1</h2>
    <p>&#x05D0;&#x05E9;&#x05E3; &#x05D6;&#x05D4; &#x05D9;&#x05EA;&#x05E7;&#x05D9;&#x05DF; &#x05D0;&#x05EA; OpenStrandStudio &#x05D1;&#x05DE;&#x05D7;&#x05E9;&#x05D1; &#x05E9;&#x05DC;&#x05DA;.</p>
    <p>&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9; &#x05D1;&#x05D2;&#x05E8;&#x05E1;&#x05D4; 2.1:</p>
    <ul>
        <li><b>&#x05E8;&#x05DE;&#x05D5;&#x05EA;:</b> &#x05E2;&#x05DD; &#x05F4;&#x05E8;&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9;&#x05D4;&#x05F4; &#x05DE;&#x05E0;&#x05D9;&#x05D7;&#x05D9;&#x05DD; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05D1;&#x05E8;&#x05DE;&#x05D5;&#x05EA;. &#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D0;&#x05E3; &#x05E4;&#x05E2;&#x05DD; &#x05DC;&#x05D0; &#x05D7;&#x05D5;&#x05EA;&#x05DB;&#x05EA; &#x05D7;&#x05D5;&#x05D8; &#x05E9;&#x05E0;&#x05DE;&#x05E6;&#x05D0; &#x05D1;&#x05E8;&#x05DE;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4; &#x05D9;&#x05D5;&#x05EA;&#x05E8;. &#x05D4;&#x05D3;&#x05E3; &#x05D4;&#x05D7;&#x05D3;&#x05E9; &#x05F4;&#x05E8;&#x05DE;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;&#x05F4; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DE;&#x05EA;&#x05D9; &#x05E6;&#x05E8;&#x05D9;&#x05DA; &#x05E8;&#x05DE;&#x05D4;.</li>
        <li><b>&#x05DE;&#x05EA;&#x05D9;&#x05D7;&#x05EA; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05DE;&#x05D5;&#x05EA;&#x05D7;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4; &#x05DB;&#x05DE;&#x05D5; &#x05E7;&#x05E9;&#x05E8; &#x05D0;&#x05DE;&#x05D9;&#x05EA;&#x05D9;. &#x05DB;&#x05DC; &#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05EA; &#x05E2;&#x05DC; &#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05E2;&#x05DC; &#x05D5;&#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05EA;&#x05D7;&#x05EA;.</li>
        <li><b>&#x05D3;&#x05E3; &#x05D3;&#x05D5;&#x05D2;&#x05DE;&#x05D0;&#x05D5;&#x05EA; &#x05D2;&#x05D3;&#x05D5;&#x05DC; &#x05D9;&#x05D5;&#x05EA;&#x05E8;:</b> 139 &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1;&#x05D9;&#x05DD; &#x05E2;&#x05DD; &#x05EA;&#x05DE;&#x05D5;&#x05E0;&#x05D4;, &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05DE;&#x05E6;&#x05D5;&#x05D0; &#x05D1;&#x05DB;&#x05DC; &#x05D0;&#x05D7;&#x05D3; &#x05DE;&#x05D4;&#x05E9;&#x05DE;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;. &#x05DC;&#x05E7;&#x05E9;&#x05E8;&#x05D9;&#x05DD; &#x05E8;&#x05D1;&#x05D9;&#x05DD; &#x05D9;&#x05E9; &#x05D2;&#x05DD; &#x05E9;&#x05DC;&#x05D1;&#x05D9; &#x05E7;&#x05E9;&#x05D9;&#x05E8;&#x05D4;.</li>
        <li><b>&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA;:</b> &#x05D4;&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05E0;&#x05DB;&#x05E0;&#x05E1;&#x05D5;&#x05EA; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D1;&#x05E1;&#x05E8;&#x05D2;&#x05DC;, &#x05E0;&#x05D2;&#x05DC;&#x05DC;&#x05D5;&#x05EA; &#x05DB;&#x05E9;&#x05D9;&#x05E9; &#x05D4;&#x05E8;&#x05D1;&#x05D4;, &#x05D5;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05D2;&#x05E8;&#x05D5;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05DF; &#x05DB;&#x05D3;&#x05D9; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05EA; &#x05D4;&#x05E1;&#x05D3;&#x05E8;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05DE;&#x05D5;&#x05E8; &#x05DB;&#x05DE;&#x05D4; &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D9;&#x05D7;&#x05D3; &#x05D1;&#x05E7;&#x05D5;&#x05D1;&#x05E5; &#x05D0;&#x05D7;&#x05D3;.</li>
        <li><b>&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05E9;&#x05DC; OpenStrand:</b> &#x05DE;&#x05EA;&#x05D0;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1; &#x05D5;&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05D5; &#x05D1;&#x05E9;&#x05D1;&#x05D9;&#x05DC;&#x05DB;&#x05DD;, &#x05D0;&#x05D5; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05E7;&#x05E9;&#x05E8; &#x05E9;&#x05DC;&#x05D1; &#x05D0;&#x05D7;&#x05E8; &#x05E9;&#x05DC;&#x05D1;. &#x05D1;&#x05D5;&#x05D7;&#x05E8;&#x05D9;&#x05DD; &#x05DE;&#x05D5;&#x05D3;&#x05DC; &#x05D5;&#x05DE;&#x05D5;&#x05E1;&#x05D9;&#x05E4;&#x05D9;&#x05DD; &#x05DE;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA;, &#x05EA;&#x05D7;&#x05EA; &#x05F4;&#x05DE;&#x05D5;&#x05D3;&#x05DC;&#x05D9;&#x05DD;&#x05F4;.</li>
        <li><b>&#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9; &#x05DE;&#x05DE;&#x05E9;&#x05E7;:</b> &#x05DB;&#x05E4;&#x05EA;&#x05D5;&#x05E8;&#x05D9;&#x05DD;, &#x05EA;&#x05E4;&#x05E8;&#x05D9;&#x05D8;&#x05D9;&#x05DD;, &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E6;&#x05D1;&#x05D9;&#x05DD; &#x05DE;&#x05E9;&#x05DE;&#x05D9;&#x05E2;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9;&#x05DD; &#x05E7;&#x05E6;&#x05E8;&#x05D9;&#x05DD;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05D5; &#x05DC;&#x05DB;&#x05D1;&#x05D5;&#x05EA; &#x05D0;&#x05D5;&#x05EA;&#x05DD; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05DB;&#x05DC;&#x05DC;&#x05D9;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05DE;&#x05E6;&#x05D1; &#x05E1;&#x05D9;&#x05D1;&#x05D5;&#x05D1;:</b> &#x05DE;&#x05E9;&#x05D5;&#x05DC;&#x05E9;&#x05D9;&#x05DD; &#x05DE;&#x05E1;&#x05DE;&#x05E0;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E1;&#x05D5;&#x05D1;&#x05D1;, &#x05D5;&#x05D7;&#x05D5;&#x05D2;&#x05D4; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DB;&#x05DE;&#x05D4; &#x05E1;&#x05D5;&#x05D1;&#x05D1;&#x05EA;&#x05DD;.</li>
        <li><b>&#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05DC; &#x05D4;&#x05DE;&#x05E8;&#x05D0;&#x05D4;:</b> &#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D0;&#x05EA; &#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05E6;&#x05D9;&#x05D5;&#x05E8; &#x05E9;&#x05DC;&#x05D5; &#x05D5;&#x05E0;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D3;&#x05D9;&#x05D5;&#x05E7; &#x05DB;&#x05E4;&#x05D9; &#x05E9;&#x05E9;&#x05DE;&#x05E8;&#x05EA;&#x05DD; &#x05D0;&#x05D5;&#x05EA;&#x05D5;.</li>
        <li><b>&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;:</b> &#x05D7;&#x05DC;&#x05E7;&#x05D9;&#x05DD; &#x05E9;&#x05E0;&#x05DE;&#x05D7;&#x05E7;&#x05D5; &#x05DE;&#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D6;&#x05D6;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DD; &#x05D4;&#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;, &#x05D5;&#x05F4;&#x05E2;&#x05E8;&#x05D5;&#x05DA; &#x05DE;&#x05E1;&#x05DB;&#x05D4;&#x05F4; &#x05E2;&#x05D5;&#x05D1;&#x05D3; &#x05D1;&#x05DB;&#x05DC; &#x05DE;&#x05E6;&#x05D1;.</li>
        <li><b>&#x05E9;&#x05DB;&#x05E4;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05D4;&#x05E2;&#x05D5;&#x05EA;&#x05E7; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DC; &#x05D4;&#x05E8;&#x05DE;&#x05D5;&#x05EA;, &#x05E2;&#x05DC; &#x05E1;&#x05D3;&#x05E8; &#x05D4;&#x05E2;&#x05E8;&#x05D9;&#x05DE;&#x05D4; &#x05D5;&#x05E2;&#x05DC; &#x05DB;&#x05DC; &#x05DE;&#x05D0;&#x05E4;&#x05D9;&#x05D9;&#x05E0;&#x05D9; &#x05D4;&#x05E9;&#x05DB;&#x05D1;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05EA;&#x05D9;&#x05E7;&#x05D5;&#x05E0;&#x05D9;&#x05DD;:</b> &#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05DC; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05DB;&#x05D1;&#x05E8; &#x05DC;&#x05D0; &#x05DE;&#x05EA;&#x05E7;&#x05E4;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D0;&#x05D7;&#x05D5;&#x05E8; &#x05DB;&#x05E9;&#x05D4;&#x05E9;&#x05E4;&#x05E2;&#x05EA; &#x05E0;&#x05E7;&#x05D5;&#x05D3;&#x05EA; &#x05D4;&#x05D1;&#x05E7;&#x05E8;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4;, &#x05D5;&#x05D4;&#x05E6;&#x05DC;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D9;&#x05D3; &#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA; &#x05DE;&#x05D3;&#x05D5;&#x05D9;&#x05E7;&#x05D9;&#x05DD; &#x05D9;&#x05D5;&#x05EA;&#x05E8;.</li>
    </ul>
    </div>
    <hr>
    <!-- Russian -->
    <h2 dir="ltr">Добро пожаловать в OpenStrandStudio 2.1</h2>
    <p>Эта программа установит OpenStrandStudio на ваш компьютер. Вы пройдёте все необходимые шаги установки.</p>
    <p>Что нового в версии 2.1:</p>
    <ul>
        <li><b>Уровни:</b> Кнопкой «Новый уровень» пряди раскладываются по уровням. Маска никогда не режет прядь на более высоком уровне. Новая страница «Уровни и маски» в настройках показывает, когда нужен уровень.</li>
        <li><b>Затянуть группу:</b> Затяните пряди группы, как настоящий узел. Каждое пересечение сохраняет, что сверху и что снизу.</li>
        <li><b>Больше примеров:</b> 139 узоров с картинками, которые находятся по любому их названию. У многих узлов есть шаги завязывания.</li>
        <li><b>Вкладки:</b> Вкладки теперь помещаются на панели, прокручиваются, когда их много, и переставляются перетаскиванием. Несколько вкладок можно сохранить вместе в одном файле.</li>
        <li><b>Агент OpenStrand:</b> Опишите узор, и агент нарисует его за вас или нарисует узел шаг за шагом. Выберите модель и добавьте ключ в настройках, в разделе «Модели».</li>
        <li><b>Звуки интерфейса:</b> Кнопки, меню, вкладки и режимы теперь издают короткие звуки. Настроить или выключить их можно в общих настройках.</li>
        <li><b>Режим «Вращать»:</b> Треугольники отмечают концы, которые можно повернуть, а шкала показывает, на сколько вы повернули.</li>
        <li><b>Проекты сохраняют вид:</b> Проект теперь сохраняет свои настройки рисования и открывается таким, каким вы его сохранили.</li>
        <li><b>Маски:</b> Стёртые части маски теперь двигаются вместе со своим пересечением, а «Изменить маску» работает в любом режиме.</li>
        <li><b>Дублировать группу:</b> Копия теперь сохраняет уровни, порядок наложения и все свойства слоёв.</li>
        <li><b>Исправления:</b> Концы прядей больше не загибаются назад при сильном влиянии контрольных точек, а тени рядом с масками стали точнее.</li>
    </ul>
    <hr>
    <!-- Finnish -->
    <h2 dir="ltr">Tervetuloa OpenStrandStudio 2.1 -ohjelmaan</h2>
    <p>Tämä asentaa OpenStrandStudion tietokoneellesi. Sinut opastetaan asennuksen vaiheiden läpi.</p>
    <p>Mitä uutta versiossa 2.1:</p>
    <ul>
        <li><b>Kerrokset:</b> Uusi kerros -painikkeella säikeet sijoitetaan kerroksiin. Maski ei koskaan leikkaa ylemmän kerroksen säiettä. Asetusten uusi Kerrokset ja maskit -sivu näyttää, milloin kerros tarvitaan.</li>
        <li><b>Kiristä ryhmä:</b> Kiristä ryhmän säikeet kuin oikea solmu. Jokainen risteys säilyttää sen, mikä on päällä ja mikä alla.</li>
        <li><b>Laajempi esimerkkisivu:</b> 139 kuviota kuvineen, ja ne löytyvät millä tahansa nimellään. Monessa solmussa on mukana sitomisen vaiheet.</li>
        <li><b>Välilehdet:</b> Välilehdet mahtuvat nyt palkkiin, vierivät kun niitä on paljon, ja niiden järjestystä voi muuttaa vetämällä. Useita välilehtiä voi tallentaa yhdessä samaan tiedostoon.</li>
        <li><b>OpenStrand-agentti:</b> Kuvaile kuvio, niin agentti piirtää sen puolestasi tai piirtää solmun vaihe vaiheelta. Valitse malli ja lisää avaimesi asetuksissa, kohdassa Mallit.</li>
        <li><b>Käyttöliittymän äänet:</b> Painikkeet, valikot, välilehdet ja tilat soittavat nyt lyhyitä ääniä. Säädä tai mykistä ne Yleisissä asetuksissa.</li>
        <li><b>Kierrä-tila:</b> Kolmiot merkitsevät päät, joita voit kiertää, ja asteikko näyttää, kuinka paljon olet kiertänyt.</li>
        <li><b>Projektit säilyttävät ulkoasunsa:</b> Projekti tallentaa nyt piirtoasetuksensa ja aukeaa sellaisena kuin sen tallensit.</li>
        <li><b>Maskit:</b> Maskista pyyhityt kohdat liikkuvat nyt risteyksensä mukana, ja Muokkaa maskia toimii kaikissa tiloissa.</li>
        <li><b>Monista ryhmä:</b> Kopio säilyttää nyt kerroksensa, pinoamisjärjestyksen ja kaikki tasojen ominaisuudet.</li>
        <li><b>Korjaukset:</b> Säikeiden päät eivät enää taitu takaisin, kun ohjauspisteen vaikutus on suuri, ja varjot maskien vieressä ovat tarkempia.</li>
    </ul>
    <hr>
    <!-- Swedish -->
    <h2 dir="ltr">Välkommen till OpenStrandStudio 2.1</h2>
    <p>Detta installerar OpenStrandStudio på din dator. Du guidas genom stegen som behövs för att installera programmet.</p>
    <p>Nyheter i version 2.1:</p>
    <ul>
        <li><b>Nivåer:</b> Med Ny nivå lägger du strängar på nivåer. En mask skär aldrig en sträng på en högre nivå. Den nya sidan Nivåer och masker i Inställningar visar när du behöver en.</li>
        <li><b>Sträck gruppen:</b> Dra åt en grupps strängar som en riktig knut. Varje korsning behåller vad som ligger över och under.</li>
        <li><b>Större exempelsida:</b> 139 mönster med bild, som du hittar under vilket av deras namn som helst. Många knutar har med stegen för att knyta dem.</li>
        <li><b>Flikar:</b> Flikarna får nu plats i fältet, rullar när de är många och kan dras till en ny ordning. Flera flikar kan sparas tillsammans i en fil.</li>
        <li><b>OpenStrand-agenten:</b> Beskriv ett mönster så ritar agenten det åt dig, eller ritar en knut steg för steg. Välj en modell och lägg till din nyckel i Inställningar, under Modeller.</li>
        <li><b>Gränssnittsljud:</b> Knappar, menyer, flikar och lägen spelar nu korta ljud. Ändra eller stäng av dem i Allmänna inställningar.</li>
        <li><b>Läget Rotera:</b> Trianglar markerar ändarna du kan rotera, och en skala visar hur långt du har vridit.</li>
        <li><b>Projekt behåller sitt utseende:</b> Ett projekt sparar nu sina ritinställningar och öppnas som du sparade det.</li>
        <li><b>Masker:</b> Raderade delar av en mask följer nu med sin korsning, och Redigera mask fungerar i alla lägen.</li>
        <li><b>Duplicera grupp:</b> Kopian behåller nu sina nivåer, staplingsordningen och alla lagrens egenskaper.</li>
        <li><b>Åtgärdade fel:</b> Strängändar viker sig inte längre tillbaka vid högt inflytande för kontrollpunkterna, och skuggor intill masker är mer exakta.</li>
    </ul>
    <hr>
    <!-- Japanese -->
    <h2 dir="ltr">OpenStrandStudio 2.1 へようこそ</h2>
    <p>このプログラムは OpenStrandStudio をお使いのコンピューターにインストールします。インストールに必要な手順を順に案内します。</p>
    <p>バージョン 2.1 の新機能:</p>
    <ul>
        <li><b>レベル:</b> 「新しいレベル」でストランドをレベルに分けられます。マスクが上のレベルのストランドを切ることはありません。設定の新しい「レベルとマスク」ページで、レベルが必要な場面を説明しています。</li>
        <li><b>グループを引き締める:</b> グループのストランドを本物の結び目のように引き締めます。どの交差も上下の順番を保ちます。</li>
        <li><b>サンプルページの拡充:</b> 画像付きの 139 のデザインを、どの呼び名でも検索できます。多くの結び目には結び方の手順も付いています。</li>
        <li><b>タブ:</b> タブがバーに収まり、多いときはスクロールでき、ドラッグで並べ替えられます。複数のタブを 1 つのファイルにまとめて保存できます。</li>
        <li><b>OpenStrand エージェント:</b> デザインを説明すると、エージェントが描いてくれます。結び目を手順ごとに描くこともできます。設定の「モデル」でモデルを選び、キーを追加してください。</li>
        <li><b>インターフェース音:</b> ボタン、メニュー、タブ、モードで短い音が鳴るようになりました。一般設定で変更やオフができます。</li>
        <li><b>回転モード:</b> 回転できる端に三角形が表示され、ダイヤルで回した角度がわかります。</li>
        <li><b>見た目を保つプロジェクト:</b> プロジェクトに描画設定が保存され、保存したときと同じ見た目で開きます。</li>
        <li><b>マスク:</b> マスクの消した部分が交差と一緒に動くようになり、「マスクを編集」がどのモードでも使えます。</li>
        <li><b>グループを複製:</b> コピーがレベル、重ね順、すべてのレイヤーのプロパティを保つようになりました。</li>
        <li><b>修正:</b> 制御点の影響を強くしてもストランドの端が折り返さなくなり、マスク付近の影がより正確になりました。</li>
    </ul>
    <hr>
    <!-- Chinese -->
    <h2 dir="ltr">欢迎使用 OpenStrandStudio 2.1</h2>
    <p>本程序将在您的计算机上安装 OpenStrandStudio。安装向导将引导您完成必要的步骤。</p>
    <p>版本 2.1 的新功能:</p>
    <ul>
        <li><b>层级:</b> 用“新建层级”把绳股放到不同层级上。遮罩永远不会切断更高层级上的绳股。设置中新增的“层级与遮罩”页面说明何时需要层级。</li>
        <li><b>拉紧组:</b> 像拉紧真正的绳结一样拉紧一个组的绳股。每个交叉点都保持原来的上下关系。</li>
        <li><b>更大的示例页面:</b> 139 个带图片的设计，可以用任何名称搜索。许多绳结还附有打结步骤。</li>
        <li><b>标签页:</b> 标签页现在会适应标签栏，过多时可以滚动，并可拖动调整顺序。多个标签页可以一起保存到一个文件中。</li>
        <li><b>OpenStrand 智能体:</b> 描述一个设计，智能体就会为你画出来，也可以一步一步画出一个绳结。在设置的“模型”中选择模型并添加你的密钥。</li>
        <li><b>界面音效:</b> 按钮、菜单、标签页和模式现在都会播放简短的音效。可以在常规设置中调整或关闭。</li>
        <li><b>旋转模式:</b> 三角形标出可以旋转的端点，表盘显示你转了多少。</li>
        <li><b>项目保持原样:</b> 项目现在会保存自己的绘图设置，打开时与保存时一模一样。</li>
        <li><b>遮罩:</b> 遮罩中擦除的部分现在会随交叉点一起移动，“编辑遮罩”在任何模式下都能使用。</li>
        <li><b>复制组:</b> 副本现在会保留层级、堆叠顺序和所有图层属性。</li>
        <li><b>修复:</b> 控制点影响力较高时绳股端点不再向回折叠，遮罩附近的阴影也更准确。</li>
    </ul>
</body>
</html>
EOF

# Create license.html (English default)
cat > "$RESOURCES_DIR/license.html" << EOF
<!DOCTYPE html>
<html>
<body>
    <h2>License Agreement</h2>
    <p>Copyright (c) 2026 $PUBLISHER</p>
    <p>By installing this software, you agree to the terms and conditions.</p>
</body>
</html>
EOF

# Duplicate license.html into localized resource folders
declare -a LANG_CODES=("en" "fr" "de" "it" "es" "pt" "he" "ru" "fi" "sv" "ja" "zh-Hans")

# Create translated license pages for each supported language

# French
mkdir -p "$RESOURCES_DIR/fr.lproj"
cat > "$RESOURCES_DIR/fr.lproj/license.html" << 'EOF'
<!DOCTYPE html>
<html>
<body>
    <h2>Accord de licence</h2>
    <p>Droit d'auteur (c) 2026 Yonatan Setbon</p>
    <p>En installant ce logiciel, vous acceptez les termes et conditions.</p>
</body>
</html>
EOF

# Italian
mkdir -p "$RESOURCES_DIR/it.lproj"
cat > "$RESOURCES_DIR/it.lproj/license.html" << 'EOF'
<!DOCTYPE html>
<html>
<body>
    <h2>Contratto di licenza</h2>
    <p>Copyright (c) 2026 Yonatan Setbon</p>
    <p>Installando questo software, accetti i termini e le condizioni.</p>
</body>
</html>
EOF

# Spanish
mkdir -p "$RESOURCES_DIR/es.lproj"
cat > "$RESOURCES_DIR/es.lproj/license.html" << 'EOF'
<!DOCTYPE html>
<html>
<body>
    <h2>Acuerdo de licencia</h2>
    <p>Derechos de autor (c) 2026 Yonatan Setbon</p>
    <p>Al instalar este software, usted acepta los términos y condiciones.</p>
</body>
</html>
EOF

# Portuguese
mkdir -p "$RESOURCES_DIR/pt.lproj"
cat > "$RESOURCES_DIR/pt.lproj/license.html" << 'EOF'
<!DOCTYPE html>
<html>
<body>
    <h2>Acordo de licença</h2>
    <p>Direitos autorais (c) 2026 Yonatan Setbon</p>
    <p>Ao instalar este software, você concorda com os termos e condições.</p>
</body>
</html>
EOF

# German
mkdir -p "$RESOURCES_DIR/de.lproj"
cat > "$RESOURCES_DIR/de.lproj/license.html" << 'EOF'
<!DOCTYPE html>
<html>
<body>
    <h2>Lizenzvereinbarung</h2>
    <p>Urheberrecht (c) 2026 Yonatan Setbon</p>
    <p>Mit der Installation dieser Software stimmen Sie den Bedingungen zu.</p>
</body>
</html>
EOF

# Hebrew (Right-to-left)
mkdir -p "$RESOURCES_DIR/he.lproj"
cat > "$RESOURCES_DIR/he.lproj/license.html" << 'EOF'
<!DOCTYPE html>
<html dir="rtl">
<body>
    <h2>&#x05D4;&#x05E1;&#x05E7;&#x05DD; &#x05E8;&#x05D9;&#x05E9;&#x05D9;&#x05D5;&#x05DF;</h2>
    <p>&#x05D6;&#x05DB;&#x05D5;&#x05D9;&#x05D5;&#x05EA; &#x05D9;&#x05D5;&#x05E6;&#x05E8;&#x05D9;&#x05DD; (c) 2026 Yonatan Setbon</p>
    <p>&#x05D1;&#x05D4;&#x05EA;&#x05E7;&#x05E0;&#x05D4; &#x05EA;&#x05D5;&#x05DB;&#x05E0;&#x05D4; &#x05D6;&#x05D5;&#x05D4;, &#x05D0;&#x05EA;&#x05D4; &#x05DE;&#x05E1;&#x05DB;&#x05D9;&#x05DD; &#x05DC;&#x05EA;&#x05E0;&#x05D0;&#x05D9;&#x05DD; &#x05D5;&#x05DC;&#x05D4;&#x05D2;&#x05D1;&#x05D5;&#x05EA;.</p>
</body>
</html>
EOF


# Russian
mkdir -p "$RESOURCES_DIR/ru.lproj"
cat > "$RESOURCES_DIR/ru.lproj/license.html" << 'EOF'
<!DOCTYPE html>
<html>
<body>
    <h2>Лицензионное соглашение</h2>
    <p>Авторские права (c) 2026 Yonatan Setbon</p>
    <p>Устанавливая это программное обеспечение, вы принимаете условия использования.</p>
</body>
</html>
EOF

# Finnish
mkdir -p "$RESOURCES_DIR/fi.lproj"
cat > "$RESOURCES_DIR/fi.lproj/license.html" << 'EOF'
<!DOCTYPE html>
<html>
<body>
    <h2>Lisenssisopimus</h2>
    <p>Tekijänoikeus (c) 2026 Yonatan Setbon</p>
    <p>Asentamalla tämän ohjelmiston hyväksyt käyttöehdot.</p>
</body>
</html>
EOF

# Swedish
mkdir -p "$RESOURCES_DIR/sv.lproj"
cat > "$RESOURCES_DIR/sv.lproj/license.html" << 'EOF'
<!DOCTYPE html>
<html>
<body>
    <h2>Licensavtal</h2>
    <p>Upphovsrätt (c) 2026 Yonatan Setbon</p>
    <p>Genom att installera denna programvara godkänner du villkoren.</p>
</body>
</html>
EOF


# Japanese
mkdir -p "$RESOURCES_DIR/ja.lproj"
cat > "$RESOURCES_DIR/ja.lproj/license.html" << 'EOF'
<!DOCTYPE html>
<html>
<body>
    <h2>使用許諾契約</h2>
    <p>著作権 (c) 2026 Yonatan Setbon</p>
    <p>このソフトウェアをインストールすることで、利用規約に同意したものとみなされます。</p>
</body>
</html>
EOF

# Chinese
mkdir -p "$RESOURCES_DIR/zh-Hans.lproj"
cat > "$RESOURCES_DIR/zh-Hans.lproj/license.html" << 'EOF'
<!DOCTYPE html>
<html>
<body>
    <h2>许可协议</h2>
    <p>版权所有 (c) 2026 Yonatan Setbon</p>
    <p>安装本软件即表示您同意相关条款和条件。</p>
</body>
</html>
EOF


# English (Left-to-right)
mkdir -p "$RESOURCES_DIR/en.lproj"
cp "$RESOURCES_DIR/license.html" "$RESOURCES_DIR/en.lproj/license.html"
cp "$RESOURCES_DIR/welcome.html" "$RESOURCES_DIR/en.lproj/welcome.html"

# -----------------------------------------------------------------------------
# Ensure installer resources are correctly localized
# -----------------------------------------------------------------------------
# 1) Remove the top-level licence file so Installer cannot fall back to it and
#    is forced to use the per-language copies that live inside *.lproj folders.
rm -f "$RESOURCES_DIR/license.html"
# 1) Remove the top-level licence file so Installer cannot fall back to it and
#    is forced to use the per-language copies that live inside *.lproj folders.
rm -f "$RESOURCES_DIR/license.html"
# 2) Guarantee that the multi-language Welcome page is present inside every
#    *.lproj folder (the top-level copy must stay untouched). We simply copy
#    the already-created top-level welcome.html into each language directory.
for lang in "${LANG_CODES[@]}"; do
    mkdir -p "$RESOURCES_DIR/${lang}.lproj"
    cp -f "$RESOURCES_DIR/welcome.html" "$RESOURCES_DIR/${lang}.lproj/welcome.html"
done
# 2) Guarantee that the multi-language Welcome page is present inside every
#    *.lproj folder (the top-level copy must stay untouched). We simply copy
#    the already-created top-level welcome.html into each language directory.
for lang in "${LANG_CODES[@]}"; do
    mkdir -p "$RESOURCES_DIR/${lang}.lproj"
    cp -f "$RESOURCES_DIR/welcome.html" "$RESOURCES_DIR/${lang}.lproj/welcome.html"
done

# Create welcome.html  (welcome French + localized sections). Template with #todo placeholders.
cat > "$RESOURCES_DIR/fr.lproj/welcome.html" << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
</head>
<body>
    <!-- French -->
    <h2 dir="ltr">Bienvenue dans OpenStrandStudio 2.1</h2>
    <p>Ceci va installer OpenStrandStudio sur votre ordinateur. Vous serez guidé à travers les étapes nécessaires pour installer ce logiciel.</p>
    <p>Nouveautés de la version 2.1 :</p>
    <ul>
        <li><b>Niveaux:</b> Placez les brins sur des niveaux avec Nouv. Niveau. Un masque ne coupe jamais un brin d'un niveau plus haut. La nouvelle page Niveaux et masques des Paramètres montre quand en ajouter un.</li>
        <li><b>Étirer le groupe:</b> Serrez les brins d'un groupe comme un vrai nœud. Chaque croisement garde son dessus et son dessous.</li>
        <li><b>Page Exemples agrandie:</b> 139 motifs avec image, trouvés par n'importe lequel de leurs noms. Beaucoup de nœuds viennent avec leurs étapes.</li>
        <li><b>Onglets:</b> Les onglets tiennent dans la barre, défilent quand ils sont nombreux et se réordonnent par glisser. Plusieurs onglets peuvent être enregistrés ensemble dans un seul fichier.</li>
        <li><b>Agent OpenStrand:</b> Décrivez un motif et l'agent le dessine pour vous, ou dessine un nœud étape par étape. Choisissez un modèle et ajoutez votre clé dans les Paramètres, sous Modèles.</li>
        <li><b>Sons de l'interface:</b> Boutons, menus, onglets et modes jouent maintenant de courts sons. Réglez-les ou coupez-les dans les Paramètres généraux.</li>
        <li><b>Mode Pivoter:</b> Des triangles marquent les extrémités que vous pouvez faire pivoter, et un cadran montre de combien vous avez tourné.</li>
        <li><b>Des projets fidèles:</b> Un projet enregistre maintenant ses réglages de dessin et s'ouvre tel que vous l'avez enregistré.</li>
        <li><b>Masques:</b> Les parties effacées d'un masque suivent maintenant leur croisement, et Éditer Masque fonctionne dans tous les modes.</li>
        <li><b>Dupliquer Groupe:</b> La copie garde maintenant ses niveaux, l'ordre d'empilement et toutes les propriétés des couches.</li>
        <li><b>Corrections:</b> Les extrémités des brins ne se replient plus avec une forte Influence du Point de Contrôle, et les ombres près des masques sont plus justes.</li>
    </ul>
    <hr>
    <!-- English -->
    <h2 dir="ltr">Welcome to OpenStrandStudio 2.1</h2>
    <p>This will install OpenStrandStudio on your computer. You will be guided through the steps necessary to install this software.</p>
    <p>What's New in Version 2.1:</p>
    <ul>
        <li><b>Levels:</b> Put strands on levels with New Level. A mask never cuts a strand on a higher level. The new Levels &amp; Masks page in Settings shows when you need one.</li>
        <li><b>Stretch Group:</b> Pull a group's strands tight like a real knot. Every crossing keeps its over and under.</li>
        <li><b>Bigger Samples Page:</b> 139 designs with pictures, found by any of their names. Many knots come with their tying steps.</li>
        <li><b>Tabs:</b> Tabs now fit the bar, scroll when there are many and can be dragged into a new order. Several tabs can be saved together in one file.</li>
        <li><b>OpenStrand Agent:</b> Describe a design and the agent draws it for you, or draws a knot step by step. Choose a model and add your key in Settings, under Models.</li>
        <li><b>Interface Sounds:</b> Buttons, menus, tabs and modes now play short sounds. Change them or turn them off in General Settings.</li>
        <li><b>Rotate Mode:</b> Triangles mark the ends you can rotate, and a dial shows how far you have turned.</li>
        <li><b>Projects Keep Their Look:</b> A project now saves its drawing settings, so it opens the way you saved it.</li>
        <li><b>Masks:</b> Erased parts of a mask now move with their crossing, and Edit Mask works in every mode.</li>
        <li><b>Duplicate Group:</b> The copy now keeps its levels, stacking order and every layer property.</li>
        <li><b>Fixes:</b> Strand ends no longer fold back at a high Control Point Influence, and shadows next to masks are more accurate.</li>
    </ul>
    <hr>
    <!-- German -->
    <h2 dir="ltr">Willkommen bei OpenStrandStudio 2.1</h2>
    <p>Dies installiert OpenStrandStudio auf Ihrem Computer. Sie werden durch die notwendigen Schritte geführt.</p>
    <p>Neu in Version 2.1:</p>
    <ul>
        <li><b>Stufen:</b> Mit Neue Stufe legen Sie Stränge auf Stufen. Eine Maske schneidet nie einen Strang auf einer höheren Stufe. Die neue Seite Stufen &amp; Masken in den Einstellungen zeigt, wann Sie eine brauchen.</li>
        <li><b>Gruppe straffen:</b> Ziehen Sie die Stränge einer Gruppe fest wie einen echten Knoten. Jede Kreuzung behält ihr Oben und Unten.</li>
        <li><b>Größere Beispielseite:</b> 139 Entwürfe mit Bild, auffindbar unter jedem ihrer Namen. Viele Knoten kommen mit ihren Knüpfschritten.</li>
        <li><b>Tabs:</b> Tabs passen jetzt in die Leiste, scrollen, wenn es viele sind, und lassen sich durch Ziehen neu ordnen. Mehrere Tabs lassen sich zusammen in einer Datei speichern.</li>
        <li><b>OpenStrand-Agent:</b> Beschreiben Sie einen Entwurf, und der Agent zeichnet ihn für Sie oder zeichnet einen Knoten Schritt für Schritt. Wählen Sie ein Modell und tragen Sie Ihren Schlüssel in den Einstellungen unter Modelle ein.</li>
        <li><b>Oberflächenklänge:</b> Schaltflächen, Menüs, Tabs und Modi spielen jetzt kurze Klänge. In den Einstellungen können Sie sie ändern oder ausschalten.</li>
        <li><b>Modus Drehen:</b> Dreiecke markieren die Enden, die Sie drehen können, und eine Skala zeigt, wie weit Sie gedreht haben.</li>
        <li><b>Projekte behalten ihr Aussehen:</b> Ein Projekt speichert jetzt seine Zeicheneinstellungen und öffnet sich so, wie Sie es gespeichert haben.</li>
        <li><b>Masken:</b> Radierte Stellen einer Maske bewegen sich jetzt mit ihrer Kreuzung, und Maske bearbeiten funktioniert in jedem Modus.</li>
        <li><b>Gruppe duplizieren:</b> Die Kopie behält jetzt ihre Stufen, die Stapelreihenfolge und alle Ebeneneigenschaften.</li>
        <li><b>Fehlerbehebungen:</b> Strangenden klappen bei hohem Kontrollpunkt-Einfluss nicht mehr zurück, und Schatten neben Masken sind genauer.</li>
    </ul>
    <hr>
    <!-- Italian -->
    <h2 dir="ltr">Benvenuto in OpenStrandStudio 2.1</h2>
    <p>Questa procedura installerà OpenStrandStudio sul tuo computer.</p>
    <p>Novità della versione 2.1:</p>
    <ul>
        <li><b>Piani:</b> Con Nuovo Piano metti i trefoli su piani diversi. Una maschera non taglia mai un trefolo di un piano più alto. La nuova pagina Piani e maschere nelle Impostazioni mostra quando ne serve uno.</li>
        <li><b>Tendi gruppo:</b> Stringi i trefoli di un gruppo come un vero nodo. Ogni incrocio mantiene il suo sopra e sotto.</li>
        <li><b>Pagina Esempi più grande:</b> 139 disegni con immagine, che trovi con qualsiasi loro nome. Molti nodi hanno i passaggi per farli.</li>
        <li><b>Schede:</b> Le schede ora stanno nella barra, scorrono quando sono tante e si riordinano trascinandole. Più schede si possono salvare insieme in un solo file.</li>
        <li><b>Agente OpenStrand:</b> Descrivi un disegno e l'agente lo disegna per te, o disegna un nodo passo per passo. Scegli un modello e aggiungi la tua chiave nelle Impostazioni, alla voce Modelli.</li>
        <li><b>Suoni dell'interfaccia:</b> Pulsanti, menu, schede e modalità ora riproducono brevi suoni. Regolali o disattivali in Impostazioni Generali.</li>
        <li><b>Modalità Ruota:</b> Dei triangoli segnano le estremità che puoi ruotare, e un quadrante mostra di quanto hai girato.</li>
        <li><b>Progetti fedeli:</b> Un progetto ora salva le sue impostazioni di disegno e si apre come l'hai salvato.</li>
        <li><b>Maschere:</b> Le parti cancellate di una maschera ora seguono il loro incrocio, e Modifica Maschera funziona in ogni modalità.</li>
        <li><b>Duplica Gruppo:</b> La copia ora mantiene i piani, l'ordine di sovrapposizione e tutte le proprietà dei livelli.</li>
        <li><b>Correzioni:</b> Le estremità dei trefoli non si ripiegano più con un'alta Influenza Punto di Controllo, e le ombre vicino alle maschere sono più precise.</li>
    </ul>
    <hr>
    <!-- Spanish -->
    <h2 dir="ltr">Bienvenido a OpenStrandStudio 2.1</h2>
    <p>Este asistente instalará OpenStrandStudio en su equipo.</p>
    <p>Novedades de la versión 2.1:</p>
    <ul>
        <li><b>Niveles:</b> Con Nuevo Nivel colocas los cordones en niveles. Una máscara nunca corta un cordón de un nivel más alto. La nueva página Niveles y máscaras de la Configuración muestra cuándo necesitas uno.</li>
        <li><b>Estirar grupo:</b> Aprieta los cordones de un grupo como un nudo real. Cada cruce conserva lo que va arriba y lo que va abajo.</li>
        <li><b>Página de Ejemplos más grande:</b> 139 diseños con imagen, que encuentras por cualquiera de sus nombres. Muchos nudos traen sus pasos para atarlos.</li>
        <li><b>Pestañas:</b> Las pestañas ahora caben en la barra, se desplazan cuando hay muchas y se reordenan arrastrándolas. Puedes guardar varias pestañas juntas en un solo archivo.</li>
        <li><b>Agente OpenStrand:</b> Describe un diseño y el agente lo dibuja por ti, o dibuja un nudo paso a paso. Elige un modelo y añade tu clave en la Configuración, en Modelos.</li>
        <li><b>Sonidos de la interfaz:</b> Botones, menús, pestañas y modos reproducen ahora sonidos cortos. Ajústalos o apágalos en Configuración General.</li>
        <li><b>Modo Rotar:</b> Unos triángulos marcan los extremos que puedes girar, y un dial muestra cuánto has girado.</li>
        <li><b>Proyectos fieles:</b> Un proyecto guarda ahora sus ajustes de dibujo y se abre tal como lo guardaste.</li>
        <li><b>Máscaras:</b> Las partes borradas de una máscara ahora se mueven con su cruce, y Editar Máscara funciona en todos los modos.</li>
        <li><b>Duplicar Grupo:</b> La copia conserva ahora sus niveles, el orden de apilado y todas las propiedades de las capas.</li>
        <li><b>Correcciones:</b> Los extremos de los cordones ya no se doblan con una Influencia del Punto de Control alta, y las sombras junto a las máscaras son más precisas.</li>
    </ul>
    <hr>
    <!-- Portuguese -->
    <h2 dir="ltr">Bem-vindo ao OpenStrandStudio 2.1</h2>
    <p>Este assistente instalará o OpenStrandStudio no seu computador.</p>
    <p>Novidades da versão 2.1:</p>
    <ul>
        <li><b>Níveis:</b> Com Novo Nível, as mechas ficam em níveis. Uma máscara nunca corta uma mecha de um nível mais alto. A nova página Níveis e máscaras nas Configurações mostra quando usar um.</li>
        <li><b>Esticar grupo:</b> Aperte as mechas de um grupo como um nó de verdade. Cada cruzamento mantém o que fica por cima e por baixo.</li>
        <li><b>Página de Exemplos maior:</b> 139 desenhos com imagem, encontrados por qualquer um dos seus nomes. Muitos nós vêm com os passos para atá-los.</li>
        <li><b>Abas:</b> As abas agora cabem na barra, rolam quando são muitas e podem ser arrastadas para mudar a ordem. Várias abas podem ser salvas juntas num só arquivo.</li>
        <li><b>Agente OpenStrand:</b> Descreva um desenho e o agente o desenha para você, ou desenha um nó passo a passo. Escolha um modelo e adicione a sua chave nas Configurações, em Modelos.</li>
        <li><b>Sons da interface:</b> Botões, menus, abas e modos tocam agora sons curtos. Ajuste-os ou desligue-os em Configurações Gerais.</li>
        <li><b>Modo Girar:</b> Triângulos marcam as pontas que pode girar, e um mostrador mostra quanto já girou.</li>
        <li><b>Projetos fiéis:</b> Um projeto agora salva as suas configurações de desenho e abre como foi salvo.</li>
        <li><b>Máscaras:</b> As partes apagadas de uma máscara agora acompanham o seu cruzamento, e Editar Máscara funciona em todos os modos.</li>
        <li><b>Duplicar Grupo:</b> A cópia agora mantém os níveis, a ordem de empilhamento e todas as propriedades das camadas.</li>
        <li><b>Correções:</b> As pontas das mechas já não se dobram com uma Influência do Ponto de Controle alta, e as sombras junto às máscaras estão mais precisas.</li>
    </ul>
    <hr>
    <!-- Hebrew -->
    <div dir="rtl">
    <h2>&#x05D1;&#x05E8;&#x05D5;&#x05DB;&#x05D9;&#x05DD; &#x05D4;&#x05D1;&#x05D0;&#x05D9;&#x05DD; &#x05DC;-OpenStrandStudio 2.1</h2>
    <p>&#x05D0;&#x05E9;&#x05E3; &#x05D6;&#x05D4; &#x05D9;&#x05EA;&#x05E7;&#x05D9;&#x05DF; &#x05D0;&#x05EA; OpenStrandStudio &#x05D1;&#x05DE;&#x05D7;&#x05E9;&#x05D1; &#x05E9;&#x05DC;&#x05DA;.</p>
    <p>&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9; &#x05D1;&#x05D2;&#x05E8;&#x05E1;&#x05D4; 2.1:</p>
    <ul>
        <li><b>&#x05E8;&#x05DE;&#x05D5;&#x05EA;:</b> &#x05E2;&#x05DD; &#x05F4;&#x05E8;&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9;&#x05D4;&#x05F4; &#x05DE;&#x05E0;&#x05D9;&#x05D7;&#x05D9;&#x05DD; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05D1;&#x05E8;&#x05DE;&#x05D5;&#x05EA;. &#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D0;&#x05E3; &#x05E4;&#x05E2;&#x05DD; &#x05DC;&#x05D0; &#x05D7;&#x05D5;&#x05EA;&#x05DB;&#x05EA; &#x05D7;&#x05D5;&#x05D8; &#x05E9;&#x05E0;&#x05DE;&#x05E6;&#x05D0; &#x05D1;&#x05E8;&#x05DE;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4; &#x05D9;&#x05D5;&#x05EA;&#x05E8;. &#x05D4;&#x05D3;&#x05E3; &#x05D4;&#x05D7;&#x05D3;&#x05E9; &#x05F4;&#x05E8;&#x05DE;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;&#x05F4; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DE;&#x05EA;&#x05D9; &#x05E6;&#x05E8;&#x05D9;&#x05DA; &#x05E8;&#x05DE;&#x05D4;.</li>
        <li><b>&#x05DE;&#x05EA;&#x05D9;&#x05D7;&#x05EA; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05DE;&#x05D5;&#x05EA;&#x05D7;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4; &#x05DB;&#x05DE;&#x05D5; &#x05E7;&#x05E9;&#x05E8; &#x05D0;&#x05DE;&#x05D9;&#x05EA;&#x05D9;. &#x05DB;&#x05DC; &#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05EA; &#x05E2;&#x05DC; &#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05E2;&#x05DC; &#x05D5;&#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05EA;&#x05D7;&#x05EA;.</li>
        <li><b>&#x05D3;&#x05E3; &#x05D3;&#x05D5;&#x05D2;&#x05DE;&#x05D0;&#x05D5;&#x05EA; &#x05D2;&#x05D3;&#x05D5;&#x05DC; &#x05D9;&#x05D5;&#x05EA;&#x05E8;:</b> 139 &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1;&#x05D9;&#x05DD; &#x05E2;&#x05DD; &#x05EA;&#x05DE;&#x05D5;&#x05E0;&#x05D4;, &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05DE;&#x05E6;&#x05D5;&#x05D0; &#x05D1;&#x05DB;&#x05DC; &#x05D0;&#x05D7;&#x05D3; &#x05DE;&#x05D4;&#x05E9;&#x05DE;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;. &#x05DC;&#x05E7;&#x05E9;&#x05E8;&#x05D9;&#x05DD; &#x05E8;&#x05D1;&#x05D9;&#x05DD; &#x05D9;&#x05E9; &#x05D2;&#x05DD; &#x05E9;&#x05DC;&#x05D1;&#x05D9; &#x05E7;&#x05E9;&#x05D9;&#x05E8;&#x05D4;.</li>
        <li><b>&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA;:</b> &#x05D4;&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05E0;&#x05DB;&#x05E0;&#x05E1;&#x05D5;&#x05EA; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D1;&#x05E1;&#x05E8;&#x05D2;&#x05DC;, &#x05E0;&#x05D2;&#x05DC;&#x05DC;&#x05D5;&#x05EA; &#x05DB;&#x05E9;&#x05D9;&#x05E9; &#x05D4;&#x05E8;&#x05D1;&#x05D4;, &#x05D5;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05D2;&#x05E8;&#x05D5;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05DF; &#x05DB;&#x05D3;&#x05D9; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05EA; &#x05D4;&#x05E1;&#x05D3;&#x05E8;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05DE;&#x05D5;&#x05E8; &#x05DB;&#x05DE;&#x05D4; &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D9;&#x05D7;&#x05D3; &#x05D1;&#x05E7;&#x05D5;&#x05D1;&#x05E5; &#x05D0;&#x05D7;&#x05D3;.</li>
        <li><b>&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05E9;&#x05DC; OpenStrand:</b> &#x05DE;&#x05EA;&#x05D0;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1; &#x05D5;&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05D5; &#x05D1;&#x05E9;&#x05D1;&#x05D9;&#x05DC;&#x05DB;&#x05DD;, &#x05D0;&#x05D5; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05E7;&#x05E9;&#x05E8; &#x05E9;&#x05DC;&#x05D1; &#x05D0;&#x05D7;&#x05E8; &#x05E9;&#x05DC;&#x05D1;. &#x05D1;&#x05D5;&#x05D7;&#x05E8;&#x05D9;&#x05DD; &#x05DE;&#x05D5;&#x05D3;&#x05DC; &#x05D5;&#x05DE;&#x05D5;&#x05E1;&#x05D9;&#x05E4;&#x05D9;&#x05DD; &#x05DE;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA;, &#x05EA;&#x05D7;&#x05EA; &#x05F4;&#x05DE;&#x05D5;&#x05D3;&#x05DC;&#x05D9;&#x05DD;&#x05F4;.</li>
        <li><b>&#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9; &#x05DE;&#x05DE;&#x05E9;&#x05E7;:</b> &#x05DB;&#x05E4;&#x05EA;&#x05D5;&#x05E8;&#x05D9;&#x05DD;, &#x05EA;&#x05E4;&#x05E8;&#x05D9;&#x05D8;&#x05D9;&#x05DD;, &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E6;&#x05D1;&#x05D9;&#x05DD; &#x05DE;&#x05E9;&#x05DE;&#x05D9;&#x05E2;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9;&#x05DD; &#x05E7;&#x05E6;&#x05E8;&#x05D9;&#x05DD;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05D5; &#x05DC;&#x05DB;&#x05D1;&#x05D5;&#x05EA; &#x05D0;&#x05D5;&#x05EA;&#x05DD; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05DB;&#x05DC;&#x05DC;&#x05D9;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05DE;&#x05E6;&#x05D1; &#x05E1;&#x05D9;&#x05D1;&#x05D5;&#x05D1;:</b> &#x05DE;&#x05E9;&#x05D5;&#x05DC;&#x05E9;&#x05D9;&#x05DD; &#x05DE;&#x05E1;&#x05DE;&#x05E0;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E1;&#x05D5;&#x05D1;&#x05D1;, &#x05D5;&#x05D7;&#x05D5;&#x05D2;&#x05D4; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DB;&#x05DE;&#x05D4; &#x05E1;&#x05D5;&#x05D1;&#x05D1;&#x05EA;&#x05DD;.</li>
        <li><b>&#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05DC; &#x05D4;&#x05DE;&#x05E8;&#x05D0;&#x05D4;:</b> &#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D0;&#x05EA; &#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05E6;&#x05D9;&#x05D5;&#x05E8; &#x05E9;&#x05DC;&#x05D5; &#x05D5;&#x05E0;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D3;&#x05D9;&#x05D5;&#x05E7; &#x05DB;&#x05E4;&#x05D9; &#x05E9;&#x05E9;&#x05DE;&#x05E8;&#x05EA;&#x05DD; &#x05D0;&#x05D5;&#x05EA;&#x05D5;.</li>
        <li><b>&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;:</b> &#x05D7;&#x05DC;&#x05E7;&#x05D9;&#x05DD; &#x05E9;&#x05E0;&#x05DE;&#x05D7;&#x05E7;&#x05D5; &#x05DE;&#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D6;&#x05D6;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DD; &#x05D4;&#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;, &#x05D5;&#x05F4;&#x05E2;&#x05E8;&#x05D5;&#x05DA; &#x05DE;&#x05E1;&#x05DB;&#x05D4;&#x05F4; &#x05E2;&#x05D5;&#x05D1;&#x05D3; &#x05D1;&#x05DB;&#x05DC; &#x05DE;&#x05E6;&#x05D1;.</li>
        <li><b>&#x05E9;&#x05DB;&#x05E4;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05D4;&#x05E2;&#x05D5;&#x05EA;&#x05E7; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DC; &#x05D4;&#x05E8;&#x05DE;&#x05D5;&#x05EA;, &#x05E2;&#x05DC; &#x05E1;&#x05D3;&#x05E8; &#x05D4;&#x05E2;&#x05E8;&#x05D9;&#x05DE;&#x05D4; &#x05D5;&#x05E2;&#x05DC; &#x05DB;&#x05DC; &#x05DE;&#x05D0;&#x05E4;&#x05D9;&#x05D9;&#x05E0;&#x05D9; &#x05D4;&#x05E9;&#x05DB;&#x05D1;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05EA;&#x05D9;&#x05E7;&#x05D5;&#x05E0;&#x05D9;&#x05DD;:</b> &#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05DC; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05DB;&#x05D1;&#x05E8; &#x05DC;&#x05D0; &#x05DE;&#x05EA;&#x05E7;&#x05E4;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D0;&#x05D7;&#x05D5;&#x05E8; &#x05DB;&#x05E9;&#x05D4;&#x05E9;&#x05E4;&#x05E2;&#x05EA; &#x05E0;&#x05E7;&#x05D5;&#x05D3;&#x05EA; &#x05D4;&#x05D1;&#x05E7;&#x05E8;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4;, &#x05D5;&#x05D4;&#x05E6;&#x05DC;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D9;&#x05D3; &#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA; &#x05DE;&#x05D3;&#x05D5;&#x05D9;&#x05E7;&#x05D9;&#x05DD; &#x05D9;&#x05D5;&#x05EA;&#x05E8;.</li>
    </ul>
    </div>
    <hr>
    <!-- Russian -->
    <h2 dir="ltr">Добро пожаловать в OpenStrandStudio 2.1</h2>
    <p>Эта программа установит OpenStrandStudio на ваш компьютер. Вы пройдёте все необходимые шаги установки.</p>
    <p>Что нового в версии 2.1:</p>
    <ul>
        <li><b>Уровни:</b> Кнопкой «Новый уровень» пряди раскладываются по уровням. Маска никогда не режет прядь на более высоком уровне. Новая страница «Уровни и маски» в настройках показывает, когда нужен уровень.</li>
        <li><b>Затянуть группу:</b> Затяните пряди группы, как настоящий узел. Каждое пересечение сохраняет, что сверху и что снизу.</li>
        <li><b>Больше примеров:</b> 139 узоров с картинками, которые находятся по любому их названию. У многих узлов есть шаги завязывания.</li>
        <li><b>Вкладки:</b> Вкладки теперь помещаются на панели, прокручиваются, когда их много, и переставляются перетаскиванием. Несколько вкладок можно сохранить вместе в одном файле.</li>
        <li><b>Агент OpenStrand:</b> Опишите узор, и агент нарисует его за вас или нарисует узел шаг за шагом. Выберите модель и добавьте ключ в настройках, в разделе «Модели».</li>
        <li><b>Звуки интерфейса:</b> Кнопки, меню, вкладки и режимы теперь издают короткие звуки. Настроить или выключить их можно в общих настройках.</li>
        <li><b>Режим «Вращать»:</b> Треугольники отмечают концы, которые можно повернуть, а шкала показывает, на сколько вы повернули.</li>
        <li><b>Проекты сохраняют вид:</b> Проект теперь сохраняет свои настройки рисования и открывается таким, каким вы его сохранили.</li>
        <li><b>Маски:</b> Стёртые части маски теперь двигаются вместе со своим пересечением, а «Изменить маску» работает в любом режиме.</li>
        <li><b>Дублировать группу:</b> Копия теперь сохраняет уровни, порядок наложения и все свойства слоёв.</li>
        <li><b>Исправления:</b> Концы прядей больше не загибаются назад при сильном влиянии контрольных точек, а тени рядом с масками стали точнее.</li>
    </ul>
    <hr>
    <!-- Finnish -->
    <h2 dir="ltr">Tervetuloa OpenStrandStudio 2.1 -ohjelmaan</h2>
    <p>Tämä asentaa OpenStrandStudion tietokoneellesi. Sinut opastetaan asennuksen vaiheiden läpi.</p>
    <p>Mitä uutta versiossa 2.1:</p>
    <ul>
        <li><b>Kerrokset:</b> Uusi kerros -painikkeella säikeet sijoitetaan kerroksiin. Maski ei koskaan leikkaa ylemmän kerroksen säiettä. Asetusten uusi Kerrokset ja maskit -sivu näyttää, milloin kerros tarvitaan.</li>
        <li><b>Kiristä ryhmä:</b> Kiristä ryhmän säikeet kuin oikea solmu. Jokainen risteys säilyttää sen, mikä on päällä ja mikä alla.</li>
        <li><b>Laajempi esimerkkisivu:</b> 139 kuviota kuvineen, ja ne löytyvät millä tahansa nimellään. Monessa solmussa on mukana sitomisen vaiheet.</li>
        <li><b>Välilehdet:</b> Välilehdet mahtuvat nyt palkkiin, vierivät kun niitä on paljon, ja niiden järjestystä voi muuttaa vetämällä. Useita välilehtiä voi tallentaa yhdessä samaan tiedostoon.</li>
        <li><b>OpenStrand-agentti:</b> Kuvaile kuvio, niin agentti piirtää sen puolestasi tai piirtää solmun vaihe vaiheelta. Valitse malli ja lisää avaimesi asetuksissa, kohdassa Mallit.</li>
        <li><b>Käyttöliittymän äänet:</b> Painikkeet, valikot, välilehdet ja tilat soittavat nyt lyhyitä ääniä. Säädä tai mykistä ne Yleisissä asetuksissa.</li>
        <li><b>Kierrä-tila:</b> Kolmiot merkitsevät päät, joita voit kiertää, ja asteikko näyttää, kuinka paljon olet kiertänyt.</li>
        <li><b>Projektit säilyttävät ulkoasunsa:</b> Projekti tallentaa nyt piirtoasetuksensa ja aukeaa sellaisena kuin sen tallensit.</li>
        <li><b>Maskit:</b> Maskista pyyhityt kohdat liikkuvat nyt risteyksensä mukana, ja Muokkaa maskia toimii kaikissa tiloissa.</li>
        <li><b>Monista ryhmä:</b> Kopio säilyttää nyt kerroksensa, pinoamisjärjestyksen ja kaikki tasojen ominaisuudet.</li>
        <li><b>Korjaukset:</b> Säikeiden päät eivät enää taitu takaisin, kun ohjauspisteen vaikutus on suuri, ja varjot maskien vieressä ovat tarkempia.</li>
    </ul>
    <hr>
    <!-- Swedish -->
    <h2 dir="ltr">Välkommen till OpenStrandStudio 2.1</h2>
    <p>Detta installerar OpenStrandStudio på din dator. Du guidas genom stegen som behövs för att installera programmet.</p>
    <p>Nyheter i version 2.1:</p>
    <ul>
        <li><b>Nivåer:</b> Med Ny nivå lägger du strängar på nivåer. En mask skär aldrig en sträng på en högre nivå. Den nya sidan Nivåer och masker i Inställningar visar när du behöver en.</li>
        <li><b>Sträck gruppen:</b> Dra åt en grupps strängar som en riktig knut. Varje korsning behåller vad som ligger över och under.</li>
        <li><b>Större exempelsida:</b> 139 mönster med bild, som du hittar under vilket av deras namn som helst. Många knutar har med stegen för att knyta dem.</li>
        <li><b>Flikar:</b> Flikarna får nu plats i fältet, rullar när de är många och kan dras till en ny ordning. Flera flikar kan sparas tillsammans i en fil.</li>
        <li><b>OpenStrand-agenten:</b> Beskriv ett mönster så ritar agenten det åt dig, eller ritar en knut steg för steg. Välj en modell och lägg till din nyckel i Inställningar, under Modeller.</li>
        <li><b>Gränssnittsljud:</b> Knappar, menyer, flikar och lägen spelar nu korta ljud. Ändra eller stäng av dem i Allmänna inställningar.</li>
        <li><b>Läget Rotera:</b> Trianglar markerar ändarna du kan rotera, och en skala visar hur långt du har vridit.</li>
        <li><b>Projekt behåller sitt utseende:</b> Ett projekt sparar nu sina ritinställningar och öppnas som du sparade det.</li>
        <li><b>Masker:</b> Raderade delar av en mask följer nu med sin korsning, och Redigera mask fungerar i alla lägen.</li>
        <li><b>Duplicera grupp:</b> Kopian behåller nu sina nivåer, staplingsordningen och alla lagrens egenskaper.</li>
        <li><b>Åtgärdade fel:</b> Strängändar viker sig inte längre tillbaka vid högt inflytande för kontrollpunkterna, och skuggor intill masker är mer exakta.</li>
    </ul>
    <hr>
    <!-- Japanese -->
    <h2 dir="ltr">OpenStrandStudio 2.1 へようこそ</h2>
    <p>このプログラムは OpenStrandStudio をお使いのコンピューターにインストールします。インストールに必要な手順を順に案内します。</p>
    <p>バージョン 2.1 の新機能:</p>
    <ul>
        <li><b>レベル:</b> 「新しいレベル」でストランドをレベルに分けられます。マスクが上のレベルのストランドを切ることはありません。設定の新しい「レベルとマスク」ページで、レベルが必要な場面を説明しています。</li>
        <li><b>グループを引き締める:</b> グループのストランドを本物の結び目のように引き締めます。どの交差も上下の順番を保ちます。</li>
        <li><b>サンプルページの拡充:</b> 画像付きの 139 のデザインを、どの呼び名でも検索できます。多くの結び目には結び方の手順も付いています。</li>
        <li><b>タブ:</b> タブがバーに収まり、多いときはスクロールでき、ドラッグで並べ替えられます。複数のタブを 1 つのファイルにまとめて保存できます。</li>
        <li><b>OpenStrand エージェント:</b> デザインを説明すると、エージェントが描いてくれます。結び目を手順ごとに描くこともできます。設定の「モデル」でモデルを選び、キーを追加してください。</li>
        <li><b>インターフェース音:</b> ボタン、メニュー、タブ、モードで短い音が鳴るようになりました。一般設定で変更やオフができます。</li>
        <li><b>回転モード:</b> 回転できる端に三角形が表示され、ダイヤルで回した角度がわかります。</li>
        <li><b>見た目を保つプロジェクト:</b> プロジェクトに描画設定が保存され、保存したときと同じ見た目で開きます。</li>
        <li><b>マスク:</b> マスクの消した部分が交差と一緒に動くようになり、「マスクを編集」がどのモードでも使えます。</li>
        <li><b>グループを複製:</b> コピーがレベル、重ね順、すべてのレイヤーのプロパティを保つようになりました。</li>
        <li><b>修正:</b> 制御点の影響を強くしてもストランドの端が折り返さなくなり、マスク付近の影がより正確になりました。</li>
    </ul>
    <hr>
    <!-- Chinese -->
    <h2 dir="ltr">欢迎使用 OpenStrandStudio 2.1</h2>
    <p>本程序将在您的计算机上安装 OpenStrandStudio。安装向导将引导您完成必要的步骤。</p>
    <p>版本 2.1 的新功能:</p>
    <ul>
        <li><b>层级:</b> 用“新建层级”把绳股放到不同层级上。遮罩永远不会切断更高层级上的绳股。设置中新增的“层级与遮罩”页面说明何时需要层级。</li>
        <li><b>拉紧组:</b> 像拉紧真正的绳结一样拉紧一个组的绳股。每个交叉点都保持原来的上下关系。</li>
        <li><b>更大的示例页面:</b> 139 个带图片的设计，可以用任何名称搜索。许多绳结还附有打结步骤。</li>
        <li><b>标签页:</b> 标签页现在会适应标签栏，过多时可以滚动，并可拖动调整顺序。多个标签页可以一起保存到一个文件中。</li>
        <li><b>OpenStrand 智能体:</b> 描述一个设计，智能体就会为你画出来，也可以一步一步画出一个绳结。在设置的“模型”中选择模型并添加你的密钥。</li>
        <li><b>界面音效:</b> 按钮、菜单、标签页和模式现在都会播放简短的音效。可以在常规设置中调整或关闭。</li>
        <li><b>旋转模式:</b> 三角形标出可以旋转的端点，表盘显示你转了多少。</li>
        <li><b>项目保持原样:</b> 项目现在会保存自己的绘图设置，打开时与保存时一模一样。</li>
        <li><b>遮罩:</b> 遮罩中擦除的部分现在会随交叉点一起移动，“编辑遮罩”在任何模式下都能使用。</li>
        <li><b>复制组:</b> 副本现在会保留层级、堆叠顺序和所有图层属性。</li>
        <li><b>修复:</b> 控制点影响力较高时绳股端点不再向回折叠，遮罩附近的阴影也更准确。</li>
    </ul>
</body>
</html>
EOF

# Create welcome.html  (welcome German + localized sections). Template with #todo placeholders.
cat > "$RESOURCES_DIR/de.lproj/welcome.html" << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
</head>
<body>
    <!-- German -->
    <h2 dir="ltr">Willkommen bei OpenStrandStudio 2.1</h2>
    <p>Dies installiert OpenStrandStudio auf Ihrem Computer. Sie werden durch die notwendigen Schritte geführt.</p>
    <p>Neu in Version 2.1:</p>
    <ul>
        <li><b>Stufen:</b> Mit Neue Stufe legen Sie Stränge auf Stufen. Eine Maske schneidet nie einen Strang auf einer höheren Stufe. Die neue Seite Stufen &amp; Masken in den Einstellungen zeigt, wann Sie eine brauchen.</li>
        <li><b>Gruppe straffen:</b> Ziehen Sie die Stränge einer Gruppe fest wie einen echten Knoten. Jede Kreuzung behält ihr Oben und Unten.</li>
        <li><b>Größere Beispielseite:</b> 139 Entwürfe mit Bild, auffindbar unter jedem ihrer Namen. Viele Knoten kommen mit ihren Knüpfschritten.</li>
        <li><b>Tabs:</b> Tabs passen jetzt in die Leiste, scrollen, wenn es viele sind, und lassen sich durch Ziehen neu ordnen. Mehrere Tabs lassen sich zusammen in einer Datei speichern.</li>
        <li><b>OpenStrand-Agent:</b> Beschreiben Sie einen Entwurf, und der Agent zeichnet ihn für Sie oder zeichnet einen Knoten Schritt für Schritt. Wählen Sie ein Modell und tragen Sie Ihren Schlüssel in den Einstellungen unter Modelle ein.</li>
        <li><b>Oberflächenklänge:</b> Schaltflächen, Menüs, Tabs und Modi spielen jetzt kurze Klänge. In den Einstellungen können Sie sie ändern oder ausschalten.</li>
        <li><b>Modus Drehen:</b> Dreiecke markieren die Enden, die Sie drehen können, und eine Skala zeigt, wie weit Sie gedreht haben.</li>
        <li><b>Projekte behalten ihr Aussehen:</b> Ein Projekt speichert jetzt seine Zeicheneinstellungen und öffnet sich so, wie Sie es gespeichert haben.</li>
        <li><b>Masken:</b> Radierte Stellen einer Maske bewegen sich jetzt mit ihrer Kreuzung, und Maske bearbeiten funktioniert in jedem Modus.</li>
        <li><b>Gruppe duplizieren:</b> Die Kopie behält jetzt ihre Stufen, die Stapelreihenfolge und alle Ebeneneigenschaften.</li>
        <li><b>Fehlerbehebungen:</b> Strangenden klappen bei hohem Kontrollpunkt-Einfluss nicht mehr zurück, und Schatten neben Masken sind genauer.</li>
    </ul>
    <hr>
    <!-- English -->
    <h2 dir="ltr">Welcome to OpenStrandStudio 2.1</h2>
    <p>This will install OpenStrandStudio on your computer. You will be guided through the steps necessary to install this software.</p>
    <p>What's New in Version 2.1:</p>
    <ul>
        <li><b>Levels:</b> Put strands on levels with New Level. A mask never cuts a strand on a higher level. The new Levels &amp; Masks page in Settings shows when you need one.</li>
        <li><b>Stretch Group:</b> Pull a group's strands tight like a real knot. Every crossing keeps its over and under.</li>
        <li><b>Bigger Samples Page:</b> 139 designs with pictures, found by any of their names. Many knots come with their tying steps.</li>
        <li><b>Tabs:</b> Tabs now fit the bar, scroll when there are many and can be dragged into a new order. Several tabs can be saved together in one file.</li>
        <li><b>OpenStrand Agent:</b> Describe a design and the agent draws it for you, or draws a knot step by step. Choose a model and add your key in Settings, under Models.</li>
        <li><b>Interface Sounds:</b> Buttons, menus, tabs and modes now play short sounds. Change them or turn them off in General Settings.</li>
        <li><b>Rotate Mode:</b> Triangles mark the ends you can rotate, and a dial shows how far you have turned.</li>
        <li><b>Projects Keep Their Look:</b> A project now saves its drawing settings, so it opens the way you saved it.</li>
        <li><b>Masks:</b> Erased parts of a mask now move with their crossing, and Edit Mask works in every mode.</li>
        <li><b>Duplicate Group:</b> The copy now keeps its levels, stacking order and every layer property.</li>
        <li><b>Fixes:</b> Strand ends no longer fold back at a high Control Point Influence, and shadows next to masks are more accurate.</li>
    </ul>
    <hr>
    <!-- French -->
    <h2 dir="ltr">Bienvenue dans OpenStrandStudio 2.1</h2>
    <p>Ceci va installer OpenStrandStudio sur votre ordinateur. Vous serez guidé à travers les étapes nécessaires.</p>
    <p>Nouveautés de la version 2.1 :</p>
    <ul>
        <li><b>Niveaux:</b> Placez les brins sur des niveaux avec Nouv. Niveau. Un masque ne coupe jamais un brin d'un niveau plus haut. La nouvelle page Niveaux et masques des Paramètres montre quand en ajouter un.</li>
        <li><b>Étirer le groupe:</b> Serrez les brins d'un groupe comme un vrai nœud. Chaque croisement garde son dessus et son dessous.</li>
        <li><b>Page Exemples agrandie:</b> 139 motifs avec image, trouvés par n'importe lequel de leurs noms. Beaucoup de nœuds viennent avec leurs étapes.</li>
        <li><b>Onglets:</b> Les onglets tiennent dans la barre, défilent quand ils sont nombreux et se réordonnent par glisser. Plusieurs onglets peuvent être enregistrés ensemble dans un seul fichier.</li>
        <li><b>Agent OpenStrand:</b> Décrivez un motif et l'agent le dessine pour vous, ou dessine un nœud étape par étape. Choisissez un modèle et ajoutez votre clé dans les Paramètres, sous Modèles.</li>
        <li><b>Sons de l'interface:</b> Boutons, menus, onglets et modes jouent maintenant de courts sons. Réglez-les ou coupez-les dans les Paramètres généraux.</li>
        <li><b>Mode Pivoter:</b> Des triangles marquent les extrémités que vous pouvez faire pivoter, et un cadran montre de combien vous avez tourné.</li>
        <li><b>Des projets fidèles:</b> Un projet enregistre maintenant ses réglages de dessin et s'ouvre tel que vous l'avez enregistré.</li>
        <li><b>Masques:</b> Les parties effacées d'un masque suivent maintenant leur croisement, et Éditer Masque fonctionne dans tous les modes.</li>
        <li><b>Dupliquer Groupe:</b> La copie garde maintenant ses niveaux, l'ordre d'empilement et toutes les propriétés des couches.</li>
        <li><b>Corrections:</b> Les extrémités des brins ne se replient plus avec une forte Influence du Point de Contrôle, et les ombres près des masques sont plus justes.</li>
    </ul>
    <hr>
    <!-- Italian -->
    <h2 dir="ltr">Benvenuto in OpenStrandStudio 2.1</h2>
    <p>Questa procedura installerà OpenStrandStudio sul tuo computer.</p>
    <p>Novità della versione 2.1:</p>
    <ul>
        <li><b>Piani:</b> Con Nuovo Piano metti i trefoli su piani diversi. Una maschera non taglia mai un trefolo di un piano più alto. La nuova pagina Piani e maschere nelle Impostazioni mostra quando ne serve uno.</li>
        <li><b>Tendi gruppo:</b> Stringi i trefoli di un gruppo come un vero nodo. Ogni incrocio mantiene il suo sopra e sotto.</li>
        <li><b>Pagina Esempi più grande:</b> 139 disegni con immagine, che trovi con qualsiasi loro nome. Molti nodi hanno i passaggi per farli.</li>
        <li><b>Schede:</b> Le schede ora stanno nella barra, scorrono quando sono tante e si riordinano trascinandole. Più schede si possono salvare insieme in un solo file.</li>
        <li><b>Agente OpenStrand:</b> Descrivi un disegno e l'agente lo disegna per te, o disegna un nodo passo per passo. Scegli un modello e aggiungi la tua chiave nelle Impostazioni, alla voce Modelli.</li>
        <li><b>Suoni dell'interfaccia:</b> Pulsanti, menu, schede e modalità ora riproducono brevi suoni. Regolali o disattivali in Impostazioni Generali.</li>
        <li><b>Modalità Ruota:</b> Dei triangoli segnano le estremità che puoi ruotare, e un quadrante mostra di quanto hai girato.</li>
        <li><b>Progetti fedeli:</b> Un progetto ora salva le sue impostazioni di disegno e si apre come l'hai salvato.</li>
        <li><b>Maschere:</b> Le parti cancellate di una maschera ora seguono il loro incrocio, e Modifica Maschera funziona in ogni modalità.</li>
        <li><b>Duplica Gruppo:</b> La copia ora mantiene i piani, l'ordine di sovrapposizione e tutte le proprietà dei livelli.</li>
        <li><b>Correzioni:</b> Le estremità dei trefoli non si ripiegano più con un'alta Influenza Punto di Controllo, e le ombre vicino alle maschere sono più precise.</li>
    </ul>
    <hr>
    <!-- Spanish -->
    <h2 dir="ltr">Bienvenido a OpenStrandStudio 2.1</h2>
    <p>Este asistente instalará OpenStrandStudio en su equipo.</p>
    <p>Novedades de la versión 2.1:</p>
    <ul>
        <li><b>Niveles:</b> Con Nuevo Nivel colocas los cordones en niveles. Una máscara nunca corta un cordón de un nivel más alto. La nueva página Niveles y máscaras de la Configuración muestra cuándo necesitas uno.</li>
        <li><b>Estirar grupo:</b> Aprieta los cordones de un grupo como un nudo real. Cada cruce conserva lo que va arriba y lo que va abajo.</li>
        <li><b>Página de Ejemplos más grande:</b> 139 diseños con imagen, que encuentras por cualquiera de sus nombres. Muchos nudos traen sus pasos para atarlos.</li>
        <li><b>Pestañas:</b> Las pestañas ahora caben en la barra, se desplazan cuando hay muchas y se reordenan arrastrándolas. Puedes guardar varias pestañas juntas en un solo archivo.</li>
        <li><b>Agente OpenStrand:</b> Describe un diseño y el agente lo dibuja por ti, o dibuja un nudo paso a paso. Elige un modelo y añade tu clave en la Configuración, en Modelos.</li>
        <li><b>Sonidos de la interfaz:</b> Botones, menús, pestañas y modos reproducen ahora sonidos cortos. Ajústalos o apágalos en Configuración General.</li>
        <li><b>Modo Rotar:</b> Unos triángulos marcan los extremos que puedes girar, y un dial muestra cuánto has girado.</li>
        <li><b>Proyectos fieles:</b> Un proyecto guarda ahora sus ajustes de dibujo y se abre tal como lo guardaste.</li>
        <li><b>Máscaras:</b> Las partes borradas de una máscara ahora se mueven con su cruce, y Editar Máscara funciona en todos los modos.</li>
        <li><b>Duplicar Grupo:</b> La copia conserva ahora sus niveles, el orden de apilado y todas las propiedades de las capas.</li>
        <li><b>Correcciones:</b> Los extremos de los cordones ya no se doblan con una Influencia del Punto de Control alta, y las sombras junto a las máscaras son más precisas.</li>
    </ul>
    <hr>
    <!-- Portuguese -->
    <h2 dir="ltr">Bem-vindo ao OpenStrandStudio 2.1</h2>
    <p>Este assistente instalará o OpenStrandStudio no seu computador.</p>
    <p>Novidades da versão 2.1:</p>
    <ul>
        <li><b>Níveis:</b> Com Novo Nível, as mechas ficam em níveis. Uma máscara nunca corta uma mecha de um nível mais alto. A nova página Níveis e máscaras nas Configurações mostra quando usar um.</li>
        <li><b>Esticar grupo:</b> Aperte as mechas de um grupo como um nó de verdade. Cada cruzamento mantém o que fica por cima e por baixo.</li>
        <li><b>Página de Exemplos maior:</b> 139 desenhos com imagem, encontrados por qualquer um dos seus nomes. Muitos nós vêm com os passos para atá-los.</li>
        <li><b>Abas:</b> As abas agora cabem na barra, rolam quando são muitas e podem ser arrastadas para mudar a ordem. Várias abas podem ser salvas juntas num só arquivo.</li>
        <li><b>Agente OpenStrand:</b> Descreva um desenho e o agente o desenha para você, ou desenha um nó passo a passo. Escolha um modelo e adicione a sua chave nas Configurações, em Modelos.</li>
        <li><b>Sons da interface:</b> Botões, menus, abas e modos tocam agora sons curtos. Ajuste-os ou desligue-os em Configurações Gerais.</li>
        <li><b>Modo Girar:</b> Triângulos marcam as pontas que pode girar, e um mostrador mostra quanto já girou.</li>
        <li><b>Projetos fiéis:</b> Um projeto agora salva as suas configurações de desenho e abre como foi salvo.</li>
        <li><b>Máscaras:</b> As partes apagadas de uma máscara agora acompanham o seu cruzamento, e Editar Máscara funciona em todos os modos.</li>
        <li><b>Duplicar Grupo:</b> A cópia agora mantém os níveis, a ordem de empilhamento e todas as propriedades das camadas.</li>
        <li><b>Correções:</b> As pontas das mechas já não se dobram com uma Influência do Ponto de Controle alta, e as sombras junto às máscaras estão mais precisas.</li>
    </ul>
    <hr>
    <!-- Hebrew -->
    <div dir="rtl">
    <h2>&#x05D1;&#x05E8;&#x05D5;&#x05DB;&#x05D9;&#x05DD; &#x05D4;&#x05D1;&#x05D0;&#x05D9;&#x05DD; &#x05DC;-OpenStrandStudio 2.1</h2>
    <p>&#x05D0;&#x05E9;&#x05E3; &#x05D6;&#x05D4; &#x05D9;&#x05EA;&#x05E7;&#x05D9;&#x05DF; &#x05D0;&#x05EA; OpenStrandStudio &#x05D1;&#x05DE;&#x05D7;&#x05E9;&#x05D1; &#x05E9;&#x05DC;&#x05DA;.</p>
    <p>&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9; &#x05D1;&#x05D2;&#x05E8;&#x05E1;&#x05D4; 2.1:</p>
    <ul>
        <li><b>&#x05E8;&#x05DE;&#x05D5;&#x05EA;:</b> &#x05E2;&#x05DD; &#x05F4;&#x05E8;&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9;&#x05D4;&#x05F4; &#x05DE;&#x05E0;&#x05D9;&#x05D7;&#x05D9;&#x05DD; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05D1;&#x05E8;&#x05DE;&#x05D5;&#x05EA;. &#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D0;&#x05E3; &#x05E4;&#x05E2;&#x05DD; &#x05DC;&#x05D0; &#x05D7;&#x05D5;&#x05EA;&#x05DB;&#x05EA; &#x05D7;&#x05D5;&#x05D8; &#x05E9;&#x05E0;&#x05DE;&#x05E6;&#x05D0; &#x05D1;&#x05E8;&#x05DE;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4; &#x05D9;&#x05D5;&#x05EA;&#x05E8;. &#x05D4;&#x05D3;&#x05E3; &#x05D4;&#x05D7;&#x05D3;&#x05E9; &#x05F4;&#x05E8;&#x05DE;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;&#x05F4; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DE;&#x05EA;&#x05D9; &#x05E6;&#x05E8;&#x05D9;&#x05DA; &#x05E8;&#x05DE;&#x05D4;.</li>
        <li><b>&#x05DE;&#x05EA;&#x05D9;&#x05D7;&#x05EA; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05DE;&#x05D5;&#x05EA;&#x05D7;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4; &#x05DB;&#x05DE;&#x05D5; &#x05E7;&#x05E9;&#x05E8; &#x05D0;&#x05DE;&#x05D9;&#x05EA;&#x05D9;. &#x05DB;&#x05DC; &#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05EA; &#x05E2;&#x05DC; &#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05E2;&#x05DC; &#x05D5;&#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05EA;&#x05D7;&#x05EA;.</li>
        <li><b>&#x05D3;&#x05E3; &#x05D3;&#x05D5;&#x05D2;&#x05DE;&#x05D0;&#x05D5;&#x05EA; &#x05D2;&#x05D3;&#x05D5;&#x05DC; &#x05D9;&#x05D5;&#x05EA;&#x05E8;:</b> 139 &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1;&#x05D9;&#x05DD; &#x05E2;&#x05DD; &#x05EA;&#x05DE;&#x05D5;&#x05E0;&#x05D4;, &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05DE;&#x05E6;&#x05D5;&#x05D0; &#x05D1;&#x05DB;&#x05DC; &#x05D0;&#x05D7;&#x05D3; &#x05DE;&#x05D4;&#x05E9;&#x05DE;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;. &#x05DC;&#x05E7;&#x05E9;&#x05E8;&#x05D9;&#x05DD; &#x05E8;&#x05D1;&#x05D9;&#x05DD; &#x05D9;&#x05E9; &#x05D2;&#x05DD; &#x05E9;&#x05DC;&#x05D1;&#x05D9; &#x05E7;&#x05E9;&#x05D9;&#x05E8;&#x05D4;.</li>
        <li><b>&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA;:</b> &#x05D4;&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05E0;&#x05DB;&#x05E0;&#x05E1;&#x05D5;&#x05EA; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D1;&#x05E1;&#x05E8;&#x05D2;&#x05DC;, &#x05E0;&#x05D2;&#x05DC;&#x05DC;&#x05D5;&#x05EA; &#x05DB;&#x05E9;&#x05D9;&#x05E9; &#x05D4;&#x05E8;&#x05D1;&#x05D4;, &#x05D5;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05D2;&#x05E8;&#x05D5;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05DF; &#x05DB;&#x05D3;&#x05D9; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05EA; &#x05D4;&#x05E1;&#x05D3;&#x05E8;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05DE;&#x05D5;&#x05E8; &#x05DB;&#x05DE;&#x05D4; &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D9;&#x05D7;&#x05D3; &#x05D1;&#x05E7;&#x05D5;&#x05D1;&#x05E5; &#x05D0;&#x05D7;&#x05D3;.</li>
        <li><b>&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05E9;&#x05DC; OpenStrand:</b> &#x05DE;&#x05EA;&#x05D0;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1; &#x05D5;&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05D5; &#x05D1;&#x05E9;&#x05D1;&#x05D9;&#x05DC;&#x05DB;&#x05DD;, &#x05D0;&#x05D5; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05E7;&#x05E9;&#x05E8; &#x05E9;&#x05DC;&#x05D1; &#x05D0;&#x05D7;&#x05E8; &#x05E9;&#x05DC;&#x05D1;. &#x05D1;&#x05D5;&#x05D7;&#x05E8;&#x05D9;&#x05DD; &#x05DE;&#x05D5;&#x05D3;&#x05DC; &#x05D5;&#x05DE;&#x05D5;&#x05E1;&#x05D9;&#x05E4;&#x05D9;&#x05DD; &#x05DE;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA;, &#x05EA;&#x05D7;&#x05EA; &#x05F4;&#x05DE;&#x05D5;&#x05D3;&#x05DC;&#x05D9;&#x05DD;&#x05F4;.</li>
        <li><b>&#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9; &#x05DE;&#x05DE;&#x05E9;&#x05E7;:</b> &#x05DB;&#x05E4;&#x05EA;&#x05D5;&#x05E8;&#x05D9;&#x05DD;, &#x05EA;&#x05E4;&#x05E8;&#x05D9;&#x05D8;&#x05D9;&#x05DD;, &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E6;&#x05D1;&#x05D9;&#x05DD; &#x05DE;&#x05E9;&#x05DE;&#x05D9;&#x05E2;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9;&#x05DD; &#x05E7;&#x05E6;&#x05E8;&#x05D9;&#x05DD;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05D5; &#x05DC;&#x05DB;&#x05D1;&#x05D5;&#x05EA; &#x05D0;&#x05D5;&#x05EA;&#x05DD; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05DB;&#x05DC;&#x05DC;&#x05D9;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05DE;&#x05E6;&#x05D1; &#x05E1;&#x05D9;&#x05D1;&#x05D5;&#x05D1;:</b> &#x05DE;&#x05E9;&#x05D5;&#x05DC;&#x05E9;&#x05D9;&#x05DD; &#x05DE;&#x05E1;&#x05DE;&#x05E0;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E1;&#x05D5;&#x05D1;&#x05D1;, &#x05D5;&#x05D7;&#x05D5;&#x05D2;&#x05D4; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DB;&#x05DE;&#x05D4; &#x05E1;&#x05D5;&#x05D1;&#x05D1;&#x05EA;&#x05DD;.</li>
        <li><b>&#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05DC; &#x05D4;&#x05DE;&#x05E8;&#x05D0;&#x05D4;:</b> &#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D0;&#x05EA; &#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05E6;&#x05D9;&#x05D5;&#x05E8; &#x05E9;&#x05DC;&#x05D5; &#x05D5;&#x05E0;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D3;&#x05D9;&#x05D5;&#x05E7; &#x05DB;&#x05E4;&#x05D9; &#x05E9;&#x05E9;&#x05DE;&#x05E8;&#x05EA;&#x05DD; &#x05D0;&#x05D5;&#x05EA;&#x05D5;.</li>
        <li><b>&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;:</b> &#x05D7;&#x05DC;&#x05E7;&#x05D9;&#x05DD; &#x05E9;&#x05E0;&#x05DE;&#x05D7;&#x05E7;&#x05D5; &#x05DE;&#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D6;&#x05D6;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DD; &#x05D4;&#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;, &#x05D5;&#x05F4;&#x05E2;&#x05E8;&#x05D5;&#x05DA; &#x05DE;&#x05E1;&#x05DB;&#x05D4;&#x05F4; &#x05E2;&#x05D5;&#x05D1;&#x05D3; &#x05D1;&#x05DB;&#x05DC; &#x05DE;&#x05E6;&#x05D1;.</li>
        <li><b>&#x05E9;&#x05DB;&#x05E4;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05D4;&#x05E2;&#x05D5;&#x05EA;&#x05E7; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DC; &#x05D4;&#x05E8;&#x05DE;&#x05D5;&#x05EA;, &#x05E2;&#x05DC; &#x05E1;&#x05D3;&#x05E8; &#x05D4;&#x05E2;&#x05E8;&#x05D9;&#x05DE;&#x05D4; &#x05D5;&#x05E2;&#x05DC; &#x05DB;&#x05DC; &#x05DE;&#x05D0;&#x05E4;&#x05D9;&#x05D9;&#x05E0;&#x05D9; &#x05D4;&#x05E9;&#x05DB;&#x05D1;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05EA;&#x05D9;&#x05E7;&#x05D5;&#x05E0;&#x05D9;&#x05DD;:</b> &#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05DC; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05DB;&#x05D1;&#x05E8; &#x05DC;&#x05D0; &#x05DE;&#x05EA;&#x05E7;&#x05E4;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D0;&#x05D7;&#x05D5;&#x05E8; &#x05DB;&#x05E9;&#x05D4;&#x05E9;&#x05E4;&#x05E2;&#x05EA; &#x05E0;&#x05E7;&#x05D5;&#x05D3;&#x05EA; &#x05D4;&#x05D1;&#x05E7;&#x05E8;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4;, &#x05D5;&#x05D4;&#x05E6;&#x05DC;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D9;&#x05D3; &#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA; &#x05DE;&#x05D3;&#x05D5;&#x05D9;&#x05E7;&#x05D9;&#x05DD; &#x05D9;&#x05D5;&#x05EA;&#x05E8;.</li>
    </ul>
    </div>
    <hr>
    <!-- Russian -->
    <h2 dir="ltr">Добро пожаловать в OpenStrandStudio 2.1</h2>
    <p>Эта программа установит OpenStrandStudio на ваш компьютер. Вы пройдёте все необходимые шаги установки.</p>
    <p>Что нового в версии 2.1:</p>
    <ul>
        <li><b>Уровни:</b> Кнопкой «Новый уровень» пряди раскладываются по уровням. Маска никогда не режет прядь на более высоком уровне. Новая страница «Уровни и маски» в настройках показывает, когда нужен уровень.</li>
        <li><b>Затянуть группу:</b> Затяните пряди группы, как настоящий узел. Каждое пересечение сохраняет, что сверху и что снизу.</li>
        <li><b>Больше примеров:</b> 139 узоров с картинками, которые находятся по любому их названию. У многих узлов есть шаги завязывания.</li>
        <li><b>Вкладки:</b> Вкладки теперь помещаются на панели, прокручиваются, когда их много, и переставляются перетаскиванием. Несколько вкладок можно сохранить вместе в одном файле.</li>
        <li><b>Агент OpenStrand:</b> Опишите узор, и агент нарисует его за вас или нарисует узел шаг за шагом. Выберите модель и добавьте ключ в настройках, в разделе «Модели».</li>
        <li><b>Звуки интерфейса:</b> Кнопки, меню, вкладки и режимы теперь издают короткие звуки. Настроить или выключить их можно в общих настройках.</li>
        <li><b>Режим «Вращать»:</b> Треугольники отмечают концы, которые можно повернуть, а шкала показывает, на сколько вы повернули.</li>
        <li><b>Проекты сохраняют вид:</b> Проект теперь сохраняет свои настройки рисования и открывается таким, каким вы его сохранили.</li>
        <li><b>Маски:</b> Стёртые части маски теперь двигаются вместе со своим пересечением, а «Изменить маску» работает в любом режиме.</li>
        <li><b>Дублировать группу:</b> Копия теперь сохраняет уровни, порядок наложения и все свойства слоёв.</li>
        <li><b>Исправления:</b> Концы прядей больше не загибаются назад при сильном влиянии контрольных точек, а тени рядом с масками стали точнее.</li>
    </ul>
    <hr>
    <!-- Finnish -->
    <h2 dir="ltr">Tervetuloa OpenStrandStudio 2.1 -ohjelmaan</h2>
    <p>Tämä asentaa OpenStrandStudion tietokoneellesi. Sinut opastetaan asennuksen vaiheiden läpi.</p>
    <p>Mitä uutta versiossa 2.1:</p>
    <ul>
        <li><b>Kerrokset:</b> Uusi kerros -painikkeella säikeet sijoitetaan kerroksiin. Maski ei koskaan leikkaa ylemmän kerroksen säiettä. Asetusten uusi Kerrokset ja maskit -sivu näyttää, milloin kerros tarvitaan.</li>
        <li><b>Kiristä ryhmä:</b> Kiristä ryhmän säikeet kuin oikea solmu. Jokainen risteys säilyttää sen, mikä on päällä ja mikä alla.</li>
        <li><b>Laajempi esimerkkisivu:</b> 139 kuviota kuvineen, ja ne löytyvät millä tahansa nimellään. Monessa solmussa on mukana sitomisen vaiheet.</li>
        <li><b>Välilehdet:</b> Välilehdet mahtuvat nyt palkkiin, vierivät kun niitä on paljon, ja niiden järjestystä voi muuttaa vetämällä. Useita välilehtiä voi tallentaa yhdessä samaan tiedostoon.</li>
        <li><b>OpenStrand-agentti:</b> Kuvaile kuvio, niin agentti piirtää sen puolestasi tai piirtää solmun vaihe vaiheelta. Valitse malli ja lisää avaimesi asetuksissa, kohdassa Mallit.</li>
        <li><b>Käyttöliittymän äänet:</b> Painikkeet, valikot, välilehdet ja tilat soittavat nyt lyhyitä ääniä. Säädä tai mykistä ne Yleisissä asetuksissa.</li>
        <li><b>Kierrä-tila:</b> Kolmiot merkitsevät päät, joita voit kiertää, ja asteikko näyttää, kuinka paljon olet kiertänyt.</li>
        <li><b>Projektit säilyttävät ulkoasunsa:</b> Projekti tallentaa nyt piirtoasetuksensa ja aukeaa sellaisena kuin sen tallensit.</li>
        <li><b>Maskit:</b> Maskista pyyhityt kohdat liikkuvat nyt risteyksensä mukana, ja Muokkaa maskia toimii kaikissa tiloissa.</li>
        <li><b>Monista ryhmä:</b> Kopio säilyttää nyt kerroksensa, pinoamisjärjestyksen ja kaikki tasojen ominaisuudet.</li>
        <li><b>Korjaukset:</b> Säikeiden päät eivät enää taitu takaisin, kun ohjauspisteen vaikutus on suuri, ja varjot maskien vieressä ovat tarkempia.</li>
    </ul>
    <hr>
    <!-- Swedish -->
    <h2 dir="ltr">Välkommen till OpenStrandStudio 2.1</h2>
    <p>Detta installerar OpenStrandStudio på din dator. Du guidas genom stegen som behövs för att installera programmet.</p>
    <p>Nyheter i version 2.1:</p>
    <ul>
        <li><b>Nivåer:</b> Med Ny nivå lägger du strängar på nivåer. En mask skär aldrig en sträng på en högre nivå. Den nya sidan Nivåer och masker i Inställningar visar när du behöver en.</li>
        <li><b>Sträck gruppen:</b> Dra åt en grupps strängar som en riktig knut. Varje korsning behåller vad som ligger över och under.</li>
        <li><b>Större exempelsida:</b> 139 mönster med bild, som du hittar under vilket av deras namn som helst. Många knutar har med stegen för att knyta dem.</li>
        <li><b>Flikar:</b> Flikarna får nu plats i fältet, rullar när de är många och kan dras till en ny ordning. Flera flikar kan sparas tillsammans i en fil.</li>
        <li><b>OpenStrand-agenten:</b> Beskriv ett mönster så ritar agenten det åt dig, eller ritar en knut steg för steg. Välj en modell och lägg till din nyckel i Inställningar, under Modeller.</li>
        <li><b>Gränssnittsljud:</b> Knappar, menyer, flikar och lägen spelar nu korta ljud. Ändra eller stäng av dem i Allmänna inställningar.</li>
        <li><b>Läget Rotera:</b> Trianglar markerar ändarna du kan rotera, och en skala visar hur långt du har vridit.</li>
        <li><b>Projekt behåller sitt utseende:</b> Ett projekt sparar nu sina ritinställningar och öppnas som du sparade det.</li>
        <li><b>Masker:</b> Raderade delar av en mask följer nu med sin korsning, och Redigera mask fungerar i alla lägen.</li>
        <li><b>Duplicera grupp:</b> Kopian behåller nu sina nivåer, staplingsordningen och alla lagrens egenskaper.</li>
        <li><b>Åtgärdade fel:</b> Strängändar viker sig inte längre tillbaka vid högt inflytande för kontrollpunkterna, och skuggor intill masker är mer exakta.</li>
    </ul>
    <hr>
    <!-- Japanese -->
    <h2 dir="ltr">OpenStrandStudio 2.1 へようこそ</h2>
    <p>このプログラムは OpenStrandStudio をお使いのコンピューターにインストールします。インストールに必要な手順を順に案内します。</p>
    <p>バージョン 2.1 の新機能:</p>
    <ul>
        <li><b>レベル:</b> 「新しいレベル」でストランドをレベルに分けられます。マスクが上のレベルのストランドを切ることはありません。設定の新しい「レベルとマスク」ページで、レベルが必要な場面を説明しています。</li>
        <li><b>グループを引き締める:</b> グループのストランドを本物の結び目のように引き締めます。どの交差も上下の順番を保ちます。</li>
        <li><b>サンプルページの拡充:</b> 画像付きの 139 のデザインを、どの呼び名でも検索できます。多くの結び目には結び方の手順も付いています。</li>
        <li><b>タブ:</b> タブがバーに収まり、多いときはスクロールでき、ドラッグで並べ替えられます。複数のタブを 1 つのファイルにまとめて保存できます。</li>
        <li><b>OpenStrand エージェント:</b> デザインを説明すると、エージェントが描いてくれます。結び目を手順ごとに描くこともできます。設定の「モデル」でモデルを選び、キーを追加してください。</li>
        <li><b>インターフェース音:</b> ボタン、メニュー、タブ、モードで短い音が鳴るようになりました。一般設定で変更やオフができます。</li>
        <li><b>回転モード:</b> 回転できる端に三角形が表示され、ダイヤルで回した角度がわかります。</li>
        <li><b>見た目を保つプロジェクト:</b> プロジェクトに描画設定が保存され、保存したときと同じ見た目で開きます。</li>
        <li><b>マスク:</b> マスクの消した部分が交差と一緒に動くようになり、「マスクを編集」がどのモードでも使えます。</li>
        <li><b>グループを複製:</b> コピーがレベル、重ね順、すべてのレイヤーのプロパティを保つようになりました。</li>
        <li><b>修正:</b> 制御点の影響を強くしてもストランドの端が折り返さなくなり、マスク付近の影がより正確になりました。</li>
    </ul>
    <hr>
    <!-- Chinese -->
    <h2 dir="ltr">欢迎使用 OpenStrandStudio 2.1</h2>
    <p>本程序将在您的计算机上安装 OpenStrandStudio。安装向导将引导您完成必要的步骤。</p>
    <p>版本 2.1 的新功能:</p>
    <ul>
        <li><b>层级:</b> 用“新建层级”把绳股放到不同层级上。遮罩永远不会切断更高层级上的绳股。设置中新增的“层级与遮罩”页面说明何时需要层级。</li>
        <li><b>拉紧组:</b> 像拉紧真正的绳结一样拉紧一个组的绳股。每个交叉点都保持原来的上下关系。</li>
        <li><b>更大的示例页面:</b> 139 个带图片的设计，可以用任何名称搜索。许多绳结还附有打结步骤。</li>
        <li><b>标签页:</b> 标签页现在会适应标签栏，过多时可以滚动，并可拖动调整顺序。多个标签页可以一起保存到一个文件中。</li>
        <li><b>OpenStrand 智能体:</b> 描述一个设计，智能体就会为你画出来，也可以一步一步画出一个绳结。在设置的“模型”中选择模型并添加你的密钥。</li>
        <li><b>界面音效:</b> 按钮、菜单、标签页和模式现在都会播放简短的音效。可以在常规设置中调整或关闭。</li>
        <li><b>旋转模式:</b> 三角形标出可以旋转的端点，表盘显示你转了多少。</li>
        <li><b>项目保持原样:</b> 项目现在会保存自己的绘图设置，打开时与保存时一模一样。</li>
        <li><b>遮罩:</b> 遮罩中擦除的部分现在会随交叉点一起移动，“编辑遮罩”在任何模式下都能使用。</li>
        <li><b>复制组:</b> 副本现在会保留层级、堆叠顺序和所有图层属性。</li>
        <li><b>修复:</b> 控制点影响力较高时绳股端点不再向回折叠，遮罩附近的阴影也更准确。</li>
    </ul>
</body>
</html>
EOF

# Create welcome.html  (welcome Italian + localized sections). Template with #todo placeholders.
cat > "$RESOURCES_DIR/it.lproj/welcome.html" << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
</head>
<body>
    <!-- Italian -->
    <h2 dir="ltr">Benvenuto in OpenStrandStudio 2.1</h2>
    <p>Questa procedura installerà OpenStrandStudio sul tuo computer.</p>
    <p>Novità della versione 2.1:</p>
    <ul>
        <li><b>Piani:</b> Con Nuovo Piano metti i trefoli su piani diversi. Una maschera non taglia mai un trefolo di un piano più alto. La nuova pagina Piani e maschere nelle Impostazioni mostra quando ne serve uno.</li>
        <li><b>Tendi gruppo:</b> Stringi i trefoli di un gruppo come un vero nodo. Ogni incrocio mantiene il suo sopra e sotto.</li>
        <li><b>Pagina Esempi più grande:</b> 139 disegni con immagine, che trovi con qualsiasi loro nome. Molti nodi hanno i passaggi per farli.</li>
        <li><b>Schede:</b> Le schede ora stanno nella barra, scorrono quando sono tante e si riordinano trascinandole. Più schede si possono salvare insieme in un solo file.</li>
        <li><b>Agente OpenStrand:</b> Descrivi un disegno e l'agente lo disegna per te, o disegna un nodo passo per passo. Scegli un modello e aggiungi la tua chiave nelle Impostazioni, alla voce Modelli.</li>
        <li><b>Suoni dell'interfaccia:</b> Pulsanti, menu, schede e modalità ora riproducono brevi suoni. Regolali o disattivali in Impostazioni Generali.</li>
        <li><b>Modalità Ruota:</b> Dei triangoli segnano le estremità che puoi ruotare, e un quadrante mostra di quanto hai girato.</li>
        <li><b>Progetti fedeli:</b> Un progetto ora salva le sue impostazioni di disegno e si apre come l'hai salvato.</li>
        <li><b>Maschere:</b> Le parti cancellate di una maschera ora seguono il loro incrocio, e Modifica Maschera funziona in ogni modalità.</li>
        <li><b>Duplica Gruppo:</b> La copia ora mantiene i piani, l'ordine di sovrapposizione e tutte le proprietà dei livelli.</li>
        <li><b>Correzioni:</b> Le estremità dei trefoli non si ripiegano più con un'alta Influenza Punto di Controllo, e le ombre vicino alle maschere sono più precise.</li>
    </ul>
    <hr>
    <!-- English -->
    <h2 dir="ltr">Welcome to OpenStrandStudio 2.1</h2>
    <p>This will install OpenStrandStudio on your computer. You will be guided through the steps necessary to install this software.</p>
    <p>What's New in Version 2.1:</p>
    <ul>
        <li><b>Levels:</b> Put strands on levels with New Level. A mask never cuts a strand on a higher level. The new Levels &amp; Masks page in Settings shows when you need one.</li>
        <li><b>Stretch Group:</b> Pull a group's strands tight like a real knot. Every crossing keeps its over and under.</li>
        <li><b>Bigger Samples Page:</b> 139 designs with pictures, found by any of their names. Many knots come with their tying steps.</li>
        <li><b>Tabs:</b> Tabs now fit the bar, scroll when there are many and can be dragged into a new order. Several tabs can be saved together in one file.</li>
        <li><b>OpenStrand Agent:</b> Describe a design and the agent draws it for you, or draws a knot step by step. Choose a model and add your key in Settings, under Models.</li>
        <li><b>Interface Sounds:</b> Buttons, menus, tabs and modes now play short sounds. Change them or turn them off in General Settings.</li>
        <li><b>Rotate Mode:</b> Triangles mark the ends you can rotate, and a dial shows how far you have turned.</li>
        <li><b>Projects Keep Their Look:</b> A project now saves its drawing settings, so it opens the way you saved it.</li>
        <li><b>Masks:</b> Erased parts of a mask now move with their crossing, and Edit Mask works in every mode.</li>
        <li><b>Duplicate Group:</b> The copy now keeps its levels, stacking order and every layer property.</li>
        <li><b>Fixes:</b> Strand ends no longer fold back at a high Control Point Influence, and shadows next to masks are more accurate.</li>
    </ul>
    <hr>
    <!-- German -->
    <h2 dir="ltr">Willkommen bei OpenStrandStudio 2.1</h2>
    <p>Dies installiert OpenStrandStudio auf Ihrem Computer. Sie werden durch die notwendigen Schritte geführt.</p>
    <p>Neu in Version 2.1:</p>
    <ul>
        <li><b>Stufen:</b> Mit Neue Stufe legen Sie Stränge auf Stufen. Eine Maske schneidet nie einen Strang auf einer höheren Stufe. Die neue Seite Stufen &amp; Masken in den Einstellungen zeigt, wann Sie eine brauchen.</li>
        <li><b>Gruppe straffen:</b> Ziehen Sie die Stränge einer Gruppe fest wie einen echten Knoten. Jede Kreuzung behält ihr Oben und Unten.</li>
        <li><b>Größere Beispielseite:</b> 139 Entwürfe mit Bild, auffindbar unter jedem ihrer Namen. Viele Knoten kommen mit ihren Knüpfschritten.</li>
        <li><b>Tabs:</b> Tabs passen jetzt in die Leiste, scrollen, wenn es viele sind, und lassen sich durch Ziehen neu ordnen. Mehrere Tabs lassen sich zusammen in einer Datei speichern.</li>
        <li><b>OpenStrand-Agent:</b> Beschreiben Sie einen Entwurf, und der Agent zeichnet ihn für Sie oder zeichnet einen Knoten Schritt für Schritt. Wählen Sie ein Modell und tragen Sie Ihren Schlüssel in den Einstellungen unter Modelle ein.</li>
        <li><b>Oberflächenklänge:</b> Schaltflächen, Menüs, Tabs und Modi spielen jetzt kurze Klänge. In den Einstellungen können Sie sie ändern oder ausschalten.</li>
        <li><b>Modus Drehen:</b> Dreiecke markieren die Enden, die Sie drehen können, und eine Skala zeigt, wie weit Sie gedreht haben.</li>
        <li><b>Projekte behalten ihr Aussehen:</b> Ein Projekt speichert jetzt seine Zeicheneinstellungen und öffnet sich so, wie Sie es gespeichert haben.</li>
        <li><b>Masken:</b> Radierte Stellen einer Maske bewegen sich jetzt mit ihrer Kreuzung, und Maske bearbeiten funktioniert in jedem Modus.</li>
        <li><b>Gruppe duplizieren:</b> Die Kopie behält jetzt ihre Stufen, die Stapelreihenfolge und alle Ebeneneigenschaften.</li>
        <li><b>Fehlerbehebungen:</b> Strangenden klappen bei hohem Kontrollpunkt-Einfluss nicht mehr zurück, und Schatten neben Masken sind genauer.</li>
    </ul>
    <hr>
    <!-- French -->
    <h2 dir="ltr">Bienvenue dans OpenStrandStudio 2.1</h2>
    <p>Ceci va installer OpenStrandStudio sur votre ordinateur. Vous serez guidé à travers les étapes nécessaires.</p>
    <p>Nouveautés de la version 2.1 :</p>
    <ul>
        <li><b>Niveaux:</b> Placez les brins sur des niveaux avec Nouv. Niveau. Un masque ne coupe jamais un brin d'un niveau plus haut. La nouvelle page Niveaux et masques des Paramètres montre quand en ajouter un.</li>
        <li><b>Étirer le groupe:</b> Serrez les brins d'un groupe comme un vrai nœud. Chaque croisement garde son dessus et son dessous.</li>
        <li><b>Page Exemples agrandie:</b> 139 motifs avec image, trouvés par n'importe lequel de leurs noms. Beaucoup de nœuds viennent avec leurs étapes.</li>
        <li><b>Onglets:</b> Les onglets tiennent dans la barre, défilent quand ils sont nombreux et se réordonnent par glisser. Plusieurs onglets peuvent être enregistrés ensemble dans un seul fichier.</li>
        <li><b>Agent OpenStrand:</b> Décrivez un motif et l'agent le dessine pour vous, ou dessine un nœud étape par étape. Choisissez un modèle et ajoutez votre clé dans les Paramètres, sous Modèles.</li>
        <li><b>Sons de l'interface:</b> Boutons, menus, onglets et modes jouent maintenant de courts sons. Réglez-les ou coupez-les dans les Paramètres généraux.</li>
        <li><b>Mode Pivoter:</b> Des triangles marquent les extrémités que vous pouvez faire pivoter, et un cadran montre de combien vous avez tourné.</li>
        <li><b>Des projets fidèles:</b> Un projet enregistre maintenant ses réglages de dessin et s'ouvre tel que vous l'avez enregistré.</li>
        <li><b>Masques:</b> Les parties effacées d'un masque suivent maintenant leur croisement, et Éditer Masque fonctionne dans tous les modes.</li>
        <li><b>Dupliquer Groupe:</b> La copie garde maintenant ses niveaux, l'ordre d'empilement et toutes les propriétés des couches.</li>
        <li><b>Corrections:</b> Les extrémités des brins ne se replient plus avec une forte Influence du Point de Contrôle, et les ombres près des masques sont plus justes.</li>
    </ul>
    <hr>
    <!-- Spanish -->
    <h2 dir="ltr">Bienvenido a OpenStrandStudio 2.1</h2>
    <p>Este asistente instalará OpenStrandStudio en su equipo.</p>
    <p>Novedades de la versión 2.1:</p>
    <ul>
        <li><b>Niveles:</b> Con Nuevo Nivel colocas los cordones en niveles. Una máscara nunca corta un cordón de un nivel más alto. La nueva página Niveles y máscaras de la Configuración muestra cuándo necesitas uno.</li>
        <li><b>Estirar grupo:</b> Aprieta los cordones de un grupo como un nudo real. Cada cruce conserva lo que va arriba y lo que va abajo.</li>
        <li><b>Página de Ejemplos más grande:</b> 139 diseños con imagen, que encuentras por cualquiera de sus nombres. Muchos nudos traen sus pasos para atarlos.</li>
        <li><b>Pestañas:</b> Las pestañas ahora caben en la barra, se desplazan cuando hay muchas y se reordenan arrastrándolas. Puedes guardar varias pestañas juntas en un solo archivo.</li>
        <li><b>Agente OpenStrand:</b> Describe un diseño y el agente lo dibuja por ti, o dibuja un nudo paso a paso. Elige un modelo y añade tu clave en la Configuración, en Modelos.</li>
        <li><b>Sonidos de la interfaz:</b> Botones, menús, pestañas y modos reproducen ahora sonidos cortos. Ajústalos o apágalos en Configuración General.</li>
        <li><b>Modo Rotar:</b> Unos triángulos marcan los extremos que puedes girar, y un dial muestra cuánto has girado.</li>
        <li><b>Proyectos fieles:</b> Un proyecto guarda ahora sus ajustes de dibujo y se abre tal como lo guardaste.</li>
        <li><b>Máscaras:</b> Las partes borradas de una máscara ahora se mueven con su cruce, y Editar Máscara funciona en todos los modos.</li>
        <li><b>Duplicar Grupo:</b> La copia conserva ahora sus niveles, el orden de apilado y todas las propiedades de las capas.</li>
        <li><b>Correcciones:</b> Los extremos de los cordones ya no se doblan con una Influencia del Punto de Control alta, y las sombras junto a las máscaras son más precisas.</li>
    </ul>
    <hr>
    <!-- Portuguese -->
    <h2 dir="ltr">Bem-vindo ao OpenStrandStudio 2.1</h2>
    <p>Este assistente instalará o OpenStrandStudio no seu computador.</p>
    <p>Novidades da versão 2.1:</p>
    <ul>
        <li><b>Níveis:</b> Com Novo Nível, as mechas ficam em níveis. Uma máscara nunca corta uma mecha de um nível mais alto. A nova página Níveis e máscaras nas Configurações mostra quando usar um.</li>
        <li><b>Esticar grupo:</b> Aperte as mechas de um grupo como um nó de verdade. Cada cruzamento mantém o que fica por cima e por baixo.</li>
        <li><b>Página de Exemplos maior:</b> 139 desenhos com imagem, encontrados por qualquer um dos seus nomes. Muitos nós vêm com os passos para atá-los.</li>
        <li><b>Abas:</b> As abas agora cabem na barra, rolam quando são muitas e podem ser arrastadas para mudar a ordem. Várias abas podem ser salvas juntas num só arquivo.</li>
        <li><b>Agente OpenStrand:</b> Descreva um desenho e o agente o desenha para você, ou desenha um nó passo a passo. Escolha um modelo e adicione a sua chave nas Configurações, em Modelos.</li>
        <li><b>Sons da interface:</b> Botões, menus, abas e modos tocam agora sons curtos. Ajuste-os ou desligue-os em Configurações Gerais.</li>
        <li><b>Modo Girar:</b> Triângulos marcam as pontas que pode girar, e um mostrador mostra quanto já girou.</li>
        <li><b>Projetos fiéis:</b> Um projeto agora salva as suas configurações de desenho e abre como foi salvo.</li>
        <li><b>Máscaras:</b> As partes apagadas de uma máscara agora acompanham o seu cruzamento, e Editar Máscara funciona em todos os modos.</li>
        <li><b>Duplicar Grupo:</b> A cópia agora mantém os níveis, a ordem de empilhamento e todas as propriedades das camadas.</li>
        <li><b>Correções:</b> As pontas das mechas já não se dobram com uma Influência do Ponto de Controle alta, e as sombras junto às máscaras estão mais precisas.</li>
    </ul>
    <hr>
    <!-- Hebrew -->
    <div dir="rtl">
    <h2>&#x05D1;&#x05E8;&#x05D5;&#x05DB;&#x05D9;&#x05DD; &#x05D4;&#x05D1;&#x05D0;&#x05D9;&#x05DD; &#x05DC;-OpenStrandStudio 2.1</h2>
    <p>&#x05D0;&#x05E9;&#x05E3; &#x05D6;&#x05D4; &#x05D9;&#x05EA;&#x05E7;&#x05D9;&#x05DF; &#x05D0;&#x05EA; OpenStrandStudio &#x05D1;&#x05DE;&#x05D7;&#x05E9;&#x05D1; &#x05E9;&#x05DC;&#x05DA;.</p>
    <p>&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9; &#x05D1;&#x05D2;&#x05E8;&#x05E1;&#x05D4; 2.1:</p>
    <ul>
        <li><b>&#x05E8;&#x05DE;&#x05D5;&#x05EA;:</b> &#x05E2;&#x05DD; &#x05F4;&#x05E8;&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9;&#x05D4;&#x05F4; &#x05DE;&#x05E0;&#x05D9;&#x05D7;&#x05D9;&#x05DD; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05D1;&#x05E8;&#x05DE;&#x05D5;&#x05EA;. &#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D0;&#x05E3; &#x05E4;&#x05E2;&#x05DD; &#x05DC;&#x05D0; &#x05D7;&#x05D5;&#x05EA;&#x05DB;&#x05EA; &#x05D7;&#x05D5;&#x05D8; &#x05E9;&#x05E0;&#x05DE;&#x05E6;&#x05D0; &#x05D1;&#x05E8;&#x05DE;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4; &#x05D9;&#x05D5;&#x05EA;&#x05E8;. &#x05D4;&#x05D3;&#x05E3; &#x05D4;&#x05D7;&#x05D3;&#x05E9; &#x05F4;&#x05E8;&#x05DE;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;&#x05F4; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DE;&#x05EA;&#x05D9; &#x05E6;&#x05E8;&#x05D9;&#x05DA; &#x05E8;&#x05DE;&#x05D4;.</li>
        <li><b>&#x05DE;&#x05EA;&#x05D9;&#x05D7;&#x05EA; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05DE;&#x05D5;&#x05EA;&#x05D7;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4; &#x05DB;&#x05DE;&#x05D5; &#x05E7;&#x05E9;&#x05E8; &#x05D0;&#x05DE;&#x05D9;&#x05EA;&#x05D9;. &#x05DB;&#x05DC; &#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05EA; &#x05E2;&#x05DC; &#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05E2;&#x05DC; &#x05D5;&#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05EA;&#x05D7;&#x05EA;.</li>
        <li><b>&#x05D3;&#x05E3; &#x05D3;&#x05D5;&#x05D2;&#x05DE;&#x05D0;&#x05D5;&#x05EA; &#x05D2;&#x05D3;&#x05D5;&#x05DC; &#x05D9;&#x05D5;&#x05EA;&#x05E8;:</b> 139 &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1;&#x05D9;&#x05DD; &#x05E2;&#x05DD; &#x05EA;&#x05DE;&#x05D5;&#x05E0;&#x05D4;, &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05DE;&#x05E6;&#x05D5;&#x05D0; &#x05D1;&#x05DB;&#x05DC; &#x05D0;&#x05D7;&#x05D3; &#x05DE;&#x05D4;&#x05E9;&#x05DE;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;. &#x05DC;&#x05E7;&#x05E9;&#x05E8;&#x05D9;&#x05DD; &#x05E8;&#x05D1;&#x05D9;&#x05DD; &#x05D9;&#x05E9; &#x05D2;&#x05DD; &#x05E9;&#x05DC;&#x05D1;&#x05D9; &#x05E7;&#x05E9;&#x05D9;&#x05E8;&#x05D4;.</li>
        <li><b>&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA;:</b> &#x05D4;&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05E0;&#x05DB;&#x05E0;&#x05E1;&#x05D5;&#x05EA; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D1;&#x05E1;&#x05E8;&#x05D2;&#x05DC;, &#x05E0;&#x05D2;&#x05DC;&#x05DC;&#x05D5;&#x05EA; &#x05DB;&#x05E9;&#x05D9;&#x05E9; &#x05D4;&#x05E8;&#x05D1;&#x05D4;, &#x05D5;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05D2;&#x05E8;&#x05D5;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05DF; &#x05DB;&#x05D3;&#x05D9; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05EA; &#x05D4;&#x05E1;&#x05D3;&#x05E8;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05DE;&#x05D5;&#x05E8; &#x05DB;&#x05DE;&#x05D4; &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D9;&#x05D7;&#x05D3; &#x05D1;&#x05E7;&#x05D5;&#x05D1;&#x05E5; &#x05D0;&#x05D7;&#x05D3;.</li>
        <li><b>&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05E9;&#x05DC; OpenStrand:</b> &#x05DE;&#x05EA;&#x05D0;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1; &#x05D5;&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05D5; &#x05D1;&#x05E9;&#x05D1;&#x05D9;&#x05DC;&#x05DB;&#x05DD;, &#x05D0;&#x05D5; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05E7;&#x05E9;&#x05E8; &#x05E9;&#x05DC;&#x05D1; &#x05D0;&#x05D7;&#x05E8; &#x05E9;&#x05DC;&#x05D1;. &#x05D1;&#x05D5;&#x05D7;&#x05E8;&#x05D9;&#x05DD; &#x05DE;&#x05D5;&#x05D3;&#x05DC; &#x05D5;&#x05DE;&#x05D5;&#x05E1;&#x05D9;&#x05E4;&#x05D9;&#x05DD; &#x05DE;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA;, &#x05EA;&#x05D7;&#x05EA; &#x05F4;&#x05DE;&#x05D5;&#x05D3;&#x05DC;&#x05D9;&#x05DD;&#x05F4;.</li>
        <li><b>&#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9; &#x05DE;&#x05DE;&#x05E9;&#x05E7;:</b> &#x05DB;&#x05E4;&#x05EA;&#x05D5;&#x05E8;&#x05D9;&#x05DD;, &#x05EA;&#x05E4;&#x05E8;&#x05D9;&#x05D8;&#x05D9;&#x05DD;, &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E6;&#x05D1;&#x05D9;&#x05DD; &#x05DE;&#x05E9;&#x05DE;&#x05D9;&#x05E2;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9;&#x05DD; &#x05E7;&#x05E6;&#x05E8;&#x05D9;&#x05DD;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05D5; &#x05DC;&#x05DB;&#x05D1;&#x05D5;&#x05EA; &#x05D0;&#x05D5;&#x05EA;&#x05DD; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05DB;&#x05DC;&#x05DC;&#x05D9;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05DE;&#x05E6;&#x05D1; &#x05E1;&#x05D9;&#x05D1;&#x05D5;&#x05D1;:</b> &#x05DE;&#x05E9;&#x05D5;&#x05DC;&#x05E9;&#x05D9;&#x05DD; &#x05DE;&#x05E1;&#x05DE;&#x05E0;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E1;&#x05D5;&#x05D1;&#x05D1;, &#x05D5;&#x05D7;&#x05D5;&#x05D2;&#x05D4; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DB;&#x05DE;&#x05D4; &#x05E1;&#x05D5;&#x05D1;&#x05D1;&#x05EA;&#x05DD;.</li>
        <li><b>&#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05DC; &#x05D4;&#x05DE;&#x05E8;&#x05D0;&#x05D4;:</b> &#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D0;&#x05EA; &#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05E6;&#x05D9;&#x05D5;&#x05E8; &#x05E9;&#x05DC;&#x05D5; &#x05D5;&#x05E0;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D3;&#x05D9;&#x05D5;&#x05E7; &#x05DB;&#x05E4;&#x05D9; &#x05E9;&#x05E9;&#x05DE;&#x05E8;&#x05EA;&#x05DD; &#x05D0;&#x05D5;&#x05EA;&#x05D5;.</li>
        <li><b>&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;:</b> &#x05D7;&#x05DC;&#x05E7;&#x05D9;&#x05DD; &#x05E9;&#x05E0;&#x05DE;&#x05D7;&#x05E7;&#x05D5; &#x05DE;&#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D6;&#x05D6;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DD; &#x05D4;&#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;, &#x05D5;&#x05F4;&#x05E2;&#x05E8;&#x05D5;&#x05DA; &#x05DE;&#x05E1;&#x05DB;&#x05D4;&#x05F4; &#x05E2;&#x05D5;&#x05D1;&#x05D3; &#x05D1;&#x05DB;&#x05DC; &#x05DE;&#x05E6;&#x05D1;.</li>
        <li><b>&#x05E9;&#x05DB;&#x05E4;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05D4;&#x05E2;&#x05D5;&#x05EA;&#x05E7; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DC; &#x05D4;&#x05E8;&#x05DE;&#x05D5;&#x05EA;, &#x05E2;&#x05DC; &#x05E1;&#x05D3;&#x05E8; &#x05D4;&#x05E2;&#x05E8;&#x05D9;&#x05DE;&#x05D4; &#x05D5;&#x05E2;&#x05DC; &#x05DB;&#x05DC; &#x05DE;&#x05D0;&#x05E4;&#x05D9;&#x05D9;&#x05E0;&#x05D9; &#x05D4;&#x05E9;&#x05DB;&#x05D1;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05EA;&#x05D9;&#x05E7;&#x05D5;&#x05E0;&#x05D9;&#x05DD;:</b> &#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05DC; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05DB;&#x05D1;&#x05E8; &#x05DC;&#x05D0; &#x05DE;&#x05EA;&#x05E7;&#x05E4;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D0;&#x05D7;&#x05D5;&#x05E8; &#x05DB;&#x05E9;&#x05D4;&#x05E9;&#x05E4;&#x05E2;&#x05EA; &#x05E0;&#x05E7;&#x05D5;&#x05D3;&#x05EA; &#x05D4;&#x05D1;&#x05E7;&#x05E8;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4;, &#x05D5;&#x05D4;&#x05E6;&#x05DC;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D9;&#x05D3; &#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA; &#x05DE;&#x05D3;&#x05D5;&#x05D9;&#x05E7;&#x05D9;&#x05DD; &#x05D9;&#x05D5;&#x05EA;&#x05E8;.</li>
    </ul>
    </div>
    <hr>
    <!-- Russian -->
    <h2 dir="ltr">Добро пожаловать в OpenStrandStudio 2.1</h2>
    <p>Эта программа установит OpenStrandStudio на ваш компьютер. Вы пройдёте все необходимые шаги установки.</p>
    <p>Что нового в версии 2.1:</p>
    <ul>
        <li><b>Уровни:</b> Кнопкой «Новый уровень» пряди раскладываются по уровням. Маска никогда не режет прядь на более высоком уровне. Новая страница «Уровни и маски» в настройках показывает, когда нужен уровень.</li>
        <li><b>Затянуть группу:</b> Затяните пряди группы, как настоящий узел. Каждое пересечение сохраняет, что сверху и что снизу.</li>
        <li><b>Больше примеров:</b> 139 узоров с картинками, которые находятся по любому их названию. У многих узлов есть шаги завязывания.</li>
        <li><b>Вкладки:</b> Вкладки теперь помещаются на панели, прокручиваются, когда их много, и переставляются перетаскиванием. Несколько вкладок можно сохранить вместе в одном файле.</li>
        <li><b>Агент OpenStrand:</b> Опишите узор, и агент нарисует его за вас или нарисует узел шаг за шагом. Выберите модель и добавьте ключ в настройках, в разделе «Модели».</li>
        <li><b>Звуки интерфейса:</b> Кнопки, меню, вкладки и режимы теперь издают короткие звуки. Настроить или выключить их можно в общих настройках.</li>
        <li><b>Режим «Вращать»:</b> Треугольники отмечают концы, которые можно повернуть, а шкала показывает, на сколько вы повернули.</li>
        <li><b>Проекты сохраняют вид:</b> Проект теперь сохраняет свои настройки рисования и открывается таким, каким вы его сохранили.</li>
        <li><b>Маски:</b> Стёртые части маски теперь двигаются вместе со своим пересечением, а «Изменить маску» работает в любом режиме.</li>
        <li><b>Дублировать группу:</b> Копия теперь сохраняет уровни, порядок наложения и все свойства слоёв.</li>
        <li><b>Исправления:</b> Концы прядей больше не загибаются назад при сильном влиянии контрольных точек, а тени рядом с масками стали точнее.</li>
    </ul>
    <hr>
    <!-- Finnish -->
    <h2 dir="ltr">Tervetuloa OpenStrandStudio 2.1 -ohjelmaan</h2>
    <p>Tämä asentaa OpenStrandStudion tietokoneellesi. Sinut opastetaan asennuksen vaiheiden läpi.</p>
    <p>Mitä uutta versiossa 2.1:</p>
    <ul>
        <li><b>Kerrokset:</b> Uusi kerros -painikkeella säikeet sijoitetaan kerroksiin. Maski ei koskaan leikkaa ylemmän kerroksen säiettä. Asetusten uusi Kerrokset ja maskit -sivu näyttää, milloin kerros tarvitaan.</li>
        <li><b>Kiristä ryhmä:</b> Kiristä ryhmän säikeet kuin oikea solmu. Jokainen risteys säilyttää sen, mikä on päällä ja mikä alla.</li>
        <li><b>Laajempi esimerkkisivu:</b> 139 kuviota kuvineen, ja ne löytyvät millä tahansa nimellään. Monessa solmussa on mukana sitomisen vaiheet.</li>
        <li><b>Välilehdet:</b> Välilehdet mahtuvat nyt palkkiin, vierivät kun niitä on paljon, ja niiden järjestystä voi muuttaa vetämällä. Useita välilehtiä voi tallentaa yhdessä samaan tiedostoon.</li>
        <li><b>OpenStrand-agentti:</b> Kuvaile kuvio, niin agentti piirtää sen puolestasi tai piirtää solmun vaihe vaiheelta. Valitse malli ja lisää avaimesi asetuksissa, kohdassa Mallit.</li>
        <li><b>Käyttöliittymän äänet:</b> Painikkeet, valikot, välilehdet ja tilat soittavat nyt lyhyitä ääniä. Säädä tai mykistä ne Yleisissä asetuksissa.</li>
        <li><b>Kierrä-tila:</b> Kolmiot merkitsevät päät, joita voit kiertää, ja asteikko näyttää, kuinka paljon olet kiertänyt.</li>
        <li><b>Projektit säilyttävät ulkoasunsa:</b> Projekti tallentaa nyt piirtoasetuksensa ja aukeaa sellaisena kuin sen tallensit.</li>
        <li><b>Maskit:</b> Maskista pyyhityt kohdat liikkuvat nyt risteyksensä mukana, ja Muokkaa maskia toimii kaikissa tiloissa.</li>
        <li><b>Monista ryhmä:</b> Kopio säilyttää nyt kerroksensa, pinoamisjärjestyksen ja kaikki tasojen ominaisuudet.</li>
        <li><b>Korjaukset:</b> Säikeiden päät eivät enää taitu takaisin, kun ohjauspisteen vaikutus on suuri, ja varjot maskien vieressä ovat tarkempia.</li>
    </ul>
    <hr>
    <!-- Swedish -->
    <h2 dir="ltr">Välkommen till OpenStrandStudio 2.1</h2>
    <p>Detta installerar OpenStrandStudio på din dator. Du guidas genom stegen som behövs för att installera programmet.</p>
    <p>Nyheter i version 2.1:</p>
    <ul>
        <li><b>Nivåer:</b> Med Ny nivå lägger du strängar på nivåer. En mask skär aldrig en sträng på en högre nivå. Den nya sidan Nivåer och masker i Inställningar visar när du behöver en.</li>
        <li><b>Sträck gruppen:</b> Dra åt en grupps strängar som en riktig knut. Varje korsning behåller vad som ligger över och under.</li>
        <li><b>Större exempelsida:</b> 139 mönster med bild, som du hittar under vilket av deras namn som helst. Många knutar har med stegen för att knyta dem.</li>
        <li><b>Flikar:</b> Flikarna får nu plats i fältet, rullar när de är många och kan dras till en ny ordning. Flera flikar kan sparas tillsammans i en fil.</li>
        <li><b>OpenStrand-agenten:</b> Beskriv ett mönster så ritar agenten det åt dig, eller ritar en knut steg för steg. Välj en modell och lägg till din nyckel i Inställningar, under Modeller.</li>
        <li><b>Gränssnittsljud:</b> Knappar, menyer, flikar och lägen spelar nu korta ljud. Ändra eller stäng av dem i Allmänna inställningar.</li>
        <li><b>Läget Rotera:</b> Trianglar markerar ändarna du kan rotera, och en skala visar hur långt du har vridit.</li>
        <li><b>Projekt behåller sitt utseende:</b> Ett projekt sparar nu sina ritinställningar och öppnas som du sparade det.</li>
        <li><b>Masker:</b> Raderade delar av en mask följer nu med sin korsning, och Redigera mask fungerar i alla lägen.</li>
        <li><b>Duplicera grupp:</b> Kopian behåller nu sina nivåer, staplingsordningen och alla lagrens egenskaper.</li>
        <li><b>Åtgärdade fel:</b> Strängändar viker sig inte längre tillbaka vid högt inflytande för kontrollpunkterna, och skuggor intill masker är mer exakta.</li>
    </ul>
    <hr>
    <!-- Japanese -->
    <h2 dir="ltr">OpenStrandStudio 2.1 へようこそ</h2>
    <p>このプログラムは OpenStrandStudio をお使いのコンピューターにインストールします。インストールに必要な手順を順に案内します。</p>
    <p>バージョン 2.1 の新機能:</p>
    <ul>
        <li><b>レベル:</b> 「新しいレベル」でストランドをレベルに分けられます。マスクが上のレベルのストランドを切ることはありません。設定の新しい「レベルとマスク」ページで、レベルが必要な場面を説明しています。</li>
        <li><b>グループを引き締める:</b> グループのストランドを本物の結び目のように引き締めます。どの交差も上下の順番を保ちます。</li>
        <li><b>サンプルページの拡充:</b> 画像付きの 139 のデザインを、どの呼び名でも検索できます。多くの結び目には結び方の手順も付いています。</li>
        <li><b>タブ:</b> タブがバーに収まり、多いときはスクロールでき、ドラッグで並べ替えられます。複数のタブを 1 つのファイルにまとめて保存できます。</li>
        <li><b>OpenStrand エージェント:</b> デザインを説明すると、エージェントが描いてくれます。結び目を手順ごとに描くこともできます。設定の「モデル」でモデルを選び、キーを追加してください。</li>
        <li><b>インターフェース音:</b> ボタン、メニュー、タブ、モードで短い音が鳴るようになりました。一般設定で変更やオフができます。</li>
        <li><b>回転モード:</b> 回転できる端に三角形が表示され、ダイヤルで回した角度がわかります。</li>
        <li><b>見た目を保つプロジェクト:</b> プロジェクトに描画設定が保存され、保存したときと同じ見た目で開きます。</li>
        <li><b>マスク:</b> マスクの消した部分が交差と一緒に動くようになり、「マスクを編集」がどのモードでも使えます。</li>
        <li><b>グループを複製:</b> コピーがレベル、重ね順、すべてのレイヤーのプロパティを保つようになりました。</li>
        <li><b>修正:</b> 制御点の影響を強くしてもストランドの端が折り返さなくなり、マスク付近の影がより正確になりました。</li>
    </ul>
    <hr>
    <!-- Chinese -->
    <h2 dir="ltr">欢迎使用 OpenStrandStudio 2.1</h2>
    <p>本程序将在您的计算机上安装 OpenStrandStudio。安装向导将引导您完成必要的步骤。</p>
    <p>版本 2.1 的新功能:</p>
    <ul>
        <li><b>层级:</b> 用“新建层级”把绳股放到不同层级上。遮罩永远不会切断更高层级上的绳股。设置中新增的“层级与遮罩”页面说明何时需要层级。</li>
        <li><b>拉紧组:</b> 像拉紧真正的绳结一样拉紧一个组的绳股。每个交叉点都保持原来的上下关系。</li>
        <li><b>更大的示例页面:</b> 139 个带图片的设计，可以用任何名称搜索。许多绳结还附有打结步骤。</li>
        <li><b>标签页:</b> 标签页现在会适应标签栏，过多时可以滚动，并可拖动调整顺序。多个标签页可以一起保存到一个文件中。</li>
        <li><b>OpenStrand 智能体:</b> 描述一个设计，智能体就会为你画出来，也可以一步一步画出一个绳结。在设置的“模型”中选择模型并添加你的密钥。</li>
        <li><b>界面音效:</b> 按钮、菜单、标签页和模式现在都会播放简短的音效。可以在常规设置中调整或关闭。</li>
        <li><b>旋转模式:</b> 三角形标出可以旋转的端点，表盘显示你转了多少。</li>
        <li><b>项目保持原样:</b> 项目现在会保存自己的绘图设置，打开时与保存时一模一样。</li>
        <li><b>遮罩:</b> 遮罩中擦除的部分现在会随交叉点一起移动，“编辑遮罩”在任何模式下都能使用。</li>
        <li><b>复制组:</b> 副本现在会保留层级、堆叠顺序和所有图层属性。</li>
        <li><b>修复:</b> 控制点影响力较高时绳股端点不再向回折叠，遮罩附近的阴影也更准确。</li>
    </ul>
</body>
</html>
EOF

# Create welcome.html  (welcome Spanish + localized sections). Template with #todo placeholders.
cat > "$RESOURCES_DIR/es.lproj/welcome.html" << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
</head>
<body>
    <!-- Spanish -->
    <h2 dir="ltr">Bienvenido a OpenStrandStudio 2.1</h2>
    <p>Este asistente instalará OpenStrandStudio en su equipo.</p>
    <p>Novedades de la versión 2.1:</p>
    <ul>
        <li><b>Niveles:</b> Con Nuevo Nivel colocas los cordones en niveles. Una máscara nunca corta un cordón de un nivel más alto. La nueva página Niveles y máscaras de la Configuración muestra cuándo necesitas uno.</li>
        <li><b>Estirar grupo:</b> Aprieta los cordones de un grupo como un nudo real. Cada cruce conserva lo que va arriba y lo que va abajo.</li>
        <li><b>Página de Ejemplos más grande:</b> 139 diseños con imagen, que encuentras por cualquiera de sus nombres. Muchos nudos traen sus pasos para atarlos.</li>
        <li><b>Pestañas:</b> Las pestañas ahora caben en la barra, se desplazan cuando hay muchas y se reordenan arrastrándolas. Puedes guardar varias pestañas juntas en un solo archivo.</li>
        <li><b>Agente OpenStrand:</b> Describe un diseño y el agente lo dibuja por ti, o dibuja un nudo paso a paso. Elige un modelo y añade tu clave en la Configuración, en Modelos.</li>
        <li><b>Sonidos de la interfaz:</b> Botones, menús, pestañas y modos reproducen ahora sonidos cortos. Ajústalos o apágalos en Configuración General.</li>
        <li><b>Modo Rotar:</b> Unos triángulos marcan los extremos que puedes girar, y un dial muestra cuánto has girado.</li>
        <li><b>Proyectos fieles:</b> Un proyecto guarda ahora sus ajustes de dibujo y se abre tal como lo guardaste.</li>
        <li><b>Máscaras:</b> Las partes borradas de una máscara ahora se mueven con su cruce, y Editar Máscara funciona en todos los modos.</li>
        <li><b>Duplicar Grupo:</b> La copia conserva ahora sus niveles, el orden de apilado y todas las propiedades de las capas.</li>
        <li><b>Correcciones:</b> Los extremos de los cordones ya no se doblan con una Influencia del Punto de Control alta, y las sombras junto a las máscaras son más precisas.</li>
    </ul>
    <hr>
    <!-- English -->
    <h2 dir="ltr">Welcome to OpenStrandStudio 2.1</h2>
    <p>This will install OpenStrandStudio on your computer. You will be guided through the steps necessary to install this software.</p>
    <p>What's New in Version 2.1:</p>
    <ul>
        <li><b>Levels:</b> Put strands on levels with New Level. A mask never cuts a strand on a higher level. The new Levels &amp; Masks page in Settings shows when you need one.</li>
        <li><b>Stretch Group:</b> Pull a group's strands tight like a real knot. Every crossing keeps its over and under.</li>
        <li><b>Bigger Samples Page:</b> 139 designs with pictures, found by any of their names. Many knots come with their tying steps.</li>
        <li><b>Tabs:</b> Tabs now fit the bar, scroll when there are many and can be dragged into a new order. Several tabs can be saved together in one file.</li>
        <li><b>OpenStrand Agent:</b> Describe a design and the agent draws it for you, or draws a knot step by step. Choose a model and add your key in Settings, under Models.</li>
        <li><b>Interface Sounds:</b> Buttons, menus, tabs and modes now play short sounds. Change them or turn them off in General Settings.</li>
        <li><b>Rotate Mode:</b> Triangles mark the ends you can rotate, and a dial shows how far you have turned.</li>
        <li><b>Projects Keep Their Look:</b> A project now saves its drawing settings, so it opens the way you saved it.</li>
        <li><b>Masks:</b> Erased parts of a mask now move with their crossing, and Edit Mask works in every mode.</li>
        <li><b>Duplicate Group:</b> The copy now keeps its levels, stacking order and every layer property.</li>
        <li><b>Fixes:</b> Strand ends no longer fold back at a high Control Point Influence, and shadows next to masks are more accurate.</li>
    </ul>
    <hr>
    <!-- French -->
    <h2 dir="ltr">Bienvenue dans OpenStrandStudio 2.1</h2>
    <p>Ceci va installer OpenStrandStudio sur votre ordinateur. Vous serez guidé à travers les étapes nécessaires.</p>
    <p>Nouveautés de la version 2.1 :</p>
    <ul>
        <li><b>Niveaux:</b> Placez les brins sur des niveaux avec Nouv. Niveau. Un masque ne coupe jamais un brin d'un niveau plus haut. La nouvelle page Niveaux et masques des Paramètres montre quand en ajouter un.</li>
        <li><b>Étirer le groupe:</b> Serrez les brins d'un groupe comme un vrai nœud. Chaque croisement garde son dessus et son dessous.</li>
        <li><b>Page Exemples agrandie:</b> 139 motifs avec image, trouvés par n'importe lequel de leurs noms. Beaucoup de nœuds viennent avec leurs étapes.</li>
        <li><b>Onglets:</b> Les onglets tiennent dans la barre, défilent quand ils sont nombreux et se réordonnent par glisser. Plusieurs onglets peuvent être enregistrés ensemble dans un seul fichier.</li>
        <li><b>Agent OpenStrand:</b> Décrivez un motif et l'agent le dessine pour vous, ou dessine un nœud étape par étape. Choisissez un modèle et ajoutez votre clé dans les Paramètres, sous Modèles.</li>
        <li><b>Sons de l'interface:</b> Boutons, menus, onglets et modes jouent maintenant de courts sons. Réglez-les ou coupez-les dans les Paramètres généraux.</li>
        <li><b>Mode Pivoter:</b> Des triangles marquent les extrémités que vous pouvez faire pivoter, et un cadran montre de combien vous avez tourné.</li>
        <li><b>Des projets fidèles:</b> Un projet enregistre maintenant ses réglages de dessin et s'ouvre tel que vous l'avez enregistré.</li>
        <li><b>Masques:</b> Les parties effacées d'un masque suivent maintenant leur croisement, et Éditer Masque fonctionne dans tous les modes.</li>
        <li><b>Dupliquer Groupe:</b> La copie garde maintenant ses niveaux, l'ordre d'empilement et toutes les propriétés des couches.</li>
        <li><b>Corrections:</b> Les extrémités des brins ne se replient plus avec une forte Influence du Point de Contrôle, et les ombres près des masques sont plus justes.</li>
    </ul>
    <hr>
    <!-- German -->
    <h2 dir="ltr">Willkommen bei OpenStrandStudio 2.1</h2>
    <p>Dies installiert OpenStrandStudio auf Ihrem Computer. Sie werden durch die notwendigen Schritte geführt.</p>
    <p>Neu in Version 2.1:</p>
    <ul>
        <li><b>Stufen:</b> Mit Neue Stufe legen Sie Stränge auf Stufen. Eine Maske schneidet nie einen Strang auf einer höheren Stufe. Die neue Seite Stufen &amp; Masken in den Einstellungen zeigt, wann Sie eine brauchen.</li>
        <li><b>Gruppe straffen:</b> Ziehen Sie die Stränge einer Gruppe fest wie einen echten Knoten. Jede Kreuzung behält ihr Oben und Unten.</li>
        <li><b>Größere Beispielseite:</b> 139 Entwürfe mit Bild, auffindbar unter jedem ihrer Namen. Viele Knoten kommen mit ihren Knüpfschritten.</li>
        <li><b>Tabs:</b> Tabs passen jetzt in die Leiste, scrollen, wenn es viele sind, und lassen sich durch Ziehen neu ordnen. Mehrere Tabs lassen sich zusammen in einer Datei speichern.</li>
        <li><b>OpenStrand-Agent:</b> Beschreiben Sie einen Entwurf, und der Agent zeichnet ihn für Sie oder zeichnet einen Knoten Schritt für Schritt. Wählen Sie ein Modell und tragen Sie Ihren Schlüssel in den Einstellungen unter Modelle ein.</li>
        <li><b>Oberflächenklänge:</b> Schaltflächen, Menüs, Tabs und Modi spielen jetzt kurze Klänge. In den Einstellungen können Sie sie ändern oder ausschalten.</li>
        <li><b>Modus Drehen:</b> Dreiecke markieren die Enden, die Sie drehen können, und eine Skala zeigt, wie weit Sie gedreht haben.</li>
        <li><b>Projekte behalten ihr Aussehen:</b> Ein Projekt speichert jetzt seine Zeicheneinstellungen und öffnet sich so, wie Sie es gespeichert haben.</li>
        <li><b>Masken:</b> Radierte Stellen einer Maske bewegen sich jetzt mit ihrer Kreuzung, und Maske bearbeiten funktioniert in jedem Modus.</li>
        <li><b>Gruppe duplizieren:</b> Die Kopie behält jetzt ihre Stufen, die Stapelreihenfolge und alle Ebeneneigenschaften.</li>
        <li><b>Fehlerbehebungen:</b> Strangenden klappen bei hohem Kontrollpunkt-Einfluss nicht mehr zurück, und Schatten neben Masken sind genauer.</li>
    </ul>
    <hr>
    <!-- Italian -->
    <h2 dir="ltr">Benvenuto in OpenStrandStudio 2.1</h2>
    <p>Questa procedura installerà OpenStrandStudio sul tuo computer.</p>
    <p>Novità della versione 2.1:</p>
    <ul>
        <li><b>Piani:</b> Con Nuovo Piano metti i trefoli su piani diversi. Una maschera non taglia mai un trefolo di un piano più alto. La nuova pagina Piani e maschere nelle Impostazioni mostra quando ne serve uno.</li>
        <li><b>Tendi gruppo:</b> Stringi i trefoli di un gruppo come un vero nodo. Ogni incrocio mantiene il suo sopra e sotto.</li>
        <li><b>Pagina Esempi più grande:</b> 139 disegni con immagine, che trovi con qualsiasi loro nome. Molti nodi hanno i passaggi per farli.</li>
        <li><b>Schede:</b> Le schede ora stanno nella barra, scorrono quando sono tante e si riordinano trascinandole. Più schede si possono salvare insieme in un solo file.</li>
        <li><b>Agente OpenStrand:</b> Descrivi un disegno e l'agente lo disegna per te, o disegna un nodo passo per passo. Scegli un modello e aggiungi la tua chiave nelle Impostazioni, alla voce Modelli.</li>
        <li><b>Suoni dell'interfaccia:</b> Pulsanti, menu, schede e modalità ora riproducono brevi suoni. Regolali o disattivali in Impostazioni Generali.</li>
        <li><b>Modalità Ruota:</b> Dei triangoli segnano le estremità che puoi ruotare, e un quadrante mostra di quanto hai girato.</li>
        <li><b>Progetti fedeli:</b> Un progetto ora salva le sue impostazioni di disegno e si apre come l'hai salvato.</li>
        <li><b>Maschere:</b> Le parti cancellate di una maschera ora seguono il loro incrocio, e Modifica Maschera funziona in ogni modalità.</li>
        <li><b>Duplica Gruppo:</b> La copia ora mantiene i piani, l'ordine di sovrapposizione e tutte le proprietà dei livelli.</li>
        <li><b>Correzioni:</b> Le estremità dei trefoli non si ripiegano più con un'alta Influenza Punto di Controllo, e le ombre vicino alle maschere sono più precise.</li>
    </ul>
    <hr>
    <!-- Portuguese -->
    <h2 dir="ltr">Bem-vindo ao OpenStrandStudio 2.1</h2>
    <p>Este assistente instalará o OpenStrandStudio no seu computador.</p>
    <p>Novidades da versão 2.1:</p>
    <ul>
        <li><b>Níveis:</b> Com Novo Nível, as mechas ficam em níveis. Uma máscara nunca corta uma mecha de um nível mais alto. A nova página Níveis e máscaras nas Configurações mostra quando usar um.</li>
        <li><b>Esticar grupo:</b> Aperte as mechas de um grupo como um nó de verdade. Cada cruzamento mantém o que fica por cima e por baixo.</li>
        <li><b>Página de Exemplos maior:</b> 139 desenhos com imagem, encontrados por qualquer um dos seus nomes. Muitos nós vêm com os passos para atá-los.</li>
        <li><b>Abas:</b> As abas agora cabem na barra, rolam quando são muitas e podem ser arrastadas para mudar a ordem. Várias abas podem ser salvas juntas num só arquivo.</li>
        <li><b>Agente OpenStrand:</b> Descreva um desenho e o agente o desenha para você, ou desenha um nó passo a passo. Escolha um modelo e adicione a sua chave nas Configurações, em Modelos.</li>
        <li><b>Sons da interface:</b> Botões, menus, abas e modos tocam agora sons curtos. Ajuste-os ou desligue-os em Configurações Gerais.</li>
        <li><b>Modo Girar:</b> Triângulos marcam as pontas que pode girar, e um mostrador mostra quanto já girou.</li>
        <li><b>Projetos fiéis:</b> Um projeto agora salva as suas configurações de desenho e abre como foi salvo.</li>
        <li><b>Máscaras:</b> As partes apagadas de uma máscara agora acompanham o seu cruzamento, e Editar Máscara funciona em todos os modos.</li>
        <li><b>Duplicar Grupo:</b> A cópia agora mantém os níveis, a ordem de empilhamento e todas as propriedades das camadas.</li>
        <li><b>Correções:</b> As pontas das mechas já não se dobram com uma Influência do Ponto de Controle alta, e as sombras junto às máscaras estão mais precisas.</li>
    </ul>
    <hr>
    <!-- Hebrew -->
    <div dir="rtl">
    <h2>&#x05D1;&#x05E8;&#x05D5;&#x05DB;&#x05D9;&#x05DD; &#x05D4;&#x05D1;&#x05D0;&#x05D9;&#x05DD; &#x05DC;-OpenStrandStudio 2.1</h2>
    <p>&#x05D0;&#x05E9;&#x05E3; &#x05D6;&#x05D4; &#x05D9;&#x05EA;&#x05E7;&#x05D9;&#x05DF; &#x05D0;&#x05EA; OpenStrandStudio &#x05D1;&#x05DE;&#x05D7;&#x05E9;&#x05D1; &#x05E9;&#x05DC;&#x05DA;.</p>
    <p>&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9; &#x05D1;&#x05D2;&#x05E8;&#x05E1;&#x05D4; 2.1:</p>
    <ul>
        <li><b>&#x05E8;&#x05DE;&#x05D5;&#x05EA;:</b> &#x05E2;&#x05DD; &#x05F4;&#x05E8;&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9;&#x05D4;&#x05F4; &#x05DE;&#x05E0;&#x05D9;&#x05D7;&#x05D9;&#x05DD; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05D1;&#x05E8;&#x05DE;&#x05D5;&#x05EA;. &#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D0;&#x05E3; &#x05E4;&#x05E2;&#x05DD; &#x05DC;&#x05D0; &#x05D7;&#x05D5;&#x05EA;&#x05DB;&#x05EA; &#x05D7;&#x05D5;&#x05D8; &#x05E9;&#x05E0;&#x05DE;&#x05E6;&#x05D0; &#x05D1;&#x05E8;&#x05DE;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4; &#x05D9;&#x05D5;&#x05EA;&#x05E8;. &#x05D4;&#x05D3;&#x05E3; &#x05D4;&#x05D7;&#x05D3;&#x05E9; &#x05F4;&#x05E8;&#x05DE;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;&#x05F4; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DE;&#x05EA;&#x05D9; &#x05E6;&#x05E8;&#x05D9;&#x05DA; &#x05E8;&#x05DE;&#x05D4;.</li>
        <li><b>&#x05DE;&#x05EA;&#x05D9;&#x05D7;&#x05EA; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05DE;&#x05D5;&#x05EA;&#x05D7;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4; &#x05DB;&#x05DE;&#x05D5; &#x05E7;&#x05E9;&#x05E8; &#x05D0;&#x05DE;&#x05D9;&#x05EA;&#x05D9;. &#x05DB;&#x05DC; &#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05EA; &#x05E2;&#x05DC; &#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05E2;&#x05DC; &#x05D5;&#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05EA;&#x05D7;&#x05EA;.</li>
        <li><b>&#x05D3;&#x05E3; &#x05D3;&#x05D5;&#x05D2;&#x05DE;&#x05D0;&#x05D5;&#x05EA; &#x05D2;&#x05D3;&#x05D5;&#x05DC; &#x05D9;&#x05D5;&#x05EA;&#x05E8;:</b> 139 &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1;&#x05D9;&#x05DD; &#x05E2;&#x05DD; &#x05EA;&#x05DE;&#x05D5;&#x05E0;&#x05D4;, &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05DE;&#x05E6;&#x05D5;&#x05D0; &#x05D1;&#x05DB;&#x05DC; &#x05D0;&#x05D7;&#x05D3; &#x05DE;&#x05D4;&#x05E9;&#x05DE;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;. &#x05DC;&#x05E7;&#x05E9;&#x05E8;&#x05D9;&#x05DD; &#x05E8;&#x05D1;&#x05D9;&#x05DD; &#x05D9;&#x05E9; &#x05D2;&#x05DD; &#x05E9;&#x05DC;&#x05D1;&#x05D9; &#x05E7;&#x05E9;&#x05D9;&#x05E8;&#x05D4;.</li>
        <li><b>&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA;:</b> &#x05D4;&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05E0;&#x05DB;&#x05E0;&#x05E1;&#x05D5;&#x05EA; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D1;&#x05E1;&#x05E8;&#x05D2;&#x05DC;, &#x05E0;&#x05D2;&#x05DC;&#x05DC;&#x05D5;&#x05EA; &#x05DB;&#x05E9;&#x05D9;&#x05E9; &#x05D4;&#x05E8;&#x05D1;&#x05D4;, &#x05D5;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05D2;&#x05E8;&#x05D5;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05DF; &#x05DB;&#x05D3;&#x05D9; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05EA; &#x05D4;&#x05E1;&#x05D3;&#x05E8;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05DE;&#x05D5;&#x05E8; &#x05DB;&#x05DE;&#x05D4; &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D9;&#x05D7;&#x05D3; &#x05D1;&#x05E7;&#x05D5;&#x05D1;&#x05E5; &#x05D0;&#x05D7;&#x05D3;.</li>
        <li><b>&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05E9;&#x05DC; OpenStrand:</b> &#x05DE;&#x05EA;&#x05D0;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1; &#x05D5;&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05D5; &#x05D1;&#x05E9;&#x05D1;&#x05D9;&#x05DC;&#x05DB;&#x05DD;, &#x05D0;&#x05D5; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05E7;&#x05E9;&#x05E8; &#x05E9;&#x05DC;&#x05D1; &#x05D0;&#x05D7;&#x05E8; &#x05E9;&#x05DC;&#x05D1;. &#x05D1;&#x05D5;&#x05D7;&#x05E8;&#x05D9;&#x05DD; &#x05DE;&#x05D5;&#x05D3;&#x05DC; &#x05D5;&#x05DE;&#x05D5;&#x05E1;&#x05D9;&#x05E4;&#x05D9;&#x05DD; &#x05DE;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA;, &#x05EA;&#x05D7;&#x05EA; &#x05F4;&#x05DE;&#x05D5;&#x05D3;&#x05DC;&#x05D9;&#x05DD;&#x05F4;.</li>
        <li><b>&#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9; &#x05DE;&#x05DE;&#x05E9;&#x05E7;:</b> &#x05DB;&#x05E4;&#x05EA;&#x05D5;&#x05E8;&#x05D9;&#x05DD;, &#x05EA;&#x05E4;&#x05E8;&#x05D9;&#x05D8;&#x05D9;&#x05DD;, &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E6;&#x05D1;&#x05D9;&#x05DD; &#x05DE;&#x05E9;&#x05DE;&#x05D9;&#x05E2;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9;&#x05DD; &#x05E7;&#x05E6;&#x05E8;&#x05D9;&#x05DD;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05D5; &#x05DC;&#x05DB;&#x05D1;&#x05D5;&#x05EA; &#x05D0;&#x05D5;&#x05EA;&#x05DD; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05DB;&#x05DC;&#x05DC;&#x05D9;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05DE;&#x05E6;&#x05D1; &#x05E1;&#x05D9;&#x05D1;&#x05D5;&#x05D1;:</b> &#x05DE;&#x05E9;&#x05D5;&#x05DC;&#x05E9;&#x05D9;&#x05DD; &#x05DE;&#x05E1;&#x05DE;&#x05E0;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E1;&#x05D5;&#x05D1;&#x05D1;, &#x05D5;&#x05D7;&#x05D5;&#x05D2;&#x05D4; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DB;&#x05DE;&#x05D4; &#x05E1;&#x05D5;&#x05D1;&#x05D1;&#x05EA;&#x05DD;.</li>
        <li><b>&#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05DC; &#x05D4;&#x05DE;&#x05E8;&#x05D0;&#x05D4;:</b> &#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D0;&#x05EA; &#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05E6;&#x05D9;&#x05D5;&#x05E8; &#x05E9;&#x05DC;&#x05D5; &#x05D5;&#x05E0;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D3;&#x05D9;&#x05D5;&#x05E7; &#x05DB;&#x05E4;&#x05D9; &#x05E9;&#x05E9;&#x05DE;&#x05E8;&#x05EA;&#x05DD; &#x05D0;&#x05D5;&#x05EA;&#x05D5;.</li>
        <li><b>&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;:</b> &#x05D7;&#x05DC;&#x05E7;&#x05D9;&#x05DD; &#x05E9;&#x05E0;&#x05DE;&#x05D7;&#x05E7;&#x05D5; &#x05DE;&#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D6;&#x05D6;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DD; &#x05D4;&#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;, &#x05D5;&#x05F4;&#x05E2;&#x05E8;&#x05D5;&#x05DA; &#x05DE;&#x05E1;&#x05DB;&#x05D4;&#x05F4; &#x05E2;&#x05D5;&#x05D1;&#x05D3; &#x05D1;&#x05DB;&#x05DC; &#x05DE;&#x05E6;&#x05D1;.</li>
        <li><b>&#x05E9;&#x05DB;&#x05E4;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05D4;&#x05E2;&#x05D5;&#x05EA;&#x05E7; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DC; &#x05D4;&#x05E8;&#x05DE;&#x05D5;&#x05EA;, &#x05E2;&#x05DC; &#x05E1;&#x05D3;&#x05E8; &#x05D4;&#x05E2;&#x05E8;&#x05D9;&#x05DE;&#x05D4; &#x05D5;&#x05E2;&#x05DC; &#x05DB;&#x05DC; &#x05DE;&#x05D0;&#x05E4;&#x05D9;&#x05D9;&#x05E0;&#x05D9; &#x05D4;&#x05E9;&#x05DB;&#x05D1;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05EA;&#x05D9;&#x05E7;&#x05D5;&#x05E0;&#x05D9;&#x05DD;:</b> &#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05DC; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05DB;&#x05D1;&#x05E8; &#x05DC;&#x05D0; &#x05DE;&#x05EA;&#x05E7;&#x05E4;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D0;&#x05D7;&#x05D5;&#x05E8; &#x05DB;&#x05E9;&#x05D4;&#x05E9;&#x05E4;&#x05E2;&#x05EA; &#x05E0;&#x05E7;&#x05D5;&#x05D3;&#x05EA; &#x05D4;&#x05D1;&#x05E7;&#x05E8;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4;, &#x05D5;&#x05D4;&#x05E6;&#x05DC;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D9;&#x05D3; &#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA; &#x05DE;&#x05D3;&#x05D5;&#x05D9;&#x05E7;&#x05D9;&#x05DD; &#x05D9;&#x05D5;&#x05EA;&#x05E8;.</li>
    </ul>
    </div>
    <hr>
    <!-- Russian -->
    <h2 dir="ltr">Добро пожаловать в OpenStrandStudio 2.1</h2>
    <p>Эта программа установит OpenStrandStudio на ваш компьютер. Вы пройдёте все необходимые шаги установки.</p>
    <p>Что нового в версии 2.1:</p>
    <ul>
        <li><b>Уровни:</b> Кнопкой «Новый уровень» пряди раскладываются по уровням. Маска никогда не режет прядь на более высоком уровне. Новая страница «Уровни и маски» в настройках показывает, когда нужен уровень.</li>
        <li><b>Затянуть группу:</b> Затяните пряди группы, как настоящий узел. Каждое пересечение сохраняет, что сверху и что снизу.</li>
        <li><b>Больше примеров:</b> 139 узоров с картинками, которые находятся по любому их названию. У многих узлов есть шаги завязывания.</li>
        <li><b>Вкладки:</b> Вкладки теперь помещаются на панели, прокручиваются, когда их много, и переставляются перетаскиванием. Несколько вкладок можно сохранить вместе в одном файле.</li>
        <li><b>Агент OpenStrand:</b> Опишите узор, и агент нарисует его за вас или нарисует узел шаг за шагом. Выберите модель и добавьте ключ в настройках, в разделе «Модели».</li>
        <li><b>Звуки интерфейса:</b> Кнопки, меню, вкладки и режимы теперь издают короткие звуки. Настроить или выключить их можно в общих настройках.</li>
        <li><b>Режим «Вращать»:</b> Треугольники отмечают концы, которые можно повернуть, а шкала показывает, на сколько вы повернули.</li>
        <li><b>Проекты сохраняют вид:</b> Проект теперь сохраняет свои настройки рисования и открывается таким, каким вы его сохранили.</li>
        <li><b>Маски:</b> Стёртые части маски теперь двигаются вместе со своим пересечением, а «Изменить маску» работает в любом режиме.</li>
        <li><b>Дублировать группу:</b> Копия теперь сохраняет уровни, порядок наложения и все свойства слоёв.</li>
        <li><b>Исправления:</b> Концы прядей больше не загибаются назад при сильном влиянии контрольных точек, а тени рядом с масками стали точнее.</li>
    </ul>
    <hr>
    <!-- Finnish -->
    <h2 dir="ltr">Tervetuloa OpenStrandStudio 2.1 -ohjelmaan</h2>
    <p>Tämä asentaa OpenStrandStudion tietokoneellesi. Sinut opastetaan asennuksen vaiheiden läpi.</p>
    <p>Mitä uutta versiossa 2.1:</p>
    <ul>
        <li><b>Kerrokset:</b> Uusi kerros -painikkeella säikeet sijoitetaan kerroksiin. Maski ei koskaan leikkaa ylemmän kerroksen säiettä. Asetusten uusi Kerrokset ja maskit -sivu näyttää, milloin kerros tarvitaan.</li>
        <li><b>Kiristä ryhmä:</b> Kiristä ryhmän säikeet kuin oikea solmu. Jokainen risteys säilyttää sen, mikä on päällä ja mikä alla.</li>
        <li><b>Laajempi esimerkkisivu:</b> 139 kuviota kuvineen, ja ne löytyvät millä tahansa nimellään. Monessa solmussa on mukana sitomisen vaiheet.</li>
        <li><b>Välilehdet:</b> Välilehdet mahtuvat nyt palkkiin, vierivät kun niitä on paljon, ja niiden järjestystä voi muuttaa vetämällä. Useita välilehtiä voi tallentaa yhdessä samaan tiedostoon.</li>
        <li><b>OpenStrand-agentti:</b> Kuvaile kuvio, niin agentti piirtää sen puolestasi tai piirtää solmun vaihe vaiheelta. Valitse malli ja lisää avaimesi asetuksissa, kohdassa Mallit.</li>
        <li><b>Käyttöliittymän äänet:</b> Painikkeet, valikot, välilehdet ja tilat soittavat nyt lyhyitä ääniä. Säädä tai mykistä ne Yleisissä asetuksissa.</li>
        <li><b>Kierrä-tila:</b> Kolmiot merkitsevät päät, joita voit kiertää, ja asteikko näyttää, kuinka paljon olet kiertänyt.</li>
        <li><b>Projektit säilyttävät ulkoasunsa:</b> Projekti tallentaa nyt piirtoasetuksensa ja aukeaa sellaisena kuin sen tallensit.</li>
        <li><b>Maskit:</b> Maskista pyyhityt kohdat liikkuvat nyt risteyksensä mukana, ja Muokkaa maskia toimii kaikissa tiloissa.</li>
        <li><b>Monista ryhmä:</b> Kopio säilyttää nyt kerroksensa, pinoamisjärjestyksen ja kaikki tasojen ominaisuudet.</li>
        <li><b>Korjaukset:</b> Säikeiden päät eivät enää taitu takaisin, kun ohjauspisteen vaikutus on suuri, ja varjot maskien vieressä ovat tarkempia.</li>
    </ul>
    <hr>
    <!-- Swedish -->
    <h2 dir="ltr">Välkommen till OpenStrandStudio 2.1</h2>
    <p>Detta installerar OpenStrandStudio på din dator. Du guidas genom stegen som behövs för att installera programmet.</p>
    <p>Nyheter i version 2.1:</p>
    <ul>
        <li><b>Nivåer:</b> Med Ny nivå lägger du strängar på nivåer. En mask skär aldrig en sträng på en högre nivå. Den nya sidan Nivåer och masker i Inställningar visar när du behöver en.</li>
        <li><b>Sträck gruppen:</b> Dra åt en grupps strängar som en riktig knut. Varje korsning behåller vad som ligger över och under.</li>
        <li><b>Större exempelsida:</b> 139 mönster med bild, som du hittar under vilket av deras namn som helst. Många knutar har med stegen för att knyta dem.</li>
        <li><b>Flikar:</b> Flikarna får nu plats i fältet, rullar när de är många och kan dras till en ny ordning. Flera flikar kan sparas tillsammans i en fil.</li>
        <li><b>OpenStrand-agenten:</b> Beskriv ett mönster så ritar agenten det åt dig, eller ritar en knut steg för steg. Välj en modell och lägg till din nyckel i Inställningar, under Modeller.</li>
        <li><b>Gränssnittsljud:</b> Knappar, menyer, flikar och lägen spelar nu korta ljud. Ändra eller stäng av dem i Allmänna inställningar.</li>
        <li><b>Läget Rotera:</b> Trianglar markerar ändarna du kan rotera, och en skala visar hur långt du har vridit.</li>
        <li><b>Projekt behåller sitt utseende:</b> Ett projekt sparar nu sina ritinställningar och öppnas som du sparade det.</li>
        <li><b>Masker:</b> Raderade delar av en mask följer nu med sin korsning, och Redigera mask fungerar i alla lägen.</li>
        <li><b>Duplicera grupp:</b> Kopian behåller nu sina nivåer, staplingsordningen och alla lagrens egenskaper.</li>
        <li><b>Åtgärdade fel:</b> Strängändar viker sig inte längre tillbaka vid högt inflytande för kontrollpunkterna, och skuggor intill masker är mer exakta.</li>
    </ul>
    <hr>
    <!-- Japanese -->
    <h2 dir="ltr">OpenStrandStudio 2.1 へようこそ</h2>
    <p>このプログラムは OpenStrandStudio をお使いのコンピューターにインストールします。インストールに必要な手順を順に案内します。</p>
    <p>バージョン 2.1 の新機能:</p>
    <ul>
        <li><b>レベル:</b> 「新しいレベル」でストランドをレベルに分けられます。マスクが上のレベルのストランドを切ることはありません。設定の新しい「レベルとマスク」ページで、レベルが必要な場面を説明しています。</li>
        <li><b>グループを引き締める:</b> グループのストランドを本物の結び目のように引き締めます。どの交差も上下の順番を保ちます。</li>
        <li><b>サンプルページの拡充:</b> 画像付きの 139 のデザインを、どの呼び名でも検索できます。多くの結び目には結び方の手順も付いています。</li>
        <li><b>タブ:</b> タブがバーに収まり、多いときはスクロールでき、ドラッグで並べ替えられます。複数のタブを 1 つのファイルにまとめて保存できます。</li>
        <li><b>OpenStrand エージェント:</b> デザインを説明すると、エージェントが描いてくれます。結び目を手順ごとに描くこともできます。設定の「モデル」でモデルを選び、キーを追加してください。</li>
        <li><b>インターフェース音:</b> ボタン、メニュー、タブ、モードで短い音が鳴るようになりました。一般設定で変更やオフができます。</li>
        <li><b>回転モード:</b> 回転できる端に三角形が表示され、ダイヤルで回した角度がわかります。</li>
        <li><b>見た目を保つプロジェクト:</b> プロジェクトに描画設定が保存され、保存したときと同じ見た目で開きます。</li>
        <li><b>マスク:</b> マスクの消した部分が交差と一緒に動くようになり、「マスクを編集」がどのモードでも使えます。</li>
        <li><b>グループを複製:</b> コピーがレベル、重ね順、すべてのレイヤーのプロパティを保つようになりました。</li>
        <li><b>修正:</b> 制御点の影響を強くしてもストランドの端が折り返さなくなり、マスク付近の影がより正確になりました。</li>
    </ul>
    <hr>
    <!-- Chinese -->
    <h2 dir="ltr">欢迎使用 OpenStrandStudio 2.1</h2>
    <p>本程序将在您的计算机上安装 OpenStrandStudio。安装向导将引导您完成必要的步骤。</p>
    <p>版本 2.1 的新功能:</p>
    <ul>
        <li><b>层级:</b> 用“新建层级”把绳股放到不同层级上。遮罩永远不会切断更高层级上的绳股。设置中新增的“层级与遮罩”页面说明何时需要层级。</li>
        <li><b>拉紧组:</b> 像拉紧真正的绳结一样拉紧一个组的绳股。每个交叉点都保持原来的上下关系。</li>
        <li><b>更大的示例页面:</b> 139 个带图片的设计，可以用任何名称搜索。许多绳结还附有打结步骤。</li>
        <li><b>标签页:</b> 标签页现在会适应标签栏，过多时可以滚动，并可拖动调整顺序。多个标签页可以一起保存到一个文件中。</li>
        <li><b>OpenStrand 智能体:</b> 描述一个设计，智能体就会为你画出来，也可以一步一步画出一个绳结。在设置的“模型”中选择模型并添加你的密钥。</li>
        <li><b>界面音效:</b> 按钮、菜单、标签页和模式现在都会播放简短的音效。可以在常规设置中调整或关闭。</li>
        <li><b>旋转模式:</b> 三角形标出可以旋转的端点，表盘显示你转了多少。</li>
        <li><b>项目保持原样:</b> 项目现在会保存自己的绘图设置，打开时与保存时一模一样。</li>
        <li><b>遮罩:</b> 遮罩中擦除的部分现在会随交叉点一起移动，“编辑遮罩”在任何模式下都能使用。</li>
        <li><b>复制组:</b> 副本现在会保留层级、堆叠顺序和所有图层属性。</li>
        <li><b>修复:</b> 控制点影响力较高时绳股端点不再向回折叠，遮罩附近的阴影也更准确。</li>
    </ul>
</body>
</html>
EOF

# Create welcome.html  (welcome Portuguese + localized sections). Template with #todo placeholders.
cat > "$RESOURCES_DIR/pt.lproj/welcome.html" << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
</head>
<body>
    <!-- Portuguese -->
    <h2 dir="ltr">Bem-vindo ao OpenStrandStudio 2.1</h2>
    <p>Este assistente instalará o OpenStrandStudio no seu computador.</p>
    <p>Novidades da versão 2.1:</p>
    <ul>
        <li><b>Níveis:</b> Com Novo Nível, as mechas ficam em níveis. Uma máscara nunca corta uma mecha de um nível mais alto. A nova página Níveis e máscaras nas Configurações mostra quando usar um.</li>
        <li><b>Esticar grupo:</b> Aperte as mechas de um grupo como um nó de verdade. Cada cruzamento mantém o que fica por cima e por baixo.</li>
        <li><b>Página de Exemplos maior:</b> 139 desenhos com imagem, encontrados por qualquer um dos seus nomes. Muitos nós vêm com os passos para atá-los.</li>
        <li><b>Abas:</b> As abas agora cabem na barra, rolam quando são muitas e podem ser arrastadas para mudar a ordem. Várias abas podem ser salvas juntas num só arquivo.</li>
        <li><b>Agente OpenStrand:</b> Descreva um desenho e o agente o desenha para você, ou desenha um nó passo a passo. Escolha um modelo e adicione a sua chave nas Configurações, em Modelos.</li>
        <li><b>Sons da interface:</b> Botões, menus, abas e modos tocam agora sons curtos. Ajuste-os ou desligue-os em Configurações Gerais.</li>
        <li><b>Modo Girar:</b> Triângulos marcam as pontas que pode girar, e um mostrador mostra quanto já girou.</li>
        <li><b>Projetos fiéis:</b> Um projeto agora salva as suas configurações de desenho e abre como foi salvo.</li>
        <li><b>Máscaras:</b> As partes apagadas de uma máscara agora acompanham o seu cruzamento, e Editar Máscara funciona em todos os modos.</li>
        <li><b>Duplicar Grupo:</b> A cópia agora mantém os níveis, a ordem de empilhamento e todas as propriedades das camadas.</li>
        <li><b>Correções:</b> As pontas das mechas já não se dobram com uma Influência do Ponto de Controle alta, e as sombras junto às máscaras estão mais precisas.</li>
    </ul>
    <hr>
    <!-- English -->
    <h2 dir="ltr">Welcome to OpenStrandStudio 2.1</h2>
    <p>This will install OpenStrandStudio on your computer. You will be guided through the steps necessary to install this software.</p>
    <p>What's New in Version 2.1:</p>
    <ul>
        <li><b>Levels:</b> Put strands on levels with New Level. A mask never cuts a strand on a higher level. The new Levels &amp; Masks page in Settings shows when you need one.</li>
        <li><b>Stretch Group:</b> Pull a group's strands tight like a real knot. Every crossing keeps its over and under.</li>
        <li><b>Bigger Samples Page:</b> 139 designs with pictures, found by any of their names. Many knots come with their tying steps.</li>
        <li><b>Tabs:</b> Tabs now fit the bar, scroll when there are many and can be dragged into a new order. Several tabs can be saved together in one file.</li>
        <li><b>OpenStrand Agent:</b> Describe a design and the agent draws it for you, or draws a knot step by step. Choose a model and add your key in Settings, under Models.</li>
        <li><b>Interface Sounds:</b> Buttons, menus, tabs and modes now play short sounds. Change them or turn them off in General Settings.</li>
        <li><b>Rotate Mode:</b> Triangles mark the ends you can rotate, and a dial shows how far you have turned.</li>
        <li><b>Projects Keep Their Look:</b> A project now saves its drawing settings, so it opens the way you saved it.</li>
        <li><b>Masks:</b> Erased parts of a mask now move with their crossing, and Edit Mask works in every mode.</li>
        <li><b>Duplicate Group:</b> The copy now keeps its levels, stacking order and every layer property.</li>
        <li><b>Fixes:</b> Strand ends no longer fold back at a high Control Point Influence, and shadows next to masks are more accurate.</li>
    </ul>
    <hr>
    <!-- French -->
    <h2 dir="ltr">Bienvenue dans OpenStrandStudio 2.1</h2>
    <p>Ceci va installer OpenStrandStudio sur votre ordinateur. Vous serez guidé à travers les étapes nécessaires.</p>
    <p>Nouveautés de la version 2.1 :</p>
    <ul>
        <li><b>Niveaux:</b> Placez les brins sur des niveaux avec Nouv. Niveau. Un masque ne coupe jamais un brin d'un niveau plus haut. La nouvelle page Niveaux et masques des Paramètres montre quand en ajouter un.</li>
        <li><b>Étirer le groupe:</b> Serrez les brins d'un groupe comme un vrai nœud. Chaque croisement garde son dessus et son dessous.</li>
        <li><b>Page Exemples agrandie:</b> 139 motifs avec image, trouvés par n'importe lequel de leurs noms. Beaucoup de nœuds viennent avec leurs étapes.</li>
        <li><b>Onglets:</b> Les onglets tiennent dans la barre, défilent quand ils sont nombreux et se réordonnent par glisser. Plusieurs onglets peuvent être enregistrés ensemble dans un seul fichier.</li>
        <li><b>Agent OpenStrand:</b> Décrivez un motif et l'agent le dessine pour vous, ou dessine un nœud étape par étape. Choisissez un modèle et ajoutez votre clé dans les Paramètres, sous Modèles.</li>
        <li><b>Sons de l'interface:</b> Boutons, menus, onglets et modes jouent maintenant de courts sons. Réglez-les ou coupez-les dans les Paramètres généraux.</li>
        <li><b>Mode Pivoter:</b> Des triangles marquent les extrémités que vous pouvez faire pivoter, et un cadran montre de combien vous avez tourné.</li>
        <li><b>Des projets fidèles:</b> Un projet enregistre maintenant ses réglages de dessin et s'ouvre tel que vous l'avez enregistré.</li>
        <li><b>Masques:</b> Les parties effacées d'un masque suivent maintenant leur croisement, et Éditer Masque fonctionne dans tous les modes.</li>
        <li><b>Dupliquer Groupe:</b> La copie garde maintenant ses niveaux, l'ordre d'empilement et toutes les propriétés des couches.</li>
        <li><b>Corrections:</b> Les extrémités des brins ne se replient plus avec une forte Influence du Point de Contrôle, et les ombres près des masques sont plus justes.</li>
    </ul>
    <hr>
    <!-- German -->
    <h2 dir="ltr">Willkommen bei OpenStrandStudio 2.1</h2>
    <p>Dies installiert OpenStrandStudio auf Ihrem Computer. Sie werden durch die notwendigen Schritte geführt.</p>
    <p>Neu in Version 2.1:</p>
    <ul>
        <li><b>Stufen:</b> Mit Neue Stufe legen Sie Stränge auf Stufen. Eine Maske schneidet nie einen Strang auf einer höheren Stufe. Die neue Seite Stufen &amp; Masken in den Einstellungen zeigt, wann Sie eine brauchen.</li>
        <li><b>Gruppe straffen:</b> Ziehen Sie die Stränge einer Gruppe fest wie einen echten Knoten. Jede Kreuzung behält ihr Oben und Unten.</li>
        <li><b>Größere Beispielseite:</b> 139 Entwürfe mit Bild, auffindbar unter jedem ihrer Namen. Viele Knoten kommen mit ihren Knüpfschritten.</li>
        <li><b>Tabs:</b> Tabs passen jetzt in die Leiste, scrollen, wenn es viele sind, und lassen sich durch Ziehen neu ordnen. Mehrere Tabs lassen sich zusammen in einer Datei speichern.</li>
        <li><b>OpenStrand-Agent:</b> Beschreiben Sie einen Entwurf, und der Agent zeichnet ihn für Sie oder zeichnet einen Knoten Schritt für Schritt. Wählen Sie ein Modell und tragen Sie Ihren Schlüssel in den Einstellungen unter Modelle ein.</li>
        <li><b>Oberflächenklänge:</b> Schaltflächen, Menüs, Tabs und Modi spielen jetzt kurze Klänge. In den Einstellungen können Sie sie ändern oder ausschalten.</li>
        <li><b>Modus Drehen:</b> Dreiecke markieren die Enden, die Sie drehen können, und eine Skala zeigt, wie weit Sie gedreht haben.</li>
        <li><b>Projekte behalten ihr Aussehen:</b> Ein Projekt speichert jetzt seine Zeicheneinstellungen und öffnet sich so, wie Sie es gespeichert haben.</li>
        <li><b>Masken:</b> Radierte Stellen einer Maske bewegen sich jetzt mit ihrer Kreuzung, und Maske bearbeiten funktioniert in jedem Modus.</li>
        <li><b>Gruppe duplizieren:</b> Die Kopie behält jetzt ihre Stufen, die Stapelreihenfolge und alle Ebeneneigenschaften.</li>
        <li><b>Fehlerbehebungen:</b> Strangenden klappen bei hohem Kontrollpunkt-Einfluss nicht mehr zurück, und Schatten neben Masken sind genauer.</li>
    </ul>
    <hr>
    <!-- Italian -->
    <h2 dir="ltr">Benvenuto in OpenStrandStudio 2.1</h2>
    <p>Questa procedura installerà OpenStrandStudio sul tuo computer.</p>
    <p>Novità della versione 2.1:</p>
    <ul>
        <li><b>Piani:</b> Con Nuovo Piano metti i trefoli su piani diversi. Una maschera non taglia mai un trefolo di un piano più alto. La nuova pagina Piani e maschere nelle Impostazioni mostra quando ne serve uno.</li>
        <li><b>Tendi gruppo:</b> Stringi i trefoli di un gruppo come un vero nodo. Ogni incrocio mantiene il suo sopra e sotto.</li>
        <li><b>Pagina Esempi più grande:</b> 139 disegni con immagine, che trovi con qualsiasi loro nome. Molti nodi hanno i passaggi per farli.</li>
        <li><b>Schede:</b> Le schede ora stanno nella barra, scorrono quando sono tante e si riordinano trascinandole. Più schede si possono salvare insieme in un solo file.</li>
        <li><b>Agente OpenStrand:</b> Descrivi un disegno e l'agente lo disegna per te, o disegna un nodo passo per passo. Scegli un modello e aggiungi la tua chiave nelle Impostazioni, alla voce Modelli.</li>
        <li><b>Suoni dell'interfaccia:</b> Pulsanti, menu, schede e modalità ora riproducono brevi suoni. Regolali o disattivali in Impostazioni Generali.</li>
        <li><b>Modalità Ruota:</b> Dei triangoli segnano le estremità che puoi ruotare, e un quadrante mostra di quanto hai girato.</li>
        <li><b>Progetti fedeli:</b> Un progetto ora salva le sue impostazioni di disegno e si apre come l'hai salvato.</li>
        <li><b>Maschere:</b> Le parti cancellate di una maschera ora seguono il loro incrocio, e Modifica Maschera funziona in ogni modalità.</li>
        <li><b>Duplica Gruppo:</b> La copia ora mantiene i piani, l'ordine di sovrapposizione e tutte le proprietà dei livelli.</li>
        <li><b>Correzioni:</b> Le estremità dei trefoli non si ripiegano più con un'alta Influenza Punto di Controllo, e le ombre vicino alle maschere sono più precise.</li>
    </ul>
    <hr>
    <!-- Spanish -->
    <h2 dir="ltr">Bienvenido a OpenStrandStudio 2.1</h2>
    <p>Este asistente instalará OpenStrandStudio en su equipo.</p>
    <p>Novedades de la versión 2.1:</p>
    <ul>
        <li><b>Niveles:</b> Con Nuevo Nivel colocas los cordones en niveles. Una máscara nunca corta un cordón de un nivel más alto. La nueva página Niveles y máscaras de la Configuración muestra cuándo necesitas uno.</li>
        <li><b>Estirar grupo:</b> Aprieta los cordones de un grupo como un nudo real. Cada cruce conserva lo que va arriba y lo que va abajo.</li>
        <li><b>Página de Ejemplos más grande:</b> 139 diseños con imagen, que encuentras por cualquiera de sus nombres. Muchos nudos traen sus pasos para atarlos.</li>
        <li><b>Pestañas:</b> Las pestañas ahora caben en la barra, se desplazan cuando hay muchas y se reordenan arrastrándolas. Puedes guardar varias pestañas juntas en un solo archivo.</li>
        <li><b>Agente OpenStrand:</b> Describe un diseño y el agente lo dibuja por ti, o dibuja un nudo paso a paso. Elige un modelo y añade tu clave en la Configuración, en Modelos.</li>
        <li><b>Sonidos de la interfaz:</b> Botones, menús, pestañas y modos reproducen ahora sonidos cortos. Ajústalos o apágalos en Configuración General.</li>
        <li><b>Modo Rotar:</b> Unos triángulos marcan los extremos que puedes girar, y un dial muestra cuánto has girado.</li>
        <li><b>Proyectos fieles:</b> Un proyecto guarda ahora sus ajustes de dibujo y se abre tal como lo guardaste.</li>
        <li><b>Máscaras:</b> Las partes borradas de una máscara ahora se mueven con su cruce, y Editar Máscara funciona en todos los modos.</li>
        <li><b>Duplicar Grupo:</b> La copia conserva ahora sus niveles, el orden de apilado y todas las propiedades de las capas.</li>
        <li><b>Correcciones:</b> Los extremos de los cordones ya no se doblan con una Influencia del Punto de Control alta, y las sombras junto a las máscaras son más precisas.</li>
    </ul>
    <hr>
    <!-- Hebrew -->
    <div dir="rtl">
    <h2>&#x05D1;&#x05E8;&#x05D5;&#x05DB;&#x05D9;&#x05DD; &#x05D4;&#x05D1;&#x05D0;&#x05D9;&#x05DD; &#x05DC;-OpenStrandStudio 2.1</h2>
    <p>&#x05D0;&#x05E9;&#x05E3; &#x05D6;&#x05D4; &#x05D9;&#x05EA;&#x05E7;&#x05D9;&#x05DF; &#x05D0;&#x05EA; OpenStrandStudio &#x05D1;&#x05DE;&#x05D7;&#x05E9;&#x05D1; &#x05E9;&#x05DC;&#x05DA;.</p>
    <p>&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9; &#x05D1;&#x05D2;&#x05E8;&#x05E1;&#x05D4; 2.1:</p>
    <ul>
        <li><b>&#x05E8;&#x05DE;&#x05D5;&#x05EA;:</b> &#x05E2;&#x05DD; &#x05F4;&#x05E8;&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9;&#x05D4;&#x05F4; &#x05DE;&#x05E0;&#x05D9;&#x05D7;&#x05D9;&#x05DD; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05D1;&#x05E8;&#x05DE;&#x05D5;&#x05EA;. &#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D0;&#x05E3; &#x05E4;&#x05E2;&#x05DD; &#x05DC;&#x05D0; &#x05D7;&#x05D5;&#x05EA;&#x05DB;&#x05EA; &#x05D7;&#x05D5;&#x05D8; &#x05E9;&#x05E0;&#x05DE;&#x05E6;&#x05D0; &#x05D1;&#x05E8;&#x05DE;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4; &#x05D9;&#x05D5;&#x05EA;&#x05E8;. &#x05D4;&#x05D3;&#x05E3; &#x05D4;&#x05D7;&#x05D3;&#x05E9; &#x05F4;&#x05E8;&#x05DE;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;&#x05F4; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DE;&#x05EA;&#x05D9; &#x05E6;&#x05E8;&#x05D9;&#x05DA; &#x05E8;&#x05DE;&#x05D4;.</li>
        <li><b>&#x05DE;&#x05EA;&#x05D9;&#x05D7;&#x05EA; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05DE;&#x05D5;&#x05EA;&#x05D7;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4; &#x05DB;&#x05DE;&#x05D5; &#x05E7;&#x05E9;&#x05E8; &#x05D0;&#x05DE;&#x05D9;&#x05EA;&#x05D9;. &#x05DB;&#x05DC; &#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05EA; &#x05E2;&#x05DC; &#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05E2;&#x05DC; &#x05D5;&#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05EA;&#x05D7;&#x05EA;.</li>
        <li><b>&#x05D3;&#x05E3; &#x05D3;&#x05D5;&#x05D2;&#x05DE;&#x05D0;&#x05D5;&#x05EA; &#x05D2;&#x05D3;&#x05D5;&#x05DC; &#x05D9;&#x05D5;&#x05EA;&#x05E8;:</b> 139 &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1;&#x05D9;&#x05DD; &#x05E2;&#x05DD; &#x05EA;&#x05DE;&#x05D5;&#x05E0;&#x05D4;, &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05DE;&#x05E6;&#x05D5;&#x05D0; &#x05D1;&#x05DB;&#x05DC; &#x05D0;&#x05D7;&#x05D3; &#x05DE;&#x05D4;&#x05E9;&#x05DE;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;. &#x05DC;&#x05E7;&#x05E9;&#x05E8;&#x05D9;&#x05DD; &#x05E8;&#x05D1;&#x05D9;&#x05DD; &#x05D9;&#x05E9; &#x05D2;&#x05DD; &#x05E9;&#x05DC;&#x05D1;&#x05D9; &#x05E7;&#x05E9;&#x05D9;&#x05E8;&#x05D4;.</li>
        <li><b>&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA;:</b> &#x05D4;&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05E0;&#x05DB;&#x05E0;&#x05E1;&#x05D5;&#x05EA; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D1;&#x05E1;&#x05E8;&#x05D2;&#x05DC;, &#x05E0;&#x05D2;&#x05DC;&#x05DC;&#x05D5;&#x05EA; &#x05DB;&#x05E9;&#x05D9;&#x05E9; &#x05D4;&#x05E8;&#x05D1;&#x05D4;, &#x05D5;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05D2;&#x05E8;&#x05D5;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05DF; &#x05DB;&#x05D3;&#x05D9; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05EA; &#x05D4;&#x05E1;&#x05D3;&#x05E8;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05DE;&#x05D5;&#x05E8; &#x05DB;&#x05DE;&#x05D4; &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D9;&#x05D7;&#x05D3; &#x05D1;&#x05E7;&#x05D5;&#x05D1;&#x05E5; &#x05D0;&#x05D7;&#x05D3;.</li>
        <li><b>&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05E9;&#x05DC; OpenStrand:</b> &#x05DE;&#x05EA;&#x05D0;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1; &#x05D5;&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05D5; &#x05D1;&#x05E9;&#x05D1;&#x05D9;&#x05DC;&#x05DB;&#x05DD;, &#x05D0;&#x05D5; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05E7;&#x05E9;&#x05E8; &#x05E9;&#x05DC;&#x05D1; &#x05D0;&#x05D7;&#x05E8; &#x05E9;&#x05DC;&#x05D1;. &#x05D1;&#x05D5;&#x05D7;&#x05E8;&#x05D9;&#x05DD; &#x05DE;&#x05D5;&#x05D3;&#x05DC; &#x05D5;&#x05DE;&#x05D5;&#x05E1;&#x05D9;&#x05E4;&#x05D9;&#x05DD; &#x05DE;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA;, &#x05EA;&#x05D7;&#x05EA; &#x05F4;&#x05DE;&#x05D5;&#x05D3;&#x05DC;&#x05D9;&#x05DD;&#x05F4;.</li>
        <li><b>&#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9; &#x05DE;&#x05DE;&#x05E9;&#x05E7;:</b> &#x05DB;&#x05E4;&#x05EA;&#x05D5;&#x05E8;&#x05D9;&#x05DD;, &#x05EA;&#x05E4;&#x05E8;&#x05D9;&#x05D8;&#x05D9;&#x05DD;, &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E6;&#x05D1;&#x05D9;&#x05DD; &#x05DE;&#x05E9;&#x05DE;&#x05D9;&#x05E2;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9;&#x05DD; &#x05E7;&#x05E6;&#x05E8;&#x05D9;&#x05DD;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05D5; &#x05DC;&#x05DB;&#x05D1;&#x05D5;&#x05EA; &#x05D0;&#x05D5;&#x05EA;&#x05DD; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05DB;&#x05DC;&#x05DC;&#x05D9;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05DE;&#x05E6;&#x05D1; &#x05E1;&#x05D9;&#x05D1;&#x05D5;&#x05D1;:</b> &#x05DE;&#x05E9;&#x05D5;&#x05DC;&#x05E9;&#x05D9;&#x05DD; &#x05DE;&#x05E1;&#x05DE;&#x05E0;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E1;&#x05D5;&#x05D1;&#x05D1;, &#x05D5;&#x05D7;&#x05D5;&#x05D2;&#x05D4; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DB;&#x05DE;&#x05D4; &#x05E1;&#x05D5;&#x05D1;&#x05D1;&#x05EA;&#x05DD;.</li>
        <li><b>&#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05DC; &#x05D4;&#x05DE;&#x05E8;&#x05D0;&#x05D4;:</b> &#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D0;&#x05EA; &#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05E6;&#x05D9;&#x05D5;&#x05E8; &#x05E9;&#x05DC;&#x05D5; &#x05D5;&#x05E0;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D3;&#x05D9;&#x05D5;&#x05E7; &#x05DB;&#x05E4;&#x05D9; &#x05E9;&#x05E9;&#x05DE;&#x05E8;&#x05EA;&#x05DD; &#x05D0;&#x05D5;&#x05EA;&#x05D5;.</li>
        <li><b>&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;:</b> &#x05D7;&#x05DC;&#x05E7;&#x05D9;&#x05DD; &#x05E9;&#x05E0;&#x05DE;&#x05D7;&#x05E7;&#x05D5; &#x05DE;&#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D6;&#x05D6;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DD; &#x05D4;&#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;, &#x05D5;&#x05F4;&#x05E2;&#x05E8;&#x05D5;&#x05DA; &#x05DE;&#x05E1;&#x05DB;&#x05D4;&#x05F4; &#x05E2;&#x05D5;&#x05D1;&#x05D3; &#x05D1;&#x05DB;&#x05DC; &#x05DE;&#x05E6;&#x05D1;.</li>
        <li><b>&#x05E9;&#x05DB;&#x05E4;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05D4;&#x05E2;&#x05D5;&#x05EA;&#x05E7; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DC; &#x05D4;&#x05E8;&#x05DE;&#x05D5;&#x05EA;, &#x05E2;&#x05DC; &#x05E1;&#x05D3;&#x05E8; &#x05D4;&#x05E2;&#x05E8;&#x05D9;&#x05DE;&#x05D4; &#x05D5;&#x05E2;&#x05DC; &#x05DB;&#x05DC; &#x05DE;&#x05D0;&#x05E4;&#x05D9;&#x05D9;&#x05E0;&#x05D9; &#x05D4;&#x05E9;&#x05DB;&#x05D1;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05EA;&#x05D9;&#x05E7;&#x05D5;&#x05E0;&#x05D9;&#x05DD;:</b> &#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05DC; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05DB;&#x05D1;&#x05E8; &#x05DC;&#x05D0; &#x05DE;&#x05EA;&#x05E7;&#x05E4;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D0;&#x05D7;&#x05D5;&#x05E8; &#x05DB;&#x05E9;&#x05D4;&#x05E9;&#x05E4;&#x05E2;&#x05EA; &#x05E0;&#x05E7;&#x05D5;&#x05D3;&#x05EA; &#x05D4;&#x05D1;&#x05E7;&#x05E8;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4;, &#x05D5;&#x05D4;&#x05E6;&#x05DC;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D9;&#x05D3; &#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA; &#x05DE;&#x05D3;&#x05D5;&#x05D9;&#x05E7;&#x05D9;&#x05DD; &#x05D9;&#x05D5;&#x05EA;&#x05E8;.</li>
    </ul>
    </div>
    <hr>
    <!-- Russian -->
    <h2 dir="ltr">Добро пожаловать в OpenStrandStudio 2.1</h2>
    <p>Эта программа установит OpenStrandStudio на ваш компьютер. Вы пройдёте все необходимые шаги установки.</p>
    <p>Что нового в версии 2.1:</p>
    <ul>
        <li><b>Уровни:</b> Кнопкой «Новый уровень» пряди раскладываются по уровням. Маска никогда не режет прядь на более высоком уровне. Новая страница «Уровни и маски» в настройках показывает, когда нужен уровень.</li>
        <li><b>Затянуть группу:</b> Затяните пряди группы, как настоящий узел. Каждое пересечение сохраняет, что сверху и что снизу.</li>
        <li><b>Больше примеров:</b> 139 узоров с картинками, которые находятся по любому их названию. У многих узлов есть шаги завязывания.</li>
        <li><b>Вкладки:</b> Вкладки теперь помещаются на панели, прокручиваются, когда их много, и переставляются перетаскиванием. Несколько вкладок можно сохранить вместе в одном файле.</li>
        <li><b>Агент OpenStrand:</b> Опишите узор, и агент нарисует его за вас или нарисует узел шаг за шагом. Выберите модель и добавьте ключ в настройках, в разделе «Модели».</li>
        <li><b>Звуки интерфейса:</b> Кнопки, меню, вкладки и режимы теперь издают короткие звуки. Настроить или выключить их можно в общих настройках.</li>
        <li><b>Режим «Вращать»:</b> Треугольники отмечают концы, которые можно повернуть, а шкала показывает, на сколько вы повернули.</li>
        <li><b>Проекты сохраняют вид:</b> Проект теперь сохраняет свои настройки рисования и открывается таким, каким вы его сохранили.</li>
        <li><b>Маски:</b> Стёртые части маски теперь двигаются вместе со своим пересечением, а «Изменить маску» работает в любом режиме.</li>
        <li><b>Дублировать группу:</b> Копия теперь сохраняет уровни, порядок наложения и все свойства слоёв.</li>
        <li><b>Исправления:</b> Концы прядей больше не загибаются назад при сильном влиянии контрольных точек, а тени рядом с масками стали точнее.</li>
    </ul>
    <hr>
    <!-- Finnish -->
    <h2 dir="ltr">Tervetuloa OpenStrandStudio 2.1 -ohjelmaan</h2>
    <p>Tämä asentaa OpenStrandStudion tietokoneellesi. Sinut opastetaan asennuksen vaiheiden läpi.</p>
    <p>Mitä uutta versiossa 2.1:</p>
    <ul>
        <li><b>Kerrokset:</b> Uusi kerros -painikkeella säikeet sijoitetaan kerroksiin. Maski ei koskaan leikkaa ylemmän kerroksen säiettä. Asetusten uusi Kerrokset ja maskit -sivu näyttää, milloin kerros tarvitaan.</li>
        <li><b>Kiristä ryhmä:</b> Kiristä ryhmän säikeet kuin oikea solmu. Jokainen risteys säilyttää sen, mikä on päällä ja mikä alla.</li>
        <li><b>Laajempi esimerkkisivu:</b> 139 kuviota kuvineen, ja ne löytyvät millä tahansa nimellään. Monessa solmussa on mukana sitomisen vaiheet.</li>
        <li><b>Välilehdet:</b> Välilehdet mahtuvat nyt palkkiin, vierivät kun niitä on paljon, ja niiden järjestystä voi muuttaa vetämällä. Useita välilehtiä voi tallentaa yhdessä samaan tiedostoon.</li>
        <li><b>OpenStrand-agentti:</b> Kuvaile kuvio, niin agentti piirtää sen puolestasi tai piirtää solmun vaihe vaiheelta. Valitse malli ja lisää avaimesi asetuksissa, kohdassa Mallit.</li>
        <li><b>Käyttöliittymän äänet:</b> Painikkeet, valikot, välilehdet ja tilat soittavat nyt lyhyitä ääniä. Säädä tai mykistä ne Yleisissä asetuksissa.</li>
        <li><b>Kierrä-tila:</b> Kolmiot merkitsevät päät, joita voit kiertää, ja asteikko näyttää, kuinka paljon olet kiertänyt.</li>
        <li><b>Projektit säilyttävät ulkoasunsa:</b> Projekti tallentaa nyt piirtoasetuksensa ja aukeaa sellaisena kuin sen tallensit.</li>
        <li><b>Maskit:</b> Maskista pyyhityt kohdat liikkuvat nyt risteyksensä mukana, ja Muokkaa maskia toimii kaikissa tiloissa.</li>
        <li><b>Monista ryhmä:</b> Kopio säilyttää nyt kerroksensa, pinoamisjärjestyksen ja kaikki tasojen ominaisuudet.</li>
        <li><b>Korjaukset:</b> Säikeiden päät eivät enää taitu takaisin, kun ohjauspisteen vaikutus on suuri, ja varjot maskien vieressä ovat tarkempia.</li>
    </ul>
    <hr>
    <!-- Swedish -->
    <h2 dir="ltr">Välkommen till OpenStrandStudio 2.1</h2>
    <p>Detta installerar OpenStrandStudio på din dator. Du guidas genom stegen som behövs för att installera programmet.</p>
    <p>Nyheter i version 2.1:</p>
    <ul>
        <li><b>Nivåer:</b> Med Ny nivå lägger du strängar på nivåer. En mask skär aldrig en sträng på en högre nivå. Den nya sidan Nivåer och masker i Inställningar visar när du behöver en.</li>
        <li><b>Sträck gruppen:</b> Dra åt en grupps strängar som en riktig knut. Varje korsning behåller vad som ligger över och under.</li>
        <li><b>Större exempelsida:</b> 139 mönster med bild, som du hittar under vilket av deras namn som helst. Många knutar har med stegen för att knyta dem.</li>
        <li><b>Flikar:</b> Flikarna får nu plats i fältet, rullar när de är många och kan dras till en ny ordning. Flera flikar kan sparas tillsammans i en fil.</li>
        <li><b>OpenStrand-agenten:</b> Beskriv ett mönster så ritar agenten det åt dig, eller ritar en knut steg för steg. Välj en modell och lägg till din nyckel i Inställningar, under Modeller.</li>
        <li><b>Gränssnittsljud:</b> Knappar, menyer, flikar och lägen spelar nu korta ljud. Ändra eller stäng av dem i Allmänna inställningar.</li>
        <li><b>Läget Rotera:</b> Trianglar markerar ändarna du kan rotera, och en skala visar hur långt du har vridit.</li>
        <li><b>Projekt behåller sitt utseende:</b> Ett projekt sparar nu sina ritinställningar och öppnas som du sparade det.</li>
        <li><b>Masker:</b> Raderade delar av en mask följer nu med sin korsning, och Redigera mask fungerar i alla lägen.</li>
        <li><b>Duplicera grupp:</b> Kopian behåller nu sina nivåer, staplingsordningen och alla lagrens egenskaper.</li>
        <li><b>Åtgärdade fel:</b> Strängändar viker sig inte längre tillbaka vid högt inflytande för kontrollpunkterna, och skuggor intill masker är mer exakta.</li>
    </ul>
    <hr>
    <!-- Japanese -->
    <h2 dir="ltr">OpenStrandStudio 2.1 へようこそ</h2>
    <p>このプログラムは OpenStrandStudio をお使いのコンピューターにインストールします。インストールに必要な手順を順に案内します。</p>
    <p>バージョン 2.1 の新機能:</p>
    <ul>
        <li><b>レベル:</b> 「新しいレベル」でストランドをレベルに分けられます。マスクが上のレベルのストランドを切ることはありません。設定の新しい「レベルとマスク」ページで、レベルが必要な場面を説明しています。</li>
        <li><b>グループを引き締める:</b> グループのストランドを本物の結び目のように引き締めます。どの交差も上下の順番を保ちます。</li>
        <li><b>サンプルページの拡充:</b> 画像付きの 139 のデザインを、どの呼び名でも検索できます。多くの結び目には結び方の手順も付いています。</li>
        <li><b>タブ:</b> タブがバーに収まり、多いときはスクロールでき、ドラッグで並べ替えられます。複数のタブを 1 つのファイルにまとめて保存できます。</li>
        <li><b>OpenStrand エージェント:</b> デザインを説明すると、エージェントが描いてくれます。結び目を手順ごとに描くこともできます。設定の「モデル」でモデルを選び、キーを追加してください。</li>
        <li><b>インターフェース音:</b> ボタン、メニュー、タブ、モードで短い音が鳴るようになりました。一般設定で変更やオフができます。</li>
        <li><b>回転モード:</b> 回転できる端に三角形が表示され、ダイヤルで回した角度がわかります。</li>
        <li><b>見た目を保つプロジェクト:</b> プロジェクトに描画設定が保存され、保存したときと同じ見た目で開きます。</li>
        <li><b>マスク:</b> マスクの消した部分が交差と一緒に動くようになり、「マスクを編集」がどのモードでも使えます。</li>
        <li><b>グループを複製:</b> コピーがレベル、重ね順、すべてのレイヤーのプロパティを保つようになりました。</li>
        <li><b>修正:</b> 制御点の影響を強くしてもストランドの端が折り返さなくなり、マスク付近の影がより正確になりました。</li>
    </ul>
    <hr>
    <!-- Chinese -->
    <h2 dir="ltr">欢迎使用 OpenStrandStudio 2.1</h2>
    <p>本程序将在您的计算机上安装 OpenStrandStudio。安装向导将引导您完成必要的步骤。</p>
    <p>版本 2.1 的新功能:</p>
    <ul>
        <li><b>层级:</b> 用“新建层级”把绳股放到不同层级上。遮罩永远不会切断更高层级上的绳股。设置中新增的“层级与遮罩”页面说明何时需要层级。</li>
        <li><b>拉紧组:</b> 像拉紧真正的绳结一样拉紧一个组的绳股。每个交叉点都保持原来的上下关系。</li>
        <li><b>更大的示例页面:</b> 139 个带图片的设计，可以用任何名称搜索。许多绳结还附有打结步骤。</li>
        <li><b>标签页:</b> 标签页现在会适应标签栏，过多时可以滚动，并可拖动调整顺序。多个标签页可以一起保存到一个文件中。</li>
        <li><b>OpenStrand 智能体:</b> 描述一个设计，智能体就会为你画出来，也可以一步一步画出一个绳结。在设置的“模型”中选择模型并添加你的密钥。</li>
        <li><b>界面音效:</b> 按钮、菜单、标签页和模式现在都会播放简短的音效。可以在常规设置中调整或关闭。</li>
        <li><b>旋转模式:</b> 三角形标出可以旋转的端点，表盘显示你转了多少。</li>
        <li><b>项目保持原样:</b> 项目现在会保存自己的绘图设置，打开时与保存时一模一样。</li>
        <li><b>遮罩:</b> 遮罩中擦除的部分现在会随交叉点一起移动，“编辑遮罩”在任何模式下都能使用。</li>
        <li><b>复制组:</b> 副本现在会保留层级、堆叠顺序和所有图层属性。</li>
        <li><b>修复:</b> 控制点影响力较高时绳股端点不再向回折叠，遮罩附近的阴影也更准确。</li>
    </ul>
</body>
</html>
EOF

# Create welcome.html  (welcome Hebrew + localized sections). Template with #todo placeholders.
cat > "$RESOURCES_DIR/he.lproj/welcome.html" << 'EOF'
<!DOCTYPE html>
<html dir="rtl">
<head>
    <meta charset="UTF-8">
</head>
<body>
    <!-- Hebrew -->
    <div dir="rtl">
    <h2>&#x05D1;&#x05E8;&#x05D5;&#x05DB;&#x05D9;&#x05DD; &#x05D4;&#x05D1;&#x05D0;&#x05D9;&#x05DD; &#x05DC;-OpenStrandStudio 2.1</h2>
    <p>&#x05D0;&#x05E9;&#x05E3; &#x05D6;&#x05D4; &#x05D9;&#x05EA;&#x05E7;&#x05D9;&#x05DF; &#x05D0;&#x05EA; OpenStrandStudio &#x05D1;&#x05DE;&#x05D7;&#x05E9;&#x05D1; &#x05E9;&#x05DC;&#x05DA;.</p>
    <p>&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9; &#x05D1;&#x05D2;&#x05E8;&#x05E1;&#x05D4; 2.1:</p>
    <ul>
        <li><b>&#x05E8;&#x05DE;&#x05D5;&#x05EA;:</b> &#x05E2;&#x05DD; &#x05F4;&#x05E8;&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9;&#x05D4;&#x05F4; &#x05DE;&#x05E0;&#x05D9;&#x05D7;&#x05D9;&#x05DD; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05D1;&#x05E8;&#x05DE;&#x05D5;&#x05EA;. &#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D0;&#x05E3; &#x05E4;&#x05E2;&#x05DD; &#x05DC;&#x05D0; &#x05D7;&#x05D5;&#x05EA;&#x05DB;&#x05EA; &#x05D7;&#x05D5;&#x05D8; &#x05E9;&#x05E0;&#x05DE;&#x05E6;&#x05D0; &#x05D1;&#x05E8;&#x05DE;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4; &#x05D9;&#x05D5;&#x05EA;&#x05E8;. &#x05D4;&#x05D3;&#x05E3; &#x05D4;&#x05D7;&#x05D3;&#x05E9; &#x05F4;&#x05E8;&#x05DE;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;&#x05F4; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DE;&#x05EA;&#x05D9; &#x05E6;&#x05E8;&#x05D9;&#x05DA; &#x05E8;&#x05DE;&#x05D4;.</li>
        <li><b>&#x05DE;&#x05EA;&#x05D9;&#x05D7;&#x05EA; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05DE;&#x05D5;&#x05EA;&#x05D7;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4; &#x05DB;&#x05DE;&#x05D5; &#x05E7;&#x05E9;&#x05E8; &#x05D0;&#x05DE;&#x05D9;&#x05EA;&#x05D9;. &#x05DB;&#x05DC; &#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05EA; &#x05E2;&#x05DC; &#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05E2;&#x05DC; &#x05D5;&#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05EA;&#x05D7;&#x05EA;.</li>
        <li><b>&#x05D3;&#x05E3; &#x05D3;&#x05D5;&#x05D2;&#x05DE;&#x05D0;&#x05D5;&#x05EA; &#x05D2;&#x05D3;&#x05D5;&#x05DC; &#x05D9;&#x05D5;&#x05EA;&#x05E8;:</b> 139 &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1;&#x05D9;&#x05DD; &#x05E2;&#x05DD; &#x05EA;&#x05DE;&#x05D5;&#x05E0;&#x05D4;, &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05DE;&#x05E6;&#x05D5;&#x05D0; &#x05D1;&#x05DB;&#x05DC; &#x05D0;&#x05D7;&#x05D3; &#x05DE;&#x05D4;&#x05E9;&#x05DE;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;. &#x05DC;&#x05E7;&#x05E9;&#x05E8;&#x05D9;&#x05DD; &#x05E8;&#x05D1;&#x05D9;&#x05DD; &#x05D9;&#x05E9; &#x05D2;&#x05DD; &#x05E9;&#x05DC;&#x05D1;&#x05D9; &#x05E7;&#x05E9;&#x05D9;&#x05E8;&#x05D4;.</li>
        <li><b>&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA;:</b> &#x05D4;&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05E0;&#x05DB;&#x05E0;&#x05E1;&#x05D5;&#x05EA; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D1;&#x05E1;&#x05E8;&#x05D2;&#x05DC;, &#x05E0;&#x05D2;&#x05DC;&#x05DC;&#x05D5;&#x05EA; &#x05DB;&#x05E9;&#x05D9;&#x05E9; &#x05D4;&#x05E8;&#x05D1;&#x05D4;, &#x05D5;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05D2;&#x05E8;&#x05D5;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05DF; &#x05DB;&#x05D3;&#x05D9; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05EA; &#x05D4;&#x05E1;&#x05D3;&#x05E8;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05DE;&#x05D5;&#x05E8; &#x05DB;&#x05DE;&#x05D4; &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D9;&#x05D7;&#x05D3; &#x05D1;&#x05E7;&#x05D5;&#x05D1;&#x05E5; &#x05D0;&#x05D7;&#x05D3;.</li>
        <li><b>&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05E9;&#x05DC; OpenStrand:</b> &#x05DE;&#x05EA;&#x05D0;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1; &#x05D5;&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05D5; &#x05D1;&#x05E9;&#x05D1;&#x05D9;&#x05DC;&#x05DB;&#x05DD;, &#x05D0;&#x05D5; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05E7;&#x05E9;&#x05E8; &#x05E9;&#x05DC;&#x05D1; &#x05D0;&#x05D7;&#x05E8; &#x05E9;&#x05DC;&#x05D1;. &#x05D1;&#x05D5;&#x05D7;&#x05E8;&#x05D9;&#x05DD; &#x05DE;&#x05D5;&#x05D3;&#x05DC; &#x05D5;&#x05DE;&#x05D5;&#x05E1;&#x05D9;&#x05E4;&#x05D9;&#x05DD; &#x05DE;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA;, &#x05EA;&#x05D7;&#x05EA; &#x05F4;&#x05DE;&#x05D5;&#x05D3;&#x05DC;&#x05D9;&#x05DD;&#x05F4;.</li>
        <li><b>&#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9; &#x05DE;&#x05DE;&#x05E9;&#x05E7;:</b> &#x05DB;&#x05E4;&#x05EA;&#x05D5;&#x05E8;&#x05D9;&#x05DD;, &#x05EA;&#x05E4;&#x05E8;&#x05D9;&#x05D8;&#x05D9;&#x05DD;, &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E6;&#x05D1;&#x05D9;&#x05DD; &#x05DE;&#x05E9;&#x05DE;&#x05D9;&#x05E2;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9;&#x05DD; &#x05E7;&#x05E6;&#x05E8;&#x05D9;&#x05DD;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05D5; &#x05DC;&#x05DB;&#x05D1;&#x05D5;&#x05EA; &#x05D0;&#x05D5;&#x05EA;&#x05DD; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05DB;&#x05DC;&#x05DC;&#x05D9;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05DE;&#x05E6;&#x05D1; &#x05E1;&#x05D9;&#x05D1;&#x05D5;&#x05D1;:</b> &#x05DE;&#x05E9;&#x05D5;&#x05DC;&#x05E9;&#x05D9;&#x05DD; &#x05DE;&#x05E1;&#x05DE;&#x05E0;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E1;&#x05D5;&#x05D1;&#x05D1;, &#x05D5;&#x05D7;&#x05D5;&#x05D2;&#x05D4; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DB;&#x05DE;&#x05D4; &#x05E1;&#x05D5;&#x05D1;&#x05D1;&#x05EA;&#x05DD;.</li>
        <li><b>&#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05DC; &#x05D4;&#x05DE;&#x05E8;&#x05D0;&#x05D4;:</b> &#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D0;&#x05EA; &#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05E6;&#x05D9;&#x05D5;&#x05E8; &#x05E9;&#x05DC;&#x05D5; &#x05D5;&#x05E0;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D3;&#x05D9;&#x05D5;&#x05E7; &#x05DB;&#x05E4;&#x05D9; &#x05E9;&#x05E9;&#x05DE;&#x05E8;&#x05EA;&#x05DD; &#x05D0;&#x05D5;&#x05EA;&#x05D5;.</li>
        <li><b>&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;:</b> &#x05D7;&#x05DC;&#x05E7;&#x05D9;&#x05DD; &#x05E9;&#x05E0;&#x05DE;&#x05D7;&#x05E7;&#x05D5; &#x05DE;&#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D6;&#x05D6;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DD; &#x05D4;&#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;, &#x05D5;&#x05F4;&#x05E2;&#x05E8;&#x05D5;&#x05DA; &#x05DE;&#x05E1;&#x05DB;&#x05D4;&#x05F4; &#x05E2;&#x05D5;&#x05D1;&#x05D3; &#x05D1;&#x05DB;&#x05DC; &#x05DE;&#x05E6;&#x05D1;.</li>
        <li><b>&#x05E9;&#x05DB;&#x05E4;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05D4;&#x05E2;&#x05D5;&#x05EA;&#x05E7; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DC; &#x05D4;&#x05E8;&#x05DE;&#x05D5;&#x05EA;, &#x05E2;&#x05DC; &#x05E1;&#x05D3;&#x05E8; &#x05D4;&#x05E2;&#x05E8;&#x05D9;&#x05DE;&#x05D4; &#x05D5;&#x05E2;&#x05DC; &#x05DB;&#x05DC; &#x05DE;&#x05D0;&#x05E4;&#x05D9;&#x05D9;&#x05E0;&#x05D9; &#x05D4;&#x05E9;&#x05DB;&#x05D1;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05EA;&#x05D9;&#x05E7;&#x05D5;&#x05E0;&#x05D9;&#x05DD;:</b> &#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05DC; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05DB;&#x05D1;&#x05E8; &#x05DC;&#x05D0; &#x05DE;&#x05EA;&#x05E7;&#x05E4;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D0;&#x05D7;&#x05D5;&#x05E8; &#x05DB;&#x05E9;&#x05D4;&#x05E9;&#x05E4;&#x05E2;&#x05EA; &#x05E0;&#x05E7;&#x05D5;&#x05D3;&#x05EA; &#x05D4;&#x05D1;&#x05E7;&#x05E8;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4;, &#x05D5;&#x05D4;&#x05E6;&#x05DC;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D9;&#x05D3; &#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA; &#x05DE;&#x05D3;&#x05D5;&#x05D9;&#x05E7;&#x05D9;&#x05DD; &#x05D9;&#x05D5;&#x05EA;&#x05E8;.</li>
    </ul>
    </div>
    <hr>
    <!-- English -->
    <h2 dir="ltr">Welcome to OpenStrandStudio 2.1</h2>
    <p dir="ltr">This will install OpenStrandStudio on your computer. You will be guided through the steps necessary to install this software.</p>
    <p dir="ltr">What's New in Version 2.1:</p>
    <ul dir="ltr">
        <li><b>Levels:</b> Put strands on levels with New Level. A mask never cuts a strand on a higher level. The new Levels &amp; Masks page in Settings shows when you need one.</li>
        <li><b>Stretch Group:</b> Pull a group's strands tight like a real knot. Every crossing keeps its over and under.</li>
        <li><b>Bigger Samples Page:</b> 139 designs with pictures, found by any of their names. Many knots come with their tying steps.</li>
        <li><b>Tabs:</b> Tabs now fit the bar, scroll when there are many and can be dragged into a new order. Several tabs can be saved together in one file.</li>
        <li><b>OpenStrand Agent:</b> Describe a design and the agent draws it for you, or draws a knot step by step. Choose a model and add your key in Settings, under Models.</li>
        <li><b>Interface Sounds:</b> Buttons, menus, tabs and modes now play short sounds. Change them or turn them off in General Settings.</li>
        <li><b>Rotate Mode:</b> Triangles mark the ends you can rotate, and a dial shows how far you have turned.</li>
        <li><b>Projects Keep Their Look:</b> A project now saves its drawing settings, so it opens the way you saved it.</li>
        <li><b>Masks:</b> Erased parts of a mask now move with their crossing, and Edit Mask works in every mode.</li>
        <li><b>Duplicate Group:</b> The copy now keeps its levels, stacking order and every layer property.</li>
        <li><b>Fixes:</b> Strand ends no longer fold back at a high Control Point Influence, and shadows next to masks are more accurate.</li>
    </ul>
    <hr>
    <!-- French -->
    <h2 dir="ltr">Bienvenue dans OpenStrandStudio 2.1</h2>
    <p dir="ltr">Ceci va installer OpenStrandStudio sur votre ordinateur. Vous serez guidé à travers les étapes nécessaires.</p>
    <p dir="ltr">Nouveautés de la version 2.1 :</p>
    <ul dir="ltr">
        <li><b>Niveaux:</b> Placez les brins sur des niveaux avec Nouv. Niveau. Un masque ne coupe jamais un brin d'un niveau plus haut. La nouvelle page Niveaux et masques des Paramètres montre quand en ajouter un.</li>
        <li><b>Étirer le groupe:</b> Serrez les brins d'un groupe comme un vrai nœud. Chaque croisement garde son dessus et son dessous.</li>
        <li><b>Page Exemples agrandie:</b> 139 motifs avec image, trouvés par n'importe lequel de leurs noms. Beaucoup de nœuds viennent avec leurs étapes.</li>
        <li><b>Onglets:</b> Les onglets tiennent dans la barre, défilent quand ils sont nombreux et se réordonnent par glisser. Plusieurs onglets peuvent être enregistrés ensemble dans un seul fichier.</li>
        <li><b>Agent OpenStrand:</b> Décrivez un motif et l'agent le dessine pour vous, ou dessine un nœud étape par étape. Choisissez un modèle et ajoutez votre clé dans les Paramètres, sous Modèles.</li>
        <li><b>Sons de l'interface:</b> Boutons, menus, onglets et modes jouent maintenant de courts sons. Réglez-les ou coupez-les dans les Paramètres généraux.</li>
        <li><b>Mode Pivoter:</b> Des triangles marquent les extrémités que vous pouvez faire pivoter, et un cadran montre de combien vous avez tourné.</li>
        <li><b>Des projets fidèles:</b> Un projet enregistre maintenant ses réglages de dessin et s'ouvre tel que vous l'avez enregistré.</li>
        <li><b>Masques:</b> Les parties effacées d'un masque suivent maintenant leur croisement, et Éditer Masque fonctionne dans tous les modes.</li>
        <li><b>Dupliquer Groupe:</b> La copie garde maintenant ses niveaux, l'ordre d'empilement et toutes les propriétés des couches.</li>
        <li><b>Corrections:</b> Les extrémités des brins ne se replient plus avec une forte Influence du Point de Contrôle, et les ombres près des masques sont plus justes.</li>
    </ul>
    <hr>
    <!-- German -->
    <h2 dir="ltr">Willkommen bei OpenStrandStudio 2.1</h2>
    <p dir="ltr">Dies installiert OpenStrandStudio auf Ihrem Computer. Sie werden durch die notwendigen Schritte geführt.</p>
    <p dir="ltr">Neu in Version 2.1:</p>
    <ul dir="ltr">
        <li><b>Stufen:</b> Mit Neue Stufe legen Sie Stränge auf Stufen. Eine Maske schneidet nie einen Strang auf einer höheren Stufe. Die neue Seite Stufen &amp; Masken in den Einstellungen zeigt, wann Sie eine brauchen.</li>
        <li><b>Gruppe straffen:</b> Ziehen Sie die Stränge einer Gruppe fest wie einen echten Knoten. Jede Kreuzung behält ihr Oben und Unten.</li>
        <li><b>Größere Beispielseite:</b> 139 Entwürfe mit Bild, auffindbar unter jedem ihrer Namen. Viele Knoten kommen mit ihren Knüpfschritten.</li>
        <li><b>Tabs:</b> Tabs passen jetzt in die Leiste, scrollen, wenn es viele sind, und lassen sich durch Ziehen neu ordnen. Mehrere Tabs lassen sich zusammen in einer Datei speichern.</li>
        <li><b>OpenStrand-Agent:</b> Beschreiben Sie einen Entwurf, und der Agent zeichnet ihn für Sie oder zeichnet einen Knoten Schritt für Schritt. Wählen Sie ein Modell und tragen Sie Ihren Schlüssel in den Einstellungen unter Modelle ein.</li>
        <li><b>Oberflächenklänge:</b> Schaltflächen, Menüs, Tabs und Modi spielen jetzt kurze Klänge. In den Einstellungen können Sie sie ändern oder ausschalten.</li>
        <li><b>Modus Drehen:</b> Dreiecke markieren die Enden, die Sie drehen können, und eine Skala zeigt, wie weit Sie gedreht haben.</li>
        <li><b>Projekte behalten ihr Aussehen:</b> Ein Projekt speichert jetzt seine Zeicheneinstellungen und öffnet sich so, wie Sie es gespeichert haben.</li>
        <li><b>Masken:</b> Radierte Stellen einer Maske bewegen sich jetzt mit ihrer Kreuzung, und Maske bearbeiten funktioniert in jedem Modus.</li>
        <li><b>Gruppe duplizieren:</b> Die Kopie behält jetzt ihre Stufen, die Stapelreihenfolge und alle Ebeneneigenschaften.</li>
        <li><b>Fehlerbehebungen:</b> Strangenden klappen bei hohem Kontrollpunkt-Einfluss nicht mehr zurück, und Schatten neben Masken sind genauer.</li>
    </ul>
    <hr>
    <!-- Italian -->
    <h2 dir="ltr">Benvenuto in OpenStrandStudio 2.1</h2>
    <p dir="ltr">Questa procedura installerà OpenStrandStudio sul tuo computer.</p>
    <p dir="ltr">Novità della versione 2.1:</p>
    <ul dir="ltr">
        <li><b>Piani:</b> Con Nuovo Piano metti i trefoli su piani diversi. Una maschera non taglia mai un trefolo di un piano più alto. La nuova pagina Piani e maschere nelle Impostazioni mostra quando ne serve uno.</li>
        <li><b>Tendi gruppo:</b> Stringi i trefoli di un gruppo come un vero nodo. Ogni incrocio mantiene il suo sopra e sotto.</li>
        <li><b>Pagina Esempi più grande:</b> 139 disegni con immagine, che trovi con qualsiasi loro nome. Molti nodi hanno i passaggi per farli.</li>
        <li><b>Schede:</b> Le schede ora stanno nella barra, scorrono quando sono tante e si riordinano trascinandole. Più schede si possono salvare insieme in un solo file.</li>
        <li><b>Agente OpenStrand:</b> Descrivi un disegno e l'agente lo disegna per te, o disegna un nodo passo per passo. Scegli un modello e aggiungi la tua chiave nelle Impostazioni, alla voce Modelli.</li>
        <li><b>Suoni dell'interfaccia:</b> Pulsanti, menu, schede e modalità ora riproducono brevi suoni. Regolali o disattivali in Impostazioni Generali.</li>
        <li><b>Modalità Ruota:</b> Dei triangoli segnano le estremità che puoi ruotare, e un quadrante mostra di quanto hai girato.</li>
        <li><b>Progetti fedeli:</b> Un progetto ora salva le sue impostazioni di disegno e si apre come l'hai salvato.</li>
        <li><b>Maschere:</b> Le parti cancellate di una maschera ora seguono il loro incrocio, e Modifica Maschera funziona in ogni modalità.</li>
        <li><b>Duplica Gruppo:</b> La copia ora mantiene i piani, l'ordine di sovrapposizione e tutte le proprietà dei livelli.</li>
        <li><b>Correzioni:</b> Le estremità dei trefoli non si ripiegano più con un'alta Influenza Punto di Controllo, e le ombre vicino alle maschere sono più precise.</li>
    </ul>
    <hr>
    <!-- Spanish -->
    <h2 dir="ltr">Bienvenido a OpenStrandStudio 2.1</h2>
    <p dir="ltr">Este asistente instalará OpenStrandStudio en su equipo.</p>
    <p dir="ltr">Novedades de la versión 2.1:</p>
    <ul dir="ltr">
        <li><b>Niveles:</b> Con Nuevo Nivel colocas los cordones en niveles. Una máscara nunca corta un cordón de un nivel más alto. La nueva página Niveles y máscaras de la Configuración muestra cuándo necesitas uno.</li>
        <li><b>Estirar grupo:</b> Aprieta los cordones de un grupo como un nudo real. Cada cruce conserva lo que va arriba y lo que va abajo.</li>
        <li><b>Página de Ejemplos más grande:</b> 139 diseños con imagen, que encuentras por cualquiera de sus nombres. Muchos nudos traen sus pasos para atarlos.</li>
        <li><b>Pestañas:</b> Las pestañas ahora caben en la barra, se desplazan cuando hay muchas y se reordenan arrastrándolas. Puedes guardar varias pestañas juntas en un solo archivo.</li>
        <li><b>Agente OpenStrand:</b> Describe un diseño y el agente lo dibuja por ti, o dibuja un nudo paso a paso. Elige un modelo y añade tu clave en la Configuración, en Modelos.</li>
        <li><b>Sonidos de la interfaz:</b> Botones, menús, pestañas y modos reproducen ahora sonidos cortos. Ajústalos o apágalos en Configuración General.</li>
        <li><b>Modo Rotar:</b> Unos triángulos marcan los extremos que puedes girar, y un dial muestra cuánto has girado.</li>
        <li><b>Proyectos fieles:</b> Un proyecto guarda ahora sus ajustes de dibujo y se abre tal como lo guardaste.</li>
        <li><b>Máscaras:</b> Las partes borradas de una máscara ahora se mueven con su cruce, y Editar Máscara funciona en todos los modos.</li>
        <li><b>Duplicar Grupo:</b> La copia conserva ahora sus niveles, el orden de apilado y todas las propiedades de las capas.</li>
        <li><b>Correcciones:</b> Los extremos de los cordones ya no se doblan con una Influencia del Punto de Control alta, y las sombras junto a las máscaras son más precisas.</li>
    </ul>
    <hr>
    <!-- Portuguese -->
    <h2 dir="ltr">Bem-vindo ao OpenStrandStudio 2.1</h2>
    <p dir="ltr">Este assistente instalará o OpenStrandStudio no seu computador.</p>
    <p dir="ltr">Novidades da versão 2.1:</p>
    <ul dir="ltr">
        <li><b>Níveis:</b> Com Novo Nível, as mechas ficam em níveis. Uma máscara nunca corta uma mecha de um nível mais alto. A nova página Níveis e máscaras nas Configurações mostra quando usar um.</li>
        <li><b>Esticar grupo:</b> Aperte as mechas de um grupo como um nó de verdade. Cada cruzamento mantém o que fica por cima e por baixo.</li>
        <li><b>Página de Exemplos maior:</b> 139 desenhos com imagem, encontrados por qualquer um dos seus nomes. Muitos nós vêm com os passos para atá-los.</li>
        <li><b>Abas:</b> As abas agora cabem na barra, rolam quando são muitas e podem ser arrastadas para mudar a ordem. Várias abas podem ser salvas juntas num só arquivo.</li>
        <li><b>Agente OpenStrand:</b> Descreva um desenho e o agente o desenha para você, ou desenha um nó passo a passo. Escolha um modelo e adicione a sua chave nas Configurações, em Modelos.</li>
        <li><b>Sons da interface:</b> Botões, menus, abas e modos tocam agora sons curtos. Ajuste-os ou desligue-os em Configurações Gerais.</li>
        <li><b>Modo Girar:</b> Triângulos marcam as pontas que pode girar, e um mostrador mostra quanto já girou.</li>
        <li><b>Projetos fiéis:</b> Um projeto agora salva as suas configurações de desenho e abre como foi salvo.</li>
        <li><b>Máscaras:</b> As partes apagadas de uma máscara agora acompanham o seu cruzamento, e Editar Máscara funciona em todos os modos.</li>
        <li><b>Duplicar Grupo:</b> A cópia agora mantém os níveis, a ordem de empilhamento e todas as propriedades das camadas.</li>
        <li><b>Correções:</b> As pontas das mechas já não se dobram com uma Influência do Ponto de Controle alta, e as sombras junto às máscaras estão mais precisas.</li>
    </ul>
    <hr>
    <!-- Russian -->
    <h2 dir="ltr">Добро пожаловать в OpenStrandStudio 2.1</h2>
    <p dir="ltr">Эта программа установит OpenStrandStudio на ваш компьютер. Вы пройдёте все необходимые шаги установки.</p>
    <p dir="ltr">Что нового в версии 2.1:</p>
    <ul dir="ltr">
        <li><b>Уровни:</b> Кнопкой «Новый уровень» пряди раскладываются по уровням. Маска никогда не режет прядь на более высоком уровне. Новая страница «Уровни и маски» в настройках показывает, когда нужен уровень.</li>
        <li><b>Затянуть группу:</b> Затяните пряди группы, как настоящий узел. Каждое пересечение сохраняет, что сверху и что снизу.</li>
        <li><b>Больше примеров:</b> 139 узоров с картинками, которые находятся по любому их названию. У многих узлов есть шаги завязывания.</li>
        <li><b>Вкладки:</b> Вкладки теперь помещаются на панели, прокручиваются, когда их много, и переставляются перетаскиванием. Несколько вкладок можно сохранить вместе в одном файле.</li>
        <li><b>Агент OpenStrand:</b> Опишите узор, и агент нарисует его за вас или нарисует узел шаг за шагом. Выберите модель и добавьте ключ в настройках, в разделе «Модели».</li>
        <li><b>Звуки интерфейса:</b> Кнопки, меню, вкладки и режимы теперь издают короткие звуки. Настроить или выключить их можно в общих настройках.</li>
        <li><b>Режим «Вращать»:</b> Треугольники отмечают концы, которые можно повернуть, а шкала показывает, на сколько вы повернули.</li>
        <li><b>Проекты сохраняют вид:</b> Проект теперь сохраняет свои настройки рисования и открывается таким, каким вы его сохранили.</li>
        <li><b>Маски:</b> Стёртые части маски теперь двигаются вместе со своим пересечением, а «Изменить маску» работает в любом режиме.</li>
        <li><b>Дублировать группу:</b> Копия теперь сохраняет уровни, порядок наложения и все свойства слоёв.</li>
        <li><b>Исправления:</b> Концы прядей больше не загибаются назад при сильном влиянии контрольных точек, а тени рядом с масками стали точнее.</li>
    </ul>
    <hr>
    <!-- Finnish -->
    <h2 dir="ltr">Tervetuloa OpenStrandStudio 2.1 -ohjelmaan</h2>
    <p dir="ltr">Tämä asentaa OpenStrandStudion tietokoneellesi. Sinut opastetaan asennuksen vaiheiden läpi.</p>
    <p dir="ltr">Mitä uutta versiossa 2.1:</p>
    <ul dir="ltr">
        <li><b>Kerrokset:</b> Uusi kerros -painikkeella säikeet sijoitetaan kerroksiin. Maski ei koskaan leikkaa ylemmän kerroksen säiettä. Asetusten uusi Kerrokset ja maskit -sivu näyttää, milloin kerros tarvitaan.</li>
        <li><b>Kiristä ryhmä:</b> Kiristä ryhmän säikeet kuin oikea solmu. Jokainen risteys säilyttää sen, mikä on päällä ja mikä alla.</li>
        <li><b>Laajempi esimerkkisivu:</b> 139 kuviota kuvineen, ja ne löytyvät millä tahansa nimellään. Monessa solmussa on mukana sitomisen vaiheet.</li>
        <li><b>Välilehdet:</b> Välilehdet mahtuvat nyt palkkiin, vierivät kun niitä on paljon, ja niiden järjestystä voi muuttaa vetämällä. Useita välilehtiä voi tallentaa yhdessä samaan tiedostoon.</li>
        <li><b>OpenStrand-agentti:</b> Kuvaile kuvio, niin agentti piirtää sen puolestasi tai piirtää solmun vaihe vaiheelta. Valitse malli ja lisää avaimesi asetuksissa, kohdassa Mallit.</li>
        <li><b>Käyttöliittymän äänet:</b> Painikkeet, valikot, välilehdet ja tilat soittavat nyt lyhyitä ääniä. Säädä tai mykistä ne Yleisissä asetuksissa.</li>
        <li><b>Kierrä-tila:</b> Kolmiot merkitsevät päät, joita voit kiertää, ja asteikko näyttää, kuinka paljon olet kiertänyt.</li>
        <li><b>Projektit säilyttävät ulkoasunsa:</b> Projekti tallentaa nyt piirtoasetuksensa ja aukeaa sellaisena kuin sen tallensit.</li>
        <li><b>Maskit:</b> Maskista pyyhityt kohdat liikkuvat nyt risteyksensä mukana, ja Muokkaa maskia toimii kaikissa tiloissa.</li>
        <li><b>Monista ryhmä:</b> Kopio säilyttää nyt kerroksensa, pinoamisjärjestyksen ja kaikki tasojen ominaisuudet.</li>
        <li><b>Korjaukset:</b> Säikeiden päät eivät enää taitu takaisin, kun ohjauspisteen vaikutus on suuri, ja varjot maskien vieressä ovat tarkempia.</li>
    </ul>
    <hr>
    <!-- Swedish -->
    <h2 dir="ltr">Välkommen till OpenStrandStudio 2.1</h2>
    <p dir="ltr">Detta installerar OpenStrandStudio på din dator. Du guidas genom stegen som behövs för att installera programmet.</p>
    <p dir="ltr">Nyheter i version 2.1:</p>
    <ul dir="ltr">
        <li><b>Nivåer:</b> Med Ny nivå lägger du strängar på nivåer. En mask skär aldrig en sträng på en högre nivå. Den nya sidan Nivåer och masker i Inställningar visar när du behöver en.</li>
        <li><b>Sträck gruppen:</b> Dra åt en grupps strängar som en riktig knut. Varje korsning behåller vad som ligger över och under.</li>
        <li><b>Större exempelsida:</b> 139 mönster med bild, som du hittar under vilket av deras namn som helst. Många knutar har med stegen för att knyta dem.</li>
        <li><b>Flikar:</b> Flikarna får nu plats i fältet, rullar när de är många och kan dras till en ny ordning. Flera flikar kan sparas tillsammans i en fil.</li>
        <li><b>OpenStrand-agenten:</b> Beskriv ett mönster så ritar agenten det åt dig, eller ritar en knut steg för steg. Välj en modell och lägg till din nyckel i Inställningar, under Modeller.</li>
        <li><b>Gränssnittsljud:</b> Knappar, menyer, flikar och lägen spelar nu korta ljud. Ändra eller stäng av dem i Allmänna inställningar.</li>
        <li><b>Läget Rotera:</b> Trianglar markerar ändarna du kan rotera, och en skala visar hur långt du har vridit.</li>
        <li><b>Projekt behåller sitt utseende:</b> Ett projekt sparar nu sina ritinställningar och öppnas som du sparade det.</li>
        <li><b>Masker:</b> Raderade delar av en mask följer nu med sin korsning, och Redigera mask fungerar i alla lägen.</li>
        <li><b>Duplicera grupp:</b> Kopian behåller nu sina nivåer, staplingsordningen och alla lagrens egenskaper.</li>
        <li><b>Åtgärdade fel:</b> Strängändar viker sig inte längre tillbaka vid högt inflytande för kontrollpunkterna, och skuggor intill masker är mer exakta.</li>
    </ul>
    <hr>
    <!-- Japanese -->
    <h2 dir="ltr">OpenStrandStudio 2.1 へようこそ</h2>
    <p dir="ltr">このプログラムは OpenStrandStudio をお使いのコンピューターにインストールします。インストールに必要な手順を順に案内します。</p>
    <p dir="ltr">バージョン 2.1 の新機能:</p>
    <ul dir="ltr">
        <li><b>レベル:</b> 「新しいレベル」でストランドをレベルに分けられます。マスクが上のレベルのストランドを切ることはありません。設定の新しい「レベルとマスク」ページで、レベルが必要な場面を説明しています。</li>
        <li><b>グループを引き締める:</b> グループのストランドを本物の結び目のように引き締めます。どの交差も上下の順番を保ちます。</li>
        <li><b>サンプルページの拡充:</b> 画像付きの 139 のデザインを、どの呼び名でも検索できます。多くの結び目には結び方の手順も付いています。</li>
        <li><b>タブ:</b> タブがバーに収まり、多いときはスクロールでき、ドラッグで並べ替えられます。複数のタブを 1 つのファイルにまとめて保存できます。</li>
        <li><b>OpenStrand エージェント:</b> デザインを説明すると、エージェントが描いてくれます。結び目を手順ごとに描くこともできます。設定の「モデル」でモデルを選び、キーを追加してください。</li>
        <li><b>インターフェース音:</b> ボタン、メニュー、タブ、モードで短い音が鳴るようになりました。一般設定で変更やオフができます。</li>
        <li><b>回転モード:</b> 回転できる端に三角形が表示され、ダイヤルで回した角度がわかります。</li>
        <li><b>見た目を保つプロジェクト:</b> プロジェクトに描画設定が保存され、保存したときと同じ見た目で開きます。</li>
        <li><b>マスク:</b> マスクの消した部分が交差と一緒に動くようになり、「マスクを編集」がどのモードでも使えます。</li>
        <li><b>グループを複製:</b> コピーがレベル、重ね順、すべてのレイヤーのプロパティを保つようになりました。</li>
        <li><b>修正:</b> 制御点の影響を強くしてもストランドの端が折り返さなくなり、マスク付近の影がより正確になりました。</li>
    </ul>
    <hr>
    <!-- Chinese -->
    <h2 dir="ltr">欢迎使用 OpenStrandStudio 2.1</h2>
    <p dir="ltr">本程序将在您的计算机上安装 OpenStrandStudio。安装向导将引导您完成必要的步骤。</p>
    <p dir="ltr">版本 2.1 的新功能:</p>
    <ul dir="ltr">
        <li><b>层级:</b> 用“新建层级”把绳股放到不同层级上。遮罩永远不会切断更高层级上的绳股。设置中新增的“层级与遮罩”页面说明何时需要层级。</li>
        <li><b>拉紧组:</b> 像拉紧真正的绳结一样拉紧一个组的绳股。每个交叉点都保持原来的上下关系。</li>
        <li><b>更大的示例页面:</b> 139 个带图片的设计，可以用任何名称搜索。许多绳结还附有打结步骤。</li>
        <li><b>标签页:</b> 标签页现在会适应标签栏，过多时可以滚动，并可拖动调整顺序。多个标签页可以一起保存到一个文件中。</li>
        <li><b>OpenStrand 智能体:</b> 描述一个设计，智能体就会为你画出来，也可以一步一步画出一个绳结。在设置的“模型”中选择模型并添加你的密钥。</li>
        <li><b>界面音效:</b> 按钮、菜单、标签页和模式现在都会播放简短的音效。可以在常规设置中调整或关闭。</li>
        <li><b>旋转模式:</b> 三角形标出可以旋转的端点，表盘显示你转了多少。</li>
        <li><b>项目保持原样:</b> 项目现在会保存自己的绘图设置，打开时与保存时一模一样。</li>
        <li><b>遮罩:</b> 遮罩中擦除的部分现在会随交叉点一起移动，“编辑遮罩”在任何模式下都能使用。</li>
        <li><b>复制组:</b> 副本现在会保留层级、堆叠顺序和所有图层属性。</li>
        <li><b>修复:</b> 控制点影响力较高时绳股端点不再向回折叠，遮罩附近的阴影也更准确。</li>
    </ul>
</body>
</html>
EOF

# Create welcome.html  (welcome Russian + localized sections). Template with #todo placeholders.
cat > "$RESOURCES_DIR/ru.lproj/welcome.html" << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
</head>
<body>
    <!-- Russian -->
    <h2 dir="ltr">Добро пожаловать в OpenStrandStudio 2.1</h2>
    <p>Эта программа установит OpenStrandStudio на ваш компьютер. Вы пройдёте все необходимые шаги установки.</p>
    <p>Что нового в версии 2.1:</p>
    <ul>
        <li><b>Уровни:</b> Кнопкой «Новый уровень» пряди раскладываются по уровням. Маска никогда не режет прядь на более высоком уровне. Новая страница «Уровни и маски» в настройках показывает, когда нужен уровень.</li>
        <li><b>Затянуть группу:</b> Затяните пряди группы, как настоящий узел. Каждое пересечение сохраняет, что сверху и что снизу.</li>
        <li><b>Больше примеров:</b> 139 узоров с картинками, которые находятся по любому их названию. У многих узлов есть шаги завязывания.</li>
        <li><b>Вкладки:</b> Вкладки теперь помещаются на панели, прокручиваются, когда их много, и переставляются перетаскиванием. Несколько вкладок можно сохранить вместе в одном файле.</li>
        <li><b>Агент OpenStrand:</b> Опишите узор, и агент нарисует его за вас или нарисует узел шаг за шагом. Выберите модель и добавьте ключ в настройках, в разделе «Модели».</li>
        <li><b>Звуки интерфейса:</b> Кнопки, меню, вкладки и режимы теперь издают короткие звуки. Настроить или выключить их можно в общих настройках.</li>
        <li><b>Режим «Вращать»:</b> Треугольники отмечают концы, которые можно повернуть, а шкала показывает, на сколько вы повернули.</li>
        <li><b>Проекты сохраняют вид:</b> Проект теперь сохраняет свои настройки рисования и открывается таким, каким вы его сохранили.</li>
        <li><b>Маски:</b> Стёртые части маски теперь двигаются вместе со своим пересечением, а «Изменить маску» работает в любом режиме.</li>
        <li><b>Дублировать группу:</b> Копия теперь сохраняет уровни, порядок наложения и все свойства слоёв.</li>
        <li><b>Исправления:</b> Концы прядей больше не загибаются назад при сильном влиянии контрольных точек, а тени рядом с масками стали точнее.</li>
    </ul>
    <hr>
    <!-- English -->
    <h2 dir="ltr">Welcome to OpenStrandStudio 2.1</h2>
    <p>This will install OpenStrandStudio on your computer. You will be guided through the steps necessary to install this software.</p>
    <p>What's New in Version 2.1:</p>
    <ul>
        <li><b>Levels:</b> Put strands on levels with New Level. A mask never cuts a strand on a higher level. The new Levels &amp; Masks page in Settings shows when you need one.</li>
        <li><b>Stretch Group:</b> Pull a group's strands tight like a real knot. Every crossing keeps its over and under.</li>
        <li><b>Bigger Samples Page:</b> 139 designs with pictures, found by any of their names. Many knots come with their tying steps.</li>
        <li><b>Tabs:</b> Tabs now fit the bar, scroll when there are many and can be dragged into a new order. Several tabs can be saved together in one file.</li>
        <li><b>OpenStrand Agent:</b> Describe a design and the agent draws it for you, or draws a knot step by step. Choose a model and add your key in Settings, under Models.</li>
        <li><b>Interface Sounds:</b> Buttons, menus, tabs and modes now play short sounds. Change them or turn them off in General Settings.</li>
        <li><b>Rotate Mode:</b> Triangles mark the ends you can rotate, and a dial shows how far you have turned.</li>
        <li><b>Projects Keep Their Look:</b> A project now saves its drawing settings, so it opens the way you saved it.</li>
        <li><b>Masks:</b> Erased parts of a mask now move with their crossing, and Edit Mask works in every mode.</li>
        <li><b>Duplicate Group:</b> The copy now keeps its levels, stacking order and every layer property.</li>
        <li><b>Fixes:</b> Strand ends no longer fold back at a high Control Point Influence, and shadows next to masks are more accurate.</li>
    </ul>
    <hr>
    <!-- German -->
    <h2 dir="ltr">Willkommen bei OpenStrandStudio 2.1</h2>
    <p>Dies installiert OpenStrandStudio auf Ihrem Computer. Sie werden durch die notwendigen Schritte geführt.</p>
    <p>Neu in Version 2.1:</p>
    <ul>
        <li><b>Stufen:</b> Mit Neue Stufe legen Sie Stränge auf Stufen. Eine Maske schneidet nie einen Strang auf einer höheren Stufe. Die neue Seite Stufen &amp; Masken in den Einstellungen zeigt, wann Sie eine brauchen.</li>
        <li><b>Gruppe straffen:</b> Ziehen Sie die Stränge einer Gruppe fest wie einen echten Knoten. Jede Kreuzung behält ihr Oben und Unten.</li>
        <li><b>Größere Beispielseite:</b> 139 Entwürfe mit Bild, auffindbar unter jedem ihrer Namen. Viele Knoten kommen mit ihren Knüpfschritten.</li>
        <li><b>Tabs:</b> Tabs passen jetzt in die Leiste, scrollen, wenn es viele sind, und lassen sich durch Ziehen neu ordnen. Mehrere Tabs lassen sich zusammen in einer Datei speichern.</li>
        <li><b>OpenStrand-Agent:</b> Beschreiben Sie einen Entwurf, und der Agent zeichnet ihn für Sie oder zeichnet einen Knoten Schritt für Schritt. Wählen Sie ein Modell und tragen Sie Ihren Schlüssel in den Einstellungen unter Modelle ein.</li>
        <li><b>Oberflächenklänge:</b> Schaltflächen, Menüs, Tabs und Modi spielen jetzt kurze Klänge. In den Einstellungen können Sie sie ändern oder ausschalten.</li>
        <li><b>Modus Drehen:</b> Dreiecke markieren die Enden, die Sie drehen können, und eine Skala zeigt, wie weit Sie gedreht haben.</li>
        <li><b>Projekte behalten ihr Aussehen:</b> Ein Projekt speichert jetzt seine Zeicheneinstellungen und öffnet sich so, wie Sie es gespeichert haben.</li>
        <li><b>Masken:</b> Radierte Stellen einer Maske bewegen sich jetzt mit ihrer Kreuzung, und Maske bearbeiten funktioniert in jedem Modus.</li>
        <li><b>Gruppe duplizieren:</b> Die Kopie behält jetzt ihre Stufen, die Stapelreihenfolge und alle Ebeneneigenschaften.</li>
        <li><b>Fehlerbehebungen:</b> Strangenden klappen bei hohem Kontrollpunkt-Einfluss nicht mehr zurück, und Schatten neben Masken sind genauer.</li>
    </ul>
    <hr>
    <!-- French -->
    <h2 dir="ltr">Bienvenue dans OpenStrandStudio 2.1</h2>
    <p>Ceci va installer OpenStrandStudio sur votre ordinateur. Vous serez guidé à travers les étapes nécessaires.</p>
    <p>Nouveautés de la version 2.1 :</p>
    <ul>
        <li><b>Niveaux:</b> Placez les brins sur des niveaux avec Nouv. Niveau. Un masque ne coupe jamais un brin d'un niveau plus haut. La nouvelle page Niveaux et masques des Paramètres montre quand en ajouter un.</li>
        <li><b>Étirer le groupe:</b> Serrez les brins d'un groupe comme un vrai nœud. Chaque croisement garde son dessus et son dessous.</li>
        <li><b>Page Exemples agrandie:</b> 139 motifs avec image, trouvés par n'importe lequel de leurs noms. Beaucoup de nœuds viennent avec leurs étapes.</li>
        <li><b>Onglets:</b> Les onglets tiennent dans la barre, défilent quand ils sont nombreux et se réordonnent par glisser. Plusieurs onglets peuvent être enregistrés ensemble dans un seul fichier.</li>
        <li><b>Agent OpenStrand:</b> Décrivez un motif et l'agent le dessine pour vous, ou dessine un nœud étape par étape. Choisissez un modèle et ajoutez votre clé dans les Paramètres, sous Modèles.</li>
        <li><b>Sons de l'interface:</b> Boutons, menus, onglets et modes jouent maintenant de courts sons. Réglez-les ou coupez-les dans les Paramètres généraux.</li>
        <li><b>Mode Pivoter:</b> Des triangles marquent les extrémités que vous pouvez faire pivoter, et un cadran montre de combien vous avez tourné.</li>
        <li><b>Des projets fidèles:</b> Un projet enregistre maintenant ses réglages de dessin et s'ouvre tel que vous l'avez enregistré.</li>
        <li><b>Masques:</b> Les parties effacées d'un masque suivent maintenant leur croisement, et Éditer Masque fonctionne dans tous les modes.</li>
        <li><b>Dupliquer Groupe:</b> La copie garde maintenant ses niveaux, l'ordre d'empilement et toutes les propriétés des couches.</li>
        <li><b>Corrections:</b> Les extrémités des brins ne se replient plus avec une forte Influence du Point de Contrôle, et les ombres près des masques sont plus justes.</li>
    </ul>
    <hr>
    <!-- Italian -->
    <h2 dir="ltr">Benvenuto in OpenStrandStudio 2.1</h2>
    <p>Questa procedura installerà OpenStrandStudio sul tuo computer.</p>
    <p>Novità della versione 2.1:</p>
    <ul>
        <li><b>Piani:</b> Con Nuovo Piano metti i trefoli su piani diversi. Una maschera non taglia mai un trefolo di un piano più alto. La nuova pagina Piani e maschere nelle Impostazioni mostra quando ne serve uno.</li>
        <li><b>Tendi gruppo:</b> Stringi i trefoli di un gruppo come un vero nodo. Ogni incrocio mantiene il suo sopra e sotto.</li>
        <li><b>Pagina Esempi più grande:</b> 139 disegni con immagine, che trovi con qualsiasi loro nome. Molti nodi hanno i passaggi per farli.</li>
        <li><b>Schede:</b> Le schede ora stanno nella barra, scorrono quando sono tante e si riordinano trascinandole. Più schede si possono salvare insieme in un solo file.</li>
        <li><b>Agente OpenStrand:</b> Descrivi un disegno e l'agente lo disegna per te, o disegna un nodo passo per passo. Scegli un modello e aggiungi la tua chiave nelle Impostazioni, alla voce Modelli.</li>
        <li><b>Suoni dell'interfaccia:</b> Pulsanti, menu, schede e modalità ora riproducono brevi suoni. Regolali o disattivali in Impostazioni Generali.</li>
        <li><b>Modalità Ruota:</b> Dei triangoli segnano le estremità che puoi ruotare, e un quadrante mostra di quanto hai girato.</li>
        <li><b>Progetti fedeli:</b> Un progetto ora salva le sue impostazioni di disegno e si apre come l'hai salvato.</li>
        <li><b>Maschere:</b> Le parti cancellate di una maschera ora seguono il loro incrocio, e Modifica Maschera funziona in ogni modalità.</li>
        <li><b>Duplica Gruppo:</b> La copia ora mantiene i piani, l'ordine di sovrapposizione e tutte le proprietà dei livelli.</li>
        <li><b>Correzioni:</b> Le estremità dei trefoli non si ripiegano più con un'alta Influenza Punto di Controllo, e le ombre vicino alle maschere sono più precise.</li>
    </ul>
    <hr>
    <!-- Spanish -->
    <h2 dir="ltr">Bienvenido a OpenStrandStudio 2.1</h2>
    <p>Este asistente instalará OpenStrandStudio en su equipo.</p>
    <p>Novedades de la versión 2.1:</p>
    <ul>
        <li><b>Niveles:</b> Con Nuevo Nivel colocas los cordones en niveles. Una máscara nunca corta un cordón de un nivel más alto. La nueva página Niveles y máscaras de la Configuración muestra cuándo necesitas uno.</li>
        <li><b>Estirar grupo:</b> Aprieta los cordones de un grupo como un nudo real. Cada cruce conserva lo que va arriba y lo que va abajo.</li>
        <li><b>Página de Ejemplos más grande:</b> 139 diseños con imagen, que encuentras por cualquiera de sus nombres. Muchos nudos traen sus pasos para atarlos.</li>
        <li><b>Pestañas:</b> Las pestañas ahora caben en la barra, se desplazan cuando hay muchas y se reordenan arrastrándolas. Puedes guardar varias pestañas juntas en un solo archivo.</li>
        <li><b>Agente OpenStrand:</b> Describe un diseño y el agente lo dibuja por ti, o dibuja un nudo paso a paso. Elige un modelo y añade tu clave en la Configuración, en Modelos.</li>
        <li><b>Sonidos de la interfaz:</b> Botones, menús, pestañas y modos reproducen ahora sonidos cortos. Ajústalos o apágalos en Configuración General.</li>
        <li><b>Modo Rotar:</b> Unos triángulos marcan los extremos que puedes girar, y un dial muestra cuánto has girado.</li>
        <li><b>Proyectos fieles:</b> Un proyecto guarda ahora sus ajustes de dibujo y se abre tal como lo guardaste.</li>
        <li><b>Máscaras:</b> Las partes borradas de una máscara ahora se mueven con su cruce, y Editar Máscara funciona en todos los modos.</li>
        <li><b>Duplicar Grupo:</b> La copia conserva ahora sus niveles, el orden de apilado y todas las propiedades de las capas.</li>
        <li><b>Correcciones:</b> Los extremos de los cordones ya no se doblan con una Influencia del Punto de Control alta, y las sombras junto a las máscaras son más precisas.</li>
    </ul>
    <hr>
    <!-- Portuguese -->
    <h2 dir="ltr">Bem-vindo ao OpenStrandStudio 2.1</h2>
    <p>Este assistente instalará o OpenStrandStudio no seu computador.</p>
    <p>Novidades da versão 2.1:</p>
    <ul>
        <li><b>Níveis:</b> Com Novo Nível, as mechas ficam em níveis. Uma máscara nunca corta uma mecha de um nível mais alto. A nova página Níveis e máscaras nas Configurações mostra quando usar um.</li>
        <li><b>Esticar grupo:</b> Aperte as mechas de um grupo como um nó de verdade. Cada cruzamento mantém o que fica por cima e por baixo.</li>
        <li><b>Página de Exemplos maior:</b> 139 desenhos com imagem, encontrados por qualquer um dos seus nomes. Muitos nós vêm com os passos para atá-los.</li>
        <li><b>Abas:</b> As abas agora cabem na barra, rolam quando são muitas e podem ser arrastadas para mudar a ordem. Várias abas podem ser salvas juntas num só arquivo.</li>
        <li><b>Agente OpenStrand:</b> Descreva um desenho e o agente o desenha para você, ou desenha um nó passo a passo. Escolha um modelo e adicione a sua chave nas Configurações, em Modelos.</li>
        <li><b>Sons da interface:</b> Botões, menus, abas e modos tocam agora sons curtos. Ajuste-os ou desligue-os em Configurações Gerais.</li>
        <li><b>Modo Girar:</b> Triângulos marcam as pontas que pode girar, e um mostrador mostra quanto já girou.</li>
        <li><b>Projetos fiéis:</b> Um projeto agora salva as suas configurações de desenho e abre como foi salvo.</li>
        <li><b>Máscaras:</b> As partes apagadas de uma máscara agora acompanham o seu cruzamento, e Editar Máscara funciona em todos os modos.</li>
        <li><b>Duplicar Grupo:</b> A cópia agora mantém os níveis, a ordem de empilhamento e todas as propriedades das camadas.</li>
        <li><b>Correções:</b> As pontas das mechas já não se dobram com uma Influência do Ponto de Controle alta, e as sombras junto às máscaras estão mais precisas.</li>
    </ul>
    <hr>
    <!-- Hebrew -->
    <div dir="rtl">
    <h2>&#x05D1;&#x05E8;&#x05D5;&#x05DB;&#x05D9;&#x05DD; &#x05D4;&#x05D1;&#x05D0;&#x05D9;&#x05DD; &#x05DC;-OpenStrandStudio 2.1</h2>
    <p>&#x05D0;&#x05E9;&#x05E3; &#x05D6;&#x05D4; &#x05D9;&#x05EA;&#x05E7;&#x05D9;&#x05DF; &#x05D0;&#x05EA; OpenStrandStudio &#x05D1;&#x05DE;&#x05D7;&#x05E9;&#x05D1; &#x05E9;&#x05DC;&#x05DA;.</p>
    <p>&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9; &#x05D1;&#x05D2;&#x05E8;&#x05E1;&#x05D4; 2.1:</p>
    <ul>
        <li><b>&#x05E8;&#x05DE;&#x05D5;&#x05EA;:</b> &#x05E2;&#x05DD; &#x05F4;&#x05E8;&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9;&#x05D4;&#x05F4; &#x05DE;&#x05E0;&#x05D9;&#x05D7;&#x05D9;&#x05DD; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05D1;&#x05E8;&#x05DE;&#x05D5;&#x05EA;. &#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D0;&#x05E3; &#x05E4;&#x05E2;&#x05DD; &#x05DC;&#x05D0; &#x05D7;&#x05D5;&#x05EA;&#x05DB;&#x05EA; &#x05D7;&#x05D5;&#x05D8; &#x05E9;&#x05E0;&#x05DE;&#x05E6;&#x05D0; &#x05D1;&#x05E8;&#x05DE;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4; &#x05D9;&#x05D5;&#x05EA;&#x05E8;. &#x05D4;&#x05D3;&#x05E3; &#x05D4;&#x05D7;&#x05D3;&#x05E9; &#x05F4;&#x05E8;&#x05DE;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;&#x05F4; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DE;&#x05EA;&#x05D9; &#x05E6;&#x05E8;&#x05D9;&#x05DA; &#x05E8;&#x05DE;&#x05D4;.</li>
        <li><b>&#x05DE;&#x05EA;&#x05D9;&#x05D7;&#x05EA; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05DE;&#x05D5;&#x05EA;&#x05D7;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4; &#x05DB;&#x05DE;&#x05D5; &#x05E7;&#x05E9;&#x05E8; &#x05D0;&#x05DE;&#x05D9;&#x05EA;&#x05D9;. &#x05DB;&#x05DC; &#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05EA; &#x05E2;&#x05DC; &#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05E2;&#x05DC; &#x05D5;&#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05EA;&#x05D7;&#x05EA;.</li>
        <li><b>&#x05D3;&#x05E3; &#x05D3;&#x05D5;&#x05D2;&#x05DE;&#x05D0;&#x05D5;&#x05EA; &#x05D2;&#x05D3;&#x05D5;&#x05DC; &#x05D9;&#x05D5;&#x05EA;&#x05E8;:</b> 139 &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1;&#x05D9;&#x05DD; &#x05E2;&#x05DD; &#x05EA;&#x05DE;&#x05D5;&#x05E0;&#x05D4;, &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05DE;&#x05E6;&#x05D5;&#x05D0; &#x05D1;&#x05DB;&#x05DC; &#x05D0;&#x05D7;&#x05D3; &#x05DE;&#x05D4;&#x05E9;&#x05DE;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;. &#x05DC;&#x05E7;&#x05E9;&#x05E8;&#x05D9;&#x05DD; &#x05E8;&#x05D1;&#x05D9;&#x05DD; &#x05D9;&#x05E9; &#x05D2;&#x05DD; &#x05E9;&#x05DC;&#x05D1;&#x05D9; &#x05E7;&#x05E9;&#x05D9;&#x05E8;&#x05D4;.</li>
        <li><b>&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA;:</b> &#x05D4;&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05E0;&#x05DB;&#x05E0;&#x05E1;&#x05D5;&#x05EA; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D1;&#x05E1;&#x05E8;&#x05D2;&#x05DC;, &#x05E0;&#x05D2;&#x05DC;&#x05DC;&#x05D5;&#x05EA; &#x05DB;&#x05E9;&#x05D9;&#x05E9; &#x05D4;&#x05E8;&#x05D1;&#x05D4;, &#x05D5;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05D2;&#x05E8;&#x05D5;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05DF; &#x05DB;&#x05D3;&#x05D9; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05EA; &#x05D4;&#x05E1;&#x05D3;&#x05E8;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05DE;&#x05D5;&#x05E8; &#x05DB;&#x05DE;&#x05D4; &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D9;&#x05D7;&#x05D3; &#x05D1;&#x05E7;&#x05D5;&#x05D1;&#x05E5; &#x05D0;&#x05D7;&#x05D3;.</li>
        <li><b>&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05E9;&#x05DC; OpenStrand:</b> &#x05DE;&#x05EA;&#x05D0;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1; &#x05D5;&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05D5; &#x05D1;&#x05E9;&#x05D1;&#x05D9;&#x05DC;&#x05DB;&#x05DD;, &#x05D0;&#x05D5; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05E7;&#x05E9;&#x05E8; &#x05E9;&#x05DC;&#x05D1; &#x05D0;&#x05D7;&#x05E8; &#x05E9;&#x05DC;&#x05D1;. &#x05D1;&#x05D5;&#x05D7;&#x05E8;&#x05D9;&#x05DD; &#x05DE;&#x05D5;&#x05D3;&#x05DC; &#x05D5;&#x05DE;&#x05D5;&#x05E1;&#x05D9;&#x05E4;&#x05D9;&#x05DD; &#x05DE;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA;, &#x05EA;&#x05D7;&#x05EA; &#x05F4;&#x05DE;&#x05D5;&#x05D3;&#x05DC;&#x05D9;&#x05DD;&#x05F4;.</li>
        <li><b>&#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9; &#x05DE;&#x05DE;&#x05E9;&#x05E7;:</b> &#x05DB;&#x05E4;&#x05EA;&#x05D5;&#x05E8;&#x05D9;&#x05DD;, &#x05EA;&#x05E4;&#x05E8;&#x05D9;&#x05D8;&#x05D9;&#x05DD;, &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E6;&#x05D1;&#x05D9;&#x05DD; &#x05DE;&#x05E9;&#x05DE;&#x05D9;&#x05E2;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9;&#x05DD; &#x05E7;&#x05E6;&#x05E8;&#x05D9;&#x05DD;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05D5; &#x05DC;&#x05DB;&#x05D1;&#x05D5;&#x05EA; &#x05D0;&#x05D5;&#x05EA;&#x05DD; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05DB;&#x05DC;&#x05DC;&#x05D9;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05DE;&#x05E6;&#x05D1; &#x05E1;&#x05D9;&#x05D1;&#x05D5;&#x05D1;:</b> &#x05DE;&#x05E9;&#x05D5;&#x05DC;&#x05E9;&#x05D9;&#x05DD; &#x05DE;&#x05E1;&#x05DE;&#x05E0;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E1;&#x05D5;&#x05D1;&#x05D1;, &#x05D5;&#x05D7;&#x05D5;&#x05D2;&#x05D4; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DB;&#x05DE;&#x05D4; &#x05E1;&#x05D5;&#x05D1;&#x05D1;&#x05EA;&#x05DD;.</li>
        <li><b>&#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05DC; &#x05D4;&#x05DE;&#x05E8;&#x05D0;&#x05D4;:</b> &#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D0;&#x05EA; &#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05E6;&#x05D9;&#x05D5;&#x05E8; &#x05E9;&#x05DC;&#x05D5; &#x05D5;&#x05E0;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D3;&#x05D9;&#x05D5;&#x05E7; &#x05DB;&#x05E4;&#x05D9; &#x05E9;&#x05E9;&#x05DE;&#x05E8;&#x05EA;&#x05DD; &#x05D0;&#x05D5;&#x05EA;&#x05D5;.</li>
        <li><b>&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;:</b> &#x05D7;&#x05DC;&#x05E7;&#x05D9;&#x05DD; &#x05E9;&#x05E0;&#x05DE;&#x05D7;&#x05E7;&#x05D5; &#x05DE;&#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D6;&#x05D6;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DD; &#x05D4;&#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;, &#x05D5;&#x05F4;&#x05E2;&#x05E8;&#x05D5;&#x05DA; &#x05DE;&#x05E1;&#x05DB;&#x05D4;&#x05F4; &#x05E2;&#x05D5;&#x05D1;&#x05D3; &#x05D1;&#x05DB;&#x05DC; &#x05DE;&#x05E6;&#x05D1;.</li>
        <li><b>&#x05E9;&#x05DB;&#x05E4;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05D4;&#x05E2;&#x05D5;&#x05EA;&#x05E7; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DC; &#x05D4;&#x05E8;&#x05DE;&#x05D5;&#x05EA;, &#x05E2;&#x05DC; &#x05E1;&#x05D3;&#x05E8; &#x05D4;&#x05E2;&#x05E8;&#x05D9;&#x05DE;&#x05D4; &#x05D5;&#x05E2;&#x05DC; &#x05DB;&#x05DC; &#x05DE;&#x05D0;&#x05E4;&#x05D9;&#x05D9;&#x05E0;&#x05D9; &#x05D4;&#x05E9;&#x05DB;&#x05D1;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05EA;&#x05D9;&#x05E7;&#x05D5;&#x05E0;&#x05D9;&#x05DD;:</b> &#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05DC; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05DB;&#x05D1;&#x05E8; &#x05DC;&#x05D0; &#x05DE;&#x05EA;&#x05E7;&#x05E4;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D0;&#x05D7;&#x05D5;&#x05E8; &#x05DB;&#x05E9;&#x05D4;&#x05E9;&#x05E4;&#x05E2;&#x05EA; &#x05E0;&#x05E7;&#x05D5;&#x05D3;&#x05EA; &#x05D4;&#x05D1;&#x05E7;&#x05E8;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4;, &#x05D5;&#x05D4;&#x05E6;&#x05DC;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D9;&#x05D3; &#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA; &#x05DE;&#x05D3;&#x05D5;&#x05D9;&#x05E7;&#x05D9;&#x05DD; &#x05D9;&#x05D5;&#x05EA;&#x05E8;.</li>
    </ul>
    </div>
    <hr>
    <!-- Finnish -->
    <h2 dir="ltr">Tervetuloa OpenStrandStudio 2.1 -ohjelmaan</h2>
    <p>Tämä asentaa OpenStrandStudion tietokoneellesi. Sinut opastetaan asennuksen vaiheiden läpi.</p>
    <p>Mitä uutta versiossa 2.1:</p>
    <ul>
        <li><b>Kerrokset:</b> Uusi kerros -painikkeella säikeet sijoitetaan kerroksiin. Maski ei koskaan leikkaa ylemmän kerroksen säiettä. Asetusten uusi Kerrokset ja maskit -sivu näyttää, milloin kerros tarvitaan.</li>
        <li><b>Kiristä ryhmä:</b> Kiristä ryhmän säikeet kuin oikea solmu. Jokainen risteys säilyttää sen, mikä on päällä ja mikä alla.</li>
        <li><b>Laajempi esimerkkisivu:</b> 139 kuviota kuvineen, ja ne löytyvät millä tahansa nimellään. Monessa solmussa on mukana sitomisen vaiheet.</li>
        <li><b>Välilehdet:</b> Välilehdet mahtuvat nyt palkkiin, vierivät kun niitä on paljon, ja niiden järjestystä voi muuttaa vetämällä. Useita välilehtiä voi tallentaa yhdessä samaan tiedostoon.</li>
        <li><b>OpenStrand-agentti:</b> Kuvaile kuvio, niin agentti piirtää sen puolestasi tai piirtää solmun vaihe vaiheelta. Valitse malli ja lisää avaimesi asetuksissa, kohdassa Mallit.</li>
        <li><b>Käyttöliittymän äänet:</b> Painikkeet, valikot, välilehdet ja tilat soittavat nyt lyhyitä ääniä. Säädä tai mykistä ne Yleisissä asetuksissa.</li>
        <li><b>Kierrä-tila:</b> Kolmiot merkitsevät päät, joita voit kiertää, ja asteikko näyttää, kuinka paljon olet kiertänyt.</li>
        <li><b>Projektit säilyttävät ulkoasunsa:</b> Projekti tallentaa nyt piirtoasetuksensa ja aukeaa sellaisena kuin sen tallensit.</li>
        <li><b>Maskit:</b> Maskista pyyhityt kohdat liikkuvat nyt risteyksensä mukana, ja Muokkaa maskia toimii kaikissa tiloissa.</li>
        <li><b>Monista ryhmä:</b> Kopio säilyttää nyt kerroksensa, pinoamisjärjestyksen ja kaikki tasojen ominaisuudet.</li>
        <li><b>Korjaukset:</b> Säikeiden päät eivät enää taitu takaisin, kun ohjauspisteen vaikutus on suuri, ja varjot maskien vieressä ovat tarkempia.</li>
    </ul>
    <hr>
    <!-- Swedish -->
    <h2 dir="ltr">Välkommen till OpenStrandStudio 2.1</h2>
    <p>Detta installerar OpenStrandStudio på din dator. Du guidas genom stegen som behövs för att installera programmet.</p>
    <p>Nyheter i version 2.1:</p>
    <ul>
        <li><b>Nivåer:</b> Med Ny nivå lägger du strängar på nivåer. En mask skär aldrig en sträng på en högre nivå. Den nya sidan Nivåer och masker i Inställningar visar när du behöver en.</li>
        <li><b>Sträck gruppen:</b> Dra åt en grupps strängar som en riktig knut. Varje korsning behåller vad som ligger över och under.</li>
        <li><b>Större exempelsida:</b> 139 mönster med bild, som du hittar under vilket av deras namn som helst. Många knutar har med stegen för att knyta dem.</li>
        <li><b>Flikar:</b> Flikarna får nu plats i fältet, rullar när de är många och kan dras till en ny ordning. Flera flikar kan sparas tillsammans i en fil.</li>
        <li><b>OpenStrand-agenten:</b> Beskriv ett mönster så ritar agenten det åt dig, eller ritar en knut steg för steg. Välj en modell och lägg till din nyckel i Inställningar, under Modeller.</li>
        <li><b>Gränssnittsljud:</b> Knappar, menyer, flikar och lägen spelar nu korta ljud. Ändra eller stäng av dem i Allmänna inställningar.</li>
        <li><b>Läget Rotera:</b> Trianglar markerar ändarna du kan rotera, och en skala visar hur långt du har vridit.</li>
        <li><b>Projekt behåller sitt utseende:</b> Ett projekt sparar nu sina ritinställningar och öppnas som du sparade det.</li>
        <li><b>Masker:</b> Raderade delar av en mask följer nu med sin korsning, och Redigera mask fungerar i alla lägen.</li>
        <li><b>Duplicera grupp:</b> Kopian behåller nu sina nivåer, staplingsordningen och alla lagrens egenskaper.</li>
        <li><b>Åtgärdade fel:</b> Strängändar viker sig inte längre tillbaka vid högt inflytande för kontrollpunkterna, och skuggor intill masker är mer exakta.</li>
    </ul>
    <hr>
    <!-- Japanese -->
    <h2 dir="ltr">OpenStrandStudio 2.1 へようこそ</h2>
    <p>このプログラムは OpenStrandStudio をお使いのコンピューターにインストールします。インストールに必要な手順を順に案内します。</p>
    <p>バージョン 2.1 の新機能:</p>
    <ul>
        <li><b>レベル:</b> 「新しいレベル」でストランドをレベルに分けられます。マスクが上のレベルのストランドを切ることはありません。設定の新しい「レベルとマスク」ページで、レベルが必要な場面を説明しています。</li>
        <li><b>グループを引き締める:</b> グループのストランドを本物の結び目のように引き締めます。どの交差も上下の順番を保ちます。</li>
        <li><b>サンプルページの拡充:</b> 画像付きの 139 のデザインを、どの呼び名でも検索できます。多くの結び目には結び方の手順も付いています。</li>
        <li><b>タブ:</b> タブがバーに収まり、多いときはスクロールでき、ドラッグで並べ替えられます。複数のタブを 1 つのファイルにまとめて保存できます。</li>
        <li><b>OpenStrand エージェント:</b> デザインを説明すると、エージェントが描いてくれます。結び目を手順ごとに描くこともできます。設定の「モデル」でモデルを選び、キーを追加してください。</li>
        <li><b>インターフェース音:</b> ボタン、メニュー、タブ、モードで短い音が鳴るようになりました。一般設定で変更やオフができます。</li>
        <li><b>回転モード:</b> 回転できる端に三角形が表示され、ダイヤルで回した角度がわかります。</li>
        <li><b>見た目を保つプロジェクト:</b> プロジェクトに描画設定が保存され、保存したときと同じ見た目で開きます。</li>
        <li><b>マスク:</b> マスクの消した部分が交差と一緒に動くようになり、「マスクを編集」がどのモードでも使えます。</li>
        <li><b>グループを複製:</b> コピーがレベル、重ね順、すべてのレイヤーのプロパティを保つようになりました。</li>
        <li><b>修正:</b> 制御点の影響を強くしてもストランドの端が折り返さなくなり、マスク付近の影がより正確になりました。</li>
    </ul>
    <hr>
    <!-- Chinese -->
    <h2 dir="ltr">欢迎使用 OpenStrandStudio 2.1</h2>
    <p>本程序将在您的计算机上安装 OpenStrandStudio。安装向导将引导您完成必要的步骤。</p>
    <p>版本 2.1 的新功能:</p>
    <ul>
        <li><b>层级:</b> 用“新建层级”把绳股放到不同层级上。遮罩永远不会切断更高层级上的绳股。设置中新增的“层级与遮罩”页面说明何时需要层级。</li>
        <li><b>拉紧组:</b> 像拉紧真正的绳结一样拉紧一个组的绳股。每个交叉点都保持原来的上下关系。</li>
        <li><b>更大的示例页面:</b> 139 个带图片的设计，可以用任何名称搜索。许多绳结还附有打结步骤。</li>
        <li><b>标签页:</b> 标签页现在会适应标签栏，过多时可以滚动，并可拖动调整顺序。多个标签页可以一起保存到一个文件中。</li>
        <li><b>OpenStrand 智能体:</b> 描述一个设计，智能体就会为你画出来，也可以一步一步画出一个绳结。在设置的“模型”中选择模型并添加你的密钥。</li>
        <li><b>界面音效:</b> 按钮、菜单、标签页和模式现在都会播放简短的音效。可以在常规设置中调整或关闭。</li>
        <li><b>旋转模式:</b> 三角形标出可以旋转的端点，表盘显示你转了多少。</li>
        <li><b>项目保持原样:</b> 项目现在会保存自己的绘图设置，打开时与保存时一模一样。</li>
        <li><b>遮罩:</b> 遮罩中擦除的部分现在会随交叉点一起移动，“编辑遮罩”在任何模式下都能使用。</li>
        <li><b>复制组:</b> 副本现在会保留层级、堆叠顺序和所有图层属性。</li>
        <li><b>修复:</b> 控制点影响力较高时绳股端点不再向回折叠，遮罩附近的阴影也更准确。</li>
    </ul>
</body>
</html>
EOF

# Create welcome.html  (welcome Finnish + localized sections). Template with #todo placeholders.
cat > "$RESOURCES_DIR/fi.lproj/welcome.html" << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
</head>
<body>
    <!-- Finnish -->
    <h2 dir="ltr">Tervetuloa OpenStrandStudio 2.1 -ohjelmaan</h2>
    <p>Tämä asentaa OpenStrandStudion tietokoneellesi. Sinut opastetaan asennuksen vaiheiden läpi.</p>
    <p>Mitä uutta versiossa 2.1:</p>
    <ul>
        <li><b>Kerrokset:</b> Uusi kerros -painikkeella säikeet sijoitetaan kerroksiin. Maski ei koskaan leikkaa ylemmän kerroksen säiettä. Asetusten uusi Kerrokset ja maskit -sivu näyttää, milloin kerros tarvitaan.</li>
        <li><b>Kiristä ryhmä:</b> Kiristä ryhmän säikeet kuin oikea solmu. Jokainen risteys säilyttää sen, mikä on päällä ja mikä alla.</li>
        <li><b>Laajempi esimerkkisivu:</b> 139 kuviota kuvineen, ja ne löytyvät millä tahansa nimellään. Monessa solmussa on mukana sitomisen vaiheet.</li>
        <li><b>Välilehdet:</b> Välilehdet mahtuvat nyt palkkiin, vierivät kun niitä on paljon, ja niiden järjestystä voi muuttaa vetämällä. Useita välilehtiä voi tallentaa yhdessä samaan tiedostoon.</li>
        <li><b>OpenStrand-agentti:</b> Kuvaile kuvio, niin agentti piirtää sen puolestasi tai piirtää solmun vaihe vaiheelta. Valitse malli ja lisää avaimesi asetuksissa, kohdassa Mallit.</li>
        <li><b>Käyttöliittymän äänet:</b> Painikkeet, valikot, välilehdet ja tilat soittavat nyt lyhyitä ääniä. Säädä tai mykistä ne Yleisissä asetuksissa.</li>
        <li><b>Kierrä-tila:</b> Kolmiot merkitsevät päät, joita voit kiertää, ja asteikko näyttää, kuinka paljon olet kiertänyt.</li>
        <li><b>Projektit säilyttävät ulkoasunsa:</b> Projekti tallentaa nyt piirtoasetuksensa ja aukeaa sellaisena kuin sen tallensit.</li>
        <li><b>Maskit:</b> Maskista pyyhityt kohdat liikkuvat nyt risteyksensä mukana, ja Muokkaa maskia toimii kaikissa tiloissa.</li>
        <li><b>Monista ryhmä:</b> Kopio säilyttää nyt kerroksensa, pinoamisjärjestyksen ja kaikki tasojen ominaisuudet.</li>
        <li><b>Korjaukset:</b> Säikeiden päät eivät enää taitu takaisin, kun ohjauspisteen vaikutus on suuri, ja varjot maskien vieressä ovat tarkempia.</li>
    </ul>
    <hr>
    <!-- English -->
    <h2 dir="ltr">Welcome to OpenStrandStudio 2.1</h2>
    <p>This will install OpenStrandStudio on your computer. You will be guided through the steps necessary to install this software.</p>
    <p>What's New in Version 2.1:</p>
    <ul>
        <li><b>Levels:</b> Put strands on levels with New Level. A mask never cuts a strand on a higher level. The new Levels &amp; Masks page in Settings shows when you need one.</li>
        <li><b>Stretch Group:</b> Pull a group's strands tight like a real knot. Every crossing keeps its over and under.</li>
        <li><b>Bigger Samples Page:</b> 139 designs with pictures, found by any of their names. Many knots come with their tying steps.</li>
        <li><b>Tabs:</b> Tabs now fit the bar, scroll when there are many and can be dragged into a new order. Several tabs can be saved together in one file.</li>
        <li><b>OpenStrand Agent:</b> Describe a design and the agent draws it for you, or draws a knot step by step. Choose a model and add your key in Settings, under Models.</li>
        <li><b>Interface Sounds:</b> Buttons, menus, tabs and modes now play short sounds. Change them or turn them off in General Settings.</li>
        <li><b>Rotate Mode:</b> Triangles mark the ends you can rotate, and a dial shows how far you have turned.</li>
        <li><b>Projects Keep Their Look:</b> A project now saves its drawing settings, so it opens the way you saved it.</li>
        <li><b>Masks:</b> Erased parts of a mask now move with their crossing, and Edit Mask works in every mode.</li>
        <li><b>Duplicate Group:</b> The copy now keeps its levels, stacking order and every layer property.</li>
        <li><b>Fixes:</b> Strand ends no longer fold back at a high Control Point Influence, and shadows next to masks are more accurate.</li>
    </ul>
    <hr>
    <!-- German -->
    <h2 dir="ltr">Willkommen bei OpenStrandStudio 2.1</h2>
    <p>Dies installiert OpenStrandStudio auf Ihrem Computer. Sie werden durch die notwendigen Schritte geführt.</p>
    <p>Neu in Version 2.1:</p>
    <ul>
        <li><b>Stufen:</b> Mit Neue Stufe legen Sie Stränge auf Stufen. Eine Maske schneidet nie einen Strang auf einer höheren Stufe. Die neue Seite Stufen &amp; Masken in den Einstellungen zeigt, wann Sie eine brauchen.</li>
        <li><b>Gruppe straffen:</b> Ziehen Sie die Stränge einer Gruppe fest wie einen echten Knoten. Jede Kreuzung behält ihr Oben und Unten.</li>
        <li><b>Größere Beispielseite:</b> 139 Entwürfe mit Bild, auffindbar unter jedem ihrer Namen. Viele Knoten kommen mit ihren Knüpfschritten.</li>
        <li><b>Tabs:</b> Tabs passen jetzt in die Leiste, scrollen, wenn es viele sind, und lassen sich durch Ziehen neu ordnen. Mehrere Tabs lassen sich zusammen in einer Datei speichern.</li>
        <li><b>OpenStrand-Agent:</b> Beschreiben Sie einen Entwurf, und der Agent zeichnet ihn für Sie oder zeichnet einen Knoten Schritt für Schritt. Wählen Sie ein Modell und tragen Sie Ihren Schlüssel in den Einstellungen unter Modelle ein.</li>
        <li><b>Oberflächenklänge:</b> Schaltflächen, Menüs, Tabs und Modi spielen jetzt kurze Klänge. In den Einstellungen können Sie sie ändern oder ausschalten.</li>
        <li><b>Modus Drehen:</b> Dreiecke markieren die Enden, die Sie drehen können, und eine Skala zeigt, wie weit Sie gedreht haben.</li>
        <li><b>Projekte behalten ihr Aussehen:</b> Ein Projekt speichert jetzt seine Zeicheneinstellungen und öffnet sich so, wie Sie es gespeichert haben.</li>
        <li><b>Masken:</b> Radierte Stellen einer Maske bewegen sich jetzt mit ihrer Kreuzung, und Maske bearbeiten funktioniert in jedem Modus.</li>
        <li><b>Gruppe duplizieren:</b> Die Kopie behält jetzt ihre Stufen, die Stapelreihenfolge und alle Ebeneneigenschaften.</li>
        <li><b>Fehlerbehebungen:</b> Strangenden klappen bei hohem Kontrollpunkt-Einfluss nicht mehr zurück, und Schatten neben Masken sind genauer.</li>
    </ul>
    <hr>
    <!-- French -->
    <h2 dir="ltr">Bienvenue dans OpenStrandStudio 2.1</h2>
    <p>Ceci va installer OpenStrandStudio sur votre ordinateur. Vous serez guidé à travers les étapes nécessaires.</p>
    <p>Nouveautés de la version 2.1 :</p>
    <ul>
        <li><b>Niveaux:</b> Placez les brins sur des niveaux avec Nouv. Niveau. Un masque ne coupe jamais un brin d'un niveau plus haut. La nouvelle page Niveaux et masques des Paramètres montre quand en ajouter un.</li>
        <li><b>Étirer le groupe:</b> Serrez les brins d'un groupe comme un vrai nœud. Chaque croisement garde son dessus et son dessous.</li>
        <li><b>Page Exemples agrandie:</b> 139 motifs avec image, trouvés par n'importe lequel de leurs noms. Beaucoup de nœuds viennent avec leurs étapes.</li>
        <li><b>Onglets:</b> Les onglets tiennent dans la barre, défilent quand ils sont nombreux et se réordonnent par glisser. Plusieurs onglets peuvent être enregistrés ensemble dans un seul fichier.</li>
        <li><b>Agent OpenStrand:</b> Décrivez un motif et l'agent le dessine pour vous, ou dessine un nœud étape par étape. Choisissez un modèle et ajoutez votre clé dans les Paramètres, sous Modèles.</li>
        <li><b>Sons de l'interface:</b> Boutons, menus, onglets et modes jouent maintenant de courts sons. Réglez-les ou coupez-les dans les Paramètres généraux.</li>
        <li><b>Mode Pivoter:</b> Des triangles marquent les extrémités que vous pouvez faire pivoter, et un cadran montre de combien vous avez tourné.</li>
        <li><b>Des projets fidèles:</b> Un projet enregistre maintenant ses réglages de dessin et s'ouvre tel que vous l'avez enregistré.</li>
        <li><b>Masques:</b> Les parties effacées d'un masque suivent maintenant leur croisement, et Éditer Masque fonctionne dans tous les modes.</li>
        <li><b>Dupliquer Groupe:</b> La copie garde maintenant ses niveaux, l'ordre d'empilement et toutes les propriétés des couches.</li>
        <li><b>Corrections:</b> Les extrémités des brins ne se replient plus avec une forte Influence du Point de Contrôle, et les ombres près des masques sont plus justes.</li>
    </ul>
    <hr>
    <!-- Italian -->
    <h2 dir="ltr">Benvenuto in OpenStrandStudio 2.1</h2>
    <p>Questa procedura installerà OpenStrandStudio sul tuo computer.</p>
    <p>Novità della versione 2.1:</p>
    <ul>
        <li><b>Piani:</b> Con Nuovo Piano metti i trefoli su piani diversi. Una maschera non taglia mai un trefolo di un piano più alto. La nuova pagina Piani e maschere nelle Impostazioni mostra quando ne serve uno.</li>
        <li><b>Tendi gruppo:</b> Stringi i trefoli di un gruppo come un vero nodo. Ogni incrocio mantiene il suo sopra e sotto.</li>
        <li><b>Pagina Esempi più grande:</b> 139 disegni con immagine, che trovi con qualsiasi loro nome. Molti nodi hanno i passaggi per farli.</li>
        <li><b>Schede:</b> Le schede ora stanno nella barra, scorrono quando sono tante e si riordinano trascinandole. Più schede si possono salvare insieme in un solo file.</li>
        <li><b>Agente OpenStrand:</b> Descrivi un disegno e l'agente lo disegna per te, o disegna un nodo passo per passo. Scegli un modello e aggiungi la tua chiave nelle Impostazioni, alla voce Modelli.</li>
        <li><b>Suoni dell'interfaccia:</b> Pulsanti, menu, schede e modalità ora riproducono brevi suoni. Regolali o disattivali in Impostazioni Generali.</li>
        <li><b>Modalità Ruota:</b> Dei triangoli segnano le estremità che puoi ruotare, e un quadrante mostra di quanto hai girato.</li>
        <li><b>Progetti fedeli:</b> Un progetto ora salva le sue impostazioni di disegno e si apre come l'hai salvato.</li>
        <li><b>Maschere:</b> Le parti cancellate di una maschera ora seguono il loro incrocio, e Modifica Maschera funziona in ogni modalità.</li>
        <li><b>Duplica Gruppo:</b> La copia ora mantiene i piani, l'ordine di sovrapposizione e tutte le proprietà dei livelli.</li>
        <li><b>Correzioni:</b> Le estremità dei trefoli non si ripiegano più con un'alta Influenza Punto di Controllo, e le ombre vicino alle maschere sono più precise.</li>
    </ul>
    <hr>
    <!-- Spanish -->
    <h2 dir="ltr">Bienvenido a OpenStrandStudio 2.1</h2>
    <p>Este asistente instalará OpenStrandStudio en su equipo.</p>
    <p>Novedades de la versión 2.1:</p>
    <ul>
        <li><b>Niveles:</b> Con Nuevo Nivel colocas los cordones en niveles. Una máscara nunca corta un cordón de un nivel más alto. La nueva página Niveles y máscaras de la Configuración muestra cuándo necesitas uno.</li>
        <li><b>Estirar grupo:</b> Aprieta los cordones de un grupo como un nudo real. Cada cruce conserva lo que va arriba y lo que va abajo.</li>
        <li><b>Página de Ejemplos más grande:</b> 139 diseños con imagen, que encuentras por cualquiera de sus nombres. Muchos nudos traen sus pasos para atarlos.</li>
        <li><b>Pestañas:</b> Las pestañas ahora caben en la barra, se desplazan cuando hay muchas y se reordenan arrastrándolas. Puedes guardar varias pestañas juntas en un solo archivo.</li>
        <li><b>Agente OpenStrand:</b> Describe un diseño y el agente lo dibuja por ti, o dibuja un nudo paso a paso. Elige un modelo y añade tu clave en la Configuración, en Modelos.</li>
        <li><b>Sonidos de la interfaz:</b> Botones, menús, pestañas y modos reproducen ahora sonidos cortos. Ajústalos o apágalos en Configuración General.</li>
        <li><b>Modo Rotar:</b> Unos triángulos marcan los extremos que puedes girar, y un dial muestra cuánto has girado.</li>
        <li><b>Proyectos fieles:</b> Un proyecto guarda ahora sus ajustes de dibujo y se abre tal como lo guardaste.</li>
        <li><b>Máscaras:</b> Las partes borradas de una máscara ahora se mueven con su cruce, y Editar Máscara funciona en todos los modos.</li>
        <li><b>Duplicar Grupo:</b> La copia conserva ahora sus niveles, el orden de apilado y todas las propiedades de las capas.</li>
        <li><b>Correcciones:</b> Los extremos de los cordones ya no se doblan con una Influencia del Punto de Control alta, y las sombras junto a las máscaras son más precisas.</li>
    </ul>
    <hr>
    <!-- Portuguese -->
    <h2 dir="ltr">Bem-vindo ao OpenStrandStudio 2.1</h2>
    <p>Este assistente instalará o OpenStrandStudio no seu computador.</p>
    <p>Novidades da versão 2.1:</p>
    <ul>
        <li><b>Níveis:</b> Com Novo Nível, as mechas ficam em níveis. Uma máscara nunca corta uma mecha de um nível mais alto. A nova página Níveis e máscaras nas Configurações mostra quando usar um.</li>
        <li><b>Esticar grupo:</b> Aperte as mechas de um grupo como um nó de verdade. Cada cruzamento mantém o que fica por cima e por baixo.</li>
        <li><b>Página de Exemplos maior:</b> 139 desenhos com imagem, encontrados por qualquer um dos seus nomes. Muitos nós vêm com os passos para atá-los.</li>
        <li><b>Abas:</b> As abas agora cabem na barra, rolam quando são muitas e podem ser arrastadas para mudar a ordem. Várias abas podem ser salvas juntas num só arquivo.</li>
        <li><b>Agente OpenStrand:</b> Descreva um desenho e o agente o desenha para você, ou desenha um nó passo a passo. Escolha um modelo e adicione a sua chave nas Configurações, em Modelos.</li>
        <li><b>Sons da interface:</b> Botões, menus, abas e modos tocam agora sons curtos. Ajuste-os ou desligue-os em Configurações Gerais.</li>
        <li><b>Modo Girar:</b> Triângulos marcam as pontas que pode girar, e um mostrador mostra quanto já girou.</li>
        <li><b>Projetos fiéis:</b> Um projeto agora salva as suas configurações de desenho e abre como foi salvo.</li>
        <li><b>Máscaras:</b> As partes apagadas de uma máscara agora acompanham o seu cruzamento, e Editar Máscara funciona em todos os modos.</li>
        <li><b>Duplicar Grupo:</b> A cópia agora mantém os níveis, a ordem de empilhamento e todas as propriedades das camadas.</li>
        <li><b>Correções:</b> As pontas das mechas já não se dobram com uma Influência do Ponto de Controle alta, e as sombras junto às máscaras estão mais precisas.</li>
    </ul>
    <hr>
    <!-- Hebrew -->
    <div dir="rtl">
    <h2>&#x05D1;&#x05E8;&#x05D5;&#x05DB;&#x05D9;&#x05DD; &#x05D4;&#x05D1;&#x05D0;&#x05D9;&#x05DD; &#x05DC;-OpenStrandStudio 2.1</h2>
    <p>&#x05D0;&#x05E9;&#x05E3; &#x05D6;&#x05D4; &#x05D9;&#x05EA;&#x05E7;&#x05D9;&#x05DF; &#x05D0;&#x05EA; OpenStrandStudio &#x05D1;&#x05DE;&#x05D7;&#x05E9;&#x05D1; &#x05E9;&#x05DC;&#x05DA;.</p>
    <p>&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9; &#x05D1;&#x05D2;&#x05E8;&#x05E1;&#x05D4; 2.1:</p>
    <ul>
        <li><b>&#x05E8;&#x05DE;&#x05D5;&#x05EA;:</b> &#x05E2;&#x05DD; &#x05F4;&#x05E8;&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9;&#x05D4;&#x05F4; &#x05DE;&#x05E0;&#x05D9;&#x05D7;&#x05D9;&#x05DD; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05D1;&#x05E8;&#x05DE;&#x05D5;&#x05EA;. &#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D0;&#x05E3; &#x05E4;&#x05E2;&#x05DD; &#x05DC;&#x05D0; &#x05D7;&#x05D5;&#x05EA;&#x05DB;&#x05EA; &#x05D7;&#x05D5;&#x05D8; &#x05E9;&#x05E0;&#x05DE;&#x05E6;&#x05D0; &#x05D1;&#x05E8;&#x05DE;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4; &#x05D9;&#x05D5;&#x05EA;&#x05E8;. &#x05D4;&#x05D3;&#x05E3; &#x05D4;&#x05D7;&#x05D3;&#x05E9; &#x05F4;&#x05E8;&#x05DE;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;&#x05F4; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DE;&#x05EA;&#x05D9; &#x05E6;&#x05E8;&#x05D9;&#x05DA; &#x05E8;&#x05DE;&#x05D4;.</li>
        <li><b>&#x05DE;&#x05EA;&#x05D9;&#x05D7;&#x05EA; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05DE;&#x05D5;&#x05EA;&#x05D7;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4; &#x05DB;&#x05DE;&#x05D5; &#x05E7;&#x05E9;&#x05E8; &#x05D0;&#x05DE;&#x05D9;&#x05EA;&#x05D9;. &#x05DB;&#x05DC; &#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05EA; &#x05E2;&#x05DC; &#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05E2;&#x05DC; &#x05D5;&#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05EA;&#x05D7;&#x05EA;.</li>
        <li><b>&#x05D3;&#x05E3; &#x05D3;&#x05D5;&#x05D2;&#x05DE;&#x05D0;&#x05D5;&#x05EA; &#x05D2;&#x05D3;&#x05D5;&#x05DC; &#x05D9;&#x05D5;&#x05EA;&#x05E8;:</b> 139 &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1;&#x05D9;&#x05DD; &#x05E2;&#x05DD; &#x05EA;&#x05DE;&#x05D5;&#x05E0;&#x05D4;, &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05DE;&#x05E6;&#x05D5;&#x05D0; &#x05D1;&#x05DB;&#x05DC; &#x05D0;&#x05D7;&#x05D3; &#x05DE;&#x05D4;&#x05E9;&#x05DE;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;. &#x05DC;&#x05E7;&#x05E9;&#x05E8;&#x05D9;&#x05DD; &#x05E8;&#x05D1;&#x05D9;&#x05DD; &#x05D9;&#x05E9; &#x05D2;&#x05DD; &#x05E9;&#x05DC;&#x05D1;&#x05D9; &#x05E7;&#x05E9;&#x05D9;&#x05E8;&#x05D4;.</li>
        <li><b>&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA;:</b> &#x05D4;&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05E0;&#x05DB;&#x05E0;&#x05E1;&#x05D5;&#x05EA; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D1;&#x05E1;&#x05E8;&#x05D2;&#x05DC;, &#x05E0;&#x05D2;&#x05DC;&#x05DC;&#x05D5;&#x05EA; &#x05DB;&#x05E9;&#x05D9;&#x05E9; &#x05D4;&#x05E8;&#x05D1;&#x05D4;, &#x05D5;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05D2;&#x05E8;&#x05D5;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05DF; &#x05DB;&#x05D3;&#x05D9; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05EA; &#x05D4;&#x05E1;&#x05D3;&#x05E8;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05DE;&#x05D5;&#x05E8; &#x05DB;&#x05DE;&#x05D4; &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D9;&#x05D7;&#x05D3; &#x05D1;&#x05E7;&#x05D5;&#x05D1;&#x05E5; &#x05D0;&#x05D7;&#x05D3;.</li>
        <li><b>&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05E9;&#x05DC; OpenStrand:</b> &#x05DE;&#x05EA;&#x05D0;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1; &#x05D5;&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05D5; &#x05D1;&#x05E9;&#x05D1;&#x05D9;&#x05DC;&#x05DB;&#x05DD;, &#x05D0;&#x05D5; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05E7;&#x05E9;&#x05E8; &#x05E9;&#x05DC;&#x05D1; &#x05D0;&#x05D7;&#x05E8; &#x05E9;&#x05DC;&#x05D1;. &#x05D1;&#x05D5;&#x05D7;&#x05E8;&#x05D9;&#x05DD; &#x05DE;&#x05D5;&#x05D3;&#x05DC; &#x05D5;&#x05DE;&#x05D5;&#x05E1;&#x05D9;&#x05E4;&#x05D9;&#x05DD; &#x05DE;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA;, &#x05EA;&#x05D7;&#x05EA; &#x05F4;&#x05DE;&#x05D5;&#x05D3;&#x05DC;&#x05D9;&#x05DD;&#x05F4;.</li>
        <li><b>&#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9; &#x05DE;&#x05DE;&#x05E9;&#x05E7;:</b> &#x05DB;&#x05E4;&#x05EA;&#x05D5;&#x05E8;&#x05D9;&#x05DD;, &#x05EA;&#x05E4;&#x05E8;&#x05D9;&#x05D8;&#x05D9;&#x05DD;, &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E6;&#x05D1;&#x05D9;&#x05DD; &#x05DE;&#x05E9;&#x05DE;&#x05D9;&#x05E2;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9;&#x05DD; &#x05E7;&#x05E6;&#x05E8;&#x05D9;&#x05DD;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05D5; &#x05DC;&#x05DB;&#x05D1;&#x05D5;&#x05EA; &#x05D0;&#x05D5;&#x05EA;&#x05DD; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05DB;&#x05DC;&#x05DC;&#x05D9;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05DE;&#x05E6;&#x05D1; &#x05E1;&#x05D9;&#x05D1;&#x05D5;&#x05D1;:</b> &#x05DE;&#x05E9;&#x05D5;&#x05DC;&#x05E9;&#x05D9;&#x05DD; &#x05DE;&#x05E1;&#x05DE;&#x05E0;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E1;&#x05D5;&#x05D1;&#x05D1;, &#x05D5;&#x05D7;&#x05D5;&#x05D2;&#x05D4; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DB;&#x05DE;&#x05D4; &#x05E1;&#x05D5;&#x05D1;&#x05D1;&#x05EA;&#x05DD;.</li>
        <li><b>&#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05DC; &#x05D4;&#x05DE;&#x05E8;&#x05D0;&#x05D4;:</b> &#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D0;&#x05EA; &#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05E6;&#x05D9;&#x05D5;&#x05E8; &#x05E9;&#x05DC;&#x05D5; &#x05D5;&#x05E0;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D3;&#x05D9;&#x05D5;&#x05E7; &#x05DB;&#x05E4;&#x05D9; &#x05E9;&#x05E9;&#x05DE;&#x05E8;&#x05EA;&#x05DD; &#x05D0;&#x05D5;&#x05EA;&#x05D5;.</li>
        <li><b>&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;:</b> &#x05D7;&#x05DC;&#x05E7;&#x05D9;&#x05DD; &#x05E9;&#x05E0;&#x05DE;&#x05D7;&#x05E7;&#x05D5; &#x05DE;&#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D6;&#x05D6;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DD; &#x05D4;&#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;, &#x05D5;&#x05F4;&#x05E2;&#x05E8;&#x05D5;&#x05DA; &#x05DE;&#x05E1;&#x05DB;&#x05D4;&#x05F4; &#x05E2;&#x05D5;&#x05D1;&#x05D3; &#x05D1;&#x05DB;&#x05DC; &#x05DE;&#x05E6;&#x05D1;.</li>
        <li><b>&#x05E9;&#x05DB;&#x05E4;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05D4;&#x05E2;&#x05D5;&#x05EA;&#x05E7; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DC; &#x05D4;&#x05E8;&#x05DE;&#x05D5;&#x05EA;, &#x05E2;&#x05DC; &#x05E1;&#x05D3;&#x05E8; &#x05D4;&#x05E2;&#x05E8;&#x05D9;&#x05DE;&#x05D4; &#x05D5;&#x05E2;&#x05DC; &#x05DB;&#x05DC; &#x05DE;&#x05D0;&#x05E4;&#x05D9;&#x05D9;&#x05E0;&#x05D9; &#x05D4;&#x05E9;&#x05DB;&#x05D1;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05EA;&#x05D9;&#x05E7;&#x05D5;&#x05E0;&#x05D9;&#x05DD;:</b> &#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05DC; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05DB;&#x05D1;&#x05E8; &#x05DC;&#x05D0; &#x05DE;&#x05EA;&#x05E7;&#x05E4;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D0;&#x05D7;&#x05D5;&#x05E8; &#x05DB;&#x05E9;&#x05D4;&#x05E9;&#x05E4;&#x05E2;&#x05EA; &#x05E0;&#x05E7;&#x05D5;&#x05D3;&#x05EA; &#x05D4;&#x05D1;&#x05E7;&#x05E8;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4;, &#x05D5;&#x05D4;&#x05E6;&#x05DC;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D9;&#x05D3; &#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA; &#x05DE;&#x05D3;&#x05D5;&#x05D9;&#x05E7;&#x05D9;&#x05DD; &#x05D9;&#x05D5;&#x05EA;&#x05E8;.</li>
    </ul>
    </div>
    <hr>
    <!-- Russian -->
    <h2 dir="ltr">Добро пожаловать в OpenStrandStudio 2.1</h2>
    <p>Эта программа установит OpenStrandStudio на ваш компьютер. Вы пройдёте все необходимые шаги установки.</p>
    <p>Что нового в версии 2.1:</p>
    <ul>
        <li><b>Уровни:</b> Кнопкой «Новый уровень» пряди раскладываются по уровням. Маска никогда не режет прядь на более высоком уровне. Новая страница «Уровни и маски» в настройках показывает, когда нужен уровень.</li>
        <li><b>Затянуть группу:</b> Затяните пряди группы, как настоящий узел. Каждое пересечение сохраняет, что сверху и что снизу.</li>
        <li><b>Больше примеров:</b> 139 узоров с картинками, которые находятся по любому их названию. У многих узлов есть шаги завязывания.</li>
        <li><b>Вкладки:</b> Вкладки теперь помещаются на панели, прокручиваются, когда их много, и переставляются перетаскиванием. Несколько вкладок можно сохранить вместе в одном файле.</li>
        <li><b>Агент OpenStrand:</b> Опишите узор, и агент нарисует его за вас или нарисует узел шаг за шагом. Выберите модель и добавьте ключ в настройках, в разделе «Модели».</li>
        <li><b>Звуки интерфейса:</b> Кнопки, меню, вкладки и режимы теперь издают короткие звуки. Настроить или выключить их можно в общих настройках.</li>
        <li><b>Режим «Вращать»:</b> Треугольники отмечают концы, которые можно повернуть, а шкала показывает, на сколько вы повернули.</li>
        <li><b>Проекты сохраняют вид:</b> Проект теперь сохраняет свои настройки рисования и открывается таким, каким вы его сохранили.</li>
        <li><b>Маски:</b> Стёртые части маски теперь двигаются вместе со своим пересечением, а «Изменить маску» работает в любом режиме.</li>
        <li><b>Дублировать группу:</b> Копия теперь сохраняет уровни, порядок наложения и все свойства слоёв.</li>
        <li><b>Исправления:</b> Концы прядей больше не загибаются назад при сильном влиянии контрольных точек, а тени рядом с масками стали точнее.</li>
    </ul>
    <hr>
    <!-- Swedish -->
    <h2 dir="ltr">Välkommen till OpenStrandStudio 2.1</h2>
    <p>Detta installerar OpenStrandStudio på din dator. Du guidas genom stegen som behövs för att installera programmet.</p>
    <p>Nyheter i version 2.1:</p>
    <ul>
        <li><b>Nivåer:</b> Med Ny nivå lägger du strängar på nivåer. En mask skär aldrig en sträng på en högre nivå. Den nya sidan Nivåer och masker i Inställningar visar när du behöver en.</li>
        <li><b>Sträck gruppen:</b> Dra åt en grupps strängar som en riktig knut. Varje korsning behåller vad som ligger över och under.</li>
        <li><b>Större exempelsida:</b> 139 mönster med bild, som du hittar under vilket av deras namn som helst. Många knutar har med stegen för att knyta dem.</li>
        <li><b>Flikar:</b> Flikarna får nu plats i fältet, rullar när de är många och kan dras till en ny ordning. Flera flikar kan sparas tillsammans i en fil.</li>
        <li><b>OpenStrand-agenten:</b> Beskriv ett mönster så ritar agenten det åt dig, eller ritar en knut steg för steg. Välj en modell och lägg till din nyckel i Inställningar, under Modeller.</li>
        <li><b>Gränssnittsljud:</b> Knappar, menyer, flikar och lägen spelar nu korta ljud. Ändra eller stäng av dem i Allmänna inställningar.</li>
        <li><b>Läget Rotera:</b> Trianglar markerar ändarna du kan rotera, och en skala visar hur långt du har vridit.</li>
        <li><b>Projekt behåller sitt utseende:</b> Ett projekt sparar nu sina ritinställningar och öppnas som du sparade det.</li>
        <li><b>Masker:</b> Raderade delar av en mask följer nu med sin korsning, och Redigera mask fungerar i alla lägen.</li>
        <li><b>Duplicera grupp:</b> Kopian behåller nu sina nivåer, staplingsordningen och alla lagrens egenskaper.</li>
        <li><b>Åtgärdade fel:</b> Strängändar viker sig inte längre tillbaka vid högt inflytande för kontrollpunkterna, och skuggor intill masker är mer exakta.</li>
    </ul>
    <hr>
    <!-- Japanese -->
    <h2 dir="ltr">OpenStrandStudio 2.1 へようこそ</h2>
    <p>このプログラムは OpenStrandStudio をお使いのコンピューターにインストールします。インストールに必要な手順を順に案内します。</p>
    <p>バージョン 2.1 の新機能:</p>
    <ul>
        <li><b>レベル:</b> 「新しいレベル」でストランドをレベルに分けられます。マスクが上のレベルのストランドを切ることはありません。設定の新しい「レベルとマスク」ページで、レベルが必要な場面を説明しています。</li>
        <li><b>グループを引き締める:</b> グループのストランドを本物の結び目のように引き締めます。どの交差も上下の順番を保ちます。</li>
        <li><b>サンプルページの拡充:</b> 画像付きの 139 のデザインを、どの呼び名でも検索できます。多くの結び目には結び方の手順も付いています。</li>
        <li><b>タブ:</b> タブがバーに収まり、多いときはスクロールでき、ドラッグで並べ替えられます。複数のタブを 1 つのファイルにまとめて保存できます。</li>
        <li><b>OpenStrand エージェント:</b> デザインを説明すると、エージェントが描いてくれます。結び目を手順ごとに描くこともできます。設定の「モデル」でモデルを選び、キーを追加してください。</li>
        <li><b>インターフェース音:</b> ボタン、メニュー、タブ、モードで短い音が鳴るようになりました。一般設定で変更やオフができます。</li>
        <li><b>回転モード:</b> 回転できる端に三角形が表示され、ダイヤルで回した角度がわかります。</li>
        <li><b>見た目を保つプロジェクト:</b> プロジェクトに描画設定が保存され、保存したときと同じ見た目で開きます。</li>
        <li><b>マスク:</b> マスクの消した部分が交差と一緒に動くようになり、「マスクを編集」がどのモードでも使えます。</li>
        <li><b>グループを複製:</b> コピーがレベル、重ね順、すべてのレイヤーのプロパティを保つようになりました。</li>
        <li><b>修正:</b> 制御点の影響を強くしてもストランドの端が折り返さなくなり、マスク付近の影がより正確になりました。</li>
    </ul>
    <hr>
    <!-- Chinese -->
    <h2 dir="ltr">欢迎使用 OpenStrandStudio 2.1</h2>
    <p>本程序将在您的计算机上安装 OpenStrandStudio。安装向导将引导您完成必要的步骤。</p>
    <p>版本 2.1 的新功能:</p>
    <ul>
        <li><b>层级:</b> 用“新建层级”把绳股放到不同层级上。遮罩永远不会切断更高层级上的绳股。设置中新增的“层级与遮罩”页面说明何时需要层级。</li>
        <li><b>拉紧组:</b> 像拉紧真正的绳结一样拉紧一个组的绳股。每个交叉点都保持原来的上下关系。</li>
        <li><b>更大的示例页面:</b> 139 个带图片的设计，可以用任何名称搜索。许多绳结还附有打结步骤。</li>
        <li><b>标签页:</b> 标签页现在会适应标签栏，过多时可以滚动，并可拖动调整顺序。多个标签页可以一起保存到一个文件中。</li>
        <li><b>OpenStrand 智能体:</b> 描述一个设计，智能体就会为你画出来，也可以一步一步画出一个绳结。在设置的“模型”中选择模型并添加你的密钥。</li>
        <li><b>界面音效:</b> 按钮、菜单、标签页和模式现在都会播放简短的音效。可以在常规设置中调整或关闭。</li>
        <li><b>旋转模式:</b> 三角形标出可以旋转的端点，表盘显示你转了多少。</li>
        <li><b>项目保持原样:</b> 项目现在会保存自己的绘图设置，打开时与保存时一模一样。</li>
        <li><b>遮罩:</b> 遮罩中擦除的部分现在会随交叉点一起移动，“编辑遮罩”在任何模式下都能使用。</li>
        <li><b>复制组:</b> 副本现在会保留层级、堆叠顺序和所有图层属性。</li>
        <li><b>修复:</b> 控制点影响力较高时绳股端点不再向回折叠，遮罩附近的阴影也更准确。</li>
    </ul>
</body>
</html>
EOF

# Create welcome.html  (welcome Swedish + localized sections). Template with #todo placeholders.
cat > "$RESOURCES_DIR/sv.lproj/welcome.html" << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
</head>
<body>
    <!-- Swedish -->
    <h2 dir="ltr">Välkommen till OpenStrandStudio 2.1</h2>
    <p>Detta installerar OpenStrandStudio på din dator. Du guidas genom stegen som behövs för att installera programmet.</p>
    <p>Nyheter i version 2.1:</p>
    <ul>
        <li><b>Nivåer:</b> Med Ny nivå lägger du strängar på nivåer. En mask skär aldrig en sträng på en högre nivå. Den nya sidan Nivåer och masker i Inställningar visar när du behöver en.</li>
        <li><b>Sträck gruppen:</b> Dra åt en grupps strängar som en riktig knut. Varje korsning behåller vad som ligger över och under.</li>
        <li><b>Större exempelsida:</b> 139 mönster med bild, som du hittar under vilket av deras namn som helst. Många knutar har med stegen för att knyta dem.</li>
        <li><b>Flikar:</b> Flikarna får nu plats i fältet, rullar när de är många och kan dras till en ny ordning. Flera flikar kan sparas tillsammans i en fil.</li>
        <li><b>OpenStrand-agenten:</b> Beskriv ett mönster så ritar agenten det åt dig, eller ritar en knut steg för steg. Välj en modell och lägg till din nyckel i Inställningar, under Modeller.</li>
        <li><b>Gränssnittsljud:</b> Knappar, menyer, flikar och lägen spelar nu korta ljud. Ändra eller stäng av dem i Allmänna inställningar.</li>
        <li><b>Läget Rotera:</b> Trianglar markerar ändarna du kan rotera, och en skala visar hur långt du har vridit.</li>
        <li><b>Projekt behåller sitt utseende:</b> Ett projekt sparar nu sina ritinställningar och öppnas som du sparade det.</li>
        <li><b>Masker:</b> Raderade delar av en mask följer nu med sin korsning, och Redigera mask fungerar i alla lägen.</li>
        <li><b>Duplicera grupp:</b> Kopian behåller nu sina nivåer, staplingsordningen och alla lagrens egenskaper.</li>
        <li><b>Åtgärdade fel:</b> Strängändar viker sig inte längre tillbaka vid högt inflytande för kontrollpunkterna, och skuggor intill masker är mer exakta.</li>
    </ul>
    <hr>
    <!-- English -->
    <h2 dir="ltr">Welcome to OpenStrandStudio 2.1</h2>
    <p>This will install OpenStrandStudio on your computer. You will be guided through the steps necessary to install this software.</p>
    <p>What's New in Version 2.1:</p>
    <ul>
        <li><b>Levels:</b> Put strands on levels with New Level. A mask never cuts a strand on a higher level. The new Levels &amp; Masks page in Settings shows when you need one.</li>
        <li><b>Stretch Group:</b> Pull a group's strands tight like a real knot. Every crossing keeps its over and under.</li>
        <li><b>Bigger Samples Page:</b> 139 designs with pictures, found by any of their names. Many knots come with their tying steps.</li>
        <li><b>Tabs:</b> Tabs now fit the bar, scroll when there are many and can be dragged into a new order. Several tabs can be saved together in one file.</li>
        <li><b>OpenStrand Agent:</b> Describe a design and the agent draws it for you, or draws a knot step by step. Choose a model and add your key in Settings, under Models.</li>
        <li><b>Interface Sounds:</b> Buttons, menus, tabs and modes now play short sounds. Change them or turn them off in General Settings.</li>
        <li><b>Rotate Mode:</b> Triangles mark the ends you can rotate, and a dial shows how far you have turned.</li>
        <li><b>Projects Keep Their Look:</b> A project now saves its drawing settings, so it opens the way you saved it.</li>
        <li><b>Masks:</b> Erased parts of a mask now move with their crossing, and Edit Mask works in every mode.</li>
        <li><b>Duplicate Group:</b> The copy now keeps its levels, stacking order and every layer property.</li>
        <li><b>Fixes:</b> Strand ends no longer fold back at a high Control Point Influence, and shadows next to masks are more accurate.</li>
    </ul>
    <hr>
    <!-- German -->
    <h2 dir="ltr">Willkommen bei OpenStrandStudio 2.1</h2>
    <p>Dies installiert OpenStrandStudio auf Ihrem Computer. Sie werden durch die notwendigen Schritte geführt.</p>
    <p>Neu in Version 2.1:</p>
    <ul>
        <li><b>Stufen:</b> Mit Neue Stufe legen Sie Stränge auf Stufen. Eine Maske schneidet nie einen Strang auf einer höheren Stufe. Die neue Seite Stufen &amp; Masken in den Einstellungen zeigt, wann Sie eine brauchen.</li>
        <li><b>Gruppe straffen:</b> Ziehen Sie die Stränge einer Gruppe fest wie einen echten Knoten. Jede Kreuzung behält ihr Oben und Unten.</li>
        <li><b>Größere Beispielseite:</b> 139 Entwürfe mit Bild, auffindbar unter jedem ihrer Namen. Viele Knoten kommen mit ihren Knüpfschritten.</li>
        <li><b>Tabs:</b> Tabs passen jetzt in die Leiste, scrollen, wenn es viele sind, und lassen sich durch Ziehen neu ordnen. Mehrere Tabs lassen sich zusammen in einer Datei speichern.</li>
        <li><b>OpenStrand-Agent:</b> Beschreiben Sie einen Entwurf, und der Agent zeichnet ihn für Sie oder zeichnet einen Knoten Schritt für Schritt. Wählen Sie ein Modell und tragen Sie Ihren Schlüssel in den Einstellungen unter Modelle ein.</li>
        <li><b>Oberflächenklänge:</b> Schaltflächen, Menüs, Tabs und Modi spielen jetzt kurze Klänge. In den Einstellungen können Sie sie ändern oder ausschalten.</li>
        <li><b>Modus Drehen:</b> Dreiecke markieren die Enden, die Sie drehen können, und eine Skala zeigt, wie weit Sie gedreht haben.</li>
        <li><b>Projekte behalten ihr Aussehen:</b> Ein Projekt speichert jetzt seine Zeicheneinstellungen und öffnet sich so, wie Sie es gespeichert haben.</li>
        <li><b>Masken:</b> Radierte Stellen einer Maske bewegen sich jetzt mit ihrer Kreuzung, und Maske bearbeiten funktioniert in jedem Modus.</li>
        <li><b>Gruppe duplizieren:</b> Die Kopie behält jetzt ihre Stufen, die Stapelreihenfolge und alle Ebeneneigenschaften.</li>
        <li><b>Fehlerbehebungen:</b> Strangenden klappen bei hohem Kontrollpunkt-Einfluss nicht mehr zurück, und Schatten neben Masken sind genauer.</li>
    </ul>
    <hr>
    <!-- French -->
    <h2 dir="ltr">Bienvenue dans OpenStrandStudio 2.1</h2>
    <p>Ceci va installer OpenStrandStudio sur votre ordinateur. Vous serez guidé à travers les étapes nécessaires.</p>
    <p>Nouveautés de la version 2.1 :</p>
    <ul>
        <li><b>Niveaux:</b> Placez les brins sur des niveaux avec Nouv. Niveau. Un masque ne coupe jamais un brin d'un niveau plus haut. La nouvelle page Niveaux et masques des Paramètres montre quand en ajouter un.</li>
        <li><b>Étirer le groupe:</b> Serrez les brins d'un groupe comme un vrai nœud. Chaque croisement garde son dessus et son dessous.</li>
        <li><b>Page Exemples agrandie:</b> 139 motifs avec image, trouvés par n'importe lequel de leurs noms. Beaucoup de nœuds viennent avec leurs étapes.</li>
        <li><b>Onglets:</b> Les onglets tiennent dans la barre, défilent quand ils sont nombreux et se réordonnent par glisser. Plusieurs onglets peuvent être enregistrés ensemble dans un seul fichier.</li>
        <li><b>Agent OpenStrand:</b> Décrivez un motif et l'agent le dessine pour vous, ou dessine un nœud étape par étape. Choisissez un modèle et ajoutez votre clé dans les Paramètres, sous Modèles.</li>
        <li><b>Sons de l'interface:</b> Boutons, menus, onglets et modes jouent maintenant de courts sons. Réglez-les ou coupez-les dans les Paramètres généraux.</li>
        <li><b>Mode Pivoter:</b> Des triangles marquent les extrémités que vous pouvez faire pivoter, et un cadran montre de combien vous avez tourné.</li>
        <li><b>Des projets fidèles:</b> Un projet enregistre maintenant ses réglages de dessin et s'ouvre tel que vous l'avez enregistré.</li>
        <li><b>Masques:</b> Les parties effacées d'un masque suivent maintenant leur croisement, et Éditer Masque fonctionne dans tous les modes.</li>
        <li><b>Dupliquer Groupe:</b> La copie garde maintenant ses niveaux, l'ordre d'empilement et toutes les propriétés des couches.</li>
        <li><b>Corrections:</b> Les extrémités des brins ne se replient plus avec une forte Influence du Point de Contrôle, et les ombres près des masques sont plus justes.</li>
    </ul>
    <hr>
    <!-- Italian -->
    <h2 dir="ltr">Benvenuto in OpenStrandStudio 2.1</h2>
    <p>Questa procedura installerà OpenStrandStudio sul tuo computer.</p>
    <p>Novità della versione 2.1:</p>
    <ul>
        <li><b>Piani:</b> Con Nuovo Piano metti i trefoli su piani diversi. Una maschera non taglia mai un trefolo di un piano più alto. La nuova pagina Piani e maschere nelle Impostazioni mostra quando ne serve uno.</li>
        <li><b>Tendi gruppo:</b> Stringi i trefoli di un gruppo come un vero nodo. Ogni incrocio mantiene il suo sopra e sotto.</li>
        <li><b>Pagina Esempi più grande:</b> 139 disegni con immagine, che trovi con qualsiasi loro nome. Molti nodi hanno i passaggi per farli.</li>
        <li><b>Schede:</b> Le schede ora stanno nella barra, scorrono quando sono tante e si riordinano trascinandole. Più schede si possono salvare insieme in un solo file.</li>
        <li><b>Agente OpenStrand:</b> Descrivi un disegno e l'agente lo disegna per te, o disegna un nodo passo per passo. Scegli un modello e aggiungi la tua chiave nelle Impostazioni, alla voce Modelli.</li>
        <li><b>Suoni dell'interfaccia:</b> Pulsanti, menu, schede e modalità ora riproducono brevi suoni. Regolali o disattivali in Impostazioni Generali.</li>
        <li><b>Modalità Ruota:</b> Dei triangoli segnano le estremità che puoi ruotare, e un quadrante mostra di quanto hai girato.</li>
        <li><b>Progetti fedeli:</b> Un progetto ora salva le sue impostazioni di disegno e si apre come l'hai salvato.</li>
        <li><b>Maschere:</b> Le parti cancellate di una maschera ora seguono il loro incrocio, e Modifica Maschera funziona in ogni modalità.</li>
        <li><b>Duplica Gruppo:</b> La copia ora mantiene i piani, l'ordine di sovrapposizione e tutte le proprietà dei livelli.</li>
        <li><b>Correzioni:</b> Le estremità dei trefoli non si ripiegano più con un'alta Influenza Punto di Controllo, e le ombre vicino alle maschere sono più precise.</li>
    </ul>
    <hr>
    <!-- Spanish -->
    <h2 dir="ltr">Bienvenido a OpenStrandStudio 2.1</h2>
    <p>Este asistente instalará OpenStrandStudio en su equipo.</p>
    <p>Novedades de la versión 2.1:</p>
    <ul>
        <li><b>Niveles:</b> Con Nuevo Nivel colocas los cordones en niveles. Una máscara nunca corta un cordón de un nivel más alto. La nueva página Niveles y máscaras de la Configuración muestra cuándo necesitas uno.</li>
        <li><b>Estirar grupo:</b> Aprieta los cordones de un grupo como un nudo real. Cada cruce conserva lo que va arriba y lo que va abajo.</li>
        <li><b>Página de Ejemplos más grande:</b> 139 diseños con imagen, que encuentras por cualquiera de sus nombres. Muchos nudos traen sus pasos para atarlos.</li>
        <li><b>Pestañas:</b> Las pestañas ahora caben en la barra, se desplazan cuando hay muchas y se reordenan arrastrándolas. Puedes guardar varias pestañas juntas en un solo archivo.</li>
        <li><b>Agente OpenStrand:</b> Describe un diseño y el agente lo dibuja por ti, o dibuja un nudo paso a paso. Elige un modelo y añade tu clave en la Configuración, en Modelos.</li>
        <li><b>Sonidos de la interfaz:</b> Botones, menús, pestañas y modos reproducen ahora sonidos cortos. Ajústalos o apágalos en Configuración General.</li>
        <li><b>Modo Rotar:</b> Unos triángulos marcan los extremos que puedes girar, y un dial muestra cuánto has girado.</li>
        <li><b>Proyectos fieles:</b> Un proyecto guarda ahora sus ajustes de dibujo y se abre tal como lo guardaste.</li>
        <li><b>Máscaras:</b> Las partes borradas de una máscara ahora se mueven con su cruce, y Editar Máscara funciona en todos los modos.</li>
        <li><b>Duplicar Grupo:</b> La copia conserva ahora sus niveles, el orden de apilado y todas las propiedades de las capas.</li>
        <li><b>Correcciones:</b> Los extremos de los cordones ya no se doblan con una Influencia del Punto de Control alta, y las sombras junto a las máscaras son más precisas.</li>
    </ul>
    <hr>
    <!-- Portuguese -->
    <h2 dir="ltr">Bem-vindo ao OpenStrandStudio 2.1</h2>
    <p>Este assistente instalará o OpenStrandStudio no seu computador.</p>
    <p>Novidades da versão 2.1:</p>
    <ul>
        <li><b>Níveis:</b> Com Novo Nível, as mechas ficam em níveis. Uma máscara nunca corta uma mecha de um nível mais alto. A nova página Níveis e máscaras nas Configurações mostra quando usar um.</li>
        <li><b>Esticar grupo:</b> Aperte as mechas de um grupo como um nó de verdade. Cada cruzamento mantém o que fica por cima e por baixo.</li>
        <li><b>Página de Exemplos maior:</b> 139 desenhos com imagem, encontrados por qualquer um dos seus nomes. Muitos nós vêm com os passos para atá-los.</li>
        <li><b>Abas:</b> As abas agora cabem na barra, rolam quando são muitas e podem ser arrastadas para mudar a ordem. Várias abas podem ser salvas juntas num só arquivo.</li>
        <li><b>Agente OpenStrand:</b> Descreva um desenho e o agente o desenha para você, ou desenha um nó passo a passo. Escolha um modelo e adicione a sua chave nas Configurações, em Modelos.</li>
        <li><b>Sons da interface:</b> Botões, menus, abas e modos tocam agora sons curtos. Ajuste-os ou desligue-os em Configurações Gerais.</li>
        <li><b>Modo Girar:</b> Triângulos marcam as pontas que pode girar, e um mostrador mostra quanto já girou.</li>
        <li><b>Projetos fiéis:</b> Um projeto agora salva as suas configurações de desenho e abre como foi salvo.</li>
        <li><b>Máscaras:</b> As partes apagadas de uma máscara agora acompanham o seu cruzamento, e Editar Máscara funciona em todos os modos.</li>
        <li><b>Duplicar Grupo:</b> A cópia agora mantém os níveis, a ordem de empilhamento e todas as propriedades das camadas.</li>
        <li><b>Correções:</b> As pontas das mechas já não se dobram com uma Influência do Ponto de Controle alta, e as sombras junto às máscaras estão mais precisas.</li>
    </ul>
    <hr>
    <!-- Hebrew -->
    <div dir="rtl">
    <h2>&#x05D1;&#x05E8;&#x05D5;&#x05DB;&#x05D9;&#x05DD; &#x05D4;&#x05D1;&#x05D0;&#x05D9;&#x05DD; &#x05DC;-OpenStrandStudio 2.1</h2>
    <p>&#x05D0;&#x05E9;&#x05E3; &#x05D6;&#x05D4; &#x05D9;&#x05EA;&#x05E7;&#x05D9;&#x05DF; &#x05D0;&#x05EA; OpenStrandStudio &#x05D1;&#x05DE;&#x05D7;&#x05E9;&#x05D1; &#x05E9;&#x05DC;&#x05DA;.</p>
    <p>&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9; &#x05D1;&#x05D2;&#x05E8;&#x05E1;&#x05D4; 2.1:</p>
    <ul>
        <li><b>&#x05E8;&#x05DE;&#x05D5;&#x05EA;:</b> &#x05E2;&#x05DD; &#x05F4;&#x05E8;&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9;&#x05D4;&#x05F4; &#x05DE;&#x05E0;&#x05D9;&#x05D7;&#x05D9;&#x05DD; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05D1;&#x05E8;&#x05DE;&#x05D5;&#x05EA;. &#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D0;&#x05E3; &#x05E4;&#x05E2;&#x05DD; &#x05DC;&#x05D0; &#x05D7;&#x05D5;&#x05EA;&#x05DB;&#x05EA; &#x05D7;&#x05D5;&#x05D8; &#x05E9;&#x05E0;&#x05DE;&#x05E6;&#x05D0; &#x05D1;&#x05E8;&#x05DE;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4; &#x05D9;&#x05D5;&#x05EA;&#x05E8;. &#x05D4;&#x05D3;&#x05E3; &#x05D4;&#x05D7;&#x05D3;&#x05E9; &#x05F4;&#x05E8;&#x05DE;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;&#x05F4; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DE;&#x05EA;&#x05D9; &#x05E6;&#x05E8;&#x05D9;&#x05DA; &#x05E8;&#x05DE;&#x05D4;.</li>
        <li><b>&#x05DE;&#x05EA;&#x05D9;&#x05D7;&#x05EA; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05DE;&#x05D5;&#x05EA;&#x05D7;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4; &#x05DB;&#x05DE;&#x05D5; &#x05E7;&#x05E9;&#x05E8; &#x05D0;&#x05DE;&#x05D9;&#x05EA;&#x05D9;. &#x05DB;&#x05DC; &#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05EA; &#x05E2;&#x05DC; &#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05E2;&#x05DC; &#x05D5;&#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05EA;&#x05D7;&#x05EA;.</li>
        <li><b>&#x05D3;&#x05E3; &#x05D3;&#x05D5;&#x05D2;&#x05DE;&#x05D0;&#x05D5;&#x05EA; &#x05D2;&#x05D3;&#x05D5;&#x05DC; &#x05D9;&#x05D5;&#x05EA;&#x05E8;:</b> 139 &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1;&#x05D9;&#x05DD; &#x05E2;&#x05DD; &#x05EA;&#x05DE;&#x05D5;&#x05E0;&#x05D4;, &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05DE;&#x05E6;&#x05D5;&#x05D0; &#x05D1;&#x05DB;&#x05DC; &#x05D0;&#x05D7;&#x05D3; &#x05DE;&#x05D4;&#x05E9;&#x05DE;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;. &#x05DC;&#x05E7;&#x05E9;&#x05E8;&#x05D9;&#x05DD; &#x05E8;&#x05D1;&#x05D9;&#x05DD; &#x05D9;&#x05E9; &#x05D2;&#x05DD; &#x05E9;&#x05DC;&#x05D1;&#x05D9; &#x05E7;&#x05E9;&#x05D9;&#x05E8;&#x05D4;.</li>
        <li><b>&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA;:</b> &#x05D4;&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05E0;&#x05DB;&#x05E0;&#x05E1;&#x05D5;&#x05EA; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D1;&#x05E1;&#x05E8;&#x05D2;&#x05DC;, &#x05E0;&#x05D2;&#x05DC;&#x05DC;&#x05D5;&#x05EA; &#x05DB;&#x05E9;&#x05D9;&#x05E9; &#x05D4;&#x05E8;&#x05D1;&#x05D4;, &#x05D5;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05D2;&#x05E8;&#x05D5;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05DF; &#x05DB;&#x05D3;&#x05D9; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05EA; &#x05D4;&#x05E1;&#x05D3;&#x05E8;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05DE;&#x05D5;&#x05E8; &#x05DB;&#x05DE;&#x05D4; &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D9;&#x05D7;&#x05D3; &#x05D1;&#x05E7;&#x05D5;&#x05D1;&#x05E5; &#x05D0;&#x05D7;&#x05D3;.</li>
        <li><b>&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05E9;&#x05DC; OpenStrand:</b> &#x05DE;&#x05EA;&#x05D0;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1; &#x05D5;&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05D5; &#x05D1;&#x05E9;&#x05D1;&#x05D9;&#x05DC;&#x05DB;&#x05DD;, &#x05D0;&#x05D5; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05E7;&#x05E9;&#x05E8; &#x05E9;&#x05DC;&#x05D1; &#x05D0;&#x05D7;&#x05E8; &#x05E9;&#x05DC;&#x05D1;. &#x05D1;&#x05D5;&#x05D7;&#x05E8;&#x05D9;&#x05DD; &#x05DE;&#x05D5;&#x05D3;&#x05DC; &#x05D5;&#x05DE;&#x05D5;&#x05E1;&#x05D9;&#x05E4;&#x05D9;&#x05DD; &#x05DE;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA;, &#x05EA;&#x05D7;&#x05EA; &#x05F4;&#x05DE;&#x05D5;&#x05D3;&#x05DC;&#x05D9;&#x05DD;&#x05F4;.</li>
        <li><b>&#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9; &#x05DE;&#x05DE;&#x05E9;&#x05E7;:</b> &#x05DB;&#x05E4;&#x05EA;&#x05D5;&#x05E8;&#x05D9;&#x05DD;, &#x05EA;&#x05E4;&#x05E8;&#x05D9;&#x05D8;&#x05D9;&#x05DD;, &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E6;&#x05D1;&#x05D9;&#x05DD; &#x05DE;&#x05E9;&#x05DE;&#x05D9;&#x05E2;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9;&#x05DD; &#x05E7;&#x05E6;&#x05E8;&#x05D9;&#x05DD;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05D5; &#x05DC;&#x05DB;&#x05D1;&#x05D5;&#x05EA; &#x05D0;&#x05D5;&#x05EA;&#x05DD; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05DB;&#x05DC;&#x05DC;&#x05D9;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05DE;&#x05E6;&#x05D1; &#x05E1;&#x05D9;&#x05D1;&#x05D5;&#x05D1;:</b> &#x05DE;&#x05E9;&#x05D5;&#x05DC;&#x05E9;&#x05D9;&#x05DD; &#x05DE;&#x05E1;&#x05DE;&#x05E0;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E1;&#x05D5;&#x05D1;&#x05D1;, &#x05D5;&#x05D7;&#x05D5;&#x05D2;&#x05D4; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DB;&#x05DE;&#x05D4; &#x05E1;&#x05D5;&#x05D1;&#x05D1;&#x05EA;&#x05DD;.</li>
        <li><b>&#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05DC; &#x05D4;&#x05DE;&#x05E8;&#x05D0;&#x05D4;:</b> &#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D0;&#x05EA; &#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05E6;&#x05D9;&#x05D5;&#x05E8; &#x05E9;&#x05DC;&#x05D5; &#x05D5;&#x05E0;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D3;&#x05D9;&#x05D5;&#x05E7; &#x05DB;&#x05E4;&#x05D9; &#x05E9;&#x05E9;&#x05DE;&#x05E8;&#x05EA;&#x05DD; &#x05D0;&#x05D5;&#x05EA;&#x05D5;.</li>
        <li><b>&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;:</b> &#x05D7;&#x05DC;&#x05E7;&#x05D9;&#x05DD; &#x05E9;&#x05E0;&#x05DE;&#x05D7;&#x05E7;&#x05D5; &#x05DE;&#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D6;&#x05D6;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DD; &#x05D4;&#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;, &#x05D5;&#x05F4;&#x05E2;&#x05E8;&#x05D5;&#x05DA; &#x05DE;&#x05E1;&#x05DB;&#x05D4;&#x05F4; &#x05E2;&#x05D5;&#x05D1;&#x05D3; &#x05D1;&#x05DB;&#x05DC; &#x05DE;&#x05E6;&#x05D1;.</li>
        <li><b>&#x05E9;&#x05DB;&#x05E4;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05D4;&#x05E2;&#x05D5;&#x05EA;&#x05E7; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DC; &#x05D4;&#x05E8;&#x05DE;&#x05D5;&#x05EA;, &#x05E2;&#x05DC; &#x05E1;&#x05D3;&#x05E8; &#x05D4;&#x05E2;&#x05E8;&#x05D9;&#x05DE;&#x05D4; &#x05D5;&#x05E2;&#x05DC; &#x05DB;&#x05DC; &#x05DE;&#x05D0;&#x05E4;&#x05D9;&#x05D9;&#x05E0;&#x05D9; &#x05D4;&#x05E9;&#x05DB;&#x05D1;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05EA;&#x05D9;&#x05E7;&#x05D5;&#x05E0;&#x05D9;&#x05DD;:</b> &#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05DC; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05DB;&#x05D1;&#x05E8; &#x05DC;&#x05D0; &#x05DE;&#x05EA;&#x05E7;&#x05E4;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D0;&#x05D7;&#x05D5;&#x05E8; &#x05DB;&#x05E9;&#x05D4;&#x05E9;&#x05E4;&#x05E2;&#x05EA; &#x05E0;&#x05E7;&#x05D5;&#x05D3;&#x05EA; &#x05D4;&#x05D1;&#x05E7;&#x05E8;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4;, &#x05D5;&#x05D4;&#x05E6;&#x05DC;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D9;&#x05D3; &#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA; &#x05DE;&#x05D3;&#x05D5;&#x05D9;&#x05E7;&#x05D9;&#x05DD; &#x05D9;&#x05D5;&#x05EA;&#x05E8;.</li>
    </ul>
    </div>
    <hr>
    <!-- Russian -->
    <h2 dir="ltr">Добро пожаловать в OpenStrandStudio 2.1</h2>
    <p>Эта программа установит OpenStrandStudio на ваш компьютер. Вы пройдёте все необходимые шаги установки.</p>
    <p>Что нового в версии 2.1:</p>
    <ul>
        <li><b>Уровни:</b> Кнопкой «Новый уровень» пряди раскладываются по уровням. Маска никогда не режет прядь на более высоком уровне. Новая страница «Уровни и маски» в настройках показывает, когда нужен уровень.</li>
        <li><b>Затянуть группу:</b> Затяните пряди группы, как настоящий узел. Каждое пересечение сохраняет, что сверху и что снизу.</li>
        <li><b>Больше примеров:</b> 139 узоров с картинками, которые находятся по любому их названию. У многих узлов есть шаги завязывания.</li>
        <li><b>Вкладки:</b> Вкладки теперь помещаются на панели, прокручиваются, когда их много, и переставляются перетаскиванием. Несколько вкладок можно сохранить вместе в одном файле.</li>
        <li><b>Агент OpenStrand:</b> Опишите узор, и агент нарисует его за вас или нарисует узел шаг за шагом. Выберите модель и добавьте ключ в настройках, в разделе «Модели».</li>
        <li><b>Звуки интерфейса:</b> Кнопки, меню, вкладки и режимы теперь издают короткие звуки. Настроить или выключить их можно в общих настройках.</li>
        <li><b>Режим «Вращать»:</b> Треугольники отмечают концы, которые можно повернуть, а шкала показывает, на сколько вы повернули.</li>
        <li><b>Проекты сохраняют вид:</b> Проект теперь сохраняет свои настройки рисования и открывается таким, каким вы его сохранили.</li>
        <li><b>Маски:</b> Стёртые части маски теперь двигаются вместе со своим пересечением, а «Изменить маску» работает в любом режиме.</li>
        <li><b>Дублировать группу:</b> Копия теперь сохраняет уровни, порядок наложения и все свойства слоёв.</li>
        <li><b>Исправления:</b> Концы прядей больше не загибаются назад при сильном влиянии контрольных точек, а тени рядом с масками стали точнее.</li>
    </ul>
    <hr>
    <!-- Finnish -->
    <h2 dir="ltr">Tervetuloa OpenStrandStudio 2.1 -ohjelmaan</h2>
    <p>Tämä asentaa OpenStrandStudion tietokoneellesi. Sinut opastetaan asennuksen vaiheiden läpi.</p>
    <p>Mitä uutta versiossa 2.1:</p>
    <ul>
        <li><b>Kerrokset:</b> Uusi kerros -painikkeella säikeet sijoitetaan kerroksiin. Maski ei koskaan leikkaa ylemmän kerroksen säiettä. Asetusten uusi Kerrokset ja maskit -sivu näyttää, milloin kerros tarvitaan.</li>
        <li><b>Kiristä ryhmä:</b> Kiristä ryhmän säikeet kuin oikea solmu. Jokainen risteys säilyttää sen, mikä on päällä ja mikä alla.</li>
        <li><b>Laajempi esimerkkisivu:</b> 139 kuviota kuvineen, ja ne löytyvät millä tahansa nimellään. Monessa solmussa on mukana sitomisen vaiheet.</li>
        <li><b>Välilehdet:</b> Välilehdet mahtuvat nyt palkkiin, vierivät kun niitä on paljon, ja niiden järjestystä voi muuttaa vetämällä. Useita välilehtiä voi tallentaa yhdessä samaan tiedostoon.</li>
        <li><b>OpenStrand-agentti:</b> Kuvaile kuvio, niin agentti piirtää sen puolestasi tai piirtää solmun vaihe vaiheelta. Valitse malli ja lisää avaimesi asetuksissa, kohdassa Mallit.</li>
        <li><b>Käyttöliittymän äänet:</b> Painikkeet, valikot, välilehdet ja tilat soittavat nyt lyhyitä ääniä. Säädä tai mykistä ne Yleisissä asetuksissa.</li>
        <li><b>Kierrä-tila:</b> Kolmiot merkitsevät päät, joita voit kiertää, ja asteikko näyttää, kuinka paljon olet kiertänyt.</li>
        <li><b>Projektit säilyttävät ulkoasunsa:</b> Projekti tallentaa nyt piirtoasetuksensa ja aukeaa sellaisena kuin sen tallensit.</li>
        <li><b>Maskit:</b> Maskista pyyhityt kohdat liikkuvat nyt risteyksensä mukana, ja Muokkaa maskia toimii kaikissa tiloissa.</li>
        <li><b>Monista ryhmä:</b> Kopio säilyttää nyt kerroksensa, pinoamisjärjestyksen ja kaikki tasojen ominaisuudet.</li>
        <li><b>Korjaukset:</b> Säikeiden päät eivät enää taitu takaisin, kun ohjauspisteen vaikutus on suuri, ja varjot maskien vieressä ovat tarkempia.</li>
    </ul>
    <hr>
    <!-- Japanese -->
    <h2 dir="ltr">OpenStrandStudio 2.1 へようこそ</h2>
    <p>このプログラムは OpenStrandStudio をお使いのコンピューターにインストールします。インストールに必要な手順を順に案内します。</p>
    <p>バージョン 2.1 の新機能:</p>
    <ul>
        <li><b>レベル:</b> 「新しいレベル」でストランドをレベルに分けられます。マスクが上のレベルのストランドを切ることはありません。設定の新しい「レベルとマスク」ページで、レベルが必要な場面を説明しています。</li>
        <li><b>グループを引き締める:</b> グループのストランドを本物の結び目のように引き締めます。どの交差も上下の順番を保ちます。</li>
        <li><b>サンプルページの拡充:</b> 画像付きの 139 のデザインを、どの呼び名でも検索できます。多くの結び目には結び方の手順も付いています。</li>
        <li><b>タブ:</b> タブがバーに収まり、多いときはスクロールでき、ドラッグで並べ替えられます。複数のタブを 1 つのファイルにまとめて保存できます。</li>
        <li><b>OpenStrand エージェント:</b> デザインを説明すると、エージェントが描いてくれます。結び目を手順ごとに描くこともできます。設定の「モデル」でモデルを選び、キーを追加してください。</li>
        <li><b>インターフェース音:</b> ボタン、メニュー、タブ、モードで短い音が鳴るようになりました。一般設定で変更やオフができます。</li>
        <li><b>回転モード:</b> 回転できる端に三角形が表示され、ダイヤルで回した角度がわかります。</li>
        <li><b>見た目を保つプロジェクト:</b> プロジェクトに描画設定が保存され、保存したときと同じ見た目で開きます。</li>
        <li><b>マスク:</b> マスクの消した部分が交差と一緒に動くようになり、「マスクを編集」がどのモードでも使えます。</li>
        <li><b>グループを複製:</b> コピーがレベル、重ね順、すべてのレイヤーのプロパティを保つようになりました。</li>
        <li><b>修正:</b> 制御点の影響を強くしてもストランドの端が折り返さなくなり、マスク付近の影がより正確になりました。</li>
    </ul>
    <hr>
    <!-- Chinese -->
    <h2 dir="ltr">欢迎使用 OpenStrandStudio 2.1</h2>
    <p>本程序将在您的计算机上安装 OpenStrandStudio。安装向导将引导您完成必要的步骤。</p>
    <p>版本 2.1 的新功能:</p>
    <ul>
        <li><b>层级:</b> 用“新建层级”把绳股放到不同层级上。遮罩永远不会切断更高层级上的绳股。设置中新增的“层级与遮罩”页面说明何时需要层级。</li>
        <li><b>拉紧组:</b> 像拉紧真正的绳结一样拉紧一个组的绳股。每个交叉点都保持原来的上下关系。</li>
        <li><b>更大的示例页面:</b> 139 个带图片的设计，可以用任何名称搜索。许多绳结还附有打结步骤。</li>
        <li><b>标签页:</b> 标签页现在会适应标签栏，过多时可以滚动，并可拖动调整顺序。多个标签页可以一起保存到一个文件中。</li>
        <li><b>OpenStrand 智能体:</b> 描述一个设计，智能体就会为你画出来，也可以一步一步画出一个绳结。在设置的“模型”中选择模型并添加你的密钥。</li>
        <li><b>界面音效:</b> 按钮、菜单、标签页和模式现在都会播放简短的音效。可以在常规设置中调整或关闭。</li>
        <li><b>旋转模式:</b> 三角形标出可以旋转的端点，表盘显示你转了多少。</li>
        <li><b>项目保持原样:</b> 项目现在会保存自己的绘图设置，打开时与保存时一模一样。</li>
        <li><b>遮罩:</b> 遮罩中擦除的部分现在会随交叉点一起移动，“编辑遮罩”在任何模式下都能使用。</li>
        <li><b>复制组:</b> 副本现在会保留层级、堆叠顺序和所有图层属性。</li>
        <li><b>修复:</b> 控制点影响力较高时绳股端点不再向回折叠，遮罩附近的阴影也更准确。</li>
    </ul>
</body>
</html>
EOF

# Create welcome.html  (welcome Japanese + localized sections). Template with #todo placeholders.
cat > "$RESOURCES_DIR/ja.lproj/welcome.html" << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
</head>
<body>
    <!-- Japanese -->
    <h2 dir="ltr">OpenStrandStudio 2.1 へようこそ</h2>
    <p>このプログラムは OpenStrandStudio をお使いのコンピューターにインストールします。インストールに必要な手順を順に案内します。</p>
    <p>バージョン 2.1 の新機能:</p>
    <ul>
        <li><b>レベル:</b> 「新しいレベル」でストランドをレベルに分けられます。マスクが上のレベルのストランドを切ることはありません。設定の新しい「レベルとマスク」ページで、レベルが必要な場面を説明しています。</li>
        <li><b>グループを引き締める:</b> グループのストランドを本物の結び目のように引き締めます。どの交差も上下の順番を保ちます。</li>
        <li><b>サンプルページの拡充:</b> 画像付きの 139 のデザインを、どの呼び名でも検索できます。多くの結び目には結び方の手順も付いています。</li>
        <li><b>タブ:</b> タブがバーに収まり、多いときはスクロールでき、ドラッグで並べ替えられます。複数のタブを 1 つのファイルにまとめて保存できます。</li>
        <li><b>OpenStrand エージェント:</b> デザインを説明すると、エージェントが描いてくれます。結び目を手順ごとに描くこともできます。設定の「モデル」でモデルを選び、キーを追加してください。</li>
        <li><b>インターフェース音:</b> ボタン、メニュー、タブ、モードで短い音が鳴るようになりました。一般設定で変更やオフができます。</li>
        <li><b>回転モード:</b> 回転できる端に三角形が表示され、ダイヤルで回した角度がわかります。</li>
        <li><b>見た目を保つプロジェクト:</b> プロジェクトに描画設定が保存され、保存したときと同じ見た目で開きます。</li>
        <li><b>マスク:</b> マスクの消した部分が交差と一緒に動くようになり、「マスクを編集」がどのモードでも使えます。</li>
        <li><b>グループを複製:</b> コピーがレベル、重ね順、すべてのレイヤーのプロパティを保つようになりました。</li>
        <li><b>修正:</b> 制御点の影響を強くしてもストランドの端が折り返さなくなり、マスク付近の影がより正確になりました。</li>
    </ul>
    <hr>
    <!-- English -->
    <h2 dir="ltr">Welcome to OpenStrandStudio 2.1</h2>
    <p>This will install OpenStrandStudio on your computer. You will be guided through the steps necessary to install this software.</p>
    <p>What's New in Version 2.1:</p>
    <ul>
        <li><b>Levels:</b> Put strands on levels with New Level. A mask never cuts a strand on a higher level. The new Levels &amp; Masks page in Settings shows when you need one.</li>
        <li><b>Stretch Group:</b> Pull a group's strands tight like a real knot. Every crossing keeps its over and under.</li>
        <li><b>Bigger Samples Page:</b> 139 designs with pictures, found by any of their names. Many knots come with their tying steps.</li>
        <li><b>Tabs:</b> Tabs now fit the bar, scroll when there are many and can be dragged into a new order. Several tabs can be saved together in one file.</li>
        <li><b>OpenStrand Agent:</b> Describe a design and the agent draws it for you, or draws a knot step by step. Choose a model and add your key in Settings, under Models.</li>
        <li><b>Interface Sounds:</b> Buttons, menus, tabs and modes now play short sounds. Change them or turn them off in General Settings.</li>
        <li><b>Rotate Mode:</b> Triangles mark the ends you can rotate, and a dial shows how far you have turned.</li>
        <li><b>Projects Keep Their Look:</b> A project now saves its drawing settings, so it opens the way you saved it.</li>
        <li><b>Masks:</b> Erased parts of a mask now move with their crossing, and Edit Mask works in every mode.</li>
        <li><b>Duplicate Group:</b> The copy now keeps its levels, stacking order and every layer property.</li>
        <li><b>Fixes:</b> Strand ends no longer fold back at a high Control Point Influence, and shadows next to masks are more accurate.</li>
    </ul>
    <hr>
    <!-- German -->
    <h2 dir="ltr">Willkommen bei OpenStrandStudio 2.1</h2>
    <p>Dies installiert OpenStrandStudio auf Ihrem Computer. Sie werden durch die notwendigen Schritte geführt.</p>
    <p>Neu in Version 2.1:</p>
    <ul>
        <li><b>Stufen:</b> Mit Neue Stufe legen Sie Stränge auf Stufen. Eine Maske schneidet nie einen Strang auf einer höheren Stufe. Die neue Seite Stufen &amp; Masken in den Einstellungen zeigt, wann Sie eine brauchen.</li>
        <li><b>Gruppe straffen:</b> Ziehen Sie die Stränge einer Gruppe fest wie einen echten Knoten. Jede Kreuzung behält ihr Oben und Unten.</li>
        <li><b>Größere Beispielseite:</b> 139 Entwürfe mit Bild, auffindbar unter jedem ihrer Namen. Viele Knoten kommen mit ihren Knüpfschritten.</li>
        <li><b>Tabs:</b> Tabs passen jetzt in die Leiste, scrollen, wenn es viele sind, und lassen sich durch Ziehen neu ordnen. Mehrere Tabs lassen sich zusammen in einer Datei speichern.</li>
        <li><b>OpenStrand-Agent:</b> Beschreiben Sie einen Entwurf, und der Agent zeichnet ihn für Sie oder zeichnet einen Knoten Schritt für Schritt. Wählen Sie ein Modell und tragen Sie Ihren Schlüssel in den Einstellungen unter Modelle ein.</li>
        <li><b>Oberflächenklänge:</b> Schaltflächen, Menüs, Tabs und Modi spielen jetzt kurze Klänge. In den Einstellungen können Sie sie ändern oder ausschalten.</li>
        <li><b>Modus Drehen:</b> Dreiecke markieren die Enden, die Sie drehen können, und eine Skala zeigt, wie weit Sie gedreht haben.</li>
        <li><b>Projekte behalten ihr Aussehen:</b> Ein Projekt speichert jetzt seine Zeicheneinstellungen und öffnet sich so, wie Sie es gespeichert haben.</li>
        <li><b>Masken:</b> Radierte Stellen einer Maske bewegen sich jetzt mit ihrer Kreuzung, und Maske bearbeiten funktioniert in jedem Modus.</li>
        <li><b>Gruppe duplizieren:</b> Die Kopie behält jetzt ihre Stufen, die Stapelreihenfolge und alle Ebeneneigenschaften.</li>
        <li><b>Fehlerbehebungen:</b> Strangenden klappen bei hohem Kontrollpunkt-Einfluss nicht mehr zurück, und Schatten neben Masken sind genauer.</li>
    </ul>
    <hr>
    <!-- French -->
    <h2 dir="ltr">Bienvenue dans OpenStrandStudio 2.1</h2>
    <p>Ceci va installer OpenStrandStudio sur votre ordinateur. Vous serez guidé à travers les étapes nécessaires.</p>
    <p>Nouveautés de la version 2.1 :</p>
    <ul>
        <li><b>Niveaux:</b> Placez les brins sur des niveaux avec Nouv. Niveau. Un masque ne coupe jamais un brin d'un niveau plus haut. La nouvelle page Niveaux et masques des Paramètres montre quand en ajouter un.</li>
        <li><b>Étirer le groupe:</b> Serrez les brins d'un groupe comme un vrai nœud. Chaque croisement garde son dessus et son dessous.</li>
        <li><b>Page Exemples agrandie:</b> 139 motifs avec image, trouvés par n'importe lequel de leurs noms. Beaucoup de nœuds viennent avec leurs étapes.</li>
        <li><b>Onglets:</b> Les onglets tiennent dans la barre, défilent quand ils sont nombreux et se réordonnent par glisser. Plusieurs onglets peuvent être enregistrés ensemble dans un seul fichier.</li>
        <li><b>Agent OpenStrand:</b> Décrivez un motif et l'agent le dessine pour vous, ou dessine un nœud étape par étape. Choisissez un modèle et ajoutez votre clé dans les Paramètres, sous Modèles.</li>
        <li><b>Sons de l'interface:</b> Boutons, menus, onglets et modes jouent maintenant de courts sons. Réglez-les ou coupez-les dans les Paramètres généraux.</li>
        <li><b>Mode Pivoter:</b> Des triangles marquent les extrémités que vous pouvez faire pivoter, et un cadran montre de combien vous avez tourné.</li>
        <li><b>Des projets fidèles:</b> Un projet enregistre maintenant ses réglages de dessin et s'ouvre tel que vous l'avez enregistré.</li>
        <li><b>Masques:</b> Les parties effacées d'un masque suivent maintenant leur croisement, et Éditer Masque fonctionne dans tous les modes.</li>
        <li><b>Dupliquer Groupe:</b> La copie garde maintenant ses niveaux, l'ordre d'empilement et toutes les propriétés des couches.</li>
        <li><b>Corrections:</b> Les extrémités des brins ne se replient plus avec une forte Influence du Point de Contrôle, et les ombres près des masques sont plus justes.</li>
    </ul>
    <hr>
    <!-- Italian -->
    <h2 dir="ltr">Benvenuto in OpenStrandStudio 2.1</h2>
    <p>Questa procedura installerà OpenStrandStudio sul tuo computer.</p>
    <p>Novità della versione 2.1:</p>
    <ul>
        <li><b>Piani:</b> Con Nuovo Piano metti i trefoli su piani diversi. Una maschera non taglia mai un trefolo di un piano più alto. La nuova pagina Piani e maschere nelle Impostazioni mostra quando ne serve uno.</li>
        <li><b>Tendi gruppo:</b> Stringi i trefoli di un gruppo come un vero nodo. Ogni incrocio mantiene il suo sopra e sotto.</li>
        <li><b>Pagina Esempi più grande:</b> 139 disegni con immagine, che trovi con qualsiasi loro nome. Molti nodi hanno i passaggi per farli.</li>
        <li><b>Schede:</b> Le schede ora stanno nella barra, scorrono quando sono tante e si riordinano trascinandole. Più schede si possono salvare insieme in un solo file.</li>
        <li><b>Agente OpenStrand:</b> Descrivi un disegno e l'agente lo disegna per te, o disegna un nodo passo per passo. Scegli un modello e aggiungi la tua chiave nelle Impostazioni, alla voce Modelli.</li>
        <li><b>Suoni dell'interfaccia:</b> Pulsanti, menu, schede e modalità ora riproducono brevi suoni. Regolali o disattivali in Impostazioni Generali.</li>
        <li><b>Modalità Ruota:</b> Dei triangoli segnano le estremità che puoi ruotare, e un quadrante mostra di quanto hai girato.</li>
        <li><b>Progetti fedeli:</b> Un progetto ora salva le sue impostazioni di disegno e si apre come l'hai salvato.</li>
        <li><b>Maschere:</b> Le parti cancellate di una maschera ora seguono il loro incrocio, e Modifica Maschera funziona in ogni modalità.</li>
        <li><b>Duplica Gruppo:</b> La copia ora mantiene i piani, l'ordine di sovrapposizione e tutte le proprietà dei livelli.</li>
        <li><b>Correzioni:</b> Le estremità dei trefoli non si ripiegano più con un'alta Influenza Punto di Controllo, e le ombre vicino alle maschere sono più precise.</li>
    </ul>
    <hr>
    <!-- Spanish -->
    <h2 dir="ltr">Bienvenido a OpenStrandStudio 2.1</h2>
    <p>Este asistente instalará OpenStrandStudio en su equipo.</p>
    <p>Novedades de la versión 2.1:</p>
    <ul>
        <li><b>Niveles:</b> Con Nuevo Nivel colocas los cordones en niveles. Una máscara nunca corta un cordón de un nivel más alto. La nueva página Niveles y máscaras de la Configuración muestra cuándo necesitas uno.</li>
        <li><b>Estirar grupo:</b> Aprieta los cordones de un grupo como un nudo real. Cada cruce conserva lo que va arriba y lo que va abajo.</li>
        <li><b>Página de Ejemplos más grande:</b> 139 diseños con imagen, que encuentras por cualquiera de sus nombres. Muchos nudos traen sus pasos para atarlos.</li>
        <li><b>Pestañas:</b> Las pestañas ahora caben en la barra, se desplazan cuando hay muchas y se reordenan arrastrándolas. Puedes guardar varias pestañas juntas en un solo archivo.</li>
        <li><b>Agente OpenStrand:</b> Describe un diseño y el agente lo dibuja por ti, o dibuja un nudo paso a paso. Elige un modelo y añade tu clave en la Configuración, en Modelos.</li>
        <li><b>Sonidos de la interfaz:</b> Botones, menús, pestañas y modos reproducen ahora sonidos cortos. Ajústalos o apágalos en Configuración General.</li>
        <li><b>Modo Rotar:</b> Unos triángulos marcan los extremos que puedes girar, y un dial muestra cuánto has girado.</li>
        <li><b>Proyectos fieles:</b> Un proyecto guarda ahora sus ajustes de dibujo y se abre tal como lo guardaste.</li>
        <li><b>Máscaras:</b> Las partes borradas de una máscara ahora se mueven con su cruce, y Editar Máscara funciona en todos los modos.</li>
        <li><b>Duplicar Grupo:</b> La copia conserva ahora sus niveles, el orden de apilado y todas las propiedades de las capas.</li>
        <li><b>Correcciones:</b> Los extremos de los cordones ya no se doblan con una Influencia del Punto de Control alta, y las sombras junto a las máscaras son más precisas.</li>
    </ul>
    <hr>
    <!-- Portuguese -->
    <h2 dir="ltr">Bem-vindo ao OpenStrandStudio 2.1</h2>
    <p>Este assistente instalará o OpenStrandStudio no seu computador.</p>
    <p>Novidades da versão 2.1:</p>
    <ul>
        <li><b>Níveis:</b> Com Novo Nível, as mechas ficam em níveis. Uma máscara nunca corta uma mecha de um nível mais alto. A nova página Níveis e máscaras nas Configurações mostra quando usar um.</li>
        <li><b>Esticar grupo:</b> Aperte as mechas de um grupo como um nó de verdade. Cada cruzamento mantém o que fica por cima e por baixo.</li>
        <li><b>Página de Exemplos maior:</b> 139 desenhos com imagem, encontrados por qualquer um dos seus nomes. Muitos nós vêm com os passos para atá-los.</li>
        <li><b>Abas:</b> As abas agora cabem na barra, rolam quando são muitas e podem ser arrastadas para mudar a ordem. Várias abas podem ser salvas juntas num só arquivo.</li>
        <li><b>Agente OpenStrand:</b> Descreva um desenho e o agente o desenha para você, ou desenha um nó passo a passo. Escolha um modelo e adicione a sua chave nas Configurações, em Modelos.</li>
        <li><b>Sons da interface:</b> Botões, menus, abas e modos tocam agora sons curtos. Ajuste-os ou desligue-os em Configurações Gerais.</li>
        <li><b>Modo Girar:</b> Triângulos marcam as pontas que pode girar, e um mostrador mostra quanto já girou.</li>
        <li><b>Projetos fiéis:</b> Um projeto agora salva as suas configurações de desenho e abre como foi salvo.</li>
        <li><b>Máscaras:</b> As partes apagadas de uma máscara agora acompanham o seu cruzamento, e Editar Máscara funciona em todos os modos.</li>
        <li><b>Duplicar Grupo:</b> A cópia agora mantém os níveis, a ordem de empilhamento e todas as propriedades das camadas.</li>
        <li><b>Correções:</b> As pontas das mechas já não se dobram com uma Influência do Ponto de Controle alta, e as sombras junto às máscaras estão mais precisas.</li>
    </ul>
    <hr>
    <!-- Hebrew -->
    <div dir="rtl">
    <h2>&#x05D1;&#x05E8;&#x05D5;&#x05DB;&#x05D9;&#x05DD; &#x05D4;&#x05D1;&#x05D0;&#x05D9;&#x05DD; &#x05DC;-OpenStrandStudio 2.1</h2>
    <p>&#x05D0;&#x05E9;&#x05E3; &#x05D6;&#x05D4; &#x05D9;&#x05EA;&#x05E7;&#x05D9;&#x05DF; &#x05D0;&#x05EA; OpenStrandStudio &#x05D1;&#x05DE;&#x05D7;&#x05E9;&#x05D1; &#x05E9;&#x05DC;&#x05DA;.</p>
    <p>&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9; &#x05D1;&#x05D2;&#x05E8;&#x05E1;&#x05D4; 2.1:</p>
    <ul>
        <li><b>&#x05E8;&#x05DE;&#x05D5;&#x05EA;:</b> &#x05E2;&#x05DD; &#x05F4;&#x05E8;&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9;&#x05D4;&#x05F4; &#x05DE;&#x05E0;&#x05D9;&#x05D7;&#x05D9;&#x05DD; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05D1;&#x05E8;&#x05DE;&#x05D5;&#x05EA;. &#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D0;&#x05E3; &#x05E4;&#x05E2;&#x05DD; &#x05DC;&#x05D0; &#x05D7;&#x05D5;&#x05EA;&#x05DB;&#x05EA; &#x05D7;&#x05D5;&#x05D8; &#x05E9;&#x05E0;&#x05DE;&#x05E6;&#x05D0; &#x05D1;&#x05E8;&#x05DE;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4; &#x05D9;&#x05D5;&#x05EA;&#x05E8;. &#x05D4;&#x05D3;&#x05E3; &#x05D4;&#x05D7;&#x05D3;&#x05E9; &#x05F4;&#x05E8;&#x05DE;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;&#x05F4; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DE;&#x05EA;&#x05D9; &#x05E6;&#x05E8;&#x05D9;&#x05DA; &#x05E8;&#x05DE;&#x05D4;.</li>
        <li><b>&#x05DE;&#x05EA;&#x05D9;&#x05D7;&#x05EA; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05DE;&#x05D5;&#x05EA;&#x05D7;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4; &#x05DB;&#x05DE;&#x05D5; &#x05E7;&#x05E9;&#x05E8; &#x05D0;&#x05DE;&#x05D9;&#x05EA;&#x05D9;. &#x05DB;&#x05DC; &#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05EA; &#x05E2;&#x05DC; &#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05E2;&#x05DC; &#x05D5;&#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05EA;&#x05D7;&#x05EA;.</li>
        <li><b>&#x05D3;&#x05E3; &#x05D3;&#x05D5;&#x05D2;&#x05DE;&#x05D0;&#x05D5;&#x05EA; &#x05D2;&#x05D3;&#x05D5;&#x05DC; &#x05D9;&#x05D5;&#x05EA;&#x05E8;:</b> 139 &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1;&#x05D9;&#x05DD; &#x05E2;&#x05DD; &#x05EA;&#x05DE;&#x05D5;&#x05E0;&#x05D4;, &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05DE;&#x05E6;&#x05D5;&#x05D0; &#x05D1;&#x05DB;&#x05DC; &#x05D0;&#x05D7;&#x05D3; &#x05DE;&#x05D4;&#x05E9;&#x05DE;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;. &#x05DC;&#x05E7;&#x05E9;&#x05E8;&#x05D9;&#x05DD; &#x05E8;&#x05D1;&#x05D9;&#x05DD; &#x05D9;&#x05E9; &#x05D2;&#x05DD; &#x05E9;&#x05DC;&#x05D1;&#x05D9; &#x05E7;&#x05E9;&#x05D9;&#x05E8;&#x05D4;.</li>
        <li><b>&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA;:</b> &#x05D4;&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05E0;&#x05DB;&#x05E0;&#x05E1;&#x05D5;&#x05EA; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D1;&#x05E1;&#x05E8;&#x05D2;&#x05DC;, &#x05E0;&#x05D2;&#x05DC;&#x05DC;&#x05D5;&#x05EA; &#x05DB;&#x05E9;&#x05D9;&#x05E9; &#x05D4;&#x05E8;&#x05D1;&#x05D4;, &#x05D5;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05D2;&#x05E8;&#x05D5;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05DF; &#x05DB;&#x05D3;&#x05D9; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05EA; &#x05D4;&#x05E1;&#x05D3;&#x05E8;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05DE;&#x05D5;&#x05E8; &#x05DB;&#x05DE;&#x05D4; &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D9;&#x05D7;&#x05D3; &#x05D1;&#x05E7;&#x05D5;&#x05D1;&#x05E5; &#x05D0;&#x05D7;&#x05D3;.</li>
        <li><b>&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05E9;&#x05DC; OpenStrand:</b> &#x05DE;&#x05EA;&#x05D0;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1; &#x05D5;&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05D5; &#x05D1;&#x05E9;&#x05D1;&#x05D9;&#x05DC;&#x05DB;&#x05DD;, &#x05D0;&#x05D5; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05E7;&#x05E9;&#x05E8; &#x05E9;&#x05DC;&#x05D1; &#x05D0;&#x05D7;&#x05E8; &#x05E9;&#x05DC;&#x05D1;. &#x05D1;&#x05D5;&#x05D7;&#x05E8;&#x05D9;&#x05DD; &#x05DE;&#x05D5;&#x05D3;&#x05DC; &#x05D5;&#x05DE;&#x05D5;&#x05E1;&#x05D9;&#x05E4;&#x05D9;&#x05DD; &#x05DE;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA;, &#x05EA;&#x05D7;&#x05EA; &#x05F4;&#x05DE;&#x05D5;&#x05D3;&#x05DC;&#x05D9;&#x05DD;&#x05F4;.</li>
        <li><b>&#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9; &#x05DE;&#x05DE;&#x05E9;&#x05E7;:</b> &#x05DB;&#x05E4;&#x05EA;&#x05D5;&#x05E8;&#x05D9;&#x05DD;, &#x05EA;&#x05E4;&#x05E8;&#x05D9;&#x05D8;&#x05D9;&#x05DD;, &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E6;&#x05D1;&#x05D9;&#x05DD; &#x05DE;&#x05E9;&#x05DE;&#x05D9;&#x05E2;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9;&#x05DD; &#x05E7;&#x05E6;&#x05E8;&#x05D9;&#x05DD;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05D5; &#x05DC;&#x05DB;&#x05D1;&#x05D5;&#x05EA; &#x05D0;&#x05D5;&#x05EA;&#x05DD; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05DB;&#x05DC;&#x05DC;&#x05D9;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05DE;&#x05E6;&#x05D1; &#x05E1;&#x05D9;&#x05D1;&#x05D5;&#x05D1;:</b> &#x05DE;&#x05E9;&#x05D5;&#x05DC;&#x05E9;&#x05D9;&#x05DD; &#x05DE;&#x05E1;&#x05DE;&#x05E0;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E1;&#x05D5;&#x05D1;&#x05D1;, &#x05D5;&#x05D7;&#x05D5;&#x05D2;&#x05D4; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DB;&#x05DE;&#x05D4; &#x05E1;&#x05D5;&#x05D1;&#x05D1;&#x05EA;&#x05DD;.</li>
        <li><b>&#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05DC; &#x05D4;&#x05DE;&#x05E8;&#x05D0;&#x05D4;:</b> &#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D0;&#x05EA; &#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05E6;&#x05D9;&#x05D5;&#x05E8; &#x05E9;&#x05DC;&#x05D5; &#x05D5;&#x05E0;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D3;&#x05D9;&#x05D5;&#x05E7; &#x05DB;&#x05E4;&#x05D9; &#x05E9;&#x05E9;&#x05DE;&#x05E8;&#x05EA;&#x05DD; &#x05D0;&#x05D5;&#x05EA;&#x05D5;.</li>
        <li><b>&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;:</b> &#x05D7;&#x05DC;&#x05E7;&#x05D9;&#x05DD; &#x05E9;&#x05E0;&#x05DE;&#x05D7;&#x05E7;&#x05D5; &#x05DE;&#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D6;&#x05D6;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DD; &#x05D4;&#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;, &#x05D5;&#x05F4;&#x05E2;&#x05E8;&#x05D5;&#x05DA; &#x05DE;&#x05E1;&#x05DB;&#x05D4;&#x05F4; &#x05E2;&#x05D5;&#x05D1;&#x05D3; &#x05D1;&#x05DB;&#x05DC; &#x05DE;&#x05E6;&#x05D1;.</li>
        <li><b>&#x05E9;&#x05DB;&#x05E4;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05D4;&#x05E2;&#x05D5;&#x05EA;&#x05E7; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DC; &#x05D4;&#x05E8;&#x05DE;&#x05D5;&#x05EA;, &#x05E2;&#x05DC; &#x05E1;&#x05D3;&#x05E8; &#x05D4;&#x05E2;&#x05E8;&#x05D9;&#x05DE;&#x05D4; &#x05D5;&#x05E2;&#x05DC; &#x05DB;&#x05DC; &#x05DE;&#x05D0;&#x05E4;&#x05D9;&#x05D9;&#x05E0;&#x05D9; &#x05D4;&#x05E9;&#x05DB;&#x05D1;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05EA;&#x05D9;&#x05E7;&#x05D5;&#x05E0;&#x05D9;&#x05DD;:</b> &#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05DC; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05DB;&#x05D1;&#x05E8; &#x05DC;&#x05D0; &#x05DE;&#x05EA;&#x05E7;&#x05E4;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D0;&#x05D7;&#x05D5;&#x05E8; &#x05DB;&#x05E9;&#x05D4;&#x05E9;&#x05E4;&#x05E2;&#x05EA; &#x05E0;&#x05E7;&#x05D5;&#x05D3;&#x05EA; &#x05D4;&#x05D1;&#x05E7;&#x05E8;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4;, &#x05D5;&#x05D4;&#x05E6;&#x05DC;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D9;&#x05D3; &#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA; &#x05DE;&#x05D3;&#x05D5;&#x05D9;&#x05E7;&#x05D9;&#x05DD; &#x05D9;&#x05D5;&#x05EA;&#x05E8;.</li>
    </ul>
    </div>
    <hr>
    <!-- Russian -->
    <h2 dir="ltr">Добро пожаловать в OpenStrandStudio 2.1</h2>
    <p>Эта программа установит OpenStrandStudio на ваш компьютер. Вы пройдёте все необходимые шаги установки.</p>
    <p>Что нового в версии 2.1:</p>
    <ul>
        <li><b>Уровни:</b> Кнопкой «Новый уровень» пряди раскладываются по уровням. Маска никогда не режет прядь на более высоком уровне. Новая страница «Уровни и маски» в настройках показывает, когда нужен уровень.</li>
        <li><b>Затянуть группу:</b> Затяните пряди группы, как настоящий узел. Каждое пересечение сохраняет, что сверху и что снизу.</li>
        <li><b>Больше примеров:</b> 139 узоров с картинками, которые находятся по любому их названию. У многих узлов есть шаги завязывания.</li>
        <li><b>Вкладки:</b> Вкладки теперь помещаются на панели, прокручиваются, когда их много, и переставляются перетаскиванием. Несколько вкладок можно сохранить вместе в одном файле.</li>
        <li><b>Агент OpenStrand:</b> Опишите узор, и агент нарисует его за вас или нарисует узел шаг за шагом. Выберите модель и добавьте ключ в настройках, в разделе «Модели».</li>
        <li><b>Звуки интерфейса:</b> Кнопки, меню, вкладки и режимы теперь издают короткие звуки. Настроить или выключить их можно в общих настройках.</li>
        <li><b>Режим «Вращать»:</b> Треугольники отмечают концы, которые можно повернуть, а шкала показывает, на сколько вы повернули.</li>
        <li><b>Проекты сохраняют вид:</b> Проект теперь сохраняет свои настройки рисования и открывается таким, каким вы его сохранили.</li>
        <li><b>Маски:</b> Стёртые части маски теперь двигаются вместе со своим пересечением, а «Изменить маску» работает в любом режиме.</li>
        <li><b>Дублировать группу:</b> Копия теперь сохраняет уровни, порядок наложения и все свойства слоёв.</li>
        <li><b>Исправления:</b> Концы прядей больше не загибаются назад при сильном влиянии контрольных точек, а тени рядом с масками стали точнее.</li>
    </ul>
    <hr>
    <!-- Finnish -->
    <h2 dir="ltr">Tervetuloa OpenStrandStudio 2.1 -ohjelmaan</h2>
    <p>Tämä asentaa OpenStrandStudion tietokoneellesi. Sinut opastetaan asennuksen vaiheiden läpi.</p>
    <p>Mitä uutta versiossa 2.1:</p>
    <ul>
        <li><b>Kerrokset:</b> Uusi kerros -painikkeella säikeet sijoitetaan kerroksiin. Maski ei koskaan leikkaa ylemmän kerroksen säiettä. Asetusten uusi Kerrokset ja maskit -sivu näyttää, milloin kerros tarvitaan.</li>
        <li><b>Kiristä ryhmä:</b> Kiristä ryhmän säikeet kuin oikea solmu. Jokainen risteys säilyttää sen, mikä on päällä ja mikä alla.</li>
        <li><b>Laajempi esimerkkisivu:</b> 139 kuviota kuvineen, ja ne löytyvät millä tahansa nimellään. Monessa solmussa on mukana sitomisen vaiheet.</li>
        <li><b>Välilehdet:</b> Välilehdet mahtuvat nyt palkkiin, vierivät kun niitä on paljon, ja niiden järjestystä voi muuttaa vetämällä. Useita välilehtiä voi tallentaa yhdessä samaan tiedostoon.</li>
        <li><b>OpenStrand-agentti:</b> Kuvaile kuvio, niin agentti piirtää sen puolestasi tai piirtää solmun vaihe vaiheelta. Valitse malli ja lisää avaimesi asetuksissa, kohdassa Mallit.</li>
        <li><b>Käyttöliittymän äänet:</b> Painikkeet, valikot, välilehdet ja tilat soittavat nyt lyhyitä ääniä. Säädä tai mykistä ne Yleisissä asetuksissa.</li>
        <li><b>Kierrä-tila:</b> Kolmiot merkitsevät päät, joita voit kiertää, ja asteikko näyttää, kuinka paljon olet kiertänyt.</li>
        <li><b>Projektit säilyttävät ulkoasunsa:</b> Projekti tallentaa nyt piirtoasetuksensa ja aukeaa sellaisena kuin sen tallensit.</li>
        <li><b>Maskit:</b> Maskista pyyhityt kohdat liikkuvat nyt risteyksensä mukana, ja Muokkaa maskia toimii kaikissa tiloissa.</li>
        <li><b>Monista ryhmä:</b> Kopio säilyttää nyt kerroksensa, pinoamisjärjestyksen ja kaikki tasojen ominaisuudet.</li>
        <li><b>Korjaukset:</b> Säikeiden päät eivät enää taitu takaisin, kun ohjauspisteen vaikutus on suuri, ja varjot maskien vieressä ovat tarkempia.</li>
    </ul>
    <hr>
    <!-- Swedish -->
    <h2 dir="ltr">Välkommen till OpenStrandStudio 2.1</h2>
    <p>Detta installerar OpenStrandStudio på din dator. Du guidas genom stegen som behövs för att installera programmet.</p>
    <p>Nyheter i version 2.1:</p>
    <ul>
        <li><b>Nivåer:</b> Med Ny nivå lägger du strängar på nivåer. En mask skär aldrig en sträng på en högre nivå. Den nya sidan Nivåer och masker i Inställningar visar när du behöver en.</li>
        <li><b>Sträck gruppen:</b> Dra åt en grupps strängar som en riktig knut. Varje korsning behåller vad som ligger över och under.</li>
        <li><b>Större exempelsida:</b> 139 mönster med bild, som du hittar under vilket av deras namn som helst. Många knutar har med stegen för att knyta dem.</li>
        <li><b>Flikar:</b> Flikarna får nu plats i fältet, rullar när de är många och kan dras till en ny ordning. Flera flikar kan sparas tillsammans i en fil.</li>
        <li><b>OpenStrand-agenten:</b> Beskriv ett mönster så ritar agenten det åt dig, eller ritar en knut steg för steg. Välj en modell och lägg till din nyckel i Inställningar, under Modeller.</li>
        <li><b>Gränssnittsljud:</b> Knappar, menyer, flikar och lägen spelar nu korta ljud. Ändra eller stäng av dem i Allmänna inställningar.</li>
        <li><b>Läget Rotera:</b> Trianglar markerar ändarna du kan rotera, och en skala visar hur långt du har vridit.</li>
        <li><b>Projekt behåller sitt utseende:</b> Ett projekt sparar nu sina ritinställningar och öppnas som du sparade det.</li>
        <li><b>Masker:</b> Raderade delar av en mask följer nu med sin korsning, och Redigera mask fungerar i alla lägen.</li>
        <li><b>Duplicera grupp:</b> Kopian behåller nu sina nivåer, staplingsordningen och alla lagrens egenskaper.</li>
        <li><b>Åtgärdade fel:</b> Strängändar viker sig inte längre tillbaka vid högt inflytande för kontrollpunkterna, och skuggor intill masker är mer exakta.</li>
    </ul>
    <hr>
    <!-- Chinese -->
    <h2 dir="ltr">欢迎使用 OpenStrandStudio 2.1</h2>
    <p>本程序将在您的计算机上安装 OpenStrandStudio。安装向导将引导您完成必要的步骤。</p>
    <p>版本 2.1 的新功能:</p>
    <ul>
        <li><b>层级:</b> 用“新建层级”把绳股放到不同层级上。遮罩永远不会切断更高层级上的绳股。设置中新增的“层级与遮罩”页面说明何时需要层级。</li>
        <li><b>拉紧组:</b> 像拉紧真正的绳结一样拉紧一个组的绳股。每个交叉点都保持原来的上下关系。</li>
        <li><b>更大的示例页面:</b> 139 个带图片的设计，可以用任何名称搜索。许多绳结还附有打结步骤。</li>
        <li><b>标签页:</b> 标签页现在会适应标签栏，过多时可以滚动，并可拖动调整顺序。多个标签页可以一起保存到一个文件中。</li>
        <li><b>OpenStrand 智能体:</b> 描述一个设计，智能体就会为你画出来，也可以一步一步画出一个绳结。在设置的“模型”中选择模型并添加你的密钥。</li>
        <li><b>界面音效:</b> 按钮、菜单、标签页和模式现在都会播放简短的音效。可以在常规设置中调整或关闭。</li>
        <li><b>旋转模式:</b> 三角形标出可以旋转的端点，表盘显示你转了多少。</li>
        <li><b>项目保持原样:</b> 项目现在会保存自己的绘图设置，打开时与保存时一模一样。</li>
        <li><b>遮罩:</b> 遮罩中擦除的部分现在会随交叉点一起移动，“编辑遮罩”在任何模式下都能使用。</li>
        <li><b>复制组:</b> 副本现在会保留层级、堆叠顺序和所有图层属性。</li>
        <li><b>修复:</b> 控制点影响力较高时绳股端点不再向回折叠，遮罩附近的阴影也更准确。</li>
    </ul>
</body>
</html>
EOF

# Create welcome.html  (welcome Chinese + localized sections). Template with #todo placeholders.
cat > "$RESOURCES_DIR/zh-Hans.lproj/welcome.html" << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
</head>
<body>
    <!-- Chinese -->
    <h2 dir="ltr">欢迎使用 OpenStrandStudio 2.1</h2>
    <p>本程序将在您的计算机上安装 OpenStrandStudio。安装向导将引导您完成必要的步骤。</p>
    <p>版本 2.1 的新功能:</p>
    <ul>
        <li><b>层级:</b> 用“新建层级”把绳股放到不同层级上。遮罩永远不会切断更高层级上的绳股。设置中新增的“层级与遮罩”页面说明何时需要层级。</li>
        <li><b>拉紧组:</b> 像拉紧真正的绳结一样拉紧一个组的绳股。每个交叉点都保持原来的上下关系。</li>
        <li><b>更大的示例页面:</b> 139 个带图片的设计，可以用任何名称搜索。许多绳结还附有打结步骤。</li>
        <li><b>标签页:</b> 标签页现在会适应标签栏，过多时可以滚动，并可拖动调整顺序。多个标签页可以一起保存到一个文件中。</li>
        <li><b>OpenStrand 智能体:</b> 描述一个设计，智能体就会为你画出来，也可以一步一步画出一个绳结。在设置的“模型”中选择模型并添加你的密钥。</li>
        <li><b>界面音效:</b> 按钮、菜单、标签页和模式现在都会播放简短的音效。可以在常规设置中调整或关闭。</li>
        <li><b>旋转模式:</b> 三角形标出可以旋转的端点，表盘显示你转了多少。</li>
        <li><b>项目保持原样:</b> 项目现在会保存自己的绘图设置，打开时与保存时一模一样。</li>
        <li><b>遮罩:</b> 遮罩中擦除的部分现在会随交叉点一起移动，“编辑遮罩”在任何模式下都能使用。</li>
        <li><b>复制组:</b> 副本现在会保留层级、堆叠顺序和所有图层属性。</li>
        <li><b>修复:</b> 控制点影响力较高时绳股端点不再向回折叠，遮罩附近的阴影也更准确。</li>
    </ul>
    <hr>
    <!-- English -->
    <h2 dir="ltr">Welcome to OpenStrandStudio 2.1</h2>
    <p>This will install OpenStrandStudio on your computer. You will be guided through the steps necessary to install this software.</p>
    <p>What's New in Version 2.1:</p>
    <ul>
        <li><b>Levels:</b> Put strands on levels with New Level. A mask never cuts a strand on a higher level. The new Levels &amp; Masks page in Settings shows when you need one.</li>
        <li><b>Stretch Group:</b> Pull a group's strands tight like a real knot. Every crossing keeps its over and under.</li>
        <li><b>Bigger Samples Page:</b> 139 designs with pictures, found by any of their names. Many knots come with their tying steps.</li>
        <li><b>Tabs:</b> Tabs now fit the bar, scroll when there are many and can be dragged into a new order. Several tabs can be saved together in one file.</li>
        <li><b>OpenStrand Agent:</b> Describe a design and the agent draws it for you, or draws a knot step by step. Choose a model and add your key in Settings, under Models.</li>
        <li><b>Interface Sounds:</b> Buttons, menus, tabs and modes now play short sounds. Change them or turn them off in General Settings.</li>
        <li><b>Rotate Mode:</b> Triangles mark the ends you can rotate, and a dial shows how far you have turned.</li>
        <li><b>Projects Keep Their Look:</b> A project now saves its drawing settings, so it opens the way you saved it.</li>
        <li><b>Masks:</b> Erased parts of a mask now move with their crossing, and Edit Mask works in every mode.</li>
        <li><b>Duplicate Group:</b> The copy now keeps its levels, stacking order and every layer property.</li>
        <li><b>Fixes:</b> Strand ends no longer fold back at a high Control Point Influence, and shadows next to masks are more accurate.</li>
    </ul>
    <hr>
    <!-- German -->
    <h2 dir="ltr">Willkommen bei OpenStrandStudio 2.1</h2>
    <p>Dies installiert OpenStrandStudio auf Ihrem Computer. Sie werden durch die notwendigen Schritte geführt.</p>
    <p>Neu in Version 2.1:</p>
    <ul>
        <li><b>Stufen:</b> Mit Neue Stufe legen Sie Stränge auf Stufen. Eine Maske schneidet nie einen Strang auf einer höheren Stufe. Die neue Seite Stufen &amp; Masken in den Einstellungen zeigt, wann Sie eine brauchen.</li>
        <li><b>Gruppe straffen:</b> Ziehen Sie die Stränge einer Gruppe fest wie einen echten Knoten. Jede Kreuzung behält ihr Oben und Unten.</li>
        <li><b>Größere Beispielseite:</b> 139 Entwürfe mit Bild, auffindbar unter jedem ihrer Namen. Viele Knoten kommen mit ihren Knüpfschritten.</li>
        <li><b>Tabs:</b> Tabs passen jetzt in die Leiste, scrollen, wenn es viele sind, und lassen sich durch Ziehen neu ordnen. Mehrere Tabs lassen sich zusammen in einer Datei speichern.</li>
        <li><b>OpenStrand-Agent:</b> Beschreiben Sie einen Entwurf, und der Agent zeichnet ihn für Sie oder zeichnet einen Knoten Schritt für Schritt. Wählen Sie ein Modell und tragen Sie Ihren Schlüssel in den Einstellungen unter Modelle ein.</li>
        <li><b>Oberflächenklänge:</b> Schaltflächen, Menüs, Tabs und Modi spielen jetzt kurze Klänge. In den Einstellungen können Sie sie ändern oder ausschalten.</li>
        <li><b>Modus Drehen:</b> Dreiecke markieren die Enden, die Sie drehen können, und eine Skala zeigt, wie weit Sie gedreht haben.</li>
        <li><b>Projekte behalten ihr Aussehen:</b> Ein Projekt speichert jetzt seine Zeicheneinstellungen und öffnet sich so, wie Sie es gespeichert haben.</li>
        <li><b>Masken:</b> Radierte Stellen einer Maske bewegen sich jetzt mit ihrer Kreuzung, und Maske bearbeiten funktioniert in jedem Modus.</li>
        <li><b>Gruppe duplizieren:</b> Die Kopie behält jetzt ihre Stufen, die Stapelreihenfolge und alle Ebeneneigenschaften.</li>
        <li><b>Fehlerbehebungen:</b> Strangenden klappen bei hohem Kontrollpunkt-Einfluss nicht mehr zurück, und Schatten neben Masken sind genauer.</li>
    </ul>
    <hr>
    <!-- French -->
    <h2 dir="ltr">Bienvenue dans OpenStrandStudio 2.1</h2>
    <p>Ceci va installer OpenStrandStudio sur votre ordinateur. Vous serez guidé à travers les étapes nécessaires.</p>
    <p>Nouveautés de la version 2.1 :</p>
    <ul>
        <li><b>Niveaux:</b> Placez les brins sur des niveaux avec Nouv. Niveau. Un masque ne coupe jamais un brin d'un niveau plus haut. La nouvelle page Niveaux et masques des Paramètres montre quand en ajouter un.</li>
        <li><b>Étirer le groupe:</b> Serrez les brins d'un groupe comme un vrai nœud. Chaque croisement garde son dessus et son dessous.</li>
        <li><b>Page Exemples agrandie:</b> 139 motifs avec image, trouvés par n'importe lequel de leurs noms. Beaucoup de nœuds viennent avec leurs étapes.</li>
        <li><b>Onglets:</b> Les onglets tiennent dans la barre, défilent quand ils sont nombreux et se réordonnent par glisser. Plusieurs onglets peuvent être enregistrés ensemble dans un seul fichier.</li>
        <li><b>Agent OpenStrand:</b> Décrivez un motif et l'agent le dessine pour vous, ou dessine un nœud étape par étape. Choisissez un modèle et ajoutez votre clé dans les Paramètres, sous Modèles.</li>
        <li><b>Sons de l'interface:</b> Boutons, menus, onglets et modes jouent maintenant de courts sons. Réglez-les ou coupez-les dans les Paramètres généraux.</li>
        <li><b>Mode Pivoter:</b> Des triangles marquent les extrémités que vous pouvez faire pivoter, et un cadran montre de combien vous avez tourné.</li>
        <li><b>Des projets fidèles:</b> Un projet enregistre maintenant ses réglages de dessin et s'ouvre tel que vous l'avez enregistré.</li>
        <li><b>Masques:</b> Les parties effacées d'un masque suivent maintenant leur croisement, et Éditer Masque fonctionne dans tous les modes.</li>
        <li><b>Dupliquer Groupe:</b> La copie garde maintenant ses niveaux, l'ordre d'empilement et toutes les propriétés des couches.</li>
        <li><b>Corrections:</b> Les extrémités des brins ne se replient plus avec une forte Influence du Point de Contrôle, et les ombres près des masques sont plus justes.</li>
    </ul>
    <hr>
    <!-- Italian -->
    <h2 dir="ltr">Benvenuto in OpenStrandStudio 2.1</h2>
    <p>Questa procedura installerà OpenStrandStudio sul tuo computer.</p>
    <p>Novità della versione 2.1:</p>
    <ul>
        <li><b>Piani:</b> Con Nuovo Piano metti i trefoli su piani diversi. Una maschera non taglia mai un trefolo di un piano più alto. La nuova pagina Piani e maschere nelle Impostazioni mostra quando ne serve uno.</li>
        <li><b>Tendi gruppo:</b> Stringi i trefoli di un gruppo come un vero nodo. Ogni incrocio mantiene il suo sopra e sotto.</li>
        <li><b>Pagina Esempi più grande:</b> 139 disegni con immagine, che trovi con qualsiasi loro nome. Molti nodi hanno i passaggi per farli.</li>
        <li><b>Schede:</b> Le schede ora stanno nella barra, scorrono quando sono tante e si riordinano trascinandole. Più schede si possono salvare insieme in un solo file.</li>
        <li><b>Agente OpenStrand:</b> Descrivi un disegno e l'agente lo disegna per te, o disegna un nodo passo per passo. Scegli un modello e aggiungi la tua chiave nelle Impostazioni, alla voce Modelli.</li>
        <li><b>Suoni dell'interfaccia:</b> Pulsanti, menu, schede e modalità ora riproducono brevi suoni. Regolali o disattivali in Impostazioni Generali.</li>
        <li><b>Modalità Ruota:</b> Dei triangoli segnano le estremità che puoi ruotare, e un quadrante mostra di quanto hai girato.</li>
        <li><b>Progetti fedeli:</b> Un progetto ora salva le sue impostazioni di disegno e si apre come l'hai salvato.</li>
        <li><b>Maschere:</b> Le parti cancellate di una maschera ora seguono il loro incrocio, e Modifica Maschera funziona in ogni modalità.</li>
        <li><b>Duplica Gruppo:</b> La copia ora mantiene i piani, l'ordine di sovrapposizione e tutte le proprietà dei livelli.</li>
        <li><b>Correzioni:</b> Le estremità dei trefoli non si ripiegano più con un'alta Influenza Punto di Controllo, e le ombre vicino alle maschere sono più precise.</li>
    </ul>
    <hr>
    <!-- Spanish -->
    <h2 dir="ltr">Bienvenido a OpenStrandStudio 2.1</h2>
    <p>Este asistente instalará OpenStrandStudio en su equipo.</p>
    <p>Novedades de la versión 2.1:</p>
    <ul>
        <li><b>Niveles:</b> Con Nuevo Nivel colocas los cordones en niveles. Una máscara nunca corta un cordón de un nivel más alto. La nueva página Niveles y máscaras de la Configuración muestra cuándo necesitas uno.</li>
        <li><b>Estirar grupo:</b> Aprieta los cordones de un grupo como un nudo real. Cada cruce conserva lo que va arriba y lo que va abajo.</li>
        <li><b>Página de Ejemplos más grande:</b> 139 diseños con imagen, que encuentras por cualquiera de sus nombres. Muchos nudos traen sus pasos para atarlos.</li>
        <li><b>Pestañas:</b> Las pestañas ahora caben en la barra, se desplazan cuando hay muchas y se reordenan arrastrándolas. Puedes guardar varias pestañas juntas en un solo archivo.</li>
        <li><b>Agente OpenStrand:</b> Describe un diseño y el agente lo dibuja por ti, o dibuja un nudo paso a paso. Elige un modelo y añade tu clave en la Configuración, en Modelos.</li>
        <li><b>Sonidos de la interfaz:</b> Botones, menús, pestañas y modos reproducen ahora sonidos cortos. Ajústalos o apágalos en Configuración General.</li>
        <li><b>Modo Rotar:</b> Unos triángulos marcan los extremos que puedes girar, y un dial muestra cuánto has girado.</li>
        <li><b>Proyectos fieles:</b> Un proyecto guarda ahora sus ajustes de dibujo y se abre tal como lo guardaste.</li>
        <li><b>Máscaras:</b> Las partes borradas de una máscara ahora se mueven con su cruce, y Editar Máscara funciona en todos los modos.</li>
        <li><b>Duplicar Grupo:</b> La copia conserva ahora sus niveles, el orden de apilado y todas las propiedades de las capas.</li>
        <li><b>Correcciones:</b> Los extremos de los cordones ya no se doblan con una Influencia del Punto de Control alta, y las sombras junto a las máscaras son más precisas.</li>
    </ul>
    <hr>
    <!-- Portuguese -->
    <h2 dir="ltr">Bem-vindo ao OpenStrandStudio 2.1</h2>
    <p>Este assistente instalará o OpenStrandStudio no seu computador.</p>
    <p>Novidades da versão 2.1:</p>
    <ul>
        <li><b>Níveis:</b> Com Novo Nível, as mechas ficam em níveis. Uma máscara nunca corta uma mecha de um nível mais alto. A nova página Níveis e máscaras nas Configurações mostra quando usar um.</li>
        <li><b>Esticar grupo:</b> Aperte as mechas de um grupo como um nó de verdade. Cada cruzamento mantém o que fica por cima e por baixo.</li>
        <li><b>Página de Exemplos maior:</b> 139 desenhos com imagem, encontrados por qualquer um dos seus nomes. Muitos nós vêm com os passos para atá-los.</li>
        <li><b>Abas:</b> As abas agora cabem na barra, rolam quando são muitas e podem ser arrastadas para mudar a ordem. Várias abas podem ser salvas juntas num só arquivo.</li>
        <li><b>Agente OpenStrand:</b> Descreva um desenho e o agente o desenha para você, ou desenha um nó passo a passo. Escolha um modelo e adicione a sua chave nas Configurações, em Modelos.</li>
        <li><b>Sons da interface:</b> Botões, menus, abas e modos tocam agora sons curtos. Ajuste-os ou desligue-os em Configurações Gerais.</li>
        <li><b>Modo Girar:</b> Triângulos marcam as pontas que pode girar, e um mostrador mostra quanto já girou.</li>
        <li><b>Projetos fiéis:</b> Um projeto agora salva as suas configurações de desenho e abre como foi salvo.</li>
        <li><b>Máscaras:</b> As partes apagadas de uma máscara agora acompanham o seu cruzamento, e Editar Máscara funciona em todos os modos.</li>
        <li><b>Duplicar Grupo:</b> A cópia agora mantém os níveis, a ordem de empilhamento e todas as propriedades das camadas.</li>
        <li><b>Correções:</b> As pontas das mechas já não se dobram com uma Influência do Ponto de Controle alta, e as sombras junto às máscaras estão mais precisas.</li>
    </ul>
    <hr>
    <!-- Hebrew -->
    <div dir="rtl">
    <h2>&#x05D1;&#x05E8;&#x05D5;&#x05DB;&#x05D9;&#x05DD; &#x05D4;&#x05D1;&#x05D0;&#x05D9;&#x05DD; &#x05DC;-OpenStrandStudio 2.1</h2>
    <p>&#x05D0;&#x05E9;&#x05E3; &#x05D6;&#x05D4; &#x05D9;&#x05EA;&#x05E7;&#x05D9;&#x05DF; &#x05D0;&#x05EA; OpenStrandStudio &#x05D1;&#x05DE;&#x05D7;&#x05E9;&#x05D1; &#x05E9;&#x05DC;&#x05DA;.</p>
    <p>&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9; &#x05D1;&#x05D2;&#x05E8;&#x05E1;&#x05D4; 2.1:</p>
    <ul>
        <li><b>&#x05E8;&#x05DE;&#x05D5;&#x05EA;:</b> &#x05E2;&#x05DD; &#x05F4;&#x05E8;&#x05DE;&#x05D4; &#x05D7;&#x05D3;&#x05E9;&#x05D4;&#x05F4; &#x05DE;&#x05E0;&#x05D9;&#x05D7;&#x05D9;&#x05DD; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05D1;&#x05E8;&#x05DE;&#x05D5;&#x05EA;. &#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D0;&#x05E3; &#x05E4;&#x05E2;&#x05DD; &#x05DC;&#x05D0; &#x05D7;&#x05D5;&#x05EA;&#x05DB;&#x05EA; &#x05D7;&#x05D5;&#x05D8; &#x05E9;&#x05E0;&#x05DE;&#x05E6;&#x05D0; &#x05D1;&#x05E8;&#x05DE;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4; &#x05D9;&#x05D5;&#x05EA;&#x05E8;. &#x05D4;&#x05D3;&#x05E3; &#x05D4;&#x05D7;&#x05D3;&#x05E9; &#x05F4;&#x05E8;&#x05DE;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;&#x05F4; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DE;&#x05EA;&#x05D9; &#x05E6;&#x05E8;&#x05D9;&#x05DA; &#x05E8;&#x05DE;&#x05D4;.</li>
        <li><b>&#x05DE;&#x05EA;&#x05D9;&#x05D7;&#x05EA; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05DE;&#x05D5;&#x05EA;&#x05D7;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4; &#x05DB;&#x05DE;&#x05D5; &#x05E7;&#x05E9;&#x05E8; &#x05D0;&#x05DE;&#x05D9;&#x05EA;&#x05D9;. &#x05DB;&#x05DC; &#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05EA; &#x05E2;&#x05DC; &#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05E2;&#x05DC; &#x05D5;&#x05DE;&#x05D4; &#x05E9;&#x05DE;&#x05EA;&#x05D7;&#x05EA;.</li>
        <li><b>&#x05D3;&#x05E3; &#x05D3;&#x05D5;&#x05D2;&#x05DE;&#x05D0;&#x05D5;&#x05EA; &#x05D2;&#x05D3;&#x05D5;&#x05DC; &#x05D9;&#x05D5;&#x05EA;&#x05E8;:</b> 139 &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1;&#x05D9;&#x05DD; &#x05E2;&#x05DD; &#x05EA;&#x05DE;&#x05D5;&#x05E0;&#x05D4;, &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05DE;&#x05E6;&#x05D5;&#x05D0; &#x05D1;&#x05DB;&#x05DC; &#x05D0;&#x05D7;&#x05D3; &#x05DE;&#x05D4;&#x05E9;&#x05DE;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;. &#x05DC;&#x05E7;&#x05E9;&#x05E8;&#x05D9;&#x05DD; &#x05E8;&#x05D1;&#x05D9;&#x05DD; &#x05D9;&#x05E9; &#x05D2;&#x05DD; &#x05E9;&#x05DC;&#x05D1;&#x05D9; &#x05E7;&#x05E9;&#x05D9;&#x05E8;&#x05D4;.</li>
        <li><b>&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA;:</b> &#x05D4;&#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05E0;&#x05DB;&#x05E0;&#x05E1;&#x05D5;&#x05EA; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D1;&#x05E1;&#x05E8;&#x05D2;&#x05DC;, &#x05E0;&#x05D2;&#x05DC;&#x05DC;&#x05D5;&#x05EA; &#x05DB;&#x05E9;&#x05D9;&#x05E9; &#x05D4;&#x05E8;&#x05D1;&#x05D4;, &#x05D5;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05D2;&#x05E8;&#x05D5;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05DF; &#x05DB;&#x05D3;&#x05D9; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05EA; &#x05D4;&#x05E1;&#x05D3;&#x05E8;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05DE;&#x05D5;&#x05E8; &#x05DB;&#x05DE;&#x05D4; &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D9;&#x05D7;&#x05D3; &#x05D1;&#x05E7;&#x05D5;&#x05D1;&#x05E5; &#x05D0;&#x05D7;&#x05D3;.</li>
        <li><b>&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05E9;&#x05DC; OpenStrand:</b> &#x05DE;&#x05EA;&#x05D0;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05D9;&#x05E6;&#x05D5;&#x05D1; &#x05D5;&#x05D4;&#x05E1;&#x05D5;&#x05DB;&#x05DF; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05D0;&#x05D5;&#x05EA;&#x05D5; &#x05D1;&#x05E9;&#x05D1;&#x05D9;&#x05DC;&#x05DB;&#x05DD;, &#x05D0;&#x05D5; &#x05DE;&#x05E6;&#x05D9;&#x05D9;&#x05E8; &#x05E7;&#x05E9;&#x05E8; &#x05E9;&#x05DC;&#x05D1; &#x05D0;&#x05D7;&#x05E8; &#x05E9;&#x05DC;&#x05D1;. &#x05D1;&#x05D5;&#x05D7;&#x05E8;&#x05D9;&#x05DD; &#x05DE;&#x05D5;&#x05D3;&#x05DC; &#x05D5;&#x05DE;&#x05D5;&#x05E1;&#x05D9;&#x05E4;&#x05D9;&#x05DD; &#x05DE;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA;, &#x05EA;&#x05D7;&#x05EA; &#x05F4;&#x05DE;&#x05D5;&#x05D3;&#x05DC;&#x05D9;&#x05DD;&#x05F4;.</li>
        <li><b>&#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9; &#x05DE;&#x05DE;&#x05E9;&#x05E7;:</b> &#x05DB;&#x05E4;&#x05EA;&#x05D5;&#x05E8;&#x05D9;&#x05DD;, &#x05EA;&#x05E4;&#x05E8;&#x05D9;&#x05D8;&#x05D9;&#x05DD;, &#x05DC;&#x05E9;&#x05D5;&#x05E0;&#x05D9;&#x05D5;&#x05EA; &#x05D5;&#x05DE;&#x05E6;&#x05D1;&#x05D9;&#x05DD; &#x05DE;&#x05E9;&#x05DE;&#x05D9;&#x05E2;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E6;&#x05DC;&#x05D9;&#x05DC;&#x05D9;&#x05DD; &#x05E7;&#x05E6;&#x05E8;&#x05D9;&#x05DD;. &#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E9;&#x05E0;&#x05D5;&#x05EA; &#x05D0;&#x05D5; &#x05DC;&#x05DB;&#x05D1;&#x05D5;&#x05EA; &#x05D0;&#x05D5;&#x05EA;&#x05DD; &#x05D1;&#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05DB;&#x05DC;&#x05DC;&#x05D9;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05DE;&#x05E6;&#x05D1; &#x05E1;&#x05D9;&#x05D1;&#x05D5;&#x05D1;:</b> &#x05DE;&#x05E9;&#x05D5;&#x05DC;&#x05E9;&#x05D9;&#x05DD; &#x05DE;&#x05E1;&#x05DE;&#x05E0;&#x05D9;&#x05DD; &#x05D0;&#x05EA; &#x05D4;&#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05D0;&#x05E4;&#x05E9;&#x05E8; &#x05DC;&#x05E1;&#x05D5;&#x05D1;&#x05D1;, &#x05D5;&#x05D7;&#x05D5;&#x05D2;&#x05D4; &#x05DE;&#x05E8;&#x05D0;&#x05D4; &#x05DB;&#x05DE;&#x05D4; &#x05E1;&#x05D5;&#x05D1;&#x05D1;&#x05EA;&#x05DD;.</li>
        <li><b>&#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8;&#x05D9;&#x05DD; &#x05E9;&#x05D5;&#x05DE;&#x05E8;&#x05D9;&#x05DD; &#x05E2;&#x05DC; &#x05D4;&#x05DE;&#x05E8;&#x05D0;&#x05D4;:</b> &#x05E4;&#x05E8;&#x05D5;&#x05D9;&#x05E7;&#x05D8; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05D0;&#x05EA; &#x05D4;&#x05D2;&#x05D3;&#x05E8;&#x05D5;&#x05EA; &#x05D4;&#x05E6;&#x05D9;&#x05D5;&#x05E8; &#x05E9;&#x05DC;&#x05D5; &#x05D5;&#x05E0;&#x05E4;&#x05EA;&#x05D7; &#x05D1;&#x05D3;&#x05D9;&#x05D5;&#x05E7; &#x05DB;&#x05E4;&#x05D9; &#x05E9;&#x05E9;&#x05DE;&#x05E8;&#x05EA;&#x05DD; &#x05D0;&#x05D5;&#x05EA;&#x05D5;.</li>
        <li><b>&#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA;:</b> &#x05D7;&#x05DC;&#x05E7;&#x05D9;&#x05DD; &#x05E9;&#x05E0;&#x05DE;&#x05D7;&#x05E7;&#x05D5; &#x05DE;&#x05DE;&#x05E1;&#x05DB;&#x05D4; &#x05D6;&#x05D6;&#x05D9;&#x05DD; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DD; &#x05D4;&#x05D4;&#x05E6;&#x05D8;&#x05DC;&#x05D1;&#x05D5;&#x05EA; &#x05E9;&#x05DC;&#x05D4;&#x05DD;, &#x05D5;&#x05F4;&#x05E2;&#x05E8;&#x05D5;&#x05DA; &#x05DE;&#x05E1;&#x05DB;&#x05D4;&#x05F4; &#x05E2;&#x05D5;&#x05D1;&#x05D3; &#x05D1;&#x05DB;&#x05DC; &#x05DE;&#x05E6;&#x05D1;.</li>
        <li><b>&#x05E9;&#x05DB;&#x05E4;&#x05DC; &#x05E7;&#x05D1;&#x05D5;&#x05E6;&#x05D4;:</b> &#x05D4;&#x05E2;&#x05D5;&#x05EA;&#x05E7; &#x05E9;&#x05D5;&#x05DE;&#x05E8; &#x05E2;&#x05DB;&#x05E9;&#x05D9;&#x05D5; &#x05E2;&#x05DC; &#x05D4;&#x05E8;&#x05DE;&#x05D5;&#x05EA;, &#x05E2;&#x05DC; &#x05E1;&#x05D3;&#x05E8; &#x05D4;&#x05E2;&#x05E8;&#x05D9;&#x05DE;&#x05D4; &#x05D5;&#x05E2;&#x05DC; &#x05DB;&#x05DC; &#x05DE;&#x05D0;&#x05E4;&#x05D9;&#x05D9;&#x05E0;&#x05D9; &#x05D4;&#x05E9;&#x05DB;&#x05D1;&#x05D5;&#x05EA;.</li>
        <li><b>&#x05EA;&#x05D9;&#x05E7;&#x05D5;&#x05E0;&#x05D9;&#x05DD;:</b> &#x05E7;&#x05E6;&#x05D5;&#x05D5;&#x05EA; &#x05E9;&#x05DC; &#x05D7;&#x05D5;&#x05D8;&#x05D9;&#x05DD; &#x05DB;&#x05D1;&#x05E8; &#x05DC;&#x05D0; &#x05DE;&#x05EA;&#x05E7;&#x05E4;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D0;&#x05D7;&#x05D5;&#x05E8; &#x05DB;&#x05E9;&#x05D4;&#x05E9;&#x05E4;&#x05E2;&#x05EA; &#x05E0;&#x05E7;&#x05D5;&#x05D3;&#x05EA; &#x05D4;&#x05D1;&#x05E7;&#x05E8;&#x05D4; &#x05D2;&#x05D1;&#x05D5;&#x05D4;&#x05D4;, &#x05D5;&#x05D4;&#x05E6;&#x05DC;&#x05DC;&#x05D9;&#x05DD; &#x05DC;&#x05D9;&#x05D3; &#x05DE;&#x05E1;&#x05DB;&#x05D5;&#x05EA; &#x05DE;&#x05D3;&#x05D5;&#x05D9;&#x05E7;&#x05D9;&#x05DD; &#x05D9;&#x05D5;&#x05EA;&#x05E8;.</li>
    </ul>
    </div>
    <hr>
    <!-- Russian -->
    <h2 dir="ltr">Добро пожаловать в OpenStrandStudio 2.1</h2>
    <p>Эта программа установит OpenStrandStudio на ваш компьютер. Вы пройдёте все необходимые шаги установки.</p>
    <p>Что нового в версии 2.1:</p>
    <ul>
        <li><b>Уровни:</b> Кнопкой «Новый уровень» пряди раскладываются по уровням. Маска никогда не режет прядь на более высоком уровне. Новая страница «Уровни и маски» в настройках показывает, когда нужен уровень.</li>
        <li><b>Затянуть группу:</b> Затяните пряди группы, как настоящий узел. Каждое пересечение сохраняет, что сверху и что снизу.</li>
        <li><b>Больше примеров:</b> 139 узоров с картинками, которые находятся по любому их названию. У многих узлов есть шаги завязывания.</li>
        <li><b>Вкладки:</b> Вкладки теперь помещаются на панели, прокручиваются, когда их много, и переставляются перетаскиванием. Несколько вкладок можно сохранить вместе в одном файле.</li>
        <li><b>Агент OpenStrand:</b> Опишите узор, и агент нарисует его за вас или нарисует узел шаг за шагом. Выберите модель и добавьте ключ в настройках, в разделе «Модели».</li>
        <li><b>Звуки интерфейса:</b> Кнопки, меню, вкладки и режимы теперь издают короткие звуки. Настроить или выключить их можно в общих настройках.</li>
        <li><b>Режим «Вращать»:</b> Треугольники отмечают концы, которые можно повернуть, а шкала показывает, на сколько вы повернули.</li>
        <li><b>Проекты сохраняют вид:</b> Проект теперь сохраняет свои настройки рисования и открывается таким, каким вы его сохранили.</li>
        <li><b>Маски:</b> Стёртые части маски теперь двигаются вместе со своим пересечением, а «Изменить маску» работает в любом режиме.</li>
        <li><b>Дублировать группу:</b> Копия теперь сохраняет уровни, порядок наложения и все свойства слоёв.</li>
        <li><b>Исправления:</b> Концы прядей больше не загибаются назад при сильном влиянии контрольных точек, а тени рядом с масками стали точнее.</li>
    </ul>
    <hr>
    <!-- Finnish -->
    <h2 dir="ltr">Tervetuloa OpenStrandStudio 2.1 -ohjelmaan</h2>
    <p>Tämä asentaa OpenStrandStudion tietokoneellesi. Sinut opastetaan asennuksen vaiheiden läpi.</p>
    <p>Mitä uutta versiossa 2.1:</p>
    <ul>
        <li><b>Kerrokset:</b> Uusi kerros -painikkeella säikeet sijoitetaan kerroksiin. Maski ei koskaan leikkaa ylemmän kerroksen säiettä. Asetusten uusi Kerrokset ja maskit -sivu näyttää, milloin kerros tarvitaan.</li>
        <li><b>Kiristä ryhmä:</b> Kiristä ryhmän säikeet kuin oikea solmu. Jokainen risteys säilyttää sen, mikä on päällä ja mikä alla.</li>
        <li><b>Laajempi esimerkkisivu:</b> 139 kuviota kuvineen, ja ne löytyvät millä tahansa nimellään. Monessa solmussa on mukana sitomisen vaiheet.</li>
        <li><b>Välilehdet:</b> Välilehdet mahtuvat nyt palkkiin, vierivät kun niitä on paljon, ja niiden järjestystä voi muuttaa vetämällä. Useita välilehtiä voi tallentaa yhdessä samaan tiedostoon.</li>
        <li><b>OpenStrand-agentti:</b> Kuvaile kuvio, niin agentti piirtää sen puolestasi tai piirtää solmun vaihe vaiheelta. Valitse malli ja lisää avaimesi asetuksissa, kohdassa Mallit.</li>
        <li><b>Käyttöliittymän äänet:</b> Painikkeet, valikot, välilehdet ja tilat soittavat nyt lyhyitä ääniä. Säädä tai mykistä ne Yleisissä asetuksissa.</li>
        <li><b>Kierrä-tila:</b> Kolmiot merkitsevät päät, joita voit kiertää, ja asteikko näyttää, kuinka paljon olet kiertänyt.</li>
        <li><b>Projektit säilyttävät ulkoasunsa:</b> Projekti tallentaa nyt piirtoasetuksensa ja aukeaa sellaisena kuin sen tallensit.</li>
        <li><b>Maskit:</b> Maskista pyyhityt kohdat liikkuvat nyt risteyksensä mukana, ja Muokkaa maskia toimii kaikissa tiloissa.</li>
        <li><b>Monista ryhmä:</b> Kopio säilyttää nyt kerroksensa, pinoamisjärjestyksen ja kaikki tasojen ominaisuudet.</li>
        <li><b>Korjaukset:</b> Säikeiden päät eivät enää taitu takaisin, kun ohjauspisteen vaikutus on suuri, ja varjot maskien vieressä ovat tarkempia.</li>
    </ul>
    <hr>
    <!-- Swedish -->
    <h2 dir="ltr">Välkommen till OpenStrandStudio 2.1</h2>
    <p>Detta installerar OpenStrandStudio på din dator. Du guidas genom stegen som behövs för att installera programmet.</p>
    <p>Nyheter i version 2.1:</p>
    <ul>
        <li><b>Nivåer:</b> Med Ny nivå lägger du strängar på nivåer. En mask skär aldrig en sträng på en högre nivå. Den nya sidan Nivåer och masker i Inställningar visar när du behöver en.</li>
        <li><b>Sträck gruppen:</b> Dra åt en grupps strängar som en riktig knut. Varje korsning behåller vad som ligger över och under.</li>
        <li><b>Större exempelsida:</b> 139 mönster med bild, som du hittar under vilket av deras namn som helst. Många knutar har med stegen för att knyta dem.</li>
        <li><b>Flikar:</b> Flikarna får nu plats i fältet, rullar när de är många och kan dras till en ny ordning. Flera flikar kan sparas tillsammans i en fil.</li>
        <li><b>OpenStrand-agenten:</b> Beskriv ett mönster så ritar agenten det åt dig, eller ritar en knut steg för steg. Välj en modell och lägg till din nyckel i Inställningar, under Modeller.</li>
        <li><b>Gränssnittsljud:</b> Knappar, menyer, flikar och lägen spelar nu korta ljud. Ändra eller stäng av dem i Allmänna inställningar.</li>
        <li><b>Läget Rotera:</b> Trianglar markerar ändarna du kan rotera, och en skala visar hur långt du har vridit.</li>
        <li><b>Projekt behåller sitt utseende:</b> Ett projekt sparar nu sina ritinställningar och öppnas som du sparade det.</li>
        <li><b>Masker:</b> Raderade delar av en mask följer nu med sin korsning, och Redigera mask fungerar i alla lägen.</li>
        <li><b>Duplicera grupp:</b> Kopian behåller nu sina nivåer, staplingsordningen och alla lagrens egenskaper.</li>
        <li><b>Åtgärdade fel:</b> Strängändar viker sig inte längre tillbaka vid högt inflytande för kontrollpunkterna, och skuggor intill masker är mer exakta.</li>
    </ul>
    <hr>
    <!-- Japanese -->
    <h2 dir="ltr">OpenStrandStudio 2.1 へようこそ</h2>
    <p>このプログラムは OpenStrandStudio をお使いのコンピューターにインストールします。インストールに必要な手順を順に案内します。</p>
    <p>バージョン 2.1 の新機能:</p>
    <ul>
        <li><b>レベル:</b> 「新しいレベル」でストランドをレベルに分けられます。マスクが上のレベルのストランドを切ることはありません。設定の新しい「レベルとマスク」ページで、レベルが必要な場面を説明しています。</li>
        <li><b>グループを引き締める:</b> グループのストランドを本物の結び目のように引き締めます。どの交差も上下の順番を保ちます。</li>
        <li><b>サンプルページの拡充:</b> 画像付きの 139 のデザインを、どの呼び名でも検索できます。多くの結び目には結び方の手順も付いています。</li>
        <li><b>タブ:</b> タブがバーに収まり、多いときはスクロールでき、ドラッグで並べ替えられます。複数のタブを 1 つのファイルにまとめて保存できます。</li>
        <li><b>OpenStrand エージェント:</b> デザインを説明すると、エージェントが描いてくれます。結び目を手順ごとに描くこともできます。設定の「モデル」でモデルを選び、キーを追加してください。</li>
        <li><b>インターフェース音:</b> ボタン、メニュー、タブ、モードで短い音が鳴るようになりました。一般設定で変更やオフができます。</li>
        <li><b>回転モード:</b> 回転できる端に三角形が表示され、ダイヤルで回した角度がわかります。</li>
        <li><b>見た目を保つプロジェクト:</b> プロジェクトに描画設定が保存され、保存したときと同じ見た目で開きます。</li>
        <li><b>マスク:</b> マスクの消した部分が交差と一緒に動くようになり、「マスクを編集」がどのモードでも使えます。</li>
        <li><b>グループを複製:</b> コピーがレベル、重ね順、すべてのレイヤーのプロパティを保つようになりました。</li>
        <li><b>修正:</b> 制御点の影響を強くしてもストランドの端が折り返さなくなり、マスク付近の影がより正確になりました。</li>
    </ul>
</body>
</html>
EOF

# Build component package
echo "Building component package..."
pkgbuild \
    --root "$SRC_DIR/dist/OpenStrandStudio.app" \
    --install-location "/Applications/OpenStrandStudio.app" \
    --scripts "$SCRIPTS_DIR" \
    --identifier "$IDENTIFIER" \
    --version "$VERSION" \
    "$WORKING_DIR/OpenStrandStudio.pkg"

if [ ! -f "$WORKING_DIR/OpenStrandStudio.pkg" ]; then
    echo "Error: Failed to create component package"
    exit 1
fi

# Build product package
echo "Building product package..."
productbuild \
    --distribution "$WORKING_DIR/Distribution.xml" \
    --resources "$RESOURCES_DIR" \
    --package-path "$WORKING_DIR" \
    "$PKG_PATH"

if [ ! -f "$PKG_PATH" ]; then
    echo "Error: Failed to create product package"
    exit 1
fi

# Sign the package (optional - requires Developer ID)
# productbuild --sign "Developer ID Installer: Your Name (XXXXXXXXXX)" "$PKG_PATH" "$PKG_PATH.signed"
# mv "$PKG_PATH.signed" "$PKG_PATH"

# Verify the package
echo "Verifying package..."
pkgutil --check-signature "$PKG_PATH" 2>/dev/null || echo "Package is unsigned (normal for development)"

# Clean up
rm -rf "$WORKING_DIR"

echo "Package created successfully at: $PKG_PATH"
echo "Version: $VERSION"
echo "Publisher: $PUBLISHER"

# Test the installer
echo "To test the installer, run:"
echo "sudo installer -pkg \"$PKG_PATH\" -target /"

# Open the installer_output directory
open "$(dirname "$PKG_PATH")"
