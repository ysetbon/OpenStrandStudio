import os
import sys
import logging
import json
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QPushButton, QHBoxLayout, QVBoxLayout,
    QSplitter, QFileDialog, QScrollArea, QMessageBox
)
from PyQt5.QtCore import Qt, QMargins, QSize, pyqtSlot, pyqtSignal, QTimer, QEvent
from PyQt5.QtGui import QIcon, QFont, QImage, QPainter, QColor, QKeySequence
from PyQt5.QtWidgets import QShortcut
from PyQt5.QtWidgets import QApplication
from PyQt5.QtWidgets import QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox, QComboBox
from layer_state_manager import LayerStateManager
from PyQt5.QtWidgets import (QMainWindow, QWidget, QPushButton, QHBoxLayout, QVBoxLayout,
                             QSplitter, QFileDialog, QSpacerItem, QSizePolicy,
                             QDialog, QTextEdit)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QIcon, QFont
from strand_drawing_canvas import StrandDrawingCanvas
from layer_panel import LayerPanel
from attached_strand import AttachedStrand
from masked_strand import MaskedStrand
from save_load_manager import save_strands, load_strands, apply_loaded_strands, serialize_project_state
import agent_settings
from agent_bridge import AppBridge
from agent_panel import AgentButton, AgentPanel
from project_settings import capture_project_settings, read_project_settings, apply_project_settings
from tab_session_file import is_session_file, write_json, write_then_replace
from mask_mode import MaskMode
from group_layers import GroupLayerManager, StrandAngleEditDialog
from settings_dialog import SettingsDialog
import sound_manager
from translations import translations
from dialog_lifetime import exec_and_free
from PyQt5.QtWidgets import (QMainWindow, QWidget, QPushButton, QHBoxLayout, QVBoxLayout,
                             QSplitter, QFileDialog, QSpacerItem, QSizePolicy)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QIcon, QFont
from PyQt5.QtWidgets import (
    # ... existing imports ...
    QLabel
)
from PyQt5.QtCore import QPointF


def tab_switch_keys(platform=None):
    """The keys that switch to the next and the previous tab, as Qt key sequences.

    Qt reads "Ctrl" as Command on macOS, and macOS keeps Command+Tab for switching
    apps, so on a Mac the Control key itself ("Meta" to Qt) switches tabs too, as it
    does in Safari and Chrome. Shift+Tab arrives as Backtab on some platforms, so
    both spellings are bound."""
    platform = sys.platform if platform is None else platform
    next_keys = ("Ctrl+Tab",)
    previous_keys = ("Ctrl+Shift+Tab", "Ctrl+Shift+Backtab")
    if platform == 'darwin':
        next_keys += ("Meta+Tab",)
        previous_keys += ("Meta+Shift+Tab", "Meta+Shift+Backtab")
    return next_keys, previous_keys

# main_window.py

class MainWindow(QMainWindow):
    language_changed = pyqtSignal()
    theme_changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.language_code = 'en'  # Default language
        self.current_theme = 'default'  # Default theme

        pass

        # Initialize components
        self.layer_state_manager = LayerStateManager()
        pass

        self.canvas = StrandDrawingCanvas(parent=self)  # Pass self as parent
        self.canvas.parent_window = self  # Explicitly set the parent window reference
        self.layer_panel = LayerPanel(self.canvas, parent=self)  # Pass self as parent

        # Use the GroupLayerManager from layer_panel
        self.group_layer_manager = self.layer_panel.group_layer_manager

        # Set the group_layer_manager in the canvas
        self.canvas.group_layer_manager = self.group_layer_manager

        pass

        # Create settings dialog
        # Pass the undo_redo_manager and layer_panel for refresh functionality
        undo_manager = self.layer_panel.undo_redo_manager if hasattr(self.layer_panel, 'undo_redo_manager') else None
        self.settings_dialog = SettingsDialog(parent=self, canvas=self.canvas, undo_redo_manager=undo_manager, layer_panel=self.layer_panel)

        # Initialize translations for all widgets
        self.layer_panel.update_translations()

        # Proceed with the rest of your setup
        self.setup_ui()
        self.setup_connections()
        # Tabs feature: create the manager + floating edge now that the canvas
        # and layer panel exist (must be before load_settings_from_file -> apply_theme).
        self.setup_tabs_feature()
        self.current_mode = None
        self.previous_mode = None
        self.set_attach_mode()
        self.selected_strand = None

        # Connect signals
        self.language_changed.connect(self.update_translations)
        self.theme_changed.connect(self.apply_theme_to_widgets)

        # Window will be shown and maximized from main.py
        # self.showMaximized()

        # Load user settings from file
        self.load_settings_from_file()

        # Group column collapse: persist every toggle, and give it a shortcut.
        if hasattr(self.layer_panel, 'group_panel_collapsed_changed'):
            self.layer_panel.group_panel_collapsed_changed.connect(self._save_group_panel_rail)
            self.group_panel_shortcut = QShortcut(QKeySequence("Ctrl+G"), self)
            # Window context: live whenever the main window is active, and
            # silent while a modal dialog (Create Group's name prompt, the
            # settings dialog) has taken over.
            self.group_panel_shortcut.setContext(Qt.WindowShortcut)
            self.group_panel_shortcut.activated.connect(self.layer_panel.toggle_group_panel)

        # Ctrl+J shows and hides the agent, like the agent button.
        self.agent_shortcut = QShortcut(QKeySequence("Ctrl+J"), self)
        self.agent_shortcut.setContext(Qt.WindowShortcut)
        self.agent_shortcut.activated.connect(self.toggle_agent)

        # Ctrl+Shift+E opens Advanced Export (Cmd+Shift+E on a Mac).
        self.advanced_export_shortcut = QShortcut(QKeySequence("Ctrl+Shift+E"), self)
        self.advanced_export_shortcut.setContext(Qt.WindowShortcut)
        self.advanced_export_shortcut.activated.connect(self.open_advanced_export)
        # Log initial state
        self.layer_state_manager.save_initial_state()
        self.layer_state_manager.log_layer_state()

        # Set up connections for LayerStateManager
        self.layer_state_manager.canvas = self.canvas
        self.layer_state_manager.layer_panel = self.layer_panel
        self.canvas.layer_state_manager = self.layer_state_manager

        pass

        # Connect signals
        self.canvas.strand_created.connect(self.layer_state_manager.on_strand_created_in_layer_manager)
        self.canvas.strand_deleted.connect(self.layer_state_manager.on_strand_deleted_in_layer_manager)
        self.canvas.masked_layer_created.connect(self.layer_state_manager.on_masked_layer_created_in_layer_manager)
        pass

        pass

        # Install global event filter so we can intercept Space before any child widget sees it
        app = QApplication.instance()
        if app:
            app.installEventFilter(self)
            self._install_sounds()

        # Connection will be handled in setup_connections

    def _install_sounds(self):
        """UI sounds: one app-wide filter plays each control family's sound."""
        toolbar_cues = {
            self.load_button: 'toolbar_action',
            self.settings_button: 'toolbar_settings',
            self.agent_button: 'agent_panel_{state}',
            self.save_image_button: 'toolbar_image',
            self.advanced_export_button: 'toolbar_image',
            self.toggle_shadow_button: 'toggle_shadow_{state}',
            self.tabs_button: 'toggle_tabs_{state}',
            self.layer_state_button: 'layer_state_{state}',
            self.toggle_control_points_button: 'toggle_points_{state}',
        }
        for button, cue in toolbar_cues.items():
            sound_manager.set_cue(button, cue)
        # Hover: one sound per area of the window, all from the same faint tick
        for button in (self.view_button, self.select_strand_button, self.attach_button,
                       self.move_button, self.rotate_button, self.angle_adjust_button,
                       self.toggle_grid_button, self.toggle_control_points_button,
                       self.toggle_shadow_button, self.tabs_button, self.layer_state_button,
                       self.save_button, self.load_button, self.save_image_button,
                       self.advanced_export_button,
                       self.settings_button, self.agent_button):
            sound_manager.set_hover_cue(button, 'hover_toolbar')
        panel = self.layer_panel
        for area in (panel.top_header, panel.zoom_panel, panel.refresh_panel):
            sound_manager.set_hover_area(area, 'hover_panel_top')
        sound_manager.set_hover_area(panel.delete_strand_button.parentWidget(), 'hover_panel_bottom')
        sound_manager.set_hover_area(panel.right_panel, 'hover_group')
        # The AI prompt bar's buttons have their own hover (without it they fall back to the toolbar's)
        sound_manager.set_hover_area(self.agent_panel, 'hover_agent')
        # ...and their own clicks, from the same wooden bead
        agent = self.agent_panel
        for button in (agent.attach_button, agent.new_button, agent.mode_button, agent.mode_key):
            sound_manager.set_cue(button, 'agent_click')
        sound_manager.set_cue(agent.send_button, 'agent_send')
        sound_manager.set_cue(agent.use_canvas_check, 'agent_toggle_{state}')
        for menu in (agent.provider_menu, agent.model_menu, agent.effort_menu):
            menu.setProperty('soundOpen', 'agent_menu_open')
            menu.setProperty('soundPick', 'agent_click')
        # Mode buttons work out their own sound, so leaving View, Select or Attach can play
        # that mode's off sound first
        mode_cues = {
            self.view_button: 'mode_view',
            self.select_strand_button: 'mode_select',
            self.attach_button: 'mode_attach',
            self.move_button: 'mode_move',
            self.rotate_button: 'mode_rotate',
            self.angle_adjust_button: 'mode_angle',
        }
        # one timer, so a quick second mode click replaces the first click's pending sound
        self._mode_cue_timer = QTimer(self)
        self._mode_cue_timer.setSingleShot(True)
        self._mode_cue_timer.timeout.connect(lambda: sound_manager.play(self._pending_mode_cue))
        self._pending_mode_cue = None
        for button, cue in mode_cues.items():
            button.pressed.connect(self._remember_mode_for_sound)
            sound_manager.set_cue_resolver(button, lambda cue=cue: self._play_mode_sound(cue))
        # Settings checkboxes are the green toggles
        self.sound_filter = sound_manager.install(
            self, green_windows=(SettingsDialog,), dialog_hover={SettingsDialog: 'hover_settings'})

    # Modes whose toolbar button has an off sound, played when another mode button is clicked
    MODE_OFF_CUES = {'view': 'mode_view_off', 'select': 'mode_select_off', 'attach': 'mode_attach_off'}
    MODE_ON_CUES = {'view': 'mode_view', 'select': 'mode_select', 'attach': 'mode_attach',
                    'move': 'mode_move', 'rotate': 'mode_rotate', 'angle_adjust': 'mode_angle'}
    MODE_OFF_GAP_MS = 70

    def _remember_mode_for_sound(self):
        self._mode_before_click = self.current_mode

    def _play_mode_sound(self, cue):
        """A mode button was clicked: the mode being left plays its off sound, then the new one its on sound.

        Runs once the click has been handled, so current_mode is the mode the click produced: Angle
        Adjust with no strand selected stays in, or falls back to, another mode, which then plays.
        With a strand selected, Angle Adjust's dialog is open at this point and its mode only
        switches when the dialog closes, so a checked Angle Adjust button counts as entering it.
        A click that leaves the mode unchanged plays only the button's own sound."""
        before = getattr(self, '_mode_before_click', None)
        self._mode_before_click = None
        self._mode_cue_timer.stop()
        after = self.current_mode
        if after == before and cue == 'mode_angle' and self.angle_adjust_button.isChecked():
            after = 'angle_adjust'
        if after != before:
            cue = self.MODE_ON_CUES.get(after, cue)
        off = self.MODE_OFF_CUES.get(before) if after != before else None
        if off:
            sound_manager.play(off)
            self._pending_mode_cue = cue
            self._mode_cue_timer.start(self.MODE_OFF_GAP_MS)
        else:
            sound_manager.play(cue)

    def showEvent(self, event):
        """Override showEvent to ensure proper window state"""
        super().showEvent(event)
        
        # Only do initial positioning if this is the first time the window is shown
        # (not during restore from minimize)
        if not hasattr(self, '_initial_show_completed'):
            pass
            
            # Check if window has already been assigned to a specific screen by main.py
            if hasattr(self, 'windowHandle') and self.windowHandle() and self.windowHandle().screen():
                # Window already has a screen assignment - respect it
                current_screen = self.windowHandle().screen()
                screen_size = current_screen.availableGeometry()
                pass
            else:
                # Fallback to primary screen if no assignment
                screen = QApplication.primaryScreen()
                screen_size = screen.availableGeometry()
                pass
            
            # Set window to use almost all available space
            self.setGeometry(screen_size)
            
            # Then maximize
            self.setWindowState(Qt.WindowMaximized)
            
            # Mark that initial show is complete
            self._initial_show_completed = True
            pass
        else:
            pass
        
        # Ensure splitter sizes are properly set after the window is fully shown
        # Use QTimer to defer this slightly so all widgets are fully laid out
        QTimer.singleShot(100, self.set_initial_splitter_sizes)

    # Add the update_translations method here
    def update_translations(self):
        _ = translations[self.language_code]
        self.setWindowTitle(_['main_window_title'])

        # Update button texts
        self.view_button.setText(_['view_mode'])
        self.attach_button.setText(_['attach_mode'])
        self.move_button.setText(_['move_mode'])
        self.rotate_button.setText(_['rotate_mode'])
        self.toggle_grid_button.setText(_['toggle_grid'])
        self.angle_adjust_button.setText(_['angle_adjust_mode'])
        self.select_strand_button.setText(_['select_mode'])
        self.save_button.setText(_['save'])
        self.load_button.setText(_['load'])
        self.save_image_button.setText(_['save_image'])
        self._retranslate_advanced_export()
        self.layer_state_button.setText(_['layer_state'])
        self.toggle_control_points_button.setText(_['toggle_control_points'])
        self.toggle_shadow_button.setText(_['toggle_shadow'])
        if hasattr(self, 'tabs_button'):
            self.tabs_button.setText(_['tabs'])
            self.tabs_button.setToolTip(_['tabs'])

        # Update settings button tooltip or text
        self.settings_button.setToolTip(_['settings'])
        if hasattr(self, 'agent_panel'):
            self.agent_panel.retranslate(self.language_code)
        self.layer_state_manager = LayerStateManager()
        self.layer_state_manager.set_canvas(self.canvas)
        self.layer_state_manager.set_layer_panel(self.layer_panel)
        # Update other UI components
        if hasattr(self.layer_panel, 'update_translations'):
            self.layer_panel.update_translations()
        if hasattr(self.canvas, 'update_translations'):
            self.canvas.update_translations()
        if self.settings_dialog.isVisible():
            self.settings_dialog.update_translations()

    # Ensure other methods like apply_theme_to_widgets are also defined
    def apply_theme_to_widgets(self, theme_name):
        # Apply theme to child widgets
        self.canvas.set_theme(theme_name)
        self.layer_panel.set_theme(theme_name)
        # Apply theme to other widgets if necessary
    def load_settings_from_file(self):
        # Use the AppData directory
        from PyQt5.QtGui import QColor

        app_name = "OpenStrandStudio"  # No space - consistent folder name
        if sys.platform.startswith('darwin'):  # macOS
            program_data_dir = os.path.expanduser('~/Library/Application Support')
        else:  # Windows
            program_data_dir = os.environ.get('APPDATA', '')
        pass
        settings_dir = os.path.join(program_data_dir, app_name)
        pass
        file_path = os.path.join(settings_dir, 'user_settings.txt')
        pass

        theme_name = 'default'
        language_code = 'en'
        tab_edge_position = None
        group_panel_rail = False
        # Note: Shadow color is now handled in main.py, not here

        if os.path.exists(file_path):
            try:
                with open(file_path, 'r') as file:
                    for line in file:
                        if line.startswith('Theme:'):
                            theme_name = line.strip().split(':', 1)[1].strip()
                        elif line.startswith('Language:'):
                            language_code = line.strip().split(':', 1)[1].strip()
                        elif line.startswith('TabEdgePosition:'):
                            tab_edge_position = line.strip().split(':', 1)[1].strip()
                        elif line.startswith('GroupPanelRail:'):
                            value = line.strip().split(':', 1)[1].strip().lower()
                            group_panel_rail = value in ('true', '1', 'yes')
                        # Note: ShadowColor handling removed from here
            except Exception as e:
                pass
        else:
            pass

        # Apply the theme and language
        self.apply_theme(theme_name)
        self.set_language(language_code)

        # Restore the tab edge position saved on last exit (default bottom-center).
        if tab_edge_position and hasattr(self, 'tab_edge'):
            self.tab_edge.apply_position_setting(tab_edge_position)

        # Restore the group column's collapsed (icon rail) state.
        if hasattr(self.layer_panel, 'set_group_panel_collapsed'):
            self.layer_panel.set_group_panel_collapsed(group_panel_rail, animate=False)
        
        # Note: Shadow color application removed from here

    def setup_ui(self):
        pass

        # Determine the base path to resources
        if getattr(sys, 'frozen', False):
            # If the application is frozen (running as an executable)
            base_path = sys._MEIPASS
        else:
            # If running from source
            base_path = os.path.dirname(os.path.abspath(__file__))

        # Set the window icon (shown top-left in the title bar). Prefer the
        # multi-resolution .ico and fall back to the PNG if it is missing.
        for icon_name in ('box_stitch.ico', 'box_stitch.png'):
            icon_path = os.path.join(base_path, icon_name)
            if os.path.exists(icon_path):
                window_icon = QIcon(icon_path)
                if not window_icon.isNull():
                    self.setWindowIcon(window_icon)
                    break

        # Create central widget and main layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        # Smaller bottom margin so the layer panel's bottom buttons sit lower.
        # The top keeps the platform default, so the toolbar (State) and the
        # Create Group button do not move.
        margins = main_layout.contentsMargins()
        main_layout.setContentsMargins(margins.left(), margins.top(), margins.right(), 4)

        # Create the horizontal layout for buttons (proportional sizing)
        button_layout = QHBoxLayout()
        button_layout.setSpacing(self.TOOLBAR_SPACING)
        # 1 px above and below: a 40 px row leaves 38 px, room for the assistant button's
        # full height with its hover ring, so Qt can centre it on the same line as Tabs, State
        # and Settings (a button taller than its row is pinned to the top and sits low).
        button_layout.setContentsMargins(4, 1, 4, 1)
        # Kept so compact screens can tighten the gaps (see _apply_layer_panel_compact_width)
        self.toolbar_button_layout = button_layout
        # No alignment set - buttons will stretch proportionally

        # Create buttons (keep original labels)
        self.view_button = QPushButton("View")
        self.attach_button = QPushButton("Attach Mode")
        self.move_button = QPushButton("Move Mode")
        self.rotate_button = QPushButton("Rotate Mode")
        self.toggle_grid_button = QPushButton("Toggle Grid")
        self.angle_adjust_button = QPushButton("Angle Adjust Mode")
        self.save_button = QPushButton("Save")
        self.load_button = QPushButton("Load")
        self.save_image_button = QPushButton("Save as Image")
        # Advanced Export (batch PNG, SVG, PDF): beside Save as Image, which
        # keeps working as before.
        self.advanced_export_button = QPushButton("Export…")
        self.select_strand_button = QPushButton("Select Strand")
        # Masks are made from the layer panel's Masks tab (New Mask), so the
        # toolbar has no Mask Mode button.

        # Set all buttons to expand proportionally with a maximum width
        for btn in [self.view_button, self.attach_button, self.move_button, self.rotate_button,
                    self.toggle_grid_button, self.angle_adjust_button, self.save_button,
                    self.load_button, self.save_image_button, self.advanced_export_button,
                    self.select_strand_button]:
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.setMaximumWidth(90)

        # Create the settings button
        self.settings_button = QPushButton()
        self.settings_button.setFixedSize(32, 32)
        self.settings_button.setObjectName("settingsButton")  # Assign an object name for stylesheet targeting
        # self.attach_button.setMinimumWidth(190)  # Removed to allow dynamic resizing

        # Set the gear icon or fallback to Unicode character if the image is not found
        gear_icon_path = os.path.join(base_path, 'settings_icon.png')
        pass

        if os.path.exists(gear_icon_path):
            pass
            self.settings_button.setIcon(QIcon(gear_icon_path))
            self.settings_button.setIconSize(QSize(24, 24))
        else:
            pass
            self.settings_button.setText('⚙')
            self.settings_button.setFont(QFont('Segoe UI Symbol', 16))  # Adjust font if necessary

        # Style the settings button to have a transparent background
        self.settings_button.setStyleSheet("""
            QPushButton#settingsButton {
                background-color: rgba(150, 150, 150, 255);
                border: none;
                border-radius: 18px;
            }
            QPushButton#settingsButton:hover {
                background-color: rgba(200, 200, 200, 50);
            }
        """)

        # Create the toggle control points button
        self.toggle_control_points_button = QPushButton("Toggle Control Points")
        self.toggle_control_points_button.setCheckable(True)
        self.toggle_control_points_button.setChecked(True)  # Start with button pressed (points visible)
        self.toggle_control_points_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.toggle_control_points_button.setMaximumWidth(90)

        # Create the toggle shadow button
        self.toggle_shadow_button = QPushButton("Toggle Shadow")
        self.toggle_shadow_button.setCheckable(True)
        self.toggle_shadow_button.setChecked(False)  # Shadow is disabled by default
        self.toggle_shadow_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.toggle_shadow_button.setMaximumWidth(90)

        # Create the Tabs button (visibility toggle for the floating tab edge).
        # It is NOT a drawing mode and is not part of mode switching.
        self.tabs_button = QPushButton("Tabs")
        self.tabs_button.setCheckable(True)
        self.tabs_button.setChecked(False)
        self.tabs_button.setToolTip("Show/hide tabs")
        self.tabs_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.tabs_button.setMaximumWidth(90)
        self.tabs_button.setFixedHeight(32)

        # Add buttons without stretch factor to prevent large gaps
        button_layout.addWidget(self.view_button)
        button_layout.addWidget(self.select_strand_button)
        button_layout.addWidget(self.attach_button)
        button_layout.addWidget(self.move_button)
        button_layout.addWidget(self.rotate_button)
        button_layout.addWidget(self.toggle_grid_button)
        button_layout.addWidget(self.angle_adjust_button)
        button_layout.addWidget(self.save_button)
        button_layout.addWidget(self.load_button)
        button_layout.addWidget(self.save_image_button)
        button_layout.addWidget(self.advanced_export_button)
        button_layout.addWidget(self.toggle_control_points_button)
        button_layout.addWidget(self.toggle_shadow_button)
        button_layout.addWidget(self.tabs_button)

        # Add stretch to separate main buttons from right-side buttons
        button_layout.addStretch()

        # Layer state button (also proportional)
        self.layer_state_button = QPushButton("Layer State")
        self.layer_state_button.setCheckable(True)
        self.layer_state_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.layer_state_button.setMaximumWidth(90)
        self.layer_state_button.clicked.connect(self.show_layer_state_log)
        button_layout.addWidget(self.layer_state_button)

        # The agent: a button next to Settings shows and hides the agent, which
        # floats over the bottom of the canvas so the drawing never moves.
        self.agent_panel = AgentPanel(self, self.canvas, self.language_code)
        self.agent_panel.design_ready.connect(self.open_agent_design)
        # The agent's app tools run here, with the app's own code (src/agent_bridge/).
        self.agent_panel.bridge = AppBridge(self, self.agent_panel)
        self.agent_button = AgentButton(self.agent_panel)
        self.agent_button.setVisible(agent_settings.agent_on())  # gone while the agent is turned off
        button_layout.addWidget(self.agent_button, 0)

        # Settings button (fixed size, no stretch)
        button_layout.addWidget(self.settings_button, 0)

        # Set up the splitter and layouts
        self.splitter = QSplitter(Qt.Horizontal)

        self.left_widget = QWidget()  # store as instance variable
        left_layout = QVBoxLayout(self.left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)

        # Button container: one row of buttons, or two when the window is too
        # narrow to show every label on one row (see _apply_toolbar_rows).
        # The second row's layout starts empty and shares the first row's
        # margins and spacing.
        button_container = QWidget()
        rows_layout = QVBoxLayout(button_container)
        rows_layout.setContentsMargins(0, 0, 0, 0)
        rows_layout.setSpacing(0)
        rows_layout.addLayout(button_layout)
        self.toolbar_button_layout_2 = QHBoxLayout()
        self.toolbar_button_layout_2.setSpacing(button_layout.spacing())
        self.toolbar_button_layout_2.setContentsMargins(button_layout.contentsMargins())
        rows_layout.addLayout(self.toolbar_button_layout_2)
        button_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        button_container.setFixedHeight(self.TOOLBAR_ROW_HEIGHT)
        self.toolbar_container = button_container
        self._toolbar_two_rows = False

        left_layout.addWidget(button_container)
        left_layout.addWidget(self.canvas)
        self.splitter.addWidget(self.left_widget)
        self.splitter.addWidget(self.layer_panel)

        # Configure splitter and main layout
        self.splitter.setHandleWidth(1)  # Small but visible width instead of 0
        
        # Apply cross-platform splitter handle styling
        self.splitter.setStyleSheet("""
            QSplitter::handle {
                background-color: transparent;  /* Light gray color */
                border: none;
            }
            QSplitter::handle:horizontal {
                width: 1px;
            }
            QSplitter::handle:vertical {
                height: 1px;
            }
        """)
        
        main_layout.addWidget(self.splitter)
        
        # Set minimum widths and enforce them using size policies
        self.left_widget.setMinimumWidth(300)
        self.left_widget.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Expanding)
        self.layer_panel.setMinimumWidth(self.layer_panel_full_min_width())
        self.layer_panel.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Expanding)

        # Set splitter stretch factors properly - left widget (index 0) gets more stretch, right panel (index 1) is fixed
        self.splitter.setStretchFactor(0, 1)  # Left widget can stretch
        self.splitter.setStretchFactor(1, 0)  # Right panel (layer panel) doesn't stretch
        # Dragging the handle past a child's minimum must stop there, not
        # collapse the child to nothing: the layer panel's floor is exactly
        # what its layer buttons need (see layer_panel_full_min_width).
        self.splitter.setChildrenCollapsible(False)


        # After creating the buttons, set their size policy
        buttons = [
            self.attach_button,
            self.move_button,
            self.rotate_button,
            self.toggle_grid_button,
            self.angle_adjust_button,
            self.save_button,
            self.load_button,
            self.save_image_button,
            self.advanced_export_button,
            self.select_strand_button,
            self.toggle_control_points_button,
            self.toggle_shadow_button
        ]
        
        for button in buttons:
            # Change size policy to Expanding so buttons fill available space up to max width
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            button.setFixedHeight(32)  # Maintain consistent height
            # Removed the fixed minimum width for all buttons here:
            # button.setMinimumWidth(100)
        
        # Apply button styles
        self.setup_button_styles()
        self.apply_tabs_button_style()
        pass

    def apply_tabs_button_style(self):
        """Style the Tabs toolbar button (#a34d92). Black bold text, same shape
        as the other checkable toolbar buttons. Never uses yellow."""
        tabs_button_style = """
            QPushButton {{
                background-color: {bg_color};
                color: black;
                font-weight: bold;
                font-size: 14px;
                border: 0px solid black;
                border-radius: 6px;
                height: 35px;
                padding: 0px 5px;
            }}
            QPushButton:hover {{
                background-color: {hover_color};
            }}
            QPushButton:pressed {{
                background-color: {pressed_color};
                margin: 1px 1px;
            }}
            /* Same box in every state; see setup_button_styles. */
            QPushButton:checked {{
                background-color: {hover_color};
                border: 4px solid black;
                border-radius: 6px;
                padding: 0px 1px;
            }}
            QPushButton:checked:pressed {{
                background-color: {pressed_color};
                padding: 0px 1px;
                margin: 2px 2px;
                border: 4px solid #2C2C2C;
            }}
        """
        self.tabs_button.setStyleSheet(tabs_button_style.format(
            bg_color="#a34d92",
            hover_color="#b85baa",
            pressed_color="#833a75",
        ))

    def setup_tabs_feature(self):
        """Create the TabManager and the floating DraggableTabEdge over the canvas."""
        from tab_manager import TabManager
        from tab_bar_widget import DraggableTabEdge

        self.tab_manager = TabManager(self)
        self.tab_edge = DraggableTabEdge(self.canvas, self.tab_manager)
        self.tab_edge.hide()

        # Dirty tracking: any saved undo state on the live canvas marks the
        # active tab dirty (ignored internally while switching/restoring tabs).
        undo_mgr = getattr(self.layer_panel, 'undo_redo_manager', None)
        if undo_mgr is not None:
            undo_mgr.state_saved.connect(self.tab_manager.mark_active_dirty)

        # Keyboard: Ctrl+Tab / Ctrl+Shift+Tab switch tabs (Control+Tab on a Mac, see
        # tab_switch_keys), Ctrl+Shift+PgUp / PgDn move the active tab along the bar.
        self.tab_shortcuts = []
        next_keys, previous_keys = tab_switch_keys()
        for keys, handler in (
                (next_keys, lambda: self._tab_shortcut(self.tab_manager.switch_relative, 1, 'tab_switch')),
                (previous_keys,
                 lambda: self._tab_shortcut(self.tab_manager.switch_relative, -1, 'tab_switch')),
                (("Ctrl+Shift+PgUp",), lambda: self._tab_shortcut(self.tab_manager.move_active_tab, -1, 'tab_edge_drop')),
                (("Ctrl+Shift+PgDown",), lambda: self._tab_shortcut(self.tab_manager.move_active_tab, 1, 'tab_edge_drop'))):
            for key in keys:
                shortcut = QShortcut(QKeySequence(key), self)
                shortcut.setContext(Qt.WindowShortcut)
                shortcut.activated.connect(handler)
                self.tab_shortcuts.append(shortcut)

        # Ctrl+S / Ctrl+O (Cmd on macOS) do what the Save and Load buttons do,
        # and nothing while those buttons are disabled (e.g. editing a mask).
        for key, button in (("Ctrl+S", self.save_button), ("Ctrl+O", self.load_button)):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setContext(Qt.WindowShortcut)
            shortcut.activated.connect(lambda button=button: button.isEnabled() and button.click())
            self.tab_shortcuts.append(shortcut)

    def _tab_shortcut(self, action, step, cue):
        """Run a tab shortcut; play its sound only when something changed."""
        if action(step):
            sound_manager.play(cue)

    def toggle_tabs_edge(self):
        """Show/hide the floating tab edge. Pure visibility toggle (not a mode)."""
        if not hasattr(self, 'tab_edge'):
            return
        if self.tab_edge.isVisible():
            self.tab_edge.hide()
            self.tabs_button.setChecked(False)
        else:
            self.tab_edge.show_edge()
            self.tabs_button.setChecked(True)

    # Layer panel sizing. The panel's minimum (and default) width is measured
    # from its contents, see layer_panel_full_min_width(): the fixed-width
    # layer buttons (1_1, 1_2, ...) plus a scrollbar gutter, the inner
    # splitter handle and the 140px group column. Nothing wider, so the user
    # can drag the outer splitter until the panel is exactly as wide as the
    # layer buttons need and no empty space is kept beside them. Narrow
    # screens (e.g. 1280-wide MacBook resolutions) trim the group panel a
    # little further so the toolbar buttons keep enough room (see
    # LayerPanel.set_compact_reduction).
    COMPACT_WINDOW_WIDTH = 1350
    # Gap between toolbar buttons. With 16 buttons there are 15 gaps, so each
    # pixel here costs 15px of label room. The spacing is chosen from the
    # space actually left over (see _apply_toolbar_spacing) rather than from
    # the window width: German and Spanish labels need the tight end, English
    # never does, and measuring at runtime means macOS — where the same string
    # renders wider — tightens on its own instead of clipping.
    TOOLBAR_SPACING = 10
    COMPACT_TOOLBAR_SPACING = 2
    # Height of one toolbar row; the bar is twice this when it wraps.
    TOOLBAR_ROW_HEIGHT = 40
    # Buttons grow up to this width when the row has room. A label that is
    # naturally wider (long translations, wide fonts) raises its own cap so
    # it is never squeezed (see _apply_toolbar_rows).
    TOOLBAR_BUTTON_MAX_WIDTH = 90
    # When one row cannot fit every label, the buttons from this index on
    # (Save onward) move to a second row together with State and settings.
    TOOLBAR_SECOND_ROW_FROM = 8
    # Floor for the layer panel on compact screens: the layer list's 170px
    # (buttons, 7px on each side for a level's frame, scrollbar gutter) plus
    # enough for the group panel's "Create Group" button, whose longest
    # translations need ~117px. The few px of headroom matter on macOS,
    # where the same string measures wider.
    COMPACT_LAYER_PANEL_FLOOR = 298

    def layer_panel_full_min_width(self):
        """Narrowest the layer panel can be with the group column expanded,
        measured from the layer panel's widgets (see
        LayerPanel.full_minimum_width)."""
        return self.layer_panel.full_minimum_width()

    def _apply_layer_panel_compact_width(self, force=False, keep_split=False):
        """Slim the layer panel on narrow windows, restore it on wide ones.

        No-op unless the reduction actually changes, so it is safe to call
        from every resize event; pass force=True to re-apply regardless (the
        layer panel does so when its group column collapses or expands).

        A collapsed group column already frees more width than the compact
        trim would, so while it is collapsed the compact reduction is not
        applied on top: the panel minimum is simply the full minimum less
        the width the column gave up.

        The outer split is normally reset to the panel minimum. With
        keep_split=True the panel instead keeps whatever extra width the
        user dragged it to, shifted by the change in minimum, so a collapse
        hands the canvas exactly the width the column gave up and an expand
        takes exactly that back."""
        compact = self.width() < self.COMPACT_WINDOW_WIDTH
        full_min = self.layer_panel_full_min_width()
        reduction = (
            max(0, full_min - self.COMPACT_LAYER_PANEL_FLOOR)
            if compact
            else 0
        )
        group_reduction = 0
        if hasattr(self.layer_panel, 'group_column_reduction'):
            group_reduction = self.layer_panel.group_column_reduction()
        if group_reduction:
            reduction = 0
        key = (reduction, group_reduction)
        if not force and key == getattr(self, '_active_compact_key', None):
            return
        self._active_compact_key = key
        self._active_compact_reduction = reduction
        old_min = self.layer_panel.minimumWidth()
        new_min = full_min - reduction - group_reduction
        self.layer_panel.setMinimumWidth(new_min)
        if hasattr(self.layer_panel, 'set_compact_reduction'):
            self.layer_panel.set_compact_reduction(reduction)
        # QSplitter keeps its existing allocation when a child's minimum
        # shrinks, so re-apply the outer split or a live resize across the
        # threshold leaves the panel at its old width (toolbar gains nothing).
        if hasattr(self, 'splitter'):
            panel_width = new_min
            if keep_split:
                sizes = self.splitter.sizes()
                if len(sizes) == 2 and sizes[1] > 0:
                    panel_width = max(new_min, sizes[1] + (new_min - old_min))
            self.splitter.setSizes([max(0, self.width() - panel_width), panel_width])

    def _toolbar_row_widgets(self):
        """The toolbar buttons in row order (State and settings last)."""
        return [
            self.view_button, self.select_strand_button,
            self.attach_button, self.move_button, self.rotate_button,
            self.toggle_grid_button, self.angle_adjust_button,
            self.save_button, self.load_button, self.save_image_button,
            self.advanced_export_button,
            self.toggle_control_points_button, self.toggle_shadow_button,
            self.tabs_button, self.layer_state_button, self.agent_button, self.settings_button,
        ]

    def _toolbar_row_end(self):
        """The buttons kept together at the far end of the last row."""
        return [self.layer_state_button, self.agent_button, self.settings_button]

    def _toolbar_single_row_width(self):
        """Width one row needs to show every label at its natural size with
        the tightest gaps."""
        widgets = [w for w in self._toolbar_row_widgets() if not w.isHidden()]
        margins = self.toolbar_button_layout.contentsMargins()
        return (margins.left() + margins.right()
                + sum(w.sizeHint().width() for w in widgets)
                + (len(widgets) - 1) * self.COMPACT_TOOLBAR_SPACING)

    def _apply_toolbar_rows(self):
        """Wrap the toolbar onto two rows when one row cannot fit every label.

        The buttons have an Expanding policy, so a row that is too narrow
        does not overflow: Qt shrinks the buttons below their natural width
        and the centred labels get cut at both ends ("Attach" -> "ttac").
        That happens on any window narrower than the labels need — a
        1366x768 laptop at 125% is 1093 logical px wide — so once the
        natural single-row width no longer fits the canvas column, Save
        onward (with State and settings) move to a second row and the bar
        doubles in height; they move back as soon as one row fits again.

        Also lifts each button's width cap to its natural width, so a label
        wider than the 90px default (long translations, wide fonts) is
        never squeezed by the cap itself."""
        row2 = getattr(self, 'toolbar_button_layout_2', None)
        if row2 is None or not hasattr(self, 'left_widget'):
            return
        widgets = self._toolbar_row_widgets()
        for w in widgets:
            if w.text():
                w.setMaximumWidth(max(self.TOOLBAR_BUTTON_MAX_WIDTH, w.sizeHint().width()))
        two_rows = self._toolbar_single_row_width() > self.left_widget.width()
        if two_rows == self._toolbar_two_rows:
            return
        self._toolbar_two_rows = two_rows
        row1 = self.toolbar_button_layout
        for layout in (row1, row2):
            while layout.count():
                layout.takeAt(0)
        split = self.TOOLBAR_SECOND_ROW_FROM if two_rows else len(widgets)
        first, second = widgets[:split], widgets[split:]
        # Each row keeps the original shape: buttons, a stretch, then State,
        # The agent and the settings button at the far end of the last row.
        end = self._toolbar_row_end()
        for w in first:
            if w not in end:
                row1.addWidget(w)
        row1.addStretch()
        target = row2 if two_rows else row1
        for w in second:
            if w not in end:
                target.addWidget(w)
        if two_rows:
            row2.addStretch()
        # The empty second row takes no height, so one row has the whole bar and the
        # assistant button, the tallest in it, is centred with the rest.
        margins = row1.contentsMargins()
        row2.setContentsMargins(margins if two_rows else QMargins(0, 0, 0, 0))
        for w in end:
            target.addWidget(w, 0)
        self.toolbar_container.setFixedHeight(
            self.TOOLBAR_ROW_HEIGHT * (2 if two_rows else 1))
        self._apply_toolbar_spacing()

    def _apply_toolbar_spacing(self):
        """Give the toolbar gaps whatever room the labels do not need.

        The buttons sit at their natural width and a trailing stretch soaks up
        the surplus, so spacing can be spent freely while there is spare space
        and must be given back once the labels grow — which is what happens
        with the longer German/Spanish translations, on narrow screens, and on
        macOS where the same string measures wider. Deriving it from the
        measured surplus covers all three without a per-case rule. Each row
        of a wrapped toolbar is spaced from its own surplus."""
        if not hasattr(self, 'left_widget'):
            return
        for layout in (getattr(self, 'toolbar_button_layout', None),
                       getattr(self, 'toolbar_button_layout_2', None)):
            if layout is None:
                continue
            gaps = layout.count() - 1
            if gaps <= 0:
                continue
            margins = layout.contentsMargins()
            needed = margins.left() + margins.right()
            for i in range(layout.count()):
                item = layout.itemAt(i)
                widget = item.widget() if item is not None else None
                if widget is not None:
                    needed += widget.sizeHint().width()
            surplus = self.left_widget.width() - needed
            spacing = max(self.COMPACT_TOOLBAR_SPACING,
                          min(self.TOOLBAR_SPACING, surplus // gaps))
            if spacing != layout.spacing():
                layout.setSpacing(spacing)

    def resizeEvent(self, event):
        """Re-evaluate compact sizing when the window crosses the threshold."""
        super().resizeEvent(event)
        if hasattr(self, 'layer_panel'):
            self._apply_layer_panel_compact_width()
        self._apply_toolbar_rows()
        self._apply_toolbar_spacing()

    def set_initial_splitter_sizes(self):
        """
        Set the initial sizes of the splitter to make the layer panel narrower.
        The layer panel is set to its minimum width, and the left widget
        takes the remaining space.
        """
        # Use the minimum width of the layer panel (what the layer buttons and
        # the group column need, or less on narrow screens)
        self._apply_layer_panel_compact_width()
        layer_panel_width = self.layer_panel.minimumWidth()
        total_width = self.width()
        
        # Ensure we have a reasonable total width
        if total_width < layer_panel_width + 300:  # Minimum for left widget
            total_width = layer_panel_width + 800  # Default reasonable size
        
        left_width = total_width - layer_panel_width
        self.splitter.setSizes([left_width, layer_panel_width])
        
        # Force an update to ensure the sizing takes effect
        self.splitter.update()
        if hasattr(self.layer_panel, '_apply_group_panel_alignment'):
            QTimer.singleShot(0, self.layer_panel._apply_group_panel_alignment)
            QTimer.singleShot(140, self.layer_panel._apply_group_panel_alignment)
        
        pass
    def setup_connections(self):
        # Layer panel handle connections
        self.layer_panel.handle.mousePressEvent = self.start_resize
        self.layer_panel.handle.mouseMoveEvent = self.do_resize
        self.layer_panel.handle.mouseReleaseEvent = self.stop_resize

        # Set layer panel for canvas
        self.canvas.set_layer_panel(self.layer_panel)

        # Layer panel connections
        self.layer_panel.new_strand_requested.connect(self.create_new_strand)
        self.layer_panel.strand_selected.connect(lambda idx: self.select_strand(idx, emit_signal=False))
        self.layer_panel.deselect_all_requested.connect(self.canvas.deselect_all_strands)
        self.layer_panel.color_changed.connect(self.handle_color_change)
        self.layer_panel.masked_layer_created.connect(self.create_masked_layer)
        self.layer_panel.masked_mode_entered.connect(self.canvas.deselect_all_strands)
        self.layer_panel.masked_mode_exited.connect(self.restore_selection)
        self.layer_panel.lock_layers_changed.connect(self.update_locked_layers)
        self.layer_panel.strand_deleted.connect(self.delete_strand)

        # Button connections
        self.view_button.clicked.connect(self.set_view_mode)
        self.attach_button.clicked.connect(self.set_attach_mode)
        self.move_button.clicked.connect(self.set_move_mode)
        self.rotate_button.clicked.connect(self.set_rotate_mode)
        self.toggle_grid_button.clicked.connect(self.canvas.toggle_grid)
        self.angle_adjust_button.clicked.connect(self.handle_angle_adjust_click)
        self.save_button.clicked.connect(self.save_tabs)
        self.load_button.clicked.connect(self.load_project)
        self.save_image_button.clicked.connect(self.save_canvas_as_image)
        self.advanced_export_button.clicked.connect(self.open_advanced_export)
        self.select_strand_button.clicked.connect(self.set_select_mode)
        self.settings_button.clicked.connect(self.open_settings_dialog)

        # Connect the toggle control points button
        self.toggle_control_points_button.clicked.connect(self.on_toggle_control_points_button_clicked)

        # Canvas connections
        self.canvas.strand_selected.connect(self.handle_canvas_strand_selection)

        # Disconnect any existing connections for mask_created
        try:
            self.canvas.mask_created.disconnect(self.handle_mask_created)
        except TypeError:
            # This exception will be raised if there was no connection, which is fine
            pass

        # Reconnect mask_created signal
        self.canvas.mask_created.connect(self.handle_mask_created)

        # Connect the canvas to the group layer manager
        self.layer_panel.group_layer_manager.canvas = self.canvas

        # Connect group operation signal
        self.layer_panel.group_layer_manager.group_panel.group_operation.connect(
            self.layer_panel.group_layer_manager.on_group_operation
        )

        # Add this new connection
        self.canvas.angle_adjust_completed.connect(self.deselect_angle_adjust_button)

        # Connect attachable_changed signal for each layer button
        for button in self.layer_panel.layer_buttons:
            button.attachable_changed.connect(self.update_strand_attachable)

        # Control points button already connected in setup_connections
        self.toggle_control_points_button.setChecked(True)  # Start with button pressed (control points visible)

        # Connect the toggle shadow button
        self.toggle_shadow_button.clicked.connect(self.canvas.toggle_shadow)
        self.toggle_shadow_button.setChecked(False)  # Start with shadows disabled

        # Connect the Tabs button (visibility toggle for the floating tab edge)
        self.tabs_button.clicked.connect(self.toggle_tabs_edge)

        # Connect mask edit mode signals
        self.canvas.mask_edit_exited.connect(self.layer_panel.exit_mask_edit_mode)

        # Make sure the canvas has focus policy set
        self.canvas.setFocusPolicy(Qt.StrongFocus)

        # Connect mask edit mode signals
        if hasattr(self.canvas, 'mask_edit_exited'):
            self.canvas.mask_edit_exited.connect(self.layer_panel.exit_mask_edit_mode)
        else:
            pass

    def open_settings_dialog(self):
        """Open the settings dialog if it's not already open."""
        try:
            if not hasattr(self, '_settings_dialog') or self._settings_dialog is None:
                # Create the dialog only once and store it
                self._settings_dialog = self.settings_dialog
                # Remove fixed size and use expanding size policy
                self._settings_dialog.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
                # No resize here: the dialog already fitted itself to its
                # translations and the screen, and adjust_dialog_geometry
                # would read any other size as one the user chose
                # Add margins to prevent content clipping
                dialog_layout = self._settings_dialog.layout()
                if dialog_layout is not None:
                    dialog_layout.setContentsMargins(10, 10, 10, 10)
                # Set the current theme
                self._settings_dialog.current_theme = self.current_theme
                # Connect theme change signal
                self._settings_dialog.theme_changed.connect(self.apply_theme)
                # Apply current theme to dialog
                self._settings_dialog.apply_dialog_theme(self.current_theme)

            # Show the existing dialog (the constructor already removed the
            # question mark button; re-applying window flags here recreated the
            # native window on every open and caused a visible position flash)
            self._show_settings_dialog()
        except RuntimeError:
            # C++ settings dialog object was deleted — recreate it
            from settings_dialog import SettingsDialog
            undo_manager = self.layer_panel.undo_redo_manager if hasattr(self.layer_panel, 'undo_redo_manager') else None
            self.settings_dialog = SettingsDialog(parent=self, canvas=self.canvas, undo_redo_manager=undo_manager, layer_panel=self.layer_panel)
            self._settings_dialog = self.settings_dialog
            self._settings_dialog.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            dialog_layout = self._settings_dialog.layout()
            if dialog_layout is not None:
                dialog_layout.setContentsMargins(10, 10, 10, 10)
            self._settings_dialog.current_theme = self.current_theme
            self._settings_dialog.theme_changed.connect(self.apply_theme)
            self._settings_dialog.apply_dialog_theme(self.current_theme)
            self._show_settings_dialog()

    def _show_settings_dialog(self):
        """Show the settings dialog mapped directly at its final geometry.

        All slow preparation (retranslation) and the centering happen while the
        dialog is still hidden; the explicit move() also sets WA_Moved, so
        QDialog skips its own centering, which used to run ~300 ms after the
        window was already on screen and made it visibly jump.
        """
        dialog = self._settings_dialog
        if hasattr(dialog, 'sync_language_with_parent'):
            dialog.sync_language_with_parent()
        # Tight-fit the dialog to the current translations while still hidden
        # (update_translations used to do this ~300 ms after the dialog was
        # already visible, producing the size pop)
        if hasattr(dialog, 'adjust_dialog_geometry'):
            dialog.adjust_dialog_geometry()
        if dialog.layout() is not None:
            dialog.layout().activate()
        frame = dialog.frameGeometry()
        frame.moveCenter(self.frameGeometry().center())
        # Keep the dialog fully on the screen that contains the main window
        screen = QApplication.desktop().availableGeometry(self)
        x = max(screen.left(), min(frame.left(), screen.right() - frame.width() + 1))
        y = max(screen.top(), min(frame.top(), screen.bottom() - frame.height() + 1))
        dialog.move(x, y)
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def apply_theme(self, theme_name):
        # Store the current theme
        self.current_theme = theme_name
        if hasattr(self, 'agent_panel'):
            self.agent_panel.apply_theme(theme_name)
        if hasattr(self, 'agent_button'):
            self.agent_button.update()  # its closed frame follows the theme
        
        if theme_name == "dark":
            style_sheet = """
        QWidget {
            background-color: #2C2C2C;
            color: white;
            font-size: 14px;
        }
        QPushButton {
            background-color: #2C2C2C;
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 4px;
        }
        QPushButton:hover {
            background-color: #3D3D3D;
        }
        QPushButton:pressed {
            background-color: #2D2D2D;
        }
        QPushButton:checked {
            background-color: #505050;
            border: 2px solid #808080;
            padding: 8px 16px;
        }
        QPushButton:disabled {
            background-color: #1A1A1A;
            color: #808080;
        }
        QPushButton:checked:disabled {
            background-color: #505050;
            border: 2px solid #808080;
        }
        QPushButton:checked:disabled:hover {
            background-color: #505050;
        }
        QPushButton:checked:disabled:pressed {
            background-color: #505050;
            border: 2px solid #808080;
        }
        
        /* Dialog button styling */
        QDialog QPushButton {
            background-color: #252525;
            color: white;
            font-weight: normal;  /* Changed from bold to normal */
            border: 2px solid #000000;
            padding: 10px;
            border-radius: 4px;
            min-width: 80px;
        }
        QDialog QPushButton:hover {
            background-color: #505050;
        }
        QDialog QPushButton:pressed {
            background-color: #151515;
            border: 2px solid #000000;
        }
    
        /* Style for QScrollArea and scrolling areas in dark mode */
        QAbstractScrollArea {
            background-color: #2C2C2C;
            border: none;
        }
        QScrollArea > QWidget {
            background-color: #2C2C2C;
        }
        QScrollBar:horizontal {
            background-color: #1A1A1A;
            border: none;
            height: 12px;
        }
        QScrollBar::handle:horizontal {
            background-color: #181818;  /* Updated darker shade */
            border: none;
            border-radius: 6px;
        }
        QScrollBar::handle:horizontal:hover {
            background-color: #4A4A4A;
        }
        QScrollBar::handle:horizontal:pressed {
            background-color: #606060;
        }
        QScrollBar:vertical {
            background-color: #1A1A1A;
            background-image: none;
            width: 10px;
            margin: 0px;
        }
        QScrollArea::corner {
            background-color: #2C2C2C;
            background-image: none;
            margin: 0;
            padding: 0;
        }
        QScrollArea::viewport {
            background-color: #2C2C2C;
            background-image: none;
            border: none;
        }
        QScrollBar::handle:vertical {
            background-color: #2D2D2D;
            border: none;
            border-radius: 5px;
            min-height: 20px;
        }
        QScrollBar::handle:vertical:hover {
            background-color: #4A4A4A;
        }
        QScrollBar::handle:vertical:pressed {
            background-color: #606060;
        }
        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical {
            background: none;
            border: none;
        }
        QScrollBar::add-page:vertical,
        QScrollBar::sub-page:vertical {
            background: #1A1A1A;
        }
        QScrollBar::add-page:horizontal,
        QScrollBar::sub-page:horizontal {
            background: #010101;
        }
        QScrollBar::add-line:horizontal,
        QScrollBar::sub-line:horizontal {
            background: none;
            border: none;
        }
            """
            # Update create_group_button style in dark mode
            self.layer_panel.group_layer_manager.create_group_button.setStyleSheet("""
        QPushButton {
            background-color: #2A2A2A;
            color: white;
            font-weight: bold;
            border: 2px solid #000000;
            padding: 10px;
            border-radius: 4px;
        }
        QPushButton:hover {
            background-color: #505050;
        }
        QPushButton:pressed {
            background-color: #606060;
            border: 2px solid #000000;
        }
        QPushButton:default {
            background-color: #1A1A1A;
            border: 2px solid #000000;
        }
        QPushButton:default:hover {
            background-color: #252525;
        }
        QPushButton:default:pressed {
            background-color: #151515;
        }
            """)
        elif theme_name == "light":
            style_sheet = """
        QWidget {
            background-color: #FFFFFF;
            color: black;
            font-size: 14px;
        }
        QLabel {
            color: black;
        }
        QPushButton {
            background-color: #F0F0F0;
            color: black;
            border: none;
            padding: 8px 16px;
            border-radius: 4px;
        }
        QPushButton:hover {
            background-color: #E0E0E0;
        }
        QPushButton:pressed {
            background-color: #D0D0D0;
        }
        QSpinBox, QDoubleSpinBox {
            background-color: #FFFFFF;
            color: black;
            border: 2px solid #CCCCCC;
        }
        QSlider {
            background-color: transparent;
        }
        QSlider::groove:horizontal {
            background: #E0E0E0;
            height: 6px;
            border-radius: 3px;
        }
        QSlider::handle:horizontal {
            background: #CCCCCC;
            width: 14px;
            height: 14px;
            margin: -4px 0;
            border-radius: 7px;
        }
        QComboBox {
            background-color: #FFFFFF;
            color: black;
        }
        QComboBox QAbstractItemView {
            background-color: #FFFFFF;
            color: black;
            selection-background-color: #E0E0E0;
        }
        QCheckBox {
            color: black;
        }
        QCheckBox::indicator {
            width: 16px;
            height: 16px;
            background: #FFFFFF;
        }
        QCheckBox::indicator:checked {
            image: url(:/icons/checkbox_checked_black.png);
        }
        /* Dialog button styling (updated to match light theme) */
        QDialog QPushButton {
            background-color: #F0F0F0;
            color: black;
            font-weight: normal;
            border: 2px solid #CCCCCC;
            padding: 10px;
            border-radius: 4px;
            min-width: 80px;
        }
        QDialog QPushButton:hover {
            background-color: #E0E0E0;
        }
        QDialog QPushButton:pressed {
            background-color: #D0D0D0;
            border: 2px solid #B0B0B0;
        }

        /* Styles for scrollbars in light mode */
        QScrollBar:horizontal {
            background: #F5F5F5;
            border: none;
            height: 12px;
            margin: 0px;
        }
        QScrollBar::handle:horizontal {
            background: #D4D4D4;
            border: none;
            border-radius: 5px;
            min-height: 20px;
        }
        QScrollBar::handle:horizontal:hover {
            background: #B0B0B0;  /* Darker gray for hover in light theme */
        }
        QScrollBar::handle:horizontal:pressed {
            background: #909090;  /* Even darker gray for pressed in light theme */
        }
        QScrollBar::add-line:horizontal,
        QScrollBar::sub-line:horizontal {
            background: none;
            border: none;
        }
        QScrollBar::add-page:horizontal,
        QScrollBar::sub-page:horizontal {
            background: #F5F5F5;
        }
        QScrollBar:vertical {
            background: #F5F5F5;
            border: none;
            width: 12px;
            margin: 0px;
        }
        QScrollBar::handle:vertical {
            background: #D4D4D4;
            border: none;
            border-radius: 5px;
            min-height: 20px;
        }
        QScrollBar::handle:vertical:hover {
            background: #B0B0B0;  /* Darker gray for hover in light theme */
        }
        QScrollBar::handle:vertical:pressed {
            background: #909090;  /* Even darker gray for pressed in light theme */
        }
        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical {
            background: none;
            border: none;
        }
        QScrollBar::add-page:vertical,
        QScrollBar::sub-page:vertical {
            background: #F5F5F5;
        }
        QScrollArea::viewport {
            background-color: #FFFFFF;
            background-image: none;
            border: none;
        }
        QScrollArea {
            background-color: #FFFFFF;
            border: none;
        }
            """
            # Style for create_group_button
            self.layer_panel.group_layer_manager.create_group_button.setStyleSheet("""
        QPushButton {
            background-color: #A6A19A;
            color: black;
            font-weight: bold;
            border: none;
            padding: 10px;
            border-radius: 0;
        }
        QPushButton:hover {
            background-color: #B6B1AA;
        }
        QPushButton:pressed {
            background-color: #86817A;
        }
            """)
        elif theme_name == "default":
            style_sheet = """
        QWidget {
            background-color: #ECECEC;
            color: black;
            font-size: 14px;
        }
        QLabel {
            color: black;
        }
        QPushButton {
            background-color: #E8E8E8;
            color: black;
            border: none;
            padding: 8px 16px;
            border-radius: 4px;
        }
        QPushButton:hover {
            background-color: #DADADA;
        }
        QPushButton:pressed {
            background-color: #C8C8C8;
        }
        QSpinBox, QDoubleSpinBox {
            background-color: #FFFFFF;
            color: black;
        }
        QSlider {
            background-color: transparent;
        }
        QSlider::groove:horizontal {
            background: #E0E0E0;
            height: 6px;
            border-radius: 3px;
        }
        QSlider::handle:horizontal {
            background: #CCCCCC;
            width: 14px;
            height: 14px;
            margin: -4px 0;
            border-radius: 7px;
        }
        /* Dialog button styling (updated to match default theme) */
        QDialog QPushButton {
            background-color: #E8E8E8;
            color: black;
            font-weight: normal;
            border: 2px solid #B0B0B0;
            padding: 10px;
            border-radius: 4px;
            min-width: 80px;
        }
        QDialog QPushButton:hover {
            background-color: #DADADA;
        }
        QDialog QPushButton:pressed {
            background-color: #C8C8C8;
            border: 2px solid #A0A0A0;
        }

        /* Styles for scrollbars in default mode */
        QScrollBar:horizontal {
            background: #DADADA;
            border: none;
            height: 12px;
            margin: 0px;
        }
        QScrollBar::handle:horizontal {
            background: #BFBFBF;
            border: none;
            border-radius: 6px;
        }
        QScrollBar::handle:horizontal:hover {
            background: #A0A0A0;  /* Darker gray for hover in default theme */
        }
        QScrollBar::handle:horizontal:pressed {
            background: #808080;  /* Even darker gray for pressed in default theme */
        }
        QScrollBar::add-line:horizontal,
        QScrollBar::sub-line:horizontal {
            background: none;
            width: 0px;
        }
        QScrollBar::add-page:horizontal,
        QScrollBar::sub-page:horizontal {
            background: #DADADA;
        }
        QScrollBar:vertical {
            background-color: #DADADA;
            border: none;
            width: 10px;
            margin: 0px;
        }
        QScrollBar::handle:vertical {
            background-color: #BFBFBF;
            border: none;
            border-radius: 5px;
            min-height: 20px;
        }
        QScrollBar::handle:vertical:hover {
            background: #A0A0A0;  /* Darker gray for hover in default theme */
        }
        QScrollBar::handle:vertical:pressed {
            background: #808080;  /* Even darker gray for pressed in default theme */
        }
        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical {
            background: none;
            border: none;
        }
        QScrollBar::add-page:vertical,
        QScrollBar::sub-page:vertical {
            background: #DADADA;
        }
        QScrollArea::viewport {
            background-color: #ECECEC;
            background-image: none;
            border: none;  /* Removed explicit left/right borders */
        }
        /* Remove any default borders for panels for consistency */
        QWidget, QFrame, QScrollArea, QScrollArea::viewport {
            border: none;
        }
            """
            # Style for create_group_button in default theme - ensure no borders
            self.layer_panel.group_layer_manager.create_group_button.setStyleSheet("""
        QPushButton {
            background-color: #96938F;
            color: white;
            font-weight: bold;
            border: none;
            padding: 10px;
            border-radius: 0;
        }
        QPushButton:hover {
            background-color: #A8A5A1;
        }
        QPushButton:pressed {
            background-color: #7E7B77;
        }
            """)
        else:
            # If an unknown theme is selected, default to using no stylesheet
            style_sheet = ""
    
        # Apply the style sheet to the application
        QApplication.instance().setStyleSheet(style_sheet)
    
        # Update the canvas theme if needed
        self.canvas.set_theme(theme_name)
        self.canvas.update()
    
        # Update the layer panel theme
        if hasattr(self.layer_panel, 'set_theme'):
            self.layer_panel.set_theme(theme_name)
    
        # Update the canvas dark mode flag
        self.canvas.is_dark_mode = theme_name == "dark"

        # Update the floating tab edge theme and re-apply the Tabs button style.
        if hasattr(self, 'tab_edge'):
            self.tab_edge.set_theme(theme_name)
        if hasattr(self, 'tabs_button'):
            self.apply_tabs_button_style()

        # If settings dialog exists, update its theme
        if hasattr(self, '_settings_dialog'):
            self._settings_dialog.current_theme = theme_name
            self._settings_dialog.apply_dialog_theme(theme_name)
    
        # Emit the theme_changed signal
        self.theme_changed.emit(theme_name)
    def update_strand_attachable(self, set_number, attachable):
        for strand in self.canvas.strands:
            if strand.set_number == set_number:
                strand.set_attachable(attachable)
        self.canvas.update()  # Redraw the canvas to show the changes

    def unpress_angle_adjust_button(self):
        """Unpress the angle adjust button exactly like attach button - using standard mode switching"""
        pass
        pass
        pass
        
        # Always force the button to be unchecked first
        self.angle_adjust_button.setChecked(False)
        
        # Helper to pick a safe fallback mode
        def _safe(desired):
            valid = {"view", "attach", "move", "rotate", "select", "mask"}
            return desired if desired in valid else "attach"

        # Use the standard mode switching system like attach button does
        if self.current_mode == "angle_adjust":
            previous_mode = _safe(getattr(self, 'previous_mode', 'attach'))
            pass
            self.update_mode(previous_mode)
        else:
            # If not in angle_adjust mode, ensure we're in a proper mode that won't recheck the button
            prev = getattr(self, 'previous_mode', None)
            if prev and prev != "angle_adjust":
                target = _safe(prev)
                pass
                self.update_mode(target)
            else:
                pass
                self.update_mode("attach")
        
        # Force uncheck again after mode change as safety measure
        self.angle_adjust_button.setChecked(False)
        
        pass
        pass

    def handle_angle_adjust_click(self):
        # First, ensure the button gets pressed visually
        self.angle_adjust_button.setChecked(True)
        
        if self.canvas.selected_strand:
            if isinstance(self.canvas.selected_strand, MaskedStrand):
                # Unpress the button since we can't use it for masked strands
                self.unpress_angle_adjust_button()
                return
            
            self.previous_mode = self.current_mode  # Store the current mode
            self.canvas.toggle_angle_adjust_mode(self.canvas.selected_strand)
            self.update_mode("angle_adjust")
        else:
            pass
            
            # Unpress the button immediately since no strand is selected
            self.unpress_angle_adjust_button()

    def setup_button_styles(self):
        # Proportional button style - NO min-width so buttons can shrink
        button_style = """
            QPushButton {{
                background-color: {bg_color};
                color: black;
                font-weight: bold;
                font-size: 14px;
                border: 0px solid black;
                border-radius: 6px;
                height: 35px;
                padding: 0px 5px;
            }}
            QPushButton:hover {{
                background-color: {hover_color};
            }}
            QPushButton:pressed {{
                background-color: {pressed_color};
                margin: 1px 1px;
            }}
            /* The checked border is drawn INSIDE the button, and the layout sizes
               the button for the unchecked rule (sizeHint ignores :checked).
               Keep border + padding equal to the unchecked padding so the text
               area is the same in every state; otherwise the longest labels
               ("Shadow") get clipped whenever the button sits at its natural
               width instead of its 90px maximum. */
            QPushButton:checked {{
                background-color: {checked_color};
                border: 4px solid black;
                border-radius: 6px;
                padding: 0px 1px;
            }}
            QPushButton:checked:pressed {{
                background-color: {pressed_color};
                padding: 0px 1px;
                margin: 2px 2px;
                border: 4px solid #2C2C2C;
            }}
        """
        # Same style for angle adjust button (proportional, no special width)
        angle_adjust_button_style = button_style

        # Proportional style for non-checkable buttons (same padding as other buttons)
        non_checkable_button_style = """
            QPushButton {{
                background-color: {bg_color};
                color: black;
                font-weight: bold;
                font-size: 14px;
                border: 0px solid black;
                padding: 0px 4px;
                border-radius: 6px;
                height: 35px;
            }}
            QPushButton:hover {{
                background-color: {hover_color};
            }}
            QPushButton:pressed {{
                background-color: {pressed_color};
                padding: 0px 4px;
            }}
        """

        buttons = [
            # (button_object, normal_bg, hover_bg, pressed_bg, disabled_bg)
            (
                self.view_button,
                "#ccbaba",    # normal (dusty rose)
                "#E2C4C4",    # hover (lighter dusty rose)
                "#B88A8A",    # pressed (darker dusty rose)
                "#B88A8A"     # disabled
            ),
            (
                self.select_strand_button,
                "#F1C40F",    # normal (yellow)
                "#F9E287",    # hover (brighter yellow)
                "#BB9A0C",    # pressed
                "#BB9A0C"     # disabled
            ),
            (
                self.attach_button,
                "#9B59B6",    # normal (purple)
                "#D5A6E6",    # hover (much lighter purple)
                "#703D80",    # pressed
                "#703D80"     # disabled
            ),
            (
                self.move_button,
                "#D35400",    # normal (orange)
                "#FFA366",    # hover (much lighter orange)
                "#A84300",    # pressed
                "#A84300"     # disabled
            ),
            (
                self.rotate_button,
                "#3498DB",    # normal (blue)
                "#92C9F0",    # hover (much lighter blue)
                "#216B97",    # pressed
                "#216B97"     # disabled
            ),
            (
                self.toggle_grid_button,
                "#E93E3E",    # normal (red)
                "#FF7070",    # hover (brighter red)
                "#ab2e2e",    # pressed
                "#ab2e2e"     # disabled
            ),
            (
                self.angle_adjust_button,
                "#B89EE6",    # normal (lighter blueviolet)
                "#D4C2F2",    # hover (even lighter blueviolet) 
                "#9B84C9",    # pressed
                "#7D6AA6"     # disabled                
            ),
            (
                self.save_button,
                "#E75480",    # normal (pink)
                "#FF9FBB",    # hover (much lighter pink)
                "#B64064",    # pressed
                "#B64064"     # disabled
            ),
            (
                self.load_button,
                "#8D6E63",    # normal (brown)
                "#BEA499",    # hover (much lighter brown)
                "#8D6E63",    # pressed
                "#8D6E63"     # disabled
            ),
            (
                self.save_image_button,
                "#7D344D",    # normal (maroon)
                "#B36E89",    # hover (much lighter maroon)
                "#7D344D",    # pressed
                "#7D344D"     # disabled
            ),
            (
                self.advanced_export_button,
                "#5E3A6E",    # normal (plum, next to Save as Image's maroon)
                "#9670A8",    # hover
                "#5E3A6E",    # pressed
                "#5E3A6E"     # disabled
            ),
            (
                self.toggle_control_points_button,
                "#4CAF50",    # normal (bright green)
                "#81C784",    # hover (lighter bright green) 
                "#388E3C",    # pressed
                "#388E3C"     # disabled
            ),
            (
                self.toggle_shadow_button,
                "rgba(176, 190, 197, 0.7)",    # normal (semi-transparent #b0bec5)
                "rgba(196, 207, 212, 0.7)",    # hover (semi-transparent lighter #b0bec5)
                "rgba(156, 173, 182, 0.7)",    # pressed (semi-transparent darker #b0bec5)
                "rgba(136, 156, 167, 0.7)"     # disabled (semi-transparent darkest #b0bec5)
            )
        ]

        # Apply styles to buttons
        for button, bg_color, hover_color, pressed_color, checked_color in buttons:
            if button in [self.save_button, self.load_button, self.save_image_button,
                          self.advanced_export_button]:
                # Non-checkable buttons
                button.setStyleSheet(non_checkable_button_style.format(
                    bg_color=bg_color,
                    hover_color=hover_color,
                    pressed_color=pressed_color
                ))
                button.setCheckable(False)
            else:
                # Checkable buttons
                if button == self.angle_adjust_button:
                    # Use special style for angle adjust button
                    button.setStyleSheet(angle_adjust_button_style.format(
                        bg_color=bg_color,
                        hover_color=hover_color,
                        pressed_color=pressed_color,
                        checked_color=checked_color
                    ))
                else:
                    # Use standard style for other buttons
                    button.setStyleSheet(button_style.format(
                        bg_color=bg_color,
                        hover_color=hover_color,
                        pressed_color=pressed_color,
                        checked_color=checked_color
                    ))
                button.setCheckable(True)

        # Style for layer state button
        self.layer_state_button.setStyleSheet("""
            QPushButton {
                background-color: #FFD700;
                color: black;
                font-weight: bold;
                font-size: 14px;
                border: none;
                padding: 8px 4px;
                border-radius: 0px;
            }
            QPushButton:hover {
                background-color: #FFC200;
            }
            QPushButton:pressed {
                background-color: #FFB700;
            }
        """)

    def _native_mouse_capture(self):
        """(capturing HWND, this window's HWND) on Windows, else (None, None).

        Windows keeps its own mouse capture besides Qt's grabMouse (which
        QWidget.mouseGrabber reports): a window left holding it receives
        every click, so the rest of the window seems frozen."""
        if sys.platform != 'win32':
            return None, None
        try:
            import ctypes
            return int(ctypes.windll.user32.GetCapture() or 0), int(self.winId())
        except Exception:
            return None, None

    def release_stale_mouse_capture(self):
        """Give the mouse back to Windows when this window still holds it
        with no button down - nothing is being dragged, so nothing should."""
        capture, own = self._native_mouse_capture()
        if not capture or capture != own or QApplication.mouseButtons() != Qt.NoButton:
            return False
        try:
            import ctypes
            ctypes.windll.user32.ReleaseCapture()
            logging.getLogger(__name__).warning(
                "Released a mouse capture left on the window after a new strand")
            return True
        except Exception:
            return False

    def debug_state_snapshot(self):
        """One line with every mode / drag / suppression flag that can leave
        the canvas looking stuck. main.py writes it to crash.log on Ctrl+C."""
        from PyQt5.QtWidgets import QWidget

        def name(obj):
            if obj is None or isinstance(obj, str):
                return obj
            return getattr(obj, 'layer_name', None) or type(obj).__name__

        def get(obj, attr):
            try:
                return getattr(obj, attr, None)
            except RuntimeError:
                return 'deleted'

        canvas = getattr(self, 'canvas', None)
        panel = getattr(self, 'layer_panel', None)
        attach = get(canvas, 'attach_mode')
        manager = get(panel, 'undo_redo_manager')
        timer = get(attach, 'move_timer')
        state = {
            'main.current_mode': get(self, 'current_mode'),
            'canvas.current_mode': name(get(canvas, 'current_mode')),
            'is_drawing_new_strand': get(canvas, 'is_drawing_new_strand'),
            'new_strand_start_point': get(canvas, 'new_strand_start_point') is not None,
            'current_strand': name(get(canvas, 'current_strand')),
            'attach.is_attaching': get(attach, 'is_attaching'),
            'attach.move_timer_active': timer.isActive() if timer is not None else None,
            'paintEvent_swapped': canvas is not None and hasattr(canvas, 'original_paintEvent'),
            'active_strand_for_drawing': name(get(canvas, 'active_strand_for_drawing')),
            'mask_mode_active': get(canvas, 'mask_mode_active'),
            'mask_edit_mode': get(canvas, 'mask_edit_mode'),
            'moving_group': get(canvas, 'moving_group'),
            'pan_mode': get(canvas, 'pan_mode'),
            'view_mode_panning': get(canvas, 'view_mode_panning'),
            'right_button_panning': get(canvas, 'right_button_panning'),
            'is_angle_adjusting': get(canvas, 'is_angle_adjusting'),
            '_suppress_repaint': get(canvas, '_suppress_repaint'),
            '_suppress_layer_panel_refresh': get(canvas, '_suppress_layer_panel_refresh'),
            '_suppress_attachment_updates': get(canvas, '_suppress_attachment_updates'),
            'window.updatesEnabled': self.updatesEnabled(),
            'canvas.updatesEnabled': canvas.updatesEnabled() if canvas is not None else None,
            'mouseGrabber': type(QWidget.mouseGrabber()).__name__ if QWidget.mouseGrabber() else None,
            'activePopup': type(QApplication.activePopupWidget()).__name__ if QApplication.activePopupWidget() else None,
            'activeModal': type(QApplication.activeModalWidget()).__name__ if QApplication.activeModalWidget() else None,
            'layer_tab': get(panel, 'layer_tab'),
            'lock_mode': get(panel, 'lock_mode'),
            'mask_editing': get(panel, 'mask_editing'),
            'multi_select_mode': get(panel, 'multi_select_mode'),
            'undo._skip_save': get(manager, '_skip_save'),
            'undo._attach_save_in_progress': get(manager, '_attach_save_in_progress'),
            'selected': name(get(canvas, 'selected_strand')),
            'strands': [name(s) for s in (get(canvas, 'strands') or [])],
        }
        # What can freeze the whole window while its event loop still runs:
        # a nested loop (layer drag, dialog, menu), a disabled or inactive
        # window, or another window lying on top and taking the clicks.
        from PyQt5.QtGui import QCursor
        app = QApplication.instance()

        def describe(widget):
            if widget is None:
                return None
            label = widget.objectName() or widget.windowTitle() or ''
            return f"{type(widget).__name__}({label})" if label else type(widget).__name__

        override = QApplication.overrideCursor()
        capture, own = self._native_mouse_capture()
        state.update({
            'win32.capture': (None if capture is None else
                              'none' if not capture else
                              'this window' if capture == own else f'other hwnd {capture}'),
            'window.enabled': self.isEnabled(),
            'window.active': self.isActiveWindow(),
            'window.minimized': self.isMinimized(),
            'canvas.enabled': canvas.isEnabled() if canvas is not None else None,
            'mouseButtons': int(QApplication.mouseButtons()),
            'widgetUnderCursor': describe(QApplication.widgetAt(QCursor.pos())),
            'focusWidget': describe(QApplication.focusWidget()),
            'overrideCursor': override.shape() if override is not None else None,
            'layer_drag_active': bool(app.property("layer_drag_active")) if app else None,
            'visibleTopLevels': [
                f"{describe(w)}@{w.geometry().x()},{w.geometry().y()},"
                f"{w.geometry().width()}x{w.geometry().height()}"
                for w in QApplication.topLevelWidgets() if w.isVisible()],
        })
        return ", ".join(f"{k}={v}" for k, v in state.items())

    def update_button_states(self, active_mode):
        buttons = {
            "view": self.view_button,
            "attach": self.attach_button,
            "move": self.move_button,
            "rotate": self.rotate_button,
            "select": self.select_strand_button,
            "angle_adjust": self.angle_adjust_button
        }

        for mode, button in buttons.items():
            button.setChecked(mode == active_mode)

        # Mask mode is shown by the layer panel's New Mask button
        layer_panel = getattr(self, 'layer_panel', None)
        if layer_panel is not None and hasattr(layer_panel, 'set_new_mask_active'):
            layer_panel.set_new_mask_active(active_mode == "mask")

        self.layer_state_button.clicked.connect(self.show_layer_state_log)
    def setup_connections(self):
        # Layer panel handle connections
        self.layer_panel.handle.mousePressEvent = self.start_resize
        self.layer_panel.handle.mouseMoveEvent = self.do_resize
        self.layer_panel.handle.mouseReleaseEvent = self.stop_resize

        # Set layer panel for canvas
        self.canvas.set_layer_panel(self.layer_panel)

        # Layer panel connections
        self.layer_panel.new_strand_requested.connect(self.create_new_strand)
        self.layer_panel.strand_selected.connect(lambda idx: self.select_strand(idx, emit_signal=False))
        self.layer_panel.deselect_all_requested.connect(self.canvas.deselect_all_strands)
        self.layer_panel.color_changed.connect(self.handle_color_change)
        self.layer_panel.masked_layer_created.connect(self.create_masked_layer)
        self.layer_panel.masked_mode_entered.connect(self.canvas.deselect_all_strands)
        self.layer_panel.masked_mode_exited.connect(self.restore_selection)
        self.layer_panel.lock_layers_changed.connect(self.update_locked_layers)
        self.layer_panel.strand_deleted.connect(self.delete_strand)

        # Button connections
        self.view_button.clicked.connect(self.set_view_mode)
        self.attach_button.clicked.connect(self.set_attach_mode)
        self.move_button.clicked.connect(self.set_move_mode)
        self.rotate_button.clicked.connect(self.set_rotate_mode)
        self.toggle_grid_button.clicked.connect(self.canvas.toggle_grid)
        self.angle_adjust_button.clicked.connect(self.handle_angle_adjust_click)
        self.save_button.clicked.connect(self.save_tabs)
        self.load_button.clicked.connect(self.load_project)
        self.save_image_button.clicked.connect(self.save_canvas_as_image)
        self.advanced_export_button.clicked.connect(self.open_advanced_export)
        self.select_strand_button.clicked.connect(self.set_select_mode)
        self.settings_button.clicked.connect(self.open_settings_dialog)

        # Connect the toggle control points button
        self.toggle_control_points_button.clicked.connect(self.on_toggle_control_points_button_clicked)

        # Canvas connections
        self.canvas.strand_selected.connect(self.handle_canvas_strand_selection)

        # Disconnect any existing connections for mask_created
        try:
            self.canvas.mask_created.disconnect(self.handle_mask_created)
        except TypeError:
            # This exception will be raised if there was no connection, which is fine
            pass

        # Reconnect mask_created signal
        self.canvas.mask_created.connect(self.handle_mask_created)

        # Connect the canvas to the group layer manager
        self.layer_panel.group_layer_manager.canvas = self.canvas

        # Connect group operation signal
        self.layer_panel.group_layer_manager.group_panel.group_operation.connect(
            self.layer_panel.group_layer_manager.on_group_operation
        )

        # Add this new connection
        self.canvas.angle_adjust_completed.connect(self.deselect_angle_adjust_button)

        # Connect attachable_changed signal for each layer button
        for button in self.layer_panel.layer_buttons:
            button.attachable_changed.connect(self.update_strand_attachable)

        # Control points button already connected in setup_connections
        self.toggle_control_points_button.setChecked(True)  # Start with button pressed (control points visible)

        # Connect the toggle shadow button
        self.toggle_shadow_button.clicked.connect(self.canvas.toggle_shadow)
        self.toggle_shadow_button.setChecked(False)  # Start with shadows disabled

        # Connect the Tabs button (visibility toggle for the floating tab edge)
        self.tabs_button.clicked.connect(self.toggle_tabs_edge)

        # Connect mask edit mode signals
        self.canvas.mask_edit_exited.connect(self.layer_panel.exit_mask_edit_mode)

        # Make sure the canvas has focus policy set
        self.canvas.setFocusPolicy(Qt.StrongFocus)

        # Connect mask edit mode signals
        if hasattr(self.canvas, 'mask_edit_exited'):
            self.canvas.mask_edit_exited.connect(self.layer_panel.exit_mask_edit_mode)
        else:
            pass

    def load_project(self):
        # Tabs feature: Load replaces the active tab's content. If it has unsaved
        # changes, prompt before discarding them.
        if hasattr(self, 'tab_manager'):
            active = self.tab_manager.get_active()
            if active is not None and active.dirty:
                _ = translations[self.language_code]
                title = self.tab_manager.title_for(active)
                box = QMessageBox(self)
                box.setIcon(QMessageBox.Warning)
                box.setWindowTitle(_['unsaved_tab_title'])
                box.setText("%s\n\n%s" % (title, _['unsaved_tab_title']))
                # App-translated buttons; roles drive order + Esc->Cancel.
                save_btn = box.addButton(_['save'], QMessageBox.AcceptRole)
                discard_btn = box.addButton(_['discard'], QMessageBox.DestructiveRole)
                cancel_btn = box.addButton(_['cancel'], QMessageBox.RejectRole)
                box.setDefaultButton(save_btn)
                box.setEscapeButton(cancel_btn)
                if self.language_code == 'he':
                    box.setLayoutDirection(Qt.RightToLeft)
                exec_and_free(box)
                clicked = box.clickedButton()
                if clicked is save_btn:
                    # Abort the load if the save was canceled/failed, otherwise
                    # we would overwrite the unsaved work the user chose to keep.
                    if not self.save_project():
                        return
                elif clicked is not discard_btn:
                    # Cancel or dialog dismissed -> keep current tab, abort load.
                    return

        filename, _ = QFileDialog.getOpenFileName(self, "Open Project", "", "JSON Files (*.json)")
        if not filename:
            return
        # The question above was about the active tab: a session file is not
        # asked about that tab a second time.
        self.load_project_file(filename, asked_about_active=True)

    def load_project_file(self, filename, asked_about_active=False):
        """Load a project or history file into the active tab: canvas, layer
        panel, groups, masks, shadows, locks and a fresh undo baseline. Shared
        by Load and by the agent panel, which opens its designs this way.

        A session file (several tabs saved together, see tab_session_file.py)
        replaces every open tab instead."""
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                file_data = json.load(f)
        except Exception:
            file_data = None

        if is_session_file(file_data) and hasattr(self, 'tab_manager'):
            return self.load_session(file_data, filename, asked_about_active)

        # Switch to the drawing settings saved with the project before its strands
        # are built, so curves and shadows come out as they were saved. Older
        # files have none and keep the current settings.
        project_settings = read_project_settings(file_data)
        previous_settings = None
        if project_settings is not None:
            previous_settings = capture_project_settings(self.canvas, self.settings_dialog)
            apply_project_settings(self.canvas, project_settings, self.settings_dialog)

        # First try to treat the file as a full history export
        undo_mgr = getattr(self.layer_panel, 'undo_redo_manager', None)
        history_loaded = False
        if undo_mgr and isinstance(file_data, dict):
            try:
                # Reset shadow button before loading history so it aligns with loaded state
                self.toggle_shadow_button.setChecked(False)
                self.canvas.shadow_enabled = False
                history_loaded = undo_mgr.import_history_payload(file_data)
            except Exception as e:
                pass
                history_loaded = False

        if history_loaded:
            # The import_history() call already applied its current step to the canvas
            # and refreshed UI through _load_state (including button states from JSON)
            if hasattr(self.canvas, 'layer_panel'):
                self.canvas.layer_panel.refresh()
            self.canvas.update()
            if hasattr(self, 'tab_manager'):
                self.tab_manager.mark_active_saved(filename)
            return True

        # --- Fallback: load as simple snapshot (previous behaviour) ---
        try:
            strands, groups, selected_strand_name, locked_layers, lock_mode, shadow_enabled, show_control_points, shadow_overrides = load_strands(filename, self.canvas)

            # Use the shadow_enabled value from the saved JSON file (don't override it)

            # Clear existing canvas state
            self.canvas.strands = []
            self.canvas.groups = {}

            # Set canvas shadow state BEFORE applying loaded strands
            self.canvas.shadow_enabled = shadow_enabled

            # Clear the group panel's visual elements and internal state for a clean reload
            if hasattr(self.canvas, 'group_layer_manager') and hasattr(self.canvas.group_layer_manager, 'group_panel'):
                group_panel = self.canvas.group_layer_manager.group_panel
                group_panel.clear_all()
                group_panel.groups_loaded_from_json = False

            # Apply the loaded strands and groups (will now use the correct shadow_enabled state)
            apply_loaded_strands(self.canvas, strands, groups, shadow_overrides)

            # Use loaded button states from the JSON file
            self.toggle_control_points_button.setChecked(show_control_points)
            self.canvas.show_control_points = show_control_points

            self.toggle_shadow_button.setChecked(shadow_enabled)
            self.canvas.shadow_enabled = shadow_enabled

            # Update all strands' shadow drawing state to match the loaded state
            for strand in self.canvas.strands:
                strand.should_draw_shadow = shadow_enabled

            # Update the layer panel
            if hasattr(self.canvas, 'layer_panel'):
                self.canvas.layer_panel.refresh()

            # Restore lock mode and locked layers from the saved file.
            # Must happen before clear_history(save_current=True) so the new
            # undo baseline records the lock state instead of discarding it.
            if hasattr(self.canvas, 'layer_panel') and hasattr(self.canvas.layer_panel, 'apply_lock_state'):
                self.canvas.layer_panel.apply_lock_state(locked_layers, lock_mode)

            # Force a canvas redraw
            self.canvas.update()

            pass

            # Reset undo history now because snapshot load discards previous history
            if undo_mgr:
                undo_mgr.clear_history(save_current=True)

            # Save initial state after loading
            self.layer_state_manager.save_initial_state()

            # Tabs feature: the active tab now mirrors the loaded file (clean).
            if hasattr(self, 'tab_manager'):
                self.tab_manager.mark_active_saved(filename)
            return True

        except Exception as e:
            # Nothing was loaded: the open project keeps its own settings.
            if previous_settings is not None:
                apply_project_settings(self.canvas, previous_settings, self.settings_dialog)
            # You might want to show an error dialog to the user here
            return False

    def agent_canvas_snapshot(self):
        """The current canvas as a project dict: what the agent starts from when
        the panel's "Start from the canvas" is on."""
        groups = self.group_layer_manager.get_group_data() if hasattr(self, 'group_layer_manager') else {}
        return serialize_project_state(self.canvas.strands, groups, self.canvas)

    def open_agent_design(self, path):
        """Open a design the agent made in a new tab, through the same loader as
        Load, so the work in the current tab stays as it is."""
        if hasattr(self, 'tab_manager'):
            before = self.tab_manager.active_tab_id
            self.tab_manager.new_tab()
            if self.tab_manager.active_tab_id == before:
                return False  # the current tab could not be kept; nothing replaced
        loaded = self.load_project_file(path)
        if loaded:
            self.fit_design_in_view()
        return loaded

    def open_samples_in_tabs(self, entries):
        """Open designs from the Samples page: each (path, title) in a tab of its own,
        titled, unchanged since opened and fitted to the view. Only an "Untitled" tab
        with an empty canvas is used for one; any other work stays in its tab. With several
        entries (the steps of a tutorial) the first one shows at the end. Returns the
        number of tabs opened."""
        from samples_library_page import local_copy
        tabs = getattr(self, 'tab_manager', None)
        opened, failed = [], []
        for path, title in entries:
            local = local_copy(path)
            if local is None:
                failed.append(title)
                continue
            if tabs is not None:
                active = tabs.get_active()
                # An "Untitled" tab with nothing on its canvas has nothing to lose
                untouched = (active is not None and active.untitled_index is not None
                             and not self.canvas.strands)
                if not untouched:
                    before = tabs.active_tab_id
                    tabs.new_tab()
                    if tabs.active_tab_id == before:
                        break  # the current tab could not be kept: open nothing over it
            if not self.load_project_file(local):
                failed.append(title)
                continue
            self.fit_design_in_view()
            if tabs is not None:
                session = tabs.get_active()
                session.title = title
                session.untitled_index = None
                session.file_path = None  # a sample is not a file of yours: Save asks where
                session.dirty = False
                opened.append(session.id)
                tabs.changed.emit()
            else:
                opened.append(title)
        if tabs is not None and len(opened) > 1:
            tabs.switch_to_tab(opened[0])
        # A sample that went into a tab of its own is only findable with the tabs showing.
        if (tabs is not None and opened and len(tabs.tabs) > 1 and hasattr(self, 'tab_edge')
                and not self.tab_edge.isVisible()):
            self.toggle_tabs_edge()
        if failed:
            _ = translations[self.language_code]
            QMessageBox.warning(self, _.get('samples', 'Samples'),
                                _.get('samples_open_failed', 'This sample could not be opened: {titles}')
                                .format(titles=', '.join(failed)))
        return len(opened)

    def fit_design_in_view(self):
        """Zoom out until the whole design shows (never in), then center it as
        the home button does."""
        canvas = self.canvas
        bounds = canvas.get_bounding_rect()
        if bounds.width() > 0 and bounds.height() > 0 and canvas.width() > 120 and canvas.height() > 120:
            fit = min((canvas.width() - 60) / bounds.width(), (canvas.height() - 60) / bounds.height())
            canvas.zoom_factor = max(canvas.min_zoom, min(canvas.zoom_factor, fit))
        canvas.center_all_strands()

    def show_layer_state_log(self):
        """Display the current layer state information."""
        # If button is not checked, just return
        if not self.layer_state_button.isChecked():
            return
            
        # Store the current mode before opening the dialog
        self._previous_state_mode = self.current_mode

        # Create a new dialog if it doesn't exist or isn't visible
        if not hasattr(self, '_layer_state_dialog') or not self._layer_state_dialog or not self._layer_state_dialog.isVisible():
            pass
            _ = self.translations

            # Store the dialog reference
            self._layer_state_dialog = QDialog(self)
            dialog = self._layer_state_dialog
            
            # Set up dialog to handle close events properly
            dialog.closeEvent = lambda event: self.handle_dialog_close(event)
            # Closing the window turns the State button off, so it plays State's off sound
            dialog.setProperty('soundClose', 'layer_state_off')
            
            # Retrieve the current state from the LayerStateManager
            order = self.layer_state_manager.getOrder()
            connections = self.layer_state_manager.getConnections()
            masked_layers = self.layer_state_manager.getMaskedLayers()
            colors = self.layer_state_manager.getColors()
            positions = self.layer_state_manager.getPositions()
            selected_strand = self.layer_state_manager.getSelectedStrand()
            newest_strand = self.layer_state_manager.getNewestStrand()
            newest_layer = self.layer_state_manager.getNewestLayer()

            state_info = f"""
{_['current_layer_state']}:

{_['order']}:
{order}

{_['connections']}:
{connections}

{_['masked_layers']}:
{masked_layers}

{_['colors']}:
{colors}

{_['positions']}:
{positions}

{_['selected_strand']}:
{selected_strand}

{_['newest_strand']}:
{newest_strand}

{_['newest_layer']}:
{newest_layer}
"""

            dialog.setWindowTitle(_['layer_state_log_title'])
            dialog.setWindowFlags(dialog.windowFlags() & ~Qt.WindowContextHelpButtonHint)
            layout = QVBoxLayout(dialog)

            title_layout = QHBoxLayout()
            title_label = QLabel(_['layer_state_log_title'])
            title_layout.addWidget(title_label)

            info_button = QPushButton("?")
            info_button.setFixedSize(40, 40)
            info_button.clicked.connect(self.show_layer_state_info)
            title_layout.addWidget(info_button)
            title_layout.addStretch()

            layout.addLayout(title_layout)

            text_edit = QTextEdit()
            text_edit.setReadOnly(True)
            text_edit.setPlainText(state_info)
            layout.addWidget(text_edit)

            close_button = QPushButton(_['close'])
            close_button.clicked.connect(lambda: self.close_layer_state_dialog(dialog))
            layout.addWidget(close_button)

            default_width, default_height = 400, 600
            dialog.resize(default_width, default_height)

            canvas_geometry = self.canvas.geometry()
            canvas_top_right = self.canvas.mapToGlobal(canvas_geometry.topRight())
            dialog.move(canvas_top_right.x() - default_width, canvas_top_right.y())

            dialog.setWindowFlags(dialog.windowFlags() | Qt.WindowMaximizeButtonHint | Qt.WindowMinimizeButtonHint)

            dialog.finished.connect(self.on_layer_state_dialog_closed)
            exec_and_free(dialog)
            # The X skips finished (closeEvent is replaced above), and the
            # dialog is being freed: never keep a reference to it.
            self._layer_state_dialog = None
        else:
            # If dialog exists and is visible, just bring it to front
            self._layer_state_dialog.raise_()
            self._layer_state_dialog.activateWindow()

    def handle_dialog_close(self, event):
        """Handle the dialog close event."""
        pass
        self.layer_state_button.setChecked(False)
        
        # Just accept the event - cleanup will be handled by on_layer_state_dialog_closed
        event.accept()

    def close_layer_state_dialog(self, dialog):
        """
        Closes the layer state dialog and ensures proper cleanup.
        """
        pass
        
        # Uncheck the layer state button
        self.layer_state_button.setChecked(False)
        
        # Restore previous mode
        if hasattr(self, '_previous_state_mode') and self._previous_state_mode is not None:
            self.update_mode(self._previous_state_mode)
            self._previous_state_mode = None

        # Close the dialog first
        if dialog and dialog.isVisible():
            dialog.close()

        # Clean up the reference
            self._layer_state_dialog = None

    def on_layer_state_dialog_closed(self):
        """Handle cleanup when layer state dialog is closed."""
        pass
        
        # Ensure button is unchecked
        self.layer_state_button.setChecked(False)
        
        # Restore previous mode
        if hasattr(self, '_previous_state_mode') and self._previous_state_mode is not None:
            self.update_mode(self._previous_state_mode)
            self._previous_state_mode = None
        
        # Clean up the reference
        if hasattr(self, '_layer_state_dialog'):
            self._layer_state_dialog = None

    def show_layer_state_info(self):
        """Display information explaining each piece of layer state data."""
        info_text = self.translations['layer_state_info_text']

        # Display the information in a dialog
        info_dialog = QDialog(self)
        info_dialog.setWindowTitle(self.translations['layer_state_info_title'])
        layout = QVBoxLayout(info_dialog)

        info_label = QLabel(info_text)
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

        close_button = QPushButton(self.translations['close'])
        close_button.clicked.connect(info_dialog.accept)
        layout.addWidget(close_button)

        exec_and_free(info_dialog)


    def update_strand_attachable(self, set_number, attachable):
        for strand in self.canvas.strands:
            if strand.set_number == set_number:
                strand.set_attachable(attachable)
        self.canvas.update()  # Redraw the canvas to show the changes

    # Add this new method

    def set_angle_adjust_mode(self):
        if self.canvas.selected_strand:
            if isinstance(self.canvas.selected_strand, MaskedStrand):
                return
            
            # --- SAFETY: Temporarily suppress lock mode behavior during mode switching ---
            lock_mode_was_active = False
            if hasattr(self, "layer_panel") and self.layer_panel and self.layer_panel.lock_mode:
                lock_mode_was_active = True
                self.layer_panel._suppress_lock_mode_temporarily = True

            self.previous_mode = self.current_mode  # Store the current mode
            self.canvas.toggle_angle_adjust_mode(self.canvas.selected_strand)
            self.update_mode("angle_adjust")
            
            # Restore lock mode behavior if it was active
            if lock_mode_was_active:
                self.layer_panel._suppress_lock_mode_temporarily = False
        else:
            pass

    def toggle_angle_adjust_mode(self):
        if self.canvas.selected_strand:
            if isinstance(self.canvas.selected_strand, MaskedStrand):
                return
            
            if self.canvas.is_angle_adjusting:
                # Exit angle adjust mode
                self.canvas.angle_adjust_mode.confirm_adjustment()
                self.update_mode(self.previous_mode)  # Return to previous mode
            else:
                # Enter angle adjust mode
                self.previous_mode = self.current_mode  # Store the current mode
                self.canvas.toggle_angle_adjust_mode(self.canvas.selected_strand)
                self.update_mode("angle_adjust")
        else:
            pass

    def deselect_angle_adjust_button(self):
        # This method is no longer needed, but we'll keep it empty for compatibility
        self.unpress_angle_adjust_button()

    def set_mask_mode(self):
        # --- SAFETY: Temporarily suppress lock mode behavior during mode switching ---
        lock_mode_was_active = False
        if hasattr(self, "layer_panel") and self.layer_panel and self.layer_panel.lock_mode:
            lock_mode_was_active = True
            self.layer_panel._suppress_lock_mode_temporarily = True

        self.update_mode("mask")
        self.canvas.set_mode("mask")
        
        # Restore lock mode behavior if it was active
        if lock_mode_was_active:
            self.layer_panel._suppress_lock_mode_temporarily = False

    def handle_mask_created(self, strand1, strand2):
        pass

        # Verify that both strands exist in the canvas
        if strand1 not in self.canvas.strands or strand2 not in self.canvas.strands:
            pass
            return

        # Check if a mask already exists for these strands
        if self.canvas.mask_exists(strand1, strand2):
            pass
            return

        # Create the masked layer
        masked_strand = MaskedStrand(strand1, strand2)
        self.canvas.add_strand(masked_strand)

        # Update the groups
        self.layer_panel.group_layer_manager.update_groups_with_new_strand(masked_strand)

        # Update UI or perform any other necessary actions
        self.update_mode(self.current_mode)  # Refresh the current mode
        
        # Update the layer panel
        if self.layer_panel:
            self.layer_panel.refresh()

        pass

        # Note: The actual creation of the masked strand is now handled in the StrandDrawingCanvas class


    def save_canvas_as_image(self):
            """Save the entire canvas as a PNG image with transparent background, including all layers and masks."""
            filename, _ = QFileDialog.getSaveFileName(self, "Save Canvas as Image", "", "PNG Files (*.png)")
            if filename:
                # Ensure the filename ends with .png
                if not filename.lower().endswith('.png'):
                    filename += '.png'
                
                # Get the size of the canvas
                canvas_size = self.canvas.size()
                
                # Create image 4x larger for maximum quality/crispness
                scale_factor = 4.0
                high_res_size = canvas_size * scale_factor
                
                # Create a transparent image at 4x resolution
                image = QImage(high_res_size, QImage.Format_ARGB32_Premultiplied)
                image.fill(Qt.transparent)
                
                # Create a painter for the image
                painter = QPainter(image)
                
                # Import RenderUtils for high-quality painter setup
                from render_utils import RenderUtils
                
                # Use the same high-quality settings as the canvas display
                RenderUtils.setup_painter(painter, enable_high_quality=True)
                
                # Scale everything up by 4x for high-resolution rendering
                painter.scale(scale_factor, scale_factor)
                
                # Apply zoom and pan transformation to match current canvas view
                canvas_center = QPointF(canvas_size.width() / 2, canvas_size.height() / 2)
                painter.translate(canvas_center)
                
                # Apply pan offset if it exists
                if hasattr(self.canvas, 'pan_offset_x') and hasattr(self.canvas, 'pan_offset_y'):
                    painter.translate(self.canvas.pan_offset_x, self.canvas.pan_offset_y)
                
                # Apply zoom if it's not 1.0
                if hasattr(self.canvas, 'zoom_factor') and self.canvas.zoom_factor != 1.0:
                    painter.scale(self.canvas.zoom_factor, self.canvas.zoom_factor)
                
                painter.translate(-canvas_center)
                
                # Custom painting method to draw all strands and masks
                def paint_canvas(painter):
                    # Draw the grid if it's visible
                    if self.canvas.show_grid:
                        self.canvas.draw_grid(painter)
                    
                    # Draw all strands in their current order
                    for strand in self.canvas.strands:
                        if strand == self.canvas.selected_strand:
                            self.canvas.draw_highlighted_strand(painter, strand)
                        else:
                            strand.draw(painter, skip_painter_setup=True)
                    
                    # Draw the current strand if it exists
                    if self.canvas.current_strand:
                        self.canvas.current_strand.draw(painter, skip_painter_setup=True)
                    
                    # Draw strand names if enabled
                    if self.canvas.should_draw_names:
                        for strand in self.canvas.strands:
                            self.canvas.draw_strand_label(painter, strand)

                # Perform the custom painting (as one paint pass, like a repaint of
                # the canvas: a chain of attached strands is walked once for its pattern)
                from strand_style import paint_pass
                with paint_pass():
                    paint_canvas(painter)
                
                # End painting
                painter.end()
                
                # Save the image
                image.save(filename)
                pass

    def open_advanced_export(self):
        """Advanced Export: batch PNG, native SVG and multi-page PDF of the
        open tabs or of project files (src/export). Nothing about the
        window changes: tabs, selection, undo history, zoom and pan stay."""
        if not self.advanced_export_button.isEnabled():
            return None
        from export.export_manager import open_advanced_export
        return open_advanced_export(self)

    def _retranslate_advanced_export(self):
        if not hasattr(self, 'advanced_export_button'):
            return
        from export_translations import export_text
        language = getattr(self, 'language_code', 'en')
        self.advanced_export_button.setText(export_text(language, 'advanced_export_button'))
        self.advanced_export_button.setToolTip(export_text(language, 'advanced_export_tooltip'))

    def handle_color_change(self, set_number, color):
        self.canvas.update_color_for_set(set_number, color)
        self.layer_panel.update_colors_for_set(set_number, color)

    def create_masked_layer(self, layer1_index, layer2_index):
        pass
        layer1 = self.canvas.strands[layer1_index]
        layer2 = self.canvas.strands[layer2_index]
        
        masked_strand = MaskedStrand(layer1, layer2)
        self.canvas.add_strand(masked_strand)
        
        button = self.layer_panel.add_masked_layer_button(layer1_index, layer2_index)
        button.color_changed.connect(self.handle_color_change)
        
        pass

        # Update the groups with the new masked strand
        pass
        self.layer_panel.group_layer_manager.update_groups_with_new_strand(masked_strand)
        
        self.canvas.update()
        self.update_mode(self.current_mode)

        pass

    def restore_selection(self):
        if self.layer_panel.last_selected_index is not None:
            self.select_strand(self.layer_panel.last_selected_index)

    def set_view_mode(self):
        """Set View Mode - look only mode for camera navigation without editing."""
        # --- SAFETY: Temporarily suppress lock mode behavior during mode switching ---
        lock_mode_was_active = False
        if hasattr(self, "layer_panel") and self.layer_panel and self.layer_panel.lock_mode:
            lock_mode_was_active = True
            self.layer_panel._suppress_lock_mode_temporarily = True

        self.update_mode("view")
        self.canvas.set_mode("view")

        # Restore lock mode behavior if it was active
        if lock_mode_was_active:
            self.layer_panel._suppress_lock_mode_temporarily = False

    def set_select_mode(self):
        # --- SAFETY: Temporarily suppress lock mode behavior during mode switching ---
        lock_mode_was_active = False
        if hasattr(self, "layer_panel") and self.layer_panel and self.layer_panel.lock_mode:
            lock_mode_was_active = True
            self.layer_panel._suppress_lock_mode_temporarily = True

        self.update_mode("select")
        self.canvas.set_mode("select")

        # Restore lock mode behavior if it was active
        if lock_mode_was_active:
            self.layer_panel._suppress_lock_mode_temporarily = False
        
    def update_mode(self, mode):
        # Safety guard: if someone tries to switch back to "angle_adjust" after the mode
        # has already been exited (canvas.is_angle_adjusting == False) we ignore it and
        # fall back to the previous/attach mode. This prevents the Angle/Length button
        # from getting re-checked visually after it has been deselected.
        if mode == "angle_adjust" and not getattr(self.canvas, "is_angle_adjusting", False):
            pass
            mode = getattr(self, "previous_mode", "attach")
        
        # Don't call confirm_adjustment here since it's handled by the angle adjustment dialog
        # The angle_adjust_mode itself calls update_mode when it finishes
        
        self.current_mode = mode
        self.canvas.set_mode(mode)
        self.update_button_states(mode)

        # Update button states based on mode
        if mode == "view":
            self.view_button.setEnabled(False)
            self.attach_button.setEnabled(True)
            self.move_button.setEnabled(True)
            self.angle_adjust_button.setEnabled(True)
            self.select_strand_button.setEnabled(True)
            self.rotate_button.setEnabled(True)
        elif mode == "select":
            self.view_button.setEnabled(True)
            self.attach_button.setEnabled(True)
            self.move_button.setEnabled(True)
            self.angle_adjust_button.setEnabled(True)  # Keep enabled
            self.select_strand_button.setEnabled(False)
            self.rotate_button.setEnabled(True)
        elif mode == "attach":
            self.view_button.setEnabled(True)
            self.attach_button.setEnabled(False)
            self.move_button.setEnabled(True)
            self.angle_adjust_button.setEnabled(True)  # Keep enabled
            self.select_strand_button.setEnabled(True)
            self.rotate_button.setEnabled(True)
        elif mode == "move":
            self.view_button.setEnabled(True)
            self.attach_button.setEnabled(True)
            self.move_button.setEnabled(False)
            self.angle_adjust_button.setEnabled(True)  # Keep enabled
            self.select_strand_button.setEnabled(True)
            self.rotate_button.setEnabled(True)
        elif mode == "angle_adjust":
            self.view_button.setEnabled(True)
            self.attach_button.setEnabled(True)
            self.move_button.setEnabled(True)
            self.angle_adjust_button.setEnabled(True)  # Keep enabled
            self.select_strand_button.setEnabled(True)
            self.rotate_button.setEnabled(True)
        elif mode == "mask":
            self.view_button.setEnabled(True)
            self.attach_button.setEnabled(True)
            self.move_button.setEnabled(True)
            self.angle_adjust_button.setEnabled(True)  # Keep enabled
            self.select_strand_button.setEnabled(True)
            self.rotate_button.setEnabled(True)
        elif mode == "new_strand":
            self.view_button.setEnabled(True)
            self.attach_button.setEnabled(True)
            self.move_button.setEnabled(True)
            self.angle_adjust_button.setEnabled(True)  # Keep enabled
            self.select_strand_button.setEnabled(True)
            self.rotate_button.setEnabled(True)
        elif mode == "rotate":
            self.view_button.setEnabled(True)
            self.attach_button.setEnabled(True)
            self.move_button.setEnabled(True)
            self.angle_adjust_button.setEnabled(True)  # Keep enabled
            self.select_strand_button.setEnabled(True)
            self.rotate_button.setEnabled(False)
        elif mode == "control_points":
            self.toggle_control_points_button.setEnabled(False)

        # Always keep angle_adjust_button visible and enabled
        self.angle_adjust_button.setVisible(True)
        self.angle_adjust_button.setEnabled(True)

        if self.canvas.selected_strand_index is not None:
            self.canvas.highlight_selected_strand(self.canvas.selected_strand_index)

    def deselect_angle_adjust_button(self):
        # This method is no longer needed, but we'll keep it empty for compatibility
        self.unpress_angle_adjust_button()

    def eventFilter(self, obj, event):
        """Filter events to catch keyboard shortcuts before they reach child widgets."""
        # The toolbar wraps or unwraps from the canvas column's width, which
        # changes on splitter drags and panel re-sizing as well as on window
        # resizes, so follow the column itself.
        if event.type() == QEvent.Resize and obj is getattr(self, 'left_widget', None):
            self._apply_toolbar_rows()
        if event.type() in (QEvent.KeyPress, QEvent.KeyRelease, QEvent.ShortcutOverride):
            # Typing in a text box (the agent's prompt, a layer rename, a
            # number field) keeps every key: Space types a space, Z and X
            # type letters instead of undoing.
            if self._typing_into(obj):
                return super().eventFilter(obj, event)
            # Handle undo/redo keyboard shortcuts globally
            if event.type() == QEvent.KeyPress:
                # Prevent auto-repeat: only trigger on first press, not when holding keys
                if not event.isAutoRepeat():
                    # Check if the target widget belongs to this window
                    if obj and hasattr(obj, 'window'):
                        target_window = obj.window()
                        if target_window is self:
                            # Undo: Z key - programmatically click the button to match exact behavior
                            if event.key() == Qt.Key_Z and event.modifiers() == Qt.NoModifier:
                                if hasattr(self, 'layer_panel') and hasattr(self.layer_panel, 'undo_redo_manager'):
                                    manager = self.layer_panel.undo_redo_manager
                                    if manager.undo_button and manager.undo_button.isEnabled():
                                        manager.undo_button.click()
                                        event.accept()
                                        return True

                            # Redo: X key - programmatically click the button to match exact behavior
                            elif event.key() == Qt.Key_X and event.modifiers() == Qt.NoModifier:
                                if hasattr(self, 'layer_panel') and hasattr(self.layer_panel, 'undo_redo_manager'):
                                    manager = self.layer_panel.undo_redo_manager
                                    if manager.redo_button and manager.redo_button.isEnabled():
                                        manager.redo_button.click()
                                        event.accept()
                                        return True

            if event.key() == Qt.Key_Space and event.modifiers() == Qt.NoModifier:
                # Check if the target widget (obj) belongs to this window
                if obj and hasattr(obj, 'window'):
                    target_window = obj.window()
                    if target_window is self:
                        # This event is for a widget in our window, intercept it
                        if event.type() == QEvent.KeyPress:
                            if hasattr(self, 'layer_panel') and hasattr(self.layer_panel, 'toggle_pan_mode'):
                                self.layer_panel.toggle_pan_mode()
                        event.accept()
                        return True  # Swallow all Space events so focused buttons never activate

        # Let other events pass through
        return super().eventFilter(obj, event)

    @staticmethod
    def _typing_into(obj):
        """Whether a key event for obj belongs to a text field the person is typing in."""
        for widget in (obj, QApplication.focusWidget()):
            if isinstance(widget, (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox)):
                if not widget.isReadOnly():
                    return True
            elif isinstance(widget, QComboBox) and widget.isEditable():
                return True
        return False

    def toggle_agent(self):
        """Ctrl+J: show or hide the agent, unless Settings > Models has turned it off."""
        if self.agent_button.isVisible():
            self.agent_panel.set_open(not self.agent_panel.is_open())
            # the AI button's own sound, as a click on it would play
            sound_manager.play('agent_panel_on' if self.agent_panel.is_open() else 'agent_panel_off')

    def set_agent_on(self, on):
        """Settings > Models, the one switch for the agent: on, its button is in the toolbar;
        off, the button goes and its panel with it."""
        self.agent_button.setVisible(on)
        if not on:
            self.agent_panel.set_open(False)
        # On again: the button is back, the panel stays closed until it is pressed.
        self._toolbar_two_rows = None  # measure the toolbar again
        self._apply_toolbar_rows()

    def _click_with_sound(self, button):
        """Click a layer panel button from its shortcut, with the sound a mouse click plays."""
        if getattr(self, 'sound_filter', None) is not None:
            self.sound_filter.play_click(button)
        button.click()

    def keyPressEvent(self, event):
        """Handle key press events, specifically Escape to exit mask edit mode."""
        
        # Handle custom shortcuts
        if not event.isAutoRepeat():
            # 'n' for New Strand
            if event.key() == Qt.Key_N and event.modifiers() == Qt.NoModifier:
                if hasattr(self, 'layer_panel') and self.layer_panel:
                    # Simulate button click to respect enabled/disabled state
                    self.layer_panel.add_new_strand_button.click()
                    event.accept()
                    return

            # '1' for Draw Names
            if event.key() == Qt.Key_1 and event.modifiers() == Qt.NoModifier:
                if hasattr(self, 'layer_panel') and self.layer_panel:
                    # Simulate button click to respect enabled/disabled state
                    self._click_with_sound(self.layer_panel.draw_names_button)
                    event.accept()
                    return

            # 'l' for Lock Layers
            if event.key() == Qt.Key_L and event.modifiers() == Qt.NoModifier:
                if hasattr(self, 'layer_panel') and self.layer_panel:
                    # Use click() to properly toggle the checkable button state
                    # which toggle_lock_mode relies on
                    self._click_with_sound(self.layer_panel.lock_layers_button)
                    event.accept()
                    return
            
            # 'd' for Delete Strand
            if event.key() == Qt.Key_D and event.modifiers() == Qt.NoModifier:
                if hasattr(self, 'layer_panel') and self.layer_panel:
                    # Simulate button click to respect enabled/disabled state
                    self._click_with_sound(self.layer_panel.delete_strand_button)
                    event.accept()
                    return

            # 'a' for Deselect All
            if event.key() == Qt.Key_A and event.modifiers() == Qt.NoModifier:
                if hasattr(self, 'layer_panel') and self.layer_panel:
                    # Simulate button click to respect enabled/disabled state
                    self._click_with_sound(self.layer_panel.deselect_all_button)
                    event.accept()
                    return

        if event.key() == Qt.Key_Escape:
            # Check if we are in mask edit mode using the layer panel's flag
            if hasattr(self, 'layer_panel') and self.layer_panel.mask_editing:
                pass
                self.layer_panel.exit_mask_edit_mode()
                _ = translations[self.language_code]
                self.canvas.exit_mask_edit_mode()
                event.accept() # Indicate the event was handled
                return # Stop further processing

        # Debug key combination: Ctrl+Shift+D to clear canvas suppression flags
        elif event.key() == Qt.Key_D and event.modifiers() == (Qt.ControlModifier | Qt.ShiftModifier):
            if hasattr(self.canvas, 'clear_suppression_flags'):
                self.canvas.clear_suppression_flags()
                self.canvas.update()  # Force a repaint
                pass
                event.accept()
                return

        # Call the base class implementation for other keys
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        super().keyReleaseEvent(event)
        self.layer_panel.keyReleaseEvent(event)

    def set_attach_mode(self):
        # --- SAFETY: Temporarily suppress lock mode behavior during mode switching ---
        # This prevents the programmatic selection from being interpreted as a lock/unlock action
        # while preserving the lock mode state and locked layers
        lock_mode_was_active = False
        if hasattr(self, "layer_panel") and self.layer_panel and self.layer_panel.lock_mode:
            lock_mode_was_active = True
            # Temporarily suppress lock mode behavior without changing UI state
            self.layer_panel._suppress_lock_mode_temporarily = True

        # Now proceed with the normal Attach-Mode activation
        self.update_mode("attach")
        self.canvas.set_mode("attach")  # Explicitly set the canvas mode
        if self.canvas.last_selected_strand_index is not None:
            # Use emit_signal=False to prevent recursion back to layer_panel
            self.select_strand(self.canvas.last_selected_strand_index, emit_signal=False)
        
        # Restore lock mode behavior if it was active
        if lock_mode_was_active:
            self.layer_panel._suppress_lock_mode_temporarily = False
        
        # Ensure the attach button is checked and others are unchecked
        self.view_button.setChecked(False)
        self.attach_button.setChecked(True)
        self.move_button.setChecked(False)
        self.rotate_button.setChecked(False)
        self.select_strand_button.setChecked(False)
        self.angle_adjust_button.setChecked(False)

    def set_move_mode(self):
        # --- SAFETY: Temporarily suppress lock mode behavior during mode switching ---
        lock_mode_was_active = False
        if hasattr(self, "layer_panel") and self.layer_panel and self.layer_panel.lock_mode:
            lock_mode_was_active = True
            self.layer_panel._suppress_lock_mode_temporarily = True

        self.update_mode("move")
        self.canvas.last_selected_strand_index = self.canvas.selected_strand_index
        
        # Highlight the selected attached strand immediately
        if self.canvas.selected_strand and isinstance(self.canvas.selected_strand, AttachedStrand):
            self.canvas.selected_attached_strand = self.canvas.selected_strand
            self.canvas.selected_attached_strand.start_selected = True
        else:
            self.canvas.selected_attached_strand = None
        
        # Restore lock mode behavior if it was active
        if lock_mode_was_active:
            self.layer_panel._suppress_lock_mode_temporarily = False
        
        self.canvas.update()  # Force an update of the canvas


    def create_new_strand(self):
        if self.canvas.is_angle_adjusting:
            self.canvas.toggle_angle_adjust_mode(self.canvas.selected_strand)
        
        set_number = max(self.canvas.strand_colors.keys(), default=0) + 1
        
        if set_number not in self.canvas.strand_colors:
            self.canvas.strand_colors[set_number] = self.canvas.default_strand_color
        
        self.canvas.start_new_strand_mode(set_number)
        
        # Ensure UI buttons are synchronized with the zoom-consistent state
        self._sync_mode_buttons_for_new_strand()
        
        pass
        
        self.layer_state_manager.save_current_state()

    def _sync_mode_buttons_for_new_strand(self):
        """
        Synchronize UI buttons to ensure consistent state during new strand creation
        regardless of zoom level. Also saves current button states to restore later.
        """
        # Save current button states for restoration later
        self._save_button_states()
        
        # Keep control points button state as-is (don't force it OFF during creation)
        # Control points are helpful during strand creation for positioning
        # if hasattr(self, 'toggle_control_points_button'):
        #     self.toggle_control_points_button.setChecked(False)
        
        # Ensure view mode button is OFF
        if hasattr(self, 'view_button'):
            self.view_button.setChecked(False)

        # Ensure angle adjust button is OFF
        if hasattr(self, 'angle_adjust_button'):
            self.angle_adjust_button.setChecked(False)

        # Ensure attach mode button is OFF
        if hasattr(self, 'attach_button'):
            self.attach_button.setChecked(False)

        # Ensure move mode button is OFF
        if hasattr(self, 'move_button'):
            self.move_button.setChecked(False)

        # Ensure the layer panel's New Mask (mask mode) is OFF
        if hasattr(self, 'layer_panel') and hasattr(self.layer_panel, 'set_new_mask_active'):
            self.layer_panel.set_new_mask_active(False)

        # Ensure rotate mode button is OFF
        if hasattr(self, 'rotate_button'):
            self.rotate_button.setChecked(False)

        pass

    def _save_button_states(self):
        """Save current button states for restoration after strand creation."""
        if not hasattr(self, '_pre_creation_button_states'):
            self._pre_creation_button_states = {}

        # Save button states (except control points which we preserve during creation)
        # Control points button state is preserved as-is during strand creation
        # if hasattr(self, 'toggle_control_points_button'):
        #     self._pre_creation_button_states['control_points'] = self.toggle_control_points_button.isChecked()
        if hasattr(self, 'view_button'):
            self._pre_creation_button_states['view'] = self.view_button.isChecked()
        if hasattr(self, 'angle_adjust_button'):
            self._pre_creation_button_states['angle_adjust'] = self.angle_adjust_button.isChecked()
        if hasattr(self, 'attach_button'):
            self._pre_creation_button_states['attach'] = self.attach_button.isChecked()
        if hasattr(self, 'move_button'):
            self._pre_creation_button_states['move'] = self.move_button.isChecked()
        if hasattr(self, 'rotate_button'):
            self._pre_creation_button_states['rotate'] = self.rotate_button.isChecked()

        pass

    def _restore_button_states(self):
        """Restore button states that were saved before strand creation."""
        if not hasattr(self, '_pre_creation_button_states') or not self._pre_creation_button_states:
            pass
            return

        states = self._pre_creation_button_states

        # Restore button states (control points were preserved, so no need to restore)
        # Control points button state was never changed during strand creation
        # if hasattr(self, 'toggle_control_points_button') and 'control_points' in states:
        #     self.toggle_control_points_button.setChecked(states['control_points'])
        if hasattr(self, 'view_button') and 'view' in states:
            self.view_button.setChecked(states['view'])
        if hasattr(self, 'angle_adjust_button') and 'angle_adjust' in states:
            self.angle_adjust_button.setChecked(states['angle_adjust'])
        if hasattr(self, 'attach_button') and 'attach' in states:
            self.attach_button.setChecked(states['attach'])
        if hasattr(self, 'move_button') and 'move' in states:
            self.move_button.setChecked(states['move'])
        if hasattr(self, 'rotate_button') and 'rotate' in states:
            self.rotate_button.setChecked(states['rotate'])

        # Clear saved states
        self._pre_creation_button_states = {}

        pass

    def toggle_angle_adjust_mode(self):
        if self.canvas.selected_strand:
            if isinstance(self.canvas.selected_strand, MaskedStrand):
                return
            
            if self.canvas.is_angle_adjusting:
                # Exit angle adjust mode
                self.canvas.angle_adjust_mode.confirm_adjustment()
                self.update_mode(self.previous_mode)  # Return to previous mode
            else:
                # Enter angle adjust mode
                self.previous_mode = self.current_mode  # Store the current mode
                self.canvas.toggle_angle_adjust_mode(self.canvas.selected_strand)
                self.update_mode("angle_adjust")
        else:
            pass

    def select_strand(self, index, emit_signal=True):
        if self.canvas.is_angle_adjusting:
            self.canvas.toggle_angle_adjust_mode(self.canvas.selected_strand)
        
        if index is None or index == -1:
            self.canvas.clear_selection()
            if emit_signal:
                self.layer_panel.clear_selection()
        elif self.canvas.selected_strand_index != index:
            self.canvas.select_strand(index)
            if emit_signal:
                self.layer_panel.select_layer(index, emit_signal=False)
        
        # Don't call update_mode here to avoid recursion

    def handle_canvas_strand_selection(self, index):
        self.select_strand(index, emit_signal=True)
        # Update the mode after selection, if necessary
        if self.current_mode == "select":
            self.update_mode("attach")  # or any other appropriate mode


    def delete_strand(self, index):
            if 0 <= index < len(self.canvas.strands):
                strand_to_delete = self.canvas.strands[index]
                strand_name = strand_to_delete.layer_name
                pass

                # Find the correct strand in the canvas based on the layer name
                strand_index = next((i for i, s in enumerate(self.canvas.strands) if s.layer_name == strand_name), None)
                
                if strand_index is not None:
                    strand = self.canvas.strands[strand_index]
                    pass

                    set_number = strand.set_number
                    is_main_strand = strand.layer_name.split('_')[1] == '1'
                    is_attached_strand = isinstance(strand, AttachedStrand)

                    strands_to_remove = [strand]
                    if is_main_strand:
                        strands_to_remove.extend([s for s in self.canvas.strands if s.set_number == set_number and s != strand])

                    # Delete masks that are directly related to the deleted strand
                    masks_to_delete = []
                    for s in self.canvas.strands:
                        if isinstance(s, MaskedStrand):
                            if strand.layer_name in s.layer_name.split('_'):
                                masks_to_delete.append(s)
                                pass

                    # Remove the strands and masks
                    for s in strands_to_remove + masks_to_delete:
                        self.canvas.remove_strand(s)
                        pass

                    # Collect indices of removed strands and masks
                    removed_indices = [i for i, s in enumerate(self.canvas.strands) if s in strands_to_remove + masks_to_delete]

                    # Update the layer panel without renumbering
                    self.layer_panel.update_after_deletion(set_number, removed_indices, is_main_strand, renumber=False)

                    # Ensure correct state of the canvas
                    self.canvas.force_redraw()

                    # Clear any selection
                    self.canvas.clear_selection()

                    # Update the mode to maintain consistency
                    self.update_mode(self.current_mode)

                    # Save the current state after deletion
                    self.layer_state_manager.save_current_state()

                    pass
                else:
                    pass
            else:
                pass

    def start_resize(self, event):
        self.resize_start = event.pos()

    def do_resize(self, event):
        if hasattr(self, 'resize_start'):
            delta = event.pos().x() - self.resize_start.x()
            sizes = self.splitter.sizes()
            sizes[0] += delta
            sizes[1] -= delta
            self.splitter.setSizes(sizes)

    def stop_resize(self, event):
        if hasattr(self, 'resize_start'):
            del self.resize_start

    def update_locked_layers(self, locked_layers, lock_mode_active):
        self.canvas.move_mode.set_locked_layers(locked_layers, lock_mode_active)


    def load_session(self, data, filename=None, asked_about_active=False):
        """Open a session file: its tabs take the place of the open ones.

        Tabs with unsaved changes are named first, and the user can back out.
        ``asked_about_active`` skips the active tab in that question, for Load,
        which has just asked about it. Returns True when the tabs were opened."""
        tm = self.tab_manager
        _ = translations[self.language_code]
        unsaved = [t for t in tm.tabs if t.dirty
                   and not (asked_about_active and t.id == tm.active_tab_id)]
        if unsaved:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Warning)
            box.setWindowTitle(_['unsaved_tab_title'])
            box.setTextFormat(Qt.PlainText)
            box.setText("%s\n\n%s" % (
                _['session_unsaved_tabs'],
                "\n".join("\u2022 " + tm.title_for(t) for t in unsaved)))
            open_btn = box.addButton(_['open_anyway'], QMessageBox.DestructiveRole)
            cancel_btn = box.addButton(_['cancel'], QMessageBox.RejectRole)
            box.setDefaultButton(cancel_btn)
            box.setEscapeButton(cancel_btn)
            if self.language_code == 'he':
                box.setLayoutDirection(Qt.RightToLeft)
            try:
                box.exec_()
                go_on = box.clickedButton() is open_btn
            finally:
                box.deleteLater()
            if not go_on:
                return False

        if not tm.replace_with_session(data, filename):
            return False
        if filename:
            self._session_path = filename
        # Several tabs came in: show the tab bar, or only one of them is visible
        if len(tm.tabs) > 1 and hasattr(self, 'tab_edge') and not self.tab_edge.isVisible():
            self.tab_edge.show_edge()
            self.tabs_button.setChecked(True)
        return True

    def save_tabs(self):
        """What the Save button and Ctrl+S do. With one tab open, save it as
        before. With several, ask which tabs to save (all ticked to begin
        with) and write them into one session file; Load brings them back
        together. One ticked tab is saved as an ordinary single-tab project.

        Returns True only when a file was written."""
        tm = getattr(self, 'tab_manager', None)
        if tm is None or len(tm.tabs) < 2:
            return self.save_project()
        # Every tab is written from its snapshot in memory: bring the active
        # tab's up to date (this also ends a mask edit in progress).
        if not tm.capture_for_save():
            return False

        from save_tabs_dialog import ask_which_tabs
        tabs = [{'id': t.id, 'title': tm.title_for(t), 'layers': tm.tab_layer_count(t.id),
                 'dirty': t.dirty, 'active': t.id == tm.active_tab_id} for t in tm.tabs]
        chosen = ask_which_tabs(tabs, self.language_code, self.current_theme, self)
        if not chosen:
            return False
        if len(chosen) == 1:
            return self.export_tab(chosen[0])

        _ = translations[self.language_code]
        filename = self._ask_json_filename(_['save_tabs_title'], getattr(self, '_session_path', '') or '')
        if not filename:
            return False
        if not write_json(filename, tm.session_file_data(chosen)):
            QMessageBox.warning(self, _['save_tabs_title'], _['save_failed'])
            return False
        self._session_path = filename
        # Tabs left out of a file that held them are unsaved again (see
        # TabManager.file_written): their dot comes back on the tab.
        tm.mark_tabs_saved(chosen, filename)
        sound_manager.play('save_done')
        return True

    def export_tab(self, tab_id):
        """Save one tab on its own, as an ordinary single-tab project file
        (the tab's export icon and "Export tab..." in its right-click menu).
        A tab in the background is written from its snapshot in memory, with
        no need to switch to it. Returns True only when a file was written."""
        tm = getattr(self, 'tab_manager', None)
        if tm is None or tab_id == tm.active_tab_id:
            return self.save_project()
        session = tm.find(tab_id)
        if session is None:
            return False
        data = tm.tab_file_data(tab_id)
        _ = translations[self.language_code]
        filename = self._ask_json_filename(_['export_tab'], tm.title_for(session))
        if not filename:
            return False
        if not write_json(filename, data):
            QMessageBox.warning(self, _['export_tab'], _['save_failed'])
            return False
        # Written over a session file: the other tabs it held are unsaved again
        tm.file_written(filename)
        tm.mark_tab_saved(tab_id, filename)
        sound_manager.play('save_done')
        return True

    def _ask_json_filename(self, title, suggestion=''):
        """Ask where to save a .json file; '' when the dialog was cancelled."""
        filename, _selected = QFileDialog.getSaveFileName(self, title, suggestion, "JSON Files (*.json)")
        return filename

    def save_project(self):
        """Save the active project. Returns True only when a file was actually
        written; False if the user canceled the dialog or the write failed.
        Callers (e.g. close/load prompts) rely on this to avoid discarding work
        when a save is canceled."""
        filename, _ = QFileDialog.getSaveFileName(self, "Save Project", "", "JSON Files (*.json)")
        if not filename:
            return False

        # Attempt to export the full undo/redo history so that it can be
        # restored on load.  If that fails for any reason we fall back to
        # saving just the current canvas state (previous behaviour).
        undo_mgr = getattr(self.layer_panel, 'undo_redo_manager', None)
        # The drawing settings go into the file so it opens looking the same.
        project_settings = capture_project_settings(self.canvas, self.settings_dialog)

        def write(target):
            if undo_mgr and undo_mgr.export_history(target, project_settings=project_settings):
                return True
            # Fallback: save only the current snapshot
            try:
                groups = self.group_layer_manager.get_group_data()
                save_strands(self.canvas.strands, groups, target, self.canvas,
                             project_settings=project_settings)
                return True
            except Exception:
                return False

        # Written beside the chosen file, which it replaces only once complete:
        # a save that fails part-way must not empty a file that held good work
        # (a session file's other tabs included).
        saved = write_then_replace(filename, write)

        # Tabs feature: the active tab is now saved (clean) and titled after the file.
        if saved and hasattr(self, 'tab_manager'):
            # Written over a session file: the other tabs it held are unsaved again
            self.tab_manager.file_written(filename)
            self.tab_manager.mark_active_saved(filename)
        if saved:
            sound_manager.play('save_done')
        return saved
    def edit_group_angles(self, group_name):
        group_data = self.canvas._resolve_group_strands(group_name)
        if group_data:
            dialog = StrandAngleEditDialog(group_name, group_data, canvas=self.canvas)
            dialog.angle_changed.connect(self.canvas.update_strand_angle)
            dialog.exec_()
    def set_control_points_mode(self):
        # Make sure we switch to an actual mode object rather than a string.
        self.canvas.toggle_control_points() 


    def set_rotate_mode(self):
        # --- SAFETY: Temporarily suppress lock mode behavior during mode switching ---
        lock_mode_was_active = False
        if hasattr(self, "layer_panel") and self.layer_panel and self.layer_panel.lock_mode:
            lock_mode_was_active = True
            self.layer_panel._suppress_lock_mode_temporarily = True

        self.update_mode("rotate")
        self.canvas.set_mode("rotate")
        
        # Restore lock mode behavior if it was active
        if lock_mode_was_active:
            self.layer_panel._suppress_lock_mode_temporarily = False

    def exit_mask_edit_mode(self):
        """Handle exiting mask edit mode: back to the mode Edit Mask was
        started from (Select when that mode can't simply be resumed)."""
        # Re-enable first, so the mode below sets its own button states
        self.enable_all_mainwindow_buttons()

        mode = getattr(self, 'mode_before_mask_edit', None)
        if mode not in ('attach', 'move', 'select', 'view', 'rotate', 'mask'):
            mode = 'select'
        self.update_mode(mode)

    def set_language(self, language_code):
        """Set the application language and update all UI elements."""
        self.language_code = language_code

        # Update the language code in all components
        self.canvas.language_code = language_code
        self.layer_panel.set_language(language_code)

        if self.settings_dialog:
            self.settings_dialog.current_language = language_code
            self.settings_dialog.language_code = language_code

        # Update translations in UI elements
        self.translate_ui()
        self.canvas.update_translations()
        self.layer_panel.translate_ui()
        if self.settings_dialog.isVisible():
            self.settings_dialog.update_translations()

        # Mirror the whole main window for RTL languages (Hebrew) so the layer
        # panel sits on the left, canvas on the right, and the toolbar buttons
        # flow right-to-left. Switching back to any LTR language restores the
        # original arrangement.
        self.update_layout_direction()

        # Tabs feature: refresh "Untitled N" titles and re-layout the tab edge
        # for the new language (RTL grip/+/tab ordering for Hebrew).
        if hasattr(self, 'tab_manager'):
            self.tab_manager.retranslate()

        # The new labels have different widths, so the toolbar rows and gaps
        # have to be re-derived: German needs the tight end where English
        # does not, and may need the second row on a narrow window.
        self._apply_toolbar_rows()
        self._apply_toolbar_spacing()

        pass

    def update_layout_direction(self):
        """Flip main window layout direction based on the active language.

        Hebrew -> Qt.RightToLeft: the main QSplitter reverses, putting the
        layer_panel on the left and the canvas/toolbar on the right; the
        toolbar QHBoxLayout and the layer_panel's inner splitter also flip
        automatically. Canvas stays LTR so its painting coordinates and any
        child widgets are unaffected.
        """
        is_rtl = (self.language_code == 'he')
        direction = Qt.RightToLeft if is_rtl else Qt.LeftToRight
        self.setLayoutDirection(direction)
        if hasattr(self, 'canvas') and self.canvas is not None:
            self.canvas.setLayoutDirection(Qt.LeftToRight)
    def translate_ui(self):
        """Update the UI texts to the selected language."""
        _ = translations[self.language_code]
        self.translations = _  # Store the translations for later use

        # Update window title
        self.setWindowTitle(_['main_window_title'])

        # Update button texts
        self.view_button.setText(_['view_mode'])
        self.attach_button.setText(_['attach_mode'])
        self.move_button.setText(_['move_mode'])
        self.rotate_button.setText(_['rotate_mode'])
        self.toggle_grid_button.setText(_['toggle_grid'])
        self.angle_adjust_button.setText(_['angle_adjust_mode'])
        self.select_strand_button.setText(_['select_mode'])
        self.save_button.setText(_['save'])
        self.load_button.setText(_['load'])
        self.save_image_button.setText(_['save_image'])
        self._retranslate_advanced_export()
        self.layer_state_button.setText(_['layer_state'])
        self.toggle_control_points_button.setText(_['toggle_control_points'])
        self.toggle_shadow_button.setText(_['toggle_shadow'])
        if hasattr(self, 'tabs_button'):
            self.tabs_button.setText(_['tabs'])
            self.tabs_button.setToolTip(_['tabs'])

        # Update settings button tooltip or text
        self.settings_button.setToolTip(_['settings'])

        # Update any other UI elements as needed
        # ...

        # Apply translations to other UI components
        if hasattr(self.layer_panel, 'translate_ui'):
            self.layer_panel.translate_ui()
        if hasattr(self.canvas, 'update_translations'):
            self.canvas.update_translations()
        if self.settings_dialog.isVisible():
            self.settings_dialog.update_translations()

    def on_toggle_control_points_button_clicked(self, checked):
        """
        Normal logic: checking the button shows control points, unchecking hides them.
        """
        # Set the canvas state to match the button state
        self.canvas.show_control_points = checked
        
        # Call the canvas toggle_control_points method to ensure undo/redo state is saved
        # But avoid double-toggling by temporarily setting the state first
        current_state = self.canvas.show_control_points
        if hasattr(self.canvas, 'toggle_control_points'):
            # Temporarily prevent the toggle from changing the state since we already set it
            # We just want the undo/redo save functionality
            if hasattr(self.canvas, 'undo_redo_manager') and self.canvas.undo_redo_manager:
                # Force immediate save to capture this state change
                self.canvas.undo_redo_manager._last_save_time = 0
                self.canvas.undo_redo_manager.save_state(
                    action='system.setting', source='panel',
                    detail='control points ' + ('on' if current_state else 'off'))
                pass
        
        # Update all strands' control points visibility
        for strand in self.canvas.strands:
            if hasattr(strand, 'show_control_points'):
                strand.show_control_points = current_state
        
        self.canvas.update()

    # NEW: Add these methods in MainWindow to disable/enable all buttons
    def disable_all_mainwindow_buttons(self):
        """Disable all main window buttons so they cannot be pressed."""
        for button in [
            self.view_button,
            self.attach_button,
            self.move_button,
            self.rotate_button,
            self.toggle_grid_button,
            self.angle_adjust_button,
            self.select_strand_button,
            self.save_button,
            self.load_button,
            self.save_image_button,
            self.advanced_export_button,
            self.toggle_control_points_button,
            self.settings_button,
            self.layer_state_button
        ]:
            button.setEnabled(False)

    def enable_all_mainwindow_buttons(self):
        """Re-enable all main window buttons."""
        for button in [
            self.view_button,
            self.attach_button,
            self.move_button,
            self.rotate_button,
            self.toggle_grid_button,
            self.angle_adjust_button,
            self.select_strand_button,
            self.save_button,
            self.load_button,
            self.save_image_button,
            self.advanced_export_button,
            self.toggle_control_points_button,
            self.settings_button,
            self.layer_state_button
        ]:
            button.setEnabled(True)

    def closeEvent(self, event):
        """Clean up hidden dialog refs and orphaned top-level widgets to
        prevent crashes ("OpenStrandStudio quit unexpectedly" on macOS /
        access violation on Windows) during application shutdown.

        Background: group_layers.create_group(...) intentionally does NOT
        call deleteLater() on its strand-selection / name-input dialogs
        (see the comments there about Windows access violations while
        pending events still reference the dialog's children).  Instead
        the dialogs are hidden, reparented to None (making them orphaned
        top-level widgets owned by QApplication) and kept alive in
        ``group_layer_manager._dialog_refs``.  If those dialogs survive
        until QApplication shutdown, Qt may destroy them in an order
        that interleaves with Python garbage collection, producing a
        hard crash on exit.  We therefore destroy them deterministically
        while a clean event loop is still available.
        """
        # Tabs are in-memory sessions, so quitting drops every dirty tab's work.
        # Warn (block + confirm) before that happens.
        if not self._confirm_close_with_dirty_tabs():
            event.ignore()
            return
        try:
            self._save_tab_edge_position()
        except Exception:
            pass
        try:
            self._cleanup_before_exit()
        except Exception:
            # Never let cleanup raise during shutdown.
            pass
        super().closeEvent(event)

    def _confirm_close_with_dirty_tabs(self):
        """If any tab has unsaved in-memory changes, warn before quitting.

        Returns True to proceed with the close, False to cancel it. The active
        tab's dirty flag is kept current live (undo manager -> mark_active_dirty),
        so the flags are an accurate source of truth without re-capturing."""
        tm = getattr(self, 'tab_manager', None)
        if tm is None:
            return True
        if not any(getattr(t, 'dirty', False) for t in tm.tabs):
            return True
        # The user can opt out of the quit-time "unsaved changes" prompt in
        # Settings; when enabled, quitting proceeds without warning.
        if getattr(getattr(self, 'canvas', None), 'skip_quit_warning', False):
            return True
        _ = translations[self.language_code]
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle(_['unsaved_tab_title'])
        box.setText(_['unsaved_tabs_on_exit'])
        quit_btn = box.addButton(_['quit_anyway'], QMessageBox.DestructiveRole)
        cancel_btn = box.addButton(_['cancel'], QMessageBox.RejectRole)
        box.setDefaultButton(cancel_btn)
        box.setEscapeButton(cancel_btn)
        if self.language_code == 'he':
            box.setLayoutDirection(Qt.RightToLeft)
            # RTL mirrors the (only two) buttons hard against the left edge with
            # no margin, leaving them stranded in this wide dialog. Centering the
            # button row keeps the correct mirrored order while looking balanced.
            from PyQt5.QtWidgets import QDialogButtonBox
            button_box = box.findChild(QDialogButtonBox)
            if button_box is not None:
                button_box.setCenterButtons(True)
        exec_and_free(box)
        return box.clickedButton() is quit_btn

    def _save_tab_edge_position(self):
        """Persist the tab edge position into user_settings.txt on exit.

        Uses a read-modify-write so all other settings lines are preserved
        (the settings dialog owns the rest of the file)."""
        if not hasattr(self, 'tab_edge'):
            return
        value = self.tab_edge.get_position_setting()

        app_name = "OpenStrandStudio"
        if sys.platform.startswith('darwin'):
            program_data_dir = os.path.expanduser('~/Library/Application Support')
        else:
            program_data_dir = os.environ.get('APPDATA', '')
        settings_dir = os.path.join(program_data_dir, app_name)
        try:
            os.makedirs(settings_dir, exist_ok=True)
        except Exception:
            return
        file_path = os.path.join(settings_dir, 'user_settings.txt')

        lines = []
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = [ln.rstrip('\n') for ln in f
                             if not ln.startswith('TabEdgePosition:')]
            except Exception:
                lines = []
        lines.append("TabEdgePosition: %s" % value)
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write("\n".join(lines) + "\n")
        except Exception:
            pass

    def _save_group_panel_rail(self, collapsed):
        """Persist whether the group column is collapsed to its icon rail.

        Written on every toggle, with the same read-modify-write as the tab
        edge position so the settings dialog's own lines are preserved."""
        app_name = "OpenStrandStudio"
        if sys.platform.startswith('darwin'):
            program_data_dir = os.path.expanduser('~/Library/Application Support')
        else:
            program_data_dir = os.environ.get('APPDATA', '')
        settings_dir = os.path.join(program_data_dir, app_name)
        try:
            os.makedirs(settings_dir, exist_ok=True)
        except Exception:
            return
        file_path = os.path.join(settings_dir, 'user_settings.txt')

        lines = []
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = [ln.rstrip('\n') for ln in f
                             if not ln.startswith('GroupPanelRail:')]
            except Exception:
                lines = []
        lines.append("GroupPanelRail: %s" % ('true' if collapsed else 'false'))
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write("\n".join(lines) + "\n")
        except Exception:
            pass

    def _cleanup_before_exit(self):
        """Best-effort teardown of transient widgets and timers."""
        from PyQt5.QtWidgets import QApplication

        glm = getattr(self, 'group_layer_manager', None)
        if glm is not None:
            # Non-modal group shadow editor (created by open_group_shadow_editor).
            shadow_dlg = getattr(glm, '_group_shadow_dialog', None)
            if shadow_dlg is not None:
                # Drop the Python reference first so any late signal
                # delivery cannot find the slot target.
                glm._group_shadow_dialog = None
                self._destroy_dialog_safely(shadow_dlg)

            # Cached strand-selection / naming dialogs kept alive by
            # group_layers to avoid premature deletion while pending
            # tooltip/focus/repaint events still reference them.
            dialog_refs = getattr(glm, '_dialog_refs', None)
            if dialog_refs:
                for dlg in list(dialog_refs):
                    self._destroy_dialog_safely(dlg)
                dialog_refs.clear()

        # Stop the periodic watchdog so its timer thread can't fire
        # after stdout/stderr are closed during interpreter teardown.
        try:
            import faulthandler
            faulthandler.cancel_dump_traceback_later()
        except Exception:
            pass

        # Drain any deleteLater() calls we just queued so the widgets
        # are actually gone before Qt starts shutting the app down.
        try:
            QApplication.sendPostedEvents(None, 0)
            QApplication.processEvents()
        except Exception:
            pass

    def _destroy_dialog_safely(self, dlg):
        """Disconnect signals, hide, and delete a dialog without risking
        a crash if its underlying C++ object is already gone."""
        if dlg is None:
            return
        try:
            # Block signals so any pending queued slot invocations
            # (e.g. canvas.language_changed -> dialog.update_translations)
            # are dropped instead of dispatched on a partly-destroyed
            # widget.
            dlg.blockSignals(True)
        except RuntimeError:
            return
        except Exception:
            pass

        # Explicitly sever the known connection between the canvas and
        # GroupShadowEditorDialog so the canvas can't call into a dead
        # dialog later.
        canvas = getattr(self, 'canvas', None)
        if canvas is not None and hasattr(canvas, 'language_changed'):
            try:
                canvas.language_changed.disconnect(dlg.update_translations)
            except (TypeError, RuntimeError, AttributeError):
                pass

        try:
            dlg.hide()
        except RuntimeError:
            return
        except Exception:
            pass

        try:
            dlg.setParent(None)
        except Exception:
            pass

        try:
            dlg.deleteLater()
        except RuntimeError:
            pass
        except Exception:
            pass
