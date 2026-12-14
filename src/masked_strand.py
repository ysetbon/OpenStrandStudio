import copy
import time
import math
from strand import Strand
from PyQt5.QtCore import QPointF, Qt, QRectF
from PyQt5.QtGui import (
    QColor, QPainter, QPen, QBrush, QPainterPath, QPainterPathStroker,  QTransform, QRadialGradient
)
from render_utils import RenderUtils
from PyQt5.QtGui import QPainterPath, QPainterPathStroker
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import (
    QColor, QPainter, QPen, QBrush, QPainterPath, QPainterPathStroker
)
def deletion_box_corners(rect):
    """The four corners (tl, tr, br, bl) of an erase box, or None when it
    cannot be read. Boxes come as four corners (the usual form), as two
    corners (top_left / bottom_right: the other two complete the rectangle)
    or as x / y / width / height. A box with a missing or non-finite number
    (a damaged file) is None: it erases nothing rather than an arbitrary part
    of the mask."""
    def point(value):
        x, y = float(value[0]), float(value[1])
        if not (math.isfinite(x) and math.isfinite(y)):
            raise ValueError('not finite')
        return QPointF(x, y)

    try:
        if 'top_left' in rect and 'bottom_right' in rect:
            tl, br = point(rect['top_left']), point(rect['bottom_right'])
            tr = point(rect['top_right']) if 'top_right' in rect else QPointF(br.x(), tl.y())
            bl = point(rect['bottom_left']) if 'bottom_left' in rect else QPointF(tl.x(), br.y())
            return tl, tr, br, bl
        if all(k in rect for k in ('x', 'y', 'width', 'height')):
            origin = point((rect['x'], rect['y']))
            x, y = origin.x(), origin.y()
            w, h = float(rect['width']), float(rect['height'])
            if not (math.isfinite(w) and math.isfinite(h)):
                return None
            return QPointF(x, y), QPointF(x + w, y), QPointF(x + w, y + h), QPointF(x, y + h)
    except (TypeError, ValueError, IndexError, KeyError, OverflowError):
        return None
    return None


def four_corner_boxes(rects):
    """Erase boxes as the app itself writes them: a new list of new boxes, each
    with its four corners. A file may hold a box as two corners or as x / y /
    width / height; Move Group, Rotate Group and the shadow read the four
    corners. A box that cannot be read (see deletion_box_corners) erases
    nothing, so it is left out."""
    boxes = []
    for rect in rects or []:
        corners = deletion_box_corners(rect) if isinstance(rect, dict) else None
        if corners is None:
            continue
        box = {key: copy.deepcopy(value) for key, value in rect.items()
               if 'top_left' in rect or key not in ('x', 'y', 'width', 'height')}
        for key, corner in zip(('top_left', 'top_right', 'bottom_right', 'bottom_left'), corners):
            if key not in box:
                box[key] = (corner.x(), corner.y())
        boxes.append(box)
    return boxes


def deletion_box_path(rect):
    """The erase box as a closed path (empty when it cannot be read)."""
    path = QPainterPath()
    corners = deletion_box_corners(rect) if isinstance(rect, dict) else None
    if corners is None:
        return path
    path.moveTo(corners[0])
    for corner in corners[1:]:
        path.lineTo(corner)
    path.closeSubpath()
    return path


class MaskedStrand(Strand):
    
    """
    Represents a strand that is a result of masking two other strands, without control points.
    """
    def __init__(self, first_selected_strand, second_selected_strand, set_number=None):
        # Initialize without control points
        self.first_selected_strand = first_selected_strand
        self.second_selected_strand = second_selected_strand
        self._attached_strands = []
        self._has_circles = [False, False]
        self.is_selected = False
        self.is_hidden = False # Indicates if the masked strand is hidden
        self.shadow_only = False # Indicates if the masked strand is in shadow-only mode
        self.hide_shadow = False # When True, this masked strand casts no shadow onto other strands
        self.custom_mask_path = None
        self.deletion_rectangles = []
        # Strand Style: None = follow the top (first) strand (strand_style.py)
        self.strand_style = None
        self.base_center_point = None
        self.edited_center_point = None
        # Inherit shadow color from first selected strand if available
        self.shadow_color = first_selected_strand.shadow_color if first_selected_strand else QColor(0, 0, 0, 150)
        if first_selected_strand and second_selected_strand:
            super().__init__(
                first_selected_strand.start,
                first_selected_strand.end,
                first_selected_strand.width,
                color=first_selected_strand.color,
                stroke_color=first_selected_strand.stroke_color,
                stroke_width=first_selected_strand.stroke_width,
                set_number=set_number if set_number is not None else int(f"{first_selected_strand.set_number}{second_selected_strand.set_number}"),
                layer_name=f"{first_selected_strand.layer_name}_{second_selected_strand.layer_name}"
            )
            # Override control points to None
            self.control_point1 = None
            self.control_point2 = None
            
            # Calculate initial center point
            self.calculate_center_point()
            
            # Log initialization with safe center point handling
            if self.edited_center_point:
                pass
            else:
                pass
        else:
            super().__init__(QPointF(0, 0), QPointF(1, 1), 1)
            self.set_number = set_number
            self.layer_name = ""
            self.control_point1 = None
            self.control_point2 = None

    @property
    def attached_strands(self):
        """Get only the strands directly attached to this masked strand."""
        # Only return the strands directly attached to this masked strand
        # NOT the attached strands of the component strands
        return self._attached_strands.copy()

    @attached_strands.setter
    def attached_strands(self, value):
        self._attached_strands = value

    @property
    def has_circles(self):
        """Get the circle status from both selected strands."""
        return [False, False]


    @has_circles.setter
    def has_circles(self, value):
        self._has_circles = [False, False]
    def update_shape(self):

        pass

    def force_path_update(self):
        """Override force_path_update for MaskedStrand since it doesn't use path caching."""
        # MaskedStrand doesn't cache paths, so nothing to clear
        pass

    def get_path(self):
        """Get the path representing the masked strand as a straight line."""
        path = QPainterPath()
        path.moveTo(self.start)
        path.lineTo(self.end)
        return path

    def set_custom_mask(self, mask_path):
        """Set a custom mask path for this masked strand."""
        self.custom_mask_path = mask_path
        if hasattr(self, '_shadow_blocker_cache'):
            delattr(self, '_shadow_blocker_cache')
        # Recalculate center point when mask changes
        self.calculate_center_point()
        
        # Add null check before accessing edited_center_point
        if self.edited_center_point:
            pass
        else:
            pass
            
        # Save the current state of deletion rectangles
        if hasattr(self, 'deletion_rectangles'):
            pass

    def reset_mask(self):
        """Reset to the default intersection mask."""
        self.custom_mask_path = None
        self.deletion_rectangles = []  # Clear the deletion rectangles
        if hasattr(self, '_shadow_blocker_cache'):
            delattr(self, '_shadow_blocker_cache')
    def get_masked_shadow_path(self):
        """
        Get the path representing the shadow of the masked area.
        This is used for visual effects like highlighting the intersection.
        Always calculates a fresh shadow path without caching.
        """
        if not self.first_selected_strand or not self.second_selected_strand:
            return QPainterPath()

        # Get the base paths for both strands - always fresh calculation
        shadow_width_offset = self.canvas.max_blur_radius if hasattr(self.canvas, 'max_blur_radius') else 20  # Use consistent shadow size

        # Get fresh paths from both strands - explicitly call get_path() here
        path1 = self.first_selected_strand.get_path()
        path2 = self.second_selected_strand.get_path()

        shadow_width1 = self.first_selected_strand.width + self.first_selected_strand.stroke_width * 2 + shadow_width_offset
        shadow_stroker = QPainterPathStroker()
        shadow_stroker.setWidth(shadow_width1)
        shadow_stroker.setJoinStyle(Qt.MiterJoin)
        shadow_stroker.setCapStyle(Qt.RoundCap)  # Use RoundCap for smoother shadows
        shadow_path1 = shadow_stroker.createStroke(path1)
        styled1 = self._styled_footprint(self.first_selected_strand, margin=shadow_width_offset / 2.0)
        if not styled1.isEmpty():
            shadow_path1 = styled1
        # Include start circle of attached strands when visible
        circle1 = self._get_strand_start_circle_path(self.first_selected_strand, shadow_width1 / 2)
        if not circle1.isEmpty():
            shadow_path1 = shadow_path1.united(circle1)

        # path2 already fetched above
        shadow_width2 = self.second_selected_strand.width + self.second_selected_strand.stroke_width * 2 + shadow_width_offset
        shadow_stroker = QPainterPathStroker()
        shadow_stroker.setWidth(shadow_width2)
        shadow_stroker.setJoinStyle(Qt.MiterJoin)
        shadow_stroker.setCapStyle(Qt.RoundCap)  # Use RoundCap for smoother shadows
        shadow_path2 = shadow_stroker.createStroke(path2)
        styled2 = self._styled_footprint(self.second_selected_strand, margin=shadow_width_offset / 2.0)
        if not styled2.isEmpty():
            shadow_path2 = styled2
        # Include start circle of attached strands when visible
        circle2 = self._get_strand_start_circle_path(self.second_selected_strand, shadow_width2 / 2)
        if not circle2.isEmpty():
            shadow_path2 = shadow_path2.united(circle2)

        # Calculate fresh intersection
        intersection_path = shadow_path1.intersected(shadow_path2)
        path_shadow = intersection_path

        # Log bounds before deletions

        # Apply any deletion rectangles to the shadow path
        if hasattr(self, 'deletion_rectangles') and self.deletion_rectangles:
            for rect in self.deletion_rectangles:
                # Use corner-based data for precise deletion
                top_left = QPointF(*rect['top_left'])
                top_right = QPointF(*rect['top_right'])
                bottom_left = QPointF(*rect['bottom_left'])
                bottom_right = QPointF(*rect['bottom_right'])
                deletion_path = QPainterPath()

                deletion_path.moveTo(top_left)
                deletion_path.lineTo(top_right)
                deletion_path.lineTo(bottom_right)
                deletion_path.lineTo(bottom_left)
                deletion_path.closeSubpath()

                path_shadow = path_shadow.subtracted(deletion_path)

        # Log shadow path information for debugging
        # Moved logging after potential deletions
        return path_shadow
    def get_mask_path_stroke(self):
        """
        Get the path representing the masked area.
        This includes base intersection and also subtracts any deletion rectangles.
        ALWAYS recalculates based on current component strands and deletion rectangles.
        """
        if not self.first_selected_strand or not self.second_selected_strand:
            return QPainterPath()

        # Get the base paths for both strands
        path1 = self.get_stroked_path_for_strand(self.first_selected_strand)
        path2 = self.get_stroked_path_for_strand(self.second_selected_strand)

        # Create the mask by intersecting the paths - Always start fresh
        result_path = path1.intersected(path2)

        # Initialize mask_path with the base intersection
        mask_path = result_path
        # Apply any saved deletion rectangles
        if hasattr(self, 'deletion_rectangles') and self.deletion_rectangles:
            for rect in self.deletion_rectangles:
                deletion_path = deletion_box_path(rect)
                if deletion_path.isEmpty():
                    continue
                mask_path = mask_path.subtracted(deletion_path)
        # Return fresh mask including deletions
        return mask_path
            
    @staticmethod
    def _closed_for_stroke(path):
        """Copy of *path* with every subpath closed.

        The intersection that makes the mask path can leave its last side
        implied: filling closes it, but stroking it draws only the other
        sides, so a selection outline lacked one edge of the crossing."""
        closed = QPainterPath()
        count = path.elementCount()
        open_subpath = False
        i = 0
        while i < count:
            element = path.elementAt(i)
            if element.type == QPainterPath.MoveToElement:
                if open_subpath:
                    closed.closeSubpath()
                closed.moveTo(element.x, element.y)
                open_subpath = True
            elif element.type == QPainterPath.LineToElement:
                closed.lineTo(element.x, element.y)
            elif element.type == QPainterPath.CurveToElement and i + 2 < count:
                control2 = path.elementAt(i + 1)
                end = path.elementAt(i + 2)
                closed.cubicTo(element.x, element.y, control2.x, control2.y, end.x, end.y)
                i += 2
            i += 1
        if open_subpath:
            closed.closeSubpath()
        return closed

    def get_mask_path(self):
        """
        Get the path representing the masked area.
        This includes base intersection and also subtracts any deletion rectangles.
        ALWAYS recalculates based on current component strands and deletion rectangles.
        """
        if not self.first_selected_strand or not self.second_selected_strand:
            return QPainterPath()

        # Get the base paths for both strands
        path1 = self.get_path_for_strand(self.first_selected_strand)
        path2 = self.get_stroked_path_for_strand_extended(self.second_selected_strand)

        # Create the mask by intersecting the paths - Always start fresh
        result_path = path1.intersected(path2)

        # Initialize mask_path with the base intersection
        mask_path = result_path
        # Apply any saved deletion rectangles
        if hasattr(self, 'deletion_rectangles') and self.deletion_rectangles:
            for rect in self.deletion_rectangles:
                deletion_path = deletion_box_path(rect)
                if deletion_path.isEmpty():
                    continue
                mask_path = mask_path.subtracted(deletion_path)
        # Return fresh mask including deletions
        return mask_path

    def get_selection_path(self):
        """Get the exact rendered footprint of the mask for hit-testing.

        The mask is drawn as the stroke-layer intersection (get_mask_path_stroke)
        with the fill intersection (get_mask_path) on top, so the clickable area
        is the union of both — including the visible stroke edge."""
        return self.get_mask_path_stroke().united(self.get_mask_path())

    def _get_strand_start_circle_path(self, strand, radius):
        """Build the half-circle path at a strand's start point if the circle is visible.
        Returns an empty QPainterPath when the circle should not be included."""
        from attached_strand import AttachedStrand

        # Only attached strands have a start circle that needs including
        if not isinstance(strand, AttachedStrand):
            return QPainterPath()

        # Check that the circle is enabled and visually drawn
        if not (hasattr(strand, 'has_circles') and strand.has_circles[0]):
            return QPainterPath()
        if hasattr(strand, 'start_circle_stroke_color') and strand.start_circle_stroke_color.alpha() <= 0:
            return QPainterPath()

        # When the start end is drawn as an elliptical cap, the matching ellipse
        # is added separately by _elliptical_caps_path. A full circle here would
        # bulge past that ellipse and make the mask render a plain semicircle
        # instead of the ellipse, so skip the circle for elliptical start caps.
        try:
            if strand._partner_cap_dims(0)[0] is not None:
                return QPainterPath()
        except Exception:
            pass

        # Build a full ellipse at the start point – the half that overlaps
        # the strand body is already covered by the stroked path, so unioning
        # a full ellipse effectively adds only the visible half-circle.
        circle = QPainterPath()
        circle.addEllipse(strand.start, radius, radius)
        return circle

    def _elliptical_caps_path(self, strand, use_inner):
        """Union of the elliptical end-cap shapes for a component strand.

        When a component strand has the elliptical end-cap option enabled, its
        drawn body bulges past the flat-capped rectangle at the connected end(s)
        by a half-ellipse whose depth matches the partner strand (angle-scaled only
        on the unfolded attached child via `_partner_cap_dims`). The mask intersection
        is otherwise computed from the plain stroked rectangle, so without this the
        mask still assumes a semicircle/flat cap and ignores the ellipse. We add the
        full cap ellipse at each elliptical end so the mask follows the actual drawn
        shape.

        use_inner selects the fill-size ellipse (this strand's width) vs the
        stroke-size ellipse (width + 2*stroke). Returns an empty path when the
        strand has no elliptical caps.
        """
        caps = QPainterPath()
        if not hasattr(strand, '_partner_cap_dims'):
            return caps
        for end_index in (0, 1):
            try:
                partner_total, partner_width = strand._partner_cap_dims(end_index)
            except Exception:
                partner_total, partner_width = None, None
            if partner_total is None:
                continue
            center = strand.start if end_index == 0 else strand.end
            try:
                angle = strand._junction_tangent_angle(end_index)
            except Exception:
                continue
            if use_inner:
                cap = strand._make_cap_inner(center, angle, partner_width)
            else:
                cap = strand._make_cap_ellipse(center, angle, end_index, partner_total)
            caps = cap if caps.isEmpty() else caps.united(cap)
        return caps

    def _styled_footprint(self, strand, inner=False, margin=0.0):
        """The component's footprint when one of its free ends is stylized
        (see end_style.py), else an empty path so the caller keeps its
        classic stroker. Following the elliptical-cap precedent, the mask is
        recomputed from the live components on every paint, so it follows a
        trimmed, angled or extended end automatically."""
        if not hasattr(strand, 'get_footprint_path'):
            return QPainterPath()
        try:
            return strand.get_footprint_path(inner=inner, margin=margin)
        except Exception:
            return QPainterPath()

    def get_path_for_strand(self, strand):
        """Helper method to get the stroked path for a strand."""
        path = strand.get_path()
        stroker = QPainterPathStroker()
        stroker.setWidth(strand.width)
        stroker.setJoinStyle(Qt.MiterJoin)
        stroker.setCapStyle(Qt.FlatCap)
        stroked = stroker.createStroke(path)
        styled = self._styled_footprint(strand, inner=True)
        if not styled.isEmpty():
            stroked = styled
        # Include start circle of attached strands when visible
        circle = self._get_strand_start_circle_path(strand, strand.width / 2)
        if not circle.isEmpty():
            stroked = stroked.united(circle)
        # Include elliptical end-cap bulges so the mask follows the drawn shape
        caps = self._elliptical_caps_path(strand, use_inner=True)
        if not caps.isEmpty():
            stroked = stroked.united(caps)
        return stroked
    def get_stroked_path_for_strand(self, strand):
        """Helper method to get the stroked path for a strand."""
        path = strand.get_path()
        stroker = QPainterPathStroker()
        stroker.setWidth(strand.width + strand.stroke_width * 2  )
        stroker.setJoinStyle(Qt.MiterJoin)
        stroker.setCapStyle(Qt.FlatCap)
        stroked = stroker.createStroke(path)
        styled = self._styled_footprint(strand)
        if not styled.isEmpty():
            stroked = styled
        # Include start circle of attached strands when visible
        circle = self._get_strand_start_circle_path(strand, (strand.width + strand.stroke_width * 2) / 2)
        if not circle.isEmpty():
            stroked = stroked.united(circle)
        # Include elliptical end-cap bulges so the mask follows the drawn shape
        caps = self._elliptical_caps_path(strand, use_inner=False)
        if not caps.isEmpty():
            stroked = stroked.united(caps)
        return stroked
    def get_stroked_path_for_strand_extended(self, strand):
        """Helper method to get the stroked path for a strand."""
        path = strand.get_path()
        stroker = QPainterPathStroker()
        stroker.setWidth(strand.width + strand.stroke_width * 2  +4)
        stroker.setJoinStyle(Qt.MiterJoin)
        stroker.setCapStyle(Qt.FlatCap)
        stroked = stroker.createStroke(path)
        styled = self._styled_footprint(strand, margin=2.0)
        if not styled.isEmpty():
            stroked = styled
        # Include start circle of attached strands when visible
        circle = self._get_strand_start_circle_path(strand, (strand.width + strand.stroke_width * 2 + 4) / 2)
        if not circle.isEmpty():
            stroked = stroked.united(circle)
        # Include elliptical end-cap bulges so the mask follows the drawn shape
        caps = self._elliptical_caps_path(strand, use_inner=False)
        if not caps.isEmpty():
            stroked = stroked.united(caps)
        return stroked
    def get_stroked_path_for_strand_with_shadow(self, strand):
        """Helper method to get the stroked path for a strand."""
        path = strand.get_path()
        shadow_width = strand.width + strand.stroke_width * 2 + self.canvas.max_blur_radius
        stroker = QPainterPathStroker()
        stroker.setWidth(shadow_width)
        stroker.setJoinStyle(Qt.MiterJoin)
        stroker.setCapStyle(Qt.FlatCap)
        stroked = stroker.createStroke(path)
        styled = self._styled_footprint(strand, margin=self.canvas.max_blur_radius / 2.0)
        if not styled.isEmpty():
            stroked = styled
        # Include start circle of attached strands when visible
        circle = self._get_strand_start_circle_path(strand, shadow_width / 2)
        if not circle.isEmpty():
            stroked = stroked.united(circle)
        # Include elliptical end-cap bulges so the shadow follows the drawn shape
        caps = self._elliptical_caps_path(strand, use_inner=False)
        if not caps.isEmpty():
            stroked = stroked.united(caps)
        return stroked

    def get_stroked_path_for_strand_with_shadow_extended(self, strand):
        """Helper method to get the stroked path for a strand."""
        path = strand.get_path()
        shadow_width = strand.width + strand.stroke_width * 2 + self.canvas.max_blur_radius
        stroker = QPainterPathStroker()
        stroker.setWidth(shadow_width)
        stroker.setJoinStyle(Qt.MiterJoin)
        stroker.setCapStyle(Qt.FlatCap)
        stroked = stroker.createStroke(path)
        styled = self._styled_footprint(strand, margin=self.canvas.max_blur_radius / 2.0)
        if not styled.isEmpty():
            stroked = styled
        # Include start circle of attached strands when visible
        circle = self._get_strand_start_circle_path(strand, shadow_width / 2)
        if not circle.isEmpty():
            stroked = stroked.united(circle)
        # Include elliptical end-cap bulges so the shadow follows the drawn shape
        caps = self._elliptical_caps_path(strand, use_inner=False)
        if not caps.isEmpty():
            stroked = stroked.united(caps)
        return stroked

    def _intersection_shadow_visible(self):
        """Whether the mask's internal intersection shading should be drawn.

        The shading is the over-strand's shadow on the under-strand, so it is
        keyed as (mask -> under-strand) in the shadow overrides — the same key
        the shadow editor's mask rows toggle.
        """
        if not (self.canvas and hasattr(self.canvas, 'layer_state_manager')
                and self.second_selected_strand):
            return True
        return self.canvas.layer_state_manager.get_shadow_visibility(
            self.layer_name, self.second_selected_strand.layer_name)

    def draw(self, painter, skip_painter_setup=False):
        """Draw the masked strand and apply corner-based deletion rectangles."""
        if hasattr(self, 'deletion_rectangles'):
            pass

        if not self.first_selected_strand or not self.second_selected_strand:
            return

        painter.save()
        try:
            # Leave the selection outline of a strand above the crossing on top
            self._clip_highlights(painter)

            # When zoomed (either in or out) OR panned, use direct drawing without temporary image
            # optimization to avoid clipping issues that can occur with bounds calculations
            zoom_factor = getattr(self.canvas, 'zoom_factor', 1.0) if hasattr(self, 'canvas') and self.canvas else 1.0
            is_panned = False
            if hasattr(self, 'canvas') and self.canvas:
                pan_x = getattr(self.canvas, 'pan_offset_x', 0)
                pan_y = getattr(self.canvas, 'pan_offset_y', 0)
                is_panned = (pan_x != 0 or pan_y != 0)
            if zoom_factor != 1.0 or is_panned:
                # logging.info(f"[MaskedStrand.draw] Zoomed ({zoom_factor}), using direct drawing without temp image optimization")
                self._draw_direct(painter)
                return
            # Enable high-quality antialiasing for the entire drawing process
            if not skip_painter_setup:
                RenderUtils.setup_painter(painter, enable_high_quality=True)

            # NEW: Check if hidden
            if self.is_hidden:
                # Draw dashed outline over the mask area
                return # Don't draw anything else

            try:
                # Try different import approaches for robustness
                try:
                    from shader_utils import draw_mask_lift_shadow
                except ImportError:
                    from src.shader_utils import draw_mask_lift_shadow
            
                # Check if shadowing is disabled in the canvas (same as regular strands)
                if hasattr(self.canvas, 'shadow_enabled') and not self.canvas.shadow_enabled:
                    pass
                # Only draw shadows if this strand should draw its own shadow
                elif self._casts_own_shadow():
                
                    # Resolve shadow colour: canvas setting → existing strand colour fallback
                    shadow_color = None
                    if hasattr(self, 'canvas') and self.canvas and hasattr(self.canvas, 'default_shadow_color'):
                        shadow_color = self.canvas.default_shadow_color
                        # Also mirror it locally so subsequent draws can fall back to it
                        self.shadow_color = QColor(shadow_color)

                    # Secondary fallback: use the first component strand's current shadow colour
                    if (
                        shadow_color is None
                        and hasattr(self, 'first_selected_strand')
                        and self.first_selected_strand
                        and hasattr(self.first_selected_strand, 'shadow_color')
                        and self.first_selected_strand.shadow_color
                    ):
                        shadow_color = QColor(self.first_selected_strand.shadow_color)

                    # Tertiary fallback: use our own stored colour
                    if shadow_color is None and hasattr(self, 'shadow_color') and self.shadow_color:
                        shadow_color = QColor(self.shadow_color)

                    # The first strand's shadow on the second strand, where the mask
                    # lifts it (computed with the first strand's own shadow pass, so it
                    # matches a genuine crossing). A mask casts no other shadow.
                    if self._intersection_shadow_visible():
                        draw_mask_lift_shadow(
                            painter,
                            self,
                            shadow_color,
                            num_steps=self.canvas.num_steps if hasattr(self.canvas, 'num_steps') else 3,
                            max_blur_radius=self.canvas.max_blur_radius if hasattr(self.canvas, 'max_blur_radius') else 29.99,
                        )

            except Exception as e:
                # Attempt to refresh even if there was an error
                try:
                    self.force_shadow_refresh()
                except Exception as refresh_error:
                    pass

            # --- START: Skip visual rendering in shadow-only mode ---
            if getattr(self, 'shadow_only', False):
                # In shadow-only mode, skip all visual drawing but preserve shadows
                return
            # --- END: Skip visual rendering in shadow-only mode ---

            # FINAL LAYER: Draw the mask intersection with antialiasing
            try:
                if hasattr(self, 'first_selected_strand') and self.first_selected_strand:
                        # Draw the intersection area as a solid path with perfect antialiasing
                        painter.save()
                        try:
                            painter.setRenderHint(QPainter.Antialiasing, True)
                            painter.setRenderHint(QPainter.HighQualityAntialiasing, True)
                            painter.setPen(Qt.NoPen)
                            self._clip_piece(painter)
                            stroke_mask_path = None
                            try:
                                fresh_mask_path = self.get_mask_path_stroke()
                                if not fresh_mask_path.isEmpty():
                                    painter.setBrush(self.first_selected_strand.stroke_color)
                                    painter.drawPath(fresh_mask_path)
                                    stroke_mask_path = fresh_mask_path
                            except Exception as _e:
                                pass
                            try:
                                # Recreate the intersection mask (including deletion rects if present)
                                fresh_mask_path = self.get_mask_path()
                                if not fresh_mask_path.isEmpty():
                                    painter.setBrush(self.first_selected_strand.color)
                                    painter.drawPath(fresh_mask_path)
                                    self._paint_style_bevel(painter, fresh_mask_path)
                                    self._paint_top_end_knots(painter, stroke_mask_path, fresh_mask_path)
                            except Exception as _e:
                                pass
                            self._restore_shadows_on_piece(painter)

                        finally:
                            painter.restore()
  
            except Exception as e:
                pass
        
            # Debug output
        
            # Restore the painter state
        finally:
            painter.restore()

    def _paint_style_bevel(self, painter, mask_fill_path):
        """Shade the mask's fill like its top strand (or with its own Strand
        Style), clipped to the mask path, erased parts included (see
        strand_style.paint_mask_bevel)."""
        try:
            try:
                from strand_style import paint_mask_bevel
            except ImportError:
                from src.strand_style import paint_mask_bevel
            paint_mask_bevel(painter, self, mask_fill_path)
        except Exception:
            pass

    def _paint_top_end_knots(self, painter, stroke_mask_path, mask_fill_path):
        """Where the mask's piece lies on a stopper knot of its top strand,
        paint the knot's crossings again, inside the piece (see end_knot.py):
        the piece has just covered them with the plain colours."""
        top = getattr(self, 'first_selected_strand', None)
        if top is None or stroke_mask_path is None or not hasattr(top, '_end_geometry'):
            return
        try:
            geometry = top._end_geometry()
            if not getattr(geometry, 'knots', None):
                return
            try:
                import end_knot
                from strand_style import effective_style
            except ImportError:
                from src import end_knot
                from src.strand_style import effective_style
            end_knot.paint(painter, top, geometry, effective_style(self),
                           stroke_clip=stroke_mask_path, fill_clip=mask_fill_path)
        except Exception:
            pass

    def _clip_piece(self, painter):
        """Keep the piece off the strands above both of the mask's strands
        (see shader_utils._covering_strands)."""
        try:
            try:
                from shader_utils import clip_mask_piece
            except ImportError:
                from src.shader_utils import clip_mask_piece
            clip_mask_piece(painter, self)
        except Exception:
            pass

    def _clip_highlights(self, painter):
        """Keep everything the mask paints off the selection outlines of the
        strands above both of its strands (see
        shader_utils.clip_painted_highlights)."""
        try:
            try:
                from shader_utils import clip_painted_highlights
            except ImportError:
                from src.shader_utils import clip_painted_highlights
            clip_painted_highlights(painter, self)
        except Exception:
            pass

    def _restore_shadows_on_piece(self, painter):
        """Put back the shadows the piece just painted over (see
        shader_utils.draw_mask_restored_shadows)."""
        canvas = getattr(self, 'canvas', None)
        if canvas is None or (hasattr(canvas, 'shadow_enabled') and not canvas.shadow_enabled):
            return
        try:
            try:
                from shader_utils import draw_mask_restored_shadows
            except ImportError:
                from src.shader_utils import draw_mask_restored_shadows
            # The colour the strands' own passes use, so their cached paths are reused.
            draw_mask_restored_shadows(
                painter,
                self,
                getattr(canvas, 'default_shadow_color', None),
                num_steps=canvas.num_steps if hasattr(canvas, 'num_steps') else 3,
                max_blur_radius=canvas.max_blur_radius if hasattr(canvas, 'max_blur_radius') else 29.99,
            )
        except Exception:
            pass

    def _casts_own_shadow(self):
        """Whether draw() and _draw_direct() (zoomed or panned) paint this
        mask's shadow: one test for both, so zooming never changes it."""
        if hasattr(self, 'should_draw_shadow') and not self.should_draw_shadow:
            return False
        if getattr(self, 'hide_shadow', False):
            return False
        canvas = getattr(self, 'canvas', None)
        if (getattr(canvas, 'shadow_selected_only', False)
                and self is not getattr(canvas, 'selected_strand', None)
                and self is not getattr(canvas, 'selected_attached_strand', None)):
            return False
        return True

    def _draw_direct(self, painter):
        """Draw the masked strand directly to the painter without temporary image optimization.
        This method is used when zoomed to avoid clipping issues with bounds calculations."""

        # Check if component strands exist before proceeding
        if not self.first_selected_strand or not self.second_selected_strand:
            return

        painter.save()  # Balance top-level painter state for direct drawing
        try:

            # Ensure high-quality rendering for direct drawing
            RenderUtils.setup_painter(painter, enable_high_quality=True)

            # Check if hidden
            if self.is_hidden:
                return
        
            # Skip visual rendering in shadow-only mode but still draw shadows
            skip_visual = getattr(self, 'shadow_only', False)
            
            try:
                # Draw shadows directly if enabled
                try:
                    from shader_utils import draw_mask_lift_shadow
                except ImportError:
                    from src.shader_utils import draw_mask_lift_shadow
            
                # Check if shadowing is disabled in the canvas
                if hasattr(self.canvas, 'shadow_enabled') and not self.canvas.shadow_enabled:
                    pass
                elif self._casts_own_shadow():
                
                    # Resolve shadow colour: canvas setting → existing strand colour fallback
                    shadow_color = None
                    if hasattr(self, 'canvas') and self.canvas and hasattr(self.canvas, 'default_shadow_color'):
                        shadow_color = self.canvas.default_shadow_color
                        # Also mirror it locally so subsequent draws can fall back to it
                        self.shadow_color = QColor(shadow_color)

                    # Secondary fallback: use the first component strand's current shadow colour
                    if (
                        shadow_color is None
                        and hasattr(self, 'first_selected_strand')
                        and self.first_selected_strand
                        and hasattr(self.first_selected_strand, 'shadow_color')
                        and self.first_selected_strand.shadow_color
                    ):
                        shadow_color = QColor(self.first_selected_strand.shadow_color)

                    # Tertiary fallback: use our own stored colour
                    if shadow_color is None and hasattr(self, 'shadow_color') and self.shadow_color:
                        shadow_color = QColor(self.shadow_color)

                    # Same as draw(): the first strand's shadow on the second strand
                    # where the mask lifts it; a mask casts no other shadow.
                    if self._intersection_shadow_visible():
                        draw_mask_lift_shadow(
                            painter,
                            self,
                            shadow_color,
                            num_steps=self.canvas.num_steps if hasattr(self.canvas, 'num_steps') else 3,
                            max_blur_radius=self.canvas.max_blur_radius if hasattr(self.canvas, 'max_blur_radius') else 29.99,
                        )

            except Exception as e:
                # Attempt to refresh even if there was an error
                try:
                    self.force_shadow_refresh()
                except Exception as refresh_error:
                    pass

            # Return early if we're in shadow-only mode (after drawing shadows)
            if skip_visual:
                return

            # Draw the masked area directly using the same approach as the regular draw method
            try:
                # Use the same final rendering approach as the regular draw method
                painter.save()
                try:
                    painter.setRenderHint(QPainter.Antialiasing, True)
                    painter.setRenderHint(QPainter.HighQualityAntialiasing, True)
                    painter.setPen(Qt.NoPen)
                    self._clip_piece(painter)

                    # Draw stroke layer first
                    stroke_mask_path = None
                    try:
                        fresh_mask_path_stroke = self.get_mask_path_stroke()
                        if not fresh_mask_path_stroke.isEmpty():
                            painter.setBrush(self.first_selected_strand.stroke_color)
                            painter.drawPath(fresh_mask_path_stroke)
                            stroke_mask_path = fresh_mask_path_stroke
                    except Exception as _e:
                        pass
                
                    # Draw fill layer
                    try:
                        fresh_mask_path = self.get_mask_path()
                        if not fresh_mask_path.isEmpty():
                            painter.setBrush(self.first_selected_strand.color)
                            painter.drawPath(fresh_mask_path)
                            self._paint_style_bevel(painter, fresh_mask_path)
                            # Same as draw(): the piece has covered a stopper knot's crossings
                            self._paint_top_end_knots(painter, stroke_mask_path, fresh_mask_path)
                    except Exception as _e:
                        pass
                    self._restore_shadows_on_piece(painter)

                finally:
                    painter.restore()
            
            except Exception as e:
                pass

            # Handle selection highlights
            if self.is_selected and not self._suppress_highlight_in_view():
                try:
                    mask_path = self.get_mask_path()
                    if not mask_path.isEmpty():
                        hl_color = QColor(self.canvas.highlight_color) if hasattr(self, 'canvas') and hasattr(self.canvas, 'highlight_color') else QColor(255, 0, 0, 255)
                        hl_color.setAlpha(128)
                        highlight_pen = QPen(hl_color, 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                        painter.setPen(highlight_pen)
                        painter.setBrush(Qt.NoBrush)
                        painter.drawPath(self._closed_for_stroke(mask_path))
                except Exception as e:
                    pass

        finally:
            painter.restore()  # Restore top-level painter state for direct drawing


    def update(self, new_position):
        """Update deletion rectangles position while maintaining strand positions."""
        # Check if we're using absolute coordinates (from JSON)
        if hasattr(self, 'using_absolute_coords') and self.using_absolute_coords:
            return

        if not hasattr(self, 'base_center_point') or not self.base_center_point:
            # Try to calculate center points if they don't exist
            self.calculate_center_point()
            # If still no base_center_point, we can't proceed
            if not hasattr(self, 'base_center_point') or not self.base_center_point:
                return

        # No new position: nothing moved. (The edited centre is not a
        # position to move to: it is the centre with the boxes cut out, the
        # base centre the one without, so the two differ whenever a box
        # erases anything and the boxes would drift.)
        if new_position is None:
            return

        # Calculate the movement delta
        delta_x = new_position.x() - self.base_center_point.x()
        delta_y = new_position.y() - self.base_center_point.y()

        # Only proceed if there's actual movement
        if abs(delta_x) > 0.01 or abs(delta_y) > 0.01:

            # Shift each deletion rectangle's corners by (delta_x, delta_y)
            for rect in self.deletion_rectangles:
                corners = deletion_box_corners(rect) if isinstance(rect, dict) else None
                if corners is None:
                    continue
                top_left, top_right, bottom_right, bottom_left = corners
                if 'x' in rect and 'y' in rect:
                    rect['x'] = float(rect['x']) + delta_x
                    rect['y'] = float(rect['y']) + delta_y

                # Update corner positions
                rect['top_left'] = (top_left.x() + delta_x, top_left.y() + delta_y)
                rect['top_right'] = (top_right.x() + delta_x, top_right.y() + delta_y)
                rect['bottom_left'] = (bottom_left.x() + delta_x, bottom_left.y() + delta_y)
                rect['bottom_right'] = (bottom_right.x() + delta_x, bottom_right.y() + delta_y)

            # Update the base_center_point
            self.base_center_point = QPointF(new_position)
            
            # Also update edited_center_point to match
            if hasattr(self, 'edited_center_point'):
                self.edited_center_point = QPointF(new_position)

            # Force a complete shadow and mask update (this also updates shapes and side lines)
            self.force_shadow_update()

            # Update canvas if available
            if hasattr(self, 'canvas') and self.canvas:
                self.canvas.update()
    
    # Add this as a separate method
    def force_shadow_update(self):
        """Force recalculation of all shadow paths and cached data."""
        # Prevent infinite recursion/repeated calls
        if hasattr(self, '_in_force_shadow_update') and self._in_force_shadow_update:
            return

        self._in_force_shadow_update = True
        try:
            # Clear all cached paths and positions
            cached_attrs = [
                '_shadow_path', '_last_shadow_positions', '_cached_path', '_cached_mask',
                '_stroke_path', '_fill_path', '_mask_path', '_base_mask_path',
                'custom_mask_path', '_highlight_path', '_selection_path',
                '_shadow_blocker_cache'
            ]

            # Clear all possible caches
            for attr in cached_attrs:
                if hasattr(self, attr):
                    delattr(self, attr)

            # Update all related shapes and components
            if hasattr(self.first_selected_strand, 'update_shape'):
                self.first_selected_strand.update_shape()
                if hasattr(self.first_selected_strand, 'update_side_line'):
                    self.first_selected_strand.update_side_line()

            if hasattr(self.second_selected_strand, 'update_shape'):
                self.second_selected_strand.update_shape()
                if hasattr(self.second_selected_strand, 'update_side_line'):
                    self.second_selected_strand.update_side_line()

            # Update the mask path
            self.update_mask_path()

            # Force recalculation of center points
            self.calculate_center_point()
        finally:
            self._in_force_shadow_update = False
        

            
    
    # Add a more lightweight refresh method that doesn't recalculate everything
    def force_shadow_refresh(self):
        """Refresh the strand with minimal recalculation - for consistent UI updates."""
        # Update the shapes of component strands
        if hasattr(self.first_selected_strand, 'update_shape'):
            self.first_selected_strand.update_shape()
        
        if hasattr(self.second_selected_strand, 'update_shape'):
            self.second_selected_strand.update_shape()
        
        # Update canvas if available
        if hasattr(self, 'canvas') and self.canvas:
            self.canvas.update()
            

    def add_deletion_rectangle(self, rect):
        """Initialize or add a new deletion rectangle with proper offset tracking."""
        if not hasattr(self, 'deletion_rectangles'):
            self.deletion_rectangles = []
        
        # Ensure base center point exists
        if not hasattr(self, 'base_center_point') or self.base_center_point is None:
            self.calculate_center_point()
            if self.base_center_point:
                pass
            else:
                return
        
        # Deep copy the rectangle to avoid reference issues
        new_rect = rect.copy()
        
        # Calculate and store offsets from base center
        new_rect['offset_x'] = rect['x'] - self.base_center_point.x()
        new_rect['offset_y'] = rect['y'] - self.base_center_point.y()
        
        # Store original position
        new_rect['x'] = rect['x']
        new_rect['y'] = rect['y']
        new_rect['width'] = rect['width']
        new_rect['height'] = rect['height']
        
        
        self.deletion_rectangles.append(new_rect)
        
        # Update the mask path with the new rectangle
        self.update_mask_path()
        

    def update_mask_path(self, recalculate_center=True):
        """Update the custom mask path based on current strand and rectangle positions.

        recalculate_center=False leaves the stored centre points alone, for
        callers that update them once when they are done."""
        # Check if we should skip center recalculation (used during loading)
        skip_recalculation = hasattr(self, 'skip_center_recalculation') and self.skip_center_recalculation
        
        # Check if this strand uses absolute coordinates for deletion rectangles
        using_absolute_coords = hasattr(self, 'using_absolute_coords') and self.using_absolute_coords
        
        if using_absolute_coords:
            pass
        elif skip_recalculation:
            pass
        
        # Get fresh paths from both strands
        path1 = self.get_stroked_path_for_strand(self.first_selected_strand)
        path2 = self.get_stroked_path_for_strand(self.second_selected_strand)
        
        # Create the final mask by directly intersecting path1 with path2
        # without applying any shadow stroker to path1
        self.custom_mask_path = path1.intersected(path2)
        
        # Check if the resulting path is empty (strands don't intersect)
        if self.custom_mask_path.isEmpty():
            pass
            # Even if there's no intersection, we still keep the custom_mask_path
            # (empty) and preserve any deletion rectangles for when they intersect again
        else:
            # Apply deletion rectangles if they exist
            if hasattr(self, 'deletion_rectangles'):
                for rect in self.deletion_rectangles:
                    # The box's bounding rectangle (any of its forms; an
                    # unreadable box erases nothing)
                    box = deletion_box_path(rect) if isinstance(rect, dict) else QPainterPath()
                    if box.isEmpty():
                        continue
                    deletion_path = QPainterPath()
                    deletion_path.addRect(box.boundingRect())
                    self.custom_mask_path = self.custom_mask_path.subtracted(deletion_path)
            
        
        # Clear any cached paths that depend on the mask
        cached_attrs = ['_shadow_path', '_cached_path', '_cached_mask', '_base_mask_path', '_shadow_blocker_cache']
        for attr in cached_attrs:
            if hasattr(self, attr):
                delattr(self, attr)

        # Skip center point recalculation for absolute coordinates
        if not recalculate_center:
            pass
        elif using_absolute_coords:
            # Do nothing with center point, keep deletion rectangles exactly as loaded
            pass
        # Skip center point recalculation if requested (during loading)
        elif not skip_recalculation:
            # Always update center points after mask path changes
            old_base_center = self.base_center_point if hasattr(self, 'base_center_point') else None
            old_edited_center = self.edited_center_point if hasattr(self, 'edited_center_point') else None
            
            # Calculate new center points
            self.calculate_center_point()
            
            # Log center point changes for debugging
            if hasattr(self, 'base_center_point') and old_base_center:
                dx = self.base_center_point.x() - old_base_center.x() if self.base_center_point else 0
                dy = self.base_center_point.y() - old_base_center.y() if self.base_center_point else 0
                if abs(dx) > 0.01 or abs(dy) > 0.01:
                    pass
                    
            if hasattr(self, 'edited_center_point') and old_edited_center:
                dx = self.edited_center_point.x() - old_edited_center.x() if self.edited_center_point else 0
                dy = self.edited_center_point.y() - old_edited_center.y() if self.edited_center_point else 0
                if abs(dx) > 0.01 or abs(dy) > 0.01:
                    pass
        else:
            # Keep the centre the loader restored (from the file's
            # control_point_center). The mask's own control_point_center is
            # its top strand's start, not a centre of the mask.
            if getattr(self, 'base_center_point', None) is None or getattr(self, 'edited_center_point', None) is None:
                self.calculate_center_point()


    # --- Erased boxes follow their own crossing ---------------------------
    # A mask covers every overlap of its two strands, so it can span several
    # crossings, and each deletion box erases one of them. When a strand
    # moves, each box rides on the overlap piece it sits on: every corner
    # keeps its signed distance from both strands' centre lines there. The
    # pieces are measured without the boxes cut out: measured with them, a
    # box that uncovers part of its crossing would shift the measurement
    # towards itself and so drag itself further along.
    #
    # Take the anchors once, before a drag changes anything, and hand the
    # same anchors to every carry_boxes() call of that drag. Each call
    # rebuilds the boxes from where they sat at the start, so nothing adds
    # up over the steps and dragging back puts them exactly where they were.

    BOX_CORNERS = ('top_left', 'top_right', 'bottom_left', 'bottom_right')
    # Nearly parallel strands stretch a box at most 1 / MIN_CROSSING_SIN times
    MIN_CROSSING_SIN = 0.05

    @staticmethod
    def _centre_line_points(strand):
        points = []
        for polygon in strand.get_path().toSubpathPolygons():
            points.extend(polygon.at(i) for i in range(polygon.count()))
        return points

    @staticmethod
    def _direction_near(points, point):
        """Unit direction of the centre-line segment closest to point."""
        best, best_distance = None, float('inf')
        for a, b in zip(points, points[1:]):
            dx, dy = b.x() - a.x(), b.y() - a.y()
            length_sq = dx * dx + dy * dy
            if length_sq < 1e-12:
                continue
            t = ((point.x() - a.x()) * dx + (point.y() - a.y()) * dy) / length_sq
            t = max(0.0, min(1.0, t))
            distance = (point.x() - a.x() - t * dx) ** 2 + (point.y() - a.y() - t * dy) ** 2
            if distance < best_distance:
                best, best_distance = (dx, dy), distance
        if best is None:
            return None
        length = math.hypot(best[0], best[1])
        return (best[0] / length, best[1] / length)

    def _overlap_pieces(self):
        """Each separate overlap of the two strands: its centre, outline and
        both strands' directions there."""
        if not self.first_selected_strand or not self.second_selected_strand:
            return []
        outlines = []
        for polygon in self.get_base_mask_path().toSubpathPolygons():
            count = polygon.count()
            area = sum_x = sum_y = 0.0
            for i in range(count):
                p, q = polygon.at(i), polygon.at((i + 1) % count)
                cross = p.x() * q.y() - q.x() * p.y()
                area += cross
                sum_x += (p.x() + q.x()) * cross
                sum_y += (p.y() + q.y()) * cross
            area /= 2.0
            if abs(area) >= 1.0:
                outlines.append((area, QPointF(sum_x / (6.0 * area), sum_y / (6.0 * area)), polygon))
        if not outlines:
            return []
        # Holes wind the other way round from the pieces themselves
        outer_sign = math.copysign(1.0, max(outlines, key=lambda o: abs(o[0]))[0])
        line1 = self._centre_line_points(self.first_selected_strand)
        line2 = self._centre_line_points(self.second_selected_strand)
        pieces = []
        for area, centre, polygon in outlines:
            if math.copysign(1.0, area) != outer_sign:
                continue
            direction1 = self._direction_near(line1, centre)
            direction2 = self._direction_near(line2, centre)
            if direction1 and direction2:
                pieces.append({'centre': centre, 'outline': polygon, 'size': math.sqrt(abs(area)),
                               'direction1': direction1, 'direction2': direction2})
        return pieces

    def _box_piece(self, rect, pieces):
        """The overlap piece a box erases: the one it covers most, else the nearest."""
        xs = [rect[key][0] for key in self.BOX_CORNERS]
        ys = [rect[key][1] for key in self.BOX_CORNERS]
        left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
        samples = [QPointF(left + (right - left) * (i + 0.5) / 5, top + (bottom - top) * (j + 0.5) / 5)
                   for i in range(5) for j in range(5)]
        best, best_count = None, 0
        for piece in pieces:
            count = sum(1 for sample in samples if piece['outline'].containsPoint(sample, Qt.OddEvenFill))
            if count > best_count:
                best, best_count = piece, count
        if best is None:
            cx, cy = (left + right) / 2, (top + bottom) / 2
            best = min(pieces, key=lambda p: (p['centre'].x() - cx) ** 2 + (p['centre'].y() - cy) ** 2)
        return best

    def capture_box_anchors(self):
        """Where each deletion box sits on the crossing it erases. Take this
        before a component strand changes shape; pass it to carry_boxes()."""
        pieces = self._overlap_pieces() if self.deletion_rectangles else []
        # Every piece is followed from step to step, so a box whose crossing
        # disappears is never handed to a neighbouring crossing
        track = [{'centre': piece['centre'], 'size': piece['size']} for piece in pieces]
        anchors = []
        for rect in self.deletion_rectangles:
            if not pieces or not all(key in rect for key in self.BOX_CORNERS):
                anchors.append(None)
                continue
            piece = self._box_piece(rect, pieces)
            index = next(i for i, candidate in enumerate(pieces) if candidate is piece)
            (ax, ay), (bx, by) = piece['direction1'], piece['direction2']
            distances = {}
            for key in self.BOX_CORNERS:
                vx = rect[key][0] - piece['centre'].x()
                vy = rect[key][1] - piece['centre'].y()
                # Signed distances from the first and the second centre line
                distances[key] = (ax * vy - ay * vx, bx * vy - by * vx)
            anchors.append({'track': track, 'piece': index, 'distances': distances})
        return anchors

    @staticmethod
    def _follow_pieces(track, pieces):
        """Pair each followed piece with its continuation among pieces,
        nearest pairs first, and update the track. Returns {track index: piece};
        a followed piece left without a partner has gone, and a new piece
        nothing continues is followed from now on."""
        pairs = []
        for i, entry in enumerate(track):
            for j, piece in enumerate(pieces):
                distance = math.hypot(piece['centre'].x() - entry['centre'].x(),
                                      piece['centre'].y() - entry['centre'].y())
                if distance <= max(80.0, 2.0 * entry['size']):
                    pairs.append((distance, i, j))
        matched, used = {}, set()
        for distance, i, j in sorted(pairs):
            if i not in matched and j not in used:
                matched[i] = pieces[j]
                used.add(j)
        for i, piece in matched.items():
            track[i]['centre'], track[i]['size'] = piece['centre'], piece['size']
        track.extend({'centre': piece['centre'], 'size': piece['size']}
                     for j, piece in enumerate(pieces) if j not in used)
        return matched

    def carry_boxes(self, anchors, refresh_center=True):
        """Rebuild each deletion box on its crossing, then refresh the mask.

        The stored centre points are only read when saving; a drag passes
        refresh_center=False and calls calculate_center_point() once at the end."""
        live = [anchor for anchor in anchors if anchor]
        if live and len(anchors) == len(self.deletion_rectangles):
            matched = self._follow_pieces(live[0]['track'], self._overlap_pieces())
            for rect, anchor in zip(self.deletion_rectangles, anchors):
                piece = matched.get(anchor['piece']) if anchor else None
                if piece is None:
                    continue  # Its crossing is gone for now: leave the box where it is
                (ax, ay), (bx, by) = piece['direction1'], piece['direction2']
                det = ax * by - ay * bx
                if abs(det) < self.MIN_CROSSING_SIN:
                    det = math.copysign(self.MIN_CROSSING_SIN, det if det else 1.0)
                for key, (d1, d2) in anchor['distances'].items():
                    rect[key] = (piece['centre'].x() + (bx * d1 - ax * d2) / det,
                                 piece['centre'].y() + (by * d1 - ay * d2) / det)
        self.update_mask_path(recalculate_center=refresh_center)
        if refresh_center and (getattr(self, 'skip_center_recalculation', False) or
                               getattr(self, 'using_absolute_coords', False)):
            # update_mask_path kept the centre stored in the file; work out the real one
            self.calculate_center_point()

    def box_anchor_key(self):
        """What anchors depend on besides the curve settings: both strands'
        points and the number of boxes. Take anchors again once it changes."""
        key = [len(self.deletion_rectangles)]
        for strand in (self.first_selected_strand, self.second_selected_strand):
            for name in ('start', 'end', 'control_point1', 'control_point2', 'control_point_center'):
                point = getattr(strand, name, None)
                key.append((point.x(), point.y()) if point is not None else None)
            key.append(getattr(strand, 'control_point_center_locked', False))
        return tuple(key)

    def set_color(self, color):
        """Set the color of the masked strand while preserving second strand's color."""
        self.color = color
        # Don't propagate the color change to the second selected strand
        # The second strand should keep its own set's color

    def remove_attached_strands(self):
        """Recursively remove all attached strands from both selected strands."""
        self._attached_strands.clear()
        if self.first_selected_strand:
            self.first_selected_strand.remove_attached_strands()
        if self.second_selected_strand:
            self.second_selected_strand.remove_attached_strands()

    def __getattr__(self, name):
        """
        Custom attribute getter to handle certain attributes.
        This is called when an attribute is not found in the normal places.
        """
        if name in ['attached_strands', 'has_circles', 'set_number', 'layer_name']:
            return getattr(self, name)
        if self.first_selected_strand and hasattr(self.first_selected_strand, name):
            return getattr(self.first_selected_strand, name)
        elif self.second_selected_strand and hasattr(self.second_selected_strand, name):
            return getattr(self.second_selected_strand, name)
        else:
            raise AttributeError(f"'MaskedStrand' object has no attribute '{name}'")

    def __setattr__(self, name, value):
        """
        Custom attribute setter to handle specific attributes.
        """
        if name in ['attached_strands', 'has_circles', 'set_number', 'layer_name', '_attached_strands']:
            object.__setattr__(self, name, value)
        else:
            super().__setattr__(name, value)

    def update_control_points_from_geometry(self):
        """Override to do nothing since masked strands don't have control points."""
        pass

    def get_end_selection_path(self):
        """Override to create a simpler selection path for masked strands."""
        end_path = QPainterPath()

        # Base radius using strand width - no zoom adjustment needed since we test in canvas coordinates
        base_radius = max(self.width / 2, 15)  # Minimum radius for clickability
        radius = base_radius

        end_path.addEllipse(self.end, radius, radius)
        return end_path

    def point_at(self, t):
        """Override to return point along straight line instead of bezier curve."""
        return QPointF(
            self.start.x() + t * (self.end.x() - self.start.x()),
            self.start.y() + t * (self.end.y() - self.start.y())
        )


    def update_masked_color(self, set_number, color):
        """Update the color of the masked strand if it involves the given set."""
        # Only update colors for the parts of the mask that match the set number
        if self.first_selected_strand and self.first_selected_strand.set_number == set_number:
            self.first_selected_strand.color = color
        
        if self.second_selected_strand and self.second_selected_strand.set_number == set_number:
            self.second_selected_strand.color = color
            
        # Update the mask's display color only if the first strand is from this set
        # (since the mask inherits its primary color from the first strand)
        if self.first_selected_strand and self.first_selected_strand.set_number == set_number:
            self.color = color

    def calculate_center_point(self):
        """Calculate both base and edited center points."""
        # Calculate base center point from unedited mask
        base_path = self.get_base_mask_path()
        self.base_center_point = self._calculate_center_from_path(base_path)
        
        # Calculate edited center point including deletion rectangles
        edited_path = self.get_mask_path()  # This includes deletion rectangles
        self.edited_center_point = self._calculate_center_from_path(edited_path)
        
        # If edited_center_point is None, try to fall back to base_center_point
        if self.edited_center_point is None and self.base_center_point is not None:
            self.edited_center_point = QPointF(self.base_center_point)
        
        # If still None, use the midpoint between the strands as fallback
        if self.edited_center_point is None:
            # Try to use the midpoint of the strands' endpoints
            if hasattr(self, 'first_selected_strand') and hasattr(self, 'second_selected_strand'):
                if self.first_selected_strand and self.second_selected_strand:
                    # Calculate midpoint of all four endpoints for better stability
                    points = [
                        self.first_selected_strand.start,
                        self.first_selected_strand.end,
                        self.second_selected_strand.start,
                        self.second_selected_strand.end
                    ]
                    
                    # Filter out None values
                    valid_points = [p for p in points if p is not None]
                    
                    if valid_points:
                        # Calculate average position
                        sum_x = sum(p.x() for p in valid_points)
                        sum_y = sum(p.y() for p in valid_points)
                        mid_x = sum_x / len(valid_points)
                        mid_y = sum_y / len(valid_points)
                        
                        self.edited_center_point = QPointF(mid_x, mid_y)
            
            # If still None, use our own endpoints as last resort
            if self.edited_center_point is None and hasattr(self, 'start') and hasattr(self, 'end'):
                if self.start and self.end:
                    mid_x = (self.start.x() + self.end.x()) / 2
                    mid_y = (self.start.y() + self.end.y()) / 2
                    self.edited_center_point = QPointF(mid_x, mid_y)
        
        # Last resort - create a default point if everything else failed
        if self.edited_center_point is None:
            self.edited_center_point = QPointF(0, 0)
            self.base_center_point = QPointF(0, 0)
            
        return self.edited_center_point  # Return edited center point for display
        
    def _calculate_center_from_path(self, path):
        """Helper method to calculate center point from a given path."""
        if path.isEmpty():
            return None
            
        bounds = path.boundingRect()
        samples_x = 50
        samples_y = 50
        
        total_points = 0
        sum_x = 0
        sum_y = 0
        
        for i in range(samples_x):
            for j in range(samples_y):
                x = bounds.x() + (i + 0.5) * bounds.width() / samples_x
                y = bounds.y() + (j + 0.5) * bounds.height() / samples_y
                point = QPointF(x, y)
                
                if path.contains(point):
                    sum_x += x
                    sum_y += y
                    total_points += 1
        
        if total_points > 0:
            center = QPointF(sum_x / total_points, sum_y / total_points)
            return center
        return None

    def get_base_mask_path(self):
        """Get the mask path without any deletion rectangles."""
        if not self.first_selected_strand or not self.second_selected_strand:
            return QPainterPath()
            
        path1 = self.get_stroked_path_for_strand(self.first_selected_strand)
        path2 = self.get_stroked_path_for_strand(self.second_selected_strand)
        return path1.intersected(path2)

    def get_center_point(self):
        """Return the cached center point or recalculate if needed."""
        if self.edited_center_point is None:
            self.calculate_center_point()
        return self.edited_center_point
        
    def draw_highlight(self, painter):
        """
        Draw a thicker and red stroke around this masked strand's mask path
        to highlight it similarly to other strands.
        """
        painter.save()
        try:
            RenderUtils.setup_painter(painter, enable_high_quality=True)

            # Use a semi-transparent highlight color
            if hasattr(self, 'canvas') and hasattr(self.canvas, 'highlight_color'):
                highlight_color = QColor(self.canvas.highlight_color)
                highlight_color.setAlpha(128)  # Set 50% transparency
                highlight_pen = QPen(highlight_color, 6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            else:
                fallback_hl = QColor(255, 0, 0, 128)
                highlight_pen = QPen(fallback_hl, 6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            
            painter.setPen(highlight_pen)
            painter.setBrush(Qt.NoBrush)

            # Draw the mask path with our highlight pen, but only if it's not empty
            if hasattr(self, 'get_mask_path'):
                mask_path = self.get_mask_path()
                # Only draw if the path is not empty (strands actually intersect)
                if not mask_path.isEmpty():
                
                    painter.drawPath(self._closed_for_stroke(mask_path))

        finally:
            painter.restore()

    def force_complete_update(self):
        """Force a complete update of the MaskedStrand and all its components."""
        # Check if component strands exist before proceeding
        if not self.first_selected_strand or not self.second_selected_strand:
            return

        # Check if we should skip repositioning of deletion rectangles (during loading)
        skip_recalculation = hasattr(self, 'skip_center_recalculation') and self.skip_center_recalculation

        # Check if this strand uses absolute coordinates for deletion rectangles
        using_absolute_coords = hasattr(self, 'using_absolute_coords') and self.using_absolute_coords

        if using_absolute_coords:
            
            # Just update the mask path without moving deletion rectangles
            path1 = self.get_stroked_path_for_strand(self.first_selected_strand)
            path2 = self.get_stroked_path_for_strand(self.second_selected_strand)
            self.custom_mask_path = path1.intersected(path2)
            
            # Update the component strands but not the deletion rectangles
            if hasattr(self, 'first_selected_strand') and self.first_selected_strand:
                self.first_selected_strand.update_shape()
                if hasattr(self.first_selected_strand, 'update_side_line'):
                    self.first_selected_strand.update_side_line()
            
            if hasattr(self, 'second_selected_strand') and self.second_selected_strand:
                self.second_selected_strand.update_shape()
                if hasattr(self.second_selected_strand, 'update_side_line'):
                    self.second_selected_strand.update_side_line()
                
            # Update canvas if available
            if hasattr(self, 'canvas') and self.canvas:
                if hasattr(self.canvas, 'background_cache_valid'):
                    self.canvas.background_cache_valid = False
                self.canvas.update()
                
            # Don't clear the flag for absolute coordinate strands
            return
        elif skip_recalculation:
            
            # Only update the mask path without recalculating center points
            path1 = self.get_stroked_path_for_strand(self.first_selected_strand)
            path2 = self.get_stroked_path_for_strand(self.second_selected_strand)
            self.custom_mask_path = path1.intersected(path2)

            # Keep the centre the loader restored (see update_mask_path): the
            # mask's own control_point_center is its top strand's start.
            if getattr(self, 'base_center_point', None) is None or getattr(self, 'edited_center_point', None) is None:
                self.calculate_center_point()
            
            # Clear the flag after loading is complete
            self.skip_center_recalculation = False
            return
        
        # Normal update path for non-loading scenarios
        # Force shadow update handles: clearing caches, updating strands, mask path, and center points
        self.force_shadow_update()

        # Update canvas if available
        if hasattr(self, 'canvas') and self.canvas:
            if hasattr(self.canvas, 'background_cache_valid'):
                self.canvas.background_cache_valid = False
            self.canvas.update()
            
