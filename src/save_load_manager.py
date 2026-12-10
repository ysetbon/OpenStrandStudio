import copy
import json
from PyQt5.QtCore import QPointF, Qt, QTimer
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import QWidget, QHBoxLayout
from strand import Strand
from attached_strand import AttachedStrand
from masked_strand import MaskedStrand, four_corner_boxes
from end_style import serialize_end_styles, deserialize_end_styles
from strand_style import (serialize_style as serialize_strand_style, deserialize_style as deserialize_strand_style,
                          serialize_project_style, apply_project_style, PROJECT_STATE_KEY as STRAND_STYLE_KEY)
from project_settings import PROJECT_SETTINGS_KEY
import sys


# CollapsibleGroupWidget import removed — GroupPanel now uses QTreeWidget items

# Custom JSON encoder to handle circular references
class SafeJSONEncoder(json.JSONEncoder):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._visited = set()
        
    def encode(self, o):
        self._visited.clear()
        return super().encode(o)
        
    def default(self, obj):
        # Check if we've already visited this object
        obj_id = id(obj)
        if obj_id in self._visited:
            # Return a placeholder for circular reference
            return f"<circular reference to {type(obj).__name__}>"
        self._visited.add(obj_id)
        
        # Handle QPointF
        if hasattr(obj, 'x') and hasattr(obj, 'y') and callable(obj.x) and callable(obj.y):
            return {"x": obj.x(), "y": obj.y()}
        
        # Handle QColor
        if hasattr(obj, 'red') and hasattr(obj, 'green') and hasattr(obj, 'blue') and hasattr(obj, 'alpha'):
            return {"r": obj.red(), "g": obj.green(), "b": obj.blue(), "a": obj.alpha()}
            
        # For other objects, try to return their dict representation
        if hasattr(obj, '__dict__'):
            # Filter out non-serializable attributes
            filtered_dict = {}
            excluded_attrs = {'parent', '_parent', 'canvas', 'layer_panel', 'undo_redo_manager'}
            for key, value in obj.__dict__.items():
                if key not in excluded_attrs:
                    try:
                        # Test if the value is JSON serializable
                        json.dumps(value, cls=SafeJSONEncoder)
                        filtered_dict[key] = value
                    except:
                        # Skip non-serializable values
                        pass
            return filtered_dict
            
        return super().default(obj)



def deserialize_point(data):
    if data is None:
        return None
    return QPointF(data["x"], data["y"])

def serialize_color(color):
    if isinstance(color, QColor):
        return {"r": color.red(), "g": color.green(), "b": color.blue(), "a": color.alpha()}
    elif isinstance(color, int):  # Handle Qt.GlobalColor enums
        qcolor = QColor(color)
        return {"r": qcolor.red(), "g": qcolor.green(), "b": qcolor.blue(), "a": qcolor.alpha()}
    elif isinstance(color, dict) and all(k in color for k in ['r','g','b','a']):
        return color
    else:
        # Default to black color
        return {"r": 0, "g": 0, "b": 0, "a": 255}

def deserialize_color(data):
    """Deserialize a color from saved data."""
    if not isinstance(data, dict) or not all(k in data for k in ['r','g','b','a']):
        return QColor(0, 0, 0, 255)
    
    color = QColor(data["r"], data["g"], data["b"], data["a"])
    return color


def restore_attached_strand_geometry_state(strand, data):
    """Restore saved angle/length state for attached strands after geometry is loaded."""
    if not isinstance(strand, AttachedStrand):
        return

    if data.get("angle") is not None:
        strand.angle = data["angle"]

    if data.get("length") is not None:
        strand.length = data["length"]
    elif hasattr(strand, 'update_angle_length_from_geometry'):
        strand.update_angle_length_from_geometry()

def serialize_point(point):
    """Serialize a point to a dictionary format."""
    # Handle None case
    if point is None:
        return None
    # If point is already a dictionary with x,y keys, return it as is
    if isinstance(point, dict) and 'x' in point and 'y' in point:
        return point
    # Otherwise assume it's a QPointF and convert it
    return {"x": point.x(), "y": point.y()}

def serialize_strand(strand, canvas, index=None):
    # Create a copy of the strand's __dict__ but exclude non-serializable attributes
    excluded_attrs = {'parent', '_parent', 'canvas', 'layer_panel', 'undo_redo_manager'}
    
    # Debug logging
    
    data = {
        "type": type(strand).__name__,
        "index": index,
        "start": serialize_point(strand.start),
        "end": serialize_point(strand.end),
        "width": strand.width,
        "color": serialize_color(strand.color),
        "stroke_color": serialize_color(strand.stroke_color),
        "stroke_width": strand.stroke_width,
        "width_in_grid_units": getattr(strand, 'width_in_grid_units', None),
        "elliptical_end_caps": getattr(strand, 'elliptical_end_caps', False),
        "has_circles": strand.has_circles,
        "layer_name": strand.layer_name,
        "set_number": strand.set_number,
        "is_first_strand": getattr(strand, 'is_first_strand', False),
        "is_start_side": getattr(strand, 'is_start_side', True),
        "start_line_visible": getattr(strand, 'start_line_visible', True),
        "end_line_visible": getattr(strand, 'end_line_visible', True),
        # Stylized free ends (None per end = classic look)
        "end_styles": serialize_end_styles(strand),
        "is_hidden": getattr(strand, 'is_hidden', False),
        # NEW: Extension & Arrow visibility flags
        "start_extension_visible": getattr(strand, 'start_extension_visible', False),
        "end_extension_visible": getattr(strand, 'end_extension_visible', False),
        "start_arrow_visible": getattr(strand, 'start_arrow_visible', False),
        "end_arrow_visible": getattr(strand, 'end_arrow_visible', False),
        "full_arrow_visible": getattr(strand, 'full_arrow_visible', False),
        "shadow_only": getattr(strand, 'shadow_only', False),
        "hide_shadow": getattr(strand, 'hide_shadow', False),
        "closed_connections": getattr(strand, 'closed_connections', [False, False]),
        # Arrow customization properties
        "arrow_color": serialize_color(getattr(strand, 'arrow_color', None)) if hasattr(strand, 'arrow_color') and strand.arrow_color else None,
        "arrow_transparency": getattr(strand, 'arrow_transparency', 100),
        "arrow_texture": getattr(strand, 'arrow_texture', 'none'),
        "arrow_shaft_style": getattr(strand, 'arrow_shaft_style', 'solid'),
        "arrow_head_visible": getattr(strand, 'arrow_head_visible', True),
        "arrow_casts_shadow": getattr(strand, 'arrow_casts_shadow', False),
    }
    
    # Strand Style: only written when the strand (or mask) has its own record,
    # so files that do not use it stay as they were.
    own_style = serialize_strand_style(getattr(strand, 'strand_style', None))
    if own_style is not None:
        data["strand_style"] = own_style

    # Save knot connections - we need to save the layer names instead of strand references
    if hasattr(strand, 'knot_connections') and strand.knot_connections:
        knot_connections_data = {}
        for end_type, connection_info in strand.knot_connections.items():
            connected_strand = connection_info['connected_strand']
            if hasattr(connected_strand, 'layer_name'):
                knot_connections_data[end_type] = {
                    'connected_strand_name': connected_strand.layer_name,
                    'connected_end': connection_info['connected_end'],
                    'is_closing_strand': connection_info.get('is_closing_strand', False)
                }
        data["knot_connections"] = knot_connections_data
    else:
        data["knot_connections"] = {}

    # Only save circle_stroke_color if it exists
    if hasattr(strand, 'circle_stroke_color'):
        data["circle_stroke_color"] = serialize_color(strand.circle_stroke_color)
    else:
        data["circle_stroke_color"] = None
    
    # Save start and end circle stroke colors separately (for closed knot transparency)
    if hasattr(strand, 'start_circle_stroke_color'):
        data["start_circle_stroke_color"] = serialize_color(strand.start_circle_stroke_color)
    else:
        data["start_circle_stroke_color"] = None
        
    if hasattr(strand, 'end_circle_stroke_color'):
        data["end_circle_stroke_color"] = serialize_color(strand.end_circle_stroke_color)
    else:
        data["end_circle_stroke_color"] = None

    # Add attached_to information for AttachedStrands
    if isinstance(strand, AttachedStrand):
        # First try to get parent directly from the strand
        connected_to = None
        if hasattr(strand, 'parent') and strand.parent and hasattr(strand.parent, 'layer_name'):
            connected_to = strand.parent.layer_name
        else:
            # Fallback: Get the connections from LayerStateManager
            layer_name = strand.layer_name
            # Find the parent by looking at who this strand is connected to
            if hasattr(canvas, 'layer_state_manager'):
                connections = canvas.layer_state_manager.getConnections()
                # In the new format, connections are stored as [start_connection, end_connection]
                # We need to find which strand has this attached strand in its connections
                for parent_name, conn_list in connections.items():
                    if isinstance(conn_list, list) and len(conn_list) == 2:
                        # Check both start and end connections
                        for conn in conn_list:
                            if conn and conn != 'null' and layer_name in conn:
                                connected_to = parent_name
                                break
                    if connected_to:
                        break
                        
        data["attached_to"] = connected_to

        # Add attachment_side for AttachedStrands
        if hasattr(strand, 'attachment_side'):
            data["attachment_side"] = strand.attachment_side
        else:
            # Fallback or default if attribute doesn't exist (should exist based on constructor)
            data["attachment_side"] = 0 # Default to start side if missing, though this indicates an issue
        
        # Store angle and length for AttachedStrands
        if hasattr(strand, 'angle'):
            data["angle"] = strand.angle
        if hasattr(strand, 'length'):
            data["length"] = strand.length

    if hasattr(strand, 'control_point1') and hasattr(strand, 'control_point2'):
        data["control_points"] = [
            serialize_point(strand.control_point1),
            serialize_point(strand.control_point2)
        ]
        # Add control_point_center if it exists
        if hasattr(strand, 'control_point_center'):
            data["control_point_center"] = serialize_point(strand.control_point_center)
            data["control_point_center_locked"] = getattr(strand, 'control_point_center_locked', False)
        
        # Add bias control (small control points) if it exists
        if hasattr(strand, 'bias_control') and strand.bias_control:
            data["bias_control"] = {
                "triangle_bias": strand.bias_control.triangle_bias,
                "circle_bias": strand.bias_control.circle_bias,
                "triangle_position": serialize_point(strand.bias_control.triangle_position) if strand.bias_control.triangle_position else None,
                "circle_position": serialize_point(strand.bias_control.circle_position) if strand.bias_control.circle_position else None
            }
        
        # Save triangle_has_moved flag to determine control point visibility
        if hasattr(strand, 'triangle_has_moved'):
            data["triangle_has_moved"] = strand.triangle_has_moved

        # Save end control point visibility flags
        if hasattr(strand, 'control_point2_shown'):
            data["control_point2_shown"] = strand.control_point2_shown
        if hasattr(strand, 'control_point2_activated'):
            data["control_point2_activated"] = strand.control_point2_activated

    if isinstance(strand, MaskedStrand):
        # Save deletion rectangles directly without offset
        # They are already in absolute coordinates relative to the canvas
        deletion_rects = getattr(strand, 'deletion_rectangles', [])
        
        # A copy: a saved state (undo, a tab, the agent) is a snapshot, and
        # must not change when the mask is erased afterwards
        data["deletion_rectangles"] = copy.deepcopy(deletion_rects)
        
        # Ensure we persist the current center point so that deletion rectangles remain
        # at the correct absolute coordinates after re-loading.  MaskedStrand does not
        # have control points, but the load logic expects a "control_point_center"
        # field to recreate its base/edited centre and to keep the
        # `using_absolute_coords` workflow intact.
        # Save the edited_center_point (which reflects movement) instead of base_center_point
        if hasattr(strand, 'edited_center_point') and strand.edited_center_point is not None:
            data["control_point_center"] = serialize_point(strand.edited_center_point)
        elif hasattr(strand, 'base_center_point') and strand.base_center_point is not None:
            data["control_point_center"] = serialize_point(strand.base_center_point)

    # --- NEW: Save manual circle visibility overrides ---
    if hasattr(strand, 'manual_circle_visibility'):
        data["manual_circle_visibility"] = strand.manual_circle_visibility

    return data

def serialize_project_state(strands, groups, canvas):
    """Build the in-memory project-state dict (the same structure save_strands
    writes to disk) without touching the filesystem.

    This is shared by save_strands (file path) and the tabs feature, which keeps
    each tab's project state in memory.
    """
    selected_strand_name = canvas.selected_strand.layer_name if canvas.selected_strand else None

    # Get locked layers from layer panel if available
    locked_layers = set()
    lock_mode = False
    if hasattr(canvas, 'layer_panel') and canvas.layer_panel:
        if hasattr(canvas.layer_panel, 'locked_layers'):
            locked_layers = canvas.layer_panel.locked_layers.copy()
        else:
            pass
        if hasattr(canvas.layer_panel, 'lock_mode'):
            lock_mode = canvas.layer_panel.lock_mode
        else:
            pass
    else:
        pass

    # Levels (storeys in the layer stack). Files with no levels stay exactly
    # as they always were: the keys below are only written once one exists.
    level_count = int(getattr(canvas, 'level_count', 0) or 0)

    # Serialize strands with better error handling
    serialized_strands = []
    for i, strand in enumerate(strands):
        try:
            serialized = serialize_strand(strand, canvas, i)
            if level_count > 0 and not isinstance(strand, MaskedStrand):
                serialized["level"] = strand_level(strand, level_count)
            elif level_count > 0 and mask_own_level(strand) is not None:
                serialized["level"] = mask_own_level(strand)  # raised on the Masks tab
            serialized_strands.append(serialized)
        except Exception as e:
            # Skip this strand if it can't be serialized
            continue

    shadow_overrides = {}
    if hasattr(canvas, 'layer_state_manager') and getattr(canvas, 'layer_state_manager', None):
        shadow_overrides = getattr(canvas.layer_state_manager, 'layer_state', {}).get('shadow_overrides', {})

    # Persist the canonical fill color for each set independently from the
    # individual strand colors. This matters when one layer has a layer-only
    # color override: future attachments must still inherit the set color after
    # save/load or undo/redo.
    active_set_numbers = {
        getattr(strand, 'set_number', None)
        for strand in strands
        if not isinstance(strand, MaskedStrand)
    }
    active_set_numbers.discard(None)

    canonical_set_colors = {}
    for source in (
        getattr(canvas, 'strand_colors', {}),
        getattr(getattr(canvas, 'layer_panel', None), 'set_colors', {}),
    ):
        for set_number, color in source.items():
            try:
                normalized_set_number = int(set_number)
            except (TypeError, ValueError):
                continue
            # Do not persist colors for deleted sets. Stale entries used to make
            # the next new strand skip set numbers or inherit another project's
            # color after an empty-workspace transition.
            if normalized_set_number in active_set_numbers:
                canonical_set_colors.setdefault(
                    str(normalized_set_number),
                    serialize_color(color),
                )

    # Defensive fallback for imported/legacy in-memory projects whose map is
    # absent or only partially populated. Prefer each set's main (_1) strand.
    regular_strands = [
        strand for strand in strands if not isinstance(strand, MaskedStrand)
    ]
    regular_strands.sort(
        key=lambda strand: (
            0 if str(getattr(strand, 'layer_name', '')).endswith('_1') else 1
        )
    )
    for strand in regular_strands:
        set_number = getattr(strand, 'set_number', None)
        if set_number is not None:
            canonical_set_colors.setdefault(
                str(set_number),
                serialize_color(strand.color),
            )

    data = {
        "strands": serialized_strands,
        "groups": serialize_groups(groups),
        "strand_colors": canonical_set_colors,
        "selected_strand_name": selected_strand_name,  # Add selected strand name
        "locked_layers": list(locked_layers),  # Add locked layers information
        "lock_mode": lock_mode,  # Add lock mode state
        "shadow_enabled": getattr(canvas, 'shadow_enabled', True),  # Add shadow button state
        "show_control_points": getattr(canvas, 'show_control_points', False),  # Add control points button state
        "shadow_overrides": shadow_overrides,  # Add shadow override settings
    }
    project_style = serialize_project_style(canvas)
    if project_style is not None:
        data[STRAND_STYLE_KEY] = project_style  # the project's Strand Style switch and default
    if level_count > 0:
        data["level_count"] = level_count  # Levels above the ground, empty ones included
        level_colors = {str(level): value
                        for level, value in (getattr(canvas, 'level_colors', None) or {}).items()
                        if isinstance(level, int) and 0 <= level <= level_count and isinstance(value, str)}
        if level_colors:
            data["level_colors"] = level_colors  # only the levels given a colour of their own
    return data


def save_strands(strands, groups, filename, canvas, project_settings=None):
    data = serialize_project_state(strands, groups, canvas)
    if project_settings is not None:
        data[PROJECT_SETTINGS_KEY] = project_settings  # project files only, never undo states

    try:
        with open(filename, 'w') as f:
            json.dump(data, f, indent=2, cls=SafeJSONEncoder)
    except Exception as e:
        # Try to save with no indentation as a fallback
        try:
            with open(filename, 'w') as f:
                json.dump(data, f, cls=SafeJSONEncoder)
        except Exception as e2:
            raise

def deserialize_strand(data, canvas, strand_dict=None, parent_strand=None):
    """Deserialize a strand from saved data."""
    try:
        start = deserialize_point(data["start"])
        end = deserialize_point(data["end"])
        width = data["width"]
        color = deserialize_color(data["color"])
        stroke_color = deserialize_color(data["stroke_color"])
        stroke_width = data["stroke_width"]
        set_number = data.get("set_number")
        layer_name = data.get("layer_name", "")
        strand_type = data.get("type", "Strand")

        strand = None

        if strand_type == "Strand":
            strand = Strand(start, end, width, color, stroke_color, stroke_width, set_number, layer_name)
            if canvas and hasattr(canvas, 'highlight_color'):
                strand.highlight_color = QColor(canvas.highlight_color)
            if data.get("width_in_grid_units"):
                strand.width_in_grid_units = data["width_in_grid_units"]
            if data.get("elliptical_end_caps"):
                strand.elliptical_end_caps = True

        elif strand_type == "AttachedStrand":
            parent_layer_name = data.get("attached_to")
            if strand_dict is None:
                strand_dict = {}
            parent_strand = strand_dict.get(parent_layer_name)
            
            if parent_strand:
                # Retrieve attachment_side
                attachment_side = data.get("attachment_side", 0) # Default to 0 if missing
                strand = AttachedStrand(parent_strand, end, attachment_side)
                if canvas and hasattr(canvas, 'highlight_color'):
                    strand.highlight_color = QColor(canvas.highlight_color)

                # Set properties for the attached strand
                strand.end = end
                strand.width = width
                if data.get("width_in_grid_units"):
                    strand.width_in_grid_units = data["width_in_grid_units"]
                if data.get("elliptical_end_caps"):
                    strand.elliptical_end_caps = True
                strand.color = color
                strand.stroke_color = stroke_color
                strand.stroke_width = stroke_width
                strand.set_number = set_number
                strand.layer_name = layer_name
                restore_attached_strand_geometry_state(strand, data)
                
                # Don't manually update connections - let LayerStateManager handle it
                # The connections will be properly calculated when save_current_state() is called
                # based on the actual parent/child relationships and attachment_side values
                
                # Update the parent strand's position if needed
                update_parent_strand_position(parent_strand, strand)

                # Explicitly apply any circle_stroke_color from JSON so alpha=0 isn't lost:
                if "circle_stroke_color" in data and data["circle_stroke_color"] is not None:
                    raw_color = data["circle_stroke_color"]
                    loaded_color = deserialize_color(raw_color)
                    strand.circle_stroke_color = loaded_color
            else:
                return None
        
        elif strand_type == "MaskedStrand":
            parts = layer_name.split('_')
            if len(parts) >= 4:
                first_layer = f"{parts[0]}_{parts[1]}"
                second_layer = f"{parts[2]}_{parts[3]}"
                
                if strand_dict:
                    first_strand = strand_dict.get(first_layer)
                    second_strand = strand_dict.get(second_layer)
                    
                    if first_strand and second_strand:
                        strand = MaskedStrand(first_strand, second_strand)
                        strand.width = width
                        if data.get("width_in_grid_units"):
                            strand.width_in_grid_units = data["width_in_grid_units"]
                        strand.color = color
                        strand.stroke_color = stroke_color
                        strand.stroke_width = stroke_width
                        strand.layer_name = layer_name
                        strand.set_number = set_number
                        
                        # Initialize MaskedStrand-specific properties
                        strand._has_circles = [False, False]
                        strand.is_selected = False
                        strand.custom_mask_path = None
                        strand.deletion_rectangles = []
                        strand.base_center_point = None
                        strand.edited_center_point = None
                        strand._attached_strands = []
                        
                        # Update the mask path
                        if hasattr(strand, 'update_mask_path'):
                            strand.update_mask_path()
                        
                    else:
                        return None
            else:
                return None

        if strand is None:
            return None

        # Set common properties
        strand.has_circles = data.get("has_circles", [False, False])
        strand.is_start_side = data.get("is_start_side", True)
        strand.start_line_visible = data.get("start_line_visible", True)
        strand.end_line_visible = data.get("end_line_visible", True)
        strand.end_styles = deserialize_end_styles(data.get("end_styles"))
        strand.strand_style = deserialize_strand_style(data.get("strand_style"))
        strand.is_hidden = data.get("is_hidden", False)
        strand.shadow_only = data.get("shadow_only", False)
        strand.hide_shadow = data.get("hide_shadow", False)
        strand.closed_connections = data.get("closed_connections", [False, False])

        # NEW: Extension & Arrow visibility flags
        strand.start_extension_visible = data.get("start_extension_visible", False)
        strand.end_extension_visible = data.get("end_extension_visible", False)
        strand.start_arrow_visible = data.get("start_arrow_visible", False)
        strand.end_arrow_visible = data.get("end_arrow_visible", False)
        strand.full_arrow_visible = data.get("full_arrow_visible", False)

        # Restore arrow customization properties
        if data.get("arrow_color"):
            strand.arrow_color = deserialize_color(data["arrow_color"])
        else:
            strand.arrow_color = None
        strand.arrow_transparency = data.get("arrow_transparency", 100)
        strand.arrow_texture = data.get("arrow_texture", 'none')
        strand.arrow_shaft_style = data.get("arrow_shaft_style", 'solid')
        strand.arrow_head_visible = data.get("arrow_head_visible", True)
        strand.arrow_casts_shadow = data.get("arrow_casts_shadow", False)

        # Initialize knot connections - we'll restore the actual references later
        strand.knot_connections = {}
        # Store the raw knot connection data for later processing
        if "knot_connections" in data and data["knot_connections"]:
            strand._knot_connections_data = data["knot_connections"]
        else:
            strand._knot_connections_data = {}

        # Now handle control_points if present
        if "control_points" in data:
            control_points = data["control_points"]
            if control_points[0]:
                strand.control_point1 = deserialize_point(control_points[0])
            if control_points[1]:
                strand.control_point2 = deserialize_point(control_points[1])
            strand.update_control_points(reset_control_points=False)
        
        # Handle control_point_center if present
        if "control_point_center" in data:
            strand.control_point_center = deserialize_point(data["control_point_center"])
            # Also set the locked state if available
            if "control_point_center_locked" in data:
                strand.control_point_center_locked = data["control_point_center_locked"]
        
        # Restore or determine triangle_has_moved flag
        if "triangle_has_moved" in data:
            strand.triangle_has_moved = data["triangle_has_moved"]
        else:
            # If not saved, determine based on whether control_point1 is different from start
            if hasattr(strand, 'control_point1') and strand.control_point1 and hasattr(strand, 'start'):
                # Check if control_point1 (triangle) has moved from start position
                distance = ((strand.control_point1.x() - strand.start.x()) ** 2 +
                           (strand.control_point1.y() - strand.start.y()) ** 2) ** 0.5
                strand.triangle_has_moved = distance > 1.0  # More than 1 pixel away
            else:
                strand.triangle_has_moved = False

        # Restore end control point visibility flags
        if "control_point2_shown" in data:
            strand.control_point2_shown = data["control_point2_shown"]
        else:
            strand.control_point2_shown = False

        if "control_point2_activated" in data:
            strand.control_point2_activated = data["control_point2_activated"]
        else:
            strand.control_point2_activated = False
        
        # Handle bias control (small control points)
        # Import here to avoid circular dependency
        from curvature_bias_control import CurvatureBiasControl
        
        # Check if bias controls should be enabled
        if canvas and getattr(canvas, 'enable_curvature_bias_control', False):
            # Always create bias control for strands when the feature is enabled
            if not hasattr(strand, 'bias_control') or not strand.bias_control:
                strand.bias_control = CurvatureBiasControl(canvas)
            
            # If bias control data exists in the saved state, restore it
            if "bias_control" in data and data["bias_control"]:
                # Restore bias values
                strand.bias_control.triangle_bias = data["bias_control"].get("triangle_bias", 0.5)
                strand.bias_control.circle_bias = data["bias_control"].get("circle_bias", 0.5)
                
                # Restore positions if available
                if data["bias_control"].get("triangle_position"):
                    strand.bias_control.triangle_position = deserialize_point(data["bias_control"]["triangle_position"])
                else:
                    strand.bias_control.triangle_position = None
                    
                if data["bias_control"].get("circle_position"):
                    strand.bias_control.circle_position = deserialize_point(data["bias_control"]["circle_position"])
                else:
                    strand.bias_control.circle_position = None
            else:
                # No saved bias control data, reset to defaults
                strand.bias_control.triangle_bias = 0.5
                strand.bias_control.circle_bias = 0.5
                strand.bias_control.triangle_position = None
                strand.bias_control.circle_position = None
            
            # Always update positions based on the bias values
            strand.bias_control.update_positions_from_biases(strand)
            
            # Check if bias control points have been moved from their default positions
            if strand.bias_control.triangle_position:
                # Consider the bias triangle as "moved" only if its bias value deviates from neutral
                if hasattr(strand, 'bias_control') and canvas and getattr(canvas, 'enable_curvature_bias_control', False):
                    triangle_bias_delta = abs(strand.bias_control.triangle_bias - 0.5)
                    circle_bias_delta = abs(strand.bias_control.circle_bias - 0.5)
                    if triangle_bias_delta > 0.001 or circle_bias_delta > 0.001:
                        strand.triangle_has_moved = True
            
            # Update the strand's shape to reflect the bias changes
            if hasattr(strand, 'update_shape'):
                strand.update_shape()
            if hasattr(strand, 'update_side_line'):
                strand.update_side_line()
        elif hasattr(strand, 'bias_control'):
            # If bias controls are disabled but strand has them, remove them
            strand.bias_control = None

        # NEW: Circle stroke color logic similar to control_points
        if "circle_stroke_color" in data and data["circle_stroke_color"] is not None:
            raw_color = data["circle_stroke_color"]
            loaded_color = deserialize_color(raw_color)

            # Only actually set the property if we have something non-null
            strand.circle_stroke_color = loaded_color
            if loaded_color.alpha() == 0:
                pass
            else:
                pass

        else:
            # If the JSON did not contain circle_stroke_color, we do NOT overwrite with black
            pass
        
        # Load start and end circle stroke colors separately (for closed knot transparency)
        if "start_circle_stroke_color" in data and data["start_circle_stroke_color"] is not None:
            raw_color = data["start_circle_stroke_color"]
            loaded_color = deserialize_color(raw_color)
            strand.start_circle_stroke_color = loaded_color
            
        if "end_circle_stroke_color" in data and data["end_circle_stroke_color"] is not None:
            raw_color = data["end_circle_stroke_color"]
            loaded_color = deserialize_color(raw_color)
            strand.end_circle_stroke_color = loaded_color

        if strand_type == "MaskedStrand" and "deletion_rectangles" in data:
            # Set a flag to prevent automatic repositioning
            strand.skip_center_recalculation = True
            # Set a permanent flag that this strand uses absolute coordinates for deletion rectangles
            strand.using_absolute_coords = True
            
            # The deletion rectangles from JSON, each with its four corners.
            # New boxes: the state may be loaded again (undo, tabs)
            strand.deletion_rectangles = four_corner_boxes(data["deletion_rectangles"])
            
            # Set the control_point_center from JSON as the base_center_point to prevent transformations
            if "control_point_center" in data:
                strand.base_center_point = deserialize_point(data["control_point_center"])
                strand.edited_center_point = deserialize_point(data["control_point_center"])
            
            # DON'T call update_mask_path here, which would recalculate center points

            # Now that deletion rectangles and center points are set, update the visual mask path
            if hasattr(strand, 'update_mask_path'):
                strand.update_mask_path()

        # Skip update call for MaskedStrand during loading to prevent coordinate transformation
        # MaskedStrand has its own proper update logic in force_complete_update
        if hasattr(strand, 'update') and not isinstance(strand, MaskedStrand):
            strand.update(None, False)

        # Add verification logging after strand creation
        if hasattr(strand, 'circle_stroke_color'):
            final_color = strand.circle_stroke_color

        # --- NEW: Load manual circle visibility overrides ---
        if "manual_circle_visibility" in data:
            strand.manual_circle_visibility = data["manual_circle_visibility"]

        return strand

    except Exception as e:
        return None

def strand_level(strand, top_level=0):
    """The level a layer sits on (see keep_masks_on_top).

    A strand with no level yet (just created) lands on *top_level*, the
    highest level, because new strands are always put on top of the stack. A
    mask takes the higher level of its two strands, so it never paints over
    anything on a higher level; moving levels on the Masks tab can raise it
    higher still (see set_mask_level), never lower."""
    if isinstance(strand, MaskedStrand):
        base = mask_base_level(strand, top_level)
        own = mask_own_level(strand)
        return base if own is None else max(base, own)
    level = getattr(strand, 'level', None)
    return top_level if level is None else level


def mask_base_level(mask, top_level=0):
    """The lowest level a mask can sit on: the higher level of its two
    strands (below that, one of them would be drawn over it)."""
    # Read straight from the instance: MaskedStrand.__getattr__ looks
    # missing names up through these two, so getattr on a mask that
    # never had them recurses.
    own = getattr(mask, '__dict__', {})
    levels = [strand_level(part, top_level)
              for part in (own.get('first_selected_strand'), own.get('second_selected_strand'))
              if part is not None]
    return max(levels, default=0)


def mask_own_level(mask):
    """The level a mask was raised to on the Masks tab, or None when it just
    follows its two strands. (Read from the instance, not through
    MaskedStrand.__getattr__, which would hand back a strand's level.)"""
    level = getattr(mask, '__dict__', {}).get('level')
    return level if isinstance(level, int) and not isinstance(level, bool) else None


def set_mask_level(mask, level, top_level=0):
    """Put a mask on *level*, or as low as it can go (its strands' level)
    when *level* is lower. A mask on its strands' level keeps no level of
    its own, so it goes on following them."""
    if level is None or level <= mask_base_level(mask, top_level):
        mask.__dict__.pop('level', None)
    else:
        mask.__dict__['level'] = int(level)


def landing_level(canvas):
    """Where a new strand lands on *canvas*: the level whose block is
    selected in the layer panel, otherwise the top level."""
    top = int(getattr(canvas, 'level_count', 0) or 0)
    scope = getattr(canvas, 'level_scope', None)
    if not isinstance(scope, int):
        return top
    return scope if 0 <= scope <= top else top


def assign_levels(strands, top_level):
    """Put every strand that has no level yet on *top_level*."""
    for strand in strands:
        if not isinstance(strand, MaskedStrand) and getattr(strand, 'level', None) is None:
            strand.level = top_level


def keep_masks_on_top(strands, locked_layers=(), top_level=None):
    """Order strands by level, with each level's masks above its strands.

    A mask only says which of its two strands is on top where they cross;
    it works from anywhere above both of them, and stops working once one
    of them is drawn over it. Masks live in their own layer panel tab, so
    their place among the strands must not matter: strands keep their
    order, masks keep theirs, and the masks come after the strands of
    their level.

    A level is a storey in the stack (see the Level button). Everything on
    a higher level is drawn after everything on a lower one, masks of the
    lower level included, so a mask never paints over a strand that is on a
    higher level. With no levels (every layer on level 0) this is just
    "all strands, then all masks".

    *top_level* is where a strand with no level yet goes; None means the
    highest level the strands already have. Returns (strands,
    locked_layers) with the lock indices following their layers to the new
    positions."""
    if top_level is None:
        top_level = max((getattr(s, 'level', None) or 0 for s in strands
                         if not isinstance(s, MaskedStrand)), default=0)
    ordered = sorted(strands, key=lambda s: (strand_level(s, top_level), isinstance(s, MaskedStrand)))
    if all(a is b for a, b in zip(ordered, strands)):
        return list(strands), set(locked_layers)
    new_index = {id(s): i for i, s in enumerate(ordered)}
    remapped = {new_index[id(strands[i])] for i in locked_layers if 0 <= i < len(strands)}
    return ordered, remapped


def _with_masks_on_top(loaded):
    """load_strands_from_data's result with keep_masks_on_top applied."""
    strands, groups, selected_strand_name, locked_layers, *rest = loaded
    strands, locked_layers = keep_masks_on_top(strands, locked_layers)
    return (strands, groups, selected_strand_name, locked_layers, *rest)


def load_strands(filename, canvas):
    with open(filename, 'r') as f:
        data = json.load(f)
    return _with_masks_on_top(load_strands_from_data(data, canvas))


def load_strands_from_data(data, canvas):
    """Parse an already-loaded project-state dict into strands/groups/metadata.

    This is the body of load_strands split out so callers (e.g. the tabs feature)
    can apply an in-memory state dict without writing a temp file first.
    """
    selected_strand_name = data.get("selected_strand_name", None) # Get selected strand name

    # Initialize collections
    strands = [None] * len(data["strands"])  # Pre-allocate list with correct size
    strand_dict = {}
    masked_strands_data = []
    
    # First pass: Create all basic strands
    for strand_data in data["strands"]:
        if strand_data["type"] == "Strand":
            strand = deserialize_strand(strand_data, canvas)
            if strand:
                index = strand_data["index"]
                strands[index] = strand
                strand_dict[strand.layer_name] = strand
                strand.attached_strands = []  # Initialize attached_strands list
        elif strand_data["type"] == "MaskedStrand":
            masked_strands_data.append(strand_data)

    # Collect all attached strand data first to process order-independently
    attached_strands_data = [sd for sd in data["strands"] if sd["type"] == "AttachedStrand"]

    # Process attached strands until no progress can be made
    unresolved_count_prev = -1
    while attached_strands_data and unresolved_count_prev != len(attached_strands_data):
        unresolved_count_prev = len(attached_strands_data)
        remaining = []
        for strand_data in attached_strands_data:
            parent_layer_name = strand_data["attached_to"]
            parent_strand = strand_dict.get(parent_layer_name)

            if parent_strand is None:
                # Parent not created yet – postpone
                remaining.append(strand_data)
                continue

            # Parent exists – we can create this attached strand
            start = deserialize_point(strand_data["start"])
            end = deserialize_point(strand_data["end"])
            # Retrieve attachment_side
            attachment_side = strand_data.get("attachment_side", 0) # Default to 0 if missing
            strand = AttachedStrand(parent_strand, end, attachment_side)
            if canvas and hasattr(canvas, 'highlight_color'):
                strand.highlight_color = QColor(canvas.highlight_color)

            # Set all properties
            strand.start = start
            strand.end = end
            strand.width = strand_data["width"]
            if strand_data.get("width_in_grid_units"):
                strand.width_in_grid_units = strand_data["width_in_grid_units"]
            if strand_data.get("elliptical_end_caps"):
                strand.elliptical_end_caps = True
            strand.color = deserialize_color(strand_data["color"])
            strand.stroke_color = deserialize_color(strand_data["stroke_color"])
            strand.stroke_width = strand_data["stroke_width"]
            strand.layer_name = strand_data["layer_name"]
            strand.set_number = strand_data["set_number"]
            restore_attached_strand_geometry_state(strand, strand_data)
            strand.has_circles = strand_data["has_circles"]
            strand.is_start_side = strand_data["is_start_side"]
            strand.is_hidden = strand_data.get("is_hidden", False)
            strand.shadow_only = strand_data.get("shadow_only", False)
            strand.hide_shadow = strand_data.get("hide_shadow", False)
            strand.closed_connections = strand_data.get("closed_connections", [False, False])

            # Visibility flags
            strand.start_line_visible = strand_data.get("start_line_visible", True)
            strand.end_line_visible = strand_data.get("end_line_visible", True)
            strand.end_styles = deserialize_end_styles(strand_data.get("end_styles"))
            strand.strand_style = deserialize_strand_style(strand_data.get("strand_style"))

            # NEW: Extension & Arrow visibility flags
            strand.start_extension_visible = strand_data.get("start_extension_visible", False)
            strand.end_extension_visible = strand_data.get("end_extension_visible", False)
            strand.start_arrow_visible = strand_data.get("start_arrow_visible", False)
            strand.end_arrow_visible = strand_data.get("end_arrow_visible", False)
            strand.full_arrow_visible = strand_data.get("full_arrow_visible", False)

            # Circle stroke color
            if "circle_stroke_color" in strand_data and strand_data["circle_stroke_color"] is not None:
                raw_color = strand_data["circle_stroke_color"]
                strand.circle_stroke_color = deserialize_color(raw_color)

            # --- ADD: Load start/end circle stroke colors for AttachedStrand too ---
            if "start_circle_stroke_color" in strand_data and strand_data["start_circle_stroke_color"] is not None:
                strand.start_circle_stroke_color = deserialize_color(strand_data["start_circle_stroke_color"])
            if "end_circle_stroke_color" in strand_data and strand_data["end_circle_stroke_color"] is not None:
                strand.end_circle_stroke_color = deserialize_color(strand_data["end_circle_stroke_color"])
            # --- END ADD ---

            # --- NEW: Load manual circle visibility overrides ---
            if "manual_circle_visibility" in strand_data:
                strand.manual_circle_visibility = strand_data["manual_circle_visibility"]
            
            # Initialize knot connections - we'll restore the actual references later
            strand.knot_connections = {}
            # Store the raw knot connection data for later processing
            if "knot_connections" in strand_data and strand_data["knot_connections"]:
                strand._knot_connections_data = strand_data["knot_connections"]
            else:
                strand._knot_connections_data = {}

            # Add to collections
            index = strand_data["index"]
            if index < len(strands):
                strands[index] = strand
            else:
                # Expand list if necessary (shouldn't usually happen)
                strands.extend([None] * (index - len(strands) + 1))
                strands[index] = strand

            strand_dict[strand.layer_name] = strand
            parent_strand.attached_strands.append(strand)

            # Control points
            if "control_points" in strand_data and all(cp is not None for cp in strand_data["control_points"]):
                strand.control_point1 = deserialize_point(strand_data["control_points"][0])
                strand.control_point2 = deserialize_point(strand_data["control_points"][1])
                strand.update_control_points(reset_control_points=False)

            if "control_point_center" in strand_data:
                strand.control_point_center = deserialize_point(strand_data["control_point_center"])
                if "control_point_center_locked" in strand_data:
                    strand.control_point_center_locked = strand_data["control_point_center_locked"]
            
            # Restore or determine triangle_has_moved flag for AttachedStrand
            if "triangle_has_moved" in strand_data:
                strand.triangle_has_moved = strand_data["triangle_has_moved"]
            else:
                # If not saved, determine based on whether control_point1 is different from start
                if hasattr(strand, 'control_point1') and strand.control_point1 and hasattr(strand, 'start'):
                    # Check if control_point1 (triangle) has moved from start position
                    distance = ((strand.control_point1.x() - strand.start.x()) ** 2 +
                               (strand.control_point1.y() - strand.start.y()) ** 2) ** 0.5
                    strand.triangle_has_moved = distance > 1.0  # More than 1 pixel away
                else:
                    strand.triangle_has_moved = False

            # Restore end control point visibility flags for AttachedStrand
            if "control_point2_shown" in strand_data:
                strand.control_point2_shown = strand_data["control_point2_shown"]
            else:
                strand.control_point2_shown = False

            if "control_point2_activated" in strand_data:
                strand.control_point2_activated = strand_data["control_point2_activated"]
            else:
                strand.control_point2_activated = False
            
            # Handle bias control for AttachedStrand
            from curvature_bias_control import CurvatureBiasControl
            
            if canvas and getattr(canvas, 'enable_curvature_bias_control', False):
                # Always create bias control for strands when the feature is enabled
                if not hasattr(strand, 'bias_control') or not strand.bias_control:
                    strand.bias_control = CurvatureBiasControl(canvas)
                
                # If bias control data exists in the saved state, restore it
                if "bias_control" in strand_data and strand_data["bias_control"]:
                    strand.bias_control.triangle_bias = strand_data["bias_control"].get("triangle_bias", 0.5)
                    strand.bias_control.circle_bias = strand_data["bias_control"].get("circle_bias", 0.5)
                    
                    if strand_data["bias_control"].get("triangle_position"):
                        strand.bias_control.triangle_position = deserialize_point(strand_data["bias_control"]["triangle_position"])
                    else:
                        strand.bias_control.triangle_position = None
                        
                    if strand_data["bias_control"].get("circle_position"):
                        strand.bias_control.circle_position = deserialize_point(strand_data["bias_control"]["circle_position"])
                    else:
                        strand.bias_control.circle_position = None
                else:
                    # No saved bias control data, reset to defaults
                    strand.bias_control.triangle_bias = 0.5
                    strand.bias_control.circle_bias = 0.5
                    strand.bias_control.triangle_position = None
                    strand.bias_control.circle_position = None
                
                # Always update positions based on the bias values
                strand.bias_control.update_positions_from_biases(strand)
                
                # Check if bias control points have been moved from their default positions
                if strand.bias_control.triangle_position:
                    # Consider the bias triangle as "moved" only if its bias value deviates from neutral
                    if hasattr(strand, 'bias_control') and canvas and getattr(canvas, 'enable_curvature_bias_control', False):
                        triangle_bias_delta = abs(strand.bias_control.triangle_bias - 0.5)
                        circle_bias_delta = abs(strand.bias_control.circle_bias - 0.5)
                        if triangle_bias_delta > 0.001 or circle_bias_delta > 0.001:
                            strand.triangle_has_moved = True
                
                # Update the strand's shape to reflect the bias changes
                if hasattr(strand, 'update_shape'):
                    strand.update_shape()
                if hasattr(strand, 'update_side_line'):
                    strand.update_side_line()
            elif hasattr(strand, 'bias_control'):
                # If bias controls are disabled but strand has them, remove them
                strand.bias_control = None

            # Layer state manager connections
            if hasattr(canvas, 'layer_state_manager'):
                canvas.layer_state_manager.connect_layers(parent_layer_name, strand.layer_name)

        attached_strands_data = remaining

    if attached_strands_data:
        # Still unresolved attached strands – log warning
        unresolved_names = [sd["layer_name"] for sd in attached_strands_data]

    # Third pass: Create masked strands
    for masked_data in masked_strands_data:
        parts = masked_data["layer_name"].split('_')
        if len(parts) >= 4:
            first_layer = f"{parts[0]}_{parts[1]}"
            second_layer = f"{parts[2]}_{parts[3]}"
            
            first_strand = strand_dict.get(first_layer)
            second_strand = strand_dict.get(second_layer)
            
            if first_strand and second_strand:
                strand = MaskedStrand(first_strand, second_strand)
                # Set all properties exactly as in saved data
                strand.start = deserialize_point(masked_data["start"])
                strand.end = deserialize_point(masked_data["end"])
                strand.width = masked_data["width"]
                if masked_data.get("width_in_grid_units"):
                    strand.width_in_grid_units = masked_data["width_in_grid_units"]
                strand.color = deserialize_color(masked_data["color"])
                strand.stroke_color = deserialize_color(masked_data["stroke_color"])
                strand.stroke_width = masked_data["stroke_width"]
                strand.layer_name = masked_data["layer_name"]
                strand.set_number = masked_data["set_number"]
                strand.has_circles = masked_data["has_circles"]
                strand.is_start_side = masked_data["is_start_side"]
                strand.is_hidden = masked_data.get("is_hidden", False)
                strand.shadow_only = masked_data.get("shadow_only", False)
                strand.hide_shadow = masked_data.get("hide_shadow", False)
                strand.closed_connections = masked_data.get("closed_connections", [False, False])
                
                # Load visibility flags
                strand.start_line_visible = masked_data.get("start_line_visible", True)
                strand.end_line_visible = masked_data.get("end_line_visible", True)
                strand.end_styles = deserialize_end_styles(masked_data.get("end_styles"))
                strand.strand_style = deserialize_strand_style(masked_data.get("strand_style"))
                
                # NEW: Extension & Arrow visibility flags
                strand.start_extension_visible = masked_data.get("start_extension_visible", False)
                strand.end_extension_visible = masked_data.get("end_extension_visible", False)
                strand.start_arrow_visible = masked_data.get("start_arrow_visible", False)
                strand.end_arrow_visible = masked_data.get("end_arrow_visible", False)
                strand.full_arrow_visible = masked_data.get("full_arrow_visible", False)
                
                if "deletion_rectangles" in masked_data:
                    # Set a flag to prevent automatic repositioning
                    strand.skip_center_recalculation = True
                    # Set a permanent flag that this strand uses absolute coordinates for deletion rectangles
                    strand.using_absolute_coords = True
                    
                    # The deletion rectangles from JSON, each with its four corners.
                    # New boxes: the state may be loaded again (undo, tabs)
                    strand.deletion_rectangles = four_corner_boxes(masked_data["deletion_rectangles"])
                    
                    # Set the control_point_center from JSON as the base_center_point to prevent transformations
                    if "control_point_center" in masked_data:
                        strand.base_center_point = deserialize_point(masked_data["control_point_center"])
                        strand.edited_center_point = deserialize_point(masked_data["control_point_center"])
                    
                    # DON'T call update_mask_path here, which would recalculate center points

                    # Now that deletion rectangles and center points are set, update the visual mask path
                    if hasattr(strand, 'update_mask_path'):
                        strand.update_mask_path()

                # --- NEW: Load manual circle visibility overrides ---
                if "manual_circle_visibility" in masked_data:
                    strand.manual_circle_visibility = masked_data["manual_circle_visibility"]
                
                # Initialize knot connections - we'll restore the actual references later
                strand.knot_connections = {}
                # Store the raw knot connection data for later processing
                if "knot_connections" in masked_data and masked_data["knot_connections"]:
                    strand._knot_connections_data = masked_data["knot_connections"]
                else:
                    strand._knot_connections_data = {}

                index = masked_data["index"]
                strands[index] = strand
                strand_dict[strand.layer_name] = strand

    # Remove any None values (shouldn't be any if indexes are correct)
    strands = [s for s in strands if s is not None]

    # Levels: a file with none puts every strand on level 0, the ground.
    # (A mask follows its two strands unless it was raised on the Masks tab.)
    saved_levels = {d.get("layer_name"): d.get("level") for d in data.get("strands", []) if isinstance(d, dict)}
    highest_level = 0
    for strand in strands:
        if isinstance(strand, MaskedStrand):
            continue
        level = saved_levels.get(strand.layer_name)
        strand.level = level if isinstance(level, int) and level > 0 else 0
        highest_level = max(highest_level, strand.level)
    for strand in strands:
        if isinstance(strand, MaskedStrand):
            level = saved_levels.get(strand.layer_name)
            set_mask_level(strand, level if isinstance(level, int) and level > 0 else None)
            highest_level = max(highest_level, mask_own_level(strand) or 0)
    try:
        saved_count = int(data.get("level_count", 0) or 0)
    except (TypeError, ValueError):
        saved_count = 0
    canvas.level_count = max(saved_count, highest_level)
    # The project's Strand Style switch and default (older files: off)
    apply_project_style(canvas, data.get(STRAND_STYLE_KEY))
    level_colors = {}
    saved_colors = data.get("level_colors") or {}
    if isinstance(saved_colors, dict):
        for key, value in saved_colors.items():
            try:
                level = int(key)
            except (TypeError, ValueError):
                continue
            if 0 <= level <= canvas.level_count and isinstance(value, str):
                level_colors[level] = value
    canvas.level_colors = level_colors

    # Fourth pass: Validate has_circles based on actual attached strands
    for strand in strands:
        if hasattr(strand, 'has_circles') and isinstance(strand.has_circles, list) and len(strand.has_circles) == 2:
            # For AttachedStrand instances, always keep the starting circle (at attachment point)
            if isinstance(strand, AttachedStrand):
                # AttachedStrand should always have has_circles[0] = True (at attachment point)
                # Only validate the end circle
                end_has_attachment = False
                
                # Check if there are attached strands at the end
                if hasattr(strand, 'attached_strands'):
                    for attached in strand.attached_strands:
                        if attached.start == strand.end and getattr(attached, 'attachment_side', 0) == 1:
                            end_has_attachment = True
                
                manual_override = getattr(strand, 'manual_circle_visibility', [None, None])

                # Attached strands normally keep the circle at their attachment
                # point, but an explicit layer-menu choice must survive reload.
                if manual_override[0] is None:
                    strand.has_circles[0] = True
                else:
                    strand.has_circles[0] = manual_override[0]

                # Update end circle based on attachments, unless manually overridden
                if manual_override[1] is None: # No manual override for end circle
                    strand.has_circles[1] = end_has_attachment
                else: # Manual override exists, respect it
                    strand.has_circles[1] = manual_override[1]
            else:
                # For regular Strand instances, validate both circles
                # Reset has_circles array
                start_has_attachment = False
                end_has_attachment = False
                
                # For each strand, check if there are actual attached strands at each end
                if hasattr(strand, 'attached_strands'):
                    for attached in strand.attached_strands:
                        # Determine if attached to start or end
                        # Check attachment_side to be sure
                        if attached.start == strand.start and getattr(attached, 'attachment_side', 0) == 0:
                            start_has_attachment = True
                        elif attached.start == strand.end and getattr(attached, 'attachment_side', 0) == 1:
                            end_has_attachment = True
                
                # Update has_circles to reflect actual attached strands, *unless* manually overridden
                manual_override = getattr(strand, 'manual_circle_visibility', [None, None])
                if manual_override[0] is None: # No manual override for start circle
                    strand.has_circles[0] = start_has_attachment
                else: # Manual override exists, respect it
                    strand.has_circles[0] = manual_override[0]

                if manual_override[1] is None: # No manual override for end circle
                    strand.has_circles[1] = end_has_attachment
                else: # Manual override exists, respect it
                    strand.has_circles[1] = manual_override[1]
            
            # Call update_attachable to refresh the attachable property
            if hasattr(strand, 'update_attachable'):
                strand.update_attachable()
                
    
    # Apply loaded strands to canvas
    canvas.strands = strands
    
    # Set the canvas property for each strand to ensure shadows work correctly
    for strand in strands:
        strand.canvas = canvas
        # Ensure shadow color is set
        if hasattr(canvas, 'default_shadow_color') and canvas.default_shadow_color:
            strand.shadow_color = QColor(canvas.default_shadow_color)
        # Explicitly enable shadow drawing for this strand
        strand.should_draw_shadow = True

        # Apply current canvas curve settings to loaded strands
        if hasattr(canvas, 'control_point_base_fraction'):
            strand.control_point_base_fraction = canvas.control_point_base_fraction
        if hasattr(canvas, 'distance_multiplier'):
            strand.distance_multiplier = canvas.distance_multiplier
        if hasattr(canvas, 'curve_response_exponent'):
            strand.curve_response_exponent = canvas.curve_response_exponent
        
        # Special handling for MaskedStrand shadows
        if isinstance(strand, MaskedStrand):
            # Ensure the mask path is updated
            if hasattr(strand, 'update_mask_path'):
                strand.update_mask_path()
            # Force complete update for masked strands
            if hasattr(strand, 'force_complete_update'):
                try:
                    strand.force_complete_update()
                except Exception as e:
                    pass
            
            # Clear the absolute coords flag so the strand can be moved after loading
            if hasattr(strand, 'using_absolute_coords'):
                strand.using_absolute_coords = False
            
        # For AttachedStrand, ensure parent-child shadow relationships
        elif isinstance(strand, AttachedStrand):
            # Make sure parent shadow properties are inherited
            if hasattr(strand, 'parent') and strand.parent:
                if hasattr(strand.parent, 'shadow_color'):
                    strand.shadow_color = QColor(strand.parent.shadow_color)
            
    
    # Update UI (unless suppressed for undo/redo)
    if hasattr(canvas, 'layer_panel') and not getattr(canvas, '_suppress_layer_panel_refresh', False):
        canvas.layer_panel.refresh()
    elif getattr(canvas, '_suppress_layer_panel_refresh', False):
        pass
    
    # Restore shadow state from loaded data
    shadow_enabled = data.get("shadow_enabled", True)  # Default to True if not in saved data
    if hasattr(canvas, 'shadow_enabled'):
        canvas.shadow_enabled = shadow_enabled
    
    # Make sure layer ordering is properly set for shadow calculations
    if hasattr(canvas, 'layer_state_manager'):
        # Get all layer names
        layer_names = [strand.layer_name for strand in strands if hasattr(strand, 'layer_name')]
        # Update layer state order directly
        if hasattr(canvas.layer_state_manager, 'layer_state'):
            canvas.layer_state_manager.layer_state['order'] = layer_names
    
    # Force a complete redraw of the canvas to ensure shadows are rendered
    canvas.update()
    if not getattr(canvas, '_suppress_repaint', False):
        QTimer.singleShot(0, canvas.update)
    elif getattr(canvas, '_suppress_repaint', False):
        pass

    # Fifth pass: Restore knot connections now that all strands are loaded
    for strand in strands:
        if hasattr(strand, '_knot_connections_data') and strand._knot_connections_data:
            for end_type, connection_data in strand._knot_connections_data.items():
                connected_strand_name = connection_data['connected_strand_name']
                connected_end = connection_data['connected_end']
                is_closing_strand = connection_data.get('is_closing_strand', False)
                
                # Find the connected strand
                connected_strand = strand_dict.get(connected_strand_name)
                if connected_strand:
                    # Restore the knot connection
                    strand.knot_connections[end_type] = {
                        'connected_strand': connected_strand,
                        'connected_end': connected_end,
                        'is_closing_strand': is_closing_strand
                    }
                else:
                    pass
            
            # Clean up the temporary data
            delattr(strand, '_knot_connections_data')
        
        # Ensure strand has knot_connections attribute even if empty
        if not hasattr(strand, 'knot_connections'):
            strand.knot_connections = {}

    _restore_canonical_set_colors(data, canvas, strands)

    locked_layers = set(data.get("locked_layers", []))  # Get locked layers from saved data
    lock_mode = data.get("lock_mode", False)  # Get lock mode from saved data
    shadow_enabled = data.get("shadow_enabled", True)  # Get shadow button state from saved data
    show_control_points = data.get("show_control_points", False)  # Get control points button state from saved data
    shadow_overrides = data.get("shadow_overrides", {})  # Get shadow override settings from saved data
    return strands, data.get("groups", {}), selected_strand_name, locked_layers, lock_mode, shadow_enabled, show_control_points, shadow_overrides # Return selected strand name, locked layers, lock mode, button states, and shadow overrides


def _restore_canonical_set_colors(data, canvas, strands):
    """Restore set-level fill colors, with inference for legacy save files."""
    restored = {}
    raw_colors = data.get("strand_colors")
    regular_strands = [s for s in strands if not isinstance(s, MaskedStrand)]
    active_set_numbers = {
        getattr(strand, 'set_number', None) for strand in regular_strands
    }
    active_set_numbers.discard(None)

    if isinstance(raw_colors, dict):
        for raw_set_number, raw_color in raw_colors.items():
            try:
                set_number = int(raw_set_number)
                if set_number in active_set_numbers:
                    restored[set_number] = deserialize_color(raw_color)
            except (TypeError, ValueError):
                continue

    # Older files have no map, and malformed/partial files may omit individual
    # active sets. Fill every missing entry from the main strand so loading
    # always leaves one canonical color per real set.
    regular_strands.sort(
        key=lambda s: 0 if str(getattr(s, 'layer_name', '')).endswith('_1') else 1
    )
    for strand in regular_strands:
        set_number = getattr(strand, 'set_number', None)
        if set_number is not None and set_number not in restored:
            restored[set_number] = QColor(strand.color)

    canvas.strand_colors = {
        set_number: QColor(color) for set_number, color in restored.items()
    }
    layer_panel = getattr(canvas, 'layer_panel', None)
    if layer_panel is not None:
        layer_panel.set_colors = {
            set_number: QColor(color) for set_number, color in restored.items()
        }


def apply_project_state(canvas, state):
    """Apply an in-memory project-state dict to the canvas without a temp file.

    Mirrors the snapshot branch of MainWindow.load_project: clears the canvas,
    parses the dict, applies strands/groups, and returns the loaded metadata so
    the caller can sync button states. Used by the tabs feature when restoring a
    tab that only has a project_state snapshot (no undo/redo history payload).
    """
    strands, groups, selected_strand_name, locked_layers, lock_mode, \
        shadow_enabled, show_control_points, shadow_overrides = _with_masks_on_top(
            load_strands_from_data(state, canvas))

    # Clear existing canvas state
    canvas.strands = []
    canvas.groups = {}

    # Set canvas shadow state BEFORE applying loaded strands
    canvas.shadow_enabled = shadow_enabled

    # Clear the group panel's visual elements and internal state for a clean reload
    if hasattr(canvas, 'group_layer_manager') and hasattr(canvas.group_layer_manager, 'group_panel'):
        group_panel = canvas.group_layer_manager.group_panel
        group_panel.clear_all()
        group_panel.groups_loaded_from_json = False

    apply_loaded_strands(canvas, strands, groups, shadow_overrides)

    canvas.show_control_points = show_control_points
    for strand in canvas.strands:
        strand.should_draw_shadow = shadow_enabled

    return {
        "selected_strand_name": selected_strand_name,
        "locked_layers": locked_layers,
        "lock_mode": lock_mode,
        "shadow_enabled": shadow_enabled,
        "show_control_points": show_control_points,
        "shadow_overrides": shadow_overrides,
    }


def apply_loaded_strands(canvas, strands, groups, shadow_overrides=None):

    # Log the contents of strand_dict
    strand_dict = {strand.layer_name: strand for strand in strands}
    for layer_name, strand in strand_dict.items():
        pass

    # Apply strands to the canvas
    canvas.strands = strands
    
    # Set the canvas property for each strand to ensure shadows work correctly
    for strand in strands:
        strand.canvas = canvas
        # Ensure shadow color is set
        if hasattr(canvas, 'default_shadow_color') and canvas.default_shadow_color:
            strand.shadow_color = QColor(canvas.default_shadow_color)
        # Only enable shadow drawing if canvas has shadows enabled
        strand.should_draw_shadow = canvas.shadow_enabled if hasattr(canvas, 'shadow_enabled') else True

        # Apply current canvas curve settings to loaded strands
        if hasattr(canvas, 'control_point_base_fraction'):
            strand.control_point_base_fraction = canvas.control_point_base_fraction
        if hasattr(canvas, 'distance_multiplier'):
            strand.distance_multiplier = canvas.distance_multiplier
        if hasattr(canvas, 'curve_response_exponent'):
            strand.curve_response_exponent = canvas.curve_response_exponent
        
        # Special handling for MaskedStrand shadows
        if isinstance(strand, MaskedStrand):
            # Ensure the mask path is updated
            if hasattr(strand, 'update_mask_path'):
                strand.update_mask_path()
            # Force complete update for masked strands
            if hasattr(strand, 'force_complete_update'):
                try:
                    strand.force_complete_update()
                except Exception as e:
                    pass
            
        # For AttachedStrand, ensure parent-child shadow relationships
        elif isinstance(strand, AttachedStrand):
            # Make sure parent shadow properties are inherited
            if hasattr(strand, 'parent') and strand.parent:
                if hasattr(strand.parent, 'shadow_color'):
                    strand.shadow_color = QColor(strand.parent.shadow_color)
            

    # Update the LayerPanel with the loaded strands
    if hasattr(canvas, 'layer_panel'):
        # Update set_counts and track highest set number
        set_counts = {}
        highest_set = 0
        
        # Filter out masked strands and get set numbers from layer names
        for strand in strands:
            if not isinstance(strand, MaskedStrand):
                try:
                    # Extract set number from layer_name (format: "set_count")
                    set_num = int(strand.layer_name.split('_')[0])
                    set_counts[set_num] = set_counts.get(set_num, 0) + 1
                    highest_set = max(highest_set, set_num)
                except (ValueError, IndexError, AttributeError):
                    continue
        
        # Update layer panel's set_counts and current_set
        canvas.layer_panel.set_counts = set_counts
        canvas.layer_panel.current_set = highest_set + 1
        
        
        # Refresh the panel (unless suppressed for undo/redo)
        if not getattr(canvas, '_suppress_layer_panel_refresh', False):
            canvas.layer_panel.refresh()
        else:
            pass

    for group_name, group_info in groups.items():
        
        group_strands = []
        for layer_name in group_info["strands"]:
            strand = strand_dict.get(layer_name)
            if strand:
                group_strands.append(strand)
            else:
                pass

        if group_strands:
            # Convert main_strands from layer names back to strand objects
            main_strands_objects = set()
            main_strands_data = group_info.get("main_strands", [])
            for main_strand_name in main_strands_data:
                strand_obj = strand_dict.get(main_strand_name)
                if strand_obj:
                    main_strands_objects.add(strand_obj)
                else:
                    pass
            
            # Create the group using the standard method (this preserves existing groups)
            canvas.group_layer_manager.group_panel.create_group(group_name, group_strands)
            
            # Deserialize control_points properly
            deserialized_control_points = {}
            for layer_name, points in group_info.get("control_points", {}).items():
                deserialized_control_points[layer_name] = {
                    "control_point1": deserialize_point(points.get("control_point1")),
                    "control_point2": deserialize_point(points.get("control_point2")),
                    "control_point_center": deserialize_point(points.get("control_point_center")),
                    "control_point_center_locked": points.get("control_point_center_locked", False)
                }
            
            canvas.groups[group_name] = {
                "layers": group_info["layers"],
                "strands": group_strands,
                "main_strands": main_strands_objects,
                "control_points": deserialized_control_points
            }
        else:
            pass

    # After all groups are loaded, rebuild the tree view from canvas.groups
    if hasattr(canvas, 'group_layer_manager') and hasattr(canvas.group_layer_manager, 'group_panel'):
        canvas.group_layer_manager.group_panel.groups_loaded_from_json = True
        canvas.group_layer_manager.group_panel.sync_from_canvas()

    # Shadow state is handled by the caller (main_window.py) to respect loaded preferences

    # Make sure layer ordering is properly set for shadow calculations
    if hasattr(canvas, 'layer_state_manager'):
        # Get all layer names
        layer_names = [strand.layer_name for strand in strands if hasattr(strand, 'layer_name')]
        # Update layer state order directly
        if hasattr(canvas.layer_state_manager, 'layer_state'):
            canvas.layer_state_manager.layer_state['order'] = layer_names
            # Restore shadow overrides if provided
            if shadow_overrides is not None:
                canvas.layer_state_manager.layer_state['shadow_overrides'] = shadow_overrides

    if hasattr(canvas, 'update'):
        canvas.update()
        if not getattr(canvas, '_suppress_repaint', False):
            QTimer.singleShot(0, canvas.update)
        elif getattr(canvas, '_suppress_repaint', False):
            pass

def serialize_groups(groups):
    serialized_groups = {}

    for group_name, group_data in groups.items():
        
        # Handle regular strands list
        strands_list = []
        for strand in group_data.get("strands", []):
            # Handle both Strand objects and dictionaries
            if isinstance(strand, (Strand, AttachedStrand, MaskedStrand)):
                strands_list.append(strand.layer_name)
            elif isinstance(strand, dict) and "layer_name" in strand:
                strands_list.append(strand["layer_name"])
            elif isinstance(strand, str):  # Handle case where it's already a layer name
                strands_list.append(strand)
            else:
                continue

        # Handle main strands list similarly
        main_strands_list = []
        for strand in group_data.get("main_strands", []):
            if isinstance(strand, (Strand, AttachedStrand, MaskedStrand)):
                main_strands_list.append(strand.layer_name)
            elif isinstance(strand, str):
                main_strands_list.append(strand)
            else:
                continue

        # Debug: Log the strands being serialized

        serialized_groups[group_name] = {
            "layers": group_data.get("layers", []),
            "main_strands": main_strands_list,
            "strands": strands_list,
            "control_points": {
                layer_name: {
                    "control_point1": serialize_point(points.get("control_point1")),
                    "control_point2": serialize_point(points.get("control_point2")),
                    "control_point_center": serialize_point(points.get("control_point_center")),
                    "control_point_center_locked": points.get("control_point_center_locked", False)
                } for layer_name, points in group_data.get("control_points", {}).items()
                if points.get("control_point1") is not None or points.get("control_point2") is not None
            }
        }

        # Debug: Log the serialized group data

    return serialized_groups


def deserialize_groups(groups_data, strand_dict):
    
    # Debug: Print all available strands in strand_dict
    
    deserialized_groups = {}
    for group_name, group_data in groups_data.items():
        
        strands = []
        for layer_name in group_data["strands"]:
            strand = strand_dict.get(layer_name)  # Use get to safely retrieve the strand
            if strand:
                strands.append(strand)
                # Debug: Print strand properties
            else:
                pass
                # Debug: Check if the layer name is in the JSON data

        # Log the number of strands found for the group

        deserialized_groups[group_name] = {
            "layers": group_data["layers"],
            "main_strands": set(group_data.get("main_strands", [])),
            "strands": strands,
            "control_points": {
                layer_name: {
                    "control_point1": deserialize_point(points["control_point1"]),
                    "control_point2": deserialize_point(points["control_point2"]),
                    "control_point_center": deserialize_point(points.get("control_point_center")),
                    "control_point_center_locked": points.get("control_point_center_locked", False)
                } for layer_name, points in group_data.get("control_points", {}).items()
            }
        }
        # Debug: Print final group structure
    
    return deserialized_groups

def update_parent_strand_position(parent_strand, attached_strand):
    """
    Update the position of the parent strand based on the attached strand's position.
    """
    if attached_strand.start == parent_strand.start:
        parent_strand.start = attached_strand.start
    elif attached_strand.start == parent_strand.end:
        parent_strand.end = attached_strand.start

    parent_strand.update_shape()
    parent_strand.update_side_line()

    # Propagate position changes to attached strands
    if hasattr(parent_strand, 'attached_strands'):
        for child_strand in parent_strand.attached_strands:
            update_attached_strand_position(parent_strand, child_strand)

def update_attached_strand_position(parent_strand, attached_strand):
    """
    Update the position of an attached strand based on the parent strand's position.
    """
    if attached_strand.is_start_side:
        attached_strand.start = parent_strand.start
    else:
        attached_strand.start = parent_strand.end

    attached_strand.update_shape()
    attached_strand.update_side_line()

    # Recursively update any strands attached to this strand
    if hasattr(attached_strand, 'attached_strands'):
        for child_strand in attached_strand.attached_strands:
            update_attached_strand_position(attached_strand, child_strand)
