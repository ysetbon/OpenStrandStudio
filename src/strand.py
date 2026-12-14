# src/strand.py

from PyQt5.QtCore import QPointF, Qt, QRectF
from PyQt5.QtGui import (
    QColor, QPainter, QPen, QBrush, QPainterPath, QPainterPathStroker,  QTransform,QImage, QRadialGradient
)
from render_utils import RenderUtils
import math
import end_style
from PyQt5.QtGui import QPolygonF  # Ensure this is included among your imports
from PyQt5.QtGui import QPainterPath, QPainterPathStroker
class Strand:
    """
    Represents a basic strand in the application with two Bezier control points.
    """
    def __init__(
        self, start, end, width,
        color=QColor(200, 170, 230, 255) , stroke_color=QColor(0, 0, 0, 255), stroke_width=4,
        set_number=None, layer_name=""
    ):
        self._start = start
        self._end = end
        self.width = width
        self.color = color
        self.shadow_color = QColor(0, 0, 0, 150)  # Semi-transparent black shadow for overlaps
        self.highlight_color = QColor(255, 0, 0, 255)  # Default red highlight color
        self._stroke_color = stroke_color  # Use private attribute for property
        self.stroke_width = stroke_width
        self.side_line_color = QColor(0, 0, 0, 255)
        self.attached_strands = []  # List to store attached strands
        self.has_circles = [False, False]  # Flags for circles at start and end
        # When True, connected end-caps are drawn as half-ellipses whose depth (along
        # the strand direction) matches the connected partner strand's width, instead
        # of plain half-circles. Applies independently to each connected end.
        self.elliptical_end_caps = False
        self.is_start_side = True
        self._is_selected = False  # Indicates if the strand is selected (use private attribute for property)
        self.is_hidden = False # Indicates if the strand is hidden
        self.shadow_only = False # Indicates if the strand is in shadow-only mode
        self.hide_shadow = False # When True, this strand casts no shadow onto other strands
        # Control point influence parameters - will be overridden by canvas settings if available
        self.curve_response_exponent = 1.5  # Default: Exponential response (1.0=linear, 1.5=mild quadratic, 2.0=quadratic)
        self.control_point_base_fraction = 0.4  # Default: Base fraction for control point influence
        self.distance_multiplier = 1.2  # Default: Distance multiplication factor (1.0-10.0 range)
        self.endpoint_tension = 1.15  # Extra tension for start/end control points (1.0=normal, 1.15=15% tighter)

        # Initialize attachment statuses
        self.start_attached = False
        self.end_attached = False

        # Initialize control points at proper positions along the strand
        dx = 0
        dy = 0
        
        self.control_point1 = QPointF(
            self._start.x(),
            self._start.y()
        )
        self.control_point2 = QPointF(
            self._start.x(),
            self._start.y()
        )
        
        # Add the center control point (midpoint between control_point1 and control_point2)
        self.control_point_center = QPointF(
            self._start.x(),
            self._start.y()
        )
        # Flag to track if the center control point has been manually positioned
        self.control_point_center_locked = False
        
        # Flag to track if the triangle control point has been moved
        self.triangle_has_moved = False

        # Flag to track if control_point2 (end control point) should be shown
        # When False, control_point2 moving area is hidden
        # When True, control_point2 moving area is visible and can be clicked
        self.control_point2_shown = False

        # Flag to track if control_point2 (end control point) has been manually activated
        # When False, control_point2 auto-syncs with the endpoint
        # When True, control_point2 is independent and doesn't sync
        self.control_point2_activated = False

        # Add canvas reference
        self._canvas = None
        
        # Initialize bias control (will be properly set when canvas is assigned)
        self.bias_control = None

        # Add line visibility flags
        self.start_line_visible = True
        self.end_line_visible = True
        # Stylized free ends ("Stylize End Side"): one record per end, None =
        # classic flat cap + side line (see end_style.py).
        self.end_styles = [None, None]
        self._end_geometry_cache = {}
        # Strand Style (bevel shading of the fill): None = follow the project
        # default (see strand_style.py).
        self.strand_style = None
        # Add dashed extension visibility flags
        self.start_extension_visible = False
        self.end_extension_visible = False

        # --- NEW: Arrow visibility flags ---
        self.start_arrow_visible = False
        self.end_arrow_visible = False
        # --- END NEW ---
        # --- NEW: Full arrow visibility flag ---
        self.full_arrow_visible = False
        # Arrow customization properties
        self.arrow_color = None  # Will use stroke_color if None
        self.arrow_transparency = 100  # 100% = fully opaque
        self.arrow_texture = 'none'  # Options: 'none', 'stripes', 'dots', 'crosshatch'
        self.arrow_shaft_style = 'solid'  # Options: 'solid', 'stripes', 'dots'
        self.arrow_head_visible = True  # Whether to show arrow head
        # --- END NEW ---

        self.layer_name = layer_name
        self.set_number = set_number

        # Track when the start circle transparency is being explicitly controlled
        self.is_setting_staring_circle = False

        self._circle_stroke_color = None  # Keep for backward compatibility
        self._start_circle_stroke_color = None
        self._end_circle_stroke_color = None
        
        # Initialize knot connections
        self.knot_connections = {}
        
        self.update_attachable()
        self.update_shape()
        self.attachable = True  # Initialize as True, will be updated based on has_circles

    def _partner_strand_for_end(self, end_index):
        """Return the strand object connected at the given end (0=start, 1=end), or
        None if that end is free.

        This resolves connections from LIVE object relationships (parent,
        attached_strands, knot_connections) rather than the LayerStateManager's
        name/position lookup. That matters during a move-mode drag: positions are
        mid-flight (so position-based matching transiently fails) and the LSM may
        freeze or recompute connections, which previously made the cap flicker back
        to a circle. Object references stay valid throughout a drag.
        """
        # An AttachedStrand always connects to its parent at its own start (end 0).
        if end_index == 0 and getattr(self, 'parent', None) is not None:
            return self.parent
        # A child attached to this strand at this end (attachment_side == end_index).
        for child in (getattr(self, 'attached_strands', None) or []):
            if getattr(child, 'attachment_side', None) == end_index:
                return child
        # End-to-end knot connections.
        kc = getattr(self, 'knot_connections', None)
        if kc:
            info = kc.get('start' if end_index == 0 else 'end')
            if info and info.get('connected_strand') is not None:
                return info['connected_strand']
        return None

    def _partner_connecting_end(self, end_index, partner):
        """Return 0 or 1: which end of `partner` joins `self` at `end_index`."""
        if partner is getattr(self, 'parent', None):
            return getattr(self, 'attachment_side', 1)
        for child in (getattr(self, 'attached_strands', None) or []):
            if child is partner and getattr(child, 'attachment_side', None) == end_index:
                return 0
        kc = getattr(self, 'knot_connections', None) or {}
        key = 'start' if end_index == 0 else 'end'
        info = kc.get(key)
        if info and info.get('connected_strand') is partner:
            connected_end = info.get('connected_end', 'start')
            return 0 if connected_end == 'start' else 1
        pkc = getattr(partner, 'knot_connections', None) or {}
        for p_key, p_info in pkc.items():
            if not p_info or p_info.get('connected_strand') is not self:
                continue
            partner_end = 0 if p_key == 'start' else 1
            connected_end = p_info.get('connected_end', 'start')
            our_end = 0 if connected_end == 'start' else 1
            if our_end == end_index:
                return partner_end
        my_point = self.start if end_index == 0 else self.end
        if my_point is not None:
            if partner.start is not None and (partner.start - my_point).manhattanLength() < 1.0:
                return 0
            if partner.end is not None and (partner.end - my_point).manhattanLength() < 1.0:
                return 1
        return 0

    def _junction_tangent_angle(self, end_index):
        """Return the strand tangent angle (radians) at the given end."""
        t = 0.0001 if end_index == 0 else 0.9999
        tangent = self.calculate_cubic_tangent(t)
        if tangent.manhattanLength() == 0 and self.start is not None and self.end is not None:
            tangent = self.end - self.start
        if tangent.manhattanLength() == 0:
            return 0.0
        return math.atan2(tangent.y(), tangent.x())

    def _junction_connection_angle_rad(self, end_index, partner):
        """Return the angle (radians, 0..pi) between tangents at a junction."""
        self_angle = self._junction_tangent_angle(end_index)
        partner_end = self._partner_connecting_end(end_index, partner)
        t = 0.0001 if partner_end == 0 else 0.9999
        tangent = partner.calculate_cubic_tangent(t)
        if tangent.manhattanLength() == 0 and partner.start is not None and partner.end is not None:
            tangent = partner.end - partner.start
        if tangent.manhattanLength() == 0:
            return math.pi / 2.0
        partner_angle = math.atan2(tangent.y(), tangent.x())
        return abs((partner_angle - self_angle + math.pi) % (2 * math.pi) - math.pi)

    def _should_scale_cap_depth_by_angle(self, end_index, partner):
        """True only for an attached child strand at its start junction.

        The parent strand keeps full partner width as elliptical depth; only the
        attached child at end 0 is angle-scaled (folded vs unfolded curves differ).
        """
        return (
            end_index == 0
            and partner is not None
            and partner is getattr(self, 'parent', None)
        )

    def _is_start_unfolded(self):
        """True when the attached start edge is unfolded (transparent start stroke)."""
        color = getattr(self, 'start_circle_stroke_color', None)
        if color is not None:
            return color.alpha() == 0
        return bool(getattr(self, 'is_setting_staring_circle', False))

    def _unfolded_start_cap_dims(self, end_index, partner, partner_total, partner_width,
                                 self_total, angle_deg):
        """Unfolded start: 0°/180° → half other inner, 45°/135° → exact other inner, 90° → partner."""
        half_inner = self.width / 2.0
        half_total = self_total / 2.0

        if angle_deg <= 45.0:
            t = angle_deg / 45.0
            depth_width = half_inner + (self.width - half_inner) * t
            depth_total = half_total + (self_total - half_total) * t
        elif angle_deg <= 90.0:
            t = (angle_deg - 45.0) / 45.0
            depth_width = self.width + (partner_width - self.width) * t
            depth_total = self_total + (partner_total - self_total) * t
        elif angle_deg <= 135.0:
            t = (angle_deg - 90.0) / 45.0
            depth_width = partner_width + (self.width - partner_width) * t
            depth_total = partner_total + (self_total - partner_total) * t
        else:
            t = (angle_deg - 135.0) / 45.0
            depth_width = self.width + (half_inner - self.width) * t
            depth_total = self_total + (half_total - self_total) * t

        return (depth_total, depth_width)

    def _folded_start_cap_dims(self, end_index, partner, partner_total, partner_width,
                               self_total, angle_deg):
        """Folded start: 0°/180° → exact other inner depth, 90° → full partner width."""
        if angle_deg <= 90.0:
            t = angle_deg / 90.0
            depth_width = self.width + (partner_width - self.width) * t
            depth_total = self_total + (partner_total - self_total) * t
        else:
            t = (angle_deg - 90.0) / 90.0
            depth_width = partner_width + (self.width - partner_width) * t
            depth_total = partner_total + (self_total - partner_total) * t

        return (depth_total, depth_width)

    def _attached_child_cap_dims(self, end_index, partner):
        """Return angle-scaled cap depth for an attached child at its start junction."""
        partner_total = partner.width + partner.stroke_width * 2
        partner_width = partner.width
        if not self._should_scale_cap_depth_by_angle(end_index, partner):
            return (partner_total, partner_width)

        self_total = self.width + self.stroke_width * 2
        angle_deg = math.degrees(self._junction_connection_angle_rad(end_index, partner))

        if self._is_start_unfolded():
            return self._unfolded_start_cap_dims(
                end_index, partner, partner_total, partner_width, self_total, angle_deg
            )
        return self._folded_start_cap_dims(
            end_index, partner, partner_total, partner_width, self_total, angle_deg
        )

    def _is_canvas_moving(self):
        """True while a move-mode drag is in progress on this strand's canvas."""
        c = getattr(self, 'canvas', None)
        if c is None:
            return False
        if getattr(c, 'truly_moving_strands', None):
            return True
        mode = getattr(c, 'current_mode', None)
        return bool(getattr(mode, 'is_moving', False))

    def _partner_cap_dims(self, end_index):
        """Return (partner_total, partner_width) for the strand connected at the given
        end (0=start, 1=end), or (None, None) when the end is free or neither side of
        the junction has the elliptical option enabled.

        The junction is drawn elliptical if EITHER strand sharing it opted in, so the
        strand whose width was changed AND its paired strand both get an ellipse. Each
        side uses its OWN width as the across-axis and the partner's width as the depth,
        which makes the two caps mirror each other across the connection. Only the
        attached child strand at its start junction scales depth by bend angle.
        Unfolded start (transparent stroke): 0°/180° → half other inner depth,
        45°/135° → exact other inner depth, 90° → full partner width.
        Folded start (visible stroke): 0°/180° → exact other inner depth,
        90° → full partner width. The parent side keeps full partner depth unchanged.

        The last successful resolution is cached per end. During an active drag, if a
        stray frame fails to resolve the partner, the cached dims are reused instead of
        falling back to (None, None) -- otherwise the cap would flip to a circle for one
        frame and the ellipse would flicker (a circle is rotation-symmetric so the same
        stray frame is invisible for non-elliptical strands).

        partner_total = partner.width + 2*partner.stroke_width (outer/stroke size)
        partner_width = partner.width                          (inner/fill size)
        """
        try:
            partner = self._partner_strand_for_end(end_index)
            if partner is not None and (getattr(self, 'elliptical_end_caps', False)
                                        or getattr(partner, 'elliptical_end_caps', False)):
                dims = self._attached_child_cap_dims(end_index, partner)
                if not hasattr(self, '_cap_dims_cache'):
                    self._cap_dims_cache = {}
                self._cap_dims_cache[end_index] = dims
                return dims
            # Resolution failed. While dragging, reuse the last good dims so the cap
            # can't flicker between ellipse and circle for a stray frame. This only
            # applies when THIS strand still has the option on -- if the toggle is off
            # (and the partner isn't elliptical) we must fall through to a plain circle,
            # never reuse stale cached dims.
            if (getattr(self, 'elliptical_end_caps', False)
                    and self._is_canvas_moving()):
                cache = getattr(self, '_cap_dims_cache', None)
                if cache and end_index in cache:
                    return cache[end_index]
            return (None, None)
        except Exception:
            return (None, None)

    def _make_cap_ellipse(self, center, angle, side, partner_total):
        """Build the outer (stroke) end-cap path centered at `center`.

        Returns a FULL circle/ellipse (NOT pre-halved); the caller halves it with its
        own rotated mask via `clip = outer.subtracted(mask)`, exactly like the original
        circular-cap code. Using that single boolean subtraction (instead of an extra
        internal mask here) keeps the antialiased seam stable while the strand rotates
        during a drag — a double subtraction made the black cap stroke flicker.

        partner_total is None -> full circle of this strand's total width.
        partner_total given   -> full ellipse, across-axis (perpendicular to the strand)
            = this strand's total width, depth-axis (along the strand) = partner total.
        The `side` argument is unused (kept for call-site symmetry); the caller's mask
        already encodes which half to keep.
        """
        across_total = self.width + self.stroke_width * 2
        if partner_total is None:
            path = QPainterPath()
            path.addEllipse(center, across_total / 2.0, across_total / 2.0)
            return path
        rx = partner_total / 2.0      # depth, along the strand tangent (x in rotated frame)
        ry = across_total / 2.0       # across, perpendicular to the strand (y)
        ell = QPainterPath()
        ell.addEllipse(QPointF(0, 0), rx, ry)
        tr = QTransform().translate(center.x(), center.y()).rotate(math.degrees(angle))
        return tr.map(ell)

    def _make_cap_inner(self, center, angle, partner_width):
        """Build the inner (fill) end-cap path centered at `center`.

        partner_width is None -> full circle of radius width/2 (previous behavior).
        Otherwise             -> full ellipse, across = this strand's width,
            depth = partner width, aligned to the strand tangent.
        """
        across_w = self.width
        if partner_width is None:
            path = QPainterPath()
            path.addEllipse(center, across_w * 0.5, across_w * 0.5)
            return path
        rx = partner_width / 2.0
        ry = across_w / 2.0
        ell = QPainterPath()
        ell.addEllipse(QPointF(0, 0), rx, ry)
        tr = QTransform().translate(center.x(), center.y()).rotate(math.degrees(angle))
        return tr.map(ell)

    def _cap_shadow_path(self, end_index, across_radius, depth_margin=0):
        """Build cast-shadow geometry for one end cap.

        Uses a circle when the end is free, otherwise an ellipse whose depth
        comes from `_partner_cap_dims` (angle-scaled only on the unfolded child).
        """
        centre = self.start if end_index == 0 else self.end
        cap_total = self._partner_cap_dims(end_index)[0]
        if cap_total is None:
            path = QPainterPath()
            path.addEllipse(centre, across_radius, across_radius)
            return path
        angle = self._junction_tangent_angle(end_index)
        depth_semi = cap_total / 2.0 + depth_margin
        ell = QPainterPath()
        ell.addEllipse(QPointF(0, 0), depth_semi, across_radius)
        tr = QTransform().translate(centre.x(), centre.y()).rotate(math.degrees(angle))
        return tr.map(ell)

    def _rotated_ellipse(self, center, angle, rx, ry):
        """Return a full ellipse path centered at `center`, rotated to `angle`.

        rx is the semi-axis along the strand tangent (depth); ry is the semi-axis
        perpendicular to the strand (across). Used by the highlight C-shape so the
        ring follows an elliptical end-cap.
        """
        ell = QPainterPath()
        ell.addEllipse(QPointF(0, 0), rx, ry)
        tr = QTransform().translate(center.x(), center.y()).rotate(math.degrees(angle))
        return tr.map(ell)

    @property
    def canvas(self):
        """Getter for the canvas reference."""
        return self._canvas
    
    @canvas.setter
    def canvas(self, value):
        """Setter for the canvas reference."""
        self._canvas = value
        # Initialize bias control when canvas is set
        if value and hasattr(value, 'enable_curvature_bias_control'):
            from curvature_bias_control import CurvatureBiasControl
            if self.bias_control is None:
                self.bias_control = CurvatureBiasControl(value)
    
    @property
    def start(self):
        """Getter for the start point."""
        return self._start

    @start.setter
    def start(self, value):
        """Setter for the start point."""
        # Update control points if they coincide with the current start point
        if self.control_point1 == self._start:
            self.control_point1 = value
        if self.control_point2 == self._start:
            self.control_point2 = value
        self._start = value
        self.update_shape()

    @property
    def end(self):
        """Getter for the end point."""
        return self._end

    @end.setter
    def end(self, value):
        """Setter for the end point."""
        self._end = value
        self.update_shape()

    @property
    def stroke_color(self):
        """Getter for the stroke color."""
        return self._stroke_color

    @stroke_color.setter
    def stroke_color(self, value):
        """Setter for the stroke color that also updates circle_stroke_color."""
        self._stroke_color = value

    @property
    def is_selected(self):
        """Getter for the is_selected property."""
        return self._is_selected

    @is_selected.setter
    def is_selected(self, value):
        """Setter for the is_selected property with protection for moving strands."""
        # CRITICAL FIX: Never allow is_selected to be set to False for strands in truly_moving_strands
        if value is False and hasattr(self, 'canvas') and self.canvas:
            truly_moving_strands = getattr(self.canvas, 'truly_moving_strands', [])
            if self in truly_moving_strands:
                pass
                return  # Don't set to False if strand is in truly_moving_strands
        
        self._is_selected = value
        
        # For AttachedStrand instances, also update circle_stroke_color
        # Check class name to avoid circular import issues
        if self.__class__.__name__ == 'AttachedStrand':
            # Only update circle_stroke_color if it's not transparent (alpha > 0)
            # This preserves intentionally transparent circle strokes
            if hasattr(self, '_circle_stroke_color') and self._circle_stroke_color and self._circle_stroke_color.alpha() > 0:
                new_color = QColor(self.stroke_color) if hasattr(self, 'stroke_color') and self.stroke_color else QColor(0, 0, 0, 255)
                self.circle_stroke_color = new_color
                pass

    @property
    def circle_stroke_color(self):
        # Keep for backward compatibility - return start circle color
        return self.start_circle_stroke_color

    @circle_stroke_color.setter
    def circle_stroke_color(self, value):
        # Keep for backward compatibility - set both start and end colors
        self.start_circle_stroke_color = value
        self.end_circle_stroke_color = value

    @property
    def start_circle_stroke_color(self):
        # If separate start color is set, use it
        if self._start_circle_stroke_color is not None:
            return self._start_circle_stroke_color
        # Otherwise fall back to general circle_stroke_color
        if self._circle_stroke_color is not None:
            return self._circle_stroke_color
        # Default to black
        return QColor(0, 0, 0, 255)

    @start_circle_stroke_color.setter
    def start_circle_stroke_color(self, value):
        if value is not None and isinstance(value, (Qt.GlobalColor, int)):
            value = QColor(value)
        
        self._setting_circle_transparency = True
        
        if value is None:
            pass
            self._start_circle_stroke_color = QColor(0, 0, 0, 255)
        else:
            pass
            self._start_circle_stroke_color = value

        # Keep the attached-strand transparent-start render state aligned
        # when this value is restored from JSON or copied programmatically.
        if hasattr(self, 'is_setting_staring_circle'):
            self.is_setting_staring_circle = (
                self._start_circle_stroke_color is not None
                and self._start_circle_stroke_color.alpha() == 0
            )
        
        self._setting_circle_transparency = False

    @property
    def end_circle_stroke_color(self):
        # If separate end color is set, use it
        if self._end_circle_stroke_color is not None:
            return self._end_circle_stroke_color
        # Otherwise fall back to general circle_stroke_color
        if self._circle_stroke_color is not None:
            return self._circle_stroke_color
        # Default to black
        return QColor(0, 0, 0, 255)

    @end_circle_stroke_color.setter
    def end_circle_stroke_color(self, value):
        if value is not None and isinstance(value, (Qt.GlobalColor, int)):
            value = QColor(value)
        
        self._setting_circle_transparency = True
        
        if value is None:
            pass
            self._end_circle_stroke_color = QColor(0, 0, 0, 255)
        else:
            pass
            self._end_circle_stroke_color = value
        
        self._setting_circle_transparency = False

    def draw_selection_path(self, painter):
        """Draws the selection area of the strand."""
        painter.save()
        try:
            painter.setRenderHint(QPainter.Antialiasing)

            selection_pen = QPen(QColor('blue'), 1, Qt.DashLine)
            painter.setPen(selection_pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(self.get_selection_path())

        finally:
            painter.restore()


    def _end_circle_visible(self, side):
        """Whether draw() renders an end-cap circle at the given end (0=start, 1=end).

        Mirrors the draw() conditions: the flag must be set, the circle stroke
        must not be fully transparent, and the end must actually be a junction
        (an attached child starts there, or the connection is closed)."""
        if not (self.has_circles and len(self.has_circles) > side and self.has_circles[side]):
            return False
        color = self.start_circle_stroke_color if side == 0 else self.end_circle_stroke_color
        if color is not None and color.alpha() <= 0:
            return False
        from attached_strand import AttachedStrand
        point = self.start if side == 0 else self.end
        if any(isinstance(child, AttachedStrand) and child.start == point
               and not getattr(child, 'shadow_only', False)
               for child in getattr(self, 'attached_strands', [])):
            return True
        closed = getattr(self, 'closed_connections', None)
        return bool(closed and len(closed) > side and closed[side])

    def _end_side_line_visible(self, side):
        """Whether draw() renders a side line at the given end (0=start, 1=end)."""
        has_circle = bool(self.has_circles and len(self.has_circles) > side and self.has_circles[side])
        if side == 0:
            return bool(self.start_line_visible and not has_circle)
        return bool(self.end_line_visible and not has_circle)

    # ------------------------------------------------------------------
    # Stylized free ends ("Stylize End Side")
    # ------------------------------------------------------------------
    def get_end_style(self, side):
        """The end style record of an end (None = classic look)."""
        styles = getattr(self, 'end_styles', None)
        if not styles or len(styles) <= side:
            return None
        return styles[side]

    def set_end_style(self, side, style):
        """Store a (normalized) end style; a default record is stored as None."""
        if not hasattr(self, 'end_styles') or self.end_styles is None or len(self.end_styles) != 2:
            self.end_styles = [None, None]
        self.end_styles[side] = end_style.normalize_style(style)
        self.invalidate_end_geometry()

    def invalidate_end_geometry(self):
        self._end_geometry_cache = {}

    def _end_style_active(self, side):
        """A style renders only on a free end: a circle cap always wins and the
        style goes dormant until the end is free again. An attached strand can
        only style its end (its start is glued to the parent)."""
        style = self.get_end_style(side)
        if style is None:
            return False
        if side == 0 and hasattr(self, 'parent'):
            return False
        if self.has_circles and len(self.has_circles) > side and self.has_circles[side]:
            return False
        return True

    def styled_end_sides(self):
        return [side for side in (0, 1) if self._end_style_active(side)]

    def _end_geometry(self, base_kind='path'):
        """Cached EndStyleGeometry for the current shape, or None when no end
        is styled. base_kind 'shadow' builds on get_shadow_path()."""
        sides = self.styled_end_sides()
        if not sides:
            return None
        cache = getattr(self, '_end_geometry_cache', None)
        if cache is None:
            cache = self._end_geometry_cache = {}
        key = end_style.geometry_cache_key(self, sides, base_kind)
        base_path = self.get_shadow_path() if base_kind == 'shadow' else self.get_path()
        entry = cache.get(base_kind)
        if entry is not None and entry[0] == key and entry[1] == base_path:
            return entry[2]
        geometry = end_style.EndStyleGeometry(self, sides, base_path)
        cache[base_kind] = (key, base_path, geometry)
        return geometry

    def get_footprint_path(self, inner=False, margin=0.0, join=Qt.MiterJoin, shadow_base=False):
        """The rendered footprint with every styled end applied, or an empty
        path when no end is styled (callers then keep their classic stroker).
        inner=True returns the fill area; margin pushes the outer footprint
        outward (shadow / mask helpers)."""
        geometry = self._end_geometry('shadow' if shadow_base else 'path')
        if geometry is None:
            return QPainterPath()
        if inner:
            return geometry.inner()
        if margin > 0:
            return geometry.dilated(margin, join)
        return geometry.outer

    def get_end_band_path(self, side):
        """The side-line band along a styled end's profile (empty otherwise).
        A plain strip polygon: paint it clipped to get_footprint_path()."""
        geometry = self._end_geometry()
        if geometry is None:
            return QPainterPath()
        return geometry.band(side)

    def get_end_extent_shift(self, side):
        """How far a styled end's edge reaches beyond the classic end, along the
        outward tangent (negative when trimmed). 0 for unstyled ends."""
        geometry = self._end_geometry()
        if geometry is None:
            return 0.0
        return geometry.extent_shift(side)

    def highlight_footprint_path(self, trim_start=0.0, trim_end=0.0):
        """The styled footprint for the selection highlight, or an empty path
        when no end is styled. trim_start / trim_end cut that many pixels off
        an *unstyled* end (the classic highlight shortens the body where a
        circle stroke is fully transparent); a styled end is never trimmed."""
        footprint = self.get_footprint_path()
        if footprint.isEmpty():
            return footprint
        for side, distance in ((0, trim_start), (1, trim_end)):
            if distance <= 0 or self._end_style_active(side):
                continue
            footprint = footprint.subtracted(self._end_slab(side, distance))
        return footprint

    def _end_slab(self, side, distance):
        """A box covering the last `distance` px of an unstyled end (plus the
        room outside it), bounded by the end's perpendicular plane so a body
        that curls back past the endpoint is left alone."""
        point = self.start if side == 0 else self.end
        angle = self._cap_tangent_angle(side)
        if side == 0:
            angle += math.pi  # outward
        full = self.width + self.stroke_width * 2
        half = full / 2 + 12.0
        depth = distance + full
        ox, oy = math.cos(angle), math.sin(angle)
        px, py = -oy, ox
        near = QPointF(point.x() - ox * distance, point.y() - oy * distance)
        slab = QPainterPath()
        slab.moveTo(near.x() + px * half, near.y() + py * half)
        slab.lineTo(near.x() - px * half, near.y() - py * half)
        slab.lineTo(near.x() - px * half + ox * depth, near.y() - py * half + oy * depth)
        slab.lineTo(near.x() + px * half + ox * depth, near.y() + py * half + oy * depth)
        slab.closeSubpath()
        return slab

    def _end_anchor(self, side):
        """Endpoint shifted to the styled edge's farthest point: the anchor for
        the dash extension and the small arrow, so they never sit on top of an
        extended cap or float away from a trimmed one."""
        point = self.start if side == 0 else self.end
        shift = self.get_end_extent_shift(side)
        if abs(shift) < 1e-9:
            return point
        angle = self._cap_tangent_angle(side)
        if side == 0:
            angle += math.pi
        return QPointF(point.x() + math.cos(angle) * shift, point.y() + math.sin(angle) * shift)

    def side_line_width_for(self, side):
        style = self.get_end_style(side)
        if style and style.get('line_width') is not None:
            return float(style['line_width'])
        return float(self.stroke_width)

    def side_line_color_for(self, side):
        style = self.get_end_style(side)
        if style and style.get('line_color') is not None:
            return QColor(style['line_color'])
        return QColor(self.stroke_color)

    def _paint_body_paths(self, painter, stroke_path, fill_path, geometry=None):
        """Paint the stroke body then the fill body. With a styled end the
        paths are the uncut extended bodies and the painter is clipped to
        everything but the cut polygons (see EndStyleGeometry)."""
        painter.setPen(Qt.NoPen)
        if geometry is None:
            painter.setBrush(self.stroke_color)
            painter.drawPath(stroke_path)
            painter.setBrush(self.color)
            painter.drawPath(fill_path)
            self._paint_style_bevel(painter, fill_path)
            return
        painter.save()
        try:
            for clip in geometry.keep_outer_clips():
                painter.setClipPath(clip, Qt.IntersectClip)
            painter.setBrush(self.stroke_color)
            painter.drawPath(stroke_path)
        finally:
            painter.restore()
        painter.save()
        try:
            for clip in geometry.keep_inner_clips():
                painter.setClipPath(clip, Qt.IntersectClip)
            painter.setBrush(self.color)
            painter.drawPath(fill_path)
            self._paint_style_bevel(painter, fill_path)
        finally:
            painter.restore()
        self._paint_end_knots(painter, geometry)

    def end_has_knot(self, side):
        """Whether a stopper knot is tied in this end and shows (a free end
        whose end style has the knot finish, see end_knot.py)."""
        return self._end_style_active(side) and end_style.has_knot(self.get_end_style(side))

    def _paint_end_knots(self, painter, geometry):
        """Paint the crossings of the stopper knots tied in the free ends
        over the body just painted, shaded with the strand's Strand Style."""
        if not getattr(geometry, 'knots', None):
            return
        try:
            import end_knot
            from strand_style import effective_style
            end_knot.paint(painter, self, geometry, effective_style(self))
        except Exception:
            pass

    def _paint_style_bevel(self, painter, fill_path):
        """Shade the fill just painted with the strand's Strand Style (if
        any): two bands inside the fill, clipped to it, so the stroke, side
        lines and shadows are untouched (see strand_style.py)."""
        try:
            from strand_style import paint_strand_bevel
            paint_strand_bevel(painter, self, fill_path)
        except Exception:
            pass

    def _draw_side_lines(self, painter):
        """Paint the side line of each free end: the classic stroke_width line
        in the stroke colour, or the styled band in its own colour."""
        geometry = self._end_geometry()
        for side in (0, 1):
            if not self._end_side_line_visible(side):
                continue
            # The other styled end's cut wins over this end's side line: an
            # end trimmed back past this one takes its side line with it.
            other_clips = geometry.keep_outer_clips(except_side=side) if geometry is not None else []
            if self._end_style_active(side):
                band = self.get_end_band_path(side)
                if band.isEmpty():
                    continue
                # The band is a plain strip; the (uncut) body clips it
                painter.save()
                try:
                    painter.setClipPath(geometry.body, Qt.IntersectClip)
                    for clip in other_clips:
                        painter.setClipPath(clip, Qt.IntersectClip)
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(self.side_line_color_for(side))
                    painter.drawPath(band)
                finally:
                    painter.restore()
                continue
            if other_clips:
                painter.save()
                for clip in other_clips:
                    painter.setClipPath(clip, Qt.IntersectClip)
            side_pen = QPen(self.stroke_color, self.stroke_width)
            side_pen.setCapStyle(Qt.FlatCap)
            side_color = QColor(self.stroke_color)
            side_color.setAlpha(self.stroke_color.alpha())
            side_pen.setColor(side_color)
            painter.setPen(side_pen)
            painter.setBrush(Qt.NoBrush)
            if side == 0:
                painter.drawLine(self.start_line_start, self.start_line_end)
            else:
                painter.drawLine(self.end_line_start, self.end_line_end)
            if other_clips:
                painter.restore()

    def _cap_tangent_angle(self, side):
        """Tangent angle at an end, with the same fallbacks draw() uses."""
        tangent = self.calculate_cubic_tangent(0.0001 if side == 0 else 0.9999)
        if tangent.manhattanLength() == 0:
            tangent = self.end - self.start
        if tangent.manhattanLength() == 0:
            return 0.0
        return math.atan2(tangent.y(), tangent.x())

    def get_end_decoration_path(self, side):
        """Rendered decoration at an end: the cap circle when drawn, else the
        side-line band, else an empty path.

        The cap uses the same geometry as draw() (_make_cap_ellipse with the
        partner dims, so elliptical end-caps match too); the forward half of the
        full ellipse lies under the strand body, so the union stays exact. The
        side line matches the drawn line: stroke_width thick, spanning the full
        visible width just past the flat cap."""
        if self._end_circle_visible(side):
            point = self.start if side == 0 else self.end
            angle = self._cap_tangent_angle(side)
            return self._make_cap_ellipse(point, angle, side, self._partner_cap_dims(side)[0])
        if self._end_side_line_visible(side):
            if self._end_style_active(side):
                # The styled band lies inside the outer footprint, which the
                # body selection path already is.
                return QPainterPath()
            a = getattr(self, 'start_line_start' if side == 0 else 'end_line_start', None)
            b = getattr(self, 'start_line_end' if side == 0 else 'end_line_end', None)
            if a is None or b is None:
                return QPainterPath()
            line = QPainterPath()
            line.moveTo(a)
            line.lineTo(b)
            stroker = QPainterPathStroker()
            stroker.setWidth(self.stroke_width)
            stroker.setCapStyle(Qt.FlatCap)
            return stroker.createStroke(line)
        return QPainterPath()

    def get_start_selection_path(self):
        """Get a selection path for the start point matching the rendered geometry.

        The radius covers the full visible thickness (width plus stroke on both
        sides), so it stays correct when the strand's width or stroke width is
        changed. When no start circle is drawn, the zone is clipped to the
        rendered footprint so it cannot extend past the visible cap."""
        radius = (self.width + self.stroke_width * 2) / 2
        start_path = QPainterPath()
        start_path.addEllipse(self.start, radius, radius)
        if not self._end_circle_visible(0):
            start_path = start_path.intersected(self.get_selection_path())
        return start_path
    def draw_path(self, painter):
        """Draw the path of the strand without filling."""
        path = self.get_path()
        painter.drawPath(path)
    def get_end_selection_path(self):
        """Get a selection path for the end point matching the rendered geometry.

        The radius covers the full visible thickness (width plus stroke on both
        sides), so it stays correct when the strand's width or stroke width is
        changed. When no end circle is drawn, the zone is clipped to the strand
        body so it cannot extend past the visible cap."""
        radius = (self.width + self.stroke_width * 2) / 2
        end_path = QPainterPath()
        end_path.addEllipse(self.end, radius, radius)
        if not self._end_circle_visible(1):
            end_path = end_path.intersected(self.get_selection_path())
        return end_path
 

    def is_straight_line(self):
        """Check if the strand is a straight line."""
        return (self.start == self.control_point1 == self.control_point2 == self.end) or \
               self.are_points_colinear(self.start, self.control_point1, self.control_point2, self.end)

    def are_points_colinear(self, *points):
        """Check if given points are colinear."""
        if len(points) < 2:
            return True
        x0, y0 = points[0].x(), points[0].y()
        dx, dy = points[-1].x() - x0, points[-1].y() - y0
        for point in points[1:-1]:
            x, y = point.x() - x0, point.y() - y0
            # Cross product should be zero for colinear points
            if abs(dx * y - dy * x) > 1e-6:
                return False
        return True

    def create_selection_rectangle(self, stroke_width):
        """Create a rectangular selection path around a straight line."""
        # Calculate the vector from start to end
        dx = self.end.x() - self.start.x()
        dy = self.end.y() - self.start.y()
        length = math.hypot(dx, dy)

        if length == 0:
            # Start and end are the same point, create a circle around the point
            radius = stroke_width / 2
            rect_path = QPainterPath()
            rect_path.addEllipse(self.start, radius, radius)
            return rect_path
        else:
            # Normalize direction vector
            dir_x = dx / length
            dir_y = dy / length

            # Perpendicular vector
            perp_x = -dir_y
            perp_y = dir_x

            # Half of the stroke width
            half_width = stroke_width / 2

            # Calculate the offsets
            offset_x = perp_x * half_width
            offset_y = perp_y * half_width

            # Calculate the four corners of the rectangle
            p1 = QPointF(self.start.x() + offset_x, self.start.y() + offset_y)
            p2 = QPointF(self.start.x() - offset_x, self.start.y() - offset_y)
            p3 = QPointF(self.end.x() - offset_x, self.end.y() - offset_y)
            p4 = QPointF(self.end.x() + offset_x, self.end.y() + offset_y)

            # Create the rectangular path
            rect_path = QPainterPath()
            rect_path.moveTo(p1)
            rect_path.lineTo(p2)
            rect_path.lineTo(p3)
            rect_path.lineTo(p4)
            rect_path.closeSubpath()

            return rect_path

    def update_attachable(self):
        """Update the attachable property based on has_circles."""
        self.attachable = not all(self.has_circles)
        
    def maintain_knot_connections(self):
        """Maintain coordinate synchronization for knot connections."""
        if not hasattr(self, 'knot_connections'):
            return
            
        # Skip synchronization if we're in the middle of a move operation
        if hasattr(self, 'updating_position') and self.updating_position:
            return
            
        # Skip synchronization if this strand is currently being moved
        if hasattr(self, '_is_being_moved') and self._is_being_moved:
            return
            
        # Skip synchronization if this strand is currently being rotated as part of a group
        if hasattr(self, '_is_being_rotated') and self._is_being_rotated:
            return
            
        for end_type, connection_info in self.knot_connections.items():
            connected_strand = connection_info['connected_strand']
            connected_end = connection_info['connected_end']
            
            # Skip if the connected strand is being moved
            if hasattr(connected_strand, '_is_being_moved') and connected_strand._is_being_moved:
                return
            
            # Get current coordinates
            if end_type == 'start':
                my_point = self.start
            else:
                my_point = self.end
                
            if connected_end == 'start':
                connected_point = connected_strand.start
            else:
                connected_point = connected_strand.end
                
            # Only synchronize if coordinates have drifted significantly (more than 1 pixel)
            # This prevents interference with intentional movements
            distance = ((my_point.x() - connected_point.x()) ** 2 + 
                       (my_point.y() - connected_point.y()) ** 2) ** 0.5
            if distance > 1.0:
                # Use the connected strand's coordinate as the reference
                if end_type == 'start':
                    self.start = connected_point
                else:
                    self.end = connected_point

    def set_has_circles(self, start_circle, end_circle):
        """Set the has_circles attribute and update attachable."""
        self.has_circles = [start_circle, end_circle]
        self.update_attachable()

    @property
    def set_number(self):
        """Getter for set_number, always returns an integer."""
        return self._set_number

    @set_number.setter
    def set_number(self, value):
        """Setter for set_number, stores the value as an integer."""
        self._set_number = int(value) if value is not None else None

    def set_color(self, new_color):
        """Set the color of the strand and its side line."""
        self.color = new_color

    def update_shape(self):
        """Update the shape of the strand based on its start, end, and control points."""
        # Check if we're in the middle of a group move
        if hasattr(self, 'updating_position') and self.updating_position:
            # Only update the side lines without modifying control points
            self.update_side_line()
            return
            
        # Maintain knot connections - ensure connected endpoints stay synchronized
        self.maintain_knot_connections()

        # Store original control points if they exist
        original_cp1 = getattr(self, 'control_point1', None)
        original_cp2 = getattr(self, 'control_point2', None)
        original_cp_center = getattr(self, 'control_point_center', None)
        original_cp_center_locked = getattr(self, 'control_point_center_locked', False)

        # Calculate the default center position (midpoint between control points 1 and 2)
        default_center = QPointF(
            (self.control_point1.x() + self.control_point2.x()) / 2,
            (self.control_point1.y() + self.control_point2.y()) / 2
        )
        
        # Check if the center point is at its default position
        if hasattr(self, 'control_point_center_locked') and self.control_point_center_locked:
            # Calculate distance between current center and default center
            dx = self.control_point_center.x() - default_center.x()
            dy = self.control_point_center.y() - default_center.y()
            distance = math.sqrt(dx*dx + dy*dy)
            
            # If the center point is very close to its default position, unlock it
            if distance < 0.5:  # Within half a pixel
                self.control_point_center_locked = False

        # Only recalculate control_point_center if it's not locked (not manually positioned)
        if not hasattr(self, 'control_point_center_locked') or not self.control_point_center_locked:
            # Recalculate the center control point
            self.control_point_center = default_center
        
        # Restore original control points if they were manually positioned and modified
        if original_cp1 and original_cp2 and original_cp_center:
            # Detect if we're setting transparent circle which would maintain locked state
            maintain_control_points = (hasattr(self, '_setting_circle_transparency') and 
                                      getattr(self, '_setting_circle_transparency', False))
            
            # If we're explicitly setting transparency, restore the original control points
            if maintain_control_points:
                self.control_point1 = original_cp1
                self.control_point2 = original_cp2
                self.control_point_center = original_cp_center
                self.control_point_center_locked = original_cp_center_locked

        # Store the current path
        self._path = self.get_path()
        
        # Update side lines
        self.update_side_line()

    def draw_arrow_shaft_with_pattern(self, painter, shaft_path, shaft_color, line_width):
        """Draw arrow shaft with optional pattern (stripes or dots)."""
        shaft_style = getattr(self, 'arrow_shaft_style', 'solid')

        # Always draw the base shaft as a solid line first
        base_pen = QPen(shaft_color, line_width)
        base_pen.setCapStyle(Qt.FlatCap)  # Flat caps on both ends
        base_pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(base_pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(shaft_path)

        if shaft_style == 'tiles':
            # Tiles pattern using a tiled brush to guarantee full coverage inside the stroke
            painter.save()
            try:

                # Build stroke shape to paint inside
                stroker = QPainterPathStroker()
                stroker.setWidth(line_width)
                stroker.setCapStyle(Qt.FlatCap)
                stroker.setJoinStyle(Qt.RoundJoin)
                stroke_path = stroker.createStroke(shaft_path)

                # Create a diagonal tiles pixmap tile
                from PyQt5.QtGui import QPixmap
                tile_size = 12
                pixmap = QPixmap(tile_size, tile_size)
                pixmap.fill(Qt.transparent)
                tile_painter = QPainter(pixmap)
                stripe_color = QColor(255, 255, 255, 80)
                stripe_pen = QPen(stripe_color, 3)
                stripe_pen.setCapStyle(Qt.FlatCap)
                tile_painter.setPen(stripe_pen)
                # Draw two diagonals to ensure seamless tiling
                tile_painter.drawLine(0, tile_size, tile_size, 0)
                tile_painter.drawLine(-tile_size//2, tile_size, tile_size//2, 0)
                tile_painter.end()

                painter.setPen(Qt.NoPen)
                painter.setBrush(QBrush(pixmap))
                painter.drawPath(stroke_path)
            finally:
                painter.restore()


        elif shaft_style == 'stripes':
            # Alternating brighter/darker diagonal stripes using a tiled brush
            painter.save()
            try:

                # Build stroke shape to paint inside
                stroker = QPainterPathStroker()
                stroker.setWidth(line_width)
                stroker.setCapStyle(Qt.FlatCap)
                stroker.setJoinStyle(Qt.RoundJoin)
                stroke_path = stroker.createStroke(shaft_path)

                from PyQt5.QtGui import QPixmap
                # Compact, thin slashes: tighter spacing and slimmer strokes
                stripe_width = max(2, min(6, int(line_width * 0.22)))
                spacing = max(int(stripe_width * 1.6), 5)  # closer distance for more /// density
                tile_size = spacing * 2  # guarantee perfect tiling period
                pixmap = QPixmap(tile_size, tile_size)
                pixmap.fill(Qt.transparent)
                tile_painter = QPainter(pixmap)
                tile_painter.setRenderHint(QPainter.Antialiasing, True)

                # Two pens: brighter (white) and darker (black) overlays
                bright_pen = QPen(QColor(255, 255, 255, 80), stripe_width)
                dark_pen = QPen(QColor(0, 0, 0, 80), stripe_width)
                bright_pen.setCapStyle(Qt.FlatCap)
                dark_pen.setCapStyle(Qt.FlatCap)

                # Draw bright lines (every 2*spacing so alternating with dark)
                tile_painter.setPen(bright_pen)
                margin = stripe_width
                for i in range(-tile_size - margin, tile_size * 2 + margin, spacing * 2):
                    tile_painter.drawLine(QPointF(i - margin, tile_size + margin), QPointF(i + tile_size + margin, -margin))

                # Draw dark lines offset by half spacing
                tile_painter.setPen(dark_pen)
                half = spacing
                for i in range(-tile_size + half - margin, tile_size * 2 + half + margin, spacing * 2):
                    tile_painter.drawLine(QPointF(i - margin, tile_size + margin), QPointF(i + tile_size + margin, -margin))

                tile_painter.end()

                painter.setPen(Qt.NoPen)
                brush = QBrush(pixmap)
                painter.setBrushOrigin(0, 0)
                painter.setBrush(brush)
                painter.drawPath(stroke_path)
            finally:
                painter.restore()

        elif shaft_style == 'dots':
            # Dots pattern using a tiled brush to guarantee full coverage inside the stroke
            painter.save()
            try:

                # Build stroke shape to paint inside
                stroker = QPainterPathStroker()
                stroker.setWidth(line_width)
                stroker.setCapStyle(Qt.FlatCap)
                stroker.setJoinStyle(Qt.RoundJoin)
                stroke_path = stroker.createStroke(shaft_path)

                # Create a dot pixmap tile
                from PyQt5.QtGui import QPixmap
                tile_size = 12
                pixmap = QPixmap(tile_size, tile_size)
                pixmap.fill(Qt.transparent)
                tile_painter = QPainter(pixmap)
                dot_color = QColor(255, 255, 255, 80)
                tile_painter.setPen(Qt.NoPen)
                tile_painter.setBrush(dot_color)
                radius = 2
                # Hex-like staggered dots for nicer pattern
                for x in range(2, tile_size, 6):
                    for y in range(2, tile_size, 6):
                        offset = 3 if ((y // 6) % 2 == 1) else 0
                        tile_painter.drawEllipse(x + offset, y, radius*2, radius*2)
                tile_painter.end()

                painter.setPen(Qt.NoPen)
                painter.setBrush(QBrush(pixmap))
                painter.drawPath(stroke_path)
            finally:
                painter.restore()

    def apply_arrow_texture_brush(self, painter, fill_color):
        """Apply texture to arrow based on arrow_texture setting."""
        from PyQt5.QtGui import QBrush, QPixmap

        arrow_texture = getattr(self, 'arrow_texture', 'none')
        if arrow_texture == 'stripes':
            # Create a striped brush pattern
            pixmap = QPixmap(10, 10)
            pixmap.fill(Qt.transparent)
            pixmap_painter = QPainter(pixmap)
            pixmap_painter.setPen(QPen(fill_color, 2))
            for i in range(0, 10, 3):
                pixmap_painter.drawLine(i, 0, i, 10)
            pixmap_painter.end()
            painter.setBrush(QBrush(pixmap))
        elif arrow_texture == 'dots':
            # Create a dotted brush pattern
            pixmap = QPixmap(10, 10)
            pixmap.fill(Qt.transparent)
            pixmap_painter = QPainter(pixmap)
            pixmap_painter.setPen(Qt.NoPen)
            pixmap_painter.setBrush(fill_color)
            for x in range(2, 10, 4):
                for y in range(2, 10, 4):
                    pixmap_painter.drawEllipse(x-1, y-1, 2, 2)
            pixmap_painter.end()
            painter.setBrush(QBrush(pixmap))
        elif arrow_texture == 'crosshatch':
            # Create a crosshatch pattern
            pixmap = QPixmap(10, 10)
            pixmap.fill(Qt.transparent)
            pixmap_painter = QPainter(pixmap)
            pixmap_painter.setPen(QPen(fill_color, 1))
            for i in range(0, 10, 3):
                pixmap_painter.drawLine(i, 0, i, 10)
                pixmap_painter.drawLine(0, i, 10, i)
            pixmap_painter.end()
            painter.setBrush(QBrush(pixmap))
        else:
            # No texture, solid fill
            painter.setBrush(fill_color)

    def get_arrow_path(self, for_receiving_shadows=False):
        """Get the arrow path (shaft + head) for shadow rendering.

        Args:
            for_receiving_shadows: If True, returns arrow path regardless of arrow_casts_shadow setting
                                 (for receiving shadows ON the arrow)
        """
        if not getattr(self, 'full_arrow_visible', False):
            return QPainterPath()

        # Only check arrow_casts_shadow if not for receiving shadows
        if not for_receiving_shadows and not getattr(self, 'arrow_casts_shadow', False):
            return QPainterPath()

        arrow_path = QPainterPath()

        try:
            # Get the shaft path (entire strand path)
            shaft_path = self.get_path()

            # Create stroked version of shaft with arrow line width
            full_arrow_shaft_line_width = getattr(self.canvas, 'arrow_line_width', 10)
            stroker = QPainterPathStroker()
            stroker.setWidth(full_arrow_shaft_line_width)
            stroker.setJoinStyle(Qt.MiterJoin)
            stroker.setCapStyle(Qt.FlatCap)
            arrow_path = stroker.createStroke(shaft_path)

            # Add arrow head if visible
            if getattr(self, 'arrow_head_visible', True):
                # Calculate arrow head geometry
                arrow_head_len = getattr(self.canvas, 'arrow_head_length', 20)
                arrow_head_width = getattr(self.canvas, 'arrow_head_width', 10)

                # Calculate the tangent at the endpoint
                tangent_at_end = self.calculate_cubic_tangent(0.999)
                len_at_end = math.hypot(tangent_at_end.x(), tangent_at_end.y())

                if len_at_end > 0:
                    # Unit vector pointing along the curve at the endpoint
                    unit_vector_shaft = QPointF(tangent_at_end.x() / len_at_end, tangent_at_end.y() / len_at_end)

                    # Perpendicular vector to the shaft direction (for arrow width)
                    perp_vector = QPointF(-unit_vector_shaft.y(), unit_vector_shaft.x())

                    # Calculate the two base corners at the endpoint
                    left_point = self.end + perp_vector * (arrow_head_width / 2)
                    right_point = self.end - perp_vector * (arrow_head_width / 2)

                    # Calculate tip position extending outward from the endpoint
                    tip = self.end + unit_vector_shaft * arrow_head_len

                    # Create arrow head polygon path
                    head_path = QPainterPath()
                    head_path.moveTo(tip)
                    head_path.lineTo(left_point)
                    head_path.lineTo(right_point)
                    head_path.closeSubpath()

                    # Unite with arrow shaft
                    arrow_path = arrow_path.united(head_path)
        except Exception as e:
            pass
            return QPainterPath()

        return arrow_path

    def get_arrow_shadow_path(self):
        """Get the arrow path (shaft + head) for shadow rendering when arrow_casts_shadow is enabled."""
        if not getattr(self, 'full_arrow_visible', False) or not getattr(self, 'arrow_casts_shadow', False):
            return QPainterPath()

        arrow_path = QPainterPath()

        try:
            # Get the shaft path (entire strand path)
            shaft_path = self.get_path()

            # Create stroked version of shaft with arrow line width
            full_arrow_shaft_line_width = getattr(self.canvas, 'arrow_line_width', 10)
            stroker = QPainterPathStroker()
            stroker.setWidth(full_arrow_shaft_line_width)
            stroker.setJoinStyle(Qt.MiterJoin)
            stroker.setCapStyle(Qt.FlatCap)
            arrow_path = stroker.createStroke(shaft_path)

            # Add arrow head if visible
            if getattr(self, 'arrow_head_visible', True):
                # Calculate arrow head geometry
                arrow_head_len = getattr(self.canvas, 'arrow_head_length', 20)
                arrow_head_width = getattr(self.canvas, 'arrow_head_width', 10)

                # Calculate the tangent at the endpoint
                tangent_at_end = self.calculate_cubic_tangent(0.999)
                len_at_end = math.hypot(tangent_at_end.x(), tangent_at_end.y())

                if len_at_end > 0:
                    # Unit vector pointing along the curve at the endpoint
                    unit_vector_shaft = QPointF(tangent_at_end.x() / len_at_end, tangent_at_end.y() / len_at_end)

                    # Perpendicular vector to the shaft direction (for arrow width)
                    perp_vector = QPointF(-unit_vector_shaft.y(), unit_vector_shaft.x())

                    # Calculate the two base corners at the endpoint
                    left_point = self.end + perp_vector * (arrow_head_width / 2)
                    right_point = self.end - perp_vector * (arrow_head_width / 2)

                    # Calculate tip position extending outward from the endpoint
                    tip = self.end + unit_vector_shaft * arrow_head_len

                    # Create arrow head polygon path
                    head_path = QPainterPath()
                    head_path.moveTo(tip)
                    head_path.lineTo(left_point)
                    head_path.lineTo(right_point)
                    head_path.closeSubpath()

                    # Unite with arrow shaft
                    arrow_path = arrow_path.united(head_path)
        except Exception as e:
            pass
            return QPainterPath()

        return arrow_path

    def get_shadow_path(self):
        """Get the path with extensions for shadow rendering, extending 10px beyond start/end."""
        path = QPainterPath()

        # Check if this is a strand with transparent start or end circles
        is_transparent_start = False
        is_transparent_end = False
        
        # Check for transparent start circle
        start_circle_color = self.start_circle_stroke_color
        if start_circle_color and start_circle_color.alpha() == 0:
            is_transparent_start = True
            pass
        
        # Check for transparent end circle
        end_circle_color = self.end_circle_stroke_color
        if end_circle_color and end_circle_color.alpha() == 0:
            is_transparent_end = True
            pass

        if is_transparent_start:
            # If transparent start circle on AttachedStrand, don't extend
            extended_start = self.start
        else:
            # Original extension logic for other strands or non-transparent attached strands
            # Calculate vectors for direction at start and end
            # For start point, use the tangent direction from the start towards control_point1
            start_vector = self.control_point1 - self.start
            if start_vector.manhattanLength() > 0:
                # Normalize and extend by exactly 10 pixels using Euclidean length
                start_vector_length = math.sqrt(start_vector.x()**2 + start_vector.y()**2)
                # Avoid division by zero if length is extremely small
                if start_vector_length > 1e-6:
                    normalized_start_vector = start_vector / start_vector_length
                    extended_start = self.start - (normalized_start_vector * 10)
                else:
                    extended_start = QPointF(self.start.x() - 0, self.start.y()) # Default horizontal
            else:
                # Fallback if control point is at same position as start
                # Use direction from start to end instead
                fallback_vector = self.end - self.start
                if fallback_vector.manhattanLength() > 0:
                    fallback_length = math.sqrt(fallback_vector.x()**2 + fallback_vector.y()**2)
                    # Avoid division by zero if length is extremely small
                    if fallback_length > 1e-6:
                        normalized_fallback = fallback_vector / fallback_length
                        extended_start = self.start - (normalized_fallback * 10)
                    else:
                         extended_start = QPointF(self.start.x() - 0, self.start.y()) # Default horizontal
                else:
                    # If start and end are the same, use a default horizontal direction
                    extended_start = QPointF(self.start.x() - 0, self.start.y())

        # For end point, check if transparent end circle should skip shadow extension
        if is_transparent_end:
            # If transparent end circle, don't extend
            extended_end = self.end
        else:
            # Original extension logic for non-transparent end
            # For end point, use the tangent direction from control_point2 towards the end
            end_vector = self.end - self.control_point2
            if end_vector.manhattanLength() > 0:
                # Normalize and extend by exactly 10 pixels using Euclidean length
                end_vector_length = math.sqrt(end_vector.x()**2 + end_vector.y()**2)
                normalized_end_vector = end_vector / end_vector_length
                extended_end = self.end + (normalized_end_vector * 10)
            else:
                # Fallback if control point is at same position as end
                # Use direction from end to start instead
                fallback_vector = self.end - self.start
                if fallback_vector.manhattanLength() > 0:
                    fallback_length = math.sqrt(fallback_vector.x()**2 + fallback_vector.y()**2)
                    normalized_fallback = fallback_vector / fallback_length
                    extended_end = self.end + (normalized_fallback * 10)
                else:
                    # If start and end are the same, use a default horizontal direction
                    extended_end = QPointF(self.end.x() + 0, self.end.y())
            
        # Create the path with the extended points
        path.moveTo(self.start)

        # Only use the third control point if:
        # 1. The feature is enabled AND
        # 2. The control_point_center has been manually positioned
        if (hasattr(self, 'canvas') and self.canvas and 
            hasattr(self.canvas, 'enable_third_control_point') and 
            self.canvas.enable_third_control_point and
            hasattr(self, 'control_point_center_locked') and 
            self.control_point_center_locked):
            
            # Create a smooth spline incorporating all control points
            # Use the user's control points to guide the curve shape
            
            # Extract the key points we're working with
            p0 = self.start
            p1 = self.control_point1
            p2 = self.control_point_center
            p3 = self.control_point2
            p4 = self.end
            
            # For a smooth curve through 5 points, calculate intermediate control points
            # that ensure C1 continuity (smooth tangents) at the center point
            
            # Calculate tangent at the center point for smooth transition
            # This is the average direction between incoming and outgoing segments
            in_vector = p2 - p1
            out_vector = p3 - p2
            
            # Normalize and average for center tangent
            def normalize_vector(v):
                length = math.sqrt(v.x() * v.x() + v.y() * v.y())
                if length < 0.001:
                    return QPointF(0, 0)
                return QPointF(v.x() / length, v.y() / length)
            
            in_norm = normalize_vector(in_vector)
            out_norm = normalize_vector(out_vector)
            center_tangent = QPointF(
                (in_norm.x() + out_norm.x()) * 0.5,
                (in_norm.y() + out_norm.y()) * 0.5
            )
            
            # Calculate distances for scaling
            dist1 = math.sqrt((p1.x() - p0.x())**2 + (p1.y() - p0.y())**2)
            dist2 = math.sqrt((p2.x() - p1.x())**2 + (p2.y() - p1.y())**2)
            dist3 = math.sqrt((p3.x() - p2.x())**2 + (p3.y() - p2.y())**2)
            dist4 = math.sqrt((p4.x() - p3.x())**2 + (p4.y() - p3.y())**2)
            
            # Get curvature parameters to influence the curve
            base_fraction = getattr(self, 'control_point_base_fraction', 0.4)
            dist_multiplier = getattr(self, 'distance_multiplier', 1.2)
            exponent = getattr(self, 'curve_response_exponent', 1.5)
            
            # Each parameter has 100% independent influence on the curve
            # Use values directly from spinboxes without normalization
            # base_fraction range: 0.25-3.0 (use directly for influence)
            # Map to control point influence fractions
            frac1 = min(0.1 + (base_fraction * 0.3), 8.33)  # Direct scaling
            frac2 = min(0.05 + (base_fraction * 0.15), 3.77)  # Direct scaling
            
            # Distance boost: 1.0-10.0 range (use full range)
            # Apply distance multiplier directly
            frac1 = min(frac1 * dist_multiplier, 8.33)
            frac2 = min(frac2 * dist_multiplier, 8.33)
            
            # Apply exponent to shape the curve (1.0-3.0 range)
            # Direct power application for curve shaping
            if exponent != 1.0:
                # Direct exponential shaping: higher values = sharper curves
                frac1 = pow(frac1, 1.0 / exponent)  # Inverse power for more intuitive control
                frac2 = pow(frac2, 1.0 / exponent)
            
            # Apply bias control weights if enabled
            bias_triangle = 0.5  # Default neutral bias
            bias_circle = 0.5    # Default neutral bias
            
            if (hasattr(self, 'bias_control') and self.bias_control and
                hasattr(self.canvas, 'enable_curvature_bias_control') and 
                self.canvas.enable_curvature_bias_control):
                # Get the current bias values
                bias_triangle = self.bias_control.triangle_bias
                bias_circle = self.bias_control.circle_bias
            
            # Apply bias to control point positions
            # Bias affects how much influence each control point has on the curve
            # Triangle bias affects the first half, circle bias affects the second half
            
            # Modify frac1 and frac2 based on bias values
            # Bias range is 0.0 to 1.0, where 0.5 is neutral
            # Scale the fractions based on bias (0.0 = less influence, 1.0 = more influence)
            frac1_biased = frac1 * (0.5 + bias_triangle)  # Scale from 0.5x to 1.5x
            frac2_biased = frac2 * (0.5 + bias_circle)     # Scale from 0.5x to 1.5x
            
            # Create control points for smooth bezier segments
            # These ensure the curve passes smoothly through all 5 control points
            # Keep the curve from folding back past an end that has its control point on it
            start_reach = self._end_safe_reach(frac2 * (0.5 + bias_triangle), p1, p0)
            end_reach = self._end_safe_reach(frac2 * (0.5 + bias_circle), p3, p4)
            cp1 = QPointF(
                p0.x() + (p1.x() - p0.x()) * frac1_biased,
                p0.y() + (p1.y() - p0.y()) * frac1_biased
            )
            cp2 = QPointF(
                p2.x() - center_tangent.x() * dist2 * start_reach,
                p2.y() - center_tangent.y() * dist2 * start_reach
            )
            cp3 = QPointF(
                p2.x() + center_tangent.x() * dist3 * end_reach,
                p2.y() + center_tangent.y() * dist3 * end_reach
            )
            cp4 = QPointF(
                p4.x() + (p3.x() - p4.x()) * frac2_biased,
                p4.y() + (p3.y() - p4.y()) * frac2_biased
            )
            
            # First segment: start to center
            path.cubicTo(cp1, cp2, p2)
            
            # Second segment: center to end
            path.cubicTo(cp3, cp4, p4)
        else:
            # Standard cubic Bezier curve when third control point is disabled or not manually positioned
            # Match the logic from get_path() - check if control points are at default positions
            
            # Check if control points are at their default positions (both at start - not moved)
            cp1_at_start = (abs(self.control_point1.x() - self.start.x()) < 1.0 and 
                           abs(self.control_point1.y() - self.start.y()) < 1.0)
            cp2_at_start = (abs(self.control_point2.x() - self.start.x()) < 1.0 and 
                           abs(self.control_point2.y() - self.start.y()) < 1.0)
            
            if cp1_at_start and cp2_at_start:
                # Control points haven't been moved (both still at start) - draw a straight line
                path.lineTo(self.end)
            else:
                # Control points have been moved - treat as if there's a virtual 3rd control point
                # at the center between the two control points
                
                # Extract the key points
                p0 = self.start
                p1 = self.control_point1
                # Virtual center point between the two control points
                p2 = QPointF(
                    (self.control_point1.x() + self.control_point2.x()) / 2,
                    (self.control_point1.y() + self.control_point2.y()) / 2
                )
                p3 = self.control_point2
                p4 = self.end
                
                # Use the same logic as 3rd control point
                # Calculate tangent at the center point for smooth transition
                in_vector = p2 - p1
                out_vector = p3 - p2
                
                # Normalize and average for center tangent
                def normalize_vector(v):
                    length = math.sqrt(v.x() * v.x() + v.y() * v.y())
                    if length < 0.001:
                        return QPointF(0, 0)
                    return QPointF(v.x() / length, v.y() / length)
                
                in_norm = normalize_vector(in_vector)
                out_norm = normalize_vector(out_vector)
                center_tangent = QPointF(
                    (in_norm.x() + out_norm.x()) * 0.5,
                    (in_norm.y() + out_norm.y()) * 0.5
                )
                
                # Calculate distances for scaling
                dist1 = math.sqrt((p1.x() - p0.x())**2 + (p1.y() - p0.y())**2)
                dist2 = math.sqrt((p2.x() - p1.x())**2 + (p2.y() - p1.y())**2)
                dist3 = math.sqrt((p3.x() - p2.x())**2 + (p3.y() - p2.y())**2)
                dist4 = math.sqrt((p4.x() - p3.x())**2 + (p4.y() - p3.y())**2)
                
                # Get curvature parameters to influence the curve
                base_fraction = getattr(self, 'control_point_base_fraction', 0.4)
                dist_multiplier = getattr(self, 'distance_multiplier', 1.2)
                exponent = getattr(self, 'curve_response_exponent', 1.5)
                
                
                # Each parameter has 100% independent influence on the curve
                # Use values directly from spinboxes
                # base_fraction range: 0.25-10.0 (use directly)
                base_frac1 = min(0.1 + (base_fraction * 0.2), 2.34)  # Direct scaling
                base_frac2 = min(0.05 + (base_fraction * 0.1), 1.17)  # Direct scaling
                
                # Apply distance multiplier (1.0-10.0) directly
                frac1 = min(base_frac1 * dist_multiplier, 8.33)
                frac2 = min(base_frac2 * dist_multiplier, 8.33)
                
                # Apply exponent (1.0-3.0) to shape the curve
                if exponent != 1.0:
                    frac1 = pow(frac1, 1.0 / exponent)
                    frac2 = pow(frac2, 1.0 / exponent)
                
                # Create control points for smooth bezier segments
                # These ensure the curve passes smoothly through all 5 control points
                # Keep the curve from folding back past an end that has its control point on it
                start_reach = self._end_safe_reach(frac2, p1, p0)
                end_reach = self._end_safe_reach(frac2, p3, p4)
                cp1 = QPointF(
                    p0.x() + (p1.x() - p0.x()) * frac1,
                    p0.y() + (p1.y() - p0.y()) * frac1
                )
                cp2 = QPointF(
                    p2.x() - center_tangent.x() * dist2 * start_reach,
                    p2.y() - center_tangent.y() * dist2 * start_reach
                )
                cp3 = QPointF(
                    p2.x() + center_tangent.x() * dist3 * end_reach,
                    p2.y() + center_tangent.y() * dist3 * end_reach
                )
                cp4 = QPointF(
                    p4.x() + (p3.x() - p4.x()) * frac2,
                    p4.y() + (p3.y() - p4.y()) * frac2
                )
                
                # First segment: start to center
                path.cubicTo(cp1, cp2, p2)
                
                # Second segment: center to end
                path.cubicTo(cp3, cp4, p4)
        
        # Path already ends at the correct point
            
        return path

    # Largest inner-handle reach allowed toward an end whose control point sits on it.
    # With the triangle on the start (or the circle on the end) that end's outer handle
    # collapses onto the end point, so a reach above 1.0 pushes the curve past the end
    # and back; Qt strokes that fold as a half-disc with the end line cut through it.
    END_HANDLE_MAX_REACH = 0.95

    @staticmethod
    def _end_safe_reach(reach, handle, end_point):
        """Cap reach when handle is within 1 px of end_point."""
        if (abs(handle.x() - end_point.x()) < 1.0 and
                abs(handle.y() - end_point.y()) < 1.0):
            return min(reach, Strand.END_HANDLE_MAX_REACH)
        return reach

    def _build_curve_profile(self):
        """
        Compute control segment data for the current strand configuration.

        Returns:
            dict: A profile describing the curve with keys:
                - mode: 'line', 'single', or 'multi'
                - segments: list of dicts describing cubic segments
                - start: QPointF for the strand start
                - end: QPointF for the strand end
        """
        profile = {
            'mode': 'line',
            'segments': [],
            'start': self.start,
            'end': self.end
        }

        def normalize_vector(v):
            length = math.sqrt(v.x() * v.x() + v.y() * v.y())
            if length < 0.001:
                return QPointF(0, 0)
            return QPointF(v.x() / length, v.y() / length)

        third_enabled = (
            hasattr(self, 'canvas') and self.canvas and
            hasattr(self.canvas, 'enable_third_control_point') and
            self.canvas.enable_third_control_point
        )
        third_locked = third_enabled and hasattr(self, 'control_point_center_locked') and self.control_point_center_locked

        if third_locked:
            p0 = self.start
            p1 = self.control_point1
            p2 = self.control_point_center
            p3 = self.control_point2
            p4 = self.end

            in_vector = p2 - p1
            out_vector = p3 - p2

            in_norm = normalize_vector(in_vector)
            out_norm = normalize_vector(out_vector)
            center_tangent = QPointF(
                (in_norm.x() + out_norm.x()) * 0.5,
                (in_norm.y() + out_norm.y()) * 0.5
            )

            dist2 = math.sqrt((p2.x() - p1.x()) ** 2 + (p2.y() - p1.y()) ** 2)
            dist3 = math.sqrt((p3.x() - p2.x()) ** 2 + (p3.y() - p2.y()) ** 2)

            base_fraction = getattr(self, 'control_point_base_fraction', 0.4)
            dist_multiplier = getattr(self, 'distance_multiplier', 1.2)
            exponent = getattr(self, 'curve_response_exponent', 1.5)

            frac1 = min(0.1 + (base_fraction * 0.3), 8.33)
            frac2 = min(0.05 + (base_fraction * 0.15), 3.77)

            frac1 = min(frac1 * dist_multiplier, 8.33)
            frac2 = min(frac2 * dist_multiplier, 8.33)

            if exponent != 1.0:
                frac1 = pow(frac1, 1.0 / exponent)
                frac2 = pow(frac2, 1.0 / exponent)

            bias_triangle = 0.5
            bias_circle = 0.5

            if (hasattr(self, 'bias_control') and self.bias_control and
                hasattr(self.canvas, 'enable_curvature_bias_control') and
                self.canvas.enable_curvature_bias_control):
                bias_triangle = self.bias_control.triangle_bias
                bias_circle = self.bias_control.circle_bias

            frac1_biased = frac1 * (0.5 + bias_triangle)
            frac2_biased = frac2 * (0.5 + bias_circle)

            # Keep the curve from folding back past an end that has its control point on it
            start_reach = self._end_safe_reach(frac2 * (0.5 + bias_triangle), p1, p0)
            end_reach = self._end_safe_reach(frac2 * (0.5 + bias_circle), p3, p4)
            cp1 = QPointF(
                p0.x() + (p1.x() - p0.x()) * frac1_biased,
                p0.y() + (p1.y() - p0.y()) * frac1_biased
            )
            cp2 = QPointF(
                p2.x() - center_tangent.x() * dist2 * start_reach,
                p2.y() - center_tangent.y() * dist2 * start_reach
            )
            cp3 = QPointF(
                p2.x() + center_tangent.x() * dist3 * end_reach,
                p2.y() + center_tangent.y() * dist3 * end_reach
            )
            cp4 = QPointF(
                p4.x() + (p3.x() - p4.x()) * frac2_biased,
                p4.y() + (p3.y() - p4.y()) * frac2_biased
            )

            profile['mode'] = 'multi'
            profile['segments'] = [
                {
                    'p0': p0,
                    'cp1': cp1,
                    'cp2': cp2,
                    'p3': p2,
                    't_start': 0.0,
                    't_end': 0.5
                },
                {
                    'p0': p2,
                    'cp1': cp3,
                    'cp2': cp4,
                    'p3': p4,
                    't_start': 0.5,
                    't_end': 1.0
                }
            ]
            return profile

        cp1_at_start = (abs(self.control_point1.x() - self.start.x()) < 1.0 and
                        abs(self.control_point1.y() - self.start.y()) < 1.0)
        cp2_at_start = (abs(self.control_point2.x() - self.start.x()) < 1.0 and
                        abs(self.control_point2.y() - self.start.y()) < 1.0)

        if cp1_at_start and cp2_at_start:
            profile['mode'] = 'line'
            return profile

        p0 = self.start
        p1 = self.control_point1
        p2 = QPointF(
            (self.control_point1.x() + self.control_point2.x()) / 2,
            (self.control_point1.y() + self.control_point2.y()) / 2
        )
        p3 = self.control_point2
        p4 = self.end

        in_vector = p2 - p1
        out_vector = p3 - p2

        in_norm = normalize_vector(in_vector)
        out_norm = normalize_vector(out_vector)
        center_tangent = QPointF(
            (in_norm.x() + out_norm.x()) * 0.5,
            (in_norm.y() + out_norm.y()) * 0.5
        )

        dist2 = math.sqrt((p2.x() - p1.x()) ** 2 + (p2.y() - p1.y()) ** 2)
        dist3 = math.sqrt((p3.x() - p2.x()) ** 2 + (p3.y() - p2.y()) ** 2)

        base_fraction = getattr(self, 'control_point_base_fraction', 0.4)
        dist_multiplier = getattr(self, 'distance_multiplier', 1.2)
        exponent = getattr(self, 'curve_response_exponent', 1.5)

        base_frac1 = min(0.1 + (base_fraction * 0.2), 2.34)
        base_frac2 = min(0.05 + (base_fraction * 0.1), 1.17)

        frac1 = min(base_frac1 * dist_multiplier, 8.33)
        frac2 = min(base_frac2 * dist_multiplier, 8.33)

        if exponent != 1.0:
            frac1 = pow(frac1, 1.0 / exponent)
            frac2 = pow(frac2, 1.0 / exponent)

        bias_triangle = 0.5
        bias_circle = 0.5

        if (hasattr(self, 'bias_control') and self.bias_control and
            hasattr(self.canvas, 'enable_curvature_bias_control') and
            self.canvas.enable_curvature_bias_control):
            bias_triangle = self.bias_control.triangle_bias
            bias_circle = self.bias_control.circle_bias

        frac1_biased = frac1 * (0.5 + bias_triangle)
        frac2_biased = frac2 * (0.5 + bias_circle)

        # Keep the curve from folding back past an end that has its control point on it
        start_reach = self._end_safe_reach(frac2 * (0.5 + bias_triangle), p1, p0)
        end_reach = self._end_safe_reach(frac2 * (0.5 + bias_circle), p3, p4)
        cp1 = QPointF(
            p0.x() + (p1.x() - p0.x()) * frac1_biased,
            p0.y() + (p1.y() - p0.y()) * frac1_biased
        )
        cp2 = QPointF(
            p2.x() - center_tangent.x() * dist2 * start_reach,
            p2.y() - center_tangent.y() * dist2 * start_reach
        )
        cp3 = QPointF(
            p2.x() + center_tangent.x() * dist3 * end_reach,
            p2.y() + center_tangent.y() * dist3 * end_reach
        )
        cp4 = QPointF(
            p4.x() + (p3.x() - p4.x()) * frac2_biased,
            p4.y() + (p3.y() - p4.y()) * frac2_biased
        )

        profile['mode'] = 'multi'
        profile['segments'] = [
            {
                'p0': p0,
                'cp1': cp1,
                'cp2': cp2,
                'p3': p2,
                't_start': 0.0,
                't_end': 0.5
            },
            {
                'p0': p2,
                'cp1': cp3,
                'cp2': cp4,
                'p3': p4,
                't_start': 0.5,
                't_end': 1.0
            }
        ]
        return profile

    def get_path(self):
        """Get the path representing the strand as a cubic Bezier curve."""
        path = QPainterPath()
        path.moveTo(self.start)

        profile = self._build_curve_profile()

        if profile['mode'] == 'line':
            path.lineTo(profile['end'])
        elif profile['mode'] == 'single':
            segment = profile['segments'][0]
            path.cubicTo(segment['cp1'], segment['cp2'], segment['p3'])
        else:
            for segment in profile['segments']:
                path.cubicTo(segment['cp1'], segment['cp2'], segment['p3'])

        return path

    def get_selection_path(self):
        """Get the selection path for the entire rendered strand.

        Matches the exact drawn footprint: the body stroked to the full visible
        thickness (fill plus stroke on both sides, FlatCap like draw()), plus
        whatever is rendered at each end - the cap circle or the side line.

        Components are appended with WindingFill instead of combined with
        QPainterPath.united(). Qt's Boolean union can discard the body when an
        angled side-line touches its boundary exactly. All widths are read live,
        so per-strand width/stroke changes apply."""
        path = QPainterPath()
        path.setFillRule(Qt.WindingFill)
        for component in self.get_selection_paths():
            if not component.isEmpty():
                path.addPath(component)
        return path

    def get_body_selection_path(self):
        """Return the stroked body footprint without endpoint decorations."""
        styled = self.get_footprint_path()
        if not styled.isEmpty():
            return styled
        body_stroker = QPainterPathStroker()
        body_stroker.setWidth(self.width + self.stroke_width * 2)
        body_stroker.setJoinStyle(Qt.MiterJoin)
        body_stroker.setCapStyle(Qt.FlatCap)
        return body_stroker.createStroke(self.get_path())

    def get_selection_paths(self):
        """Return independently usable body/start/end selection footprints."""
        return (
            self.get_body_selection_path(),
            self.get_end_decoration_path(0),
            self.get_end_decoration_path(1),
        )

    def get_stroked_path(self, width: float) -> QPainterPath:
        """
        Get the path representing the strand as a stroked path with the given width.

        Args:
            width (float): The width of the strand.

        Returns:
            QPainterPath: The stroked path representing the strand with the specified width.
        """
        original_path = self.get_path()
        stroker = QPainterPathStroker()
        stroker.setWidth(width)
        stroked_path = stroker.createStroke(original_path)
        return stroked_path



    def boundingRect(self):
        """Return the bounding rectangle of the strand."""
        path = self.get_path()

        # Create a stroker for the stroke path with squared ends
        stroke_stroker = QPainterPathStroker()
        stroke_stroker.setWidth(self.width + self.stroke_width * 2)
        stroke_stroker.setJoinStyle(Qt.MiterJoin)
        stroke_stroker.setCapStyle(Qt.FlatCap)
        stroke_path = stroke_stroker.createStroke(path)

        # Start with the bounding rect of the stroke path
        bounding_rect = stroke_path.boundingRect()

        # A styled end may extend past the flat cap
        styled = self.get_footprint_path()
        if not styled.isEmpty():
            bounding_rect = bounding_rect.united(styled.boundingRect())

        # Include side lines in the bounding rect if they exist
        if hasattr(self, 'start_line_start') and hasattr(self, 'start_line_end'):
            start_line_rect = QRectF(self.start_line_start, self.start_line_end)
            bounding_rect = bounding_rect.united(start_line_rect)

        if hasattr(self, 'end_line_start') and hasattr(self, 'end_line_end'):
            end_line_rect = QRectF(self.end_line_start, self.end_line_end)
            bounding_rect = bounding_rect.united(end_line_rect)

        # Return the combined bounding rectangle
        return bounding_rect

    def point_at(self, t):
        """Compute a point on the Bézier curve at parameter t."""
        # If third control point is enabled, use a composite curve with two segments
        if (hasattr(self, 'canvas') and self.canvas and 
            hasattr(self.canvas, 'enable_third_control_point') and 
            self.canvas.enable_third_control_point and
            hasattr(self, 'control_point_center_locked') and 
            self.control_point_center_locked):
            
            # Use the same sophisticated curve construction as get_path
            p0 = self.start
            p1 = self.control_point1
            p2 = self.control_point_center
            p3 = self.control_point2
            p4 = self.end
            
            # Calculate tangents (same as in get_path)
            start_tangent = QPointF(p1.x() - p0.x(), p1.y() - p0.y())
            in_tangent = QPointF(p2.x() - p1.x(), p2.y() - p1.y())
            out_tangent = QPointF(p3.x() - p2.x(), p3.y() - p2.y())
            
            def normalize_vector(v):
                length = math.sqrt(v.x() * v.x() + v.y() * v.y())
                if length < 0.001:
                    return QPointF(0, 0)
                return QPointF(v.x() / length, v.y() / length)
            
            start_tangent_normalized = normalize_vector(start_tangent)
            in_tangent_normalized = normalize_vector(in_tangent)
            out_tangent_normalized = normalize_vector(out_tangent)
            
            center_tangent = QPointF(
                0.5 * in_tangent_normalized.x() + 0.5 * out_tangent_normalized.x(), 
                0.5 * in_tangent_normalized.y() + 0.5 * out_tangent_normalized.y()
            )
            center_tangent_normalized = normalize_vector(center_tangent)
            
            end_tangent = QPointF(p4.x() - p3.x(), p4.y() - p3.y())
            end_tangent_normalized = normalize_vector(end_tangent)
            
            # Calculate distances
            dist_p0_p1 = math.sqrt((p1.x() - p0.x())**2 + (p1.y() - p0.y())**2)
            dist_p1_p2 = math.sqrt((p2.x() - p1.x())**2 + (p2.y() - p1.y())**2)
            dist_p2_p3 = math.sqrt((p3.x() - p2.x())**2 + (p3.y() - p2.y())**2)
            dist_p3_p4 = math.sqrt((p4.x() - p3.x())**2 + (p4.y() - p3.y())**2)
            
            # Get control point influence parameters
            exponent = getattr(self, 'curve_response_exponent', 1.5)
            base_fraction = getattr(self, 'control_point_base_fraction', 0.4)
            dist_multiplier = getattr(self, 'distance_multiplier', 1.2)
            
            # Apply distance multiplier and exponential scaling
            boosted_dist_p0_p1 = dist_p0_p1 * dist_multiplier
            boosted_dist_p1_p2 = dist_p1_p2 * dist_multiplier
            boosted_dist_p2_p3 = dist_p2_p3 * dist_multiplier
            boosted_dist_p3_p4 = dist_p3_p4 * dist_multiplier
            
            max_dist = max(boosted_dist_p0_p1, boosted_dist_p1_p2, boosted_dist_p2_p3, boosted_dist_p3_p4, 1.0)
            scaled_dist_p0_p1 = (boosted_dist_p0_p1 / max_dist) ** exponent * boosted_dist_p0_p1
            scaled_dist_p1_p2 = (boosted_dist_p1_p2 / max_dist) ** exponent * boosted_dist_p1_p2
            scaled_dist_p2_p3 = (boosted_dist_p2_p3 / max_dist) ** exponent * boosted_dist_p2_p3
            scaled_dist_p3_p4 = (boosted_dist_p3_p4 / max_dist) ** exponent * boosted_dist_p3_p4
            
            # Calculate intermediate control points with combined influence
            cp1 = p0 + start_tangent_normalized * (scaled_dist_p0_p1 * base_fraction) if start_tangent_normalized.manhattanLength() > 1e-6 else p1
            cp2 = p2 - center_tangent_normalized * (scaled_dist_p1_p2 * base_fraction) if center_tangent_normalized.manhattanLength() > 1e-6 else p1
            cp3 = p2 + center_tangent_normalized * (scaled_dist_p2_p3 * base_fraction) if center_tangent_normalized.manhattanLength() > 1e-6 else p3
            cp4 = p4 - end_tangent_normalized * (scaled_dist_p3_p4 * base_fraction) if end_tangent_normalized.manhattanLength() > 1e-6 else p3
            
            if t <= 0.5:
                # First segment: start to center
                scaled_t = t * 2
                x = (
                    (1 - scaled_t) ** 3 * p0.x() +
                    3 * (1 - scaled_t) ** 2 * scaled_t * cp1.x() +
                    3 * (1 - scaled_t) * scaled_t ** 2 * cp2.x() +
                    scaled_t ** 3 * p2.x()
                )
                y = (
                    (1 - scaled_t) ** 3 * p0.y() +
                    3 * (1 - scaled_t) ** 2 * scaled_t * cp1.y() +
                    3 * (1 - scaled_t) * scaled_t ** 2 * cp2.y() +
                    scaled_t ** 3 * p2.y()
                )
            else:
                # Second segment: center to end
                scaled_t = (t - 0.5) * 2
                x = (
                    (1 - scaled_t) ** 3 * p2.x() +
                    3 * (1 - scaled_t) ** 2 * scaled_t * cp3.x() +
                    3 * (1 - scaled_t) * scaled_t ** 2 * cp4.x() +
                    scaled_t ** 3 * p4.x()
                )
                y = (
                    (1 - scaled_t) ** 3 * p2.y() +
                    3 * (1 - scaled_t) ** 2 * scaled_t * cp3.y() +
                    3 * (1 - scaled_t) * scaled_t ** 2 * cp4.y() +
                    scaled_t ** 3 * p4.y()
                )
            
            return QPointF(x, y)
        else:
            # Standard cubic Bézier with 2 control points
            p0, p1, p2, p3 = self.start, self.control_point1, self.control_point2, self.end

            # Ensure points are valid before calculation
            if p0 is None or p1 is None or p2 is None or p3 is None:
                 pass
                 return QPointF(0, 0) # Or handle error appropriately

            x = (
                (1 - t) ** 3 * p0.x() +
                3 * (1 - t) ** 2 * t * p1.x() +
                3 * (1 - t) * t ** 2 * p2.x() +
                t ** 3 * p3.x()
            )
            y = (
                (1 - t) ** 3 * p0.y() +
                3 * (1 - t) ** 2 * t * p1.y() +
                3 * (1 - t) * t ** 2 * p2.y() +
                t ** 3 * p3.y()
            )
            return QPointF(x, y)

    def calculate_cubic_tangent(self, t):
        """Calculate the tangent vector at a given t value of the Bezier curve."""
        profile = self._build_curve_profile()
        t = max(0.0, min(1.0, t))

        def cubic_derivative(p0, cp1, cp2, p3, u):
            return (
                3 * (1 - u) ** 2 * (cp1 - p0) +
                6 * (1 - u) * u * (cp2 - cp1) +
                3 * u ** 2 * (p3 - cp2)
            )

        if profile['mode'] == 'line':
            tangent = profile['end'] - profile['start']
            if tangent.manhattanLength() == 0:
                tangent = QPointF(0, 0)
            return tangent

        segments = profile['segments']
        if not segments:
            return QPointF(0, 0)

        tangent = QPointF(0, 0)
        for index, segment in enumerate(segments):
            if t <= segment['t_end'] or index == len(segments) - 1:
                span = segment['t_end'] - segment['t_start']
                local_t = 0.0 if span <= 0 else (t - segment['t_start']) / span
                local_t = max(0.0, min(1.0, local_t))
                tangent = cubic_derivative(segment['p0'], segment['cp1'], segment['cp2'], segment['p3'], local_t)
                if tangent.manhattanLength() == 0:
                    tangent = segment['p3'] - segment['p0']
                break

        if tangent.manhattanLength() == 0 and self.end is not None and self.start is not None:
            tangent = self.end - self.start

        return tangent

    def force_path_update(self):
        """Force the path to be recalculated without modifying control points."""
        # Clear any cached path
        if hasattr(self, '_path'):
            delattr(self, '_path')
        
        # Special handling for 3rd control point strands
        if (hasattr(self, 'canvas') and self.canvas and 
            hasattr(self.canvas, 'enable_third_control_point') and 
            self.canvas.enable_third_control_point and
            hasattr(self, 'control_point_center_locked') and 
            self.control_point_center_locked):
            # For 3rd control point strands, we need to ensure the curvature parameters
            # are properly applied to the curve calculation
            # The get_path() method will use these parameters when recalculating
            # Also call update_shape() to ensure all aspects are updated
            self.update_shape()
        else:
            # For regular strands, just recalculate the path
            self._path = self.get_path()
            # Update side lines
            self.update_side_line()
        
        # Force canvas redraw if we have a canvas reference
        if hasattr(self, 'canvas') and self.canvas:
            # Invalidate any cached bounding rects
            if hasattr(self, '_bounding_rect_cache'):
                delattr(self, '_bounding_rect_cache')
            # Force canvas update to redraw with new curvature settings
            self.canvas.update()
    
    def update_side_line(self):
        """Update side lines considering the curve's shape near the ends."""
        # IMPROVED: Smart tangent calculation for proper side line angles

        # Handle masked strands that have None control points
        if self.control_point1 is None or self.control_point2 is None:
            # For masked strands, use direct line from start to end
            tangent_start = self.end - self.start
            tangent_end = tangent_start
        else:
            # Sample the true curve tangent near the ends to match AttachedStrand behaviour
            t_start = 0.0001
            t_end = 0.9999
            tangent_start = self.calculate_cubic_tangent(t_start)
            tangent_end = self.calculate_cubic_tangent(t_end)

            if tangent_start.manhattanLength() < 0.001:
                # Still no direction - use direction to control points or end
                if (self.control_point1 - self.start).manhattanLength() > 0.001:
                    tangent_start = self.control_point1 - self.start
                elif (self.control_point2 - self.start).manhattanLength() > 0.001:
                    tangent_start = self.control_point2 - self.start
                else:
                    tangent_start = self.end - self.start

            if tangent_end.manhattanLength() < 0.001:
                # Still no direction - use direction from control points or start
                if (self.end - self.control_point2).manhattanLength() > 0.001:
                    tangent_end = self.end - self.control_point2
                elif (self.end - self.control_point1).manhattanLength() > 0.001:
                    tangent_end = self.end - self.control_point1
                else:
                    tangent_end = self.end - self.start

        # Additional safety check for zero tangents
        if tangent_start.manhattanLength() < 0.001:
            tangent_start = QPointF(1, 0)  # Default to horizontal
        if tangent_end.manhattanLength() < 0.001:
            tangent_end = QPointF(1, 0)  # Default to horizontal

        # Calculate angles of tangents
        angle_start = math.atan2(tangent_start.y(), tangent_start.x())
        angle_end = math.atan2(tangent_end.y(), tangent_end.x())

        # Perpendicular angles at start and end
        perp_angle_start = angle_start + math.pi / 2
        perp_angle_end = angle_end + math.pi / 2

        # Calculate the offset for the side lines
        half_total_width = (self.width + self.stroke_width * 2) / 2
        dx_start = half_total_width * math.cos(perp_angle_start)
        dy_start = half_total_width * math.sin(perp_angle_start)
        dx_end = half_total_width * math.cos(perp_angle_end)
        dy_end = half_total_width * math.sin(perp_angle_end)

        # Shift side lines to be outside the path area
        # Shift amount is half the stroke width, so the inner edge of the line touches the path end
        shift_dist = self.stroke_width / 2.0

        # Start shift: opposite to tangent direction (angle_start)
        # angle_start points "in" to the curve (tangent at t=0), so we add PI to go "out"
        shift_x_start = shift_dist * math.cos(angle_start + math.pi)
        shift_y_start = shift_dist * math.sin(angle_start + math.pi)
        start_center_x = self.start.x() + shift_x_start
        start_center_y = self.start.y() + shift_y_start

        # End shift: along tangent direction (angle_end)
        # angle_end points "out" of the curve (tangent at t=1 points forward), so we use it directly
        shift_x_end = shift_dist * math.cos(angle_end)
        shift_y_end = shift_dist * math.sin(angle_end)
        end_center_x = self.end.x() + shift_x_end
        end_center_y = self.end.y() + shift_y_end

        # Start side line positions
        self.start_line_start = QPointF(start_center_x - dx_start, start_center_y - dy_start)
        self.start_line_end = QPointF(start_center_x + dx_start, start_center_y + dy_start)

        # End side line positions
        self.end_line_start = QPointF(end_center_x - dx_end, end_center_y - dy_end)
        self.end_line_end = QPointF(end_center_x + dx_end, end_center_y + dy_end)

    def set_attachable(self, attachable):
        self.attachable = attachable
        self.update_shape()  # Assuming you have this method to update the strand's appearance
    def calculate_start_tangent(self):
        """
        Calculate the tangent angle at the start point of the Bézier curve.
        Returns the angle in radians.
        """
        # Use calculate_cubic_tangent to handle both 2 and 3 control point cases
        # This properly samples the curve at t=0.0001 to get accurate tangent
        # even when control_point1 is exactly at the start
        tangent = self.calculate_cubic_tangent(0.0001)

        # If tangent is zero (degenerate case), use fallback
        if tangent.manhattanLength() == 0:
            tangent = self.end - self.start

            # If still zero (start and end coincide), use default angle
            if tangent.manhattanLength() == 0:
                return 0.0

        return math.atan2(tangent.y(), tangent.x())

    def _suppress_highlight_in_view(self):
        """In view mode, optionally suppress the selection highlight (presentation/capture).

        The selection state itself is untouched; this only skips painting the
        highlight while the canvas is in View mode and the setting is enabled.
        """
        canvas = getattr(self, 'canvas', None)
        if canvas is None or not getattr(canvas, 'view_hide_highlight', False):
            return False
        current_mode = getattr(canvas, 'current_mode', None)
        return current_mode is not None and current_mode.__class__.__name__ == 'ViewMode'

    def _draw_unified_highlight(self, painter, path, stroke_path):
        """Draw the complete highlight as a single unified filled path (body + side lines)."""
        from attached_strand import AttachedStrand

        # --- Build body highlight path (possibly shortened) ---
        total_length = path.length()
        t_start_point = 5.0 if self.start_circle_stroke_color.alpha() == 0 else 0.0
        t_end_point = 5.0 if self.end_circle_stroke_color.alpha() == 0 else 0.0

        styled_footprint = self.highlight_footprint_path(t_start_point, t_end_point)
        if not styled_footprint.isEmpty():
            # Styled ends: the footprint already carries the cap and the band
            # (an unstyled end with a transparent circle is trimmed like below)
            body_stroke_path = styled_footprint
        elif (self.start_circle_stroke_color.alpha() == 0 or self.end_circle_stroke_color.alpha() == 0) and total_length > 10:
            t_start = path.percentAtLength(t_start_point)
            t_end = path.percentAtLength(total_length - t_end_point)
            highlight_path = QPainterPath()
            num_samples = 50
            for i in range(num_samples + 1):
                t = t_start + (t_end - t_start) * (i / num_samples)
                point = path.pointAtPercent(t)
                if i == 0:
                    highlight_path.moveTo(point)
                else:
                    highlight_path.lineTo(point)
            body_stroker = QPainterPathStroker()
            body_stroker.setWidth(self.width + self.stroke_width * 2)
            body_stroker.setJoinStyle(Qt.RoundJoin)
            body_stroker.setCapStyle(Qt.FlatCap)
            body_stroke_path = body_stroker.createStroke(highlight_path)
        else:
            body_stroke_path = stroke_path

        # Convert body outline to filled path (stroke of stroke)
        outline_stroker = QPainterPathStroker()
        outline_stroker.setWidth(10)
        outline_stroker.setJoinStyle(Qt.MiterJoin)
        outline_stroker.setCapStyle(Qt.FlatCap)
        body_highlight = outline_stroker.createStroke(body_stroke_path)

        # --- Build unified highlight path ---
        combined_highlight = QPainterPath()
        combined_highlight.setFillRule(Qt.WindingFill)
        combined_highlight.addPath(body_highlight)

        # --- Side lines (only for regular strands, not attached) ---
        if not hasattr(self, 'parent'):
            highlight_pen_thickness = 10
            black_half_width = (self.width + self.stroke_width * 2) / 2
            highlight_half_width = black_half_width + (highlight_pen_thickness / 2)

            tangent_start = self.calculate_cubic_tangent(0.0001)
            tangent_end = self.calculate_cubic_tangent(0.9999)
            if tangent_start.manhattanLength() == 0:
                tangent_start = self.end - self.start
            if tangent_end.manhattanLength() == 0:
                tangent_end = self.start - self.end

            angle_start = math.atan2(tangent_start.y(), tangent_start.x())
            angle_end = math.atan2(tangent_end.y(), tangent_end.x())
            perp_angle_start = angle_start + math.pi / 2
            perp_angle_end = angle_end + math.pi / 2

            shift_dist = self.stroke_width / 2.0

            # Start side line
            if (self.start_line_visible and not self.has_circles[0] and self.start_circle_stroke_color.alpha() != 0
                    and not self._end_style_active(0)):
                shift_x = shift_dist * math.cos(angle_start + math.pi)
                shift_y = shift_dist * math.sin(angle_start + math.pi)
                cx = self.start.x() + shift_x
                cy = self.start.y() + shift_y
                dx = highlight_half_width * math.cos(perp_angle_start)
                dy = highlight_half_width * math.sin(perp_angle_start)

                line_path = QPainterPath()
                line_path.moveTo(QPointF(cx - dx, cy - dy))
                line_path.lineTo(QPointF(cx + dx, cy + dy))
                line_stroker = QPainterPathStroker()
                line_stroker.setWidth(self.stroke_width + 10)
                line_stroker.setCapStyle(Qt.FlatCap)
                combined_highlight.addPath(line_stroker.createStroke(line_path))

            # End side line
            if (self.end_line_visible and not self.has_circles[1] and self.end_circle_stroke_color.alpha() != 0
                    and not self._end_style_active(1)):
                shift_x = shift_dist * math.cos(angle_end)
                shift_y = shift_dist * math.sin(angle_end)
                cx = self.end.x() + shift_x
                cy = self.end.y() + shift_y
                dx = highlight_half_width * math.cos(perp_angle_end)
                dy = highlight_half_width * math.sin(perp_angle_end)

                line_path = QPainterPath()
                line_path.moveTo(QPointF(cx - dx, cy - dy))
                line_path.lineTo(QPointF(cx + dx, cy + dy))
                line_stroker = QPainterPathStroker()
                line_stroker.setWidth(self.stroke_width + 10)
                line_stroker.setCapStyle(Qt.FlatCap)
                combined_highlight.addPath(line_stroker.createStroke(line_path))

        # --- Start C-shape ---
        if (self.has_circles[0]
            and self.start_circle_stroke_color.alpha() > 0
            and (
                any(isinstance(child, AttachedStrand) and child.start == self.start for child in self.attached_strands)
                or (getattr(self, 'closed_connections', None) and self.closed_connections[0])
            )):

            tangent = self.calculate_cubic_tangent(0.0001)
            if tangent.manhattanLength() == 0:
                tangent = self.end - self.start
            angle = math.atan2(tangent.y(), tangent.x())
            total_diameter = self.width + self.stroke_width * 2
            circle_radius = total_diameter / 2
            highlight_radius = circle_radius + 5

            mask_rect = QPainterPath()
            rect_w = total_diameter * 2
            rect_h = total_diameter * 2
            mask_rect.addRect(0, -rect_h / 2, rect_w, rect_h)
            transform = QTransform()
            transform.translate(self.start.x(), self.start.y())
            transform.rotate(math.degrees(angle))
            mask_rect = transform.map(mask_rect)

            _pt0 = self._partner_cap_dims(0)[0]
            if _pt0 is None:
                outer_circle = QPainterPath()
                outer_circle.addEllipse(self.start, circle_radius, circle_radius)
                highlight_circle = QPainterPath()
                highlight_circle.addEllipse(self.start, highlight_radius, highlight_radius)
            else:
                outer_circle = self._rotated_ellipse(self.start, angle, _pt0 / 2.0, circle_radius)
                highlight_circle = self._rotated_ellipse(self.start, angle, _pt0 / 2.0 + 5, highlight_radius)
            ring_path = highlight_circle.subtracted(mask_rect).subtracted(outer_circle)
            combined_highlight.addPath(ring_path)

        # --- End C-shape ---
        if (self.has_circles[1]
            and self.end_circle_stroke_color.alpha() > 0
            and (
                any(isinstance(child, AttachedStrand) and child.start == self.end for child in self.attached_strands)
                or (getattr(self, 'closed_connections', None) and self.closed_connections[1])
            )):

            tangent = self.calculate_cubic_tangent(0.9999)
            if tangent.manhattanLength() == 0:
                tangent = self.end - self.start
            angle_end = math.atan2(tangent.y(), tangent.x())
            total_d = self.width + self.stroke_width * 2
            radius = total_d / 2
            highlight_radius = radius + 5

            mask = QPainterPath()
            rect_w = total_d * 2
            rect_h = total_d * 2
            mask.addRect(0, -rect_h / 2, rect_w, rect_h)
            tr = QTransform().translate(self.end.x(), self.end.y())
            tr.rotate(math.degrees(angle_end - math.pi))
            mask = tr.map(mask)

            _pt1 = self._partner_cap_dims(1)[0]
            if _pt1 is None:
                outer = QPainterPath()
                outer.addEllipse(self.end, radius, radius)
                highlight_circle = QPainterPath()
                highlight_circle.addEllipse(self.end, highlight_radius, highlight_radius)
            else:
                outer = self._rotated_ellipse(self.end, angle_end, _pt1 / 2.0, radius)
                highlight_circle = self._rotated_ellipse(self.end, angle_end, _pt1 / 2.0 + 5, highlight_radius)
            ring_path = highlight_circle.subtracted(mask).subtracted(outer)
            combined_highlight.addPath(ring_path)

        # --- Draw unified highlight ---
        painter.setPen(Qt.NoPen)
        painter.setBrush(self.highlight_color)
        painter.drawPath(combined_highlight)
        # Masks drawn after this strand keep clear of it
        from shader_utils import note_painted_highlight
        note_painted_highlight(painter, self, combined_highlight)

    def draw(self, painter, skip_painter_setup=False):
        """Draw the strand, and the unfolded start caps of its attached
        strands that are drawn at its layer (shader_utils.lowered_start_cap)."""
        from shader_utils import draw_with_lowered_cap
        draw_with_lowered_cap(painter, self, lambda: self._draw_self(painter, skip_painter_setup))

    def _draw_self(self, painter, skip_painter_setup=False):
        painter.save() # <<<< SAVE 1 (Top Level)
        try:
            if not skip_painter_setup:
                RenderUtils.setup_painter(painter, enable_high_quality=True)

            # Check zoom factor and use direct drawing when zoomed
            zoom_factor = getattr(self.canvas, 'zoom_factor', 1.0) if hasattr(self, 'canvas') else 1.0
        
            # When zoomed (either in or out) OR panned, use direct drawing without temporary
            # image optimization to avoid clipping issues that can occur with bounds calculations
            is_panned = False
            if hasattr(self, 'canvas') and self.canvas:
                pan_x = getattr(self.canvas, 'pan_offset_x', 0)
                pan_y = getattr(self.canvas, 'pan_offset_y', 0)
                is_panned = (pan_x != 0 or pan_y != 0)
            if zoom_factor != 1.0 or is_panned:
                # logging.info(f"[Strand.draw] Zoomed ({zoom_factor}), using direct drawing without temp image optimization")
                self._draw_direct(painter)
                return

            # --- START: Handle hidden state ---
            if self.is_hidden:
                # Draw arrow shadow first if arrow casts shadow is enabled
                if getattr(self, 'full_arrow_visible', False) and getattr(self, 'arrow_casts_shadow', False):
                    painter.save()
                    try:
                        from shader_utils import draw_strand_shadow
                        # Draw arrow shadow even when strand is hidden
                        shadow_color = None
                        if hasattr(self, 'canvas') and self.canvas and hasattr(self.canvas, 'default_shadow_color'):
                            shadow_color = self.canvas.default_shadow_color
                            self.shadow_color = QColor(shadow_color)

                        draw_strand_shadow(painter, self, shadow_color,
                                          num_steps=self.canvas.num_steps if hasattr(self.canvas, 'num_steps') else 3,
                                          max_blur_radius=self.canvas.max_blur_radius if hasattr(self.canvas, 'max_blur_radius') else 29.99)
                    except Exception as e:
                        pass
                    finally:
                        painter.restore()

                # --- NEW: Draw full strand arrow when strand is hidden ---
                if getattr(self, 'full_arrow_visible', False):
                    painter.save()
                    try:

                        # --- Draw Arrowhead extending outward from the endpoint ---
                        arrow_head_len = getattr(self.canvas, 'arrow_head_length', 20)
                        arrow_head_width = getattr(self.canvas, 'arrow_head_width', 10)

                        # Use custom arrow color if set, otherwise default to strand color
                        default_arrow_head_fill_color = self.color if self.color else QColor(Qt.black)
                        if hasattr(self, 'arrow_color'):
                            arrow_head_fill_color = self.arrow_color
                        else:
                            arrow_head_fill_color = self.canvas.default_arrow_fill_color if hasattr(self.canvas, 'use_default_arrow_color') and not self.canvas.use_default_arrow_color else default_arrow_head_fill_color

                        # Apply transparency if set
                        if hasattr(self, 'arrow_transparency'):
                            transparency = self.arrow_transparency / 100.0  # Convert from percentage to 0-1
                            arrow_head_fill_color = QColor(arrow_head_fill_color)
                            arrow_head_fill_color.setAlphaF(transparency)
                
                        arrow_head_border_pen = QPen(self.stroke_color, getattr(self.canvas, 'arrow_head_stroke_width', 4))
                        arrow_head_border_pen.setJoinStyle(Qt.MiterJoin)
                        arrow_head_border_pen.setCapStyle(Qt.FlatCap)

                        # Calculate the tangent at the endpoint to determine arrow direction
                        # Use a point very close to the end to get the tangent
                        tangent_at_end = self.calculate_cubic_tangent(0.999)
                        len_at_end = math.hypot(tangent_at_end.x(), tangent_at_end.y())
                
                        if len_at_end > 0:
                            # Unit vector pointing along the curve at the endpoint
                            unit_vector_shaft = QPointF(tangent_at_end.x() / len_at_end, tangent_at_end.y() / len_at_end)
                    
                            # Perpendicular vector to the shaft direction (for arrow width)
                            perp_vector = QPointF(-unit_vector_shaft.y(), unit_vector_shaft.x())

                            # Calculate the two base corners at the endpoint
                            left_point = self.end + perp_vector * (arrow_head_width / 2)
                            right_point = self.end - perp_vector * (arrow_head_width / 2)

                            # Calculate tip position extending outward from the endpoint
                            # The tip should be arrow_head_len away from the endpoint along the shaft direction
                            tip = self.end + unit_vector_shaft * arrow_head_len
                    
                            # --- Draw Shaft (the entire strand path) ---
                            full_arrow_shaft_line_width = getattr(self.canvas, 'arrow_line_width', 10)
                            # Use custom arrow color for shaft if set
                            shaft_color = getattr(self, 'arrow_color', self.stroke_color)
                            if hasattr(self, 'arrow_transparency'):
                                shaft_color = QColor(shaft_color)
                                shaft_color.setAlphaF(self.arrow_transparency / 100.0)

                            # Use the exact strand path as the shaft
                            shaft_path = self.get_path()  # This uses all the control points and bias settings

                            # Draw the shaft with pattern (entire strand path)
                            self.draw_arrow_shaft_with_pattern(painter, shaft_path, shaft_color, full_arrow_shaft_line_width)
                            # --- End Shaft ---
                    
                            # Create the arrow polygon
                            arrow_head_poly = QPolygonF([tip, left_point, right_point])

                            # Fill the arrow with optional texture (only if arrow head is visible)
                            if getattr(self, 'arrow_head_visible', True):
                                painter.setPen(Qt.NoPen)
                                self.apply_arrow_texture_brush(painter, arrow_head_fill_color)
                                painter.drawPolygon(arrow_head_poly)

                            # Draw the border (only if arrow head is visible)
                            if getattr(self, 'arrow_head_visible', True):
                                painter.setPen(arrow_head_border_pen)
                                painter.setBrush(Qt.NoBrush)
                                painter.drawPolygon(arrow_head_poly)
                    finally:
                        painter.restore()

                # --- NEW: Draw dashed extension lines when hidden ---
                ext_len_hidden = getattr(self.canvas, 'extension_length', 100)
                dash_count_hidden = getattr(self.canvas, 'extension_dash_count', 10)
                dash_width_hidden = getattr(self.canvas, 'extension_dash_width', self.stroke_width)
                dash_seg_hidden = ext_len_hidden / (2 * dash_count_hidden) if dash_count_hidden > 0 else ext_len_hidden
                dash_gap_hidden = getattr(self.canvas, 'extension_dash_gap_length', dash_seg_hidden)
                dash_gap_hidden = -dash_gap_hidden
            
                side_color_hidden_dash = QColor(self.stroke_color)
                if self.color:
                    side_color_hidden_dash.setAlpha(self.color.alpha())
                else:
                    side_color_hidden_dash.setAlpha(255)

                dash_pen_hidden_ext = QPen(side_color_hidden_dash, dash_width_hidden, Qt.CustomDashLine)
                pattern_len_hidden_ext = dash_seg_hidden / dash_width_hidden if dash_width_hidden > 0 else dash_seg_hidden
                dash_pen_hidden_ext.setDashPattern([pattern_len_hidden_ext, pattern_len_hidden_ext])
                dash_pen_hidden_ext.setCapStyle(Qt.FlatCap)

                # Check shadow-only mode
                shadow_only_mode = getattr(self, 'shadow_only', False)

                if getattr(self, 'start_extension_visible', False) or getattr(self, 'end_extension_visible', False):
                    painter.save()
                    try:
                        painter.setPen(dash_pen_hidden_ext)
                        if getattr(self, 'start_extension_visible', False) and not shadow_only_mode:
                            tangent_hidden_start_ext = self.calculate_cubic_tangent(0.0001)
                            length_hidden_start_ext = math.hypot(tangent_hidden_start_ext.x(), tangent_hidden_start_ext.y())
                            if length_hidden_start_ext:
                                unit_hidden_start_ext = QPointF(tangent_hidden_start_ext.x()/length_hidden_start_ext, tangent_hidden_start_ext.y()/length_hidden_start_ext)
                                raw_end_hidden_start_ext = QPointF(self.start.x() - unit_hidden_start_ext.x()*ext_len_hidden, self.start.y() - unit_hidden_start_ext.y()*ext_len_hidden)
                                start_pt_hidden_start_ext = QPointF(self.start.x() + unit_hidden_start_ext.x()*dash_gap_hidden, self.start.y() + unit_hidden_start_ext.y()*dash_gap_hidden)
                                end_pt_hidden_start_ext = QPointF(raw_end_hidden_start_ext.x() + unit_hidden_start_ext.x()*dash_gap_hidden, raw_end_hidden_start_ext.y() + unit_hidden_start_ext.y()*dash_gap_hidden)
                                painter.drawLine(start_pt_hidden_start_ext, end_pt_hidden_start_ext)
                        if getattr(self, 'end_extension_visible', False) and not shadow_only_mode:
                            tangent_hidden_end_ext = self.calculate_cubic_tangent(0.9999)
                            length_hidden_end_ext = math.hypot(tangent_hidden_end_ext.x(), tangent_hidden_end_ext.y())
                            if length_hidden_end_ext:
                                unit_hidden_end_ext = QPointF(tangent_hidden_end_ext.x()/length_hidden_end_ext, tangent_hidden_end_ext.y()/length_hidden_end_ext)
                                raw_end_hidden_end_ext = QPointF(self.end.x() + unit_hidden_end_ext.x()*ext_len_hidden, self.end.y() + unit_hidden_end_ext.y()*ext_len_hidden)
                                start_pt_hidden_end_ext = QPointF(self.end.x() - unit_hidden_end_ext.x()*dash_gap_hidden, self.end.y() - unit_hidden_end_ext.y()*dash_gap_hidden)
                                end_pt_hidden_end_ext = QPointF(raw_end_hidden_end_ext.x() - unit_hidden_end_ext.x()*dash_gap_hidden, raw_end_hidden_end_ext.y() - unit_hidden_end_ext.y()*dash_gap_hidden)
                                painter.drawLine(start_pt_hidden_end_ext, end_pt_hidden_end_ext)
                    finally:
                        painter.restore()

                # --- NEW: Draw individual start/end arrows when hidden ---
                arrow_len_hidden_indiv = getattr(self.canvas, 'arrow_head_length', 20)
                arrow_width_hidden_indiv = getattr(self.canvas, 'arrow_head_width', 10)
                arrow_gap_length_hidden_indiv = getattr(self.canvas, 'arrow_gap_length', 10)
                arrow_line_length_hidden_indiv = getattr(self.canvas, 'arrow_line_length', 20)
                arrow_line_width_hidden_indiv = getattr(self.canvas, 'arrow_line_width', 10)
            
                default_fill_color_hidden_indiv = self.color if self.color else QColor(Qt.black)
                fill_color_hidden_indiv = self.canvas.default_arrow_fill_color if hasattr(self.canvas, 'use_default_arrow_color') and not self.canvas.use_default_arrow_color else default_fill_color_hidden_indiv
            
                border_pen_hidden_indiv = QPen(self.stroke_color, getattr(self.canvas, 'arrow_head_stroke_width', 4))
                border_pen_hidden_indiv.setJoinStyle(Qt.MiterJoin)
                border_pen_hidden_indiv.setCapStyle(Qt.FlatCap)

                if getattr(self, 'start_arrow_visible', False) or getattr(self, 'end_arrow_visible', False):
                    painter.save()
                    try:
                        if getattr(self, 'start_arrow_visible', False):
                            tangent_s_hidden_indiv = self.calculate_cubic_tangent(0.0001)
                            len_s_hidden_indiv = math.hypot(tangent_s_hidden_indiv.x(), tangent_s_hidden_indiv.y())
                            if len_s_hidden_indiv:
                                unit_s_hidden_indiv = QPointF(tangent_s_hidden_indiv.x() / len_s_hidden_indiv, tangent_s_hidden_indiv.y() / len_s_hidden_indiv)
                                arrow_dir_s_hidden_indiv = QPointF(-unit_s_hidden_indiv.x(), -unit_s_hidden_indiv.y())
                                shaft_start_s_hidden_indiv = QPointF(self.start.x() + arrow_dir_s_hidden_indiv.x() * arrow_gap_length_hidden_indiv, self.start.y() + arrow_dir_s_hidden_indiv.y() * arrow_gap_length_hidden_indiv)
                                shaft_end_s_hidden_indiv = QPointF(shaft_start_s_hidden_indiv.x() + arrow_dir_s_hidden_indiv.x() * arrow_line_length_hidden_indiv, shaft_start_s_hidden_indiv.y() + arrow_dir_s_hidden_indiv.y() * arrow_line_length_hidden_indiv)
                                line_pen_s_hidden_indiv = QPen(self.stroke_color, arrow_line_width_hidden_indiv)
                                line_pen_s_hidden_indiv.setCapStyle(Qt.FlatCap)
                                painter.setPen(line_pen_s_hidden_indiv)
                                painter.setBrush(Qt.NoBrush)
                                painter.drawLine(shaft_start_s_hidden_indiv, shaft_end_s_hidden_indiv)
                                base_center_s_hidden_indiv = shaft_end_s_hidden_indiv
                                tip_s_hidden_indiv = QPointF(base_center_s_hidden_indiv.x() + arrow_dir_s_hidden_indiv.x() * arrow_len_hidden_indiv, base_center_s_hidden_indiv.y() + arrow_dir_s_hidden_indiv.y() * arrow_len_hidden_indiv)
                                perp_s_hidden_indiv = QPointF(-arrow_dir_s_hidden_indiv.y(), arrow_dir_s_hidden_indiv.x())
                                left_s_hidden_indiv = QPointF(base_center_s_hidden_indiv.x() + perp_s_hidden_indiv.x() * arrow_width_hidden_indiv / 2, base_center_s_hidden_indiv.y() + perp_s_hidden_indiv.y() * arrow_width_hidden_indiv / 2)
                                right_s_hidden_indiv = QPointF(base_center_s_hidden_indiv.x() - perp_s_hidden_indiv.x() * arrow_width_hidden_indiv / 2, base_center_s_hidden_indiv.y() - perp_s_hidden_indiv.y() * arrow_width_hidden_indiv / 2)
                                arrow_poly_s_hidden_indiv = QPolygonF([tip_s_hidden_indiv, left_s_hidden_indiv, right_s_hidden_indiv])
                                painter.setPen(Qt.NoPen)
                                painter.setBrush(fill_color_hidden_indiv)
                                painter.drawPolygon(arrow_poly_s_hidden_indiv)
                                painter.setPen(border_pen_hidden_indiv)
                                painter.setBrush(Qt.NoBrush)
                                painter.drawPolygon(arrow_poly_s_hidden_indiv)
                        if getattr(self, 'end_arrow_visible', False):
                            tangent_e_hidden_indiv = self.calculate_cubic_tangent(0.9999)
                            len_e_hidden_indiv = math.hypot(tangent_e_hidden_indiv.x(), tangent_e_hidden_indiv.y())
                            if len_e_hidden_indiv:
                                unit_e_hidden_indiv = QPointF(tangent_e_hidden_indiv.x() / len_e_hidden_indiv, tangent_e_hidden_indiv.y() / len_e_hidden_indiv)
                                arrow_dir_e_hidden_indiv = QPointF(unit_e_hidden_indiv.x(), unit_e_hidden_indiv.y())
                                shaft_start_e_hidden_indiv = QPointF(self.end.x() + arrow_dir_e_hidden_indiv.x() * arrow_gap_length_hidden_indiv, self.end.y() + arrow_dir_e_hidden_indiv.y() * arrow_gap_length_hidden_indiv)
                                shaft_end_e_hidden_indiv = QPointF(shaft_start_e_hidden_indiv.x() + arrow_dir_e_hidden_indiv.x() * arrow_line_length_hidden_indiv, shaft_start_e_hidden_indiv.y() + arrow_dir_e_hidden_indiv.y() * arrow_line_length_hidden_indiv)
                                line_pen_e_hidden_indiv = QPen(self.stroke_color, arrow_line_width_hidden_indiv)
                                line_pen_e_hidden_indiv.setCapStyle(Qt.FlatCap)
                                painter.setPen(line_pen_e_hidden_indiv)
                                painter.setBrush(Qt.NoBrush)
                                painter.drawLine(shaft_start_e_hidden_indiv, shaft_end_e_hidden_indiv)
                                base_center_e_hidden_indiv = shaft_end_e_hidden_indiv
                                tip_e_hidden_indiv = QPointF(base_center_e_hidden_indiv.x() + arrow_dir_e_hidden_indiv.x() * arrow_len_hidden_indiv, base_center_e_hidden_indiv.y() + arrow_dir_e_hidden_indiv.y() * arrow_len_hidden_indiv)
                                perp_e_hidden_indiv = QPointF(-arrow_dir_e_hidden_indiv.y(), arrow_dir_e_hidden_indiv.x())
                                left_e_hidden_indiv = QPointF(base_center_e_hidden_indiv.x() + perp_e_hidden_indiv.x() * arrow_width_hidden_indiv / 2, base_center_e_hidden_indiv.y() + perp_e_hidden_indiv.y() * arrow_width_hidden_indiv / 2)
                                right_e_hidden_indiv = QPointF(base_center_e_hidden_indiv.x() - perp_e_hidden_indiv.x() * arrow_width_hidden_indiv / 2, base_center_e_hidden_indiv.y() - perp_e_hidden_indiv.y() * arrow_width_hidden_indiv / 2)
                                arrow_poly_e_hidden_indiv = QPolygonF([tip_e_hidden_indiv, left_e_hidden_indiv, right_e_hidden_indiv])
                                painter.setPen(Qt.NoPen)
                                painter.setBrush(fill_color_hidden_indiv)
                                painter.drawPolygon(arrow_poly_e_hidden_indiv)
                                painter.setPen(border_pen_hidden_indiv)
                                painter.setBrush(Qt.NoBrush)
                                painter.drawPolygon(arrow_poly_e_hidden_indiv)
                    finally:
                        painter.restore()

                return # Arrow and extensions drawn (if requested); skip drawing strand body
            # --- END: Handle hidden state ---

            # Note: Shadow-only mode handled later - need to cast shadows first

            # Check shadow-only mode for non-hidden strands as well
            shadow_only_mode = getattr(self, 'shadow_only', False)

            # Import necessary classes locally to avoid potential circular imports
            from masked_strand import MaskedStrand
            from attached_strand import AttachedStrand # Added import

            # Get the path representing the strand as a cubic Bézier curve
            path = self.get_path()

            # Create a stroker for the stroke path with squared ends
            stroke_stroker = QPainterPathStroker()
            stroke_stroker.setWidth(self.width + self.stroke_width * 2)
            stroke_stroker.setJoinStyle(Qt.MiterJoin)
            stroke_stroker.setCapStyle(Qt.FlatCap)  # Use FlatCap for squared ends
            stroke_path = stroke_stroker.createStroke(path)
            stroke_path.setFillRule(Qt.WindingFill)
            # Stylized free ends replace the flat cap with their own footprint
            _end_geometry = self._end_geometry()
            if _end_geometry is not None:
                # Uncut extended body; the cut is applied as a clip when painting
                stroke_path = QPainterPath(_end_geometry.body)
                stroke_path.setFillRule(Qt.WindingFill)

            # Draw shadow for overlapping strands - using the utility function
            # Reduced high-frequency logging for performance
            # logging.info(f"Strand {self.layer_name}: Before shadow save()")
            painter.save() # SAVE 2
            try:
                # Import is inside try block to handle potential import errors
                from shader_utils import draw_strand_shadow, draw_circle_shadow

                # Only draw shadows if this strand should draw its own shadow
                if not hasattr(self, 'should_draw_shadow') or self.should_draw_shadow:
                    # Skip shadow if shadow_selected_only is enabled and this is not the selected strand
                    _canvas = getattr(self, 'canvas', None)
                    if (_canvas and getattr(_canvas, 'shadow_selected_only', False) and
                        self is not getattr(_canvas, 'selected_strand', None) and
                        self is not getattr(_canvas, 'selected_attached_strand', None)):
                        pass  # Skip shadow for non-selected strands
                    else:
                        # Use canvas's shadow color if available
                        shadow_color = None
                        if hasattr(self, 'canvas') and self.canvas and hasattr(self.canvas, 'default_shadow_color'):
                            shadow_color = self.canvas.default_shadow_color
                            # Ensure the strand's shadow color is also updated for future reference
                            self.shadow_color = QColor(shadow_color)

                        draw_strand_shadow(painter, self, shadow_color,
                                          num_steps=self.canvas.num_steps if hasattr(self.canvas, 'num_steps') else 3,
                                          max_blur_radius=self.canvas.max_blur_radius if hasattr(self.canvas, 'max_blur_radius') else 29.99)

                        # Draw circle shadows if this strand has circles
                        if hasattr(self, 'has_circles') and any(self.has_circles):
                            draw_circle_shadow(painter, self, shadow_color)
            except Exception as e:
                # Log the error but continue with the rendering
                pass
            finally:
                painter.restore() # RESTORE 2
            # Reduced high-frequency logging for performance
            # logging.info(f"Strand {self.layer_name}: After shadow restore()")

            # Draw dashed extension lines under the strand (below base paths)
            painter.save()
            try:
                # Setup extension parameters from canvas or defaults
                ext_len = getattr(self.canvas, 'extension_length', 100)
                dash_count = getattr(self.canvas, 'extension_dash_count', 10)
                line_w = getattr(self.canvas, 'extension_dash_width', self.stroke_width)
                dash_seg = ext_len / (2 * dash_count) if dash_count > 0 else ext_len
                # Extension color same as side color with original alpha
                ext_color = QColor(self.stroke_color)
                ext_color.setAlpha(self.color.alpha())

                # Create path for dashed line
                dash_path = QPainterPath()
                dash_path.setFillRule(Qt.WindingFill)

                # Create stroker to give the path width
                stroker = QPainterPathStroker()
                stroker.setWidth(line_w)
                stroker.setCapStyle(Qt.FlatCap)

                # Get configured gap length between dashes or default to dash segment, invert for offset
                dash_gap = getattr(self.canvas, 'extension_dash_gap_length', dash_seg)
                dash_gap = -dash_gap
                # Setup pen for dashed line
                dash_pen = QPen(ext_color, line_w, Qt.CustomDashLine)
                # Uniform dash pattern: equal on/off lengths based on dash_seg
                pattern_len = dash_seg / line_w if line_w > 0 else dash_seg
                dash_pen.setDashPattern([pattern_len, pattern_len])
                painter.setPen(dash_pen)

            finally:
                painter.restore()

            # Draw unified highlight if this is not a MaskedStrand
            if self.is_selected and not isinstance(self, MaskedStrand) and not self._suppress_highlight_in_view():
                self._draw_unified_highlight(painter, path, stroke_path)

            # Create a stroker for the fill path with squared ends
            fill_stroker = QPainterPathStroker()
            fill_stroker.setWidth(self.width)
            fill_stroker.setJoinStyle(Qt.MiterJoin)
            fill_stroker.setCapStyle(Qt.FlatCap)  # Use FlatCap for squared ends
            fill_path = fill_stroker.createStroke(path)
            fill_path.setFillRule(Qt.WindingFill)
            if _end_geometry is not None:
                fill_path = QPainterPath(_end_geometry.fill_body())
                fill_path.setFillRule(Qt.WindingFill)

            # Create combined paths (like attached_strand.py)
            combined_stroke_path = QPainterPath()
            combined_stroke_path.setFillRule(Qt.WindingFill)
            combined_stroke_path.addPath(stroke_path)  # Add the main strand stroke

            combined_fill_path = QPainterPath()
            combined_fill_path.setFillRule(Qt.WindingFill)
            combined_fill_path.addPath(fill_path)  # Add the main strand fill

            # Add half-circle attachments to combined paths (instead of drawing separately later)
            from attached_strand import AttachedStrand

            # Start endpoint half-circle
            if (self.has_circles[0]
                and self.start_circle_stroke_color.alpha() > 0
                and any(isinstance(child, AttachedStrand) and child.start == self.start and not getattr(child, 'shadow_only', False) for child in self.attached_strands)):
                tangent = self.calculate_cubic_tangent(0.0001)
                angle = math.atan2(tangent.y(), tangent.x())
                total_d = self.width + self.stroke_width * 2
                radius = total_d / 2

                # Create outer circle half-circle and add to combined_stroke_path
                mask = QPainterPath()
                rect_width = total_d * 2
                rect_height = total_d * 2
                mask.addRect(0, -rect_height / 2, rect_width, rect_height)
                tr = QTransform().translate(self.start.x(), self.start.y())
                tr.rotate(math.degrees(angle))
                mask = tr.map(mask)
                outer = self._make_cap_ellipse(self.start, angle, 0, self._partner_cap_dims(0)[0])
                clip = outer.subtracted(mask)
                combined_stroke_path.addPath(clip)

                # Add inner circle to combined_fill_path
                inner = self._make_cap_inner(self.start, angle, self._partner_cap_dims(0)[1])
                combined_fill_path.addPath(inner)

                # Add side line rectangle to combined_fill_path
                just_inner = QPainterPath()
                just_inner.addRect(-self.stroke_width, -self.width * 0.5, self.stroke_width, self.width)
                tr_inner = QTransform().translate(self.start.x(), self.start.y())
                tr_inner.rotate(math.degrees(angle))
                just_inner = tr_inner.map(just_inner)
                combined_fill_path.addPath(just_inner)

            # End endpoint half-circle
            if (self.has_circles[1]
                and self.end_circle_stroke_color.alpha() > 0
                and any(isinstance(child, AttachedStrand) and child.start == self.end and not getattr(child, 'shadow_only', False) for child in self.attached_strands)):
                tangent = self.calculate_cubic_tangent(0.9999)
                angle = math.atan2(tangent.y(), tangent.x())
                total_d = self.width + self.stroke_width * 2
                radius = total_d / 2

                # Create outer circle half-circle and add to combined_stroke_path
                mask = QPainterPath()
                rect_width = total_d * 2
                rect_height = total_d * 2
                mask.addRect(-rect_width, -rect_height / 2, rect_width, rect_height)
                tr = QTransform().translate(self.end.x(), self.end.y())
                tr.rotate(math.degrees(angle))
                mask = tr.map(mask)
                outer = self._make_cap_ellipse(self.end, angle, 1, self._partner_cap_dims(1)[0])
                clip = outer.subtracted(mask)
                combined_stroke_path.addPath(clip)

                # Add inner circle to combined_fill_path
                inner = self._make_cap_inner(self.end, angle, self._partner_cap_dims(1)[1])
                combined_fill_path.addPath(inner)

                # Add side line rectangle to combined_fill_path
                just_inner = QPainterPath()
                just_inner.addRect(-self.stroke_width, -self.width * 0.5, self.stroke_width, self.width)
                tr_inner = QTransform().translate(self.end.x(), self.end.y())
                tr_inner.rotate(math.degrees(angle))
                just_inner = tr_inner.map(just_inner)
                combined_fill_path.addPath(just_inner)

            # Start closed connection
            if (hasattr(self, 'closed_connections') and self.closed_connections[0]
                and self.start_circle_stroke_color.alpha() > 0):
                tangent = self.calculate_cubic_tangent(0.0001)
                angle = math.atan2(tangent.y(), tangent.x())
                total_d = self.width + self.stroke_width * 2
                radius = total_d / 2

                # Create outer semi-circle and add to combined_stroke_path
                mask = QPainterPath()
                rect_width = total_d * 2
                rect_height = total_d * 2
                mask.addRect(0, -rect_height / 2, rect_width, rect_height)
                tr = QTransform().translate(self.start.x(), self.start.y())
                tr.rotate(math.degrees(angle))
                mask = tr.map(mask)

                outer = self._make_cap_ellipse(self.start, angle, 0, self._partner_cap_dims(0)[0])
                clip = outer.subtracted(mask)
                combined_stroke_path.addPath(clip)

                # Add inner circle to combined_fill_path
                inner = self._make_cap_inner(self.start, angle, self._partner_cap_dims(0)[1])
                combined_fill_path.addPath(inner)

                # Add side line rectangle to combined_fill_path
                just_inner = QPainterPath()
                just_inner.addRect(-self.stroke_width, -self.width * 0.5, self.stroke_width, self.width)
                tr_inner = QTransform().translate(self.start.x(), self.start.y())
                tr_inner.rotate(math.degrees(angle))
                just_inner = tr_inner.map(just_inner)
                combined_fill_path.addPath(just_inner)

            # End closed connection
            if (hasattr(self, 'closed_connections') and self.closed_connections[1]
                and self.end_circle_stroke_color.alpha() > 0):
                tangent = self.calculate_cubic_tangent(0.9999)
                angle = math.atan2(tangent.y(), tangent.x())
                total_d = self.width + self.stroke_width * 2
                radius = total_d / 2

                # Create outer semi-circle and add to combined_stroke_path
                mask = QPainterPath()
                rect_width = total_d * 2
                rect_height = total_d * 2
                mask.addRect(-rect_width, -rect_height / 2, rect_width, rect_height)
                tr = QTransform().translate(self.end.x(), self.end.y())
                tr.rotate(math.degrees(angle))
                mask = tr.map(mask)

                outer = self._make_cap_ellipse(self.end, angle, 1, self._partner_cap_dims(1)[0])
                clip = outer.subtracted(mask)
                combined_stroke_path.addPath(clip)

                # Add inner circle to combined_fill_path
                inner = self._make_cap_inner(self.end, angle, self._partner_cap_dims(1)[1])
                combined_fill_path.addPath(inner)

                # Add side line rectangle to combined_fill_path
                just_inner = QPainterPath()
                just_inner.addRect(-self.stroke_width, -self.width * 0.5, self.stroke_width, self.width)
                tr_inner = QTransform().translate(self.end.x(), self.end.y())
                tr_inner.rotate(math.degrees(angle))
                just_inner = tr_inner.map(just_inner)
                combined_fill_path.addPath(just_inner)

            # --- START: Skip strand body drawing in shadow-only mode ---
            if not getattr(self, 'shadow_only', False):
                # Draw combined_stroke_path with the stroke color
                painter.setPen(Qt.NoPen)
                self._paint_body_paths(painter, combined_stroke_path, combined_fill_path, _end_geometry)

                # Draw the side lines conditionally - this is after drawing the combined_stroke_path and combined_fill_path
                # (classic stroke_width line, or the styled band of a stylized free end)
                self._draw_side_lines(painter)
            # --- END: Skip strand body drawing in shadow-only mode ---

            # Shadow-only mode was already checked earlier
        
            # Define side_color for extension lines (needed even in shadow-only mode for pen setup)
            side_color = QColor(self.stroke_color)
            side_color.setAlpha(self.color.alpha())
        
            # Draw dashed extension lines with configured dash count and width (skip in shadow-only)
            if not shadow_only_mode:
                ext_len = getattr(self.canvas, 'extension_length', 100)
                dash_count = getattr(self.canvas, 'extension_dash_count', 10)
                # Determine dash width (thickness)
                dash_width = getattr(self.canvas, 'extension_dash_width', self.stroke_width)
                # Compute segment length so that there are dash_count dashes over ext_len
                dash_seg = ext_len / (2 * dash_count) if dash_count > 0 else ext_len
                # Get configured gap length between dashes or default to dash segment, invert for offset
                dash_gap = getattr(self.canvas, 'extension_dash_gap_length', dash_seg)
                dash_gap = -dash_gap
                # Setup pen for dashed line
                dash_pen = QPen(side_color, dash_width, Qt.CustomDashLine)
                # Uniform dash pattern: equal on/off lengths based on dash_seg
                pattern_len = dash_seg / dash_width if dash_width > 0 else dash_seg
                dash_pen.setDashPattern([pattern_len, pattern_len])
                dash_pen.setCapStyle(Qt.FlatCap)
                painter.setPen(dash_pen)
            # Start extension with gap offset at both ends
            if getattr(self, 'start_extension_visible', False) and not shadow_only_mode:
                tangent = self.calculate_cubic_tangent(0.0001)
                length = math.hypot(tangent.x(), tangent.y())
                if length:
                    unit = QPointF(tangent.x()/length, tangent.y()/length)
                    raw_end = QPointF(self._end_anchor(0).x() - unit.x()*ext_len, self._end_anchor(0).y() - unit.y()*ext_len)
                    start_pt = QPointF(self._end_anchor(0).x() + unit.x()*dash_gap, self._end_anchor(0).y() + unit.y()*dash_gap)
                    end_pt = QPointF(raw_end.x() + unit.x()*dash_gap, raw_end.y() + unit.y()*dash_gap)
                    painter.drawLine(start_pt, end_pt)
            # End extension with gap offset at both ends
            if getattr(self, 'end_extension_visible', False) and not shadow_only_mode:
                tangent_end = self.calculate_cubic_tangent(0.9999)
                length_end = math.hypot(tangent_end.x(), tangent_end.y())
                if length_end:
                    unit = QPointF(tangent_end.x()/length_end, tangent_end.y()/length_end)
                    raw_end = QPointF(self._end_anchor(1).x() + unit.x()*ext_len, self._end_anchor(1).y() + unit.y()*ext_len)
                    start_pt = QPointF(self._end_anchor(1).x() - unit.x()*dash_gap, self._end_anchor(1).y() - unit.y()*dash_gap)
                    end_pt = QPointF(raw_end.x() - unit.x()*dash_gap, raw_end.y() - unit.y()*dash_gap)
                    painter.drawLine(start_pt, end_pt)
            # --- NEW: Draw arrow heads ---
            arrow_len = getattr(self.canvas, 'arrow_head_length', 20)
            arrow_width = getattr(self.canvas, 'arrow_head_width', 10)
            # Arrow gap and shaft parameters
            # Distance between the strand end and the start of the arrow shaft (gap)
            arrow_gap_length = getattr(self.canvas, 'arrow_gap_length', 10)
            # Length of the arrow shaft itself
            arrow_line_length = getattr(self.canvas, 'arrow_line_length', 20)
            arrow_line_width = getattr(self.canvas, 'arrow_line_width', 10)
            # Fill and border styling
            if hasattr(self.canvas, 'use_default_arrow_color') and not self.canvas.use_default_arrow_color:
                fill_color = self.canvas.default_arrow_fill_color
            else:
                fill_color = self.color
            border_pen = QPen(self.stroke_color, getattr(self.canvas, 'arrow_head_stroke_width', 4))
            border_pen.setJoinStyle(Qt.MiterJoin)
            border_pen.setCapStyle(Qt.FlatCap)

            # Draw start arrow if visible (gap → shaft → head) - skip in shadow-only mode
            if getattr(self, 'start_arrow_visible', False) and not shadow_only_mode:
                tangent_start = self.calculate_cubic_tangent(0.0001)
                len_start = math.hypot(tangent_start.x(), tangent_start.y())
                if len_start:
                    unit = QPointF(tangent_start.x() / len_start, tangent_start.y() / len_start)
                    arrow_dir = QPointF(-unit.x(), -unit.y())
                    # Compute shaft start and end positions (skip gap first)
                    shaft_start = QPointF(
                        self._end_anchor(0).x() + arrow_dir.x() * arrow_gap_length,
                        self._end_anchor(0).y() + arrow_dir.y() * arrow_gap_length
                    )
                    shaft_end = QPointF(
                        shaft_start.x() + arrow_dir.x() * arrow_line_length,
                        shaft_start.y() + arrow_dir.y() * arrow_line_length
                    )
                    # Draw the arrow shaft
                    line_pen = QPen(self.stroke_color, arrow_line_width)
                    line_pen.setCapStyle(Qt.FlatCap)
                    painter.setPen(line_pen)
                    painter.setBrush(Qt.NoBrush)
                    painter.drawLine(shaft_start, shaft_end)
                    # Compute arrow head base at end of shaft and tip at head length
                    base_center = shaft_end
                    tip = QPointF(
                        base_center.x() + arrow_dir.x() * arrow_len,
                        base_center.y() + arrow_dir.y() * arrow_len
                    )
                    # Build arrow polygon before drawing
                    perp = QPointF(-arrow_dir.y(), arrow_dir.x())
                    left = QPointF(base_center.x() + perp.x() * arrow_width / 2,
                                   base_center.y() + perp.y() * arrow_width / 2)
                    right = QPointF(base_center.x() - perp.x() * arrow_width / 2,
                                    base_center.y() - perp.y() * arrow_width / 2)
                    arrow_poly = QPolygonF([tip, left, right])
                    # Fill the arrow head
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(fill_color)
                    painter.drawPolygon(arrow_poly)
                    # Draw an outline around the arrow head so it matches the strand border
                    painter.setPen(border_pen)
                    painter.setBrush(Qt.NoBrush)
                    painter.drawPolygon(arrow_poly)

            # Draw end arrow if visible (gap → shaft → head) - skip in shadow-only mode
            if getattr(self, 'end_arrow_visible', False) and not shadow_only_mode:
                tangent_end = self.calculate_cubic_tangent(0.9999)
                len_end = math.hypot(tangent_end.x(), tangent_end.y())
                if len_end:
                    unit = QPointF(tangent_end.x() / len_end, tangent_end.y() / len_end)
                    arrow_dir = QPointF(unit.x(), unit.y())
                    # Compute shaft start and end positions (skip gap first)
                    shaft_start = QPointF(
                        self._end_anchor(1).x() + arrow_dir.x() * arrow_gap_length,
                        self._end_anchor(1).y() + arrow_dir.y() * arrow_gap_length
                    )
                    shaft_end = QPointF(
                        shaft_start.x() + arrow_dir.x() * arrow_line_length,
                        shaft_start.y() + arrow_dir.y() * arrow_line_length
                    )
                    # Draw the arrow shaft
                    line_pen = QPen(self.stroke_color, arrow_line_width)
                    line_pen.setCapStyle(Qt.FlatCap)
                    painter.setPen(line_pen)
                    painter.setBrush(Qt.NoBrush)
                    painter.drawLine(shaft_start, shaft_end)
                    # Compute arrow head base at end of shaft and tip at head length
                    base_center = shaft_end
                    tip = QPointF(
                        base_center.x() + arrow_dir.x() * arrow_len,
                        base_center.y() + arrow_dir.y() * arrow_len
                    )
                    # Build arrow polygon before drawing
                    perp = QPointF(-arrow_dir.y(), arrow_dir.x())
                    left = QPointF(base_center.x() + perp.x() * arrow_width / 2,
                                   base_center.y() + perp.y() * arrow_width / 2)
                    right = QPointF(base_center.x() - perp.x() * arrow_width / 2,
                                    base_center.y() - perp.y() * arrow_width / 2)
                    arrow_poly = QPolygonF([tip, left, right])
                    # Fill the arrow head
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(fill_color)
                    painter.drawPolygon(arrow_poly)
                    # Draw an outline around the arrow head so it matches the strand border
                    painter.setPen(border_pen)
                    painter.setBrush(Qt.NoBrush)
                    painter.drawPolygon(arrow_poly)
            # --- END NEW ---

            # --- Draw full strand arrow on TOP of strand body (if not hidden) ---
            if getattr(self, 'full_arrow_visible', False) and not shadow_only_mode: # 'not self.is_hidden' is implicit due to earlier return
                painter.save()
                try:
            
                    # --- Draw Arrowhead first to calculate base position ---
                    arrow_head_len = getattr(self.canvas, 'arrow_head_length', 20)
                    arrow_head_width = getattr(self.canvas, 'arrow_head_width', 10)

                    # Use custom arrow color if set, otherwise default to strand color
                    default_arrow_head_fill_color = self.color if self.color else QColor(Qt.black)
                    if hasattr(self, 'arrow_color'):
                        arrow_head_fill_color = self.arrow_color
                    else:
                        arrow_head_fill_color = self.canvas.default_arrow_fill_color if hasattr(self.canvas, 'use_default_arrow_color') and not self.canvas.use_default_arrow_color else default_arrow_head_fill_color

                    # Apply transparency if set
                    if hasattr(self, 'arrow_transparency'):
                        transparency = self.arrow_transparency / 100.0  # Convert from percentage to 0-1
                        arrow_head_fill_color = QColor(arrow_head_fill_color)
                        arrow_head_fill_color.setAlphaF(transparency)
            
                    arrow_head_border_pen = QPen(self.stroke_color, getattr(self.canvas, 'arrow_head_stroke_width', 4))
                    arrow_head_border_pen.setJoinStyle(Qt.MiterJoin)
                    arrow_head_border_pen.setCapStyle(Qt.FlatCap)

                    # Calculate the tangent at the endpoint to determine arrow direction
                    # Use a point very close to the end to get the tangent
                    tangent_at_end = self.calculate_cubic_tangent(0.999)
                    len_at_end = math.hypot(tangent_at_end.x(), tangent_at_end.y())

                    if len_at_end > 0:
                        # Unit vector pointing along the curve at the endpoint
                        unit_vector_shaft = QPointF(tangent_at_end.x() / len_at_end, tangent_at_end.y() / len_at_end)

                        # Perpendicular vector to the shaft direction (for arrow width)
                        perp_vector = QPointF(-unit_vector_shaft.y(), unit_vector_shaft.x())

                        # Calculate the two base corners at the endpoint
                        left_point = self.end + perp_vector * (arrow_head_width / 2)
                        right_point = self.end - perp_vector * (arrow_head_width / 2)

                        # Calculate tip position extending outward from the endpoint
                        # The tip should be arrow_head_len away from the endpoint along the shaft direction
                        tip = self.end + unit_vector_shaft * arrow_head_len

                        # --- Draw Shaft (the entire strand path) ---
                        full_arrow_shaft_line_width = getattr(self.canvas, 'arrow_line_width', 10)
                        # Use custom arrow color for shaft if set
                        shaft_color = getattr(self, 'arrow_color', self.stroke_color)
                        if hasattr(self, 'arrow_transparency'):
                            shaft_color = QColor(shaft_color)
                            shaft_color.setAlphaF(self.arrow_transparency / 100.0)

                        # Use the exact strand path as the shaft
                        shaft_path = self.get_path()  # This uses all the control points and bias settings

                        # Draw the shaft with pattern (entire strand path)
                        self.draw_arrow_shaft_with_pattern(painter, shaft_path, shaft_color, full_arrow_shaft_line_width)
                        # --- End Shaft ---
                
                        # Create the arrow polygon
                        arrow_head_poly = QPolygonF([tip, left_point, right_point])

                        # Fill the arrow with optional texture (only if arrow head is visible)
                        if getattr(self, 'arrow_head_visible', True):
                            painter.setPen(Qt.NoPen)
                            self.apply_arrow_texture_brush(painter, arrow_head_fill_color)
                            painter.drawPolygon(arrow_head_poly)

                            # Draw the border
                            painter.setPen(arrow_head_border_pen)
                            painter.setBrush(Qt.NoBrush)
                            painter.drawPolygon(arrow_head_poly)
                finally:
                    painter.restore()
            # --- END Draw full strand arrow on TOP ---

            # Ensure the initial save is restored
        finally:
            painter.restore() # RESTORE 1
    def _draw_direct(self, painter):
        """Draw the attached strand directly to the painter without temporary image optimization.
        This method is used when zoomed to avoid clipping issues with bounds calculations."""
        from attached_strand import AttachedStrand
        from masked_strand import MaskedStrand          

        painter.save()  # Balance top-level painter state for direct drawing
        try:

            # Ensure high-quality rendering for direct drawing
            RenderUtils.setup_painter(painter, enable_high_quality=True)
        

            # --- START: Handle hidden state ---
            if self.is_hidden:
                # Draw arrow shadow first if arrow casts shadow is enabled
                if getattr(self, 'full_arrow_visible', False) and getattr(self, 'arrow_casts_shadow', False):
                    painter.save()
                    try:
                        from shader_utils import draw_strand_shadow
                        # Draw arrow shadow even when strand is hidden
                        shadow_color = None
                        if hasattr(self, 'canvas') and self.canvas and hasattr(self.canvas, 'default_shadow_color'):
                            shadow_color = self.canvas.default_shadow_color
                            self.shadow_color = QColor(shadow_color)

                        draw_strand_shadow(painter, self, shadow_color,
                                          num_steps=self.canvas.num_steps if hasattr(self.canvas, 'num_steps') else 3,
                                          max_blur_radius=self.canvas.max_blur_radius if hasattr(self.canvas, 'max_blur_radius') else 29.99)
                    except Exception as e:
                        pass
                    finally:
                        painter.restore()

                # --- NEW: Draw full strand arrow when strand is hidden ---
                if getattr(self, 'full_arrow_visible', False):
                    painter.save()
                    try:

                        # --- Draw Arrowhead extending outward from the endpoint ---
                        arrow_head_len = getattr(self.canvas, 'arrow_head_length', 20)
                        arrow_head_width = getattr(self.canvas, 'arrow_head_width', 10)

                        # Use custom arrow color if set, otherwise default to strand color
                        default_arrow_head_fill_color = self.color if self.color else QColor(Qt.black)
                        if hasattr(self, 'arrow_color'):
                            arrow_head_fill_color = self.arrow_color
                        else:
                            arrow_head_fill_color = self.canvas.default_arrow_fill_color if hasattr(self.canvas, 'use_default_arrow_color') and not self.canvas.use_default_arrow_color else default_arrow_head_fill_color

                        # Apply transparency if set
                        if hasattr(self, 'arrow_transparency'):
                            transparency = self.arrow_transparency / 100.0  # Convert from percentage to 0-1
                            arrow_head_fill_color = QColor(arrow_head_fill_color)
                            arrow_head_fill_color.setAlphaF(transparency)
                
                        arrow_head_border_pen = QPen(self.stroke_color, getattr(self.canvas, 'arrow_head_stroke_width', 4))
                        arrow_head_border_pen.setJoinStyle(Qt.MiterJoin)
                        arrow_head_border_pen.setCapStyle(Qt.FlatCap)

                        # Calculate the tangent at the endpoint to determine arrow direction
                        # Use a point very close to the end to get the tangent
                        tangent_at_end = self.calculate_cubic_tangent(0.999)
                        len_at_end = math.hypot(tangent_at_end.x(), tangent_at_end.y())
                
                        if len_at_end > 0:
                            # Unit vector pointing along the curve at the endpoint
                            unit_vector_shaft = QPointF(tangent_at_end.x() / len_at_end, tangent_at_end.y() / len_at_end)
                    
                            # Perpendicular vector to the shaft direction (for arrow width)
                            perp_vector = QPointF(-unit_vector_shaft.y(), unit_vector_shaft.x())

                            # Calculate the two base corners at the endpoint
                            left_point = self.end + perp_vector * (arrow_head_width / 2)
                            right_point = self.end - perp_vector * (arrow_head_width / 2)

                            # Calculate tip position extending outward from the endpoint
                            # The tip should be arrow_head_len away from the endpoint along the shaft direction
                            tip = self.end + unit_vector_shaft * arrow_head_len
                    
                            # --- Draw Shaft (the entire strand path) ---
                            full_arrow_shaft_line_width = getattr(self.canvas, 'arrow_line_width', 10)
                            # Use custom arrow color for shaft if set
                            shaft_color = getattr(self, 'arrow_color', self.stroke_color)
                            if hasattr(self, 'arrow_transparency'):
                                shaft_color = QColor(shaft_color)
                                shaft_color.setAlphaF(self.arrow_transparency / 100.0)

                            # Use the exact strand path as the shaft
                            shaft_path = self.get_path()  # This uses all the control points and bias settings

                            # Draw the shaft with pattern (entire strand path)
                            self.draw_arrow_shaft_with_pattern(painter, shaft_path, shaft_color, full_arrow_shaft_line_width)
                            # --- End Shaft ---
                    
                            # Create the arrow polygon
                            arrow_head_poly = QPolygonF([tip, left_point, right_point])

                            # Fill the arrow with optional texture (only if arrow head is visible)
                            if getattr(self, 'arrow_head_visible', True):
                                painter.setPen(Qt.NoPen)
                                self.apply_arrow_texture_brush(painter, arrow_head_fill_color)
                                painter.drawPolygon(arrow_head_poly)

                            # Draw the border (only if arrow head is visible)
                            if getattr(self, 'arrow_head_visible', True):
                                painter.setPen(arrow_head_border_pen)
                                painter.setBrush(Qt.NoBrush)
                                painter.drawPolygon(arrow_head_poly)
                    finally:
                        painter.restore()

                # --- NEW: Draw dashed extension lines when hidden ---
                ext_len_hidden = getattr(self.canvas, 'extension_length', 100)
                dash_count_hidden = getattr(self.canvas, 'extension_dash_count', 10)
                dash_width_hidden = getattr(self.canvas, 'extension_dash_width', self.stroke_width)
                dash_seg_hidden = ext_len_hidden / (2 * dash_count_hidden) if dash_count_hidden > 0 else ext_len_hidden
                dash_gap_hidden = getattr(self.canvas, 'extension_dash_gap_length', dash_seg_hidden)
                dash_gap_hidden = -dash_gap_hidden
            
                side_color_hidden_dash = QColor(self.stroke_color)
                if self.color:
                    side_color_hidden_dash.setAlpha(self.color.alpha())
                else:
                    side_color_hidden_dash.setAlpha(255)

                dash_pen_hidden_ext = QPen(side_color_hidden_dash, dash_width_hidden, Qt.CustomDashLine)
                pattern_len_hidden_ext = dash_seg_hidden / dash_width_hidden if dash_width_hidden > 0 else dash_seg_hidden
                dash_pen_hidden_ext.setDashPattern([pattern_len_hidden_ext, pattern_len_hidden_ext])
                dash_pen_hidden_ext.setCapStyle(Qt.FlatCap)

                # Check shadow-only mode
                shadow_only_mode = getattr(self, 'shadow_only', False)

                if getattr(self, 'start_extension_visible', False) or getattr(self, 'end_extension_visible', False):
                    painter.save()
                    try:
                        painter.setPen(dash_pen_hidden_ext)
                        if getattr(self, 'start_extension_visible', False) and not shadow_only_mode:
                            tangent_hidden_start_ext = self.calculate_cubic_tangent(0.0001)
                            length_hidden_start_ext = math.hypot(tangent_hidden_start_ext.x(), tangent_hidden_start_ext.y())
                            if length_hidden_start_ext:
                                unit_hidden_start_ext = QPointF(tangent_hidden_start_ext.x()/length_hidden_start_ext, tangent_hidden_start_ext.y()/length_hidden_start_ext)
                                raw_end_hidden_start_ext = QPointF(self.start.x() - unit_hidden_start_ext.x()*ext_len_hidden, self.start.y() - unit_hidden_start_ext.y()*ext_len_hidden)
                                start_pt_hidden_start_ext = QPointF(self.start.x() + unit_hidden_start_ext.x()*dash_gap_hidden, self.start.y() + unit_hidden_start_ext.y()*dash_gap_hidden)
                                end_pt_hidden_start_ext = QPointF(raw_end_hidden_start_ext.x() + unit_hidden_start_ext.x()*dash_gap_hidden, raw_end_hidden_start_ext.y() + unit_hidden_start_ext.y()*dash_gap_hidden)
                                painter.drawLine(start_pt_hidden_start_ext, end_pt_hidden_start_ext)
                        if getattr(self, 'end_extension_visible', False) and not shadow_only_mode:
                            tangent_hidden_end_ext = self.calculate_cubic_tangent(0.9999)
                            length_hidden_end_ext = math.hypot(tangent_hidden_end_ext.x(), tangent_hidden_end_ext.y())
                            if length_hidden_end_ext:
                                unit_hidden_end_ext = QPointF(tangent_hidden_end_ext.x()/length_hidden_end_ext, tangent_hidden_end_ext.y()/length_hidden_end_ext)
                                raw_end_hidden_end_ext = QPointF(self.end.x() + unit_hidden_end_ext.x()*ext_len_hidden, self.end.y() + unit_hidden_end_ext.y()*ext_len_hidden)
                                start_pt_hidden_end_ext = QPointF(self.end.x() - unit_hidden_end_ext.x()*dash_gap_hidden, self.end.y() - unit_hidden_end_ext.y()*dash_gap_hidden)
                                end_pt_hidden_end_ext = QPointF(raw_end_hidden_end_ext.x() - unit_hidden_end_ext.x()*dash_gap_hidden, raw_end_hidden_end_ext.y() - unit_hidden_end_ext.y()*dash_gap_hidden)
                                painter.drawLine(start_pt_hidden_end_ext, end_pt_hidden_end_ext)
                    finally:
                        painter.restore()

                # --- NEW: Draw individual start/end arrows when hidden ---
                arrow_len_hidden_indiv = getattr(self.canvas, 'arrow_head_length', 20)
                arrow_width_hidden_indiv = getattr(self.canvas, 'arrow_head_width', 10)
                arrow_gap_length_hidden_indiv = getattr(self.canvas, 'arrow_gap_length', 10)
                arrow_line_length_hidden_indiv = getattr(self.canvas, 'arrow_line_length', 20)
                arrow_line_width_hidden_indiv = getattr(self.canvas, 'arrow_line_width', 10)
            
                default_fill_color_hidden_indiv = self.color if self.color else QColor(Qt.black)
                fill_color_hidden_indiv = self.canvas.default_arrow_fill_color if hasattr(self.canvas, 'use_default_arrow_color') and not self.canvas.use_default_arrow_color else default_fill_color_hidden_indiv
            
                border_pen_hidden_indiv = QPen(self.stroke_color, getattr(self.canvas, 'arrow_head_stroke_width', 4))
                border_pen_hidden_indiv.setJoinStyle(Qt.MiterJoin)
                border_pen_hidden_indiv.setCapStyle(Qt.FlatCap)

                if getattr(self, 'start_arrow_visible', False) or getattr(self, 'end_arrow_visible', False):
                    painter.save()
                    try:
                        if getattr(self, 'start_arrow_visible', False):
                            tangent_s_hidden_indiv = self.calculate_cubic_tangent(0.0001)
                            len_s_hidden_indiv = math.hypot(tangent_s_hidden_indiv.x(), tangent_s_hidden_indiv.y())
                            if len_s_hidden_indiv:
                                unit_s_hidden_indiv = QPointF(tangent_s_hidden_indiv.x() / len_s_hidden_indiv, tangent_s_hidden_indiv.y() / len_s_hidden_indiv)
                                arrow_dir_s_hidden_indiv = QPointF(-unit_s_hidden_indiv.x(), -unit_s_hidden_indiv.y())
                                shaft_start_s_hidden_indiv = QPointF(self.start.x() + arrow_dir_s_hidden_indiv.x() * arrow_gap_length_hidden_indiv, self.start.y() + arrow_dir_s_hidden_indiv.y() * arrow_gap_length_hidden_indiv)
                                shaft_end_s_hidden_indiv = QPointF(shaft_start_s_hidden_indiv.x() + arrow_dir_s_hidden_indiv.x() * arrow_line_length_hidden_indiv, shaft_start_s_hidden_indiv.y() + arrow_dir_s_hidden_indiv.y() * arrow_line_length_hidden_indiv)
                                line_pen_s_hidden_indiv = QPen(self.stroke_color, arrow_line_width_hidden_indiv)
                                line_pen_s_hidden_indiv.setCapStyle(Qt.FlatCap)
                                painter.setPen(line_pen_s_hidden_indiv)
                                painter.setBrush(Qt.NoBrush)
                                painter.drawLine(shaft_start_s_hidden_indiv, shaft_end_s_hidden_indiv)
                                base_center_s_hidden_indiv = shaft_end_s_hidden_indiv
                                tip_s_hidden_indiv = QPointF(base_center_s_hidden_indiv.x() + arrow_dir_s_hidden_indiv.x() * arrow_len_hidden_indiv, base_center_s_hidden_indiv.y() + arrow_dir_s_hidden_indiv.y() * arrow_len_hidden_indiv)
                                perp_s_hidden_indiv = QPointF(-arrow_dir_s_hidden_indiv.y(), arrow_dir_s_hidden_indiv.x())
                                left_s_hidden_indiv = QPointF(base_center_s_hidden_indiv.x() + perp_s_hidden_indiv.x() * arrow_width_hidden_indiv / 2, base_center_s_hidden_indiv.y() + perp_s_hidden_indiv.y() * arrow_width_hidden_indiv / 2)
                                right_s_hidden_indiv = QPointF(base_center_s_hidden_indiv.x() - perp_s_hidden_indiv.x() * arrow_width_hidden_indiv / 2, base_center_s_hidden_indiv.y() - perp_s_hidden_indiv.y() * arrow_width_hidden_indiv / 2)
                                arrow_poly_s_hidden_indiv = QPolygonF([tip_s_hidden_indiv, left_s_hidden_indiv, right_s_hidden_indiv])
                                painter.setPen(Qt.NoPen)
                                painter.setBrush(fill_color_hidden_indiv)
                                painter.drawPolygon(arrow_poly_s_hidden_indiv)
                                painter.setPen(border_pen_hidden_indiv)
                                painter.setBrush(Qt.NoBrush)
                                painter.drawPolygon(arrow_poly_s_hidden_indiv)
                        if getattr(self, 'end_arrow_visible', False):
                            tangent_e_hidden_indiv = self.calculate_cubic_tangent(0.9999)
                            len_e_hidden_indiv = math.hypot(tangent_e_hidden_indiv.x(), tangent_e_hidden_indiv.y())
                            if len_e_hidden_indiv:
                                unit_e_hidden_indiv = QPointF(tangent_e_hidden_indiv.x() / len_e_hidden_indiv, tangent_e_hidden_indiv.y() / len_e_hidden_indiv)
                                arrow_dir_e_hidden_indiv = QPointF(unit_e_hidden_indiv.x(), unit_e_hidden_indiv.y())
                                shaft_start_e_hidden_indiv = QPointF(self.end.x() + arrow_dir_e_hidden_indiv.x() * arrow_gap_length_hidden_indiv, self.end.y() + arrow_dir_e_hidden_indiv.y() * arrow_gap_length_hidden_indiv)
                                shaft_end_e_hidden_indiv = QPointF(shaft_start_e_hidden_indiv.x() + arrow_dir_e_hidden_indiv.x() * arrow_line_length_hidden_indiv, shaft_start_e_hidden_indiv.y() + arrow_dir_e_hidden_indiv.y() * arrow_line_length_hidden_indiv)
                                line_pen_e_hidden_indiv = QPen(self.stroke_color, arrow_line_width_hidden_indiv)
                                line_pen_e_hidden_indiv.setCapStyle(Qt.FlatCap)
                                painter.setPen(line_pen_e_hidden_indiv)
                                painter.setBrush(Qt.NoBrush)
                                painter.drawLine(shaft_start_e_hidden_indiv, shaft_end_e_hidden_indiv)
                                base_center_e_hidden_indiv = shaft_end_e_hidden_indiv
                                tip_e_hidden_indiv = QPointF(base_center_e_hidden_indiv.x() + arrow_dir_e_hidden_indiv.x() * arrow_len_hidden_indiv, base_center_e_hidden_indiv.y() + arrow_dir_e_hidden_indiv.y() * arrow_len_hidden_indiv)
                                perp_e_hidden_indiv = QPointF(-arrow_dir_e_hidden_indiv.y(), arrow_dir_e_hidden_indiv.x())
                                left_e_hidden_indiv = QPointF(base_center_e_hidden_indiv.x() + perp_e_hidden_indiv.x() * arrow_width_hidden_indiv / 2, base_center_e_hidden_indiv.y() + perp_e_hidden_indiv.y() * arrow_width_hidden_indiv / 2)
                                right_e_hidden_indiv = QPointF(base_center_e_hidden_indiv.x() - perp_e_hidden_indiv.x() * arrow_width_hidden_indiv / 2, base_center_e_hidden_indiv.y() - perp_e_hidden_indiv.y() * arrow_width_hidden_indiv / 2)
                                arrow_poly_e_hidden_indiv = QPolygonF([tip_e_hidden_indiv, left_e_hidden_indiv, right_e_hidden_indiv])
                                painter.setPen(Qt.NoPen)
                                painter.setBrush(fill_color_hidden_indiv)
                                painter.drawPolygon(arrow_poly_e_hidden_indiv)
                                painter.setPen(border_pen_hidden_indiv)
                                painter.setBrush(Qt.NoBrush)
                                painter.drawPolygon(arrow_poly_e_hidden_indiv)
                    finally:
                        painter.restore()

                return # Arrow and extensions drawn (if requested); skip drawing strand body
            # --- END: Handle hidden state ---

            # Note: Shadow-only mode handled later - need to cast shadows first

            # Check shadow-only mode for non-hidden strands as well
            shadow_only_mode = getattr(self, 'shadow_only', False)

            # Import necessary classes locally to avoid potential circular imports
            from masked_strand import MaskedStrand
            from attached_strand import AttachedStrand # Added import

            # Get the path representing the strand as a cubic Bézier curve
            path = self.get_path()

            # Create a stroker for the stroke path with squared ends
            stroke_stroker = QPainterPathStroker()
            stroke_stroker.setWidth(self.width + self.stroke_width * 2)
            stroke_stroker.setJoinStyle(Qt.MiterJoin)
            stroke_stroker.setCapStyle(Qt.FlatCap)  # Use FlatCap for squared ends
            stroke_path = stroke_stroker.createStroke(path)
            stroke_path.setFillRule(Qt.WindingFill)
            # Stylized free ends replace the flat cap with their own footprint
            _end_geometry = self._end_geometry()
            if _end_geometry is not None:
                # Uncut extended body; the cut is applied as a clip when painting
                stroke_path = QPainterPath(_end_geometry.body)
                stroke_path.setFillRule(Qt.WindingFill)

            # Draw shadow for overlapping strands - using the utility function
            # Reduced high-frequency logging for performance
            # logging.info(f"Strand {self.layer_name}: Before shadow save()")
            painter.save() # SAVE 2
            try:
                # Import is inside try block to handle potential import errors
                from shader_utils import draw_strand_shadow, draw_circle_shadow

                # Only draw shadows if this strand should draw its own shadow
                if not hasattr(self, 'should_draw_shadow') or self.should_draw_shadow:
                    # Skip shadow if shadow_selected_only is enabled and this is not the selected strand
                    _canvas = getattr(self, 'canvas', None)
                    if (_canvas and getattr(_canvas, 'shadow_selected_only', False) and
                        self is not getattr(_canvas, 'selected_strand', None) and
                        self is not getattr(_canvas, 'selected_attached_strand', None)):
                        pass  # Skip shadow for non-selected strands
                    else:
                        # Use canvas's shadow color if available
                        shadow_color = None
                        if hasattr(self, 'canvas') and self.canvas and hasattr(self.canvas, 'default_shadow_color'):
                            shadow_color = self.canvas.default_shadow_color
                            # Ensure the strand's shadow color is also updated for future reference
                            self.shadow_color = QColor(shadow_color)

                        draw_strand_shadow(painter, self, shadow_color,
                                          num_steps=self.canvas.num_steps if hasattr(self.canvas, 'num_steps') else 3,
                                          max_blur_radius=self.canvas.max_blur_radius if hasattr(self.canvas, 'max_blur_radius') else 29.99)

                        # Draw circle shadows if this strand has circles
                        if hasattr(self, 'has_circles') and any(self.has_circles):
                            draw_circle_shadow(painter, self, shadow_color)
            except Exception as e:
                # Log the error but continue with the rendering
                pass
            finally:
                painter.restore() # RESTORE 2
            # Reduced high-frequency logging for performance
            # logging.info(f"Strand {self.layer_name}: After shadow restore()")

            # Draw dashed extension lines under the strand (below base paths)
            painter.save()
            try:
                # Setup extension parameters from canvas or defaults
                ext_len = getattr(self.canvas, 'extension_length', 100)
                dash_count = getattr(self.canvas, 'extension_dash_count', 10)
                line_w = getattr(self.canvas, 'extension_dash_width', self.stroke_width)
                dash_seg = ext_len / (2 * dash_count) if dash_count > 0 else ext_len
                # Extension color same as side color with original alpha
                ext_color = QColor(self.stroke_color)
                ext_color.setAlpha(self.color.alpha())

                # Create path for dashed line
                dash_path = QPainterPath()
                dash_path.setFillRule(Qt.WindingFill)

                # Create stroker to give the path width
                stroker = QPainterPathStroker()
                stroker.setWidth(line_w)
                stroker.setCapStyle(Qt.FlatCap)

                # Get configured gap length between dashes or default to dash segment, invert for offset
                dash_gap = getattr(self.canvas, 'extension_dash_gap_length', dash_seg)
                dash_gap = -dash_gap
                # Setup pen for dashed line
                dash_pen = QPen(ext_color, line_w, Qt.CustomDashLine)
                # Uniform dash pattern: equal on/off lengths based on dash_seg
                pattern_len = dash_seg / line_w if line_w > 0 else dash_seg
                dash_pen.setDashPattern([pattern_len, pattern_len])
                painter.setPen(dash_pen)

            finally:
                painter.restore()

            # Draw unified highlight if this is not a MaskedStrand
            if self.is_selected and not isinstance(self, MaskedStrand) and not self._suppress_highlight_in_view():
                self._draw_unified_highlight(painter, path, stroke_path)

            # Create a stroker for the fill path with squared ends
            fill_stroker = QPainterPathStroker()
            fill_stroker.setWidth(self.width)
            fill_stroker.setJoinStyle(Qt.MiterJoin)
            fill_stroker.setCapStyle(Qt.FlatCap)  # Use FlatCap for squared ends
            fill_path = fill_stroker.createStroke(path)
            fill_path.setFillRule(Qt.WindingFill)
            if _end_geometry is not None:
                fill_path = QPainterPath(_end_geometry.fill_body())
                fill_path.setFillRule(Qt.WindingFill)

            # Create combined paths (like attached_strand.py)
            combined_stroke_path = QPainterPath()
            combined_stroke_path.setFillRule(Qt.WindingFill)
            combined_stroke_path.addPath(stroke_path)  # Add the main strand stroke

            combined_fill_path = QPainterPath()
            combined_fill_path.setFillRule(Qt.WindingFill)
            combined_fill_path.addPath(fill_path)  # Add the main strand fill

            # Add half-circle attachments to combined paths (instead of drawing separately later)
            from attached_strand import AttachedStrand

            # Start endpoint half-circle
            if (self.has_circles[0]
                and self.start_circle_stroke_color.alpha() > 0
                and any(isinstance(child, AttachedStrand) and child.start == self.start and not getattr(child, 'shadow_only', False) for child in self.attached_strands)):
                tangent = self.calculate_cubic_tangent(0.0001)
                angle = math.atan2(tangent.y(), tangent.x())
                total_d = self.width + self.stroke_width * 2
                radius = total_d / 2

                # Create outer circle half-circle and add to combined_stroke_path
                mask = QPainterPath()
                rect_width = total_d * 2
                rect_height = total_d * 2
                mask.addRect(0, -rect_height / 2, rect_width, rect_height)
                tr = QTransform().translate(self.start.x(), self.start.y())
                tr.rotate(math.degrees(angle))
                mask = tr.map(mask)
                outer = self._make_cap_ellipse(self.start, angle, 0, self._partner_cap_dims(0)[0])
                clip = outer.subtracted(mask)
                combined_stroke_path.addPath(clip)

                # Add inner circle to combined_fill_path
                inner = self._make_cap_inner(self.start, angle, self._partner_cap_dims(0)[1])
                combined_fill_path.addPath(inner)

                # Add side line rectangle to combined_fill_path
                just_inner = QPainterPath()
                just_inner.addRect(-self.stroke_width, -self.width * 0.5, self.stroke_width, self.width)
                tr_inner = QTransform().translate(self.start.x(), self.start.y())
                tr_inner.rotate(math.degrees(angle))
                just_inner = tr_inner.map(just_inner)
                combined_fill_path.addPath(just_inner)

            # End endpoint half-circle
            if (self.has_circles[1]
                and self.end_circle_stroke_color.alpha() > 0
                and any(isinstance(child, AttachedStrand) and child.start == self.end and not getattr(child, 'shadow_only', False) for child in self.attached_strands)):
                tangent = self.calculate_cubic_tangent(0.9999)
                angle = math.atan2(tangent.y(), tangent.x())
                total_d = self.width + self.stroke_width * 2
                radius = total_d / 2

                # Create outer circle half-circle and add to combined_stroke_path
                mask = QPainterPath()
                rect_width = total_d * 2
                rect_height = total_d * 2
                mask.addRect(-rect_width, -rect_height / 2, rect_width, rect_height)
                tr = QTransform().translate(self.end.x(), self.end.y())
                tr.rotate(math.degrees(angle))
                mask = tr.map(mask)
                outer = self._make_cap_ellipse(self.end, angle, 1, self._partner_cap_dims(1)[0])
                clip = outer.subtracted(mask)
                combined_stroke_path.addPath(clip)

                # Add inner circle to combined_fill_path
                inner = self._make_cap_inner(self.end, angle, self._partner_cap_dims(1)[1])
                combined_fill_path.addPath(inner)

                # Add side line rectangle to combined_fill_path
                just_inner = QPainterPath()
                just_inner.addRect(-self.stroke_width, -self.width * 0.5, self.stroke_width, self.width)
                tr_inner = QTransform().translate(self.end.x(), self.end.y())
                tr_inner.rotate(math.degrees(angle))
                just_inner = tr_inner.map(just_inner)
                combined_fill_path.addPath(just_inner)

            # Start closed connection
            if (hasattr(self, 'closed_connections') and self.closed_connections[0]
                and self.start_circle_stroke_color.alpha() > 0):
                tangent = self.calculate_cubic_tangent(0.0001)
                angle = math.atan2(tangent.y(), tangent.x())
                total_d = self.width + self.stroke_width * 2
                radius = total_d / 2

                # Create outer semi-circle and add to combined_stroke_path
                mask = QPainterPath()
                rect_width = total_d * 2
                rect_height = total_d * 2
                mask.addRect(0, -rect_height / 2, rect_width, rect_height)
                tr = QTransform().translate(self.start.x(), self.start.y())
                tr.rotate(math.degrees(angle))
                mask = tr.map(mask)

                outer = self._make_cap_ellipse(self.start, angle, 0, self._partner_cap_dims(0)[0])
                clip = outer.subtracted(mask)
                combined_stroke_path.addPath(clip)

                # Add inner circle to combined_fill_path
                inner = self._make_cap_inner(self.start, angle, self._partner_cap_dims(0)[1])
                combined_fill_path.addPath(inner)

                # Add side line rectangle to combined_fill_path
                just_inner = QPainterPath()
                just_inner.addRect(-self.stroke_width, -self.width * 0.5, self.stroke_width, self.width)
                tr_inner = QTransform().translate(self.start.x(), self.start.y())
                tr_inner.rotate(math.degrees(angle))
                just_inner = tr_inner.map(just_inner)
                combined_fill_path.addPath(just_inner)

            # End closed connection
            if (hasattr(self, 'closed_connections') and self.closed_connections[1]
                and self.end_circle_stroke_color.alpha() > 0):
                tangent = self.calculate_cubic_tangent(0.9999)
                angle = math.atan2(tangent.y(), tangent.x())
                total_d = self.width + self.stroke_width * 2
                radius = total_d / 2

                # Create outer semi-circle and add to combined_stroke_path
                mask = QPainterPath()
                rect_width = total_d * 2
                rect_height = total_d * 2
                mask.addRect(-rect_width, -rect_height / 2, rect_width, rect_height)
                tr = QTransform().translate(self.end.x(), self.end.y())
                tr.rotate(math.degrees(angle))
                mask = tr.map(mask)

                outer = self._make_cap_ellipse(self.end, angle, 1, self._partner_cap_dims(1)[0])
                clip = outer.subtracted(mask)
                combined_stroke_path.addPath(clip)

                # Add inner circle to combined_fill_path
                inner = self._make_cap_inner(self.end, angle, self._partner_cap_dims(1)[1])
                combined_fill_path.addPath(inner)

                # Add side line rectangle to combined_fill_path
                just_inner = QPainterPath()
                just_inner.addRect(-self.stroke_width, -self.width * 0.5, self.stroke_width, self.width)
                tr_inner = QTransform().translate(self.end.x(), self.end.y())
                tr_inner.rotate(math.degrees(angle))
                just_inner = tr_inner.map(just_inner)
                combined_fill_path.addPath(just_inner)

            # --- START: Skip strand body drawing in shadow-only mode ---
            if not getattr(self, 'shadow_only', False):
                # Draw combined_stroke_path with the stroke color
                painter.setPen(Qt.NoPen)
                self._paint_body_paths(painter, combined_stroke_path, combined_fill_path, _end_geometry)

                # Draw the side lines conditionally - this is after drawing the combined_stroke_path and combined_fill_path
                # (classic stroke_width line, or the styled band of a stylized free end)
                self._draw_side_lines(painter)
            # --- END: Skip strand body drawing in shadow-only mode ---

            # Shadow-only mode was already checked earlier
        
            # Define side_color for extension lines (needed even in shadow-only mode for pen setup)
            side_color = QColor(self.stroke_color)
            side_color.setAlpha(self.color.alpha())
        
            # Draw dashed extension lines with configured dash count and width (skip in shadow-only)
            if not shadow_only_mode:
                ext_len = getattr(self.canvas, 'extension_length', 100)
                dash_count = getattr(self.canvas, 'extension_dash_count', 10)
                # Determine dash width (thickness)
                dash_width = getattr(self.canvas, 'extension_dash_width', self.stroke_width)
                # Compute segment length so that there are dash_count dashes over ext_len
                dash_seg = ext_len / (2 * dash_count) if dash_count > 0 else ext_len
                # Get configured gap length between dashes or default to dash segment, invert for offset
                dash_gap = getattr(self.canvas, 'extension_dash_gap_length', dash_seg)
                dash_gap = -dash_gap
                # Setup pen for dashed line
                dash_pen = QPen(side_color, dash_width, Qt.CustomDashLine)
                # Uniform dash pattern: equal on/off lengths based on dash_seg
                pattern_len = dash_seg / dash_width if dash_width > 0 else dash_seg
                dash_pen.setDashPattern([pattern_len, pattern_len])
                dash_pen.setCapStyle(Qt.FlatCap)
                painter.setPen(dash_pen)
            # Start extension with gap offset at both ends
            if getattr(self, 'start_extension_visible', False) and not shadow_only_mode:
                tangent = self.calculate_cubic_tangent(0.0001)
                length = math.hypot(tangent.x(), tangent.y())
                if length:
                    unit = QPointF(tangent.x()/length, tangent.y()/length)
                    raw_end = QPointF(self._end_anchor(0).x() - unit.x()*ext_len, self._end_anchor(0).y() - unit.y()*ext_len)
                    start_pt = QPointF(self._end_anchor(0).x() + unit.x()*dash_gap, self._end_anchor(0).y() + unit.y()*dash_gap)
                    end_pt = QPointF(raw_end.x() + unit.x()*dash_gap, raw_end.y() + unit.y()*dash_gap)
                    painter.drawLine(start_pt, end_pt)
            # End extension with gap offset at both ends
            if getattr(self, 'end_extension_visible', False) and not shadow_only_mode:
                tangent_end = self.calculate_cubic_tangent(0.9999)
                length_end = math.hypot(tangent_end.x(), tangent_end.y())
                if length_end:
                    unit = QPointF(tangent_end.x()/length_end, tangent_end.y()/length_end)
                    raw_end = QPointF(self._end_anchor(1).x() + unit.x()*ext_len, self._end_anchor(1).y() + unit.y()*ext_len)
                    start_pt = QPointF(self._end_anchor(1).x() - unit.x()*dash_gap, self._end_anchor(1).y() - unit.y()*dash_gap)
                    end_pt = QPointF(raw_end.x() - unit.x()*dash_gap, raw_end.y() - unit.y()*dash_gap)
                    painter.drawLine(start_pt, end_pt)
            # --- NEW: Draw arrow heads ---
            arrow_len = getattr(self.canvas, 'arrow_head_length', 20)
            arrow_width = getattr(self.canvas, 'arrow_head_width', 10)
            # Arrow gap and shaft parameters
            # Distance between the strand end and the start of the arrow shaft (gap)
            arrow_gap_length = getattr(self.canvas, 'arrow_gap_length', 10)
            # Length of the arrow shaft itself
            arrow_line_length = getattr(self.canvas, 'arrow_line_length', 20)
            arrow_line_width = getattr(self.canvas, 'arrow_line_width', 10)
            # Fill and border styling
            if hasattr(self.canvas, 'use_default_arrow_color') and not self.canvas.use_default_arrow_color:
                fill_color = self.canvas.default_arrow_fill_color
            else:
                fill_color = self.color
            border_pen = QPen(self.stroke_color, getattr(self.canvas, 'arrow_head_stroke_width', 4))
            border_pen.setJoinStyle(Qt.MiterJoin)
            border_pen.setCapStyle(Qt.FlatCap)

            # Draw start arrow if visible (gap → shaft → head) - skip in shadow-only mode
            if getattr(self, 'start_arrow_visible', False) and not shadow_only_mode:
                tangent_start = self.calculate_cubic_tangent(0.0001)
                len_start = math.hypot(tangent_start.x(), tangent_start.y())
                if len_start:
                    unit = QPointF(tangent_start.x() / len_start, tangent_start.y() / len_start)
                    arrow_dir = QPointF(-unit.x(), -unit.y())
                    # Compute shaft start and end positions (skip gap first)
                    shaft_start = QPointF(
                        self._end_anchor(0).x() + arrow_dir.x() * arrow_gap_length,
                        self._end_anchor(0).y() + arrow_dir.y() * arrow_gap_length
                    )
                    shaft_end = QPointF(
                        shaft_start.x() + arrow_dir.x() * arrow_line_length,
                        shaft_start.y() + arrow_dir.y() * arrow_line_length
                    )
                    # Draw the arrow shaft
                    line_pen = QPen(self.stroke_color, arrow_line_width)
                    line_pen.setCapStyle(Qt.FlatCap)
                    painter.setPen(line_pen)
                    painter.setBrush(Qt.NoBrush)
                    painter.drawLine(shaft_start, shaft_end)
                    # Compute arrow head base at end of shaft and tip at head length
                    base_center = shaft_end
                    tip = QPointF(
                        base_center.x() + arrow_dir.x() * arrow_len,
                        base_center.y() + arrow_dir.y() * arrow_len
                    )
                    # Build arrow polygon before drawing
                    perp = QPointF(-arrow_dir.y(), arrow_dir.x())
                    left = QPointF(base_center.x() + perp.x() * arrow_width / 2,
                                   base_center.y() + perp.y() * arrow_width / 2)
                    right = QPointF(base_center.x() - perp.x() * arrow_width / 2,
                                    base_center.y() - perp.y() * arrow_width / 2)
                    arrow_poly = QPolygonF([tip, left, right])
                    # Fill the arrow head
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(fill_color)
                    painter.drawPolygon(arrow_poly)
                    # Draw an outline around the arrow head so it matches the strand border
                    painter.setPen(border_pen)
                    painter.setBrush(Qt.NoBrush)
                    painter.drawPolygon(arrow_poly)

            # Draw end arrow if visible (gap → shaft → head) - skip in shadow-only mode
            if getattr(self, 'end_arrow_visible', False) and not shadow_only_mode:
                tangent_end = self.calculate_cubic_tangent(0.9999)
                len_end = math.hypot(tangent_end.x(), tangent_end.y())
                if len_end:
                    unit = QPointF(tangent_end.x() / len_end, tangent_end.y() / len_end)
                    arrow_dir = QPointF(unit.x(), unit.y())
                    # Compute shaft start and end positions (skip gap first)
                    shaft_start = QPointF(
                        self._end_anchor(1).x() + arrow_dir.x() * arrow_gap_length,
                        self._end_anchor(1).y() + arrow_dir.y() * arrow_gap_length
                    )
                    shaft_end = QPointF(
                        shaft_start.x() + arrow_dir.x() * arrow_line_length,
                        shaft_start.y() + arrow_dir.y() * arrow_line_length
                    )
                    # Draw the arrow shaft
                    line_pen = QPen(self.stroke_color, arrow_line_width)
                    line_pen.setCapStyle(Qt.FlatCap)
                    painter.setPen(line_pen)
                    painter.setBrush(Qt.NoBrush)
                    painter.drawLine(shaft_start, shaft_end)
                    # Compute arrow head base at end of shaft and tip at head length
                    base_center = shaft_end
                    tip = QPointF(
                        base_center.x() + arrow_dir.x() * arrow_len,
                        base_center.y() + arrow_dir.y() * arrow_len
                    )
                    # Build arrow polygon before drawing
                    perp = QPointF(-arrow_dir.y(), arrow_dir.x())
                    left = QPointF(base_center.x() + perp.x() * arrow_width / 2,
                                   base_center.y() + perp.y() * arrow_width / 2)
                    right = QPointF(base_center.x() - perp.x() * arrow_width / 2,
                                    base_center.y() - perp.y() * arrow_width / 2)
                    arrow_poly = QPolygonF([tip, left, right])
                    # Fill the arrow head
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(fill_color)
                    painter.drawPolygon(arrow_poly)
                    # Draw an outline around the arrow head so it matches the strand border
                    painter.setPen(border_pen)
                    painter.setBrush(Qt.NoBrush)
                    painter.drawPolygon(arrow_poly)
            # --- END NEW ---

            # --- Draw full strand arrow on TOP of strand body (if not hidden) ---
            if getattr(self, 'full_arrow_visible', False) and not shadow_only_mode: # 'not self.is_hidden' is implicit due to earlier return
                painter.save()
                try:
            
                    # --- Draw Arrowhead first to calculate base position ---
                    arrow_head_len = getattr(self.canvas, 'arrow_head_length', 20)
                    arrow_head_width = getattr(self.canvas, 'arrow_head_width', 10)

                    # Use custom arrow color if set, otherwise default to strand color
                    default_arrow_head_fill_color = self.color if self.color else QColor(Qt.black)
                    if hasattr(self, 'arrow_color'):
                        arrow_head_fill_color = self.arrow_color
                    else:
                        arrow_head_fill_color = self.canvas.default_arrow_fill_color if hasattr(self.canvas, 'use_default_arrow_color') and not self.canvas.use_default_arrow_color else default_arrow_head_fill_color

                    # Apply transparency if set
                    if hasattr(self, 'arrow_transparency'):
                        transparency = self.arrow_transparency / 100.0  # Convert from percentage to 0-1
                        arrow_head_fill_color = QColor(arrow_head_fill_color)
                        arrow_head_fill_color.setAlphaF(transparency)
            
                    arrow_head_border_pen = QPen(self.stroke_color, getattr(self.canvas, 'arrow_head_stroke_width', 4))
                    arrow_head_border_pen.setJoinStyle(Qt.MiterJoin)
                    arrow_head_border_pen.setCapStyle(Qt.FlatCap)

                    # Calculate the tangent at the endpoint to determine arrow direction
                    # Use a point very close to the end to get the tangent
                    tangent_at_end = self.calculate_cubic_tangent(0.999)
                    len_at_end = math.hypot(tangent_at_end.x(), tangent_at_end.y())

                    if len_at_end > 0:
                        # Unit vector pointing along the curve at the endpoint
                        unit_vector_shaft = QPointF(tangent_at_end.x() / len_at_end, tangent_at_end.y() / len_at_end)

                        # Perpendicular vector to the shaft direction (for arrow width)
                        perp_vector = QPointF(-unit_vector_shaft.y(), unit_vector_shaft.x())

                        # Calculate the two base corners at the endpoint
                        left_point = self.end + perp_vector * (arrow_head_width / 2)
                        right_point = self.end - perp_vector * (arrow_head_width / 2)

                        # Calculate tip position extending outward from the endpoint
                        # The tip should be arrow_head_len away from the endpoint along the shaft direction
                        tip = self.end + unit_vector_shaft * arrow_head_len

                        # --- Draw Shaft (the entire strand path) ---
                        full_arrow_shaft_line_width = getattr(self.canvas, 'arrow_line_width', 10)
                        # Use custom arrow color for shaft if set
                        shaft_color = getattr(self, 'arrow_color', self.stroke_color)
                        if hasattr(self, 'arrow_transparency'):
                            shaft_color = QColor(shaft_color)
                            shaft_color.setAlphaF(self.arrow_transparency / 100.0)

                        # Use the exact strand path as the shaft
                        shaft_path = self.get_path()  # This uses all the control points and bias settings

                        # Draw the shaft with pattern (entire strand path)
                        self.draw_arrow_shaft_with_pattern(painter, shaft_path, shaft_color, full_arrow_shaft_line_width)
                        # --- End Shaft ---
                
                        # Create the arrow polygon
                        arrow_head_poly = QPolygonF([tip, left_point, right_point])

                        # Fill the arrow with optional texture (only if arrow head is visible)
                        if getattr(self, 'arrow_head_visible', True):
                            painter.setPen(Qt.NoPen)
                            self.apply_arrow_texture_brush(painter, arrow_head_fill_color)
                            painter.drawPolygon(arrow_head_poly)

                            # Draw the border
                            painter.setPen(arrow_head_border_pen)
                            painter.setBrush(Qt.NoBrush)
                            painter.drawPolygon(arrow_head_poly)
                finally:
                    painter.restore()
            # --- END Draw full strand arrow on TOP ---

            # Ensure the initial save is restored
        finally:
            painter.restore() # RESTORE 1

    def remove_attached_strands(self):
        """Recursively remove all attached strands."""
        for attached_strand in self.attached_strands:
            attached_strand.remove_attached_strands()
        self.attached_strands.clear()

    def is_attachable(self):
        """
        Determine if the strand is attachable.
        Returns True if the strand is attachable, False otherwise.
        """
        # A strand is not attachable if both ends have circles (i.e., has_circles is [True, True])
        return not all(self.has_circles)


    def is_point_near(self, pos):
        """Check if a point is within the start or end selection path."""
        contains_start = self.get_start_selection_path().contains(pos)
        contains_end = self.get_end_selection_path().contains(pos)
        return contains_start or contains_end
    def update_control_points_from_geometry(self):
        """Update control points based on current start and end positions."""
        # Calculate control points at 1/3 and 2/3 along the line
        dx = self.end.x() - self.start.x()
        dy = self.end.y() - self.start.y()
        
        self.control_point1 = QPointF(
            self.start.x() + dx / 3,
            self.start.y() + dy / 3
        )
        self.control_point2 = QPointF(
            self.start.x() + 2 * dx / 3,
            self.start.y() + 2 * dy / 3
        )   
        
        # Update the center control point as the midpoint between control_point1 and control_point2
        # Reset the lock status since we're recalculating from geometry
        self.control_point_center = QPointF(
            (self.control_point1.x() + self.control_point2.x()) / 2,
            (self.control_point1.y() + self.control_point2.y()) / 2
        )
        # Reset the lock when recalculating from geometry
        self.control_point_center_locked = False

    def update_control_points(self, reset_control_points=True):
        """
        If reset_control_points=False, do not recalculate them from geometry,
        only re-run update_shape() so we keep the loaded control points.
        """
        if reset_control_points:
            self.update_control_points_from_geometry()
        self.update_shape()
