from PyQt5.QtWidgets import QWidget
from PyQt5.QtCore import Qt, QPointF, QRectF, QPoint, QRect, QSize, pyqtSignal, QTimer
from PyQt5.QtGui import QPainter, QColor, QBrush, QPen, QPainterPath, QFont, QFontMetrics, QImage, QPolygonF, QPalette, QPainterPathStroker, QTransform, QRegion
from render_utils import RenderUtils
import sound_manager
import kept_shadows
from attach_mode import AttachMode
from move_mode import MoveMode
from mask_mode import MaskMode  # Add this import
from select_mode import SelectMode
from strand import Strand
from attached_strand import AttachedStrand
from masked_strand import MaskedStrand
from PyQt5.QtCore import QTimer
from angle_adjust_mode import AngleAdjustMode
from PyQt5.QtWidgets import QWidget, QMenu, QAction
import math
import logging
import traceback
from math import radians, cos, sin, atan2, degrees
from rotate_mode import RotateMode
from view_mode import ViewMode
from PyQt5.QtWidgets import QCheckBox, QLineEdit, QPushButton
import traceback
import os
import sys
from datetime import datetime
from PyQt5.QtCore import QStandardPaths


from translations import translations
# Add this import
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from main_window import MainWindow  # This prevents circular imports

from save_load_manager import save_strands

def _write_selection_debug(log_path, enabled, message):
    if not enabled or not log_path:
        return
    try:
        with open(log_path, 'a', encoding='utf-8') as log_file:
            log_file.write(f"{datetime.now().isoformat()} - {message}\n")
    except Exception:
        pass

class StrandDrawingCanvas(QWidget):
    # Define signals
    strand_created = pyqtSignal(object)   # Emitting the strand object
    strand_deleted = pyqtSignal(int)      # Emitting the index of deleted strand
    masked_layer_created = pyqtSignal(object)  # Emitting the masked strand object

    strand_selected = pyqtSignal(int)
    mask_created = pyqtSignal(int, int)
    angle_adjust_completed = pyqtSignal()  # Add this line
    language_changed = pyqtSignal()  # Signal to emit when language changes
    masked_layer_created = pyqtSignal(object)
    mask_edit_requested = pyqtSignal(int)  # Signal when mask editing is requested
    mask_edit_exited = pyqtSignal()
    deselect_all_signal = pyqtSignal()  # Signal for deselect all strands

    def __init__(self, parent=None):
        """Initialize the StrandDrawingCanvas."""
        self._painting_in_progress = False
        super().__init__(parent)
        self.setMinimumSize(700, 700)  # Set minimum size for the canvas
        self.setMouseTracking(True)  # Enable mouse tracking for hover effects

        # High-DPI rendering settings
        self.use_supersampling = True  # Enable supersampling
        self.supersampling_factor = 2  # 16x more pixels for ultra-crisp rendering
        self.render_buffer = None  # Will be created when needed
        # Temporary logging to trace selection rectangles while debugging move mode
        self.selection_debug_logging_enabled = True
        self.selection_debug_log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'selection_debug.log')
        if self.selection_debug_logging_enabled:
            try:
                with open(self.selection_debug_log_path, 'w', encoding='utf-8') as log_file:
                    log_file.write(f"{datetime.now().isoformat()} - Selection rectangle debug logging started\n")
            except Exception:
                pass
        
        # Load shadow color from user settings if available
        shadow_color = self.load_shadow_color_from_settings()
        
        # Load default strand color from user settings if available
        default_strand_color_from_settings = self.load_default_strand_color_from_settings()
        
        # Load default stroke color from user settings if available
        default_stroke_color_from_settings = self.load_default_stroke_color_from_settings()
        
        # Initialize properties
        self.initialize_properties()
        
        # If we loaded a shadow color from settings, apply it now
        if shadow_color:
            self.default_shadow_color = shadow_color
            #logging.info(f"Applied shadow color from settings during canvas initialization: {shadow_color.red()},{shadow_color.green()},{shadow_color.blue()},{shadow_color.alpha()}")
        
        # If we loaded a default strand color from settings, apply it now
        if default_strand_color_from_settings:
            self.default_strand_color = default_strand_color_from_settings
            self.strand_color = default_strand_color_from_settings  # Also update current strand color
            #logging.info(f"Applied default strand color from settings during canvas initialization: {default_strand_color_from_settings.red()},{default_strand_color_from_settings.green()},{default_strand_color_from_settings.blue()},{default_strand_color_from_settings.alpha()}")
        
        # If we loaded a default stroke color from settings, apply it now
        if default_stroke_color_from_settings:
            self.default_stroke_color = default_stroke_color_from_settings
            self.stroke_color = default_stroke_color_from_settings  # Also update current stroke color
            #logging.info(f"Applied default stroke color from settings during canvas initialization: {default_stroke_color_from_settings.red()},{default_stroke_color_from_settings.green()},{default_stroke_color_from_settings.blue()},{default_stroke_color_from_settings.alpha()}")
        
        self.setup_modes()
        self.highlight_color = QColor(255, 0, 0, 0)  # Semi-transparent red
        # Add the signal if not already present
        self.setFocusPolicy(Qt.StrongFocus)  # Add this to enable key events
        angle_adjust_completed = pyqtSignal()
        self.control_points_visible = False  # Initialize control points visibility
        self.pre_rotation_state = {}     
        # Add these new attributes
        self.is_drawing_new_strand = False
        self.new_strand_set_number = None
        self.new_strand_start_point = None
        self.new_strand_end_point = None
        self.stroke_color = QColor(0, 0, 0, 255)
        self.strand_width = 46  # Width of strands
        self.stroke_width = 4  # Width of the black outline
        self.group_layer_manager = None
        # --- Load Shadow Blur Settings --- 
        self.num_steps = 2 # Default
        self.max_blur_radius = 29.99 # Default
        # Control point influence parameters
        self.curve_response_exponent = 2.0 # Default exponential response (1.0=linear, 1.5=mild quadratic, 2.0=quadratic)
        self.control_point_base_fraction = 1.0 # Default base fraction (was 0.333, now 0.4 for 20% more influence)
        self.distance_multiplier = 2.0 # Default distance boost (1.0=no boost, up to 10.0=10x boost)
        self.load_shadow_blur_settings() # Call helper to load from file
        # --- End Load Shadow Blur Settings ---
        # In strand_drawing_canvas.py
        # Add new attributes for group moving
        self.moving_group = False
        self.move_group_name = None
        self.move_group_layers = None
        self.move_start_pos = None
        
        self.groups = {}  # Add this line to initialize the groups attribute
        self._suppress_group_updates = False  # Gate: block group ops during mouse drags
        self.rotating_group = None
        self.rotation_center = None
        self.original_strand_positions = {}
        self.is_rotating = False
        self.rotating_group_name = None
        self.current_rotation_angle = 0.0
        self.group_move_start_pos = None
        
        self.rotate_mode = RotateMode(self)

        self.parent_window = parent  # Keep a reference to the main window
        # Initialize language_code
        self.language_code = 'en'  # Default to English
        if hasattr(self.parent_window, 'language_code'):
            self.language_code = self.parent_window.language_code

        self.selected_attached_strand = None
        
        self._selected_strand = None
        self.show_control_points = True  # Initialize control points visibility
        self.move_selected_only = False  # When True, only selected strand is interactive in move mode
        self.show_cp_selected_only = False  # When True, only show control points for selected strand family
        self.shadow_selected_only = False  # When True, only the selected strand casts shadows
        # Strand Style (strand_style.py): the project's switch and default, and
        # what a new, empty project starts with (Settings > Strands & Style).
        from strand_style import factory_default as _factory_strand_style
        self.strand_style_enabled = False
        self.default_strand_style = _factory_strand_style()
        self.new_project_strand_style_enabled = False
        self.new_project_default_strand_style = _factory_strand_style()
        # Default end style (Settings, Strands & Style, End Style): what Stylize End
        # Side starts from on an end with no style. An app preference, not project data.
        self.default_end_style = None
        self.view_hide_highlight = False  # When True, suppress selection highlight while in view mode
        self.view_hide_control_points = False  # When True, suppress control points while in view mode
        self._cp_filter_strand = None  # Fallback reference strand for CP family filter (used during attach)
        self.current_strand = None  # Currently active strand
        self.strand_width = 46  # Width of strands
        # strand_color will be set from default_strand_color later in this method
        self.stroke_color = QColor(0, 0, 0, 255)  # Color for strand outlines
        self.stroke_width = 4  # Width of strand outlines
        self.highlight_color = QColor(255, 0, 0, 255)  # Color for highlighting selected strands
        self.highlight_width = 20  # Width of highlight
        self.selection_color = QColor(255, 0, 0, 255)  # Color for selection rectangle
        self.selected_strand_index = None  # Index of the currently selected strand
        self.layer_panel = None  # Reference to the layer panel
        self.selected_strand = None  # Currently selected strand
        self.last_selected_strand_index = None  # Index of the last selected strand
        self.strand_colors = {}  # Dictionary to store colors for each strand set
        self.grid_size = 28  # Size of grid cells
        self.show_grid = True  # Flag to show/hide grid
        self.should_draw_names = False  # Flag to show/hide strand names
        self.newest_strand = None  # Track the most recently created strand
        self.is_angle_adjusting = False  # Add this line
        self.mask_mode_active = False
        self.mask_selected_strands = []
        self.selected_attached_strand = None  # Add this line for selected attached strand
        
        # Zoom properties
        self.zoom_factor = 1.0  # Current zoom level (1.0 = 100%)
        self.min_zoom = 0.1  # Minimum zoom level (10%)
        self.max_zoom = 5.0  # Maximum zoom level (500%)
        self.zoom_step = 0.1  # Zoom increment/decrement step (for linear zooming)
        self.zoom_percentage = 0.1  # 10% zoom increment/decrement for percentage-based zooming
        
        # Pan mode variables
        self.pan_mode = False  # Whether pan mode is active
        self.pan_offset_x = 0  # Current pan offset in X direction
        self.pan_offset_y = 0  # Current pan offset in Y direction
        self.pan_start_pos = None  # Mouse position when pan starts
        self.pan_start_offset = None  # Pan offset when drag starts
        self.right_button_panning = False  # Whether right-click drag panning is active (any mode)
        self.view_mode_panning = False  # Whether left-click drag panning is active in View mode
        self._pre_right_pan_cursor = None  # Cursor captured before right-click pan starts, restored on release
        # Pan cache: while the canvas is dragged, the picture already drawn is moved
        # instead of being drawn again (see _show_pan_cache)
        self._pan_cache = None  # What render_buffer holds when it was drawn wider than the canvas
        self._pan_drag_moved = False  # The drag in progress has moved the canvas
        self._pan_settling = False  # The redraw that follows a drag is due
        self._picture_changes = 0  # Counts the redraws asked for by anything but a pan
        self._pan_settle_timer = QTimer(self)
        self._pan_settle_timer.setSingleShot(True)
        self._pan_settle_timer.timeout.connect(self._settle_after_pan)

        # Canvas boundary tracking (based on zoom history)
        self.min_zoom_achieved = 1.0  # Tracks the minimum zoom level achieved
        self.max_canvas_bounds = None  # Will store the maximum canvas area seen
        
        # Always create a fresh QColor instance for the default shadow color
        self.default_shadow_color = QColor(0, 0, 0, 150)  # Default shadow color for new strands (black at 59% opacity)
        #logging.info(f"Initialized default shadow color to: {self.default_shadow_color.red()},{self.default_shadow_color.green()},{self.default_shadow_color.blue()},{self.default_shadow_color.alpha()}")
        
        # Initialize the flag for the third control point
        self.enable_third_control_point = True
        # Don't initialize show_move_highlights here - it will be set later
        # Default extension line settings
        self.extension_length = 100.0
        self.extension_dash_count = 10
        self.extension_dash_width = 2.0
        # Default extension dash gap length (equal to half dash segment length)
        self.extension_dash_gap_length = self.extension_length/(2*self.extension_dash_count) if self.extension_dash_count > 0 else 0.0
        # --- NEW: Arrow head default settings ---
        self.arrow_head_length = 20.0  # Length of arrow head (in pixels)
        self.arrow_head_width = 10.0   # Width of arrow head base (in pixels)
        # --- END NEW ---

        # Default colors that can be changed in settings
        self.default_strand_color = QColor(200, 170, 230, 255)  # Default strand color
        self.default_stroke_color = QColor(0, 0, 0, 255)  # Default stroke color
        # When True, newly created strands get a transparent start outline automatically
        self.default_transparent_start_circle = False

        # Use the default colors for the current colors initially
        self.strand_color = self.default_strand_color
        self.stroke_color = self.default_stroke_color


    def load_shadow_color_from_settings(self):
        """Load only the shadow color from the settings file."""
        shadow_color = None
        app_name = "OpenStrand Studio"
        if sys.platform == 'darwin':
            program_data_dir = os.path.expanduser('~/Library/Application Support')
            settings_dir = os.path.join(program_data_dir, app_name)
        else:
            program_data_dir = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
            settings_dir = program_data_dir

        file_path = os.path.join(settings_dir, 'user_settings.txt')
        #logging.info(f"Canvas: Looking for settings file at: {file_path}")
        
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8') as file:
                    #logging.info("Canvas: Reading settings from user_settings.txt")
                    for line in file:
                        line = line.strip()
                        if line.startswith('ShadowColor:'):
                            rgba_str = line.split(':', 1)[1].strip()
                            try:
                                r, g, b, a = map(int, rgba_str.split(','))
                                shadow_color = QColor(r, g, b, a)
                                #logging.info(f"Canvas: Loaded shadow color from settings: {r},{g},{b},{a}")
                                break # Found the color, no need to read further
                            except Exception as e:
                                #logging.error(f"Canvas: Error parsing shadow color: {e}")
                                shadow_color = None # Reset on error
                                break
            except Exception as e:
                pass
        else:
            pass
            
        return shadow_color

    def load_default_strand_color_from_settings(self):
        """Load the default strand color from the settings file."""
        default_strand_color = None
        app_name = "OpenStrand Studio"
        if sys.platform == 'darwin':
            program_data_dir = os.path.expanduser('~/Library/Application Support')
            settings_dir = os.path.join(program_data_dir, app_name)
        else:
            program_data_dir = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
            settings_dir = program_data_dir

        file_path = os.path.join(settings_dir, 'user_settings.txt')
        #logging.info(f"Canvas: Looking for default strand color settings at: {file_path}")
        
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8') as file:
                    #logging.info("Canvas: Reading default strand color from user_settings.txt")
                    for line in file:
                        line = line.strip()
                        if line.startswith('DefaultStrandColor:'):
                            rgba_str = line.split(':', 1)[1].strip()
                            try:
                                r, g, b, a = map(int, rgba_str.split(','))
                                default_strand_color = QColor(r, g, b, a)
                                #logging.info(f"Canvas: Loaded default strand color from settings: {r},{g},{b},{a}")
                                break # Found the color, no need to read further
                            except Exception as e:
                                #logging.error(f"Canvas: Error parsing default strand color: {e}")
                                default_strand_color = None # Reset on error
                                break
            except Exception as e:
                pass
        else:
            pass
            
        return default_strand_color

    def load_default_stroke_color_from_settings(self):
        """Load the default stroke color from the settings file."""
        default_stroke_color = None
        app_name = "OpenStrand Studio"
        if sys.platform == 'darwin':
            program_data_dir = os.path.expanduser('~/Library/Application Support')
            settings_dir = os.path.join(program_data_dir, app_name)
        else:
            program_data_dir = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
            settings_dir = program_data_dir

        file_path = os.path.join(settings_dir, 'user_settings.txt')
        #logging.info(f"Canvas: Looking for default stroke color settings at: {file_path}")
        
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8') as file:
                    #logging.info("Canvas: Reading default stroke color from user_settings.txt")
                    for line in file:
                        line = line.strip()
                        if line.startswith('DefaultStrokeColor:'):
                            rgba_str = line.split(':', 1)[1].strip()
                            try:
                                r, g, b, a = map(int, rgba_str.split(','))
                                default_stroke_color = QColor(r, g, b, a)
                                #logging.info(f"Canvas: Loaded default stroke color from settings: {r},{g},{b},{a}")
                                break # Found the color, no need to read further
                            except Exception as e:
                                #logging.error(f"Canvas: Error parsing default stroke color: {e}")
                                default_stroke_color = None # Reset on error
                                break
            except Exception as e:
                pass
        else:
            pass
            
        return default_stroke_color

    def load_shadow_blur_settings(self):
        """Load shadow blur settings (NumSteps, MaxBlurRadius) from the settings file."""
        app_name = "OpenStrand Studio"
        if sys.platform == 'darwin':
            program_data_dir = os.path.expanduser('~/Library/Application Support')
            settings_dir = os.path.join(program_data_dir, app_name)
        else:
            program_data_dir = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
            settings_dir = program_data_dir

        file_path = os.path.join(settings_dir, 'user_settings.txt')
        
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8') as file:
                    for line in file:
                        line = line.strip()
                        if line.startswith('NumSteps:'):
                            try:
                                self.num_steps = int(line.split(':', 1)[1].strip())
                                #logging.info(f"Canvas: Loaded NumSteps from settings: {self.num_steps}")
                            except ValueError:
                                pass
                        elif line.startswith('MaxBlurRadius:'):
                            try:
                                self.max_blur_radius = float(line.split(':', 1)[1].strip())
                                #logging.info(f"Canvas: Loaded MaxBlurRadius from settings: {self.max_blur_radius:.1f}")
                            except ValueError:
                                pass
            except Exception as e:
                pass
        else:
            pass

    def load_extension_line_settings(self):
        """Load extension line settings (ExtensionLength, ExtensionDashCount, ExtensionDashWidth) from user_settings.txt if available."""
        app_name = "OpenStrand Studio"
        if sys.platform == 'darwin':
            program_data_dir = os.path.expanduser('~/Library/Application Support')
            settings_dir = os.path.join(program_data_dir, app_name)
        else:
            program_data_dir = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
            settings_dir = program_data_dir

        file_path = os.path.join(settings_dir, 'user_settings.txt')
        #logging.info(f"Canvas: Looking for extension line settings at: {file_path}")

        if os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8') as file:
                    for line in file:
                        line = line.strip()
                        if line.startswith('ExtensionLength:'):
                            try:
                                self.extension_length = float(line.split(':', 1)[1].strip())
                                #logging.info(f"Canvas: Loaded ExtensionLength from settings: {self.extension_length}")
                            except ValueError:
                                pass
                        elif line.startswith('ExtensionDashCount:'):
                            try:
                                self.extension_dash_count = int(line.split(':', 1)[1].strip())
                                #logging.info(f"Canvas: Loaded ExtensionDashCount from settings: {self.extension_dash_count}")
                            except ValueError:
                                pass
                        elif line.startswith('ExtensionDashWidth:'):
                            try:
                                self.extension_dash_width = float(line.split(':', 1)[1].strip())
                                #logging.info(f"Canvas: Loaded ExtensionDashWidth from settings: {self.extension_dash_width}")
                            except ValueError:
                                pass
                        elif line.startswith('ArrowHeadLength:'):
                            try:
                                self.arrow_head_length = float(line.split(':', 1)[1].strip())
                                #logging.info(f"Canvas: Loaded ArrowHeadLength from settings: {self.arrow_head_length}")
                            except ValueError:
                                pass
                        elif line.startswith('ArrowHeadWidth:'):
                            try:
                                self.arrow_head_width = float(line.split(':', 1)[1].strip())
                                #logging.info(f"Canvas: Loaded ArrowHeadWidth from settings: {self.arrow_head_width}")
                            except ValueError:
                                pass
                        elif line.startswith('ExtensionLineWidth:'):
                            try:
                                self.extension_dash_width = float(line.split(':', 1)[1].strip())
                                #logging.info(f"Canvas: Loaded ExtensionLineWidth (legacy): {self.extension_dash_width}")
                            except ValueError:
                                pass
            except Exception as e:
                pass
        else:
            pass

    def setup_modes(self):
        """Initialize the interaction modes."""
        # Attach mode setup
        self.attach_mode = AttachMode(self)
        self.attach_mode.strand_created.connect(self.on_strand_created)

        # Move mode setup
        self.move_mode = MoveMode(self)
        
        # Apply draw_only_affected_strand setting from user settings if available
        try:
            draw_only_setting = self.load_draw_only_affected_strand_setting()
            if draw_only_setting is not None:
                self.move_mode.draw_only_affected_strand = draw_only_setting
                #logging.info(f"Applied draw_only_affected_strand setting during initialization: {draw_only_setting}")
        except Exception as e:
            pass

        # Apply snap_to_grid_enabled setting from user settings if available
        try:
            snap_to_grid_setting = self.load_snap_to_grid_setting()
            if snap_to_grid_setting is not None:
                self.snap_to_grid_enabled = snap_to_grid_setting
                pass
        except Exception as e:
            pass
        
        # Apply snap_to_grid_attach_enabled setting from user settings if available
        try:
            snap_to_grid_attach_setting = self.load_snap_to_grid_attach_setting()
            if snap_to_grid_attach_setting is not None:
                self.snap_to_grid_attach_enabled = snap_to_grid_attach_setting
                pass
        except Exception as e:
            pass
        
        # Apply show_move_highlights setting from user settings if available
        # Initialize with default first, then override if setting exists
        self.show_move_highlights = True  # Default value
        try:
            show_highlights_setting = self.load_show_highlights_setting()
            if show_highlights_setting is not None:
                self.show_move_highlights = show_highlights_setting
        except Exception as e:
            pass

        # Apply show_hover_highlights setting from user settings if available
        self.show_hover_highlights = True  # Default value
        try:
            show_hover_setting = self.load_show_hover_highlights_setting()
            if show_hover_setting is not None:
                self.show_hover_highlights = show_hover_setting
        except Exception as e:
            pass

        # Mask mode setup
        # Pass the undo_redo_manager instance here
        self.mask_mode = MaskMode(self, self.undo_redo_manager if hasattr(self, 'undo_redo_manager') else None)
        self.mask_mode.mask_created.connect(self.create_masked_layer)

        # Select mode setup
        self.select_mode = SelectMode(self)
        self.select_mode.strand_selected.connect(self._handle_select_mode_selection)

        # View mode setup
        self.view_mode = ViewMode(self)

        # Angle adjust mode setup (if used)
        self.angle_adjust_mode = AngleAdjustMode(self)

        # Set initial mode to attach
        self.current_mode = self.attach_mode
        # The mode NAME as set_mode was called with it. current_mode is a mode
        # object (and None while drawing a new strand), so the undo/redo
        # provenance record reads this rather than guessing from the class.
        self.current_mode_name = "attach"

        # Connect mode-specific signals (if any)
        # For example:
        # self.move_mode.strand_moved.connect(self.on_strand_moved)
        # self.angle_adjust_mode.angle_adjusted.connect(self.on_angle_adjusted)

        # Initialize mode-specific properties
        self.is_angle_adjusting = False
        self.mask_mode_active = False

    def add_strand(self, strand):
        """Add a strand to the canvas and set its canvas reference."""
        strand.canvas = self
        self.strands.append(strand)
        #logging.info(f"Added strand to canvas. Show control points: {self.show_control_points}")
        # Emit the strand_created signal so LayerStateManager can track it
        self.strand_created.emit(strand)
        self.update()

    @property
    def selected_strand(self):
        return self._selected_strand

    @selected_strand.setter
    def selected_strand(self, strand):
        if strand is None:
            #logging.info(f"Selected strand set to None. Caller: {self.get_caller()}")
            pass
        else:
            #logging.info(f"Selected strand set to {strand.layer_name}. Caller: {self.get_caller()}")
            pass
        self._selected_strand = strand
        # Clear attach-mode filter reference when selection changes
        if hasattr(self, '_cp_filter_strand'):
            self._cp_filter_strand = None
        # When either filter is active, selection change affects which CPs are visible
        if getattr(self, 'show_cp_selected_only', False) or getattr(self, 'move_selected_only', False):
            self.update()

    def get_caller(self):
        import traceback
        stack = traceback.extract_stack()
        filename, lineno, function_name, text = stack[-3]
        return f"{filename}:{lineno} in {function_name}"


    def update_translations(self):
        """Update any text elements in the canvas that require translation."""
        _ = translations[self.language_code]
        # If the canvas has text elements that need updating, implement them here.
        # For example, if you have tooltips or context menus:
        # self.some_action.setToolTip(_['some_tooltip'])
        pass  # Remove or replace this line with actual translation updates

       
    def set_language(self, language_code):
        self.language_code = language_code
        self.language_changed.emit(language_code)
    def set_theme(self, theme_name):
        if theme_name == "Dark":
            self.setStyleSheet("""
                background-color: #2C2C2C;
                /* Add styles specific to the canvas if needed */
            """)
        else:
            self.setStyleSheet("""
                background-color: #FFFFFF;
                /* Add styles specific to the canvas if needed */
            """)
        self.update()

    def _resolve_group_strands(self, group_name):
        """Build full group data on-demand from main_strands (roots only).

        Scans self.strands for every strand whose branch number matches
        one of the root strands stored in the group.  For MaskedStrands
        (layer_name like A_B_C_D), the mask is included if either
        component branch (A or C) belongs to the group.
        Returns a dict with keys: strands, layers, main_strands,
        control_points, data.  Returns None when the group cannot be found.
        """
        # Try panel first, then canvas cache
        group_data = None
        if self.group_layer_manager and self.group_layer_manager.group_panel:
            group_data = self.group_layer_manager.group_panel.groups.get(group_name)
        if not group_data:
            group_data = self.groups.get(group_name)
        if not group_data:
            return None

        main_strands = group_data.get('main_strands', set())

        # Extract branch numbers (e.g. "1" from "1_1")
        branches = set()
        for ms in main_strands:
            name = getattr(ms, 'layer_name', str(ms))
            branches.add(name.split('_')[0])

        resolved_strands = []
        resolved_layers = []
        control_points = {}
        for strand in list(self.strands):
            try:
                if not hasattr(strand, 'layer_name') or not strand.layer_name:
                    continue
                if strand in resolved_strands:
                    continue

                parts = strand.layer_name.split('_')
                belongs = False

                if isinstance(strand, MaskedStrand):
                    # Masked strand: layer_name = "A_B_C_D"
                    # Component branches are A and C
                    if len(parts) == 4:
                        belongs = parts[0] in branches or parts[2] in branches
                else:
                    # Regular / attached strand: branch is first part
                    belongs = parts[0] in branches

                if belongs:
                    resolved_strands.append(strand)
                    resolved_layers.append(strand.layer_name)
                    if hasattr(strand, 'control_point1') and hasattr(strand, 'control_point2'):
                        cp1 = strand.control_point1 if isinstance(strand.control_point1, QPointF) else QPointF(strand.start)
                        cp2 = strand.control_point2 if isinstance(strand.control_point2, QPointF) else QPointF(strand.end)
                        control_points[strand.layer_name] = {
                            'control_point1': cp1,
                            'control_point2': cp2,
                        }
            except (RuntimeError, AttributeError):
                continue

        return {
            'strands': resolved_strands,
            'layers': resolved_layers,
            'main_strands': main_strands,
            'control_points': control_points,
            'data': [],
        }

    def start_group_rotation(self, group_name):
        """
        Called when we first begin rotating a group.
        Builds full strand list on-demand from root strands, preserves
        group data and sets rotating_group_name to group_name.
        """
        # Resolve full group data from roots
        group_data = self._resolve_group_strands(group_name)
        if not group_data or not group_data['strands']:
            print(f"[CANVAS ROTATE] start_group_rotation: no strands resolved for {group_name!r}")
            return

        # Cache resolved data on canvas for rotate_group / finish
        self.groups[group_name] = group_data
        self.rotating_group_name = group_name

        print(
            f"[CANVAS ROTATE] start_group_rotation for {group_name!r}: "
            f"resolved {len(group_data['strands'])} strands: "
            f"{[s.layer_name for s in group_data['strands']]}"
        )

        # Store the original main strands before rotation
        self.pre_rotation_main_strands = list(group_data.get('main_strands', []))

        # Compute rotation center
        self.rotation_center = self.calculate_group_center(group_data['strands'])
        if self.rotation_center is None:
            self.rotation_center = QPointF(0, 0)

        # Store pre-rotation state for every strand
        self.pre_rotation_state = {}
        self.original_strand_positions = {}
        for strand in group_data['strands']:
            try:
                state = {
                    'start': QPointF(strand.start),
                    'end': QPointF(strand.end)
                }
                if not isinstance(strand, MaskedStrand):
                    if hasattr(strand, 'control_point1') and strand.control_point1 is not None:
                        state['control_point1'] = QPointF(strand.control_point1)
                    if hasattr(strand, 'control_point2') and strand.control_point2 is not None:
                        state['control_point2'] = QPointF(strand.control_point2)
                else:
                    state['deletion_rectangles'] = []
                    if hasattr(strand, 'deletion_rectangles') and strand.deletion_rectangles:
                        for rect in strand.deletion_rectangles:
                            state['deletion_rectangles'].append({
                                'top_left': QPointF(*rect['top_left']),
                                'top_right': QPointF(*rect['top_right']),
                                'bottom_left': QPointF(*rect['bottom_left']),
                                'bottom_right': QPointF(*rect['bottom_right']),
                            })

                self.pre_rotation_state[strand.layer_name] = state
                self.original_strand_positions[strand] = state
            except RuntimeError:
                continue

        print(
            f"[CANVAS ROTATE] start_group_rotation complete for {group_name!r}: "
            f"center=({self.rotation_center.x()}, {self.rotation_center.y()}), "
            f"positions={len(self.original_strand_positions)}"
        )

    def rotate_group(self, group_name, angle):
        """
        Rotates the entire group by 'angle' degrees around self.rotation_center.
        This method:
          1) Restores each strand & rectangle corner from self.pre_rotation_state
          2) Calls self.rotate_strand(...) exactly once, preventing any 'double rotation'
        """
        if group_name in self.groups and self.rotating_group_name == group_name:
            group_data = self.groups[group_name]
            center = self.rotation_center  # computed in start_group_rotation
            self.current_rotation_angle = angle

            # Set rotation flag on all strands to prevent knot connection maintenance during rotation
            for strand in group_data['strands']:
                try:
                    strand._is_being_rotated = True
                except RuntimeError:
                    continue

            for strand in group_data['strands']:
                try:
                    original_pos = self.pre_rotation_state.get(strand.layer_name)
                    if not original_pos:
                        continue

                    # 1) Revert geometry from pre_rotation_state
                    strand.start = QPointF(original_pos['start'])
                    strand.end   = QPointF(original_pos['end'])
                    if 'control_point1' in original_pos:
                        strand.control_point1 = QPointF(original_pos['control_point1'])
                    if 'control_point2' in original_pos:
                        strand.control_point2 = QPointF(original_pos['control_point2'])

                    # If MaskedStrand, revert each corner
                    if isinstance(strand, MaskedStrand) and 'deletion_rectangles' in original_pos:
                        # Ensure the strand has at least that many rectangles
                        while len(strand.deletion_rectangles) < len(original_pos['deletion_rectangles']):
                            strand.deletion_rectangles.append({
                                'top_left': (0,0), 'top_right': (0,0),
                                'bottom_left': (0,0), 'bottom_right': (0,0),
                            })

                        # Copy each corner from original
                        for i, orig_corners in enumerate(original_pos['deletion_rectangles']):
                            strand.deletion_rectangles[i]['top_left']     = (orig_corners['top_left'].x(), orig_corners['top_left'].y())
                            strand.deletion_rectangles[i]['top_right']    = (orig_corners['top_right'].x(), orig_corners['top_right'].y())
                            strand.deletion_rectangles[i]['bottom_left']  = (orig_corners['bottom_left'].x(), orig_corners['bottom_left'].y())
                            strand.deletion_rectangles[i]['bottom_right'] = (orig_corners['bottom_right'].x(), orig_corners['bottom_right'].y())

                    # 2) Now perform exactly one rotation step
                    #    i.e. rotate from the original baseline to 'angle' degrees
                    self.rotate_strand(strand, center, angle)
                except RuntimeError:
                    continue

            # Clear rotation flag after all rotations are complete
            for strand in group_data['strands']:
                try:
                    strand._is_being_rotated = False
                except RuntimeError:
                    continue

            self.update()  # Trigger redraw
        else:
            pass


    def rotate_point(self, point, center, angle):
        angle_rad = math.radians(angle)
        s = math.sin(angle_rad)
        c = math.cos(angle_rad)

        # Translate point to origin
        translated_x = point.x() - center.x()
        translated_y = point.y() - center.y()

        # Rotate point
        rotated_x = translated_x * c - translated_y * s
        rotated_y = translated_x * s + translated_y * c

        # Translate point back
        new_x = rotated_x + center.x()
        new_y = rotated_y + center.y()

        return QPointF(new_x, new_y)


    def rotate_strand(self, strand, center, angle):
        """Rotate the strand around 'center' by 'angle' degrees, including control points."""
        try:
            strand.start = self.rotate_point(strand.start, center, angle)
            strand.end   = self.rotate_point(strand.end, center, angle)

            # Rotate control points if present
            if hasattr(strand, "control_point1") and strand.control_point1 is not None:
                strand.control_point1 = self.rotate_point(strand.control_point1, center, angle)
            if hasattr(strand, "control_point2") and strand.control_point2 is not None:
                strand.control_point2 = self.rotate_point(strand.control_point2, center, angle)

            # If it's a MaskedStrand, also rotate the deletion rectangle corners
            if hasattr(strand, "deletion_rectangles"):
                for rect in strand.deletion_rectangles:
                    tl = self.rotate_point(QPointF(*rect["top_left"]), center, angle)
                    tr = self.rotate_point(QPointF(*rect["top_right"]), center, angle)
                    bl = self.rotate_point(QPointF(*rect["bottom_left"]), center, angle)
                    br = self.rotate_point(QPointF(*rect["bottom_right"]), center, angle)
                    rect["top_left"]     = (tl.x(), tl.y())
                    rect["top_right"]    = (tr.x(), tr.y())
                    rect["bottom_left"]  = (bl.x(), bl.y())
                    rect["bottom_right"] = (br.x(), br.y())

            strand.update_shape()
            if hasattr(strand, "update_side_line"):
                strand.update_side_line()
        except RuntimeError:
            pass




    def calculate_group_center(self, strands):
        all_points = []
        for strand in strands:
            try:
                all_points.extend([strand.start, strand.end])
                # Include strand's control points if present
                if hasattr(strand, 'control_point1') and strand.control_point1 is not None:
                    all_points.append(strand.control_point1)
                if hasattr(strand, 'control_point2') and strand.control_point2 is not None:
                    all_points.append(strand.control_point2)
                if hasattr(strand, 'deletion_rectangles'):
                    for rect in strand.deletion_rectangles:
                        # Unpack the tuples into x,y coordinates
                        all_points.append(QPointF(*rect['top_left']))
                        all_points.append(QPointF(*rect['top_right']))
                        all_points.append(QPointF(*rect['bottom_left']))
                        all_points.append(QPointF(*rect['bottom_right']))
            except RuntimeError:
                continue
        if all_points:
            center_x = sum(point.x() for point in all_points) / len(all_points)
            center_y = sum(point.y() for point in all_points) / len(all_points)
            self.rotation_center = QPointF(center_x, center_y)
        else:
            self.rotation_center = QPointF(0, 0)

        self.current_rotation_angle = 0  # Initialize rotation angle
        return self.rotation_center
    def update_group_data(self, group_name, group_data):
        self.groups[group_name] = group_data.copy()
        #logging.info(f"Canvas group data updated for group '{group_name}'")
    def finish_group_rotation(self, group_name):
        """Finish rotating a group of strands."""
        print(f"[CANVAS ROTATE] finish_group_rotation called for {group_name!r}")
        try:
            self._finish_group_rotation_inner(group_name)
        except RuntimeError as e:
            import traceback
            print(f"[CRASH] finish_group_rotation failed: {e}")
            traceback.print_exc()

    def _finish_group_rotation_inner(self, group_name):
        if not (hasattr(self, 'rotating_group_name') and self.rotating_group_name == group_name):
            return

        try:
            if group_name in self.groups:
                # Restore the original main strands
                if hasattr(self, 'pre_rotation_main_strands'):
                    self.groups[group_name]['main_strands'] = self.pre_rotation_main_strands

                # Clear rotation flag on all strands in the group
                group_data = self.groups[group_name]
                for strand in group_data.get('strands', []):
                    try:
                        if hasattr(strand, '_is_being_rotated'):
                            strand._is_being_rotated = False
                    except RuntimeError:
                        continue
        finally:
            # Cleanup – clear ALL rotation state before triggering a repaint
            # so that no stale QPointF / strand references remain accessible.
            # This runs even if the try block raised an exception.
            self.is_rotating = False
            self.rotating_group_name = None
            self.rotation_center = None
            self.current_rotation_angle = 0.0
            if hasattr(self, 'pre_rotation_main_strands'):
                delattr(self, 'pre_rotation_main_strands')
            if hasattr(self, 'pre_rotation_state'):
                self.pre_rotation_state.clear()
            if hasattr(self, 'original_strand_positions'):
                self.original_strand_positions.clear()

            self.update()


    def update_original_positions_recursively(self, strand):
        try:
            strand.original_start = QPointF(strand.start)
            strand.original_end = QPointF(strand.end)
            for attached_strand in strand.attached_strands:
                self.update_original_positions_recursively(attached_strand)
        except RuntimeError:
            pass

             
    def create_strand(self, start, end, set_number):
        new_strand = Strand(start, end, self.strand_width, self.default_strand_color, self.default_stroke_color, self.stroke_width)
        new_strand.set_number = set_number
        new_strand.layer_name = f"{set_number}_{len([s for s in self.strands if s.set_number == set_number]) + 1}"
        # Apply control point influence parameters from canvas settings
        new_strand.curve_response_exponent = self.curve_response_exponent
        new_strand.control_point_base_fraction = self.control_point_base_fraction
        new_strand.distance_multiplier = self.distance_multiplier
        # Set the highlight color from canvas
        new_strand.highlight_color = QColor(self.highlight_color)
        # Set the shadow color to the default shadow color
        if hasattr(self, 'default_shadow_color') and self.default_shadow_color:
            # Create a fresh QColor instance to avoid reference issues
            new_strand.shadow_color = QColor(
                self.default_shadow_color.red(),
                self.default_shadow_color.green(),
                self.default_shadow_color.blue(),
                self.default_shadow_color.alpha()
            )
        else:
            # Fall back to default shadow color if not set
            new_strand.shadow_color = QColor(0, 0, 0, 150)

        self.strands.append(new_strand)
        pass
        self.strand_created.emit(new_strand)
        return new_strand
    def initialize_original_positions(self, group_name):
        """
        Initialize original positions for group strands and their attached strands.
        """
        print(f"[CANVAS MOVE] initialize_original_positions start for {group_name!r}")
        group_data = self._resolve_group_strands(group_name)
        if group_data:
            strands = group_data['strands']
            print(
                f"[CANVAS MOVE]   initializing originals for {group_name!r}: "
                f"strands={[getattr(s, 'layer_name', None) for s in strands]}"
            )
            for strand in strands:
                self.initialize_strand_original_positions_recursively(strand)
        else:
            print(f"[CANVAS MOVE]   group {group_name!r} could not be resolved")


    def initialize_strand_original_positions_recursively(self, strand):
        """
        Recursively initialize original positions for a strand and its attached strands.
        """
        try:
            if not hasattr(strand, 'original_start'):
                strand.original_start = QPointF(strand.start)
                strand.original_end = QPointF(strand.end)
            for attached_strand in strand.attached_strands:
                if isinstance(attached_strand, MaskedStrand):
                    continue
                self.initialize_strand_original_positions_recursively(attached_strand)
        except RuntimeError:
            pass
    def extract_main_layer(self, layer_name):
        """Extract the main layer number from a layer name."""
        parts = layer_name.split('_')
        if parts:
            return parts[0]  # Assuming the main layer is the first part
        return None

    def find_attached_strands(self, strand):
        attached = []
        for other_strand in self.strands:
            try:
                if other_strand != strand:
                    if self.is_strand_attached(strand, other_strand):
                        attached.append(other_strand)
            except RuntimeError:
                continue
        return attached

    def is_strand_attached(self, strand1, strand2):
        try:
            return (strand1.start == strand2.start or
                    strand1.start == strand2.end or
                    strand1.end == strand2.start or
                    strand1.end == strand2.end)
        except RuntimeError:
            return False

 









    def reset_group_move(self, group_name):
        """
        Resets the group move operation by deleting temporary attributes
        used during the movement.
        """
        print(f"[CANVAS MOVE] reset_group_move called for {group_name!r}")
        group_data = self.groups.get(group_name) or self._resolve_group_strands(group_name)
        if not group_data:
            print(f"[CANVAS MOVE]   reset skipped: {group_name!r} could not be resolved")
            return

        strands = group_data.get('strands', [])
        print(
            f"[CANVAS MOVE]   resetting originals for {group_name!r}: "
            f"strands={[getattr(s, 'layer_name', None) for s in strands]}"
        )

        temporary_names = (
            'original_start', 'original_end', 'original_control_point1',
            'original_control_point2', 'original_control_point_center',
            'original_base_center_point', 'original_edited_center_point',
            'original_deletion_rectangles',
        )
        pending = list(strands)
        seen = set()
        while pending:
            strand = pending.pop()
            if id(strand) in seen:
                continue
            seen.add(id(strand))
            pending.extend(getattr(strand, 'attached_strands', []))
            for name in temporary_names:
                # MaskedStrand.__getattr__ reports missing control points as
                # None, so hasattr() does not mean an attribute can be deleted.
                strand.__dict__.pop(name, None)
            strand.updating_position = False

        self.update()
        print(f"[CANVAS MOVE] reset_group_move complete for {group_name!r}")

    def validate_group_data(self, group_name):
        """Validate and repair group data by resolving from roots."""
        group_data = self._resolve_group_strands(group_name)
        if group_data:
            self.groups[group_name] = group_data
            return True
        return False
    def snap_group_to_grid(self, group_name):
        """
        Snaps all points of strands and attached strands (excluding masked strands)
        in the specified group to the closest points on the grid, and updates their
        original positions accordingly.
        """
        group_data = self.groups.get(group_name) or self._resolve_group_strands(group_name)
        if not group_data:
            return

        grid_size = self.grid_size

        strands = group_data.get('strands', [])

        for strand in strands:
            if isinstance(strand, MaskedStrand):
                # Skip masked strands
                continue

            # Snap start and end points of the strand
            snapped_start = self.snap_point_to_grid(strand.start, grid_size)
            snapped_end = self.snap_point_to_grid(strand.end, grid_size)

            strand.start = snapped_start
            strand.end = snapped_end

            # Update original positions
            strand.original_start = QPointF(snapped_start)
            strand.original_end = QPointF(snapped_end)

            strand.update_shape()

            # Update any side lines if applicable
            if hasattr(strand, 'update_side_line'):
                strand.update_side_line()

            # Snap attached strands
            if hasattr(strand, 'attached_strands'):
                for attached_strand in strand.attached_strands:
                    if isinstance(attached_strand, MaskedStrand):
                        continue

                    snapped_start = self.snap_point_to_grid(attached_strand.start, grid_size)
                    snapped_end = self.snap_point_to_grid(attached_strand.end, grid_size)

                    attached_strand.start = snapped_start
                    attached_strand.end = snapped_end

                    # Update original positions
                    attached_strand.original_start = QPointF(snapped_start)
                    attached_strand.original_end = QPointF(snapped_end)

                    attached_strand.update_shape()

                    if hasattr(attached_strand, 'update_side_line'):
                        attached_strand.update_side_line()

        self.update()
    def snap_group_to_grid(self, group_name):
        """
        Snaps all points of strands and attached strands (excluding masked strands)
        in the specified group to the closest points on the grid.
        """
        print(f"[CANVAS MOVE] snap_group_to_grid called for {group_name!r}")
        group_data = self.groups.get(group_name) or self._resolve_group_strands(group_name)
        if not group_data:
            print(f"[CANVAS MOVE]   snap skipped: {group_name!r} could not be resolved")
            return

        grid_size = self.grid_size
        print(f"[CANVAS MOVE]   grid_size={grid_size}")

        strands = group_data.get('strands', [])
        print(
            f"[CANVAS MOVE]   snapping strands for {group_name!r}: "
            f"{[getattr(s, 'layer_name', None) for s in strands]}"
        )

        for strand in strands:
            if isinstance(strand, MaskedStrand):
                # Skip masked strands
                continue

            # Snap start and end points of the strand
            strand.start = self.snap_point_to_grid(strand.start, grid_size)
            strand.end = self.snap_point_to_grid(strand.end, grid_size)
            strand.update_shape()

            # Update any side lines if applicable
            if hasattr(strand, 'update_side_line'):
                strand.update_side_line()

            # Snap attached strands
            if hasattr(strand, 'attached_strands'):
                for attached_strand in strand.attached_strands:
                    if isinstance(attached_strand, MaskedStrand):
                        continue

                    attached_strand.start = self.snap_point_to_grid(attached_strand.start, grid_size)
                    attached_strand.end = self.snap_point_to_grid(attached_strand.end, grid_size)
                    attached_strand.update_shape()

                    if hasattr(attached_strand, 'update_side_line'):
                        attached_strand.update_side_line()

        # Second pass: Update masked strands to reflect changes in component strands
        for strand in strands:
            if isinstance(strand, MaskedStrand):
                # Force update to recalculate mask based on new component positions
                if hasattr(strand, 'force_shadow_update'):
                    strand.force_shadow_update()

        self.update()
        print(f"[CANVAS MOVE] snap_group_to_grid complete for {group_name!r}")

    def snap_point_to_grid(self, point, grid_size):
        """
        Snaps a QPointF to the closest grid point based on the grid size.
        """
        x = round(point.x() / grid_size) * grid_size
        y = round(point.y() / grid_size) * grid_size
        return QPointF(x, y)

    def update_strands(self, strands):
        for strand in strands:
            strand.update_shape()
            if hasattr(strand, 'update_side_line'):
                strand.update_side_line()
        self.update()



    def start_group_move(self, group_name, layers):
        # Refresh group data to include any new strands
        print(
            f"[CANVAS MOVE] start_group_move called for {group_name!r}: "
            f"layers={layers}"
        )
        self.refresh_group_data(group_name)
        
        # Initialize original positions for all strands in the group
        self.initialize_original_positions(group_name)
        
        # Proceed with setting up moving group
        self.moving_group = True
        self.move_group_name = group_name
        self.move_group_layers = layers
        self.move_start_pos = None
        self.setCursor(Qt.OpenHandCursor)
        print(f"[CANVAS MOVE] start_group_move prepared state for {group_name!r}")

    def refresh_group_data(self, group_name):
        """Rebuild and cache the full group data from root strands."""
        group_data = self._resolve_group_strands(group_name)
        if group_data:
            self.groups[group_name] = group_data


    def move_group_strands(self, group_name, dx, dy):
        group_data = self._resolve_group_strands(group_name)
        if not group_data:
            return

        updated_strands = set()
        group_strands = group_data['strands']
        original_points = {}
        affected_strands = []

        for strand in group_strands:
            original_points[strand.start] = QPointF(strand.start)
            original_points[strand.end] = QPointF(strand.end)

        # Move group strands and update all connected strands
        for strand in self.strands:
            if strand in group_strands:
                self.move_strand_and_update(strand, dx, dy, updated_strands)
                affected_strands.append(strand)
            else:
                # Check if this strand is connected to any group strand
                start_updated = False
                end_updated = False

                for original_point, new_point in original_points.items():
                    if (not (hasattr(self, 'current_mode') and isinstance(self.current_mode, MoveMode) and
                            getattr(self.current_mode, 'draw_only_affected_strand', False))):
                        if self.points_are_close(strand.start, original_point):
                            strand.start = QPointF(strand.start.x() + dx, strand.start.y() + dy)
                            start_updated = True
                        if self.points_are_close(strand.end, original_point):
                            strand.end = QPointF(strand.end.x() + dx, strand.end.y() + dy)
                            end_updated = True

                if start_updated or end_updated:
                    strand.update_shape()
                    if hasattr(strand, 'update_side_line'):
                        strand.update_side_line()
                    updated_strands.add(strand)
                    affected_strands.append(strand)

        self.update()


    def initialize_properties(self):
        """Initialize all properties used in the StrandDrawingCanvas."""
        self.strands = []  # List to store all strands
        self.level_count = 0  # Levels above the ground (the Level button); see save_load_manager.keep_masks_on_top
        self.level_colors = {}  # level -> "preset:<key>" or "#rrggbb" (see level_button.resolve_level_color)
        self.level_scope = None  # The level whose block is selected in the layer panel (see is_strand_in_level_scope)
        self.current_strand = None  # Currently active strand
        self.strand_width = 46  # Width of strands
        self.strand_color = QColor(200, 170, 230, 255)   # Default color for strands
        self.stroke_color = QColor(0, 0, 0, 255)  # Color for strand outlines
        self.stroke_width = 4  # Width of strand outlines
        self.highlight_color = QColor(255, 0, 0, 255)  # Color for highlighting selected strands
        self.highlight_width = 20  # Width of highlight
        self.selection_color = QColor(255, 0, 0, 255)  # Color for selection rectangle
        self.selected_strand_index = None  # Index of the currently selected strand
        self.layer_panel = None  # Reference to the layer panel
        self.selected_strand = None  # Currently selected strand
        self.last_selected_strand_index = None  # Index of the last selected strand
        self.strand_colors = {}  # Dictionary to store colors for each strand set
        self.grid_size = 28  # Size of grid cells
        self.show_grid = True  # Flag to show/hide grid
        self.should_draw_names = False  # Flag to show/hide strand names
        self.newest_strand = None  # Track the most recently created strand
        self.is_angle_adjusting = False  # Add this line
        self.mask_mode_active = False
        self.mask_selected_strands = []
        self.selected_attached_strand = None  # Add this line for selected attached strand
        
        # Mask edit mode attributes
        self.mask_edit_mode = False  # Flag to indicate if we're in mask edit mode
        self.editing_masked_strand = None  # The masked strand currently being edited
        self.mask_edit_path = None  # The QPainterPath for the mask being edited
        self.erase_start_pos = None  # Start position for erase operations

        # Shadow mask edit mode attributes
        self.highlighted_shadow_casting = None  # For highlighting specific shadow in dialog
        self.highlighted_shadow_receiving = None
        self.visible_shadow_casting = None  # Casting layer for visible shadow
        self.visible_shadow_receiving = None  # Receiving layer for visible shadow
        self.visible_shadow_paths = set()  # Set of (casting, receiving) tuples for multi-shadow display

        # Shadow rendering
        self.shadow_enabled = False  # Flag to enable/disable shadow rendering
        self.current_erase_rect = None  # Current erase rectangle
        self.eraser_size = 20  # Size of the eraser tool
        
        # Always create a fresh QColor instance for the default shadow color
        self.default_shadow_color = QColor(0, 0, 0, 150)  # Default shadow color for new strands (black at 59% opacity)
        pass

        # Initialize curve parameters with defaults (will be overridden by user settings in main.py)
        self.control_point_base_fraction = 0.4  # Default base fraction for control point influence
        self.distance_multiplier = 1.2  # Default distance multiplication factor
        self.curve_response_exponent = 1.5  # Default exponential response

        # Initialize the flag for the third control point
        self.enable_third_control_point = True
        # Initialize snap to grid settings
        self.snap_to_grid_enabled = True  # Default to enabled for move mode
        self.snap_to_grid_attach_enabled = True  # Default to enabled for attach/create mode
        # When True, skip the "unsaved changes" confirmation dialogs on close
        self.skip_close_tab_warning = False  # Closing a single dirty tab
        self.skip_quit_warning = False  # Quitting the app with dirty tabs
        # Default extension line settings
        self.extension_length = 100.0
        self.extension_dash_count = 10
        self.extension_dash_width = 2.0
        # Default extension dash gap length (equal to half dash segment length)
        self.extension_dash_gap_length = self.extension_length/(2*self.extension_dash_count) if self.extension_dash_count > 0 else 0.0
        # --- NEW: Arrow head default settings ---
        self.arrow_head_length = 20.0  # Length of arrow head (in pixels)
        self.arrow_head_width = 10.0   # Width of arrow head base (in pixels)
        # --- END NEW ---

        # Default colors that can be changed in settings
        self.default_strand_color = QColor(200, 170, 230, 255)  # Default strand color
        self.default_stroke_color = QColor(0, 0, 0, 255)  # Default stroke color
        # When True, newly created strands get a transparent start outline automatically
        self.default_transparent_start_circle = False

        # Use the default colors for the current colors initially
        self.strand_color = self.default_strand_color
        self.stroke_color = self.default_stroke_color

    def start_new_strand_mode(self, set_number):
        # Comprehensive state reset to ensure consistent behavior across all zoom levels
        self._reset_all_modes_for_new_strand()
        
        self.new_strand_set_number = set_number
        self.new_strand_start_point = None
        self.new_strand_end_point = None
        self.is_drawing_new_strand = True
        self.setCursor(Qt.CrossCursor)
        
        # **Add this line to ensure the color is set**
        if set_number not in self.strand_colors:
            self.strand_colors[set_number] = self.default_strand_color   # Use default strand color instead of hardcoded purple
            pass
        else:
            pass
        
        pass
        
        # Debug logging to verify state save/restore
        if hasattr(self, '_pre_creation_state') and self._pre_creation_state:
            pass
    def load_draw_only_affected_strand_setting(self):
        """Load draw_only_affected_strand setting from user_settings.txt if available."""
        try:
            import os
            import sys
            from PyQt5.QtCore import QStandardPaths
            
            # Use the appropriate directory for each OS
            app_name = "OpenStrand Studio"
            if sys.platform == 'darwin':  # macOS
                program_data_dir = os.path.expanduser('~/Library/Application Support')
                settings_dir = os.path.join(program_data_dir, app_name)
            else:
                program_data_dir = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
                settings_dir = program_data_dir  # AppDataLocation already includes the app name

            file_path = os.path.join(settings_dir, 'user_settings.txt')
            pass
            
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as file:
                    for line in file:
                        line = line.strip()
                        if line.startswith('DrawOnlyAffectedStrand:'):
                            value = line.split(':', 1)[1].strip().lower()
                            draw_only_setting = (value == 'true')
                            pass
                            return draw_only_setting
            else:
                pass
                
            return None
        except Exception as e:
            pass
            return None

    def load_snap_to_grid_setting(self):
        """Load snap_to_grid_enabled setting from user_settings.txt if available."""
        try:
            import os
            import sys
            from PyQt5.QtCore import QStandardPaths
            
            # Use the appropriate directory for each OS
            app_name = "OpenStrand Studio"
            if sys.platform == 'darwin':  # macOS
                program_data_dir = os.path.expanduser('~/Library/Application Support')
                settings_dir = os.path.join(program_data_dir, app_name)
            else:
                program_data_dir = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
                settings_dir = program_data_dir  # AppDataLocation already includes the app name

            file_path = os.path.join(settings_dir, 'user_settings.txt')
            pass
            
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as file:
                    for line in file:
                        line = line.strip()
                        if line.startswith('EnableSnapToGrid:'):
                            value = line.split(':', 1)[1].strip().lower()
                            snap_to_grid_setting = (value == 'true')
                            pass
                            return snap_to_grid_setting
            else:
                pass
                
            return None
        except Exception as e:
            pass
            return None

    def load_snap_to_grid_attach_setting(self):
        """Load snap_to_grid_attach_enabled setting from user_settings.txt if available."""
        try:
            import os
            import sys
            from PyQt5.QtCore import QStandardPaths
            
            # Use the appropriate directory for each OS
            app_name = "OpenStrand Studio"
            if sys.platform == 'darwin':  # macOS
                program_data_dir = os.path.expanduser('~/Library/Application Support')
                settings_dir = os.path.join(program_data_dir, app_name)
            else:
                program_data_dir = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
                settings_dir = program_data_dir  # AppDataLocation already includes the app name

            file_path = os.path.join(settings_dir, 'user_settings.txt')
            pass
            
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as file:
                    for line in file:
                        line = line.strip()
                        if line.startswith('EnableSnapToGridAttach:'):
                            value = line.split(':', 1)[1].strip().lower()
                            snap_attach_setting = (value == 'true')
                            pass
                            return snap_attach_setting
            else:
                pass
                
            return None
        except Exception as e:
            pass
            return None
    
    def load_show_highlights_setting(self):
        """Load show_move_highlights setting from user_settings.txt if available."""
        try:
            import os
            import sys
            from PyQt5.QtCore import QStandardPaths
            
            # Use the appropriate directory for each OS
            app_name = "OpenStrand Studio"
            if sys.platform == 'darwin':  # macOS
                program_data_dir = os.path.expanduser('~/Library/Application Support')
                settings_dir = os.path.join(program_data_dir, app_name)
            else:
                program_data_dir = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
                settings_dir = program_data_dir  # AppDataLocation already includes the app name

            file_path = os.path.join(settings_dir, 'user_settings.txt')
            
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as file:
                    for line in file:
                        line = line.strip()
                        if line.startswith('ShowMoveHighlights:'):
                            value = line.split(':', 1)[1].strip().lower()
                            show_highlights_setting = (value == 'true')
                            return show_highlights_setting
                
            return None
        except Exception as e:
            pass
            return None

    def load_show_hover_highlights_setting(self):
        """Load show_hover_highlights setting from user_settings.txt if available."""
        try:
            import os
            import sys
            from PyQt5.QtCore import QStandardPaths

            # Use the appropriate directory for each OS
            app_name = "OpenStrand Studio"
            if sys.platform == 'darwin':  # macOS
                program_data_dir = os.path.expanduser('~/Library/Application Support')
                settings_dir = os.path.join(program_data_dir, app_name)
            else:
                program_data_dir = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
                settings_dir = program_data_dir  # AppDataLocation already includes the app name

            file_path = os.path.join(settings_dir, 'user_settings.txt')

            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as file:
                    for line in file:
                        line = line.strip()
                        if line.startswith('ShowHoverHighlights:'):
                            value = line.split(':', 1)[1].strip().lower()
                            return (value == 'true')

            return None
        except Exception as e:
            pass
            return None

    def show_control_points(self, visible):
        """Show or hide control points on the canvas."""
        self.control_points_visible = visible
        self.update()  # Redraw the canvas to reflect changes
    
    def zoom_in(self):
        """Increase the zoom level by 10% of current zoom."""
        # Calculate 10% increase of current zoom factor
        zoom_increment = self.zoom_factor * self.zoom_percentage
        new_zoom = self.zoom_factor + zoom_increment
        if new_zoom <= self.max_zoom:
            self.zoom_factor = new_zoom
            self.update_canvas_bounds()
            self.update()
            pass
    
    def zoom_out(self):
        """Decrease the zoom level by 10% of current zoom."""
        # Calculate 10% decrease of current zoom factor
        zoom_decrement = self.zoom_factor * self.zoom_percentage
        new_zoom = self.zoom_factor - zoom_decrement
        if new_zoom >= self.min_zoom:
            old_zoom = self.zoom_factor
            self.zoom_factor = new_zoom
            
            # No automatic pan adjustment - let user control centering with target button
            
            self.update_canvas_bounds()
            self.update()
            pass
    
    def center_all_strands(self):
        """Center all strands in the canvas by calculating their bounding box and adjusting pan offset."""
        if not self.strands:
            pass
            return
            
        # Calculate bounding box of all strands
        min_x = min_y = float('inf')
        max_x = max_y = float('-inf')
        
        for strand in self.strands:
            # Include start and end points
            points = [strand.start, strand.end]
            
            # Include control points if they exist
            if hasattr(strand, 'control_point1') and strand.control_point1:
                points.append(strand.control_point1)
            if hasattr(strand, 'control_point2') and strand.control_point2:
                points.append(strand.control_point2)
                
            # Update bounding box
            for point in points:
                min_x = min(min_x, point.x())
                max_x = max(max_x, point.x())
                min_y = min(min_y, point.y())
                max_y = max(max_y, point.y())
        
        # Calculate center of all strands
        strands_center_x = (min_x + max_x) / 2
        strands_center_y = (min_y + max_y) / 2
        
        # Calculate canvas center
        canvas_center_x = self.width() / 2
        canvas_center_y = self.height() / 2
        
        # Calculate required pan offset to center strands
        # Based on coordinate transformation: screen = (canvas - canvas_center) * zoom + canvas_center + pan_offset
        # For centering: canvas_center = (strands_center - canvas_center) * zoom + canvas_center + pan_offset
        # Solving for pan_offset: pan_offset = (canvas_center - strands_center) * zoom_factor
        self.pan_offset_x = (canvas_center_x - strands_center_x) * self.zoom_factor
        self.pan_offset_y = (canvas_center_y - strands_center_y) * self.zoom_factor
        
        # Update canvas
        self.update_canvas_bounds()
        self.update()
        
        pass
        pass
        pass
        pass

    def reset_for_new_tab(self):
        """Reset the canvas to a clean, empty state for a new/blank tab.

        Clears strands and groups AND every transient interaction/selection
        reference so a fresh tab cannot inherit dangling pointers to a previous
        tab's strands (which would otherwise cause stale rendering or errors on
        the next interaction). Zoom/pan and persistent preferences are kept.
        """
        self.strands = []
        self.level_count = 0
        self.level_colors = {}
        self.level_scope = None
        # A new tab starts with the Strand Style the Settings give new projects
        from strand_style import copy_style as _copy_strand_style, factory_default as _factory_strand_style
        self.strand_style_enabled = bool(getattr(self, 'new_project_strand_style_enabled', False))
        self.default_strand_style = (_copy_strand_style(getattr(self, 'new_project_default_strand_style', None))
                                     or _factory_strand_style())
        self.groups = {}
        self.clear_set_color_state()

        # Selection / active references.
        self.selected_strand = None
        self.selected_strand_index = None
        self.last_selected_strand_index = None
        self.selected_attached_strand = None
        self.current_strand = None
        self.newest_strand = None
        self._cp_filter_strand = None

        # New-strand drawing state.
        self.is_drawing_new_strand = False
        self.new_strand_set_number = None
        self.new_strand_start_point = None
        self.new_strand_end_point = None

        # Group move / rotate transient state.
        self.moving_group = False
        self.move_group_name = None
        self.move_group_layers = None
        self.move_start_pos = None
        self.group_move_start_pos = None
        self.rotating_group = None
        self.rotating_group_name = None
        self.rotation_center = None
        self.original_strand_positions = {}
        self.is_rotating = False
        self.current_rotation_angle = 0.0
        self.pre_rotation_state = {}

        # Angle-adjust / mask transient state.
        self.is_angle_adjusting = False
        self.mask_mode_active = False
        self.mask_selected_strands = []

        state_manager = getattr(self, 'layer_state_manager', None)
        if state_manager is not None:
            state_manager.save_current_state()

        # Reset move-mode internals if present.
        move_mode = getattr(self, 'move_mode', None)
        if move_mode is not None and hasattr(move_mode, 'reset_movement_state'):
            try:
                move_mode.reset_movement_state()
            except Exception:
                pass

        self.update()

    def reset_zoom(self):
        """Reset zoom to 100% and center the view."""
        import traceback
        pass
        for line in traceback.format_stack():
            pass
        
        self.zoom_factor = 1.0
        self.pan_offset_x = 0
        self.pan_offset_y = 0
        self.update()
        pass
    
    def toggle_pan_mode(self):
        """Toggle pan mode on/off"""
        self.pan_mode = not self.pan_mode
        self.pan_start_pos = None
        self.pan_start_offset = None
        self.setCursor(Qt.OpenHandCursor if self.pan_mode else Qt.ArrowCursor)
        self.update()
        # With the hand picked up a drag is next: this paint draws the wider
        # picture a drag moves, so the first drag has it already
        self._pan_settling = self.pan_mode
        pass

    def exit_pan_mode(self):
        """Exit pan mode (used for right-click exit)"""
        if self.pan_mode:
            self.pan_mode = False
            self.pan_start_pos = None
            self.pan_start_offset = None
            self.setCursor(Qt.ArrowCursor)
            self.update()
            pass
            
            # Notify layer panel to update pan button state
            # Try multiple ways to access the layer panel
            layer_panel = None
            
            # Method 1: Through parent
            if hasattr(self, 'parent') and self.parent() and hasattr(self.parent(), 'layer_panel'):
                layer_panel = self.parent().layer_panel
                pass
            
            # Method 2: Through main window
            elif hasattr(self, 'parent') and self.parent() and hasattr(self.parent(), 'main_window'):
                main_window = self.parent().main_window
                if hasattr(main_window, 'layer_panel'):
                    layer_panel = main_window.layer_panel
                    pass
            
            # Method 3: Search through QApplication
            if not layer_panel:
                from PyQt5.QtWidgets import QApplication
                for widget in QApplication.allWidgets():
                    if hasattr(widget, 'pan_button') and hasattr(widget, 'canvas') and widget.canvas == self:
                        layer_panel = widget
                        pass
                        break
            
            # Update the pan button if we found the layer panel
            if layer_panel and hasattr(layer_panel, 'pan_button'):
                layer_panel.pan_button.setChecked(False)
                layer_panel.pan_button.setText("🖐")  # Open hand emoji when inactive
                pass
            else:
                pass

    def _update_pan_button_icon(self, is_panning):
        """Update the layer-panel Pan button during temporary canvas panning."""
        layer_panel = None

        # Method 1: Direct reference
        if hasattr(self, 'layer_panel') and self.layer_panel:
            layer_panel = self.layer_panel

        # Method 2: Through parent
        elif hasattr(self, 'parent') and self.parent() and hasattr(self.parent(), 'layer_panel'):
            layer_panel = self.parent().layer_panel

        # Method 3: Search through QApplication
        if not layer_panel:
            from PyQt5.QtWidgets import QApplication
            for widget in QApplication.allWidgets():
                if hasattr(widget, 'pan_button') and hasattr(widget, 'canvas') and widget.canvas == self:
                    layer_panel = widget
                    break

        # Update the pan button if we found the layer panel
        if layer_panel and hasattr(layer_panel, 'pan_button'):
            layer_panel.pan_button.setChecked(is_panning)
            if is_panning:
                layer_panel.set_layer_panel_button_icon(
                    layer_panel.pan_button,
                    "pan_closed.png",
                    fallback_text="✊",
                )
            else:
                layer_panel.set_layer_panel_button_icon(
                    layer_panel.pan_button,
                    "pan_open.png",
                    fallback_text="🖐",
                )

    def update_canvas_bounds(self):
        """Update the maximum canvas bounds based on current zoom level"""
        if self.zoom_factor < self.min_zoom_achieved:
            self.min_zoom_achieved = self.zoom_factor
            # Calculate visible area at this zoom level
            visible_width = self.width() / self.zoom_factor
            visible_height = self.height() / self.zoom_factor
            
            # Update max canvas bounds
            if self.max_canvas_bounds is None:
                self.max_canvas_bounds = QRectF(-visible_width/2, -visible_height/2, 
                                               visible_width, visible_height)
            else:
                # Expand bounds if necessary
                left = min(self.max_canvas_bounds.left(), -visible_width/2 - self.pan_offset_x/self.zoom_factor)
                top = min(self.max_canvas_bounds.top(), -visible_height/2 - self.pan_offset_y/self.zoom_factor)
                right = max(self.max_canvas_bounds.right(), visible_width/2 - self.pan_offset_x/self.zoom_factor)
                bottom = max(self.max_canvas_bounds.bottom(), visible_height/2 - self.pan_offset_y/self.zoom_factor)
                self.max_canvas_bounds = QRectF(left, top, right - left, bottom - top)
    
    def screen_to_canvas(self, screen_point):
        """Convert screen coordinates to canvas coordinates (accounting for zoom and pan)."""
        canvas_center = QPointF(self.width() / 2, self.height() / 2)
        
        # Convert screen point to canvas coordinates, accounting for pan offset
        canvas_x = (screen_point.x() - canvas_center.x() - self.pan_offset_x) / self.zoom_factor + canvas_center.x()
        canvas_y = (screen_point.y() - canvas_center.y() - self.pan_offset_y) / self.zoom_factor + canvas_center.y()
        
        return QPointF(canvas_x, canvas_y)
    
    def canvas_to_screen(self, canvas_point):
        """Convert canvas coordinates to screen coordinates (accounting for zoom and pan)."""
        canvas_center = QPointF(self.width() / 2, self.height() / 2)
        
        # Convert canvas point to screen coordinates, accounting for pan offset
        screen_x = (canvas_point.x() - canvas_center.x()) * self.zoom_factor + canvas_center.x() + self.pan_offset_x
        screen_y = (canvas_point.y() - canvas_center.y()) * self.zoom_factor + canvas_center.y() + self.pan_offset_y
        
        return QPointF(screen_x, screen_y)
    def paintEvent(self, event):
        """
        Handles the painting of the canvas.
        """
        # Early-exit guard: skip ALL painting while suppression is active
        # (must be checked before super().paintEvent to avoid native crashes)
        if getattr(self, "_suppress_repaint", False):
            return

        if getattr(self, "_painting_in_progress", False):
            return

        self._painting_in_progress = True
        try:
            from strand_style import paint_pass
            with paint_pass():  # what one strand works out about its style's pattern serves the next
                self._paintEventInner(event)
        except Exception as e:
            import traceback
            print(f"[CRASH] paintEvent failed: {e}", flush=True)
            traceback.print_exc()
        finally:
            self._painting_in_progress = False

    def _paintEventInner(self, event):
        """Actual painting logic, called from paintEvent with recursion guard."""
        if not self.use_supersampling:
            try:
                # Call base implementation only for non-supersampled path
                super().paintEvent(event)
            except RuntimeError as e:
                import traceback
                print(f"[CRASH] paintEvent super() failed: {e}")
                traceback.print_exc()
                return

        # Proceed with full painting when not suppressed
        pan_margin_x = pan_margin_y = 0
        picture_changes = self._picture_changes
        if self.use_supersampling:
            # A drag of the canvas only moves the picture already drawn
            if self._show_pan_cache():
                return
            self._pan_cache = None
            # While the canvas is dragged the picture is drawn wider than the
            # canvas, so the drag can bring in what lay beyond its edges
            pan_margin_x, pan_margin_y = self._pan_margin()
            # Create high-resolution buffer for 4x pixel density
            widget_size = self.size()
            buffer_size = widget_size * self.supersampling_factor
            if pan_margin_x or pan_margin_y:
                buffer_size = QSize(widget_size.width() + 2 * pan_margin_x,
                                    widget_size.height() + 2 * pan_margin_y) * int(self.supersampling_factor)
            pass
            
            if (self.render_buffer is None or 
                self.render_buffer.size() != buffer_size):
                # Create high-res buffer with proper format for smooth antialiasing
                self.render_buffer = QImage(buffer_size, QImage.Format_ARGB32_Premultiplied)
                # Fill with transparent background to start clean
                self.render_buffer.fill(Qt.transparent)
                pass
            else:
                # Clear the existing buffer
                self.render_buffer.fill(Qt.transparent)
            
            # Paint everything to the high-resolution buffer at NORMAL coordinates
            painter = QPainter(self.render_buffer)
            
            # Set device pixel ratio for proper high-DPI handling
            # This tells Qt that this painter is working on a high-DPI surface
            if hasattr(painter.device(), 'setDevicePixelRatio'):
                painter.device().setDevicePixelRatio(self.supersampling_factor)
            
            RenderUtils.setup_painter(painter, enable_high_quality=True)
            if pan_margin_x or pan_margin_y:
                # The canvas itself starts past the margin
                painter.translate(pan_margin_x, pan_margin_y)
        else:
            # Standard painting directly to widget
            painter = QPainter(self)
            RenderUtils.setup_painter(painter, enable_high_quality=True)
        
        # The shadow shapes of the last paint, while the strands are the same
        kept_shadow_state = kept_shadows.begin_paint(painter, self) if self._shadows_can_be_kept() else None

        # Apply zoom and pan transformation
        painter.save()
        try:
            canvas_center = QPointF(self.width() / 2, self.height() / 2)
            painter.translate(canvas_center)
            painter.translate(self.pan_offset_x, self.pan_offset_y)  # Apply pan offset
            painter.scale(self.zoom_factor, self.zoom_factor)
            painter.translate(-canvas_center)
        
            # When zoomed out or panning, disable clipping to allow more drawing area
            if (hasattr(self, 'zoom_factor') and self.zoom_factor != 1.0) or \
               (hasattr(self, 'pan_offset_x') and (self.pan_offset_x != 0 or self.pan_offset_y != 0)):
                painter.setClipping(False)

            # Draw the grid, if applicable
            if self.show_grid:
                self.draw_grid(painter)

            # Let the current mode paint under the strands (Rotate mode: the strand where it started)
            if hasattr(self.current_mode, 'draw_under'):
                self.current_mode.draw_under(painter)

            # Reduced high-frequency logging for performance
            # logging.info(f"Painting {len(self.strands)} strands")

            # Check if we're in a mode that supports draw_only_affected_strand
            draw_all_strands = True
        
            # Check MoveMode
            if isinstance(self.current_mode, MoveMode) and self.current_mode.is_moving and self.current_mode.draw_only_affected_strand:
                draw_all_strands = False
                pass
        
        
            # Check RotateMode
            elif hasattr(self, 'rotate_mode') and self.current_mode == self.rotate_mode and hasattr(self.rotate_mode, 'draw_only_affected_strand'):
                if self.rotate_mode.draw_only_affected_strand and self.rotate_mode.is_rotating:
                    draw_all_strands = False
                    pass
        
            # Check AngleAdjustMode
            elif hasattr(self, 'angle_adjust_mode') and self.is_angle_adjusting and hasattr(self.angle_adjust_mode, 'draw_only_affected_strand'):
                if self.angle_adjust_mode.draw_only_affected_strand and self.angle_adjust_mode.active_strand and self.angle_adjust_mode.dialog_is_open:
                    draw_all_strands = False
                    pass

            # Draw ALL existing strands first (background)
            if draw_all_strands:
                # Debug: log all strands that should be drawn
                if hasattr(self, 'current_mode') and isinstance(self.current_mode, MoveMode) and self.current_mode.is_moving:
                    if not hasattr(self, '_logged_strands_list'):
                        self._logged_strands_list = True
                        pass
                        pass
                        pass
                    
                        # Also log which strands have parent_strand
                        for s in self.strands:
                            if hasattr(s, 'parent_strand') and s.parent_strand:
                                pass
                    
                for strand in self.strands:
                    try:
                        # Reduced high-frequency logging for performance
                        # logging.info(f"Drawing strand '{strand.layer_name}'")
                        if not hasattr(strand, 'canvas'):
                            strand.canvas = self  # Ensure all strands have canvas reference

                        # Also draw parent strands that might not be in self.strands
                        # Check if this is an attached strand with a parent
                        if isinstance(strand, AttachedStrand) and hasattr(strand, 'parent_strand') and strand.parent_strand:
                            parent = strand.parent_strand
                            if not hasattr(parent, '_already_drawn_this_frame'):
                                parent._already_drawn_this_frame = True
                                # Draw the parent strand first
                                if not hasattr(parent, 'canvas'):
                                    parent.canvas = self

                                # Apply the same highlighting logic to parent strand
                                parent_is_selected = (parent == self.selected_strand or parent == self.selected_attached_strand or getattr(parent, 'is_selected', False))
                                parent_should_suppress = False
                                parent_should_force = False

                                if (hasattr(self, 'current_mode') and isinstance(self.current_mode, MoveMode) and
                                    (getattr(self.current_mode, 'is_moving_strand_point', False) or getattr(self.current_mode, 'is_moving_control_point', False))):
                                    truly_moving_strands = getattr(self, 'truly_moving_strands', [])
                                    parent_should_be_highlighted = (parent in truly_moving_strands or
                                                                  (hasattr(parent, 'is_selected') and parent.is_selected))

                                    if hasattr(self.current_mode, 'draw_only_affected_strand') and self.current_mode.draw_only_affected_strand:
                                        if not parent_should_be_highlighted:
                                            parent_should_suppress = True
                                    else:
                                        if parent_should_be_highlighted:
                                            parent_should_force = True
                                            if not hasattr(self, '_logged_parent_force_highlight'):
                                                self._logged_parent_force_highlight = True
                                                pass

                                # Draw the parent with appropriate highlighting
                                # In view mode, optionally suppress the selection highlight (presentation/capture)
                                suppress_view_highlight = (isinstance(self.current_mode, ViewMode) and getattr(self, 'view_hide_highlight', False))
                                if (parent_is_selected or parent_should_force) and not isinstance(self.current_mode, MaskMode) and not parent_should_suppress and not suppress_view_highlight:
                                    self.draw_highlighted_strand(painter, parent)
                                else:
                                    parent.draw(painter, skip_painter_setup=True)
                        # --- MODIFIED: Check both selected_strand and selected_attached_strand, plus is_selected property ---
                        is_selected_for_highlight = (strand == self.selected_strand or strand == self.selected_attached_strand or getattr(strand, 'is_selected', False))

                        # Check if we should suppress highlighting due to "drag only affected strand" setting
                        should_suppress_highlight = False
                        should_force_highlight = False  # New flag to force highlighting when toggle is off

                        if (hasattr(self, 'current_mode') and isinstance(self.current_mode, MoveMode) and
                            (getattr(self.current_mode, 'is_moving_strand_point', False) or getattr(self.current_mode, 'is_moving_control_point', False))):
                            truly_moving_strands = getattr(self, 'truly_moving_strands', [])

                            # Also check if this strand is set to be selected by the move mode
                            # This handles the case where paintEvent runs before truly_moving_strands is fully populated
                            strand_should_be_highlighted = (strand in truly_moving_strands or
                                                           (hasattr(strand, 'is_selected') and strand.is_selected))

                            if hasattr(self.current_mode, 'draw_only_affected_strand') and self.current_mode.draw_only_affected_strand:
                                # When toggle is ON: suppress non-moving strands
                                if not strand_should_be_highlighted:
                                    should_suppress_highlight = True
                            else:
                                # When toggle is OFF: force highlight for all strands that should be highlighted
                                if strand_should_be_highlighted:
                                    should_force_highlight = True
                                    if not hasattr(self, '_logged_force_highlight'):
                                        self._logged_force_highlight = True
                                        pass

                        # In view mode, optionally suppress the selection highlight (presentation/capture)
                        suppress_view_highlight = (isinstance(self.current_mode, ViewMode) and getattr(self, 'view_hide_highlight', False))

                        # highlight selected strand if we're not suppressed
                        # Also force highlight if should_force_highlight is True (when toggle is off and strand is moving)
                        if (is_selected_for_highlight or should_force_highlight) and not should_suppress_highlight and not suppress_view_highlight:
                            # Reduced high-frequency logging for performance
                            # logging.info(f"Drawing highlighted selected strand: {strand.layer_name}")
                            self.draw_highlighted_strand(painter, strand)
                        else:
                            # Skip painter setup since it's already configured for the main canvas drawing
                            strand.draw(painter, skip_painter_setup=True)
                            # Reduced high-frequency logging for performance
                            # logging.info(f"Drawing strand: {strand.layer_name}")
                    except Exception as strand_draw_error:
                        import traceback
                        print(f"[CRASH] Error drawing strand {getattr(strand, 'layer_name', 'unknown')}: {strand_draw_error}")
                        traceback.print_exc()
            else:
                # When optimizing, we only draw the affected strand and connected strands
                affected_strand = None
                connected_strands = []
            
                # Handle different modes
                if isinstance(self.current_mode, MoveMode):
                    # --- MODIFIED: Use truly_moving_strands for consistent highlighting ---
                    truly_moving_strands = getattr(self, 'truly_moving_strands', [])
                    pass
                
                    if truly_moving_strands:
                        # Use the first strand as the affected strand
                        affected_strand = truly_moving_strands[0]
                        # All other strands in the list are connected strands
                        connected_strands = truly_moving_strands[1:]
                        pass
                    
                        # Ensure all truly moving strands have is_selected=True
                        for strand in truly_moving_strands:
                            strand.is_selected = True
                    else:
                        # Fallback to the old logic if truly_moving_strands is not available
                        affected_strand = self.current_mode.affected_strand
                    
                        # If we're moving an attached strand, handle it differently
                        if hasattr(self.current_mode, 'temp_selected_strand') and self.current_mode.temp_selected_strand:
                            affected_strand = self.current_mode.temp_selected_strand
                    
                        # If we're explicitly moving a strand that's not the selected one
                        if affected_strand is None and self.current_mode.is_moving:
                            # Try to get the strand from originally_selected_strand
                            affected_strand = self.current_mode.originally_selected_strand
                    
                        # Final fallback to the selected strand if no other strand is being moved
                        if affected_strand is None:
                            # --- MODIFIED: Check both selected_strand and selected_attached_strand for fallback ---
                            affected_strand = self.selected_strand or self.selected_attached_strand
                    
                        # Get any connected/attached strands that are also being affected
                        # Try to get attached strands from the current move operation
                        if affected_strand and self.current_mode.moving_side is not None:
                            # Find connected strands at the moving point
                            moving_point = affected_strand.start if self.current_mode.moving_side == 0 else affected_strand.end
                            for strand in self.strands:
                                if strand != affected_strand:
                                    # Only use state manager connections, never proximity detection
                                    # Check if this strand is actually connected in the state manager
                                    connections = self.layer_state_manager.getConnections()
                                    # Connections format: [start_connection(end_point), end_connection(end_point)]
                                    affected_connections = connections.get(affected_strand.layer_name, ['null', 'null'])
                                    strand_connections = connections.get(strand.layer_name, ['null', 'null'])
                                
                                    # Check if strand appears in affected_strand's connections
                                    is_connected = False
                                    for conn in affected_connections:
                                        if conn != 'null' and strand.layer_name in conn:
                                            is_connected = True
                                            break
                                    if not is_connected:
                                        # Check if affected_strand appears in strand's connections
                                        for conn in strand_connections:
                                            if conn != 'null' and affected_strand.layer_name in conn:
                                                is_connected = True
                                                break
                                
                                    if is_connected:
                                        # If draw_only_affected_strand is enabled, verify connection at moving point
                                        if getattr(self.current_mode, 'draw_only_affected_strand', False):
                                            at_moving_point = (self.current_mode.points_are_close(strand.start, moving_point) or
                                                             self.current_mode.points_are_close(strand.end, moving_point))
                                            if at_moving_point:
                                                connected_strands.append(strand)
                                        else:
                                            # Setting is off, show all connected strands
                                            connected_strands.append(strand)
            
            
                # Handle RotateMode
                elif hasattr(self, 'rotate_mode') and self.current_mode == self.rotate_mode:
                    affected_strand = self.rotate_mode.affected_strand
                    # Get attached strands that are connected to the rotating point
                    if affected_strand and hasattr(affected_strand, 'attached_strands'):
                        connected_strands.extend(affected_strand.attached_strands)
            
                # Handle AngleAdjustMode
                elif hasattr(self, 'angle_adjust_mode') and self.is_angle_adjusting:
                    affected_strand = self.angle_adjust_mode.active_strand
                    # Get attached strands
                    if affected_strand and hasattr(affected_strand, 'attached_strands'):
                        connected_strands.extend(affected_strand.attached_strands)
            
                # Draw the affected strand if available
                if affected_strand:
                    pass
                    # --- REVISED: Handle highlighting based on movement type ---
                    is_actively_moving = isinstance(self.current_mode, MoveMode) and self.current_mode.is_moving
                    is_moving_control_point = isinstance(self.current_mode, MoveMode) and getattr(self.current_mode, 'is_moving_control_point', False)
                    is_selected_for_highlight = (affected_strand == self.selected_strand or affected_strand == self.selected_attached_strand or getattr(affected_strand, 'is_selected', False))
                
                    if is_selected_for_highlight and not isinstance(self.current_mode, MaskMode) and not is_moving_control_point:
                        # Draw with highlight if selected and NOT moving control points (to prevent flickering for strand movement)
                        self.draw_highlighted_strand(painter, affected_strand)
                    else:
                        # Draw without highlight if not selected OR if moving control points
                        self.draw_moving_strand(painter, affected_strand)
                
                    # Draw any connected strands (check if they should be highlighted)
                    for strand in connected_strands:
                        pass
                        # Check if strand is valid (not deleted)
                        if strand in self.strands:
                            # Check if this connected strand should be highlighted
                            is_connected_selected = (strand == self.selected_strand or strand == self.selected_attached_strand or getattr(strand, 'is_selected', False))
                            if is_connected_selected and not isinstance(self.current_mode, MaskMode) and not is_moving_control_point:
                                self.draw_highlighted_strand(painter, strand)
                            else:
                                self.draw_moving_strand(painter, strand)

            # Draw the temporary strand (whether it's a new strand or an attached strand)
            if self.current_strand:
                if not hasattr(self.current_strand, 'canvas'):
                    self.current_strand.canvas = self
                # Log for debugging zoom-out issues
                if hasattr(self, 'zoom_factor') and self.zoom_factor < 1.0:
                    pass
                pass
                pass
                pass
                # Skip painter setup since it's already configured in the main painting loop
                self.current_strand.draw(painter, skip_painter_setup=True)
            elif self.is_drawing_new_strand and self.new_strand_start_point and self.new_strand_end_point:
                if self.new_strand_set_number in self.strand_colors:
                    strand_color = self.strand_colors[self.new_strand_set_number]
                    pass
                else:
                    strand_color = self.default_strand_color
                    pass
                temp_strand = Strand(
                    self.new_strand_start_point,
                    self.new_strand_end_point,
                    self.strand_width,
                    color=strand_color,
                    stroke_color=self.default_stroke_color,
                    stroke_width=self.stroke_width
                )
                temp_strand.canvas = self
                temp_strand.highlight_color = QColor(self.highlight_color)
                temp_strand.draw(painter, skip_painter_setup=True)

            # Only draw control points if they're enabled
            if self.show_control_points:
                self.draw_control_points(painter)

            # Draw strand labels if enabled
            if self.should_draw_names:
                for strand in self.strands:
                    self.draw_strand_label(painter, strand)

            # Draw current mode's custom visualizations (including selected attached strand)
            if hasattr(self.current_mode, 'draw'):
                self.current_mode.draw(painter)

            # Initialize yellow_rectangle before MoveMode block so it's available for eraser overlap check
            yellow_rectangle = None

            # Draw selection area if in MoveMode - MOVED AFTER current_mode.draw to ensure squares are painted after selected attached strand
            if isinstance(self.current_mode, MoveMode):  # Removed the selected_rectangle check
                painter.save()
                try:

                    # Get the selected rectangle if it exists
                    selected_rect = None
                    selected_strand = None
                    selected_side = None
                    # Store the yellow rectangle for overlap checking
                    yellow_rectangle = None
            
                    if self.current_mode.selected_rectangle and self.current_mode.affected_strand and self.current_mode.moving_side is not None:
                        selected_strand = self.current_mode.affected_strand
                        selected_side = self.current_mode.moving_side
                        triangle_has_moved = getattr(selected_strand, 'triangle_has_moved', False)
                
                        # Create the yellow rectangle with the consistent size for overlap checking
                        yellow_square_size = 120  # Size for the yellow selection square
                        half_yellow_size = yellow_square_size / 2
                        square_control_size = 50  # Size for control points
                        half_control_size = square_control_size / 2
                
                        if selected_side == 0:  # Start point
                            yellow_rectangle = QRectF(
                                selected_strand.start.x() - half_yellow_size,
                                selected_strand.start.y() - half_yellow_size,
                                yellow_square_size,
                                yellow_square_size
                            )
                        elif selected_side == 1:  # End point
                            yellow_rectangle = QRectF(
                                selected_strand.end.x() - half_yellow_size,
                                selected_strand.end.y() - half_yellow_size,
                                yellow_square_size,
                                yellow_square_size
                            )
                        elif selected_side == 'control_point1' and hasattr(selected_strand, 'control_point1'):
                            # Use control point size for control points
                            yellow_rectangle = QRectF(
                                selected_strand.control_point1.x() - half_control_size,
                                selected_strand.control_point1.y() - half_control_size,
                                square_control_size,
                                square_control_size
                            )
                        elif selected_side == 'control_point2' and hasattr(selected_strand, 'control_point2'):
                            # Use control point size for control points
                            yellow_rectangle = QRectF(
                                selected_strand.control_point2.x() - half_control_size,
                                selected_strand.control_point2.y() - half_control_size,
                                square_control_size,
                                square_control_size
                            )
                        elif (selected_side == 'control_point_center' and triangle_has_moved
                              and hasattr(self, 'enable_third_control_point') and self.enable_third_control_point
                              and hasattr(selected_strand, 'control_point_center')):
                            # Use control point size for control points
                            yellow_rectangle = QRectF(
                                selected_strand.control_point_center.x() - half_control_size,
                                selected_strand.control_point_center.y() - half_control_size, 
                                square_control_size,
                                square_control_size
                            )
                    
                        # Bias control yellow highlight when moving them
                        elif (selected_side == 'bias_triangle' and triangle_has_moved
                              and hasattr(selected_strand, 'bias_control') and selected_strand.bias_control):
                            bias_square_size = 50  # Same size as regular control points
                            bias_half_size = bias_square_size / 2
                            tp, cp = selected_strand.bias_control.get_bias_control_positions(selected_strand)
                            if tp:
                                yellow_rectangle = QRectF(
                                    tp.x() - bias_half_size,
                                    tp.y() - bias_half_size,
                                    bias_square_size,
                                    bias_square_size
                                )
                        elif (selected_side == 'bias_circle' and triangle_has_moved
                              and hasattr(selected_strand, 'bias_control') and selected_strand.bias_control):
                            bias_square_size = 50  # Same size as regular control points
                            bias_half_size = bias_square_size / 2
                            tp, cp = selected_strand.bias_control.get_bias_control_positions(selected_strand)
                            if cp:
                                yellow_rectangle = QRectF(
                                    cp.x() - bias_half_size,
                                    cp.y() - bias_half_size,
                                    bias_square_size,
                                    bias_square_size
                                )

                    elif isinstance(self.current_mode, MoveMode) and self.current_mode.selected_rectangle:
                        # Fall back to using MoveMode's selected rectangle if needed
                        yellow_rectangle = self.current_mode.selected_rectangle

                    # Track positions where rectangles have been drawn to avoid duplicates
                    drawn_rectangle_positions = []

                    hovered_strand = None
                    hovered_side = None
                    if getattr(self, 'show_hover_highlights', True):
                        hovered_strand = getattr(self.current_mode, 'hovered_strand', None)
                        hovered_side = getattr(self.current_mode, 'hovered_side', None)

                    # Skip drawing all rectangles if in optimized drawing mode or if highlights are disabled
                    if isinstance(self.current_mode, MoveMode) and self.current_mode.is_moving and self.current_mode.draw_only_affected_strand:
                        # When draw_only_affected_strand is enabled, don't draw any control point rectangles
                        pass
                    # Skip drawing if show_move_highlights is disabled
                    elif hasattr(self, 'show_move_highlights') and not self.show_move_highlights:
                        pass
                    # Draw squares around each strand's start/end
                    else:
                        overlay_strands = list(self.strands)
                        for extra_strand in (selected_strand, hovered_strand):
                            if isinstance(extra_strand, AttachedStrand) and extra_strand not in overlay_strands:
                                overlay_strands.append(extra_strand)

                        for strand in overlay_strands:
                            if not isinstance(strand, MaskedStrand):
                                # Skip hidden strands - they should not show moving areas
                                if getattr(strand, 'is_hidden', False):
                                    continue

                                # Locked layers cannot be moved or attached to, so don't
                                # draw their interaction squares (even when selected)
                                if self._is_layer_locked(strand):
                                    continue

                                # Family filter: move_selected_only hides all selection areas for
                                # non-family strands. show_cp_selected_only only hides their control
                                # point squares (filtered below), keeping start/end squares visible.
                                if self.move_selected_only_active():
                                    if not self.is_strand_in_selected_family(strand):
                                        continue
                                # A selected level's block: only its strands can be used
                                # (the setting above gives way to it)
                                elif not self.is_strand_in_level_scope(strand):
                                    continue

                                if hasattr(strand, 'start') and hasattr(strand, 'end'):
                                    # Check if a control point or strand point is being moved
                                    is_moving_control_point = isinstance(self.current_mode, MoveMode) and getattr(self.current_mode, 'is_moving_control_point', False)
                                    is_moving_strand_point = isinstance(self.current_mode, MoveMode) and getattr(self.current_mode, 'is_moving_strand_point', False)
                                    affected_strand = getattr(self.current_mode, 'affected_strand', None) if isinstance(self.current_mode, MoveMode) else None
                                    strand_name = getattr(strand, 'layer_name', None) or getattr(strand, 'set_number', None) or getattr(strand, 'layer', None)
                                    should_log_selection = (is_moving_control_point or is_moving_strand_point)
                                    if should_log_selection:
                                        _write_selection_debug(
                                            self.selection_debug_log_path,
                                            self.selection_debug_logging_enabled,
                                            (
                                                f"Loop strand={strand_name or 'unknown'} id={hex(id(strand))} "
                                                f"affected={getattr(affected_strand, 'layer_name', None) or 'None'} "
                                                f"affected_id={(hex(id(affected_strand)) if affected_strand else 'None')} "
                                                f"is_moving_control_point={is_moving_control_point} "
                                                f"is_moving_strand_point={is_moving_strand_point} "
                                                f"moving_side={getattr(self.current_mode, 'moving_side', None)} "
                                                f"selected_side={selected_side}"
                                            )
                                        )
                            
                                    # If a control point or strand point is being moved, only draw for the affected strand
                                    if (is_moving_control_point or is_moving_strand_point) and strand != affected_strand:
                                        if should_log_selection:
                                            _write_selection_debug(
                                                self.selection_debug_log_path,
                                                self.selection_debug_logging_enabled,
                                                (
                                                    f"Skipping strand={strand_name or 'unknown'} because it is not the affected strand "
                                                    f"(affected={getattr(affected_strand, 'layer_name', None) or 'None'})"
                                                )
                                            )
                                        continue
                                
                                    # Increased square size for better visibility
                                    square_size = 120
                                    half_size = square_size / 2
                                    square_control_size = 50
                                    half_control_size = square_control_size / 2
                                    yellow_square_size = 120  # Size for the yellow selection square
                                    half_yellow_size = yellow_square_size / 2
                            
                                    # Skip drawing only the exact selected point, not any overlapping rectangles
                                    skip_start = (strand == selected_strand and selected_side == 0)
                                    skip_end = (strand == selected_strand and selected_side == 1)
                            
                                    # Create rectangles for checking overlap
                                    start_rect = QRectF(
                                        strand.start.x() - half_size,
                                        strand.start.y() - half_size,
                                        square_size,
                                        square_size
                                    )
                            
                                    end_rect = QRectF(
                                        strand.end.x() - half_size,
                                        strand.end.y() - half_size,
                                        square_size,
                                        square_size
                                    )
                            
                                    # Check if rectangles overlap with yellow rectangle
                                    start_overlaps_yellow = yellow_rectangle and self.rectangles_overlap(start_rect, yellow_rectangle)
                                    end_overlaps_yellow = yellow_rectangle and self.rectangles_overlap(end_rect, yellow_rectangle)
                            
                                    # Check if rectangles already drawn at these positions (to avoid duplicates at connections)
                                    start_already_drawn = False
                                    end_already_drawn = False
                            
                                    for pos in drawn_rectangle_positions:
                                        # Always skip proximity detection in move mode to prevent unwanted connections
                                        if not (hasattr(self, 'current_mode') and isinstance(self.current_mode, MoveMode)):
                                            if self.points_are_close(strand.start, pos):
                                                start_already_drawn = True
                                            if self.points_are_close(strand.end, pos):
                                                end_already_drawn = True
                            
                                    draw_start = not skip_start and not start_overlaps_yellow and not start_already_drawn
                                    draw_end = not skip_end and not end_overlaps_yellow and not end_already_drawn
                                    if should_log_selection:
                                        _write_selection_debug(
                                            self.selection_debug_log_path,
                                            self.selection_debug_logging_enabled,
                                            (
                                                f"Decision strand={strand_name or 'unknown'} "
                                                f"draw_start={draw_start} (skip={skip_start}, overlap={start_overlaps_yellow}, already={start_already_drawn}) "
                                                f"draw_end={draw_end} (skip={skip_end}, overlap={end_overlaps_yellow}, already={end_already_drawn})"
                                            )
                                        )
                            
                                    # Get hovered point position to skip red rectangles at same location
                                    hovered_point_pos = None
                                    if hovered_strand is not None and hovered_side in (0, 1):
                                        hovered_point_pos = hovered_strand.start if hovered_side == 0 else hovered_strand.end

                                    # Default highlight color for non-selected rectangles
                                    red_color = QColor(self.highlight_color)
                                    red_color.setAlpha(38)  # 85% transparency
                                    hover_color = QColor(255, 230, 160, 70)  # Yellow with transparency
                                    painter.setPen(QPen(Qt.black, 2, Qt.SolidLine))  # Solid line for better visibility

                                    # Draw square around start point if not selected, not overlapping with yellow, and not already drawn
                                    if draw_start:
                                        # Check if this start point is being hovered
                                        if strand == hovered_strand and hovered_side == 0:
                                            painter.setBrush(QBrush(hover_color))
                                            painter.drawRect(start_rect)
                                            drawn_rectangle_positions.append(QPointF(strand.start))
                                        else:
                                            # Skip red rectangle if another strand at this position is being hovered
                                            skip_for_hover = hovered_point_pos and self.points_are_close(strand.start, hovered_point_pos)
                                            if not skip_for_hover:
                                                painter.setBrush(QBrush(red_color))
                                                painter.drawRect(start_rect)
                                                drawn_rectangle_positions.append(QPointF(strand.start))

                                    # Draw square around end point if not selected, not overlapping with yellow, and not already drawn
                                    if draw_end:
                                        # Check if this end point is being hovered
                                        if strand == hovered_strand and hovered_side == 1:
                                            painter.setBrush(QBrush(hover_color))
                                            painter.drawRect(end_rect)
                                            drawn_rectangle_positions.append(QPointF(strand.end))
                                        else:
                                            # Skip red rectangle if another strand at this position is being hovered
                                            skip_for_hover = hovered_point_pos and self.points_are_close(strand.end, hovered_point_pos)
                                            if not skip_for_hover:
                                                painter.setBrush(QBrush(red_color))
                                                painter.drawRect(end_rect)
                                                drawn_rectangle_positions.append(QPointF(strand.end))

                                    # Draw squares around control points if present (and not MaskedStrand).
                                    # show_cp_selected_only hides only these CP squares for non-family
                                    # strands; their start/end squares above still draw.
                                    hide_cp_squares = (getattr(self, 'show_cp_selected_only', False)
                                                       and not self.is_strand_in_selected_family(strand))
                                    if not isinstance(strand, MaskedStrand) and not hide_cp_squares:
                                        # Skip drawing only the exact selected control point
                                        skip_cp1 = (strand == selected_strand and selected_side == 'control_point1')
                                        skip_cp2 = (strand == selected_strand and selected_side == 'control_point2')
                                        skip_cp3 = (strand == selected_strand and selected_side == 'control_point_center')
                                        # Check if a control point is being moved
                                        is_moving_control_point = isinstance(self.current_mode, MoveMode) and getattr(self.current_mode, 'is_moving_control_point', False)
                                
                                        # If moving a control point, only draw it for the current strand
                                        if is_moving_control_point and strand != affected_strand:
                                            if should_log_selection:
                                                _write_selection_debug(
                                                    self.selection_debug_log_path,
                                                    self.selection_debug_logging_enabled,
                                                    (
                                                        f"Skipping control points for strand={strand_name or 'unknown'} "
                                                        f"because it is not the affected strand "
                                                        f"(affected={getattr(affected_strand, 'layer_name', None) or 'None'})"
                                                    )
                                                )
                                            continue
                                    
                                        # Create control point rectangles for overlap checking
                                        cp1_rect = None
                                        cp2_rect = None
                                
                                        if hasattr(strand, 'control_point1') and strand.control_point1 is not None:
                                            cp1_rect = QRectF(
                                                strand.control_point1.x() - half_control_size,
                                                strand.control_point1.y() - half_control_size,
                                                square_control_size,
                                                square_control_size
                                            )
                                
                                        if hasattr(strand, 'control_point2') and strand.control_point2 is not None:
                                            cp2_rect = QRectF(
                                                strand.control_point2.x() - half_control_size,
                                                strand.control_point2.y() - half_control_size,
                                                square_control_size,
                                                square_control_size
                                            )
                                        if hasattr(strand, 'control_point_center') and strand.control_point_center is not None:
                                            cp3_rect = QRectF(
                                                strand.control_point_center.x() - half_control_size,
                                                strand.control_point_center.y() - half_control_size,
                                                square_control_size,
                                                square_control_size
                                            )
                                        else:
                                            cp3_rect = None
                                        triangle_has_moved = getattr(strand, 'triangle_has_moved', False)
                                        cp1_drawn = False
                                        cp2_drawn = False
                                        cp3_drawn = False
                                        bias_triangle_drawn = False
                                        bias_circle_drawn = False
                                        # Check if control points overlap with yellow rectangle
                                        cp1_overlaps_yellow = yellow_rectangle and cp1_rect and self.rectangles_overlap(cp1_rect, yellow_rectangle)
                                        cp2_overlaps_yellow = yellow_rectangle and cp2_rect and self.rectangles_overlap(cp2_rect, yellow_rectangle)
                                        cp3_overlaps_yellow = yellow_rectangle and cp3_rect and self.rectangles_overlap(cp3_rect, yellow_rectangle)
                                        # Colors for control points
                                        green_color = QColor(0, 100, 0, 38)  # Green with 85% transparency
                                        # hover_color already defined above
                                        painter.setPen(QPen(Qt.black, 2, Qt.SolidLine))  # Solid line for better visibility

                                        # Get hovered control point position to skip green rectangles at same location
                                        hovered_cp_pos = None
                                        if hovered_strand is not None and hovered_side in ('control_point1', 'control_point2', 'control_point_center'):
                                            if hovered_side == 'control_point1' and hasattr(hovered_strand, 'control_point1'):
                                                hovered_cp_pos = hovered_strand.control_point1
                                            elif hovered_side == 'control_point2' and hasattr(hovered_strand, 'control_point2'):
                                                hovered_cp_pos = hovered_strand.control_point2
                                            elif hovered_side == 'control_point_center' and hasattr(hovered_strand, 'control_point_center'):
                                                hovered_cp_pos = hovered_strand.control_point_center

                                        # If moving a control point, only draw the specific control point being moved
                                        if is_moving_control_point:
                                            if selected_side == 'control_point1' and cp1_rect and not skip_cp1 and not cp1_overlaps_yellow:
                                                if strand == hovered_strand and hovered_side == 'control_point1':
                                                    painter.setBrush(QBrush(hover_color))
                                                    painter.drawRect(cp1_rect)
                                                    cp1_drawn = True
                                                else:
                                                    # Skip green if another control point at this position is hovered
                                                    skip_green = hovered_cp_pos and hasattr(strand, 'control_point1') and self.points_are_close(strand.control_point1, hovered_cp_pos)
                                                    if not skip_green:
                                                        painter.setBrush(QBrush(green_color))
                                                        painter.drawRect(cp1_rect)
                                                        cp1_drawn = True
                                            elif selected_side == 'control_point2' and cp2_rect and not skip_cp2 and not cp2_overlaps_yellow:
                                                if strand == hovered_strand and hovered_side == 'control_point2':
                                                    painter.setBrush(QBrush(hover_color))
                                                    painter.drawRect(cp2_rect)
                                                    cp2_drawn = True
                                                else:
                                                    skip_green = hovered_cp_pos and hasattr(strand, 'control_point2') and self.points_are_close(strand.control_point2, hovered_cp_pos)
                                                    if not skip_green:
                                                        painter.setBrush(QBrush(green_color))
                                                        painter.drawRect(cp2_rect)
                                                        cp2_drawn = True
                                            elif (selected_side == 'control_point_center' and triangle_has_moved and cp3_rect
                                                  and not skip_cp3 and not cp3_overlaps_yellow
                                                  and hasattr(self, 'enable_third_control_point') and self.enable_third_control_point):
                                                if strand == hovered_strand and hovered_side == 'control_point_center':
                                                    painter.setBrush(QBrush(hover_color))
                                                    painter.drawRect(cp3_rect)
                                                    cp3_drawn = True
                                                else:
                                                    skip_green = hovered_cp_pos and hasattr(strand, 'control_point_center') and self.points_are_close(strand.control_point_center, hovered_cp_pos)
                                                    if not skip_green:
                                                        painter.setBrush(QBrush(green_color))
                                                        painter.drawRect(cp3_rect)
                                                        cp3_drawn = True
                                            # Bias controls when moving them
                                            elif (selected_side == 'bias_triangle' and triangle_has_moved
                                                  and hasattr(strand, 'bias_control') and strand.bias_control
                                                  and hasattr(self, 'enable_curvature_bias_control') and self.enable_curvature_bias_control):
                                                tp, cp = strand.bias_control.get_bias_control_positions(strand)
                                                if tp:
                                                    bias_square_size = 50  # Same size as regular control points
                                                    bias_half_size = bias_square_size / 2
                                                    bt_rect = QRectF(tp.x() - bias_half_size, tp.y() - bias_half_size, bias_square_size, bias_square_size)
                                                    painter.drawRect(bt_rect)
                                                    bias_triangle_drawn = True
                                            elif (selected_side == 'bias_circle' and triangle_has_moved
                                                  and hasattr(strand, 'bias_control') and strand.bias_control
                                                  and hasattr(self, 'enable_curvature_bias_control') and self.enable_curvature_bias_control):
                                                tp, cp = strand.bias_control.get_bias_control_positions(strand)
                                                if cp:
                                                    bias_square_size = 50  # Same size as regular control points
                                                    bias_half_size = bias_square_size / 2
                                                    bc_rect = QRectF(cp.x() - bias_half_size, cp.y() - bias_half_size, bias_square_size, bias_square_size)
                                                    painter.drawRect(bc_rect)
                                                    bias_circle_drawn = True
                                        else:
                                            # Normal drawing when not moving a control point
                                            if cp1_rect and not skip_cp1 and not cp1_overlaps_yellow:
                                                if strand == hovered_strand and hovered_side == 'control_point1':
                                                    painter.setBrush(QBrush(hover_color))
                                                    painter.drawRect(cp1_rect)
                                                    cp1_drawn = True
                                                else:
                                                    # Skip green if another control point at this position is hovered
                                                    skip_green = hovered_cp_pos and hasattr(strand, 'control_point1') and self.points_are_close(strand.control_point1, hovered_cp_pos)
                                                    if not skip_green:
                                                        painter.setBrush(QBrush(green_color))
                                                        painter.drawRect(cp1_rect)
                                                        cp1_drawn = True

                                            # Only draw control_point2 moving area if it's shown
                                            # control_point2_shown becomes True when control_point1 is moved
                                            # This makes control_point2 visible and clickable
                                            if cp2_rect and not skip_cp2 and not cp2_overlaps_yellow:
                                                if hasattr(strand, 'control_point2_shown') and strand.control_point2_shown:
                                                    if strand == hovered_strand and hovered_side == 'control_point2':
                                                        painter.setBrush(QBrush(hover_color))
                                                        painter.drawRect(cp2_rect)
                                                        cp2_drawn = True
                                                    else:
                                                        # Skip green if another control point at this position is hovered
                                                        skip_green = hovered_cp_pos and hasattr(strand, 'control_point2') and self.points_are_close(strand.control_point2, hovered_cp_pos)
                                                        if not skip_green:
                                                            painter.setBrush(QBrush(green_color))
                                                            painter.drawRect(cp2_rect)
                                                            cp2_drawn = True
                                            if (triangle_has_moved and cp3_rect and not skip_cp3 and not cp3_overlaps_yellow
                                                    and hasattr(self, 'enable_third_control_point') and self.enable_third_control_point):
                                                if strand == hovered_strand and hovered_side == 'control_point_center':
                                                    painter.setBrush(QBrush(hover_color))
                                                    painter.drawRect(cp3_rect)
                                                    cp3_drawn = True
                                                else:
                                                    # Skip green if another control point at this position is hovered
                                                    skip_green = hovered_cp_pos and hasattr(strand, 'control_point_center') and self.points_are_close(strand.control_point_center, hovered_cp_pos)
                                                    if not skip_green:
                                                        painter.setBrush(QBrush(green_color))
                                                        painter.drawRect(cp3_rect)
                                                        cp3_drawn = True
                                            # Also draw bias control rectangles (transparent green baseline)
                                            if (triangle_has_moved and hasattr(self, 'enable_curvature_bias_control')
                                                    and self.enable_curvature_bias_control
                                                    and hasattr(strand, 'bias_control') and strand.bias_control):
                                                tp, cp_pos = strand.bias_control.get_bias_control_positions(strand)
                                                if tp:
                                                    bias_square_size = 50  # Same size as regular control points
                                                    bias_half_size = bias_square_size / 2
                                                    bt_rect = QRectF(tp.x() - bias_half_size, tp.y() - bias_half_size, bias_square_size, bias_square_size)
                                                    if strand == hovered_strand and hovered_side == 'bias_triangle':
                                                        painter.setBrush(QBrush(hover_color))
                                                        painter.drawRect(bt_rect)
                                                        bias_triangle_drawn = True
                                                    else:
                                                        # Skip green if bias control at this position is hovered
                                                        # (bias controls don't typically overlap, but consistent behavior)
                                                        painter.setBrush(QBrush(green_color))
                                                        painter.drawRect(bt_rect)
                                                        bias_triangle_drawn = True
                                                if cp_pos:
                                                    bias_square_size = 50  # Same size as regular control points
                                                    bias_half_size = bias_square_size / 2
                                                    bc_rect = QRectF(cp_pos.x() - bias_half_size, cp_pos.y() - bias_half_size, bias_square_size, bias_square_size)
                                                    if strand == hovered_strand and hovered_side == 'bias_circle':
                                                        painter.setBrush(QBrush(hover_color))
                                                        painter.drawRect(bc_rect)
                                                        bias_circle_drawn = True
                                                    else:
                                                        # Skip green if bias control at this position is hovered
                                                        painter.setBrush(QBrush(green_color))
                                                        painter.drawRect(bc_rect)
                                                        bias_circle_drawn = True
                                
                                        if should_log_selection:
                                            _write_selection_debug(
                                                self.selection_debug_log_path,
                                                self.selection_debug_logging_enabled,
                                                (
                                                    f"Control point rectangles for strand={strand_name or 'unknown'} "
                                                    f"cp1_drawn={cp1_drawn} cp2_drawn={cp2_drawn} cp3_drawn={cp3_drawn} "
                                                    f"bias_triangle_drawn={bias_triangle_drawn} bias_circle_drawn={bias_circle_drawn}"
                                                )
                                            )
                    # Draw the selected rectangle with yellow color (if highlights are enabled)
                    if self.current_mode.selected_rectangle and (not hasattr(self, 'show_move_highlights') or self.show_move_highlights):
                        # Set up semi-transparent yellow color
                        square_color = QColor(255, 230, 160, 70)  # Yellow with transparency
                        painter.setBrush(QBrush(square_color))
                        painter.setPen(QPen(Qt.black, 2, Qt.SolidLine))  # Solid line for better visibility
                
                        # If we have a selected strand and side, create the yellow square directly
                        if self.current_mode.affected_strand and self.current_mode.moving_side is not None:
                            affected_strand = self.current_mode.affected_strand
                            moving_side = self.current_mode.moving_side
                    
                            # Create a yellow square of the defined size
                            if moving_side == 0:  # Start point
                                yellow_rect = QRectF(
                                    affected_strand.start.x() - half_yellow_size,
                                    affected_strand.start.y() - half_yellow_size,
                                    yellow_square_size,
                                    yellow_square_size
                                )
                                painter.drawRect(yellow_rect)
                            elif moving_side == 1:  # End point
                                yellow_rect = QRectF(
                                    affected_strand.end.x() - half_yellow_size,
                                    affected_strand.end.y() - half_yellow_size,
                                    yellow_square_size,
                                    yellow_square_size
                                )
                                painter.drawRect(yellow_rect)
                            elif moving_side == 'control_point1' and hasattr(affected_strand, 'control_point1'):
                                # Use control point size for control points
                                yellow_rect = QRectF(
                                    affected_strand.control_point1.x() - half_control_size,
                                    affected_strand.control_point1.y() - half_control_size,
                                    square_control_size,
                                    square_control_size
                                )
                                painter.drawRect(yellow_rect)
                            elif moving_side == 'control_point2' and hasattr(affected_strand, 'control_point2'):
                                # Use control point size for control points
                                yellow_rect = QRectF(
                                    affected_strand.control_point2.x() - half_control_size,
                                    affected_strand.control_point2.y() - half_control_size,
                                    square_control_size,
                                    square_control_size
                                )
                                painter.drawRect(yellow_rect)
                            elif moving_side == 'control_point_center' and hasattr(affected_strand, 'control_point_center'):
                                # Use control point size for control points
                                yellow_rect = QRectF(
                                    affected_strand.control_point_center.x() - half_control_size,
                                    affected_strand.control_point_center.y() - half_control_size,
                                    square_control_size,
                                    square_control_size
                                )
                                painter.drawRect(yellow_rect)
                        
                        # Fall back to using the selected_rectangle from MoveMode if direct creation not possible
                        elif isinstance(self.current_mode.selected_rectangle, QPainterPath):
                            painter.drawPath(self.current_mode.selected_rectangle)
                        elif isinstance(self.current_mode.selected_rectangle, QRectF):
                            painter.drawRect(self.current_mode.selected_rectangle)

                finally:
                    painter.restore()

            # Draw the angle adjustment visualization if in angle adjust mode
            if self.is_angle_adjusting and self.angle_adjust_mode and self.angle_adjust_mode.active_strand:
                self.angle_adjust_mode.draw(painter)

            # Draw mask editing interface
            if self.mask_edit_mode and self.editing_masked_strand:
                # Draw the current mask path with semi-transparency
                painter.setBrush(QColor(255, 0, 0, 0))  # Semi-transparent red
                painter.setPen(Qt.NoPen)
                painter.drawPath(self.mask_edit_path)
            
                # Draw the current erase rectangle if it exists
                if self.current_erase_rect:
                    painter.setBrush(QColor(255, 255, 255, 128))  # Semi-transparent white
                    painter.setPen(QPen(Qt.white, 1, Qt.DashLine))
                    painter.drawRect(self.current_erase_rect)

            # Draw visible shadow path(s) if requested
            # Collect all shadow pairs to draw
            shadow_pairs_to_draw = set()
            if self.visible_shadow_casting and self.visible_shadow_receiving:
                shadow_pairs_to_draw.add((self.visible_shadow_casting, self.visible_shadow_receiving))
            shadow_pairs_to_draw.update(self.visible_shadow_paths)

            if shadow_pairs_to_draw:
                from shader_utils import shadow_preview

                # Build a lookup of strands by layer name
                strand_lookup = {s.layer_name: s for s in self.strands}

                for cast_layer, recv_layer in shadow_pairs_to_draw:
                    casting_strand = strand_lookup.get(cast_layer)
                    receiving_strand = strand_lookup.get(recv_layer)

                    if casting_strand and receiving_strand:
                        preview = shadow_preview(
                            self,
                            casting_strand,
                            receiving_strand,
                            cast_layer,
                            recv_layer,
                            painter=painter,
                        )

                        if preview is not None:
                            shadow_path, shadow_clips = preview
                            painter.save()
                            try:
                                # Clipped like the shadow itself, to where it shows.
                                for shadow_clip in shadow_clips:
                                    painter.setClipPath(
                                        shadow_clip, Qt.IntersectClip if painter.hasClipping() else Qt.ReplaceClip)
                                painter.setPen(Qt.NoPen)
                                painter.setBrush(QColor(0, 120, 255, 100))
                                painter.drawPath(shadow_path)
                                # The outline of the whole area, not of each overlapping part.
                                painter.setBrush(Qt.NoBrush)
                                painter.setPen(QPen(QColor(0, 120, 255, 200), 2, Qt.SolidLine))
                                painter.drawPath(shadow_path.simplified())
                            finally:
                                painter.restore()

            # Reduced high-frequency logging for performance during moves
            # logging.info(
            #     f"Paint event completed. Selected strand: "
            #     f"{self.selected_strand.layer_name if self.selected_strand and hasattr(self.selected_strand, 'layer_name') else 'None'}"
            # )

            # Restore painter state before ending (to undo zoom transformation)
        finally:
            painter.restore()
        
        # Handle overlay painting (attach mode circles, etc.)
        self._draw_overlays(painter)
        
        painter.end()
        
        # Clear the frame flags for parent strands
        for strand in self.strands:
            if isinstance(strand, AttachedStrand) and hasattr(strand, 'parent_strand') and strand.parent_strand:
                if hasattr(strand.parent_strand, '_already_drawn_this_frame'):
                    delattr(strand.parent_strand, '_already_drawn_this_frame')
        
        # Clear other temporary flags
        if hasattr(self, '_logged_strands_list'):
            delattr(self, '_logged_strands_list')
        if hasattr(self, '_logged_parent_force_highlight'):
            delattr(self, '_logged_parent_force_highlight')

        kept_shadows.end_paint(self, kept_shadow_state)

        # If using supersampling, now draw the high-res buffer to the widget
        self._pan_settling = False
        if self.use_supersampling:
            if (pan_margin_x or pan_margin_y) and picture_changes == self._picture_changes:
                # What the buffer holds, for the paints that only move it (see _show_pan_cache)
                self._pan_cache = {
                    'origin': (self.pan_offset_x, self.pan_offset_y),
                    'margin': (pan_margin_x, pan_margin_y),
                    'zoom': self.zoom_factor,
                    'size': (self.width(), self.height()),
                    'factor': int(self.supersampling_factor),
                }
            self._blit_render_buffer((pan_margin_x, pan_margin_y) if pan_margin_x or pan_margin_y else None)

    def _blit_render_buffer(self, start=None):
        """Draw the high-res buffer to the widget. When the buffer was drawn
        wider than the canvas for a pan, *start* says where in it the canvas
        starts: (left, top) in canvas pixels."""
        if self.render_buffer is None or self.render_buffer.isNull():
            return
        if not self.isVisible() or self.width() <= 0 or self.height() <= 0:
            return
        # Check native window exists without calling winId() (which
        # forces creation and can trigger recursive paintEvent).
        if not self.testAttribute(Qt.WA_WState_Created):
            return
        try:
            # Guard: after a modal dialog.exec_(), the top-level window's
            # native handle may be temporarily invalid. Check before painting.
            tlw = self.window()
            if tlw is not None:
                wh = tlw.windowHandle()
                if wh is not None and not wh.isExposed():
                    return
            widget_painter = QPainter(self)
            if not widget_painter.isActive():
                return
            RenderUtils.setup_painter(widget_painter, enable_high_quality=True)
            widget_painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
            source = self.render_buffer.rect()
            if start is not None:
                factor = int(self.supersampling_factor)
                source = QRect(start[0] * factor, start[1] * factor, self.width() * factor, self.height() * factor)
            widget_painter.drawImage(self.rect(), self.render_buffer, source)
            widget_painter.end()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Pan cache
    #
    # Dragging the canvas changes nothing but where the picture sits, yet a
    # full paint works every strand and every shadow out again. So the first
    # paint of a drag draws the picture wider than the canvas (_pan_margin),
    # and the paints that follow only move it (_show_pan_cache). Anything that
    # asks for a redraw (update, repaint) ends that, and so does a drag past
    # the margin: the next paint is a full one. The picture is kept for the
    # next drag, and drawn again after a drag that left little of its margin
    # (_settle_after_pan).
    # ------------------------------------------------------------------
    _pan_cache = None
    _pan_drag_moved = False
    _pan_settling = False
    _picture_changes = 0
    PAN_CACHE_MARGIN = 0.5  # How far past each edge the picture is drawn, as a share of the canvas
    PAN_CACHE_MAX_BYTES = 200 * 1024 * 1024  # The most memory the wider picture may take
    PAN_SETTLE_MS = 200  # How long after a drag the picture is drawn again, if the drag used up its margin

    def _shadows_can_be_kept(self):
        """Whether this paint may reuse, and leave behind, shadow shapes
        (kept_shadows). Not while a strand is being dragged, turned or
        bent: the shapes change with every paint then."""
        if not getattr(self, 'shadow_enabled', True):
            return False
        mode = getattr(self, 'current_mode', None)
        return not (getattr(mode, 'is_moving', False) or getattr(mode, 'is_rotating', False)
                    or getattr(self, 'is_angle_adjusting', False))

    def _pan_cache_possible(self):
        """Whether the picture can be drawn wider than the canvas and moved.
        Not while a strand is moved or rotated (those paints lay their own
        canvas-sized layers), nor at a supersampling that is not a whole
        number (a move would not land on whole pixels)."""
        if not self.use_supersampling:
            return False
        factor = self.supersampling_factor
        if factor < 1 or float(factor) != int(factor):
            return False
        mode = getattr(self, 'current_mode', None)
        if getattr(mode, 'is_moving', False) or getattr(mode, 'is_rotating', False):
            return False
        if getattr(self, 'is_angle_adjusting', False):
            return False
        return True

    def _pan_margin(self):
        """How far past the canvas the picture is drawn on each side, in canvas
        pixels: (0, 0) unless the canvas is being dragged, or was just now."""
        dragging = self._pan_drag_moved and self.pan_start_pos is not None
        if not (dragging or self._pan_settling) or not self._pan_cache_possible():
            return 0, 0
        width, height = self.width(), self.height()
        if width <= 0 or height <= 0:
            return 0, 0
        factor = int(self.supersampling_factor)
        share = self.PAN_CACHE_MARGIN
        # Less of a margin on a large canvas, where the wider picture would take too much memory
        canvas_bytes = width * height * factor * factor * 4
        most = (math.sqrt(self.PAN_CACHE_MAX_BYTES / canvas_bytes) - 1) / 2
        share = min(share, most)
        if share <= 0:
            return 0, 0
        return int(width * share), int(height * share)

    def _show_pan_cache(self):
        """Paint the canvas by moving the picture already drawn. False when a
        full paint is needed: there is no such picture, something has asked
        for a redraw since, the zoom or the canvas size changed, the canvas
        was dragged past the picture's margin or by part of a pixel."""
        cache = self._pan_cache
        if cache is None:
            return False
        if self.pan_start_pos is None and not self._pan_settle_timer.isActive():
            # Only a drag, and the moment after it, are painted this way
            return False
        buffer = self.render_buffer
        if buffer is None or buffer.isNull() or not self._pan_cache_possible():
            return False
        factor = cache['factor']
        margin_x, margin_y = cache['margin']
        width, height = cache['size']
        if (factor != int(self.supersampling_factor) or cache['zoom'] != self.zoom_factor
                or (width, height) != (self.width(), self.height())
                or buffer.width() != (width + 2 * margin_x) * factor
                or buffer.height() != (height + 2 * margin_y) * factor):
            return False
        moved_x = self.pan_offset_x - cache['origin'][0]
        moved_y = self.pan_offset_y - cache['origin'][1]
        whole_x, whole_y = int(round(moved_x)), int(round(moved_y))
        if abs(moved_x - whole_x) > 1e-6 or abs(moved_y - whole_y) > 1e-6:
            return False
        if abs(whole_x) > margin_x or abs(whole_y) > margin_y:
            return False
        self._blit_render_buffer((margin_x - whole_x, margin_y - whole_y))
        return True

    def _pan_moved(self):
        """A drag moved the canvas: paint it, without asking for the redraw
        that update() stands for (nothing but the offset has changed)."""
        self._pan_drag_moved = True
        self._pan_settle_timer.stop()
        QWidget.update(self)

    def _pan_released(self):
        """A drag of the canvas ended: the picture stays as it was moved. For
        a moment a paint still only moves it (the last move's paint may come
        after the button is let go); then see _settle_after_pan."""
        moved, self._pan_drag_moved = self._pan_drag_moved, False
        if moved and self._pan_cache is not None:
            self._pan_settle_timer.start(self.PAN_SETTLE_MS)

    def _settle_after_pan(self):
        """A moment after a drag: draw the picture again around where the
        drag left the canvas, if the drag used up more than half of its margin
        on a side, so the next drag has room. Otherwise the picture stays as
        it is, ready for the next drag: a full paint can take seconds on a
        large design, and the picture on the canvas is right as it is."""
        cache = self._pan_cache
        if cache is None or self.pan_start_pos is not None:
            return
        margin_x, margin_y = cache['margin']
        if (abs(self.pan_offset_x - cache['origin'][0]) * 2 <= margin_x
                and abs(self.pan_offset_y - cache['origin'][1]) * 2 <= margin_y):
            return
        self._pan_cache = None
        self._pan_settling = True
        QWidget.update(self)

    def _picture_changed(self):
        """Something asked for a redraw: the picture drawn for a pan is no
        longer the canvas's."""
        self._picture_changes += 1
        self._pan_cache = None

    def _draw_overlays(self, painter):
        """Draw overlay elements like attach mode circles."""
        # Note: painter is already set up with transformations when this is called
        
        # Apply zoom transformation for overlays
        painter.save()
        try:
            canvas_center = QPointF(self.width() / 2, self.height() / 2)
            painter.translate(canvas_center)
            painter.translate(self.pan_offset_x, self.pan_offset_y)  # Apply pan offset
            painter.scale(self.zoom_factor, self.zoom_factor)
            painter.translate(-canvas_center)
        
            # When zoomed out or panning, disable clipping for overlay painter
            if (hasattr(self, 'zoom_factor') and self.zoom_factor != 1.0) or \
               (hasattr(self, 'pan_offset_x') and (self.pan_offset_x != 0 or self.pan_offset_y != 0)):
                painter.setClipping(False)

            # Draw attach-mode circles on top (if highlights are enabled)
            if isinstance(self.current_mode, AttachMode) and (not hasattr(self, 'show_move_highlights') or self.show_move_highlights):
                painter.save()
                try:

                    # Get affected state - if a circle is pressed/selected, only draw that one
                    affected_strand = getattr(self.current_mode, 'affected_strand', None)
                    affected_point = getattr(self.current_mode, 'affected_point', None)

                    for strand in self.strands:
                        if isinstance(strand, MaskedStrand):
                            continue

                        # Skip hidden strands - they should not show attachment areas
                        if getattr(strand, 'is_hidden', False):
                            continue

                        # Locked layers cannot receive attachments - no attach circles
                        if self._is_layer_locked(strand):
                            continue

                        # A level's block selected in the layer panel: only its
                        # strands can be attached to, so only they get circles
                        if not self.is_strand_in_level_scope(strand):
                            continue

                        # If a circle is pressed/selected, skip all other strands
                        if affected_strand is not None and strand != affected_strand:
                            continue

                        # Get hover state from AttachMode (only if hover highlights are enabled)
                        hovered_strand = None
                        hovered_point = None
                        if getattr(self, 'show_hover_highlights', True):
                            hovered_strand = getattr(self.current_mode, 'hovered_strand', None)
                            hovered_point = getattr(self.current_mode, 'hovered_point', None)
                        hover_color = QColor(255, 230, 160, 140)  # Yellow for hover (same as selected)

                        # Draw circles regardless of proximity to other points
                        # Start circle - check has_circles[0] instead of start_attached
                        if not strand.has_circles[0]:  # Show circle if no attachment at start
                            # Skip if another point on this strand is affected
                            if affected_strand == strand and affected_point != 0:
                                pass  # Don't draw start circle if end is affected
                            # Highlight if currently affected
                            elif (affected_strand == strand and affected_point == 0):
                                circle_color = QColor(255, 230, 160, 140)  # Yellow with transparency (selected)
                                painter.setBrush(RenderUtils.create_smooth_brush(circle_color))
                                painter.setPen(RenderUtils.create_smooth_pen(Qt.black, 2))
                                circle_size = 120
                                radius = circle_size / 2
                                start_ellipse = QRectF(
                                    strand.start.x() - radius,
                                    strand.start.y() - radius,
                                    circle_size,
                                    circle_size
                                )
                                painter.drawEllipse(start_ellipse)
                            elif strand == hovered_strand and hovered_point == 0:
                                circle_color = hover_color  # Yellow for hover
                                painter.setBrush(RenderUtils.create_smooth_brush(circle_color))
                                painter.setPen(RenderUtils.create_smooth_pen(Qt.black, 2))
                                circle_size = 120
                                radius = circle_size / 2
                                start_ellipse = QRectF(
                                    strand.start.x() - radius,
                                    strand.start.y() - radius,
                                    circle_size,
                                    circle_size
                                )
                                painter.drawEllipse(start_ellipse)
                            else:
                                circle_color = QColor(self.highlight_color)
                                circle_color.setAlpha(60)  # Default with transparency
                                painter.setBrush(RenderUtils.create_smooth_brush(circle_color))
                                painter.setPen(RenderUtils.create_smooth_pen(Qt.black, 2))
                                circle_size = 120
                                radius = circle_size / 2
                                start_ellipse = QRectF(
                                    strand.start.x() - radius,
                                    strand.start.y() - radius,
                                    circle_size,
                                    circle_size
                                )
                                painter.drawEllipse(start_ellipse)

                        # End circle - check has_circles[1] instead of end_attached
                        if not strand.has_circles[1]:  # Show circle if no attachment at end
                            # Skip if another point on this strand is affected
                            if affected_strand == strand and affected_point != 1:
                                pass  # Don't draw end circle if start is affected
                            # Highlight if currently affected
                            elif (affected_strand == strand and affected_point == 1):
                                circle_color = QColor(255, 230, 160, 140)  # Yellow with transparency (selected)
                                painter.setBrush(RenderUtils.create_smooth_brush(circle_color))
                                painter.setPen(RenderUtils.create_smooth_pen(Qt.black, 2))
                                circle_size = 120
                                radius = circle_size / 2
                                end_ellipse = QRectF(
                                    strand.end.x() - radius,
                                    strand.end.y() - radius,
                                    circle_size,
                                    circle_size
                                )
                                painter.drawEllipse(end_ellipse)
                            elif strand == hovered_strand and hovered_point == 1:
                                circle_color = hover_color  # Yellow for hover
                                painter.setBrush(RenderUtils.create_smooth_brush(circle_color))
                                painter.setPen(RenderUtils.create_smooth_pen(Qt.black, 2))
                                circle_size = 120
                                radius = circle_size / 2
                                end_ellipse = QRectF(
                                    strand.end.x() - radius,
                                    strand.end.y() - radius,
                                    circle_size,
                                    circle_size
                                )
                                painter.drawEllipse(end_ellipse)
                            else:
                                circle_color = QColor(0, 0, 255, 60)  # Default blue
                                painter.setBrush(RenderUtils.create_smooth_brush(circle_color))
                                painter.setPen(RenderUtils.create_smooth_pen(Qt.black, 2))
                                circle_size = 120
                                radius = circle_size / 2
                                end_ellipse = QRectF(
                                    strand.end.x() - radius,
                                    strand.end.y() - radius,
                                    circle_size,
                                    circle_size
                                )
                                painter.drawEllipse(end_ellipse)

                finally:
                    painter.restore()
            # ---------------------------------------------------------

            # A dialog's own marks on the canvas (Stretch Group: the ends it
            # pulls, the strands it packs against, crossings it can't read),
            # in canvas coordinates, on top of everything
            overlay = getattr(self, 'dialog_overlay', None)
            if overlay is not None:
                painter.save()
                try:
                    overlay(painter)
                except RuntimeError:
                    self.dialog_overlay = None  # its dialog is gone
                finally:
                    painter.restore()
        finally:
            painter.restore()  # Restore zoom transformation
        # ---------------------------------------------------------
    
    def toggle_supersampling(self):
        """Toggle 4x supersampling for crisp rendering."""
        self.use_supersampling = not self.use_supersampling
        # Clear the render buffer when toggling to force recreation
        self.render_buffer = None
        self.update()  # Trigger repaint
        pass
        
        # Also log which rendering path is being used
        if hasattr(self, 'strands'):
            for strand in self.strands[:1]:  # Just check first strand
                zoom_factor = getattr(self, 'zoom_factor', 1.0)
                pass
    
    def set_supersampling_factor(self, factor):
        """Set the supersampling factor (default 4.0 for 4x crispness)."""
        self.supersampling_factor = float(factor)
        # Clear the render buffer to force recreation with new factor
        self.render_buffer = None
        if self.use_supersampling:
            self.update()  # Trigger repaint if currently using supersampling
        pass

    def toggle_control_points(self):
        """Toggle the visibility of control points."""
        self.show_control_points = not self.show_control_points
        pass
        
        # Make sure both implementations respect the toggle state
        for strand in self.strands:
            if hasattr(strand, 'show_control_points'):
                strand.show_control_points = self.show_control_points
                
        self.update()  # Force a redraw of the canvas
        
        # Update the button state to match the canvas state
        if hasattr(self, 'main_window') and self.main_window:
            if hasattr(self.main_window, 'toggle_control_points_button'):
                self.main_window.toggle_control_points_button.setChecked(self.show_control_points)
                pass
        
        # Persist in undo/redo history if available
        if hasattr(self, 'undo_redo_manager') and self.undo_redo_manager:
            # Force immediate save to capture this state change
            self.undo_redo_manager._last_save_time = 0
            self.undo_redo_manager.save_state(
                action='system.setting', source='panel',
                detail='control points ' + ('on' if self.show_control_points else 'off'))
            pass

    def toggle_shadow(self):
        """Toggle shadow rendering on or off."""
        self.shadow_enabled = not self.shadow_enabled
        pass

        # Sync per-strand shadow flags so drawing logic matches the global toggle.
        for strand in getattr(self, 'strands', []):
            try:
                strand.should_draw_shadow = self.shadow_enabled
            except Exception:
                # Keep going even if a particular strand is missing the attribute.
                pass

        self.update()  # Force a redraw of the canvas to apply the change

        # Update the button state to match the canvas state
        if hasattr(self, 'main_window') and self.main_window:
            if hasattr(self.main_window, 'toggle_shadow_button'):
                self.main_window.toggle_shadow_button.setChecked(self.shadow_enabled)
                pass
        
        # Edits made while shadows were off skipped the auto shadow overrides;
        # bring them up to date before the snapshot below records them.
        if self.shadow_enabled:
            from auto_shadow import recompute_auto_shadow_overrides
            recompute_auto_shadow_overrides(self)

        # Persist in undo/redo history if available
        if hasattr(self, 'undo_redo_manager') and self.undo_redo_manager:
            # Force immediate save to capture this state change
            self.undo_redo_manager._last_save_time = 0
            self.undo_redo_manager.save_state(
                action='system.setting', source='panel',
                detail='shadow ' + ('on' if self.shadow_enabled else 'off'))
            pass
        
    def set_shadow_color(self, color):
        """Set the shadow color for all strands."""
        pass
        
        # Create a fresh QColor to avoid reference issues
        self.default_shadow_color = QColor(color.red(), color.green(), color.blue(), color.alpha())
        
        # Apply to all existing strands
        for strand in self.strands:
            # Create a fresh QColor for each strand to avoid reference issues
            strand.shadow_color = QColor(color.red(), color.green(), color.blue(), color.alpha())
        
        pass
        self.update()  # Force a redraw of the canvas to apply the change

    def set_stroke_color(self, color):
        """Set the stroke color for all strands."""
        pass
        
        # Create a fresh QColor to avoid reference issues
        self.default_stroke_color = QColor(color.red(), color.green(), color.blue(), color.alpha())
        
        # Apply to all existing strands
        for strand in self.strands:
            # Create a fresh QColor for each strand to avoid reference issues
            strand.stroke_color = QColor(color.red(), color.green(), color.blue(), color.alpha())
            
            # Preserve independently transparent start/end outlines while
            # updating every visible attached-strand outline.
            if strand.__class__.__name__ == 'AttachedStrand':
                self._update_visible_circle_strokes(strand, color)
        
        pass
        self.update()  # Force a redraw of the canvas to apply the change





    def create_masked_layer(self, strand1, strand2):
        """
        Create a masked layer from two selected strands.

        Args:
            strand1 (Strand): The first strand to be masked.
            strand2 (Strand): The second strand to be masked.
        """
        pass

        # Check if a masked layer already exists for these strands
        if self.mask_exists(strand1, strand2):
            pass
            return
            
        # Check if the strands actually intersect before creating a masked layer
        # This prevents creating masked layers for non-intersecting strands
        try:
            # Create temporary MaskedStrand to use its helper method
            temp_masked = MaskedStrand(strand1, strand2)
            
            # Get the stroked paths for both strands
            path1 = temp_masked.get_stroked_path_for_strand(strand1)
            path2 = temp_masked.get_stroked_path_for_strand(strand2)
            
            # Calculate the intersection
            intersection_path = path1.intersected(path2)
            
            # If there's no intersection, don't create a masked layer
            if intersection_path.isEmpty():
                pass
                return
                
            pass
            
            # Use the already created temp_masked instead of creating a new one
            masked_strand = temp_masked
        except Exception as e:
            pass
            # Create the masked strand if the intersection check fails
            masked_strand = MaskedStrand(strand1, strand2)
        
        # Set the shadow color to the default shadow color
        if hasattr(self, 'default_shadow_color') and self.default_shadow_color:
            # Create a fresh QColor instance to avoid reference issues
            masked_strand.shadow_color = QColor(
                self.default_shadow_color.red(),
                self.default_shadow_color.green(),
                self.default_shadow_color.blue(),
                self.default_shadow_color.alpha()
            )
            pass
        else:
            # Fall back to default shadow color if not set
            masked_strand.shadow_color = QColor(0, 0, 0, 150)

        # Add the new masked strand to the canvas
        self.add_strand(masked_strand)
        
        # Update the layer panel if it exists
        if self.layer_panel:
            button = self.layer_panel.add_masked_layer_button(
                self.strands.index(strand1),
                self.strands.index(strand2)
            )
            button.color_changed.connect(self.handle_color_change)
        
        # Set the color of the masked strand
        masked_strand.set_color(strand1.color)
        
        # Update the masked strand's layer name
        masked_strand.layer_name = f"{strand1.layer_name}_{strand2.layer_name}"
        
        # Log the creation of the masked layer
        pass
        
        # Clear any existing selection
        self.clear_selection()
        

        # Emit the masked_layer_created signal
        self.update()
        self.masked_layer_created.emit(masked_strand)

        # The weave changed: refresh the auto-managed shadow overrides so the
        # masked-under strand stops casting residue shadows onto the fabric.
        # Runs AFTER the emit so layer_state_manager's order includes the mask.
        from auto_shadow import recompute_auto_shadow_overrides
        recompute_auto_shadow_overrides(self)

        # Emit a signal if needed (e.g., to update other parts of the UI)
        # self.mask_created.emit(masked_strand)  # Uncomment if you have this signal
        
        # If you're using an undo stack, you might want to add this action to it
        # self.undo_stack.push(CreateMaskCommand(self, strand1, strand2, masked_strand))
        
        # Return the new masked strand in case it's needed
        return masked_strand

    def mask_exists(self, strand1, strand2):
        for strand in self.strands:
            if isinstance(strand, MaskedStrand):
                # Only check if it's the exact same mask (same strands in same order)
                # This allows creating masks with different selection orders (e.g., x_y_z_w and z_w_x_y)
                if (strand.first_selected_strand == strand1 and strand.second_selected_strand == strand2):
                    return True
        return False
    
    def handle_color_change(self, set_number, color):
        """Handle color change for a set of strands."""
        self.update_color_for_set(set_number, color)
        if self.layer_panel:
            self.layer_panel.update_colors_for_set(set_number, color)
        self.update()
    def draw_grid(self, painter):
        try:
            """Draw the grid on the canvas, accounting for zoom level."""
            # Adjust grid appearance based on zoom level
            if hasattr(self, 'zoom_factor') and self.zoom_factor != 1.0:
                # Adjust line thickness and opacity based on zoom
                if self.zoom_factor < 0.5:
                    # When very zoomed out, make grid lines slightly thicker and more visible
                    line_width = 1.5
                    color = QColor(180, 180, 180)  # Slightly darker
                elif self.zoom_factor < 1.0:
                    # When moderately zoomed out, standard appearance
                    line_width = 1
                    color = QColor(200, 200, 200)
                else:
                    # When zoomed in, keep standard appearance
                    line_width = 1
                    color = QColor(200, 200, 200)
            else:
                line_width = 1
                color = QColor(200, 200, 200)
                
            painter.setPen(QPen(color, line_width))
            
            # Get the content's bounding box
            content_rect = self.get_bounding_rect()
    
            # Get the visible area in canvas coordinates
            top_left_canvas = self.screen_to_canvas(QPointF(0, 0))
            bottom_right_canvas = self.screen_to_canvas(QPointF(self.width(), self.height()))
            visible_rect = QRectF(top_left_canvas, bottom_right_canvas)
            
            # The area to draw the grid on is the union of the content and what's visible
            if hasattr(self, 'zoom_factor') and self.zoom_factor > 1.0:
                fixed_size = 8000
                # Center the fixed-size grid area around the current view's center
                grid_area = QRectF(
                    visible_rect.center().x() - fixed_size / 2,
                    visible_rect.center().y() - fixed_size / 2,
                    fixed_size,
                    fixed_size
                )
            else:
                grid_area = content_rect.united(visible_rect) if not content_rect.isEmpty() else visible_rect
                
                # Add padding to ensure the grid is drawn well beyond the edges.
                padding = max(self.width(), self.height()) / self.zoom_factor
                grid_area.adjust(-padding, -padding, padding, padding)
    
            left = grid_area.left()
            top = grid_area.top()
            right = grid_area.right()
            bottom = grid_area.bottom()
            
            # Calculate grid line positions
            # Find the first grid line position that's <= left bound
            start_x = int(left // self.grid_size) * self.grid_size
            start_y = int(top // self.grid_size) * self.grid_size
            
            # Draw vertical lines
            x = start_x
            while x <= right:
                painter.drawLine(int(x), int(top), int(x), int(bottom))
                x += self.grid_size
                
            # Draw horizontal lines
            y = start_y
            while y <= bottom:
                painter.drawLine(int(left), int(y), int(right), int(y))
                y += self.grid_size
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in draw_grid: {e}")
            return

    def _calculate_strand_curve_center(self, strand):
        try:
            """Calculate the actual center point on the Bézier curve path.
    
            For strands with three control points (when control_point_center is locked),
            the center is the junction point between the two cubic Bézier segments.
    
            For standard strands with two control points, we calculate the point at t=0.5
            on the virtual cubic Bézier curve.
    
            For straight lines (unmoved control points), we use the linear midpoint.
            """
            # Check if using three control points mode
            if (hasattr(strand, 'canvas') and strand.canvas and
                hasattr(strand.canvas, 'enable_third_control_point') and
                strand.canvas.enable_third_control_point and
                hasattr(strand, 'control_point_center_locked') and
                strand.control_point_center_locked):
                # The center control point IS the midpoint of the curve
                return strand.control_point_center
    
            # Check if control points are at their default positions (unmoved)
            cp1_at_start = (abs(strand.control_point1.x() - strand.start.x()) < 1.0 and
                           abs(strand.control_point1.y() - strand.start.y()) < 1.0)
            cp2_at_start = (abs(strand.control_point2.x() - strand.start.x()) < 1.0 and
                           abs(strand.control_point2.y() - strand.start.y()) < 1.0)
    
            if cp1_at_start and cp2_at_start:
                # Straight line - linear midpoint is correct
                return (strand.start + strand.end) / 2
    
            # For standard two-control-point mode, calculate the virtual center point
            # This matches the logic in strand.get_path() lines 1238-1240
            virtual_center = QPointF(
                (strand.control_point1.x() + strand.control_point2.x()) / 2,
                (strand.control_point1.y() + strand.control_point2.y()) / 2
            )
    
            # The virtual center is used to create two cubic Bézier segments
            # The actual midpoint of the curve is at the junction between these segments
            # which is the virtual center point itself when the curve passes through it
            return virtual_center
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in _calculate_strand_curve_center: {e}")
            return

    def draw_strand_label(self, painter, strand):
        try:
            """Draw the label for a strand."""
            if isinstance(strand, MaskedStrand):
                mask_path = strand.get_mask_path()
                center = mask_path.boundingRect().center()
            else:
                # Calculate the actual center point ON the Bézier curve path
                center = self._calculate_strand_curve_center(strand)
    
            text = getattr(strand, 'layer_name', f"{strand.set_number}_1")
            font = painter.font()
            font.setPointSize(12)  # You can adjust this value to change the font size
            painter.setFont(font)
    
            metrics = painter.fontMetrics()
            text_width = metrics.width(text)
            text_height = metrics.height()
    
            text_rect = QRectF(center.x() - text_width / 2, center.y() - text_height / 2, text_width, text_height)
    
            text_path = QPainterPath()
            text_path.addText(text_rect.center().x() - text_width / 2, text_rect.center().y() + text_height / 4, font, text)
    
            if isinstance(strand, MaskedStrand):
                painter.setClipPath(mask_path)
    
            # Draw white outline
            painter.setPen(QPen(Qt.white, 6, Qt.SolidLine))
            painter.drawPath(text_path)
    
            # Draw black text
            painter.setPen(QPen(Qt.black, 2, Qt.SolidLine))
            painter.fillPath(text_path, QBrush(Qt.black))
            painter.drawPath(text_path)
    
            if isinstance(strand, MaskedStrand):
                painter.setClipping(False)
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in draw_strand_label: {e}")
            return

    def draw_highlighted_strand(self, painter, strand):
        try:
            """Draw a highlighted version of a strand."""
            if isinstance(strand, MaskedStrand):
                self.draw_highlighted_masked_strand(painter, strand)
            else:
                # Check if the strand is hidden - if so, just draw it normally without C-shapes
                if hasattr(strand, 'is_hidden') and strand.is_hidden:
                    # Skip painter setup since it's already configured in the main drawing loop
                    strand.draw(painter, skip_painter_setup=True)
                    return
                    
                # Check if we're moving a control point and get lock mode info
                is_moving_control_point = False
                is_strand_locked = False
                if hasattr(self, 'current_mode') and self.current_mode.__class__.__name__ == 'MoveMode':
                    move_mode = self.current_mode
                    is_moving_control_point = move_mode.is_moving_control_point
                    
                    # Check if strand is locked in lock mode
                    if move_mode.lock_mode_active and strand in self.strands:
                        strand_index = self.strands.index(strand)
                        is_strand_locked = strand_index in move_mode.locked_layers
                
                # Also check if strand is locked in layer panel (even outside of move mode)
                if not is_strand_locked and self.layer_panel and strand in self.strands:
                    strand_index = self.strands.index(strand)
                    is_strand_locked = strand_index in self.layer_panel.locked_layers
                    if is_strand_locked:
                        pass
    
                # Draw the regular strand first (including shadow)
                strand.draw(painter, skip_painter_setup=True)

                # --- Canvas-level C-shape drawing disabled ---
                # C-shape highlights are now handled inside strand's _draw_unified_highlight
                # as part of the unified path. Commenting out to avoid double-drawing.
                _skip_canvas_c_shapes = True
                for i, has_circle in enumerate(strand.has_circles):
                    # Skip drawing C-shapes when moving control points or when strand is locked
                    if has_circle:
                        if is_moving_control_point:
                            pass
                        elif is_strand_locked:
                            pass
                        elif not has_circle:
                            pass
                        else:
                            # Reduced high-frequency logging for performance during moves
                            # logging.info(f"Drawing C-shape for {strand.layer_name} at position {i}")
                            pass
                    
                    # Check if we should draw C-shapes for this strand
                    should_draw_c_shape = has_circle and not is_moving_control_point and not is_strand_locked
                    
                    # If strand is in truly_moving_strands, always draw C-shapes regardless of is_selected
                    if not should_draw_c_shape and has_circle:
                        truly_moving_strands = getattr(self, 'truly_moving_strands', [])
                        if strand in truly_moving_strands:
                            should_draw_c_shape = True
                            pass
                    
                    if should_draw_c_shape and not _skip_canvas_c_shapes:
                        # Debug logging for C-shape drawing
                        pass

                        # Save painter state
                        painter.save()
                        try:
                        
                            center = strand.start if i == 0 else strand.end
                        
                            # --- NEW: Check for hidden attached strands at this connection point --- 
                            skip_c_shape = False
                        
                            # First check if the selected strand itself is a hidden attached strand connecting here
                            if (self.selected_attached_strand and 
                                isinstance(self.selected_attached_strand, AttachedStrand) and 
                                hasattr(self.selected_attached_strand, 'is_hidden') and 
                                self.selected_attached_strand.is_hidden and
                                (not (hasattr(self, 'current_mode') and isinstance(self.current_mode, MoveMode) and 
                                      getattr(self.current_mode, 'draw_only_affected_strand', False)) and
                                 (self.points_are_close(self.selected_attached_strand.start, center) or 
                                  self.points_are_close(self.selected_attached_strand.end, center)))):
                                skip_c_shape = True
                                pass
                        
                            # Also check other hidden attached strands
                            if not skip_c_shape:
                                for other_strand in self.strands:
                                    if isinstance(other_strand, AttachedStrand) and other_strand.is_hidden:
                                        # Check if the hidden attached strand connects to the current center point AND is the selected strand
                                        if (not (hasattr(self, 'current_mode') and isinstance(self.current_mode, MoveMode) and 
                                                getattr(self.current_mode, 'draw_only_affected_strand', False)) and
                                            (self.points_are_close(other_strand.start, center) or self.points_are_close(other_strand.end, center)) and other_strand == self.selected_strand):
                                            skip_c_shape = True
                                            pass
                                            break # Found the selected hidden attached strand, no need to check further
                                    
                            if skip_c_shape:
                                continue # Skip drawing C-shape for this point
                            # --- END NEW CHECK ---
    
                            # If this end has an elliptical cap, stretch the (circular)
                            # highlight rings along the strand tangent so the selection
                            # highlight matches the body cap ellipse.
                            _ell_pt = strand._partner_cap_dims(i)[0] if hasattr(strand, '_partner_cap_dims') else None
                            if _ell_pt:
                                _ell_this = strand.width + strand.stroke_width * 2
                                if _ell_this > 0:
                                    _ell_k = _ell_pt / _ell_this
                                    _ell_t = strand.calculate_cubic_tangent(0.0001 if i == 0 else 0.9999)
                                    _ell_a = math.atan2(_ell_t.y(), _ell_t.x())
                                    painter.translate(center.x(), center.y())
                                    painter.rotate(math.degrees(_ell_a))
                                    painter.scale(_ell_k, 1.0)
                                    painter.rotate(-math.degrees(_ell_a))
                                    painter.translate(-center.x(), -center.y())

                            # Calculate the proper radius for the highlight
                            # The highlighted strand outline uses: QPen(QColor('red'), self.stroke_width + 8)
                            # This pen is drawn around the stroke path, so the outer edge is at:
                            highlight_pen_thickness = 10  # Fixed thickness instead of stroke_width + 8
                            stroke_path_radius = (strand.width + strand.stroke_width * 2) / 2
                            outer_radius = stroke_path_radius + highlight_pen_thickness / 2
                            inner_radius = strand.width / 2 + 6
                        
                            # Create a full circle path for the outer circle
                            outer_circle = QPainterPath()
                            outer_circle.addEllipse(center, outer_radius, outer_radius)
                        
                            # Create a path for the inner circle
                            inner_circle = QPainterPath()
                            inner_circle.addEllipse(center, inner_radius, inner_radius)
                        
                            # Create a ring path by subtracting the inner circle from the outer circle
                            ring_path = outer_circle.subtracted(inner_circle)
                        
                            # Calculate angle based on curve tangent
                            # For ending point, use t=0.99 to get the curve's actual direction near the end
                            angle = 0.0 # Default angle
                            tangent = strand.calculate_cubic_tangent(0.0 if i == 0 else 0.99)
                            if tangent.manhattanLength() > 1e-6:
                                angle = math.atan2(tangent.y(), tangent.x())
                            else:
                                # Fallback: use direction from start to end if tangent is zero
                                direction_vector = strand.end - strand.start
                                if direction_vector.manhattanLength() > 1e-6:
                                    angle = math.atan2(direction_vector.y(), direction_vector.x())
    
                            # Create a masking rectangle to create a C-shape
                            # Create a masking rectangle to create a C-shape
                            mask_rect = QPainterPath()
                            rect_width = (outer_radius) * 2  # Make it slightly larger to ensure clean cut
                            rect_height = (outer_radius) * 2
                            # Place the masking rectangle in local (0,0) space; it will be positioned via the
                            # transform.  This keeps the rectangle logic consistent with the working addRect(0 …)
                            # approach you provided.
                            mask_rect.addRect(0, -rect_height / 2, rect_width, rect_height)
                        
                            # Apply rotation transform to the masking rectangle
                            transform = QTransform()
                            transform.translate(center.x(), center.y())
                            # Adjust angle based on whether it's start or end point
                            if i == 0:
                                transform.rotate(math.degrees(angle))
                            else:
                                transform.rotate(math.degrees(angle - math.pi))
                        
                            mask_rect = transform.map(mask_rect)
                        
                            # Create the C-shaped highlight
                            c_shape_path = ring_path.subtracted(mask_rect)
                        
                            # Now create the stroke and color parts within the C-shape
                            # Outer part (stroke area) - from outer_radius to stroke boundary
                            stroke_outer_radius = outer_radius
                            stroke_inner_radius = strand.width / 2 + strand.stroke_width
                        
                            stroke_outer_circle = QPainterPath()
                            stroke_outer_circle.addEllipse(center, stroke_outer_radius, stroke_outer_radius)
                            stroke_inner_circle = QPainterPath()
                            stroke_inner_circle.addEllipse(center, stroke_inner_radius, stroke_inner_radius)
                            stroke_ring = stroke_outer_circle.subtracted(stroke_inner_circle)
                            stroke_c_shape = stroke_ring.subtracted(mask_rect)
                        
                            # Inner part (color area) - from stroke boundary to inner_radius
                            color_outer_radius = strand.width / 2 + strand.stroke_width
                            color_inner_radius = inner_radius
                        
                            color_outer_circle = QPainterPath()
                            color_outer_circle.addEllipse(center, color_outer_radius, color_outer_radius)
                            color_inner_circle = QPainterPath()
                            color_inner_circle.addEllipse(center, color_inner_radius, color_inner_radius)
                            color_ring = color_outer_circle.subtracted(color_inner_circle)
                            color_c_shape = color_ring.subtracted(mask_rect)
                        
                            # Draw the stroke part in red (or transparent red if circle stroke is transparent)
                            painter.setPen(Qt.NoPen)
                        
                            # Check if this circle has transparent stroke - skip drawing if transparent
                            if hasattr(strand, 'start_circle_stroke_color') and hasattr(strand, 'end_circle_stroke_color'):
                                circle_stroke_color = strand.start_circle_stroke_color if i == 0 else strand.end_circle_stroke_color
                                if circle_stroke_color and circle_stroke_color.alpha() == 0:
                                    # Skip drawing C-shape for transparent circles
                                    continue
                                else:
                                    # Use highlight color for normal circles
                                    painter.setBrush(self.highlight_color)
                            else:
                                # Default to highlight color if properties don't exist
                                painter.setBrush(self.highlight_color)
                            
                            painter.drawPath(stroke_c_shape)
                        
                            # Draw the color part in transparent 
                            painter.setBrush(QColor(0, 0, 0, 0))
                            painter.drawPath(color_c_shape)
                        
                            # Restore painter state
                        finally:
                            painter.restore()
                        
                        # Debug logging for C-shape completion
                        pass
                
                # This restore was likely misplaced inside the loop, moved outside
                # painter.restore()
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in draw_highlighted_strand: {e}")
            return

    def draw_moving_strand(self, painter, strand):
        try:
            """Draw a moving strand without temporary state changes to prevent flickering."""
            if isinstance(strand, MaskedStrand):
                # For masked strands, just draw normally
                masked_strand = strand
                painter.save()
                try:
                    painter.setRenderHint(QPainter.Antialiasing)

                    # Draw the regular masked strand
                    # Skip painter setup since it's already configured in the main painting loop
                    masked_strand.draw(painter, skip_painter_setup=True)
                finally:
                    painter.restore()
            else:
                # For regular strands, draw normally without modifying is_selected state
                painter.save()
                try:
                    # Draw the strand without changing its selection state to prevent flickering
                    # Skip painter setup since it's already configured in the main painting loop
                    strand.draw(painter, skip_painter_setup=True)
                finally:
                    painter.restore()
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in draw_moving_strand: {e}")
            return

    def draw_highlighted_masked_strand(self, painter, masked_strand):
        painter.save()
        try:
            painter.setRenderHint(QPainter.Antialiasing)

            # Check if component strands exist before accessing them
            if not masked_strand.first_selected_strand or not masked_strand.second_selected_strand:
                return

            # First check if there's an actual intersection between the strands
            path1 = masked_strand.get_stroked_path_for_strand(masked_strand.first_selected_strand)
            path2 = masked_strand.get_stroked_path_for_strand(masked_strand.second_selected_strand)
            intersection_path = path1.intersected(path2)
        
            # Initialize shadow path data to prevent 'all_shadow_paths' errors
            if hasattr(masked_strand, 'initialize_shadow_path'):
                masked_strand.initialize_shadow_path()
        
            # Log the selection state for debugging
            pass
        
            # Only proceed with drawing if there's an actual intersection
            if not intersection_path.isEmpty():
                # Always draw the masked strand normally first
                # Skip painter setup since it's already configured in the main drawing loop
                masked_strand.draw(painter, skip_painter_setup=True)
            
                # Determine if we should draw highlight
                should_draw_highlight = masked_strand.is_selected
            
                # Check if we're in active movement (any type)
                if hasattr(self, 'current_mode') and self.current_mode.__class__.__name__ == 'MoveMode':
                    move_mode = self.current_mode
                
                    # Only skip highlight during active movement, not after movement is complete
                    if move_mode.is_moving and move_mode.affected_strand == masked_strand:
                        pass
                        # Even during movement, highlight if this strand is selected
                        # This ensures proper visual feedback during movement
                        if masked_strand.is_selected:
                            pass
                            should_draw_highlight = True
                        else:
                            pass
                            should_draw_highlight = False
            
                # Draw highlight if appropriate
                if should_draw_highlight:
                    pass
                    masked_strand.draw_highlight(painter)
                else:
                    pass
            else:
                pass

        finally:
            painter.restore()

    def set_layer_panel(self, layer_panel):
        """Set the layer panel and connect signals."""
        self.layer_panel = layer_panel
        if hasattr(self.layer_panel, 'draw_names_requested'):
            self.layer_panel.draw_names_requested.connect(self.toggle_name_drawing)

    def toggle_name_drawing(self, should_draw):
        """Toggle the drawing of strand names."""
        self.should_draw_names = should_draw
        self.update()

    def enable_name_drawing(self):
        """Enable the drawing of strand names."""
        self.should_draw_names = True
        self.update()


    def update_color_for_set(self, set_number, color):
        pass
        self.strand_colors[set_number] = color
        
        # Convert set_number to string for comparison
        set_prefix = f"{set_number}_"
        
        for strand in self.strands:
            if not hasattr(strand, 'layer_name') or not strand.layer_name:
                pass
                continue

            pass

            # Check if the strand's layer_name starts with our set_prefix
            if strand.layer_name.startswith(set_prefix):
                strand.set_color(color)

                # NEW: Ensure the black stroke also respects the alpha
                if hasattr(strand, 'stroke_color') and isinstance(strand.stroke_color, QColor):
                    stroke_with_alpha = QColor(strand.stroke_color)
                    stroke_with_alpha.setAlpha(color.alpha())
                    strand.stroke_color = stroke_with_alpha
                    
                    # For AttachedStrand instances, also update circle_stroke_color if it's not transparent
                    if strand.__class__.__name__ == 'AttachedStrand':
                        self._update_visible_circle_strokes(strand, stroke_with_alpha)

                pass

            elif isinstance(strand, MaskedStrand):
                first_part = strand.layer_name.split('_')[0]  # Get the first number only
                if first_part == str(set_number):
                    strand.set_color(color)

                    # NEW: Ensure the black stroke also respects the alpha
                    if hasattr(strand, 'stroke_color') and isinstance(strand.stroke_color, QColor):
                        stroke_with_alpha = QColor(strand.stroke_color)
                        stroke_with_alpha.setAlpha(color.alpha())
                        strand.stroke_color = stroke_with_alpha
                        
                        # For AttachedStrand instances, also update circle_stroke_color if it's not transparent
                        if strand.__class__.__name__ == 'AttachedStrand':
                            if hasattr(strand, 'circle_stroke_color') and strand.circle_stroke_color.alpha() > 0:
                                strand.circle_stroke_color = QColor(stroke_with_alpha)
                                pass

                    pass

        self.update()
        pass

    def update_attached_strands_color(self, parent_strand, color):
        """Recursively update the color of attached strands."""
        for attached_strand in parent_strand.attached_strands:
            attached_strand.set_color(color)
            pass
            self.update_attached_strands_color(attached_strand, color)

    def on_strand_created(self, strand):
        """Handle the creation of a new strand."""
        pass

        # Set the canvas reference
        strand.canvas = self

        if hasattr(strand, 'is_being_deleted') and strand.is_being_deleted:
            pass
            return

        # Determine the set number for the new strand
        # Only set set_number if it hasn't been set already (e.g., by AttachMode)
        if not hasattr(strand, 'set_number') or strand.set_number is None:
            if isinstance(strand, AttachedStrand):
                set_number = strand.parent.set_number
            elif self.selected_strand and not isinstance(self.selected_strand, MaskedStrand):
                set_number = self.selected_strand.set_number
            else:
                # Use the current_set from LayerPanel
                if self.layer_panel:
                    set_number = self.layer_panel.current_set
                else:
                    # Fallback logic if layer_panel is not available
                    set_number = self.get_next_available_set_number()

            # Ensure set_number is an integer
            if not isinstance(set_number, int):
                try:
                    set_number = int(set_number)
                except ValueError:
                    pass
                    set_number = self.get_next_available_set_number()

            strand.set_number = set_number
        else:
            # Use the existing set_number
            set_number = strand.set_number
            pass

        # Assign color to the new strand
        if set_number not in self.strand_colors:
            if self.layer_panel and set_number in self.layer_panel.set_colors:
                self.strand_colors[set_number] = self.layer_panel.set_colors[set_number]
            else:
                self.strand_colors[set_number] = self.default_strand_color
        strand.set_color(self.strand_colors[set_number])

        # Add the new strand to the strands list
        self.strands.append(strand)

        # Set this as the newest strand to ensure it's drawn on top
        self.newest_strand = strand

        # Update layer panel
        if self.layer_panel:
            # Only set layer_name if it hasn't been set already (e.g., by AttachMode)
            if not hasattr(strand, 'layer_name') or not strand.layer_name:
                # Count the number of strands in this set (excluding MaskedStrands)
                count = len([
                    s for s in self.strands
                    if s.set_number == set_number and not isinstance(s, MaskedStrand)
                ])
                strand.layer_name = f"{set_number}_{count}"
                pass
            else:
                pass

            if not hasattr(strand, 'is_being_deleted'):
                pass
                self.layer_panel.on_strand_created(strand)
            else:
                pass
                self.layer_panel.update_layer_names(set_number)

            # Suppress intermediate saves during strand creation to prevent duplicate states
            if hasattr(self, 'undo_redo_manager') and self.undo_redo_manager:
                self.undo_redo_manager._suppress_intermediate_saves = True
            
            # Register the canonical set color without invoking the set-wide
            # recolor action. Existing layers may intentionally have
            # layer-only fill overrides that must survive new attachments.
            self.layer_panel.set_colors[set_number] = QColor(
                self.strand_colors[set_number]
            )
            
            # Clear suppression flag after color update
            if hasattr(self, 'undo_redo_manager') and self.undo_redo_manager:
                self.undo_redo_manager._suppress_intermediate_saves = False

        # Select the new strand if it's not an attached strand
        if not isinstance(strand, AttachedStrand) and strand in self.strands:
            # By identity: the layer panel keeps masks above every strand,
            # so a new strand is not necessarily the last one any more
            self.select_strand(self.strands.index(strand))

        # Update the canvas
        self.update()

        # Notify LayerPanel that a new strand was added
        if self.layer_panel:
            self.layer_panel.update_attachable_states()

        # Groups only store root strands and resolve dynamically — no update needed here

        pass

        # Add this line to emit the signal
        self.strand_created.emit(strand)
        
        # Force update of attachment statuses after strand is fully created
        if isinstance(strand, AttachedStrand):
            self.update_attachment_statuses()
    def get_next_available_set_number(self):
        try:
            existing_set_numbers = set(
                strand.set_number
                for strand in self.strands
                if hasattr(strand, 'set_number') and not isinstance(strand, MaskedStrand)
            )
            return max(existing_set_numbers, default=0) + 1
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in get_next_available_set_number: {e}")
            return 1

    def get_next_strand_number(self, set_number):
        try:
            """Get the next available strand number for a set."""
            # Get all existing numbers for this set
            existing_numbers = []
            for strand in self.strands:
                if strand.set_number == set_number:
                    try:
                        # Extract the number after the underscore (e.g., '1_3' -> 3)
                        number = int(strand.layer_name.split('_')[1])
                        existing_numbers.append(number)
                    except (IndexError, ValueError):
                        continue

            # If no existing numbers, start with 1
            if not existing_numbers:
                return 1

            # Get the next sequential number
            return max(existing_numbers) + 1
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in get_next_strand_number: {e}")
            return 1

    def attach_strand(self, parent_strand, new_strand):
        """Handle group cleanup when a new strand is attached.

        No-op: groups now resolve their strands dynamically from main_strands,
        so attaching a new strand doesn't require group deletion/recreation.
        """
        return True





    def _is_layer_locked(self, strand):
        """Whether the strand's layer is locked in the layer panel's lock mode."""
        layer_panel = getattr(self, 'layer_panel', None)
        if not layer_panel or not getattr(layer_panel, 'lock_mode', False):
            return False
        try:
            return self.strands.index(strand) in layer_panel.locked_layers
        except (ValueError, RuntimeError):
            return False

    def select_strand(self, index, update_layer_panel=True):
        """Select a strand by index."""
        pass
        
        # Don't clear is_selected if we're in the middle of a movement operation
        should_clear_selection = True
        if (hasattr(self, 'current_mode') and isinstance(self.current_mode, MoveMode) and 
            (self.current_mode.is_moving or self.current_mode.in_move_mode) and hasattr(self, 'truly_moving_strands')):
            should_clear_selection = False
            pass
        elif (hasattr(self, 'truly_moving_strands') and self.truly_moving_strands):
            # ADDITIONAL CHECK: If truly_moving_strands exists and is not empty, we're in movement setup
            should_clear_selection = False
            pass
        else:
            pass
        
        # Deselect all strands first (unless we're moving)
        if should_clear_selection:
            for strand in self.strands:
                # CRITICAL FIX: Never clear is_selected for strands that are in truly_moving_strands
                if hasattr(self, 'truly_moving_strands') and strand in self.truly_moving_strands:
                    pass
                    continue
                
                if hasattr(strand, 'layer_name') and strand.layer_name == '1_2':
                    pass
                strand.is_selected = False
                if hasattr(strand, 'attached_strands'):
                    for attached_strand in strand.attached_strands:
                        # CRITICAL FIX: Never clear is_selected for attached strands that are in truly_moving_strands
                        if hasattr(self, 'truly_moving_strands') and attached_strand in self.truly_moving_strands:
                            pass
                            continue
                        
                        if hasattr(attached_strand, 'layer_name') and attached_strand.layer_name == '1_2':
                            pass
                        attached_strand.is_selected = False

        # When explicitly selecting a strand, reset the user_deselected_all flag in MoveMode
        if index is not None and 0 <= index < len(self.strands):
            # If we are in move mode, ensure all truly_moving_strands are selected
            if hasattr(self, 'current_mode') and isinstance(self.current_mode, MoveMode) and self.current_mode.is_moving:
                if hasattr(self.current_mode, 'truly_moving_strands'):
                    for s in self.current_mode.truly_moving_strands:
                        s.is_selected = True
            else:
                # Default behavior: select only the clicked strand
                self.selected_strand = self.strands[index]
                self.selected_strand.is_selected = True

            self.selected_strand_index = index
            self.last_selected_strand_index = index

            if isinstance(self.selected_strand, AttachedStrand):
                self.selected_attached_strand = self.selected_strand
                self.selected_attached_strand.is_selected = True
            else:
                self.selected_attached_strand = None

            if update_layer_panel and self.layer_panel and self.layer_panel.get_selected_layer() != index:
                self.layer_panel.select_layer(index, emit_signal=False)

            # Preserve the active mode while the layer panel is in lock mode:
            # selecting a layer there must not silently switch the canvas to
            # attach mode (locked strands would become attachable/movable).
            if not (self.layer_panel and getattr(self.layer_panel, 'lock_mode', False)):
                self.current_mode = self.attach_mode
                self.current_mode.is_attaching = False
                self.current_strand = None

            # Update delete button state based on strand type and deletability
            if self.layer_panel:
                if isinstance(self.selected_strand, MaskedStrand):
                    self.layer_panel.delete_strand_button.setEnabled(True)
                else:
                    # For regular strands, check if they can be deleted
                    self.layer_panel.update_delete_button_state()

            self.strand_selected.emit(index)
        else:
            # If no valid index is provided, ensure the strand is deselected
            pass
            self.selected_strand = None
            if update_layer_panel and self.layer_panel:
                self.layer_panel.deselect_all()
                self.layer_panel.delete_strand_button.setEnabled(False)
            self.strand_selected.emit(-1)  # Emit -1 for deselection

        self.update()  # Force a redraw
        pass
        pass
    def delete_strand(self, index):
        if 0 <= index < len(self.strands):
            # Capture the deleted strand before removing it
            deleted_strand = self.strands[index]
            
            # Check if this is a closing strand (strand that closed a knot)
            if hasattr(deleted_strand, 'knot_connections') and deleted_strand.knot_connections:
                # Look for connections where this strand was the closing strand
                for end_type, connection_info in deleted_strand.knot_connections.items():
                    if connection_info.get('is_closing_strand', False):
                        # This deleted strand was the closing strand
                        target_strand = connection_info['connected_strand']
                        target_end = connection_info['connected_end']
                        
                        pass
                        pass
                        
                        # Free the target strand's end that was connected to this closing strand
                        if target_end == 'start':
                            target_strand.has_circles[0] = False
                            target_strand.start_attached = False
                            if hasattr(target_strand, 'closed_connections'):
                                target_strand.closed_connections[0] = False
                        else:
                            target_strand.has_circles[1] = False
                            target_strand.end_attached = False
                            if hasattr(target_strand, 'closed_connections'):
                                target_strand.closed_connections[1] = False
                        
                        # Remove the knot connection from the target strand
                        if hasattr(target_strand, 'knot_connections') and target_end in target_strand.knot_connections:
                            del target_strand.knot_connections[target_end]
                        
                        # Mark this end as permanently freed from this knot
                        if not hasattr(target_strand, 'knot_freed_ends'):
                            target_strand.knot_freed_ends = set()
                        target_strand.knot_freed_ends.add(target_end)
                        
                        pass
                        pass
                        pass
                        pass
                    else:
                        # This deleted strand was the target of a knot closing, also clean up
                        connected_strand = connection_info['connected_strand']
                        connected_end = connection_info['connected_end']
                        
                        pass
                        pass
                        
                        # Free the connected strand's end
                        if connected_end == 'start':
                            connected_strand.has_circles[0] = False
                            connected_strand.start_attached = False
                            if hasattr(connected_strand, 'closed_connections'):
                                connected_strand.closed_connections[0] = False
                        else:
                            connected_strand.has_circles[1] = False
                            connected_strand.end_attached = False
                            if hasattr(connected_strand, 'closed_connections'):
                                connected_strand.closed_connections[1] = False
                        
                        # Remove the knot connection from the connected strand
                        if hasattr(connected_strand, 'knot_connections') and connected_end in connected_strand.knot_connections:
                            del connected_strand.knot_connections[connected_end]
                        
                        # Mark this end as permanently freed from this knot
                        if not hasattr(connected_strand, 'knot_freed_ends'):
                            connected_strand.knot_freed_ends = set()
                        connected_strand.knot_freed_ends.add(connected_end)
                        
                        pass
                        pass
                        pass
                        pass
            
            # Remove the strand from the list
            self.strands.pop(index)
            self.strand_deleted.emit(index)  # Emit the signal when a strand is deleted
            self.update()

            # Log the deletion
            pass
    def deselect_all_strands(self):
        """Deselect all strands and update the canvas."""
        try:
            def deselect_strand_recursively(strand):
                # CRITICAL FIX: Never clear is_selected for strands that are in truly_moving_strands
                if hasattr(self, 'truly_moving_strands') and strand in self.truly_moving_strands:
                    pass
                    return  # Skip this strand

                strand.is_selected = False
                strand.start_selected = False
                strand.end_selected = False
                if hasattr(strand, 'attached_strands'):
                    for attached_strand in strand.attached_strands:
                        # CRITICAL FIX: Never clear is_selected for attached strands that are in truly_moving_strands
                        if hasattr(self, 'truly_moving_strands') and attached_strand in self.truly_moving_strands:
                            pass
                            continue
                        deselect_strand_recursively(attached_strand)

            for strand in self.strands:
                deselect_strand_recursively(strand)

            # Clear selected strand references
            self.selected_strand = None
            self.selected_strand_index = None
            self.selected_attached_strand = None

            # Emit the deselect_all signal for connected objects
            self.deselect_all_signal.emit()

            self.update()  # Redraw the canvas to reflect changes
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in deselect_all_strands: {e}")
            return

    def mousePressEvent(self, event):
        # Convert screen coordinates to canvas coordinates for zoom
        canvas_pos = self.screen_to_canvas(event.pos())
        
        # Handle direct panning with middle mouse button (like zoom)
        if event.button() == Qt.MiddleButton:
            self.pan_start_pos = event.pos()
            self.pan_start_offset = QPointF(self.pan_offset_x, self.pan_offset_y)
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return

        # Edit Mask owns the left button in every mode: View mode and the
        # Pan hand would otherwise take the press and pan instead of erase.
        if self.mask_edit_mode and event.button() == Qt.LeftButton:
            self.erase_start_pos = canvas_pos
            self.current_erase_rect = None
            self.update()
            event.accept()
            return
        
        # Handle pan mode
        if self.pan_mode and event.button() == Qt.LeftButton:
            # Allow panning at any zoom level
            self.pan_start_pos = event.pos()
            self.pan_start_offset = QPointF(self.pan_offset_x, self.pan_offset_y)
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        
        # Exit pan mode on right-click when pan mode is active
        if self.pan_mode and event.button() == Qt.RightButton:
            self.exit_pan_mode()
            if self.mask_edit_mode:
                self.setCursor(Qt.CrossCursor)
            event.accept()
            return

        # In View mode, the primary mouse button pans just like right-click.
        if self.current_mode == self.view_mode and event.button() == Qt.LeftButton:
            self.view_mode_panning = True
            self.pan_start_pos = event.pos()
            self.pan_start_offset = QPointF(self.pan_offset_x, self.pan_offset_y)
            self.setCursor(Qt.ClosedHandCursor)
            self._update_pan_button_icon(True)
            event.accept()
            return

        # Handle right-click drag panning (works in any mode)
        if event.button() == Qt.RightButton:
            self.right_button_panning = True
            self.pan_start_pos = event.pos()
            self.pan_start_offset = QPointF(self.pan_offset_x, self.pan_offset_y)
            self._pre_right_pan_cursor = self.cursor()
            self.setCursor(Qt.ClosedHandCursor)
            # Update the pan button in layer panel
            self._update_pan_button_icon(True)
            event.accept()
            return

        # New Strand owns the left button until the strand is released: no
        # mode or leftover group-move state may take the press instead.
        if self.is_drawing_new_strand and event.button() == Qt.LeftButton:
            self.new_strand_start_point = self.snap_to_grid_for_attach(canvas_pos)
            self.new_strand_end_point = None
            self.update()
            event.accept()
            return

        if self.current_mode == "rotate":
            # Create a new event with converted coordinates
            new_event = type(event)(event.type(), canvas_pos, event.button(), event.buttons(), event.modifiers())
            self.rotate_mode.mousePressEvent(new_event)
        elif self.moving_group:
            self.move_start_pos = canvas_pos
            self.setCursor(Qt.ClosedHandCursor)
        elif self.is_drawing_new_strand:
            self.new_strand_start_point = self.snap_to_grid_for_attach(canvas_pos)

        if self.current_mode == self.mask_mode:
            # Create a new event with converted coordinates
            new_event = type(event)(event.type(), canvas_pos, event.button(), event.buttons(), event.modifiers())
            self.mask_mode.handle_mouse_press(new_event)
        elif self.current_mode and not isinstance(self.current_mode, str):
            # Create a new event with converted coordinates
            new_event = type(event)(event.type(), canvas_pos, event.button(), event.buttons(), event.modifiers())
            self.current_mode.mousePressEvent(new_event)
        elif self.current_mode == self.attach_mode:
            # Create new strand
            if event.button() == Qt.LeftButton:
                snapped_pos = self.snap_to_grid_for_attach(canvas_pos)
                self.current_strand = Strand(snapped_pos, snapped_pos, self.strand_width,
                                           self.default_strand_color, self.default_stroke_color, self.stroke_width)
                self.current_strand.canvas = self  # Set canvas reference immediately
                # Apply curve parameters from canvas settings
                self.current_strand.curve_response_exponent = self.curve_response_exponent
                self.current_strand.control_point_base_fraction = self.control_point_base_fraction
                self.current_strand.distance_multiplier = self.distance_multiplier
                self.current_strand.highlight_color = QColor(self.highlight_color)
                self.is_drawing_new_strand = True
                pass
                self.update()
        else:
            super().mousePressEvent(event)

        if self.moving_group:
            self.move_group_name = self.get_group_name_at_position(canvas_pos)
            self.group_move_start_pos = canvas_pos
            self.original_positions_initialized = False  # Will trigger re-initialization

        self.update()


    def mouseMoveEvent(self, event):
        # Convert screen coordinates to canvas coordinates for zoom
        canvas_pos = self.screen_to_canvas(event.pos())
        
        # Handle direct panning with middle mouse button (like zoom)
        if event.buttons() & Qt.MiddleButton and self.pan_start_pos:
            # Allow unlimited panning at any zoom level (like when zoomed in)
            # Calculate the drag distance
            delta = event.pos() - self.pan_start_pos
            
            # Update pan offset
            new_offset_x = self.pan_start_offset.x() + delta.x()
            new_offset_y = self.pan_start_offset.y() + delta.y()
            
            # Apply pan limits based on content bounding box
            content_rect = self.get_bounding_rect()

            # Always allow unlimited panning within an 8000x8000 area (like when zoomed in)
            view_center_in_canvas = self.screen_to_canvas(QPointF(self.width() / 2, self.height() / 2))
            fixed_size = 8000
            fixed_rect = QRectF(
                view_center_in_canvas.x() - fixed_size / 2,
                view_center_in_canvas.y() - fixed_size / 2,
                fixed_size,
                fixed_size
            )
            if content_rect.isEmpty():
                content_rect = fixed_rect
            else:
                content_rect = content_rect.united(fixed_rect)

            if not content_rect.isEmpty():
                canvas_center = QPointF(self.width() / 2, self.height() / 2)

                # Calculate screen coordinates of the content box without panning
                unpanned_screen_left = (content_rect.left() - canvas_center.x()) * self.zoom_factor + canvas_center.x()
                unpanned_screen_right = (content_rect.right() - canvas_center.x()) * self.zoom_factor + canvas_center.x()
                unpanned_screen_top = (content_rect.top() - canvas_center.y()) * self.zoom_factor + canvas_center.y()
                unpanned_screen_bottom = (content_rect.bottom() - canvas_center.y()) * self.zoom_factor + canvas_center.y()

                content_screen_width = unpanned_screen_right - unpanned_screen_left
                content_screen_height = unpanned_screen_bottom - unpanned_screen_top

                # Horizontal panning limits
                if content_screen_width > self.width():
                    # Content is wider than view, so we pan to see the overflowing parts
                    min_pan_x = self.width() - unpanned_screen_right
                    max_pan_x = -unpanned_screen_left
                else:
                    # Content is narrower than view, we can pan it from edge to edge
                    min_pan_x = -unpanned_screen_left
                    max_pan_x = self.width() - unpanned_screen_right
                    
                # Vertical panning limits
                if content_screen_height > self.height():
                    # Content is taller than view
                    min_pan_y = self.height() - unpanned_screen_bottom
                    max_pan_y = -unpanned_screen_top
                else:
                    # Content is shorter than view
                    min_pan_y = -unpanned_screen_top
                    max_pan_y = self.height() - unpanned_screen_bottom

                # Clamp the new pan offset
                new_offset_x = max(min_pan_x, min(max_pan_x, new_offset_x))
                new_offset_y = max(min_pan_y, min(max_pan_y, new_offset_y))

            self.pan_offset_x = new_offset_x
            self.pan_offset_y = new_offset_y
            self._pan_moved()
            event.accept()
            return
        
        # Edit Mask's erase box, before any mode's left-button panning
        if self.mask_edit_mode and event.buttons() & Qt.LeftButton and self.erase_start_pos:
            # Update the current erase rectangle
            self.current_erase_rect = QRectF(
                min(self.erase_start_pos.x(), canvas_pos.x()),
                min(self.erase_start_pos.y(), canvas_pos.y()),
                abs(canvas_pos.x() - self.erase_start_pos.x()),
                abs(canvas_pos.y() - self.erase_start_pos.y())
            )
            self.update()  # Force a redraw to show the rectangle
            event.accept()
            return

        # Handle pan mode dragging
        if self.pan_mode and event.buttons() & Qt.LeftButton and self.pan_start_pos:
            # Allow panning at any zoom level
            # Calculate the drag distance
            delta = event.pos() - self.pan_start_pos
            
            # Update pan offset
            new_offset_x = self.pan_start_offset.x() + delta.x()
            new_offset_y = self.pan_start_offset.y() + delta.y()
            
            # Apply pan limits based on content bounding box
            content_rect = self.get_bounding_rect()

            # Always allow unlimited panning within an 8000x8000 area (like when zoomed in)
            view_center_in_canvas = self.screen_to_canvas(QPointF(self.width() / 2, self.height() / 2))
            fixed_size = 8000
            fixed_rect = QRectF(
                view_center_in_canvas.x() - fixed_size / 2,
                view_center_in_canvas.y() - fixed_size / 2,
                fixed_size,
                fixed_size
            )
            if content_rect.isEmpty():
                content_rect = fixed_rect
            else:
                content_rect = content_rect.united(fixed_rect)

            if not content_rect.isEmpty():
                canvas_center = QPointF(self.width() / 2, self.height() / 2)

                # Calculate screen coordinates of the content box without panning
                unpanned_screen_left = (content_rect.left() - canvas_center.x()) * self.zoom_factor + canvas_center.x()
                unpanned_screen_right = (content_rect.right() - canvas_center.x()) * self.zoom_factor + canvas_center.x()
                unpanned_screen_top = (content_rect.top() - canvas_center.y()) * self.zoom_factor + canvas_center.y()
                unpanned_screen_bottom = (content_rect.bottom() - canvas_center.y()) * self.zoom_factor + canvas_center.y()

                content_screen_width = unpanned_screen_right - unpanned_screen_left
                content_screen_height = unpanned_screen_bottom - unpanned_screen_top

                # Horizontal panning limits
                if content_screen_width > self.width():
                    # Content is wider than view, so we pan to see the overflowing parts
                    min_pan_x = self.width() - unpanned_screen_right
                    max_pan_x = -unpanned_screen_left
                else:
                    # Content is narrower than view, we can pan it from edge to edge
                    min_pan_x = -unpanned_screen_left
                    max_pan_x = self.width() - unpanned_screen_right
                    
                # Vertical panning limits
                if content_screen_height > self.height():
                    # Content is taller than view
                    min_pan_y = self.height() - unpanned_screen_bottom
                    max_pan_y = -unpanned_screen_top
                else:
                    # Content is shorter than view
                    min_pan_y = -unpanned_screen_top
                    max_pan_y = self.height() - unpanned_screen_bottom

                # Clamp the new pan offset
                new_offset_x = max(min_pan_x, min(max_pan_x, new_offset_x))
                new_offset_y = max(min_pan_y, min(max_pan_y, new_offset_y))

            self.pan_offset_x = new_offset_x
            self.pan_offset_y = new_offset_y
            self._pan_moved()
            event.accept()
            return

        # Handle primary-button panning in View mode.
        if self.view_mode_panning and event.buttons() & Qt.LeftButton and self.pan_start_pos:
            delta = event.pos() - self.pan_start_pos
            self.pan_offset_x = self.pan_start_offset.x() + delta.x()
            self.pan_offset_y = self.pan_start_offset.y() + delta.y()
            self._pan_moved()
            event.accept()
            return

        # Handle right-click drag panning (any mode)
        if self.right_button_panning and event.buttons() & Qt.RightButton and self.pan_start_pos:
            delta = event.pos() - self.pan_start_pos
            self.pan_offset_x = self.pan_start_offset.x() + delta.x()
            self.pan_offset_y = self.pan_start_offset.y() + delta.y()
            self._pan_moved()
            event.accept()
            return

        if self.is_drawing_new_strand and self.new_strand_start_point is not None:
            self.new_strand_end_point = self.snap_to_grid_for_attach(canvas_pos)
            self.update()
            return

        if self.moving_group and self.group_move_start_pos:
            # Calculate total dx and dy from the initial movement start position
            total_dx = canvas_pos.x() - self.group_move_start_pos.x()
            total_dy = canvas_pos.y() - self.group_move_start_pos.y()
            self.move_group(self.move_group_name, total_dx, total_dy)
        elif self.is_drawing_new_strand and self.new_strand_start_point:
            self.new_strand_end_point = self.snap_to_grid_for_attach(canvas_pos)
            self.update()
        elif self.current_mode == "rotate":
            # Create a new event with converted coordinates
            new_event = type(event)(event.type(), canvas_pos, event.button(), event.buttons(), event.modifiers())
            self.rotate_mode.mouseMoveEvent(new_event)
        elif self.current_mode and not isinstance(self.current_mode, str):
            # Create a new event with converted coordinates
            new_event = type(event)(event.type(), canvas_pos, event.button(), event.buttons(), event.modifiers())
            self.current_mode.mouseMoveEvent(new_event)
        
        # Store last position for mask edit mode eraser cursor
        if self.mask_edit_mode:
            self.last_pos = canvas_pos
            
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        # Convert screen coordinates to canvas coordinates for zoom
        canvas_pos = self.screen_to_canvas(event.pos())
        
        # Handle direct panning with middle mouse button release
        if event.button() == Qt.MiddleButton:
            self.pan_start_pos = None
            self.pan_start_offset = None
            self._pan_released()
            self.setCursor(Qt.CrossCursor if self.mask_edit_mode else Qt.ArrowCursor)
            event.accept()
            return
        
        # Edit Mask's release, before any mode's left-button handling: the
        # erase box is applied, and a plain click is never passed on.
        if self.mask_edit_mode and event.button() == Qt.LeftButton:
            if self.current_erase_rect and self.editing_masked_strand:
                # Save the deletion rectangle information
                if not hasattr(self.editing_masked_strand, 'deletion_rectangles'):
                    self.editing_masked_strand.deletion_rectangles = []
                
                # Store the rectangle coordinates by corners instead of x/y/width/height
                rect_data = {
                    'top_left': (
                        self.current_erase_rect.topLeft().x(),
                        self.current_erase_rect.topLeft().y()
                    ),
                    'top_right': (
                        self.current_erase_rect.topRight().x(),
                        self.current_erase_rect.topRight().y()
                    ),
                    'bottom_left': (
                        self.current_erase_rect.bottomLeft().x(),
                        self.current_erase_rect.bottomLeft().y()
                    ),
                    'bottom_right': (
                        self.current_erase_rect.bottomRight().x(),
                        self.current_erase_rect.bottomRight().y()
                    )
                }
                self.editing_masked_strand.deletion_rectangles.append(rect_data)
            
                # Create and apply the erase path
                erase_path = QPainterPath()
                erase_path.addRect(self.current_erase_rect)
            
                if self.mask_edit_path and self.editing_masked_strand:
                    self.mask_edit_path = self.mask_edit_path.subtracted(erase_path)
                    self.editing_masked_strand.set_custom_mask(self.mask_edit_path)
                
            # Clear the current rectangle
            self.current_erase_rect = None
            self.erase_start_pos = None
            self.update()
            event.accept()
            return

        # Handle pan mode release
        if self.pan_mode and event.button() == Qt.LeftButton:
            self.pan_start_pos = None
            self.pan_start_offset = None
            self._pan_released()
            self.setCursor(Qt.OpenHandCursor)
            event.accept()
            return
        
        # Exit pan mode on right-click release when pan mode is active
        if self.pan_mode and event.button() == Qt.RightButton:
            self.exit_pan_mode()
            event.accept()
            return

        # Handle primary-button View-mode panning release.
        if self.view_mode_panning and event.button() == Qt.LeftButton:
            self.view_mode_panning = False
            self.pan_start_pos = None
            self.pan_start_offset = None
            self._pan_released()
            self.setCursor(Qt.OpenHandCursor)
            self._update_pan_button_icon(False)
            event.accept()
            return

        # Handle right-click drag panning release (any mode)
        if self.right_button_panning and event.button() == Qt.RightButton:
            self.right_button_panning = False
            self.pan_start_pos = None
            self.pan_start_offset = None
            self._pan_released()
            if self._pre_right_pan_cursor is not None:
                self.setCursor(self._pre_right_pan_cursor)
                self._pre_right_pan_cursor = None
            else:
                self.unsetCursor()
            self._update_pan_button_icon(False)
            event.accept()
            return

        # Releasing a new strand always finishes it (then attach mode, see
        # finalize_new_strand), before any mode gets to see the release.
        if (self.is_drawing_new_strand and self.new_strand_start_point is not None
                and event.button() == Qt.LeftButton):
            self.new_strand_end_point = self.snap_to_grid_for_attach(canvas_pos)
            self.finalize_new_strand()
            self.update()
            event.accept()
            return

        if self.current_mode == "rotate":
            # Create a new event with converted coordinates
            new_event = type(event)(event.type(), canvas_pos, event.button(), event.buttons(), event.modifiers())
            self.rotate_mode.mouseReleaseEvent(new_event)
        elif self.moving_group:
            self.moving_group = False
            self.move_group_name = None
            self.move_group_layers = None
            self.move_start_pos = None
            self.group_move_start_pos = None
            self.original_positions_initialized = False  # Reset for next movement
            self.setCursor(Qt.ArrowCursor)
        elif self.is_drawing_new_strand and self.new_strand_start_point:
            self.new_strand_end_point = self.snap_to_grid_for_attach(canvas_pos)
            self.finalize_new_strand()
        elif self.current_mode and not isinstance(self.current_mode, str):
            # Create a new event with converted coordinates
            new_event = type(event)(event.type(), canvas_pos, event.button(), event.buttons(), event.modifiers())
            self.current_mode.mouseReleaseEvent(new_event)
        self.update()


    
    def trigger_selective_update(self):
        """
        Trigger a selective update when draw_only_affected_strand is enabled.
        This method should be called by modes instead of update() when the toggle is on.
        """
        # Force a repaint that will use the optimized drawing path
        self.update()
    
    def clear_suppression_flags(self):
        """
        Clear all suppression flags to ensure the canvas can be properly repainted.
        This is a safety method to prevent canvas from getting stuck in a suppressed state.
        """
        self._suppress_layer_panel_refresh = False
        self._suppress_repaint = False
        self._suppress_attachment_updates = False
        self._suppress_group_updates = False
        pass
    
    def _reset_all_modes_for_new_strand(self):
        """
        Comprehensive reset of all modes and states to ensure consistent behavior
        when creating new strands regardless of zoom level.
        SAVES current state to restore it later.
        """
        # Save current state before resetting
        self._save_pre_creation_state()
        
        # Keep control points visibility as-is (don't turn them off during creation)
        # Control points help with positioning during strand creation
        control_points_were_on = self.show_control_points
        
        # Don't change control points state - keep them as they were
        # self.show_control_points remains unchanged
        
        # Don't sync the control points button state during creation
        # The button should reflect the actual state (which we're preserving)
        
        pass
        
        # Deactivate all modes
        if hasattr(self.current_mode, 'deactivate'):
            self.current_mode.deactivate()
        
        # Reset mode-specific flags
        self.is_angle_adjusting = False
        self.mask_mode_active = False
        
        # Reset move mode state
        if hasattr(self, 'move_mode') and self.move_mode:
            self.move_mode.reset_selection()
            self.move_mode.is_moving = False
            if hasattr(self.move_mode, 'is_moving_control_point'):
                self.move_mode.is_moving_control_point = False
            if hasattr(self.move_mode, 'is_moving_strand_point'):
                self.move_mode.is_moving_strand_point = False
        
        # Reset attach mode state
        if hasattr(self, 'attach_mode') and self.attach_mode:
            if hasattr(self.attach_mode, 'deactivate'):
                self.attach_mode.deactivate()
            if hasattr(self.attach_mode, 'reset'):
                self.attach_mode.reset()
        
        # Reset angle adjust mode state
        if hasattr(self, 'angle_adjust_mode') and self.angle_adjust_mode:
            if hasattr(self.angle_adjust_mode, 'deactivate'):
                self.angle_adjust_mode.deactivate()
            if hasattr(self.angle_adjust_mode, 'confirm_adjustment'):
                # Only confirm if there's an active adjustment
                if hasattr(self.angle_adjust_mode, 'active_strand') and self.angle_adjust_mode.active_strand:
                    self.angle_adjust_mode.confirm_adjustment()
        
        # Reset rotate mode state  
        if hasattr(self, 'rotate_mode') and self.rotate_mode:
            if hasattr(self.rotate_mode, 'deactivate'):
                self.rotate_mode.deactivate()
            if hasattr(self.rotate_mode, 'is_rotating'):
                self.rotate_mode.is_rotating = False
        
        # Don't clear selected attached strands during strand creation start
        # They should remain highlighted during creation and only be cleared when creation completes
        
        # Set current mode to None to ensure clean state
        self.current_mode = None
        
        # Force update to reflect the changes
        self.update()
        
        pass
    
    def _save_pre_creation_state(self):
        """
        Save the current state before strand creation so it can be restored afterward.
        """
        if not hasattr(self, '_pre_creation_state'):
            self._pre_creation_state = {}
        
        # Save control points state (though we keep them visible during creation)
        self._pre_creation_state['show_control_points'] = self.show_control_points
        
        # Save current mode and its state
        self._pre_creation_state['current_mode'] = self.current_mode
        self._pre_creation_state['is_angle_adjusting'] = self.is_angle_adjusting
        self._pre_creation_state['mask_mode_active'] = self.mask_mode_active
        
        # Save move mode state
        if hasattr(self, 'move_mode') and self.move_mode:
            self._pre_creation_state['move_mode_is_moving'] = getattr(self.move_mode, 'is_moving', False)
            self._pre_creation_state['move_mode_is_moving_control_point'] = getattr(self.move_mode, 'is_moving_control_point', False)
            self._pre_creation_state['move_mode_is_moving_strand_point'] = getattr(self.move_mode, 'is_moving_strand_point', False)
        
        # Save attach mode state
        if hasattr(self, 'attach_mode') and self.attach_mode:
            self._pre_creation_state['attach_mode_current_strand'] = getattr(self.attach_mode, 'current_strand', None)
        
        # Save rotate mode state
        if hasattr(self, 'rotate_mode') and self.rotate_mode:
            self._pre_creation_state['rotate_mode_is_rotating'] = getattr(self.rotate_mode, 'is_rotating', False)
        
        # Save selected attached strand
        self._pre_creation_state['selected_attached_strand'] = self.selected_attached_strand
        
        pass
        pass
    
    def _ensure_consistent_post_creation_state(self):
        """
        Restore the previous state after strand creation to maintain user's workflow.
        This restores control points, modes, etc. that were active before creation.
        """
        self._restore_pre_creation_state()
        
        pass
    
    def _restore_pre_creation_state(self):
        """
        Restore the state that was saved before strand creation.
        """
        if not hasattr(self, '_pre_creation_state') or not self._pre_creation_state:
            pass
            self.current_mode = self.attach_mode  # a new strand ends in attach mode
            self.show_control_points = False
            return
        
        state = self._pre_creation_state
        
        # Restore control points state (should be same as during creation since we didn't change it)
        self.show_control_points = state.get('show_control_points', False)
        
        # Restore mode button states in the main window
        main_window = self._get_main_window_reference()
        if main_window and hasattr(main_window, '_restore_button_states'):
            main_window._restore_button_states()
            # Control points button was never changed during creation, so it should already be correct
        
        # The mode is not restored: a new strand always ends in attach mode
        # (_finish_new_strand_in_attach_mode), so no other mode's flags
        self.is_angle_adjusting = False
        self.mask_mode_active = False
        
        # Restore move mode state
        if hasattr(self, 'move_mode') and self.move_mode:
            if 'move_mode_is_moving' in state:
                self.move_mode.is_moving = state['move_mode_is_moving']
            if 'move_mode_is_moving_control_point' in state:
                self.move_mode.is_moving_control_point = state['move_mode_is_moving_control_point']
            if 'move_mode_is_moving_strand_point' in state:
                self.move_mode.is_moving_strand_point = state['move_mode_is_moving_strand_point']
        
        # Restore attach mode state
        if hasattr(self, 'attach_mode') and self.attach_mode:
            if 'attach_mode_current_strand' in state:
                self.attach_mode.current_strand = state['attach_mode_current_strand']
        
        # Restore rotate mode state
        if hasattr(self, 'rotate_mode') and self.rotate_mode:
            if 'rotate_mode_is_rotating' in state:
                self.rotate_mode.is_rotating = state['rotate_mode_is_rotating']
        
        # Restore selected attached strand
        if 'selected_attached_strand' in state:
            self.selected_attached_strand = state['selected_attached_strand']
        
        # Attach mode, not the mode from before New Strand
        self.current_mode = self.attach_mode
        
        # Clear the saved state
        self._pre_creation_state = {}
        
        pass
        pass
    
    def _get_main_window_reference(self):
        """Get a reference to the main window for button synchronization."""
        # Try direct reference first
        if hasattr(self, 'main_window') and self.main_window:
            return self.main_window
        
        # Try through parent
        if hasattr(self, 'parent') and self.parent() and hasattr(self.parent(), 'main_window'):
            return self.parent().main_window
        
        # Try through layer panel
        if hasattr(self, 'layer_panel') and self.layer_panel:
            if hasattr(self.layer_panel, 'parent_window'):
                return self.layer_panel.parent_window
            elif hasattr(self.layer_panel, 'parent'):
                return self.layer_panel.parent()
        
        return None
    
    def _normalize_coordinate_for_zoom(self, point):
        """
        Normalize coordinates to ensure consistent strand creation regardless of zoom level.
        This prevents zoom-related coordinate inconsistencies.
        """
        if not point:
            return point
            
        # The coordinates should already be in canvas space due to screen_to_canvas conversion
        # but we ensure they are properly rounded to avoid floating point precision issues
        # that could vary based on zoom level
        normalized_x = round(point.x(), 2)  # Round to 2 decimal places for consistency
        normalized_y = round(point.y(), 2)
        
        normalized_point = QPointF(normalized_x, normalized_y)
        
        # Log coordinate normalization for debugging
        if hasattr(self, 'zoom_factor') and self.zoom_factor != 1.0:
            pass
        
        return normalized_point
    
    def wheelEvent(self, event):
        """Handle mouse wheel events for zooming."""
        # Get the scroll delta
        delta = event.angleDelta().y()
        
        # Zoom in or out based on scroll direction
        if delta > 0:
            self.zoom_in()
        elif delta < 0:
            self.zoom_out()
        
        # Accept the event to prevent it from being passed to parent widgets
        event.accept()

    def finalize_new_strand(self):
        try:
            if self.new_strand_start_point is not None and self.new_strand_end_point is not None:
                # Ensure coordinates are properly normalized regardless of zoom level
                start_point = self.snap_to_grid_for_attach(self._normalize_coordinate_for_zoom(self.new_strand_start_point))
                end_point = self.snap_to_grid_for_attach(self._normalize_coordinate_for_zoom(self.new_strand_end_point))
                
                new_strand = Strand(start_point, end_point, self.strand_width, 
                                   self.default_strand_color, self.default_stroke_color, self.stroke_width)
                new_strand.set_number = self.new_strand_set_number
                new_strand.set_color(self.strand_colors[self.new_strand_set_number])
                new_strand.layer_name = f"{self.new_strand_set_number}_1"  # Main strand
                new_strand.is_start_side = True
                # Placing a new strand sounds like finishing an attach
                sound_manager.play('attach_complete')
                # Apply control point influence parameters from canvas settings
                new_strand.curve_response_exponent = self.curve_response_exponent
                new_strand.control_point_base_fraction = self.control_point_base_fraction
                new_strand.distance_multiplier = self.distance_multiplier
                new_strand.highlight_color = QColor(self.highlight_color)
                # Set the shadow color to the default shadow color
                new_strand.shadow_color = self.default_shadow_color

                self.add_strand(new_strand)
                new_strand_index = len(self.strands) - 1
                
                # Clear any previously selected attached strands before selecting the new strand
                if self.selected_attached_strand:
                    self.selected_attached_strand.is_selected = False
                    # Also clear the start_selected property to remove semi-circle highlighting
                    if hasattr(self.selected_attached_strand, 'start_selected'):
                        self.selected_attached_strand.start_selected = False
                    self.selected_attached_strand = None
                
                # Also deselect all strands to ensure clean selection state
                for strand in self.strands:
                    strand.is_selected = False
                    # Clear semi-circle highlighting properties
                    if hasattr(strand, 'start_selected'):
                        strand.start_selected = False
                    if hasattr(strand, 'end_selected'):
                        strand.end_selected = False
                    # Debug logging for strand clearing
                    if hasattr(strand, 'layer_name'):
                        pass
                    if hasattr(strand, 'attached_strands'):
                        for attached in strand.attached_strands:
                            attached.is_selected = False
                            # Clear semi-circle highlighting for attached strands too
                            if hasattr(attached, 'start_selected'):
                                attached.start_selected = False
                            if hasattr(attached, 'end_selected'):
                                attached.end_selected = False
                            # Debug logging for attached strand clearing
                            if hasattr(attached, 'layer_name'):
                                pass
                
                # Reset MoveMode selection state
                if hasattr(self, 'move_mode') and self.move_mode:
                    self.move_mode.reset_selection()
                
                # Force canvas update after clearing highlighting to ensure visual changes take effect
                pass
                self.update()
                
                # Ensure consistent state after strand creation (zoom-independent)
                self._ensure_consistent_post_creation_state()
                
                # Clear any previously restored attached-strand selection so old semicircle highlights disappear
                self.selected_attached_strand = None
                
                # Ensure the new strand is selected and highlighted
                new_strand.is_selected = True
                self.selected_strand = new_strand
                self.newest_strand = new_strand
                self.selected_strand_index = new_strand_index
                self.last_selected_strand_index = new_strand_index
                
                self.is_drawing_new_strand = False
                self.new_strand_start_point = None
                self.new_strand_end_point = None
                self.setCursor(Qt.ArrowCursor)
                
                # Emit signals and update UI
                self.strand_selected.emit(new_strand_index)
                if hasattr(self, 'layer_panel'):
                    # Get main window reference for update suppression
                    main_window = None
                    if hasattr(self.layer_panel, 'parent_window'):
                        main_window = self.layer_panel.parent_window
                    elif hasattr(self.layer_panel, 'parent'):
                        main_window = self.layer_panel.parent()
                    
                    # Temporarily suppress UI updates to prevent window flash during strand creation
                    if main_window:
                        main_window.setUpdatesEnabled(False)
                    self._suppress_layer_panel_refresh = True
                    self._suppress_repaint = True
                    self._suppress_attachment_updates = True
                    
                    try:
                        self.layer_panel.on_strand_created(new_strand)
                        # Ensure the layer panel selection is updated (the
                        # panel moved the masks back above the new strand)
                        if new_strand in self.strands:
                            new_strand_index = self.strands.index(new_strand)
                            self.selected_strand_index = new_strand_index
                            self.last_selected_strand_index = new_strand_index
                        self.layer_panel.select_layer(new_strand_index, emit_signal=False)
                    except Exception:
                        # Don't hide it: written to the console and to
                        # crash.log (see main.setup_crash_logging)
                        logging.getLogger(__name__).exception(
                            "New strand: updating the layer panel failed after mouse release")
                    finally:
                        # Re-enable UI updates - ALWAYS execute this even if there's an exception
                        if main_window:
                            main_window.setUpdatesEnabled(True)
                        self._suppress_layer_panel_refresh = False
                        self._suppress_repaint = False
                        self._suppress_attachment_updates = False
                    
                    # The layer panel already performed a lightweight update; avoid costly refresh() to prevent flash.
                    pass
                
                # Force a canvas update to show the selection
                self.update()
                
                # Ensure suppression flags are cleared after strand creation
                self.clear_suppression_flags()
                
                # Add this line to emit the strand_created signal
                # This is crucial for updating the layer_state_manager and enabling proper shading
                self.strand_created.emit(new_strand)
    
                # --- ADD LOGGING FOR STRAND CREATION (Button initiated) ---
                # Check *before* accessing attributes for logging
                if new_strand:
                    pass
                # --- END LOGGING ---
    
                pass
            else:
                pass
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in finalize_new_strand: {e}")
        except Exception:
            logging.getLogger(__name__).exception("New strand: finishing the strand failed")
        finally:
            self._finish_new_strand_in_attach_mode()

    def _finish_new_strand_in_attach_mode(self):
        """A released new strand always ends in attach mode, whatever mode
        was on before New Strand, and even if finishing it failed - never
        half-way, with painting or the new-strand state left on."""
        self.is_drawing_new_strand = False
        self.new_strand_start_point = None
        self.new_strand_end_point = None
        self._pre_creation_state = {}
        self.clear_suppression_flags()
        # No group move can be in progress after drawing a strand; a leftover
        # one would take the next attach-mode click
        self.moving_group = False
        self.move_group_name = None
        self.move_group_layers = None
        self.move_start_pos = None
        self.group_move_start_pos = None
        # Nor an attach: attach mode starts clean, painting with the canvas's
        # own paintEvent
        attach_mode = getattr(self, 'attach_mode', None)
        if attach_mode is not None:
            attach_mode.is_attaching = False
            try:
                attach_mode.move_timer.stop()
            except (AttributeError, RuntimeError):
                pass
            attach_mode.end_drag_painting()
        self.current_strand = None
        main_window = getattr(getattr(self, 'layer_panel', None), 'parent_window', None)
        try:
            if main_window is not None and hasattr(main_window, 'set_attach_mode'):
                if not main_window.updatesEnabled():
                    main_window.setUpdatesEnabled(True)
                # Same as clicking Attach: toolbar, New Mask and canvas agree
                main_window.set_attach_mode()
            else:
                self.set_mode("attach")
        except Exception:
            logging.getLogger(__name__).exception("New strand: switching to attach mode failed")
            self.set_mode("attach")
        self.update()
        if main_window is not None and hasattr(main_window, 'release_stale_mouse_capture'):
            # After the release has been fully handled
            QTimer.singleShot(0, main_window.release_stale_mouse_capture)

    def set_mode(self, mode):
        """
        Set the current mode of the canvas.
        
        Args:
            mode (str): The mode to set. Can be "attach", "move", "select", "mask", "angle_adjust", "new_strand", "rotate", or "new_strand".
        """
        # Reduced logging for performance during mode changes
        # logging.info(f"Setting mode to {mode}. Current selected strand: {self.selected_strand}")
        # Deactivate the current mode if it has a deactivate method
        if hasattr(self.current_mode, 'deactivate'):
            self.current_mode.deactivate()

        # Reset any mode-specific flags
        self.is_angle_adjusting = False
        self.mask_mode_active = False
        self.is_drawing_new_strand = False

        # Remember the name for the undo/redo provenance record.
        self.current_mode_name = mode

        # Set the new mode
        if mode == "attach":
            self.current_mode = self.attach_mode
            self.setCursor(Qt.CrossCursor)
        elif mode == "move":
            self.current_mode = self.move_mode
            self.setCursor(Qt.OpenHandCursor)
        elif mode == "select":
            self.current_mode = self.select_mode
            self.setCursor(Qt.PointingHandCursor)
        elif mode == "mask":
            self.current_mode = self.mask_mode
            self.mask_mode_active = True
            self.setCursor(Qt.CrossCursor)
        elif mode == "angle_adjust":
            self.current_mode = self.angle_adjust_mode
            self.is_angle_adjusting = True
            self.setCursor(Qt.SizeAllCursor)
        elif mode == "new_strand":
            self.is_drawing_new_strand = True
            self.current_mode = None  # or you could set it to a default mode like self.attach_mode
            self.setCursor(Qt.CrossCursor)
        elif mode == "rotate":
            self.current_mode = self.rotate_mode
            self.setCursor(Qt.SizeAllCursor)
        elif mode == "control_points":
            self.toggle_control_points()
            self.current_mode = "control_points"
        elif mode == "view":
            self.current_mode = self.view_mode
            self.setCursor(Qt.ArrowCursor)
        else:
            raise ValueError(f"Unknown mode: {mode}")

        # If the new mode has an activate method, call it
        # For angle_adjust mode, we'll activate it separately with the selected strand
        if hasattr(self.current_mode, 'activate') and mode != "angle_adjust":
            self.current_mode.activate()

        # Clear any existing selection if switching to a different mode
            

        # Update the canvas
        self.update()

        # Log the mode change
        # Reduced logging for performance during operations
        # logging.info(f"Canvas mode changed to: {mode}")
        pass



    def is_strand_involved_in_mask(self, masked_strand, strand):
        if isinstance(masked_strand, MaskedStrand):
            return (masked_strand.first_selected_strand == strand or
                    masked_strand.second_selected_strand == strand or
                    strand.layer_name in masked_strand.layer_name)
        return False

    def create_masked_strand(self, first_strand, second_strand):
        """
        Create a masked strand from two selected strands.

        Args:
            first_strand (Strand): The first selected strand.
            second_strand (Strand): The second selected strand.
        """
        pass

        # Check if a masked strand already exists for these strands
        if self.mask_exists(first_strand, second_strand):
            pass
            return

        # Create the new masked strand
        masked_strand = MaskedStrand(first_strand, second_strand)
        
        # Set the shadow color to the default shadow color
        masked_strand.shadow_color = self.default_shadow_color

        # Add the new masked strand to the canvas
        self.add_strand(masked_strand)

        # Update the layer panel if it exists
        if self.layer_panel:
            button = self.layer_panel.add_masked_layer_button(
                self.strands.index(first_strand),
                self.strands.index(second_strand)
            )
            button.color_changed.connect(self.handle_color_change)

        # Set the color of the masked strand
        masked_strand.set_color(first_strand.color)

        # Update the masked strand's layer name
        masked_strand.layer_name = f"{first_strand.layer_name}_{second_strand.layer_name}"

        # --- Begin new code to check group consistency ---
        # Inform the GroupLayerManager about the new masked strand
        if hasattr(self, 'group_layer_manager') and self.group_layer_manager:
            self.group_layer_manager.update_groups_with_new_strand(masked_strand)
        # --- End new code ---

        # Log the creation of the masked strand
        pass

        # Clear any existing selection
        self.clear_selection()


        # Force a redraw of the canvas
        self.update()

        # Return the new masked strand in case it's needed
        return masked_strand
    def check_and_delete_group_for_new_strand(self, related_strand, new_strand):
        """No-op: groups resolve dynamically from main_strands."""
        pass

    def remove_related_masked_layers(self, strand):
        """
        Remove all masked layers associated with the given main strand and its attachments.
        """
        masked_layers_before = len(self.strands)
        self.strands = [s for s in self.strands if not (isinstance(s, MaskedStrand) and self.is_strand_involved_in_mask(s, strand))]
        masked_layers_removed = masked_layers_before - len(self.strands)
        pass
        
    def remove_strand_circles(self, strand):
        """
        Remove any circles associated with the given strand.
        """
        try:
            if hasattr(strand, 'has_circles'):
                if strand.has_circles[0]:
                    strand.has_circles[0] = False
                    pass
                if strand.has_circles[1]:
                    strand.has_circles[1] = False
                    pass
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in remove_strand_circles: {e}")
            return

    def get_all_related_masked_strands(self, strand):
        """
        Get all masked strands that involve the given strand.
        This includes masks directly involving the main strand or any of its attached strands.
        """
        try:
            related_masked_strands = []
            for s in self.strands:
                if isinstance(s, MaskedStrand) and self.is_strand_involved_in_mask(s, strand):
                    related_masked_strands.append(s)
            return related_masked_strands
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in get_all_related_masked_strands: {e}")
            return []





















    def is_related_strand(self, strand, set_number):
        try:
            layer_name = strand.layer_name
            parts = layer_name.split('_')

            # Direct relationship: starts with set_number_
            if parts[0] == str(set_number):
                return True

            # Check for masked layers involving the set_number
            if len(parts) > 2 and str(set_number) in parts:
                return True

            return False
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in is_related_strand: {e}")
            return False
    def update_layer_names_for_attached_strand_deletion(self, set_number):
        pass
        # Do nothing here to keep original names
        if self.layer_panel:
            self.layer_panel.update_layer_names(set_number)

    def remove_attached_strands(self, parent_strand):
        """Recursively remove all attached strands."""
        try:
            attached_strands = parent_strand.attached_strands.copy()  # Create a copy to iterate over
            for attached_strand in attached_strands:
                if attached_strand in self.strands:
                    self.strands.remove(attached_strand)
                    self.remove_attached_strands(attached_strand)
            parent_strand.attached_strands.clear()  # Clear the list of attached strands
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in remove_attached_strands: {e}")
            return

    def find_parent_strand(self, attached_strand):
        try:
            for strand in self.strands:
                if attached_strand in strand.attached_strands:
                    return strand
            return None
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in find_parent_strand: {e}")
            return None

    def clear_strands(self):
        """Clear all strands from the canvas."""
        self.strands.clear()
        self.level_count = 0
        self.level_colors = {}
        self.level_scope = None
        self.clear_set_color_state()
        self.current_strand = None
        self.selected_strand_index = None
        self.update()

    def clear_set_color_state(self):
        """Clear both copies of the canonical per-set fill-color map."""
        self.strand_colors.clear()
        layer_panel = getattr(self, 'layer_panel', None)
        if layer_panel is not None and hasattr(layer_panel, 'set_colors'):
            layer_panel.set_colors.clear()

    @staticmethod
    def _update_visible_circle_strokes(strand, color):
        """Update visible start/end outlines without revealing transparent ones."""
        updated_separate_colors = False
        for attribute in ('start_circle_stroke_color', 'end_circle_stroke_color'):
            if not hasattr(strand, attribute):
                continue
            current_color = getattr(strand, attribute)
            if current_color is not None and current_color.alpha() > 0:
                setattr(strand, attribute, QColor(color))
            updated_separate_colors = True

        # Compatibility for older/fake strand implementations that expose only
        # the former combined property.
        if (not updated_separate_colors
                and hasattr(strand, 'circle_stroke_color')
                and strand.circle_stroke_color.alpha() > 0):
            strand.circle_stroke_color = QColor(color)

    def _snap_point_to_grid(self, point):
        """Return the point snapped to the nearest grid intersection."""
        if point is None:
            return point
        return QPointF(
            round(point.x() / self.grid_size) * self.grid_size,
            round(point.y() / self.grid_size) * self.grid_size
        )

    def snap_to_grid(self, point):
        """Snap a point to the nearest grid intersection during move operations."""
        if not self.snap_to_grid_enabled:
            return point
        return self._snap_point_to_grid(point)

    def snap_to_grid_for_attach(self, point):
        """Snap a point to the nearest grid intersection during attach/create operations."""
        if not self.snap_to_grid_attach_enabled:
            return point
        return self._snap_point_to_grid(point)

    def toggle_grid(self):
        """Toggle the visibility of the grid."""
        self.show_grid = not self.show_grid
        self.update()

    def set_grid_size(self, size):
        """Set the size of the grid cells and refresh the canvas."""
        self.grid_size = size
        self.update()  # Redraw the canvas to reflect the new grid size

    def get_strand_at_position(self, pos):
        """Get the strand at the given position."""
        try:
            for strand in reversed(self.strands):  # Check from top to bottom
                if strand.get_path().contains(pos):
                    return strand
            return None
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in get_strand_at_position: {e}")
            return None

    def get_strand_index(self, strand):
        """Get the index of a given strand."""
        try:
            return self.strands.index(strand)
        except ValueError:
            return -1

    def move_strand_to_front(self, strand):
        """Move a strand to the front (top) of the drawing order."""
        if strand in self.strands:
            self.strands.remove(strand)
            self.strands.append(strand)
            self.update()

    def move_strand_to_back(self, strand):
        """Move a strand to the back (bottom) of the drawing order."""
        if strand in self.strands:
            self.strands.remove(strand)
            self.strands.insert(0, strand)
            self.update()

    def get_bounding_rect(self):
        """Get the bounding rectangle of all strands."""
        try:
            if not self.strands:
                return QRectF()

            total_rect = QRectF()

            for strand in self.strands:
                strand_rect = QRectF()
                if isinstance(strand, MaskedStrand):
                    strand_rect = strand.get_mask_path().boundingRect()
                else:
                    path = strand.get_path()
                    stroker = QPainterPathStroker()
                    stroker.setWidth(strand.width + strand.stroke_width * 2)
                    stroker.setJoinStyle(Qt.MiterJoin)
                    stroker.setCapStyle(Qt.FlatCap)
                    stroke_path = stroker.createStroke(path)
                    strand_rect = stroke_path.boundingRect()

                if total_rect.isNull():
                    total_rect = strand_rect
                else:
                    total_rect = total_rect.united(strand_rect)

            return total_rect
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in get_bounding_rect: {e}")
            return QRectF()

    def zoom_to_fit(self):
        """Zoom and center the view to fit all strands."""
        rect = self.get_bounding_rect()
        if not rect.isNull():
            self.fitInView(rect, Qt.KeepAspectRatio)
            self.update()

    def export_to_image(self, file_path):
        """Export the current canvas to an image file."""
        image = QImage(self.size(), QImage.Format_ARGB32)
        image.fill(Qt.white)

        painter = QPainter(image)
        # The drawing only: not the agent, which floats over the canvas as a child.
        self.render(painter, QPoint(), QRegion(), QWidget.DrawWindowBackground)
        painter.end()

        image.save(file_path)

    def import_from_data(self, data):
        """Import strands from serialized data."""
        self.clear_strands()
        for strand_data in data:
            strand = Strand.from_dict(strand_data)
            self.add_strand(strand)
        self.update()

    def export_to_data(self):
        """Export strands to serializable data."""
        return [strand.to_dict() for strand in self.strands]

    def undo_last_action(self):
        """Undo the last action performed on the canvas."""
        # This method would require implementing an action history system
        pass

    def redo_last_action(self):
        """Redo the last undone action on the canvas."""
        # This method would require implementing an action history system
        pass

    def set_strand_width(self, width):
        """Set the width for new strands."""
        self.strand_width = width

    def set_default_strand_color(self, color):
        """Set the default color for new strands."""
        self.strand_color = color

    def set_highlight_color(self, color):
        """Set the highlight color for selected strands and propagate to all strands."""
        self.highlight_color = color
        self.selection_color = QColor(color.red(), color.green(), color.blue(), 255)
        # Propagate to all existing strands
        for strand in self.strands:
            strand.highlight_color = QColor(color.red(), color.green(), color.blue(), color.alpha())
            # Also update attached strands recursively
            if hasattr(strand, 'attached_strands'):
                for attached in strand.attached_strands:
                    attached.highlight_color = QColor(color.red(), color.green(), color.blue(), color.alpha())
        self.update()

    def toggle_snap_to_grid(self):
        """Toggle snap-to-grid functionality."""
        self.snap_to_grid_enabled = not self.snap_to_grid_enabled

    def get_strand_count(self):
        """Get the total number of strands on the canvas."""
        return len(self.strands)

    def get_selected_strand(self):
        """Get the currently selected strand."""
        return self.selected_strand

    def clear_selection(self):
        try:
            # Instead of referencing self.selected_strand directly in the f-string:
            # logging.info(f"Clearing selection. Current selected strand: {self.selected_strand}")

            # First, capture a non-logging property (like layer_name), or safely handle None:
            strand_desc = self.selected_strand.layer_name if self.selected_strand else "None"
            pass

            # Then proceed with clearing selection
            self.selected_strand = None
            self.selected_strand_index = None

            # Emit the deselect_all signal for connected objects
            self.deselect_all_signal.emit()

            self.update()
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in clear_selection: {e}")
            return

    def refresh_canvas(self):
        """Refresh the entire canvas, updating all strands."""
        for strand in self.strands:
            strand.update_shape()
        self.update()

    def remove_strand(self, strand):
        pass
        pass

        # Suppress attachment updates during deletion to preserve _deletion_freed_ends
        self._suppress_attachment_updates_during_deletion = True
        pass

        if strand not in self.strands:
            pass
            self._suppress_attachment_updates_during_deletion = False
            return False

        try:
            set_number = strand.set_number
        except (RuntimeError, AttributeError):
            set_number = -1
        try:
            is_main_strand = strand.layer_name.split('_')[1] == '1'
        except (RuntimeError, AttributeError, IndexError):
            is_main_strand = False
        is_attached_strand = isinstance(strand, AttachedStrand)
        
        # Debug logging to understand strand type
        pass
        pass
        pass
        pass
        pass

        if self.newest_strand == strand:
            self.newest_strand = None

        # Collect strands to remove
        strands_to_remove = [strand]
        if is_main_strand:
            strands_to_remove.extend(self.get_all_attached_strands(strand))

        # Collect masks to remove
        masks_to_remove = []
        for s in list(self.strands):
            if isinstance(s, MaskedStrand):
                try:
                    if is_attached_strand:
                        # For attached strands, remove masks that involve this strand at either start or end
                        mask_parts = s.layer_name.split('_')
                        if len(mask_parts) == 4 and (strand.layer_name == mask_parts[0] + '_' + mask_parts[1] or
                                                    strand.layer_name == mask_parts[2] + '_' + mask_parts[3]):
                            masks_to_remove.append(s)
                    else:
                        # For main strands, remove masks related to this strand and its attachments
                        if any(self.is_strand_involved_in_mask(s, remove_strand) for remove_strand in strands_to_remove):
                            masks_to_remove.append(s)
                except (RuntimeError, AttributeError):
                    # Strand's C++ object already deleted — mark for removal
                    masks_to_remove.append(s)

        # Log strands and masks to be removed
        pass
        pass

        # Collect indices before removing strands
        indices_to_remove = []
        for s in strands_to_remove + masks_to_remove:
            if s in self.strands:
                indices_to_remove.append(self.strands.index(s))

        # Delete groups containing the strands to be removed
        try:
            self.delete_groups_containing_strands(strands_to_remove + masks_to_remove)
        except Exception as e:
            print(f"[DEBUG] Error deleting groups during strand removal: {e}")
            # Fallback: clean canvas.groups directly
            try:
                strand_names = set()
                for s in strands_to_remove + masks_to_remove:
                    try:
                        strand_names.add(s.layer_name)
                    except (RuntimeError, AttributeError):
                        pass
                for gn in list(self.groups.keys()):
                    if any(ln in self.groups[gn].get('layers', []) for ln in strand_names):
                        del self.groups[gn]
            except Exception:
                pass

        # Remove collected strands and masks
        for s in strands_to_remove + masks_to_remove:
            if s in self.strands:
                self.strands.remove(s)
                pass
                try:
                    if not isinstance(s, MaskedStrand):
                        self.remove_strand_circles(s)
                except (RuntimeError, AttributeError):
                    pass

        # Update selection if the removed strand was selected
        if self.selected_strand in strands_to_remove + masks_to_remove:
            pass
            self.selected_strand = None
            self.selected_strand_index = None
            pass

        # Clear mask mode selection if active
        if self.current_mode == self.mask_mode:
            self.mask_mode.clear_selection()
        # Update parent strand's attached_strands list and remove circle if it's an attached strand
        pass
        if is_attached_strand:
            pass
            try:
                parent_strand = self.find_parent_strand(strand)
                pass
                if parent_strand:
                    parent_strand.attached_strands = [s for s in parent_strand.attached_strands if s != strand]
                    pass
                    self.remove_parent_circle(parent_strand, strand)
                else:
                    pass
            except (RuntimeError, AttributeError):
                pass
        else:
            pass
        
        # Clean up knot connections for all strands being removed
        for s in strands_to_remove:
            try:
                self.cleanup_knot_connections(s)
            except (RuntimeError, AttributeError):
                pass
                
        # Clean up connections in layer state manager
        try:
            if hasattr(self, 'layer_state_manager') and self.layer_state_manager:
                self.layer_state_manager.removeStrandConnections(strand.layer_name)
                pass
        except (RuntimeError, AttributeError):
            pass

        # Update layer names and set numbers
        try:
            if is_main_strand:
                self.update_layer_names_for_set(set_number)
                self.update_set_numbers_after_main_strand_deletion(set_number)
            elif is_attached_strand:
                self.update_layer_names_for_attached_strand_deletion(set_number)
        except (RuntimeError, AttributeError):
            pass

        # Skip geometry refresh during deletion - let suppression mechanism handle it
        # self.refresh_geometry_based_attachments()

        # Don't force update of attachment statuses here - let the suppression mechanism handle it
        # self.update_attachment_statuses()

        # Masks and layer names may have changed: refresh auto shadow overrides
        # (also prunes entries referencing the deleted/renamed layers).
        from auto_shadow import recompute_auto_shadow_overrides
        recompute_auto_shadow_overrides(self)

        # Force a complete redraw of the canvas
        self.update()
        QTimer.singleShot(0, self.update)

        # Update the layer panel
        if self.layer_panel:
            try:
                self.layer_panel.update_after_deletion(set_number, indices_to_remove, is_main_strand)
                self.update_layer_panel_colors()
                # Re-evaluate layer button states after deletion to update deletability
                self.layer_panel.update_layer_button_states()
            except (RuntimeError, AttributeError) as e:
                print(f"[DEBUG] Error updating layer panel after deletion: {e}")
                try:
                    self.layer_panel.refresh()
                except Exception:
                    pass



        # Final verification: log group state after strand deletion is complete
        try:
            strand_name = getattr(strand, 'layer_name', '?')
        except RuntimeError:
            strand_name = '?'
        print(f"[GROUP DELETE] === Strand '{strand_name}' deletion complete ===")
        print(f"[GROUP DELETE]   canvas.groups remaining: {list(self.groups.keys())}")
        if hasattr(self, 'group_layer_manager') and self.group_layer_manager and self.group_layer_manager.group_panel:
            print(f"[GROUP DELETE]   group_panel.groups remaining: {list(self.group_layer_manager.group_panel.groups.keys())}")
            print(f"[GROUP DELETE]   group_panel.group_items remaining: {list(self.group_layer_manager.group_panel.group_items.keys())}")
        # Check for any orphan groups (in canvas but not in panel or vice versa)
        if hasattr(self, 'group_layer_manager') and self.group_layer_manager and self.group_layer_manager.group_panel:
            panel_groups = set(self.group_layer_manager.group_panel.groups.keys())
            canvas_groups = set(self.groups.keys())
            orphan_canvas = canvas_groups - panel_groups
            orphan_panel = panel_groups - canvas_groups
            if orphan_canvas:
                print(f"[GROUP DELETE]   WARNING: Orphan groups in canvas.groups (not in panel): {orphan_canvas}")
            if orphan_panel:
                print(f"[GROUP DELETE]   WARNING: Orphan groups in group_panel (not in canvas): {orphan_panel}")
            if not orphan_canvas and not orphan_panel:
                print(f"[GROUP DELETE]   OK: canvas.groups and group_panel.groups are in sync")
        # Attachment updates come back on once the redraws this deletion queued have run.
        # Nothing turned them on again before, so after one Delete Strand the canvas (every
        # tab shares it) never recomputed a joint's circles: an Undo or Redo after it left
        # every joint drawn as a free end. The freed ends stay free: update_attachment_statuses
        # keeps each strand's _deletion_freed_ends itself.
        QTimer.singleShot(0, self._end_deletion_suppression)
        return True

    def _end_deletion_suppression(self):
        try:
            self._suppress_attachment_updates_during_deletion = False
        except RuntimeError:
            pass  # the canvas is gone
    
    def _cleanup_after_deletion(self):
        """Clean up flags and temporary data after strand deletion is complete."""
        try:
            pass

            # Clean up _deletion_freed_ends from all strands
            for s in self.strands:
                if hasattr(s, '_deletion_freed_ends'):
                    pass
                    delattr(s, '_deletion_freed_ends')

            # Re-enable attachment updates
            self._suppress_attachment_updates_during_deletion = False
            pass

            # Don't call update_attachment_statuses here - the attachment states are already correct
            # from the deletion process and calling it would override the freed ends based on geometry
            pass
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in _cleanup_after_deletion: {e}")
            return

    def delete_groups_containing_strands(self, strands):
        """
        Deletes groups whose root strand (x_1) is among the given strands.
        Non-root strand deletions don't affect groups — resolve_group_data
        will simply no longer find the deleted strand.
        """
        try:
            # Collect root strand names (x_1 pattern) being deleted
            root_branches_deleted = set()
            for strand in strands:
                try:
                    parts = strand.layer_name.split('_')
                    if len(parts) == 2 and parts[1] == '1':
                        root_branches_deleted.add(parts[0])
                except (RuntimeError, AttributeError):
                    pass

            if not root_branches_deleted:
                return

            print(f"[GROUP DELETE] Root branches being removed: {root_branches_deleted}")

            if not hasattr(self, 'group_layer_manager') or not self.group_layer_manager:
                # Clean canvas.groups directly
                for group_name in list(self.groups.keys()):
                    group_data = self.groups[group_name]
                    group_branches = set()
                    for ms in group_data.get('main_strands', set()):
                        name = getattr(ms, 'layer_name', str(ms))
                        group_branches.add(name.split('_')[0])
                    if root_branches_deleted & group_branches:
                        print(f"[GROUP DELETE] Removing '{group_name}' from canvas.groups")
                        del self.groups[group_name]
                return

            group_panel = self.group_layer_manager.group_panel
            if not group_panel:
                return

            groups_to_delete = set()
            for group_name, group_data in list(group_panel.groups.items()):
                group_branches = set()
                for ms in group_data.get('main_strands', set()):
                    name = getattr(ms, 'layer_name', str(ms))
                    group_branches.add(name.split('_')[0])
                if root_branches_deleted & group_branches:
                    groups_to_delete.add(group_name)

            for group_name in groups_to_delete:
                print(f"[GROUP DELETE] Deleting '{group_name}' — root strand deleted")
                group_panel.delete_group(group_name)
                if group_name in self.groups:
                    del self.groups[group_name]

            print(f"[GROUP DELETE] canvas.groups AFTER: {list(self.groups.keys())}")
        except RuntimeError as e:
            print(f"[StrandDrawingCanvas] RuntimeError in delete_groups_containing_strands: {e}")
            return
    def update_layer_panel_colors(self):
        if self.layer_panel:
            for strand in self.strands:
                if isinstance(strand, MaskedStrand):
                    self.layer_panel.update_masked_strand_color(strand.layer_name, strand.color)
    def remove_parent_circle(self, parent_strand, attached_strand):
        """
        Remove the circle associated with the attached strand from the parent strand.
        """
        pass
        pass
        
        # Check which side the attached strand was connected to
        attachment_side = None
        if hasattr(attached_strand, 'attachment_side'):
            attachment_side = attached_strand.attachment_side
            pass
        else:
            # Fallback: determine attachment side by comparing positions
            # Skip proximity detection if in move mode with "drag only affected strand" enabled
            if (not (hasattr(self, 'current_mode') and isinstance(self.current_mode, MoveMode) and 
                    getattr(self.current_mode, 'draw_only_affected_strand', False))):
                if self.points_are_close(parent_strand.start, attached_strand.start):
                    attachment_side = 0
                    pass
                elif self.points_are_close(parent_strand.end, attached_strand.start):
                    attachment_side = 1
                    pass
        
        if attachment_side is not None:
            # Check if there are other strands still attached to this side
            other_attachments = [s for s in parent_strand.attached_strands 
                               if s != attached_strand and hasattr(s, 'attachment_side') and s.attachment_side == attachment_side]
            
            pass
            
            if not other_attachments:
                # No other strands attached to this side, remove the circle
                parent_strand.has_circles[attachment_side] = False
                pass
                pass
                
                # Mark this end as temporarily freed during deletion
                # This will be cleared after the deletion is complete
                if not hasattr(parent_strand, '_deletion_freed_ends'):
                    parent_strand._deletion_freed_ends = set()
                freed_end = 'start' if attachment_side == 0 else 'end'
                parent_strand._deletion_freed_ends.add(freed_end)
            else:
                pass
        else:
            pass
        
        # Update the parent strand's attachable status
        parent_strand.update_attachable()
        pass

    def cleanup_knot_connections(self, strand):
        """
        Clean up knot connections when a strand is being deleted.
        
        Args:
            strand: The strand being deleted
        """
        if not hasattr(strand, 'knot_connections') or not strand.knot_connections:
            return
            
        pass
        
        # For each knot connection, update the connected strand
        for end_type, connection_info in strand.knot_connections.items():
            connected_strand = connection_info['connected_strand']
            connected_end = connection_info['connected_end']
            
            if connected_strand in self.strands:
                # Remove the connection from the connected strand
                if hasattr(connected_strand, 'knot_connections') and connected_strand.knot_connections:
                    if connected_end in connected_strand.knot_connections:
                        del connected_strand.knot_connections[connected_end]
                        pass
                        
                        # Update attachment status - the connected end is no longer attached
                        if connected_end == 'start':
                            connected_strand.start_attached = False
                            if hasattr(connected_strand, 'closed_connections') and connected_strand.closed_connections:
                                connected_strand.closed_connections[0] = False
                            # Remove circle at this end since it's no longer connected
                            connected_strand.has_circles[0] = False
                        else:
                            connected_strand.end_attached = False
                            if hasattr(connected_strand, 'closed_connections') and connected_strand.closed_connections:
                                connected_strand.closed_connections[1] = False
                            # Remove circle at this end since it's no longer connected
                            connected_strand.has_circles[1] = False
                        
                        # Mark this strand as having knot connections cleaned up to prevent geometry-based updates
                        # from immediately overriding our changes
                        connected_strand._knot_cleanup_applied = True
                        
                        # Also store which end was cleaned up to prevent re-connection based on geometry
                        if not hasattr(connected_strand, '_cleaned_knot_ends'):
                            connected_strand._cleaned_knot_ends = set()
                        connected_strand._cleaned_knot_ends.add(connected_end)
                        
                        # Add a more persistent flag that this end should stay false
                        if not hasattr(connected_strand, 'knot_freed_ends'):
                            connected_strand.knot_freed_ends = set()
                        connected_strand.knot_freed_ends.add(connected_end)
                        
                        
                        # Update layer state manager - let it recalculate connections based on the updated knot_connections
                        if hasattr(self, 'layer_state_manager') and self.layer_state_manager:
                            # Force recalculation of connections based on the actual strand relationships
                            self.layer_state_manager.save_current_state()
                            pass
                        
                        # Note: We don't call update_attachable() here because we've already manually
                        # set the correct has_circles state based on knot connection removal.
                        # Calling update_attachable() would recalculate based on geometry and undo our changes.
        
        # Clear the knot connections from the strand being deleted
        strand.knot_connections = {}
        pass

    def remove_main_strand(self, strand, set_number):
        pass
        
        # Get all directly attached strands
        attached_strands = self.get_all_attached_strands(strand)
        
        # Collect all strands to remove (main strand + attached strands)
        strands_to_remove = [strand] + attached_strands
        
        # Collect all masks related to the main strand and its attachments
        masks_to_remove = []
        for s in self.strands:
            if isinstance(s, MaskedStrand):
                if any(self.is_strand_involved_in_mask(s, remove_strand) for remove_strand in strands_to_remove):
                    masks_to_remove.append(s)
        
        # Add masks to the list of strands to remove
        strands_to_remove.extend(masks_to_remove)
        
        pass

        # Remove all collected strands
        for s in strands_to_remove:
            if s in self.strands:
                self.strands.remove(s)
                pass
                if not isinstance(s, MaskedStrand):
                    self.remove_strand_circles(s)
        
        # Add this line to update attachment states after deletion
        self.update_attachment_statuses()  # This will update has_circles for remaining strands

        self.update_layer_names_for_set(set_number)
        self.update_set_numbers_after_main_strand_deletion(set_number)

    def update_layer_names_for_set(self, set_number):
        pass
        # Do nothing here, as we want to keep original names
        if self.layer_panel:
            self.layer_panel.update_layer_names(set_number)
            
    def is_strand_involved_in_mask(self, masked_strand, strand):
        if isinstance(masked_strand, MaskedStrand):
            mask_parts = masked_strand.layer_name.split('_')
            strand_name = strand.layer_name
            return (masked_strand.first_selected_strand == strand or
                    masked_strand.second_selected_strand == strand or
                    strand_name == mask_parts[0] + '_' + mask_parts[1] or
                    strand_name == mask_parts[2] + '_' + mask_parts[3])
        return False

    def get_all_attached_strands(self, strand):
        attached = []
        for attached_strand in strand.attached_strands:
            attached.append(attached_strand)
            attached.extend(self.get_all_attached_strands(attached_strand))
        return attached

    def update_set_numbers_after_main_strand_deletion(self, deleted_set_number):
        pass
        
        # Remove the deleted set from strand_colors
        if deleted_set_number in self.strand_colors:
            del self.strand_colors[deleted_set_number]
        
        pass
        
        # Update layer names for all strands
        self.update_layer_names()

        # Reset the current set to the highest remaining set number
        if self.strand_colors:
            self.current_set = max(self.strand_colors.keys())
        else:
            self.current_set = 0
        pass

    def update_layer_names(self):
        pass
        set_counts = {}
        for strand in self.strands:
            if isinstance(strand, MaskedStrand):
                # Skip renaming masked strands
                continue
            set_number = strand.set_number
            if set_number not in set_counts:
                set_counts[set_number] = 0
            set_counts[set_number] += 1
            new_name = f"{set_number}_{set_counts[set_number]}"
            if new_name != strand.layer_name:
                pass
                strand.layer_name = new_name

        # A mask is named after its two strands, and loading (and so undo)
        # finds those strands by that name: keep it in step, or a renumbered
        # strand drops its mask on the next reload (or binds it to another).
        for strand in self.strands:
            if isinstance(strand, MaskedStrand):
                first = getattr(strand, 'first_selected_strand', None)
                second = getattr(strand, 'second_selected_strand', None)
                if first is not None and second is not None:
                    name = f"{first.layer_name}_{second.layer_name}"
                    if name != strand.layer_name:
                        strand.layer_name = name

        # Update the layer panel for all sets
        if self.layer_panel:
            pass
            self.layer_panel.refresh()
        pass
    def toggle_angle_adjust_mode(self, strand):
        if not hasattr(self, 'angle_adjust_mode'):
            self.angle_adjust_mode = AngleAdjustMode(self)
        
        self.is_angle_adjusting = not self.is_angle_adjusting
        if self.is_angle_adjusting:
            self.angle_adjust_mode.activate(strand)  # Pass the selected strand
        else:
            self.angle_adjust_mode.confirm_adjustment()
            self.angle_adjust_completed.emit()  # Add this line
        self.update()

    def _create_control_line_pen(self):
        return QPen(QColor('green'), 1, Qt.DashLine)

    def _draw_control_points_supersampled(self, painter):
        widget_size = self.size()
        buffer_size = widget_size * self.supersampling_factor
        buffer = QImage(buffer_size, QImage.Format_ARGB32_Premultiplied)
        buffer.fill(Qt.transparent)

        buffer_painter = QPainter(buffer)
        if hasattr(buffer_painter.device(), 'setDevicePixelRatio'):
            buffer_painter.device().setDevicePixelRatio(self.supersampling_factor)
        RenderUtils.setup_painter(buffer_painter, enable_high_quality=True)
        buffer_painter.setTransform(painter.transform())
        self._draw_control_points_impl(buffer_painter)
        buffer_painter.end()

        painter.save()
        try:
            painter.resetTransform()
            painter.drawImage(self.rect(), buffer, buffer.rect())
        finally:
            painter.restore()

    def is_strand_in_level_scope(self, strand):
        """Whether Move, Attach and Rotate may find *strand* while a level's
        block is selected in the layer panel: only that level's strands.
        The "move only the selected strand" setting gives way to it (see
        move_selected_only_active)."""
        scope = getattr(self, 'level_scope', None)
        if scope is None:
            return True
        from save_load_manager import strand_level
        return strand_level(strand, int(getattr(self, 'level_count', 0) or 0)) == scope

    def move_selected_only_active(self):
        """Whether "move only the selected strand" limits Move mode now: the
        setting is on and no level's block is selected. A selected level
        wins, so Move keeps to the level like Attach and Rotate; the setting
        applies again once the level is deselected."""
        return bool(getattr(self, 'move_selected_only', False)) and getattr(self, 'level_scope', None) is None

    def is_strand_in_selected_family(self, strand):
        """Centralized family check for move_selected_only and show_cp_selected_only.
        Returns True if the strand should be visible/interactive, False to hide/block it."""
        from attached_strand import AttachedStrand
        from move_mode import MoveMode

        check_move = self.move_selected_only_active()
        check_cp = getattr(self, 'show_cp_selected_only', False)

        if not check_move and not check_cp:
            return True

        # Determine the reference strand: prefer explicit selection, fall back to affected_strand during drag
        selected = self.selected_strand or self.selected_attached_strand
        if selected is None:
            # During active drag, canvas clears selected_strand — fall back to MoveMode.affected_strand
            if hasattr(self, 'current_mode') and isinstance(self.current_mode, MoveMode):
                selected = getattr(self.current_mode, 'affected_strand', None)
        if selected is None:
            # During attach mode, use the stored filter reference (parent strand)
            selected = getattr(self, '_cp_filter_strand', None)
        if selected is None:
            # If any filter is active and nothing is selected, hide everything
            return False

        if strand == selected:
            return True

        # Both move_selected_only and show_cp_selected_only: strict — only the exact selected strand
        return False

    def draw_control_points(self, painter):
        """
        Draw control points for all non-masked strands.

        Args:
            painter (QPainter): The painter used for drawing.
        """
        # If control points are not enabled, don't draw anything
        if not self.show_control_points:
            return

        # In view mode, optionally suppress control points (presentation/capture)
        if isinstance(self.current_mode, ViewMode) and getattr(self, 'view_hide_control_points', False):
            return

        if getattr(self, 'use_supersampling', False):
            device = painter.device()
            dpr = device.devicePixelRatioF() if hasattr(device, 'devicePixelRatioF') else 1.0
            if dpr < getattr(self, 'supersampling_factor', 1.0):
                self._draw_control_points_supersampled(painter)
                return

        self._draw_control_points_impl(painter)

    def _draw_control_points_impl(self, painter):
        """
        Draw control points for all non-masked strands.

        Args:
            painter (QPainter): The painter used for drawing.
        """
        painter.save()
        try:
            painter.setRenderHint(QPainter.Antialiasing)
            control_point_radius = 11 * 1.333  # Scaled by 1.333 to enlarge control point shapes

            stroke_color = QColor('black')

            # Check MoveMode state and settings
            in_move_mode = hasattr(self, 'current_mode') and isinstance(self.current_mode, MoveMode)
            moving_control_point = in_move_mode and getattr(self.current_mode, 'is_moving_control_point', False)
            moving_strand_point = in_move_mode and getattr(self.current_mode, 'is_moving_strand_point', False) # Keep this check
            affected_strand = getattr(self.current_mode, 'affected_strand', None) if in_move_mode else None
            moving_side = getattr(self.current_mode, 'moving_side', None) if in_move_mode else None # Added to access moving_side

            draw_only_setting_on = False
            if in_move_mode and hasattr(self.current_mode, 'draw_only_affected_strand'):
                draw_only_setting_on = self.current_mode.draw_only_affected_strand

            # Get the list of truly moving strands (includes main strand + attached strands)
            truly_moving_strands = getattr(self, 'truly_moving_strands', []) if in_move_mode else []
        
            # Fallback to affected_strand if truly_moving_strands is empty
            if draw_only_setting_on and not truly_moving_strands and affected_strand:
                truly_moving_strands = [affected_strand]

            # --- Find connected strands if moving an endpoint with Draw Only ON ---
            connected_strands_at_moving_point = set()
            if draw_only_setting_on and moving_strand_point and affected_strand:
                # When "drag only affected strand" is enabled, we should NOT show control points
                # for strands that are just nearby. Only show for truly connected strands.
                # For now, don't add any strands to connected_strands_at_moving_point
                # This will only show control points for the affected strand itself
                pass
            # --- End finding connected strands ---

            # Iterate through all strands
            for strand in self.strands:
                # Skip masked strands and strands without control points
                if isinstance(strand, MaskedStrand) or not hasattr(strand, 'control_point1') or not hasattr(strand, 'control_point2'):
                    continue
                if strand.control_point1 is None or strand.control_point2 is None:
                    continue

                # Skip hidden strands - they should not show control points
                if getattr(strand, 'is_hidden', False):
                    continue

                # Locked layers cannot be manipulated - hide their control handles
                if self._is_layer_locked(strand):
                    continue

                # Family filter: hide CPs for non-family strands when either toggle is active
                if getattr(self, 'show_cp_selected_only', False) or (self.move_selected_only_active() and in_move_mode):
                    if not self.is_strand_in_selected_family(strand):
                        continue
                # A selected level's block: in Move mode only its strands show handles
                if in_move_mode and not self.is_strand_in_level_scope(strand):
                    continue

                # --- Determine if we should skip drawing CPs for this strand ---
                should_skip = False
                if moving_control_point or moving_strand_point:
                    is_affected = strand == affected_strand
                    allowed_by_draw_only = draw_only_setting_on and strand in truly_moving_strands
                    should_skip = not (is_affected or allowed_by_draw_only)
                strand_name = getattr(strand, 'layer_name', None) or getattr(strand, 'set_number', None) or getattr(strand, 'layer', None)
                if moving_control_point or moving_strand_point:
                    _write_selection_debug(
                        self.selection_debug_log_path,
                        self.selection_debug_logging_enabled,
                        (
                            f"draw_control_points loop strand={strand_name or 'unknown'} "
                            f"moving_control_point={moving_control_point} moving_strand_point={moving_strand_point} "
                            f"draw_only_setting_on={draw_only_setting_on} should_skip={should_skip} "
                            f"is_affected={strand == affected_strand} moving_side={moving_side}"
                        )
                    )

                if should_skip:
                    if moving_control_point or moving_strand_point:
                        _write_selection_debug(
                            self.selection_debug_log_path,
                            self.selection_debug_logging_enabled,
                            f"Skipping control point draw for strand={strand_name or 'unknown'} because should_skip=True"
                        )
                    continue
                # --- End skip logic ---

                # Draw All Points for Affected Strand (when moving CP with Draw Only ON)
                if draw_only_setting_on and moving_control_point and strand == affected_strand:
                    if moving_control_point:
                        _write_selection_debug(
                            self.selection_debug_log_path,
                            self.selection_debug_logging_enabled,
                            (
                                f"Drawing full control point set for affected strand={strand_name or 'unknown'} "
                                f"with draw_only_setting_on=True"
                            )
                        )
                    # --- Start Replacement: Draw ALL control points/lines for the affected strand ---
                    # Check if small control points should be visible
                    center_is_locked = getattr(strand, 'control_point_center_locked', False)
                    third_cp_enabled = getattr(self, 'enable_third_control_point', False)
                    triangle_has_moved = getattr(strand, 'triangle_has_moved', False)
                
                    control_line_pen = self._create_control_line_pen()
                    painter.setPen(control_line_pen)
                
                    # Draw lines to small control points (only after triangle has moved)
                    if triangle_has_moved and (third_cp_enabled or center_is_locked):
                        painter.drawLine(strand.start, strand.control_point1)
                        # Use points_are_close for robustness
                        if self.points_are_close(strand.control_point2, strand.start, tolerance=0.1):
                             painter.drawLine(strand.start, strand.control_point2)
                        else:
                             painter.drawLine(strand.end, strand.control_point2)

                        # Draw center control point lines if enabled and triangle has moved
                        if triangle_has_moved and self.enable_third_control_point and hasattr(strand, 'control_point_center') and strand.control_point_center is not None:
                            painter.drawLine(strand.control_point_center, strand.control_point1)
                            painter.drawLine(strand.control_point_center, strand.control_point2)

                    # Draw control points with stroke
                    stroke_pen = QPen(stroke_color, 5)
                    control_point_pen = QPen(QColor('green'), 1)
                    painter.setBrush(QBrush(QColor('green')))
                
                    # Only draw small control points when:
                    # - Third control point is enabled AND center has been manually moved (locked), OR
                    # - Third control point is disabled AND small control points are not both at the start
                    center_is_locked = getattr(strand, 'control_point_center_locked', False)
                    third_cp_enabled = getattr(self, 'enable_third_control_point', False)
                    cp1_at_start = (abs(strand.control_point1.x() - strand.start.x()) < 1.0 and 
                                    abs(strand.control_point1.y() - strand.start.y()) < 1.0)
                    cp2_at_start = (abs(strand.control_point2.x() - strand.start.x()) < 1.0 and 
                                    abs(strand.control_point2.y() - strand.start.y()) < 1.0)
                    # Allow Shift to force show small control points even when both are at start
                    try:
                        from PyQt5.QtWidgets import QApplication
                        shift_held = QApplication.keyboardModifiers() & Qt.ShiftModifier
                    except Exception:
                        shift_held = False

                    show_small_cps = (
                        third_cp_enabled or  # Always show small control points when third CP is enabled
                        (not third_cp_enabled and (shift_held or not (cp1_at_start and cp2_at_start)))
                    )
                
                    # Initially only show the triangle, show other control points after triangle moves
                    show_circle_cp = triangle_has_moved and show_small_cps
                    show_triangle_cp = True  # Always show triangle when control points are enabled

                    # Draw control_point2 (circle) - only after triangle has moved
                    if show_circle_cp:

                        painter.setPen(stroke_pen)
                        painter.setBrush(Qt.NoBrush)
                        painter.drawEllipse(strand.control_point2, control_point_radius, control_point_radius)
                        painter.setPen(control_point_pen)
                        painter.setBrush(QBrush(QColor('green')))
                        painter.drawEllipse(strand.control_point2, control_point_radius - 1, control_point_radius - 1)
                        # Draw inner circle with strand's color
                        inner_radius = (control_point_radius - 1) * 0.5
                        painter.setPen(Qt.NoPen)
                        painter.setBrush(QBrush(strand.color))
                        painter.drawEllipse(strand.control_point2, inner_radius, inner_radius)

                    # Draw control_point1 (triangle) - always visible initially
                    if show_triangle_cp:

                        triangle = QPolygonF()
                        center_x = strand.control_point1.x()
                        # Adjust y slightly for better visual centering of triangle
                        center_y = strand.control_point1.y() + 1.06 * 1.333

                        # Create triangle vertices
                        angle1 = math.radians(270)
                        triangle.append(QPointF(
                            center_x + control_point_radius*1.06 * math.cos(angle1),
                            center_y + control_point_radius*1.06  * math.sin(angle1)
                        ))
                        angle2 = math.radians(30)
                        triangle.append(QPointF(
                            center_x + control_point_radius*1.06  * math.cos(angle2),
                            center_y + control_point_radius*1.06  * math.sin(angle2)
                        ))
                        angle3 = math.radians(150)
                        triangle.append(QPointF(
                            center_x + control_point_radius*1.06  * math.cos(angle3),
                            center_y + control_point_radius*1.06  * math.sin(angle3)
                        ))

                        # Draw stroke
                        painter.setPen(stroke_pen)
                        painter.setBrush(Qt.NoBrush)
                        painter.drawPolygon(triangle)

                        # Draw fill
                        painter.setPen(control_point_pen)
                        painter.setBrush(QBrush(QColor('green')))

                        # Create smaller triangle for fill
                        filled_triangle = QPolygonF()
                        scale_factor = (control_point_radius  - 1.06 ) / (control_point_radius* 1.06)
                        for point in triangle:
                            vec_x = point.x() - center_x
                            vec_y = point.y() - center_y
                            filled_triangle.append(QPointF(
                                center_x + vec_x * scale_factor,
                                center_y + vec_y * scale_factor
                            ))
                        painter.drawPolygon(filled_triangle)
                        # Draw inner triangle with strand's color
                        inner_triangle = QPolygonF()
                        for pt in filled_triangle:
                            dx = pt.x() - center_x
                            dy = pt.y() - center_y
                            inner_triangle.append(QPointF(center_x + dx * 0.5, center_y + dy * 0.5))
                        painter.setPen(Qt.NoPen)
                        painter.setBrush(QBrush(strand.color))
                        painter.drawPolygon(inner_triangle)

                    # Draw control_point_center (square) if enabled and triangle has moved
                    if triangle_has_moved and self.enable_third_control_point and hasattr(strand, 'control_point_center') and strand.control_point_center is not None:
                        # Draw stroke square
                        painter.setPen(stroke_pen)
                        painter.setBrush(Qt.NoBrush)
                        square_size = control_point_radius * 2 * 0.7
                        square_rect = QRectF(
                            strand.control_point_center.x() - (control_point_radius * 0.7),
                            strand.control_point_center.y() - (control_point_radius * 0.7),
                            square_size,
                            square_size
                        )
                        painter.drawRect(square_rect)
                        # Draw fill
                        painter.setPen(control_point_pen)
                        painter.setBrush(QBrush(QColor('green')))
                        inner_size = square_size - 2
                        inner_rect = QRectF(
                            strand.control_point_center.x() - ((control_point_radius * 0.7) - 1),
                            strand.control_point_center.y() - ((control_point_radius * 0.7) - 1),
                            inner_size,
                            inner_size
                        )
                        painter.drawRect(inner_rect)
                        # Draw inner square with strand's color
                        inner_square_size = inner_size * 0.5
                        inner_square_rect = QRectF(
                            strand.control_point_center.x() - inner_square_size / 2,
                            strand.control_point_center.y() - inner_square_size / 2,
                            inner_square_size,
                            inner_square_size
                        )
                        painter.setPen(Qt.NoPen)
                        painter.setBrush(QBrush(strand.color))
                        painter.drawRect(inner_square_rect)
                    # --- End Replacement ---
                
                    # Draw curvature bias controls if enabled (for affected strand)
                    if (hasattr(strand, 'bias_control') and strand.bias_control and 
                        hasattr(self, 'enable_curvature_bias_control') and self.enable_curvature_bias_control):
                        strand.bias_control.draw_bias_controls(painter, strand)

                    continue # Move to the next strand after drawing the points for the affected strand

                # --- Normal Drawing Logic ---
                # Executed when:
                # 1. "Draw only" is OFF, regardless of movement.
                # 2. "Draw only" is ON, but we are NOT moving.
                # 3. "Draw only" is ON, we ARE moving a strand point, and this IS the affected strand OR a connected strand.
                if moving_control_point or moving_strand_point:
                    _write_selection_debug(
                        self.selection_debug_log_path,
                        self.selection_debug_logging_enabled,
                        (
                            f"Drawing normal control points for strand={strand_name or 'unknown'} "
                            f"(draw_only_setting_on={draw_only_setting_on})"
                        )
                    )
                # Check if small control points should be visible
                center_is_locked = getattr(strand, 'control_point_center_locked', False)
                third_cp_enabled = getattr(self, 'enable_third_control_point', False)
                cp1_at_start = (abs(strand.control_point1.x() - strand.start.x()) < 1.0 and 
                                abs(strand.control_point1.y() - strand.start.y()) < 1.0)
                cp2_at_start = (abs(strand.control_point2.x() - strand.start.x()) < 1.0 and 
                                abs(strand.control_point2.y() - strand.start.y()) < 1.0)
                # Allow Shift to force show small control points even when both are at start
                try:
                    from PyQt5.QtWidgets import QApplication
                    shift_held = QApplication.keyboardModifiers() & Qt.ShiftModifier
                except Exception:
                    shift_held = False

                # Check if the triangle has been moved from initial position
                triangle_has_moved = getattr(strand, 'triangle_has_moved', False)
            
                show_small_cps = (
                    third_cp_enabled or  # Always show small control points when third CP is enabled
                    (not third_cp_enabled and (shift_held or not (cp1_at_start and cp2_at_start)))
                )
            
                # Initially only show the triangle, show other control points after triangle moves
                show_circle_cp = triangle_has_moved and show_small_cps
                # Hide a never-moved triangle while an endpoint is being dragged: it would
                # only appear because the drag made this strand "selected" (move_mode.py:1417)
                show_triangle_cp = not (moving_strand_point and not triangle_has_moved)
            
                # Draw control point lines - only after triangle has moved
                control_line_pen = self._create_control_line_pen()
                painter.setPen(control_line_pen)
            
                if triangle_has_moved and show_small_cps:
                    painter.drawLine(strand.start, strand.control_point1)
                    if self.points_are_close(strand.control_point2, strand.start, tolerance=0.1):
                        # print("control_point2 is close to start") # Keep debug print?
                        painter.drawLine(strand.start, strand.control_point2)
                    else:
                        # print("control_point2 is not close to start") # Keep debug print?
                        painter.drawLine(strand.end, strand.control_point2)

                    # Draw center control point lines if enabled and triangle has moved
                    if triangle_has_moved and self.enable_third_control_point and hasattr(strand, 'control_point_center') and strand.control_point_center is not None:
                        painter.drawLine(strand.control_point_center, strand.control_point1)
                        painter.drawLine(strand.control_point_center, strand.control_point2)

                # Draw control points with stroke
                stroke_pen = QPen(stroke_color, 5)
                control_point_pen = QPen(QColor('green'), 1)
                painter.setBrush(QBrush(QColor('green')))

                # Draw control_point2 (circle) - only after triangle has moved
                if show_circle_cp:

                    painter.setPen(stroke_pen)
                    painter.setBrush(Qt.NoBrush)
                    painter.drawEllipse(strand.control_point2, control_point_radius, control_point_radius)

                    painter.setPen(control_point_pen)
                    painter.setBrush(QBrush(QColor('green')))
                    painter.drawEllipse(strand.control_point2, control_point_radius - 1, control_point_radius - 1)
                    # Draw inner circle with strand's color
                    inner_radius = (control_point_radius - 1) * 0.5
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(QBrush(strand.color))
                    painter.drawEllipse(strand.control_point2, inner_radius, inner_radius)

                # Draw control_point1 (triangle) - always visible initially
                if show_triangle_cp:

                    triangle = QPolygonF()
                    center_x = strand.control_point1.x()
                    center_y = strand.control_point1.y()+1.06

                    # Create triangle vertices
                    angle1 = math.radians(270)
                    triangle.append(QPointF(
                        center_x + control_point_radius*1.06 * math.cos(angle1),
                        center_y + control_point_radius*1.06  * math.sin(angle1)
                    ))
                    angle2 = math.radians(30)
                    triangle.append(QPointF(
                        center_x + control_point_radius*1.06  * math.cos(angle2),
                        center_y + control_point_radius*1.06  * math.sin(angle2)
                    ))
                    angle3 = math.radians(150)
                    triangle.append(QPointF(
                        center_x + control_point_radius*1.06  * math.cos(angle3),
                        center_y + control_point_radius*1.06  * math.sin(angle3)
                    ))

                    # Draw stroke
                    painter.setPen(stroke_pen)
                    painter.setBrush(Qt.NoBrush)
                    painter.drawPolygon(triangle)

                    # Draw fill
                    painter.setPen(control_point_pen)
                    painter.setBrush(QBrush(QColor('green')))

                    # Create smaller triangle for fill
                    filled_triangle = QPolygonF()
                    scale_factor = (control_point_radius  - 1.06 ) / (control_point_radius* 1.06)
                    for point in triangle:
                        vec_x = point.x() - center_x
                        vec_y = point.y() - center_y
                        filled_triangle.append(QPointF(
                            center_x + vec_x * scale_factor,
                            center_y + vec_y * scale_factor
                        ))
                    painter.drawPolygon(filled_triangle)
                    # Draw inner triangle with strand's color
                    inner_triangle = QPolygonF()
                    for pt in filled_triangle:
                        dx = pt.x() - center_x
                        dy = pt.y() - center_y
                        inner_triangle.append(QPointF(center_x + dx * 0.5, center_y + dy * 0.5))
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(QBrush(strand.color))
                    painter.drawPolygon(inner_triangle)

                # Draw control_point_center (square) if enabled and triangle has moved
                if triangle_has_moved and self.enable_third_control_point and hasattr(strand, 'control_point_center') and strand.control_point_center is not None:
                    # Draw stroke square
                    painter.setPen(stroke_pen)
                    painter.setBrush(Qt.NoBrush)
                    square_size = control_point_radius * 2 * 0.7  # Made 0.618 times smaller
                    square_rect = QRectF(
                        strand.control_point_center.x() - (control_point_radius * 0.7),
                        strand.control_point_center.y() - (control_point_radius * 0.7),
                        square_size,
                        square_size
                    )
                    painter.drawRect(square_rect)

                    # Draw fill with slightly smaller square
                    painter.setPen(control_point_pen)
                    painter.setBrush(QBrush(QColor('green')))
                    inner_size = square_size - 2
                    inner_rect = QRectF(
                        strand.control_point_center.x() - ((control_point_radius * 0.7) - 1),
                        strand.control_point_center.y() - ((control_point_radius * 0.7) - 1),
                        inner_size,
                        inner_size
                    )
                    painter.drawRect(inner_rect)
                    # Draw inner square with strand's color
                    inner_square_size = inner_size * 0.5
                    inner_square_rect = QRectF(
                        strand.control_point_center.x() - inner_square_size / 2,
                        strand.control_point_center.y() - inner_square_size / 2,
                        inner_square_size,
                        inner_square_size
                    )
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(QBrush(strand.color))
                    painter.drawRect(inner_square_rect)
            
                # Draw curvature bias controls if enabled
                if (hasattr(strand, 'bias_control') and strand.bias_control and 
                    hasattr(self, 'enable_curvature_bias_control') and self.enable_curvature_bias_control):
                    strand.bias_control.draw_bias_controls(painter, strand)

        finally:
            painter.restore()

    # Add a setter for enable_third_control_point to handle resetting control points
    @property
    def enable_third_control_point(self):
        return getattr(self, '_enable_third_control_point', False)
        
    @enable_third_control_point.setter
    def enable_third_control_point(self, value):
        old_value = getattr(self, '_enable_third_control_point', False)
        self._enable_third_control_point = value
        
        # Initialize all strands with a center control point if we're enabling third control point
        if value and not old_value:
            for strand in self.strands:
                # Skip masked strands or strands without control points
                if isinstance(strand, MaskedStrand):
                    continue
                
                if (hasattr(strand, 'control_point1') and hasattr(strand, 'control_point2') and
                    strand.control_point1 is not None and strand.control_point2 is not None):
                    # Initialize the center control point if it doesn't exist
                    if not hasattr(strand, 'control_point_center') or strand.control_point_center is None:
                        strand.control_point_center = QPointF(
                            (strand.control_point1.x() + strand.control_point2.x()) / 2,
                            (strand.control_point1.y() + strand.control_point2.y()) / 2
                        )
                        strand.control_point_center_locked = False
                        strand.update_shape()
        
        # If the value is changing from True to False, reset the control_point_center 
        # for all strands to the default midpoint and unlock it
        elif old_value and not value:
            for strand in self.strands:
                if (hasattr(strand, 'control_point1') and hasattr(strand, 'control_point2') and 
                    hasattr(strand, 'control_point_center') and 
                    strand.control_point1 is not None and strand.control_point2 is not None):
                    # Reset to midpoint between control_point1 and control_point2
                    strand.control_point_center = QPointF(
                        (strand.control_point1.x() + strand.control_point2.x()) / 2,
                        (strand.control_point1.y() + strand.control_point2.y()) / 2
                    )
                    # Reset the locked state
                    strand.control_point_center_locked = False
                    # Update strand shape
                    strand.update_shape()
        # Force a redraw
        self.update()

    def handle_strand_selection(self, pos):
        strands_at_point = self.find_strands_at_point(pos)
        if strands_at_point:
            selected_strand = strands_at_point[-1]  # Select the topmost strand
            index = self.strands.index(selected_strand)

            # Check if the strand is locked and prevent selection
            if (hasattr(self, 'layer_panel') and self.layer_panel and 
                hasattr(self.layer_panel, 'locked_layers') and 
                index in self.layer_panel.locked_layers):
                pass
                return

            # When directly clicking on a strand, reset the user_deselected_all flag in MoveMode
            if isinstance(self.current_mode, MoveMode) and hasattr(self.current_mode, 'user_deselected_all'):
                self.current_mode.user_deselected_all = False

            if self.current_mode == self.mask_mode:
                self.mask_mode.handle_strand_selection(selected_strand)
            else:
                self.select_strand(index)
                self.strand_selected.emit(index)
        else:
            # Deselect if clicking on an empty area
            if self.current_mode == self.mask_mode:
                self.mask_mode.clear_selection()
            else:
                self.select_strand(None)
                self.strand_selected.emit(-1)  # Emit -1 to indicate deselection

    def _handle_select_mode_selection(self, index):
        """Handle strand selection from SelectMode."""
        if index >= 0 and index < len(self.strands):
            # Check if the strand is locked and prevent selection
            if (hasattr(self, 'layer_panel') and self.layer_panel and
                hasattr(self.layer_panel, 'locked_layers') and
                index in self.layer_panel.locked_layers):
                return

            self.select_strand(index)
            self.strand_selected.emit(index)
        else:
            self.select_strand(None)
            self.strand_selected.emit(-1)

    def find_strands_at_point(self, pos):
        results = []
        for strand in self.strands:
            contains_start = strand.get_start_selection_path().contains(pos)
            contains_end = strand.get_end_selection_path().contains(pos)
            contains_path = strand.get_selection_path().contains(pos)  # Check the main path
            if contains_start or contains_end or contains_path:  # Include path check
                results.append(strand)
        return results
        
    def exit_select_mode(self):
        if self.current_mode == self.select_mode or self.current_mode == self.mask_mode:
            self.current_mode = self.attach_mode
            self.setCursor(Qt.ArrowCursor)
        self.update()
    def highlight_selected_strand(self, index):
        """Highlight the selected strand."""
        if index is not None and 0 <= index < len(self.strands):
            self.selected_strand = self.strands[index]
            self.selected_strand_index = index
        else:
            self.selected_strand = None
            self.selected_strand_index = None
        self.update()  # Trigger a repaint to show the highlight


    def force_redraw(self):
        """Force a complete redraw of the canvas."""
        pass
        self.update()
        QTimer.singleShot(0, self.update)  # Schedule another update on the next event loop

    def set_group_layer_manager(self, group_layer_manager):
        self.group_layer_manager = group_layer_manager
        pass
        pass

    def move_group(self, group_name, total_dx, total_dy):
        print(
            f"[CANVAS MOVE] move_group called: "
            f"group={group_name!r}, dx={total_dx}, dy={total_dy}"
        )

        # Initialize original positions if not already initialized
        if not hasattr(self, 'original_positions_initialized') or not self.original_positions_initialized:
            print(f"[CANVAS MOVE]   originals not initialized for {group_name!r}; initializing now")
            self.initialize_original_positions(group_name)
            self.original_positions_initialized = True

        group_data = self._resolve_group_strands(group_name)
        if not group_data:
            print(f"[CANVAS MOVE]   no group_data resolved for move_group {group_name!r}")
            return

        updated_strands = set()
        group_layers = group_data['layers']
        print(
            f"[CANVAS MOVE]   group_data for {group_name!r}: "
            f"layers={group_layers}"
        )

        for layer_name in group_layers:
            strand = self.find_strand_by_name(layer_name)
            if strand:
                self.update_attached_strands_recursively(strand, total_dx, total_dy, updated_strands, group_layers)

        # Move all group strands
        for layer_name in group_layers:
            strand = self.find_strand_by_name(layer_name)
            if strand:
                self.move_entire_strand(strand, total_dx, total_dy)
                updated_strands.add(strand)

        self.update()
        print(f"[CANVAS MOVE] move_group complete for {group_name!r}")

    def update_attached_strands_recursively(self, strand, dx, dy, updated_strands, group_layers):
        """
        Recursively update all attached strands that need to be included in the movement.
        """
        for attached_strand in strand.attached_strands:
            if attached_strand not in updated_strands:
                # Check if the attached strand should be included in the group movement
                if attached_strand.layer_name not in group_layers:
                    # Include the attached strand in the group movement
                    self.move_entire_strand(attached_strand, dx, dy)
                    updated_strands.add(attached_strand)
                    pass
                # Recursively update attached strands of the attached strand
                self.update_attached_strands_recursively(attached_strand, dx, dy, updated_strands, group_layers)

    def move_entire_strand(self, strand, dx, dy):
        # Initialize original positions if they are not already initialized
        if not hasattr(strand, 'original_start'):
            strand.original_start = QPointF(strand.start)
            strand.original_end = QPointF(strand.end)

        # Use the original positions
        new_start = QPointF(strand.original_start.x() + dx, strand.original_start.y() + dy)
        new_end = QPointF(strand.original_end.x() + dx, strand.original_end.y() + dy)

        # Update positions
        strand.start = new_start
        strand.end = new_end

        strand.update_shape()
        if hasattr(strand, 'update_side_line'):
            strand.update_side_line()
        pass
        
        # Update related masked strands if this strand is part of any masks
        for i, other_strand in enumerate(self.strands):
            # Check if this is a masked strand by looking for masked strand attributes
            if (hasattr(other_strand, 'first_selected_strand') and 
                hasattr(other_strand, 'second_selected_strand')):
                # Check if our strand is part of this masked strand
                if (other_strand.first_selected_strand == strand or 
                    other_strand.second_selected_strand == strand):
                    pass
                    # Force shadow update which will transform custom masks
                    if hasattr(other_strand, 'force_shadow_update'):
                        other_strand.force_shadow_update()

    def move_strand_and_update(self, strand, dx, dy, updated_strands):
        if not hasattr(strand, 'original_start'):
            strand.original_start = QPointF(strand.start)
            strand.original_end = QPointF(strand.end)

        # Calculate new positions based on original positions
        new_start = QPointF(strand.original_start.x() + dx, strand.original_start.y() + dy)
        new_end = QPointF(strand.original_end.x() + dx, strand.original_end.y() + dy)

        # Update positions
        strand.start = new_start
        strand.end = new_end

        strand.update_shape()
        if hasattr(strand, 'update_side_line'):
            strand.update_side_line()
        updated_strands.add(strand)
        pass

    def points_are_close(self, point1, point2, tolerance=5.0):
        """Check if two points are within a certain tolerance."""
        return (abs(point1.x() - point2.x()) <= tolerance and
                abs(point1.y() - point2.y()) <= tolerance)

    def update(self):
        self._picture_changed()
        if getattr(self, "_painting_in_progress", False):
            # Never mutate attachment state from inside an active paint. Just queue
            # a normal async redraw and let the current frame finish first.
            super().update()
            return
        # Skip update_attachment_statuses if we're in the middle of attaching, moving, during undo/redo, or during deletion
        if hasattr(self, 'current_mode') and (
            (hasattr(self.current_mode, 'is_attaching') and self.current_mode.is_attaching) or
            (hasattr(self.current_mode, 'is_moving') and self.current_mode.is_moving)
        ):
            # Don't update attachment statuses while attaching or moving
            super().update()
        elif hasattr(self, '_suppress_attachment_updates') and self._suppress_attachment_updates:
            # Don't update attachment statuses during undo/redo operations
            super().update()
        elif hasattr(self, '_suppress_attachment_updates_during_deletion') and self._suppress_attachment_updates_during_deletion:
            # Don't update attachment statuses during deletion to preserve _deletion_freed_ends
            super().update()
        elif hasattr(self, 'layer_state_manager') and self.layer_state_manager and hasattr(self.layer_state_manager, 'movement_in_progress') and self.layer_state_manager.movement_in_progress:
            # Don't update attachment statuses during LayerStateManager movement operations
            super().update()
        else:
            self.update_attachment_statuses()
            super().update()

    def repaint(self, *args):
        self._picture_changed()
        if getattr(self, "_painting_in_progress", False):
            # Fall back to an async update when a paint is already active so we
            # do not recurse into paintEvent.
            super().update()
            return
        super().repaint(*args)

    def update_attachment_statuses(self):
        """Update attachment statuses and has_circles states of all strands."""
        # Add logging to track when this is called during deletion
        if hasattr(self, '_suppress_attachment_updates_during_deletion') and self._suppress_attachment_updates_during_deletion:
            pass
            return
        
        if not hasattr(self, 'layer_state_manager') or not self.layer_state_manager:
            return
        
        # Prevent recursion in this function
        if hasattr(self, '_updating_attachment_statuses'):
            return
        self._updating_attachment_statuses = True

        try:
            connections = self.layer_state_manager.getConnections()
            # Limit logging to prevent recursion issues
            if hasattr(self, '_logging_attachment_status'):
                return  # Prevent recursive logging
            self._logging_attachment_status = True
            # Reduced high-frequency logging for performance
        # logging.info(f"update_attachment_statuses: Current connections from layer_state_manager: {connections}")
            delattr(self, '_logging_attachment_status')
        except Exception as e:
            pass
            delattr(self, '_updating_attachment_statuses')
            return
        
        # PRE-PRESERVATION: Apply knot_freed_ends and deletion_freed_ends before any geometric checks
        for strand in self.strands:
            # Apply knot freed ends (permanent)
            if hasattr(strand, 'knot_freed_ends') and strand.knot_freed_ends:
                for freed_end in strand.knot_freed_ends:
                    if freed_end == 'start':
                        strand.has_circles[0] = False
                    elif freed_end == 'end':
                        strand.has_circles[1] = False
            
            # Apply deletion freed ends (temporary - only during deletion)
            if hasattr(strand, '_deletion_freed_ends') and strand._deletion_freed_ends:
                pass
                pass
                for freed_end in strand._deletion_freed_ends:
                    if freed_end == 'start':
                        strand.has_circles[0] = False
                        pass
                    elif freed_end == 'end':
                        strand.has_circles[1] = False
                        pass
                pass

        # Group strands by their prefix (e.g., "1_" or "2_")
        strand_groups = {}
        for strand in self.strands:
            if isinstance(strand, MaskedStrand):
                continue
            # Get prefix (everything before the underscore)
            prefix = strand.layer_name.split('_')[0]
            if prefix not in strand_groups:
                strand_groups[prefix] = []
            strand_groups[prefix].append(strand)

        # Skip detailed logging to prevent recursion
        if not hasattr(self, '_logging_attachment_status_detailed'):
            self._logging_attachment_status_detailed = True
            # Reduced high-frequency logging for performance
        # logging.info(f"update_attachment_statuses: Current strands in groups: {[(prefix, [s.layer_name for s in strands]) for prefix, strands in strand_groups.items()]}")
            delattr(self, '_logging_attachment_status_detailed')

        # Second pass: Update based on connections from layer_state_manager
        for prefix, strands_in_group in strand_groups.items():
            for strand in strands_in_group:
                # Skip detailed strand logging to prevent recursion
                pass
                
                # Get connections for this strand from layer_state_manager
                # Format: [start_connection(end_point), end_connection(end_point)]
                strand_connections = connections.get(strand.layer_name, ['null', 'null'])
                
                # Ensure we have exactly 2 elements
                if len(strand_connections) != 2:
                    strand_connections = ['null', 'null']
                
                # Check if any connections are stale (strand no longer exists)
                valid_connections = ['null', 'null']
                for idx, connection_str in enumerate(strand_connections):
                    # Parse the connection string to extract strand name
                    # Format is either 'null' or 'strand_name(end_point)'
                    if connection_str == 'null':
                        valid_connections[idx] = 'null'
                        continue
                    
                    # Extract strand name from 'strand_name(end_point)' format
                    if '(' in connection_str and ')' in connection_str:
                        connected_layer_name = connection_str.split('(')[0]
                    else:
                        # Invalid format, treat as null
                        valid_connections[idx] = 'null'
                        continue
                    
                    # Find the connected strand in the same group
                    connected_strand = next(
                        (s for s in strands_in_group if s.layer_name == connected_layer_name), 
                        None
                    )
                    
                    if connected_strand:
                        valid_connections[idx] = connection_str  # Keep the original format
                    else:
                        valid_connections[idx] = 'null'  # Strand no longer exists
                
                # If we found stale connections, clean them up
                if valid_connections != strand_connections:
                    if hasattr(self, 'layer_state_manager') and self.layer_state_manager:
                        # Force recalculation of connections
                        self.layer_state_manager.save_current_state()
                
                # Now process only valid connections
                for connection_str in valid_connections:
                    # Parse the connection string to extract strand name
                    if '(' in connection_str and ')' in connection_str:
                        connected_layer_name = connection_str.split('(')[0]
                    else:
                        connected_layer_name = connection_str
                    
                    # Find the connected strand in the same group
                    connected_strand = next(
                        (s for s in strands_in_group if s.layer_name == connected_layer_name), 
                        None
                    )
                    
                    if connected_strand:
                        # Skip proximity detection if in move mode with "drag only affected strand" enabled
                        if (not (hasattr(self, 'current_mode') and isinstance(self.current_mode, MoveMode) and 
                                getattr(self.current_mode, 'draw_only_affected_strand', False))):
                            # Check start point connections
                            if self.points_are_close(strand.start, connected_strand.start) or \
                               self.points_are_close(strand.start, connected_strand.end):
                                strand.start_attached = True
                                # Check if this end was freed from a knot or deletion and should stay False
                                if (hasattr(strand, 'knot_freed_ends') and 'start' in strand.knot_freed_ends) or \
                                   (hasattr(strand, '_deletion_freed_ends') and 'start' in strand._deletion_freed_ends):
                                    # Don't override - freed_ends takes priority
                                    pass
                                elif hasattr(strand, 'knot_freed_ends') and 'start' not in strand.knot_freed_ends:
                                    strand.has_circles[0] = True
                                # Don't override has_circles if knot cleanup was just applied or this end was cleaned
                                elif not hasattr(strand, '_knot_cleanup_applied') and \
                                   not (hasattr(strand, '_cleaned_knot_ends') and 'start' in strand._cleaned_knot_ends):
                                    strand.has_circles[0] = True
                                else:
                                    # If this end was cleaned up from a knot, keep it False
                                    if hasattr(strand, '_cleaned_knot_ends') and 'start' in strand._cleaned_knot_ends:
                                        strand.has_circles[0] = False

                            # Check end point connections
                            if self.points_are_close(strand.end, connected_strand.start) or \
                               self.points_are_close(strand.end, connected_strand.end):
                                strand.end_attached = True
                                # Check if this end was freed from a knot or deletion and should stay False
                                if (hasattr(strand, 'knot_freed_ends') and 'end' in strand.knot_freed_ends) or \
                                   (hasattr(strand, '_deletion_freed_ends') and 'end' in strand._deletion_freed_ends):
                                    # Don't override - freed_ends takes priority
                                    pass
                                elif hasattr(strand, 'knot_freed_ends') and 'end' not in strand.knot_freed_ends:
                                    strand.has_circles[1] = True
                                # Don't override has_circles if knot cleanup was just applied or this end was cleaned
                                elif not hasattr(strand, '_knot_cleanup_applied') and \
                                   not (hasattr(strand, '_cleaned_knot_ends') and 'end' in strand._cleaned_knot_ends):
                                    strand.has_circles[1] = True
                                else:
                                    # If this end was cleaned up from a knot, keep it False
                                    if hasattr(strand, '_cleaned_knot_ends') and 'end' in strand._cleaned_knot_ends:
                                        strand.has_circles[1] = False

        # --- NEW: Re-apply manual circle visibility overrides (recursive for attached strands) ---
        def _apply_manual_circle_overrides(s):
            if hasattr(s, 'manual_circle_visibility') and isinstance(s.manual_circle_visibility, (list, tuple)):
                for idx in range(min(len(s.has_circles), len(s.manual_circle_visibility))):
                    override = s.manual_circle_visibility[idx]
                    if override is not None and s.has_circles[idx] != override:
                        s.has_circles[idx] = override

            # Recurse into any attached strands
            if hasattr(s, 'attached_strands') and s.attached_strands:
                for child in s.attached_strands:
                    _apply_manual_circle_overrides(child)

        for strand in self.strands:
            _apply_manual_circle_overrides(strand)
        # --- END NEW ---

        # Clear temporary knot cleanup flag after processing
        # But keep the _cleaned_knot_ends attribute to prevent re-connection
        for strand in self.strands:
            if hasattr(strand, '_knot_cleanup_applied'):
                delattr(strand, '_knot_cleanup_applied')
            # Note: We intentionally keep _cleaned_knot_ends to prevent geometry-based reconnection

        # FINAL PRESERVATION: Re-apply freed_ends one final time to override any geometric overrides
        for strand in self.strands:
            # Apply knot freed ends (permanent)
            if hasattr(strand, 'knot_freed_ends') and strand.knot_freed_ends:
                for freed_end in strand.knot_freed_ends:
                    if freed_end == 'start':
                        strand.has_circles[0] = False
                    elif freed_end == 'end':
                        strand.has_circles[1] = False
            
            # Apply deletion freed ends (temporary)
            if hasattr(strand, '_deletion_freed_ends') and strand._deletion_freed_ends:
                pass
                pass
                for freed_end in strand._deletion_freed_ends:
                    if freed_end == 'start':
                        strand.has_circles[0] = False
                        pass
                    elif freed_end == 'end':
                        strand.has_circles[1] = False
                        pass
                pass
                # Don't clear _deletion_freed_ends here - it will be cleared in remove_strand after all updates
                # delattr(strand, '_deletion_freed_ends')
                # logging.info(f"  Cleared _deletion_freed_ends for {strand.layer_name}")

        
        # update_attachment_statuses completed
        delattr(self, '_updating_attachment_statuses')

    def set_layer_state_manager(self, layer_state_manager):
        self.layer_state_manager = layer_state_manager
        # Connect any necessary signals here

    def refresh_geometry_based_attachments(self):
        """
        Placeholder method to refresh attachments based on geometry.
        Currently calls update_attachment_statuses.
        """
        # Refreshing geometry-based attachments (calling update_attachment_statuses)
        self.update_attachment_statuses()

    def update_non_group_attached_strands(self, strand, dx, dy, updated_strands, group_layers):
        attached_strands = self.find_attached_strands(strand)
        for attached_strand in attached_strands:
            if attached_strand not in updated_strands and attached_strand.layer_name not in group_layers:
                # **Move the entire attached strand**
                self.move_strand_and_update(attached_strand, dx, dy, updated_strands)
                updated_strands.add(attached_strand)
                pass
                # Recursively update strands attached to this attached strand
                self.update_non_group_attached_strands(attached_strand, dx, dy, updated_strands, group_layers)

    def move_strand_and_update(self, strand, dx, dy, updated_strands):

        if not hasattr(strand, 'original_start'):
            strand.original_start = QPointF(strand.start)
            strand.original_end = QPointF(strand.end)
            strand.original_control_point1 = QPointF(strand.control_point1)
            strand.original_control_point2 = QPointF(strand.control_point2)

        # Calculate new positions based on original positions
        new_start = QPointF(strand.original_start.x() + dx, strand.original_start.y() + dy)
        new_end = QPointF(strand.original_end.x() + dx, strand.original_end.y() + dy)
        new_control_point1 = QPointF(strand.original_control_point1.x() + dx, strand.original_control_point1.y() + dy)
        new_control_point2 = QPointF(strand.original_control_point2.x() + dx, strand.original_control_point2.y() + dy)

        # Only update if the position has actually changed
        if (strand.start != new_start or strand.end != new_end or 
            strand.control_point1 != new_control_point1 or strand.control_point2 != new_control_point2):
            
            strand.start = new_start
            strand.end = new_end
            strand.control_point1 = new_control_point1
            strand.control_point2 = new_control_point2

            strand.update_shape()
            if hasattr(strand, 'update_side_line'):
                strand.update_side_line()
            updated_strands.add(strand)
            pass
        else:
            pass

    def update_attached_point(self, attached_strand, moved_strand, dx, dy):
        if not hasattr(attached_strand, 'original_start'):
            attached_strand.original_start = QPointF(attached_strand.start)
            attached_strand.original_end = QPointF(attached_strand.end)
            attached_strand.original_control_point1 = QPointF(attached_strand.control_point1)
            attached_strand.original_control_point2 = QPointF(attached_strand.control_point2)

        if attached_strand.start == moved_strand.start or attached_strand.start == moved_strand.end:
            attached_strand.start = QPointF(attached_strand.original_start.x() + dx, attached_strand.original_start.y() + dy)
            attached_strand.control_point1 = QPointF(attached_strand.original_control_point1.x() + dx, 
                                            attached_strand.original_control_point1.y() + dy)
        if attached_strand.end == moved_strand.start or attached_strand.end == moved_strand.end:
            attached_strand.end = QPointF(attached_strand.original_end.x() + dx, attached_strand.original_end.y() + dy)
            attached_strand.control_point2 = QPointF(attached_strand.original_control_point2.x() + dx, 
                                            attached_strand.original_control_point2.y() + dy)
        
        attached_strand.update_shape()
        if hasattr(attached_strand, 'update_side_line'):
            attached_strand.update_side_line()
        pass




    def set_grid_size(self, grid_size):
        """Set the grid size and refresh the canvas."""
        self.grid_size = grid_size
        self.update()  # Refresh the canvas to reflect the new grid size

    def find_strand_by_name(self, layer_name):
        for strand in self.strands:
            if strand.layer_name == layer_name:
                return strand
        return None


    def apply_group_rotation(self, group_name):
        group_data = self.groups.get(group_name) or self._resolve_group_strands(group_name)
        if group_data:
            for strand in group_data.get('strands', []):
                strand.update_shape()
                if hasattr(strand, 'update_side_line'):
                    strand.update_side_line()
            self.update()


    def update_language_code(self, language_code):
        self.language_code = language_code
        if self.angle_adjust_mode:
            self.angle_adjust_mode.language_code = language_code

    def update_strand_angle(self, strand_name, new_angle):
        """
        Update the angle of a strand to a new specified angle.

        Args:
            strand_name (str): The name of the strand to update.
            new_angle (float): The new angle in degrees.
        """
        strand = self.find_strand_by_name(strand_name)
        if strand:
            # Calculate the current angle
            old_angle = self.calculate_angle(strand)
            angle_diff = radians(new_angle - old_angle)
            
            dx = strand.end.x() - strand.start.x()
            dy = strand.end.y() - strand.start.y()
            length = (dx**2 + dy**2)**0.5
            
            # Calculate new end point based on new angle
            new_dx = length * cos(radians(new_angle))
            new_dy = length * sin(radians(new_angle))
            
            # Update the end point
            strand.end.setX(strand.start.x() + new_dx)
            strand.end.setY(strand.start.y() + new_dy)
            
            # Update the strand's shape
            strand.update_shape()
            if hasattr(strand, 'update_side_line'):
                strand.update_side_line()
            
            # **Add these lines to update original positions**
            strand.original_start = QPointF(strand.start)
            strand.original_end = QPointF(strand.end)
            if hasattr(strand, 'control_point1'):
                strand.original_control_point1 = QPointF(strand.control_point1)
            if hasattr(strand, 'control_point2'):
                strand.original_control_point2 = QPointF(strand.control_point2)
            
            self.update()  # Trigger a repaint of the canvas

    def calculate_angle(self, strand):
        dx = strand.end.x() - strand.start.x()
        dy = strand.end.y() - strand.start.y()
        return degrees(atan2(dy, dx))

    def delete_masked_layer(self, masked_strand):
        if isinstance(masked_strand, MaskedStrand) and masked_strand in self.strands:
            pass
            
            # Remove the masked strand from the strands list
            self.strands.remove(masked_strand)
            
            # Get the index of the masked strand in the layer panel
            index = next((i for i, button in enumerate(self.layer_panel.layer_buttons) 
                        if button.text() == masked_strand.layer_name), None)
            
            # Update the layer panel
            if index is not None and self.layer_panel:
                self.layer_panel.remove_layer_button(index)
            
            # Clear selection if the deleted masked strand was selected
            if self.selected_strand == masked_strand:
                self.clear_selection()

            # The weave changed: drop auto overrides this mask justified.
            from auto_shadow import recompute_auto_shadow_overrides
            recompute_auto_shadow_overrides(self)

            # Force a redraw of the canvas
            self.update()
            
            pass
            return True
        else:
            pass
            return False
    def find_control_point_at_position(self, pos):
        """
        Find a control point at the given position.
        
        Args:
            pos (QPointF): The position to check for a control point.
            
        Returns:
            (strand, point_type): The strand and the type of point ('control_point1' or 'control_point2')
                                  or None if no control point is found.
        """
        tolerance = 15  # Slightly larger than the visual size of control points
        
        if not self.show_control_points:
            return None, None
            
        for strand in self.strands:
            if isinstance(strand, MaskedStrand):
                continue
                
            if strand.control_point1 and strand.control_point2:
                # Check distance from pos to control_point1
                distance_to_cp1 = math.hypot(
                    pos.x() - strand.control_point1.x(), 
                    pos.y() - strand.control_point1.y()
                )
                if distance_to_cp1 <= tolerance:
                    return strand, 'control_point1'
                    
                # Check distance from pos to control_point2
                distance_to_cp2 = math.hypot(
                    pos.x() - strand.control_point2.x(), 
                    pos.y() - strand.control_point2.y()
                )
                if distance_to_cp2 <= tolerance:
                    return strand, 'control_point2'
                
                # Check for center control point if enabled
                if self.enable_third_control_point:
                    distance_to_center = math.hypot(
                        pos.x() - strand.control_point_center.x(),
                        pos.y() - strand.control_point_center.y()
                    )
                    if distance_to_center <= tolerance:
                        return strand, 'control_point_center'
                
        return None, None

    def get_control_point_rectangle(self, strand):
        """
        Get the rectangle around the control point for hit detection.

        Args:
            strand (Strand): The strand whose control point to get.

        Returns:
            QRectF: The rectangle around the control point.
        """
        size = 10  # Adjust as needed
        center = strand.control_point
        return QRectF(center.x() - size / 2, center.y() - size / 2, size, size)

    def handle_control_point_selection(self, pos):
        """
        Handle selection of a control point at the given position.

        Args:
            pos (QPointF): The position where the user clicked.

        Returns:
            bool: True if a control point was selected, False otherwise.
        """
        strand, control_point_type = self.find_control_point_at_position(pos)
        if strand and control_point_type:
            # Select the strand and store the control point type
            self.selected_strand = strand
            self.selected_point = control_point_type
            self.update()
            return True
        return False

    def rectangles_overlap(self, rect1, rect2):
        """Check if two QRectF objects overlap."""
        return rect1.intersects(rect2)

        # Add these new methods
    def enter_mask_edit_mode(self, strand_index):
        """Enter mask editing mode for the specified masked strand."""
        if 0 <= strand_index < len(self.strands):
            strand = self.strands[strand_index]
            if isinstance(strand, MaskedStrand):
                self.mask_edit_mode = True
                self.editing_masked_strand = strand
                self.mask_edit_path = strand.get_mask_path()
                self.setCursor(Qt.CrossCursor)
                self.erase_start_pos = None
                self.current_erase_rect = None
                self.setFocus()  # Explicitly set focus when entering mask edit mode
                pass
                self.update()

    def exit_mask_edit_mode(self):
        """Exit mask editing mode."""
        if self.mask_edit_mode:
            self.mask_edit_mode = False
            self.editing_masked_strand = None
            self.mask_edit_path = None
            self.erase_start_pos = None
            self.current_erase_rect = None
            self.setCursor(Qt.ArrowCursor)
            # Undo / redo were held while editing (UndoRedoManager.undo)
            manager = getattr(self, 'undo_redo_manager', None)
            if manager is not None and hasattr(manager, '_update_button_states'):
                manager._update_button_states()

            # Get the parent window directly through the stored reference
            if hasattr(self, 'parent_window'):
                self.parent_window.exit_mask_edit_mode()
            if self.pan_mode:
                self.setCursor(Qt.OpenHandCursor)
            
            # Emit signal to notify layer panel
            self.mask_edit_exited.emit()
            
            self.update()

    def set_highlighted_shadow(self, casting_layer, receiving_layer):
        """Set which shadow should be highlighted for preview."""
        self.highlighted_shadow_casting = casting_layer
        self.highlighted_shadow_receiving = receiving_layer
        self.update()

    def set_visible_shadow_path(self, casting_layer, receiving_layer):
        """Set which shadow path should be visualized (single-shadow legacy mode)."""
        self.visible_shadow_casting = casting_layer
        self.visible_shadow_receiving = receiving_layer
        self.update()

    def add_visible_shadow_path(self, casting_layer, receiving_layer):
        """Add a shadow path to the set of visible shadow paths."""
        self.visible_shadow_paths.add((casting_layer, receiving_layer))
        self.update()

    def remove_visible_shadow_path(self, casting_layer, receiving_layer):
        """Remove a shadow path from the set of visible shadow paths."""
        self.visible_shadow_paths.discard((casting_layer, receiving_layer))
        self.update()

    def clear_visible_shadow_paths(self):
        """Clear all visible shadow paths."""
        self.visible_shadow_paths.clear()
        self.visible_shadow_casting = None
        self.visible_shadow_receiving = None
        self.update()

    def reset_mask(self, strand_index):
        """Reset the custom mask (and deletion rectangles) of the masked strand at the given index.

        This is invoked by LayerPanel and other UI components. It safely exits any
        active mask-edit mode that targets the same strand, calls the underlying
        MaskedStrand.reset_mask(), forces a canvas redraw, and records the action
        in the undo/redo manager if present.
        """
        pass
        if not (0 <= strand_index < len(self.strands)):
            pass
            return

        strand = self.strands[strand_index]
        if not isinstance(strand, MaskedStrand):
            pass
            return

        # If we are currently editing this mask, exit edit mode first
        pass
        if self.mask_edit_mode and self.editing_masked_strand is strand:
            pass
            self.exit_mask_edit_mode()

        # --- NEW: Ensure any open context menus are closed before proceeding ---
        pass
        from PyQt5.QtWidgets import QApplication, QMenu
        # Close the currently active popup, if any
        active_popup = QApplication.activePopupWidget()
        if active_popup:
            active_popup.close()
            pass

        # Additionally close ANY stray QMenu instances that might still be
        # visible (sometimes nested or secondary menus can remain)
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QMenu) and widget.isVisible():
                widget.close()
                pass
        pass
        # --- END NEW ---

        # Perform the reset on the MaskedStrand itself
        try:
            strand.reset_mask()
        except Exception as e:
            pass
            return

        # Request a repaint
        pass
        self.update()

        # Persist in undo/redo history if available
        if hasattr(self, 'undo_redo_manager') and self.undo_redo_manager:
            # Force immediate save to capture this state change
            self.undo_redo_manager._last_save_time = 0
            self.undo_redo_manager.save_state(
                action='strand.reset_mask', source='menu',
                targets=[getattr(strand, 'layer_name', None)])
            pass

        pass
        pass
