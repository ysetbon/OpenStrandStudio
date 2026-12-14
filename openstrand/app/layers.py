"""What the layer panel's right-click menu does, on layers of the person's tab:
done in the app with the menu's own code (src/agent_bridge/layers.py), then
the tab is read back so the agent's copy is the tab again."""
import re

from .. import colors, identify
from ..errors import ToolError
from .strands import require_read
from .tabs import read_into_workspace

OPS = ('visible', 'shadow_only', 'hide_shadow', 'shadow', 'color', 'stroke_color', 'width', 'line', 'arrow',
       'dash', 'circle', 'full_arrow', 'arrow_style', 'arrow_sizes', 'start_edge', 'closing_side', 'end_style',
       'strand_style', 'close_knot', 'paste_from')

TOOLS = [
    {
        'name': 'edit_layers_in_tab',
        'description': (
            "Do what the layer panel's right-click menu does, on layers of the person's tab, with the app's own "
            'code (each change one undo step, as the menu makes it; in ask mode the person allows it first). The '
            'tab must be the one showing and read with read_tab since its last change. read_tab lists each '
            "strand's looks (color, stroke, circles, arrows, dashes, lines, end styles with their values, start "
            "edge, shadows, strand style) and, last, the project's strand style. "
            'ops, with what each takes:\n'
            '- visible / shadow_only / hide_shadow: value true/false (also masks). hide_shadow true: the layer '
            'casts no shadow.\n'
            '- shadow (Edit Shadows): value {"receiver": a layer below, "visible": bool, "full_shadow": bool '
            '(layers between do not block it), "subtract": [layer names cut out of the shadow]}.\n'
            '- color / stroke_color: value a color name or "#rrggbb" ("#rrggbbaa" with alpha); scope "set" (every '
            'layer of the set, default) or "layer" (this layer only).\n'
            '- width: value {"width": px of the color, "stroke_width": px of the stroke each side, '
            '"elliptical_ends": bool (scope "layer")}; scope "set" or "layer".\n'
            '- line / arrow / dash / circle: side "start" or "end", value true/false (a circle only where a strand '
            'is attached at that end; an attached strand has no start line).\n'
            '- full_arrow: value true/false; arrow_style (full arrow on): value {"color": color or null (the '
            'stroke\'s), "transparency": 0-100, "texture": none/stripes/dots/crosshatch, "shaft": '
            'solid/tiles/stripes/dots, "head": bool, "casts_shadow": bool}.\n'
            '- arrow_sizes (every arrow in the app): value any of head_length, head_width, head_stroke_width, '
            'gap_length, line_length, line_width.\n'
            '- start_edge: value "fold" (Fold Over Start Edge: the start circle drawn over the edge) or "unfold".\n'
            '- closing_side (a strand that closes the knot): value "transparent" or "default".\n'
            '- end_style (Stylize End Side, a free end only): side, value {"shape": straight/angled/rounded/'
            'pointed/notched/concave, "tilt": -60..60 degrees (not on a straight end: "angled" is the slanted '
            'cut), "depth": 0..1, "offset": px (+ extends, - trims, never the whole strand), '
            '"line_width": px or null, "line_color": color or null, "finish": none/knot, "show_line": bool, '
            '"both_ends": bool}. "finish": "knot" ties a stopper knot (an overhand knot of the strand\'s own cord, '
            'about three strand widths across) in the end, past the endpoint; the shape, tilt and side line go to '
            'the tip of its short tail and offset makes the tail longer or shorter. Values not given go back to '
            'the plain end\'s (straight, tilt 0, depth 0.5, offset 0, the stroke\'s line, no finish), so give '
            'every value you want kept; {"shape": "straight"} takes the style off. Not on an end with a circle '
            '(a joint) or the start of an attached strand.\n'
            '- strand_style (Strand Style…, bevel shading of the fill: a lit band and a shaded band along the '
            'inside of the strand, from a light direction, and for a material a texture drawn along the strand; '
            'strokes, shadows and end shapes keep their own settings; see-through colors stay plain): value a '
            'preset "classic" (plain, as without it), "bevel", "tube" or "soft" (shading only), or a material '
            '"rope" (twisted rope: macramé cotton, hemp), "braid" (braided cord: paracord), "leather" (a lace '
            'with stitched edges), "gloss" (satin cord, plastic lace: a bright streak), "wood" (grain: a bar, '
            'a ring), "stripes" (two-colour cord: striped paracord, baker\'s twine), "yarn" (soft plied yarn, '
            'twine, embroidery floss) or "strap" (flat woven webbing, a ribbon), or {"preset", "edge": 0..45 % of the width, "highlight": 0..100, "shade": 0..100, '
            '"light": 0..359 degrees the light comes from, 135 = top left, "texture": none/rope/braid/leather/'
            'gloss/wood/stripes/yarn/strap, "pattern": 0..100 how strongly the texture is drawn, "scale": 25..300 % its size} '
            '(values not given come from the preset, else from what the layer paints with now; a texture only '
            'draws its pattern, the strand keeps its own color), or null: the layer follows again (a strand the project '
            'default, a mask its top strand). scope "layer" (default, Strand Style (This Layer Only)…): this '
            'layer\'s own style; when the project has the look off, it is turned on with the other strands kept '
            'plain. scope "set" (Strand Style…, strands only): every strand of the layer\'s set and their masks '
            '(X_…) get it as their own, the other sets stay as they are. scope "all": the value becomes '
            'the project default (look on), the layers given follow it; layers with a style of their own keep it '
            '(null on them to make them follow). Also on masks. One undo step for all the layers given.\n'
            '- close_knot: the strand\'s one free end joins the nearest free end of its set.\n'
            '- paste_from (Copy/Paste Strand Data): value {"source": a strand, "properties": any of start_point, '
            'end_point, control_points, width, strand_color, stroke_color, "anchor": "start" or "end"}.'),
        'input_schema': {'type': 'object', 'properties': {
            'tab_id': {'type': 'string', 'description': 'from list_tabs'},
            'layers': {'type': 'array', 'items': {'type': 'string'},
                       'description': 'layer names, e.g. ["1_1"]; for scope "set", one layer of each set is enough'},
            'op': {'type': 'string', 'enum': list(OPS)},
            'value': {'description': 'what the op takes (see above)'},
            'side': {'type': 'string', 'enum': ['start', 'end']},
            'scope': {'type': 'string', 'enum': ['set', 'layer', 'all'],
                      'description': '"set"/"layer" for color, stroke_color, width; "layer"/"set"/"all" for '
                                     'strand_style'},
        }, 'required': ['tab_id', 'layers', 'op']},
    },
]
LOOK_ONLY = set()

INSTRUCTIONS = """- To change how layers of the person's tab look (colors, widths, circles, arrows,
  dashes, side lines, end styles, strand style, folding the start edge, shadows,
  hiding), use edit_layers_in_tab on the tab itself: it is what the layer panel's
  right-click menu does. Do not recolor a copy and open a new tab when they asked
  about their tab.
- Two different "styles": an end style (Stylize End Side) shapes one free end of a
  strand (angled, rounded, pointed, notched, concave cut, its side line, a stopper
  knot tied in it); the strand
  style (Strand Style…) shades the whole fill like a bevel or a tube. "Make it look
  3D / shiny / rounded / like a cord" means the strand style; "cut / point / round
  the end" means the end style. read_tab shows both, and the project's strand style
  on its last line.
- The strand style of one set (one cord and its masks): edit_layers_in_tab
  strand_style with scope "set" on one of its strands. Of the whole design: scope
  "all" (or app_settings strand_style / strand_style_default, which also sets what
  new projects start with). Turning it off for the project: app_settings
  {"strand_style": false}.
"""


def color_value(value):
    """A color name or hex for the app: '#rrggbb', or '#rrggbbaa' with alpha."""
    if value is None:
        return None
    text = str(value).strip().lower()
    if re.fullmatch(r'#?[0-9a-f]{8}', text):
        return '#' + text.lstrip('#')
    try:
        return colors.parse(text)
    except ValueError as e:
        raise ToolError(str(e)) from None


def app_value(op, value):
    """The agent's value with its colors made exact for the app."""
    if op in ('color', 'stroke_color'):
        return color_value(value)
    if op == 'arrow_style' and isinstance(value, dict) and value.get('color') is not None:
        return dict(value, color=color_value(value['color']))
    if op == 'end_style' and isinstance(value, dict) and value.get('line_color') is not None:
        return dict(value, line_color=color_value(value['line_color']))
    if op == 'strand_style':
        return style_value(value)
    return value


def style_value(value):
    """A Strand Style value as the app takes it: a preset name in lower case (also "Tube",
    "tube preset"), values as given, null as null."""
    if isinstance(value, str):
        text = value.strip().lower().replace(' preset', '')
        if text in ('none', 'null', 'follow', 'default'):
            return None
        if text in ('off', 'plain', 'flat'):
            return 'classic'
        return text
    if isinstance(value, dict) and isinstance(value.get('preset'), str):
        return dict(value, preset=value['preset'].strip().lower())
    return value


def edit_layers_in_tab(agent, args):
    tab, op = str(args.get('tab_id', '')), str(args.get('op', ''))
    require_read(agent, tab)
    if op not in OPS:
        raise ToolError(f'op is one of {", ".join(OPS)}')
    call = {'tab_id': tab, 'layers': [str(n) for n in args.get('layers') or []], 'op': op,
            'version': agent.workspace.tab_version}
    for key in ('side', 'scope'):
        if args.get(key) is not None:
            call[key] = args[key]
    if 'value' in args:
        call['value'] = app_value(op, args['value'])
    result = agent.app.call('edit_layers', call)
    if 'version' not in result:  # ask mode: the person decides; nothing changed yet
        return f'{op} · waiting for the person', result.get('note') or 'shown to the person'
    fresh, data = read_into_workspace(agent, tab)
    lines = [f"{result.get('note', 'done')} in the tab."]
    if result.get('undo'):
        lines.append(f"Note: {result['undo']}.")
    if op == 'close_knot':
        lines.append(f'Knot: {identify.summary(data)}')
    lines.append(f"The tab is the current design again (version {fresh.get('version')}).")
    return f"Layers · {result.get('note', op)[:70]}", '\n'.join(lines)


HANDLERS = {'edit_layers_in_tab': edit_layers_in_tab}
