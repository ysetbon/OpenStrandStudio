"""Generate OpenStrand Studio UI sound effects with the ElevenLabs Sound Effects API.

Three steps:

    python scripts/generate_sounds.py generate --raw sounds_raw --takes 4
    python scripts/generate_sounds.py process  --raw sounds_raw --out sounds_takes
    python scripts/generate_sounds.py pick     --takes-dir sounds_takes ui_click=2 drag_drop=1 ...
    python scripts/generate_sounds.py variants
    python scripts/generate_sounds.py levels

`generate` calls the API (skips takes that already exist), `process` trims each take
to its target length and writes 44.1 kHz 16-bit mono WAVs, and `pick` copies the chosen
take of each cue into src/sounds/<cue>.wav. `variants` derives the blue and green toggle
sounds from the approved ui_toggle sounds, and the mode off sounds by reversing the on sounds.
`levels` sets the final peak of each tuned sound (run it last, after `pick` and `variants`).
`soften` takes the edge off one take without changing its pitch.

The API key is read from ELEVENLABS_API_KEY. When that variable is unset no key header is
sent, which is what you want behind a proxy that injects the key itself.

Requires ffmpeg on PATH and numpy.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import wave

import numpy as np

API_URL = "https://api.elevenlabs.io/v1/sound-generation"
SAMPLE_RATE = 44100
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOUNDS_DIR = os.path.join(REPO_ROOT, "src", "sounds")

# Every prompt shares one sound world so the cues feel like a family: the app is a dark
# graphite grid with flat candy-coloured pill buttons and strands drawn like plastic lacing
# cord (box stitch, braids). So: soft rounded plastic, cord and small craft parts, friendly
# and toy-like, close and dry. No metal, no electronic beeps, nothing harsh or sci-fi.
STYLE = "soft rounded plastic, playful and friendly, close-up, dry, no reverb, no music, no voice"

# Every button hover, in each area of the app, is a take of this one prompt, so they all sound
# almost the same; each area has its own take.
HOVER_PROMPT = "An extremely faint tiny tick, a fingernail lightly brushing a plastic button, airy, almost silent, very short"

# id, target length (ms), target peak (dBFS), prompt (STYLE is appended)
CUES = [
    # Buttons: the flat coloured pill buttons
    ("ui_click", 50, -14, "One tiny click of a fingertip pressing a small smooth plastic toy button, short crisp tap with no tail"),
    # Right-click on a top button: a softer, lower sibling of ui_click that opens its explanation
    # softened after picking: soften --lowpass 3000 --treble -8 --attack-ms 6 --peak -18
    ("right_click", 55, -18, "One tiny soft click of a fingertip pressing a small smooth plastic toy button from underneath, a little lower and rounder than a normal click, short gentle tap with no tail"),
    ("ui_toggle_on", 80, -15, "A small plastic toggle switch flicked on, two quick light clicks going up in pitch, bright and tidy"),
    ("ui_toggle_off", 80, -15, "A small plastic toggle switch flicked off, two quick light clicks going down in pitch, a little softer and duller"),
    ("layer_select", 45, -16, "One tiny tick of a plastic bead tapped on a plastic tray, high and light, very short"),
    # Hover: barely there
    ("hover_toolbar", 30, -26, HOVER_PROMPT),
    ("hover_panel_top", 30, -26, HOVER_PROMPT),
    ("hover_layer", 30, -26, HOVER_PROMPT),
    # The layer panel's bottom buttons have their own hover (take C2)
    ("hover_panel_bottom", 30, -19, "An extremely faint tiny touch of a fingertip on a soft sponge, almost silent, very short"),
    ("hover_group", 30, -26, HOVER_PROMPT),
    ("hover_dialog", 30, -26, HOVER_PROMPT),
    ("hover_menu", 30, -26, HOVER_PROMPT),
    ("hover_menu_group", 30, -26, HOVER_PROMPT),
    ("hover_settings", 30, -26, HOVER_PROMPT),
    # Canvas points: a whisper of what the mode's click is made of
    ("hover_attach_point", 40, -24, "A fingertip lightly touching a strip of sticky tape, one tiny faint soft sticky touch, very short"),
    ("hover_move_point", 40, -24, "A fingertip lightly brushing a sheet of paper, one tiny faint papery touch, very short"),
    # Rotate mode's end: take B4 of the dial prompt (final level: see FINAL_PEAKS)
    ("hover_rotate_point", 40, -21, "A fingertip lightly brushing the ridged edge of a small round plastic dial knob, one tiny faint ridged touch, very short"),
    # Mode buttons on the toolbar. View opens like a window, Select is a finger on the table
    # and Attach sticks like tape. View and Select turn off with their on sounds reversed (see
    # REVERSED); Attach turns off with the tape peeled away.
    # Move slides like paper and Rotate rolls like a ball. Angle Adjust is an earlier ratchet knob
    # prompt, pitched up (see PITCH).
    ("mode_view", 150, -16, "A small wooden window shutter swung open, one quick soft swing ending in a light tap"),
    ("mode_select", 90, -15, "A fingertip tapping once gently on a wooden table, one soft muted tap, short"),
    # softened after picking: soften --lowpass 2500 --treble -8 --attack-ms 8 --peak -18
    ("mode_attach", 140, -18, "A short strip of sticky tape pressed down onto paper and smoothed with a fingertip, a short soft sticky press"),
    # softened after picking, like mode_attach: soften --lowpass 2500 --treble -8 --attack-ms 8 --peak -18
    ("mode_attach_off", 140, -18, "A short strip of sticky tape peeled gently off paper, one short soft peel, quiet"),
    ("mode_move", 180, -16, "A stiff sheet of card paper slid quickly across a wooden desk, one clear short papery swish"),
    ("mode_rotate", 180, -16, "A small rubber ball rolling briefly across a smooth floor, a short soft rolling purr"),
    ("mode_angle", 110, -15, "A small plastic knob twisted a quarter turn with one soft ratchet click, rounded and tight"),
    # Toolbar action buttons: Load plays the stamp, Save as Image another take of it
    ("toolbar_action", 90, -15, "A small soft plastic toy stamp pressed down once, one short padded thunk with a tiny click"),
    ("toolbar_image", 90, -15, "A small soft plastic toy stamp pressed down once, one short padded thunk with a tiny click"),
    # Toolbar toggles with their own on/off pair, written for what each button does
    ("toggle_shadow_on", 110, -16, "A small plastic dimmer knob turned down, a short smooth soft glide falling in pitch"),
    ("toggle_shadow_off", 110, -17, "A small plastic dimmer knob turned up, a short smooth soft glide rising in pitch"),
    ("toggle_tabs_on", 90, -15, "A small plastic file folder tab flipped up, one quick light flick upward, short"),
    ("toggle_tabs_off", 90, -16, "A small plastic file folder tab flipped back down, one quick soft flick downward, short"),
    ("layer_state_on", 100, -15, "A small plastic toy magnifying glass swung out of its case, a quick light rising swivel click"),
    ("layer_state_off", 100, -16, "A small plastic toy magnifying glass folded back into its case, a quick soft falling swivel click"),
    # Control Points: small round handles appearing and going away
    ("toggle_points_on", 100, -15, "Two tiny round bubbles popping up to the surface, two quick light round blips rising in pitch"),
    ("toggle_points_off", 100, -16, "Two tiny round bubbles sinking away, two quick soft round blips falling in pitch"),
    # Settings: the gear button
    ("toolbar_settings", 110, -15, "Two small plastic cogs meshing and clicking once, a short rounded tick-tock"),
    # Drag and move: picking up and placing a strand end
    ("drag_pickup", 80, -15, "Fingers lifting a thick felt tab off a table, a soft muted tuck with a tiny upward lift, short"),
    ("drag_drop", 90, -14, "A small rubber bead landing on a soft mat, a gentle falling boop with no bounce, short"),
    # Rotate mode: grabbing a strand end and letting go (take A3 and C4 of the rotate prompts)
    ("rotate_grab", 80, -15, "A small plastic dial knob grabbed between two fingertips with one soft ratchet click, rounded and tight, short"),
    ("rotate_release", 90, -14, "A small rubber ball coming to rest on a soft mat, a gentle soft thud with a tiny rolling stop, short"),
    # Rotate mode's dial pins: take C2 of the glass bead and peg prompt. The quarter pins (0, 90, 180, -90) play a copy
    # written by the `variants` command so the two can be swapped for different takes later
    ("dial_pin", 30, -24, "A small glass bead tapping one tiny wooden peg on a peg board, one extremely short tiny tock, very quiet"),
    ("snap_grid", 25, -26, "An extremely short tiny dry tick, a single plastic ratchet tooth, very quiet"),
    # Attaching: a new strand pulled from an end and fixed on, the signature moment
    ("attach_start", 150, -17, "Two small magnets gently drawing together, a soft muted tick with a tiny pull before it, round and quiet"),
    ("attach_complete", 150, -12, "Two plastic connector pieces pressed together until they lock, a firm satisfying snap with a tiny bright plink after it"),
    # New Strand / New Mask: take B2 (the sparkle pop before it)
    ("new_strand", 200, -13, "A single water droplet falling into a small bowl of water, one round bright bloop, short"),
    # Feedback
    # The layer panel's bottom buttons, each with its own material (picked takes in brackets).
    # delete is Delete Strand / Delete Mask (C4); it was a plastic wrapper dropped in a bin before.
    ("delete", 150, -16, "A thin dry twig snapped in two, one short soft snap"),
    ("delete_all", 260, -15, "The last bit of water draining from a small basin, a short soft gurgle"),  # B1
    ("layer_tab", 90, -13, "Two smooth river pebbles tapped together once, one short round stone click"),  # B3, Strands / Masks
    # draw_names is also faded in over 6 ms after trimming (J2)
    ("draw_names", 320, -17, "Three tiny soft rounded blips in quick succession, like letters of a word appearing one by one in a game text box, gentle and quiet"),
    ("lock_layers_on", 110, -12, "A leather strap snap pressed shut, one soft muffled snap"),  # C1
    ("lock_layers_off", 110, -12, "A leather strap snap pulled open, one soft muffled snap with a tiny lift"),  # C1
    ("new_level", 220, -13, "A small harp brushed upward across a few strings, three quick soft rising plucks"),  # F1
    ("deselect_all", 110, -12, "A tiny accordion bellows let go, one short soft airy exhale"),  # C2
    # undo and redo are built from bell_note retuned to exact notes (see TWO_NOTE)
    ("bell_note", 400, -15, "One single soft clear bell strike, a small toy glockenspiel bell struck once with a soft mallet, pure tone, short ring, one note only"),
    ("undo", 260, -15, "bell: C then E"),
    ("redo", 260, -15, "bell: E then C"),
    ("save_done", 200, -14, "Two gentle wooden toy xylophone notes going up, warm and clear, a calm job-done confirmation"),
    ("denied", 100, -16, "A soft hollow bonk of a rubber toy mallet tapping a hollow plastic block, low and short, gentle, not alarming"),
    # Sub-windows, menus and small controls
    ("dialog_open", 120, -18, "A small soft plastic lid flipping open, a gentle quick upward pop with a light airy lift"),
    ("dialog_close", 100, -19, "A small soft plastic lid gently closing, a quick soft downward tap shut"),
    ("menu_open", 60, -20, "A tiny soft flick of a small plastic card being fanned out, very quick and light"),
    ("stepper_tick", 45, -17, "A small firm tick of a plastic toy counter clicking forward one step, short and precise"),
    # The AI prompt bar's buttons: their own hover, four candidate prompts. The chosen take is
    # copied to src/sounds/hover_agent.wav by hand (the app plays only hover_agent): take 2 of hover_agent_d
    ("hover_agent_a", 30, -26, "An extremely faint tiny tick of a sharp pencil tip touching a sheet of drawing paper, airy, almost silent, very short"),
    ("hover_agent_b", 30, -26, "An extremely faint tiny glassy tick of a fingernail touching a small glass bead, airy, almost silent, very short"),
    ("hover_agent_c", 30, -26, "An extremely faint tiny pluck of a fingertip brushing a taut thin lacing cord, airy, almost silent, very short"),
    ("hover_agent_d", 30, -26, "An extremely faint tiny hollow tap of a fingertip on a small round wooden bead, airy, almost silent, very short"),
    # The AI prompt bar's clicks: the same wooden bead as its hover (hover_agent_d), so the bar
    # sounds like one object. agent_click is every plain button and a pick from its three
    # drop-downs, agent_send is Send (and Stop), the toggle pair is "Start from the canvas"
    ("agent_click", 50, -14, "One small soft click of a little round wooden bead pressed down onto a wooden table, short warm tap with no tail"),
    ("agent_send", 120, -14, "A small round wooden bead flicked so it slides quickly along a taut lacing cord and stops with a soft wooden tock, short and lively"),
    ("agent_toggle_on", 80, -15, "Two small wooden beads clicking together on a cord, two quick light wooden taps going up in pitch, warm and tidy"),
    ("agent_toggle_off", 80, -15, "Two small wooden beads clicking together on a cord, two quick light wooden taps going down in pitch, a little softer and duller"),
    ("agent_menu_open", 60, -20, "The small lid of a little wooden box tipped open, one tiny soft hollow wooden flick, very quick and light"),
    # AI button candidates with an "AI, a spark of an idea" feel: six on/off pairs. The chosen pair
    # is copied to src/sounds/agent_panel_on.wav and agent_panel_off.wav by hand
    ("ai_on_1", 300, -14, "A tiny soft magical sparkle rising upward, like an idea lighting up, gentle twinkling chime"),
    ("ai_off_1", 250, -15, "A tiny soft magical sparkle falling and settling, gentle twinkling chime fading down"),
    ("ai_on_2", 300, -14, "A soft airy glass chime blooming upward with a light shimmer, bright and gentle"),
    ("ai_off_2", 250, -15, "A soft airy glass chime folding downward into a light fading shimmer, gentle"),
    ("ai_on_3", 300, -14, "A soft airy whoosh rising into one tiny bright chime, light and quick"),
    ("ai_off_3", 250, -15, "One tiny bright chime falling into a soft airy whoosh that fades away, light and quick"),
    ("ai_on_4", 300, -14, "A soft rounded synth blip rising in two quick notes, warm and friendly, like a helpful assistant waking up"),
    ("ai_off_4", 250, -15, "A soft rounded synth blip falling in two quick notes, warm and friendly, like a helpful assistant going to rest"),
    ("ai_on_5", 300, -14, "A soft magical shimmer swelling upward with a gentle digital sparkle, like a friendly AI assistant appearing"),
    ("ai_off_5", 250, -15, "A soft magical shimmer fading downward with a gentle digital sparkle, like a friendly AI assistant disappearing"),
    ("ai_on_6", 300, -14, "A gentle rising arpeggio of three soft glassy synth tones with a sparkly shimmer, like a friendly AI coming to life"),
    ("ai_off_6", 250, -15, "A gentle falling arpeggio of three soft glassy synth tones with a fading shimmer, like a friendly AI going to sleep"),
    # Seven more, after the level sound (new_level: three quick rising harp plucks) with an AI agent glow
    ("ai_on_7", 320, -13, "A small harp brushed upward across a few strings, three quick soft rising plucks ending in a soft magical digital shimmer, like an AI agent waking up"),
    ("ai_off_7", 260, -14, "A small harp brushed downward across a few strings, three quick soft falling plucks fading into a soft digital shimmer, like an AI agent going to rest"),
    ("ai_on_8", 320, -13, "Three quick soft rising celesta notes with a light sparkling glow, like a smart assistant ready to help"),
    ("ai_off_8", 260, -14, "Three quick soft falling celesta notes with a light fading glow, like a smart assistant signing off"),
    ("ai_on_9", 320, -13, "Three quick soft rising kalimba plucks with a gentle airy digital echo, like an AI agent coming online"),
    ("ai_off_9", 260, -14, "Three quick soft falling kalimba plucks with a gentle airy digital echo, like an AI agent going offline"),
    ("ai_on_10", 320, -13, "Three quick soft rising pizzicato plucks blended with a warm soft synth glow, like a friendly AI agent saying hello"),
    ("ai_off_10", 260, -14, "Three quick soft falling pizzicato plucks blended with a warm soft synth glow, like a friendly AI agent saying goodbye"),
    ("ai_on_11", 320, -13, "A small harp brushed upward with tiny soft digital blips twinkling around it, like an AI agent thinking and appearing"),
    ("ai_off_11", 260, -14, "A small harp brushed downward with tiny soft digital blips twinkling away, like an AI agent finishing and disappearing"),
    ("ai_on_12", 320, -13, "Three quick soft rising wooden marimba notes followed by a soft magical shimmer, like a helpful AI agent appearing"),
    ("ai_off_12", 260, -14, "A soft magical shimmer followed by three quick soft falling wooden marimba notes, like a helpful AI agent leaving"),
    ("ai_on_13", 320, -13, "A soft airy rising whoosh that resolves into three quick tiny rising bell plucks, like an AI agent materializing"),
    ("ai_off_13", 260, -14, "Three quick tiny falling bell plucks dissolving into a soft airy whoosh, like an AI agent dematerializing"),
    # Harp chords for the AI button: V7 then I in C, a dominant seventh (G7) that resolves home to C major
    ("harp_v7", 420, -13, "A small harp brushed upward through a G dominant seventh chord, G B D F, four quick soft rising plucks with a gentle magical shimmer, like an AI agent waking up"),
    ("harp_i", 420, -13, "A small harp brushed upward through a bright C major chord, C E G C, four quick soft rising plucks with a gentle magical shimmer, like an AI agent ready to help"),
    # The AI button in the toolbar shows and hides the bar: a harp G7 (G D F B) to open that resolves
    # to C major (C G E C) on close, each voice moving to its nearest note. Shipped take 2 of each
    ("agent_panel_on", 700, -13, "harp arpeggio, G D F B"),
    ("agent_panel_off", 700, -13, "harp arpeggio, C G E C"),
    # Dropdown lists (the language list of flags): skimming past small plastic cards, then setting one down
    ("hover_dropdown", 30, -26, "An extremely faint tiny tick of a fingertip skimming past the edge of a small plastic card in a stack, airy, almost silent, very short"),
    ("dropdown_pick", 50, -15, "One small soft snap of a little plastic card pressed down into a slot, short crisp tap with no tail"),
    # Tabs: the layer panel's Strands / Masks tabs, the document tabs over the canvas and the Settings
    # sidebar are all small plastic file folder tabs (tab_switch was a board-book page flip before)
    ("tab_switch", 80, -17, "A small plastic file folder tab pressed flat so it clicks into place, one soft tap with a tiny slide under it, light and short"),
    ("hover_tab", 30, -26, "An extremely faint tiny tick of a fingertip brushing the edge of a small plastic file folder tab, airy, almost silent, very short"),
    # tab_new has three prompts in the style of new_strand and group_new (a sparkle of the new thing);
    # tab_new.wav is take 2 of tab_new_c
    ("tab_new", 200, -14, "A tiny cheerful sparkle of a brand new plastic file folder tab popping up beside the others, a soft pop followed by a short shimmering rising chime"),
    ("tab_new_b", 200, -14, "A tiny cheerful glint of a fresh blank card slid out of a stack and set down, a soft slide and pop followed by a short bright chime"),
    ("tab_new_c", 200, -14, "A tiny cheerful sparkle of a small page added to a binder, a soft click of the rings closing followed by a short shimmering chime"),
    ("tab_duplicate", 110, -16, "Two identical thin plastic file folder tabs snapped down side by side, a quick soft double tick, light and tidy"),
    ("tab_close", 100, -17, "A small plastic file folder tab pushed back down and slid into a stack, a quick soft slide ending in a muffled tap"),
    # The document tab bar over the canvas, dragged by its grip strip: picked up, grabbed by a magnet
    # target, let go freely or docked on a target. Moving it is silent. Picked takes: grab C2, snap A2,
    # drop B3, dock C3; tab_edge_unsnap (pulled off a target) is the snap reversed, see REVERSED
    ("tab_edge_grab", 90, -11, "A small plastic suction handle pressed onto glass and held, one soft round suction tap with a tiny cling, short"),
    ("tab_edge_snap", 110, -12, "A small round magnet snapping onto a steel plate, one soft clean magnetic clack with a tiny rebound, short"),
    ("tab_edge_drop", 100, -14, "A small plastic file folder tab placed flat on a desk, one soft settled tap, short"),
    ("tab_edge_dock", 120, -12, "A small wooden peg dropped into its hole on a peg board, a soft hollow tock that settles, short"),
    # Select mode on the canvas: a fingertip on the lacing cord selects a strand (its hover is a
    # quiet echo of it, see ECHOES), a bead let go clears the selection
    ("strand_select", 45, -16, "A fingertip pressing once on a flat plastic lacing cord lying on a table, one tiny soft plastic tick, very short"),
    ("strand_deselect", 45, -17, "One tiny soft tick of a plastic bead let go from two fingers, a little lower and duller, very short"),
    # Group panel: Create Group gathers beads; folding the column slides a drawer shut, unfolding opens it
    ("group_new", 200, -14, "A tiny cheerful sparkle of a few small beads gathered together into a little cup, a soft clustered pop followed by a short shimmering chime"),
    ("group_panel_off", 120, -16, "A small wooden drawer slid shut smoothly, one short soft slide ending in a light tap"),
    ("group_panel_on", 120, -16, "A small wooden drawer slid open smoothly, one short soft slide with a light lift at the end"),
]
CUE_BY_ID = {cue[0]: cue for cue in CUES}

# Low-pass cutoff (Hz) for cues whose takes come back too bright or hissy
LOWPASS = {"hover_attach_point": 7000, "hover_move_point": 7000, "hover_rotate_point": 7000, "mode_move": 7000, "mode_rotate": 7000, "mode_view": 7000, "mode_select": 7000, "mode_attach": 7000, "draw_names": 3500, "attach_start": 6000, "drag_pickup": 6000, "drag_drop": 6000, "rotate_grab": 6000, "rotate_release": 6000, "dial_pin": 7000,
           "tab_edge_grab": 6000, "tab_edge_snap": 6000, "tab_edge_drop": 6000, "tab_edge_dock": 6000}

# Cues that should not sound like plastic get their own style line
STYLE_OVERRIDE = {
    "hover_move_point": "extremely quiet and soft, close-up, dry, no reverb, no music, no voice",
    "hover_attach_point": "extremely quiet and soft, close-up, dry, no reverb, no music, no voice",
    "hover_rotate_point": "extremely quiet and soft, close-up, dry, no reverb, no music, no voice",
    "mode_move": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "mode_rotate": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "mode_attach_off": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "mode_attach": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "mode_select": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "mode_view": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "new_strand": "warm and friendly, close-up, dry, short, no music, no voice",
    "new_level": "warm and friendly, close-up, dry, short, no music, no voice",
    "draw_names": "very soft and calm, quiet and mellow, close-up, dry, no reverb, no music, no voice",
    "hover_panel_bottom": "extremely quiet and soft, close-up, dry, no reverb, no music, no voice",
    "agent_click": "warm and soft, close-up, dry, no reverb, no music, no voice",
    "agent_send": "warm and soft, close-up, dry, no reverb, no music, no voice",
    "agent_toggle_on": "warm and soft, close-up, dry, no reverb, no music, no voice",
    "agent_toggle_off": "warm and soft, close-up, dry, no reverb, no music, no voice",
    "agent_menu_open": "warm and soft, close-up, dry, no reverb, no music, no voice",
    "ai_on_1": "soft, gentle and friendly, close-up, short, no music, no voice",
    "ai_off_1": "soft, gentle and friendly, close-up, short, no music, no voice",
    "ai_on_2": "soft, gentle and friendly, close-up, short, no music, no voice",
    "ai_off_2": "soft, gentle and friendly, close-up, short, no music, no voice",
    "ai_on_3": "soft, gentle and friendly, close-up, short, no music, no voice",
    "ai_off_3": "soft, gentle and friendly, close-up, short, no music, no voice",
    "ai_on_4": "soft, gentle and friendly, close-up, short, no music, no voice",
    "ai_off_4": "soft, gentle and friendly, close-up, short, no music, no voice",
    "ai_on_5": "soft, gentle and friendly, close-up, short, no music, no voice",
    "ai_off_5": "soft, gentle and friendly, close-up, short, no music, no voice",
    "ai_on_6": "soft, gentle and friendly, close-up, short, no music, no voice",
    "ai_off_6": "soft, gentle and friendly, close-up, short, no music, no voice",
    "ai_on_7": "warm, friendly and magical, close-up, short, no music, no voice",
    "ai_off_7": "warm, friendly and magical, close-up, short, no music, no voice",
    "ai_on_8": "warm, friendly and magical, close-up, short, no music, no voice",
    "ai_off_8": "warm, friendly and magical, close-up, short, no music, no voice",
    "ai_on_9": "warm, friendly and magical, close-up, short, no music, no voice",
    "ai_off_9": "warm, friendly and magical, close-up, short, no music, no voice",
    "ai_on_10": "warm, friendly and magical, close-up, short, no music, no voice",
    "ai_off_10": "warm, friendly and magical, close-up, short, no music, no voice",
    "ai_on_11": "warm, friendly and magical, close-up, short, no music, no voice",
    "ai_off_11": "warm, friendly and magical, close-up, short, no music, no voice",
    "ai_on_12": "warm, friendly and magical, close-up, short, no music, no voice",
    "ai_off_12": "warm, friendly and magical, close-up, short, no music, no voice",
    "ai_on_13": "warm, friendly and magical, close-up, short, no music, no voice",
    "ai_off_13": "warm, friendly and magical, close-up, short, no music, no voice",
    "harp_v7": "warm, friendly and magical, close-up, short, no voice",
    "harp_i": "warm, friendly and magical, close-up, short, no voice",
    "delete": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "delete_all": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "layer_tab": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "lock_layers_on": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "lock_layers_off": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "deselect_all": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "attach_start": "very soft, gentle and warm, close-up, dry, no reverb, no music, no voice",
    "drag_pickup": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "drag_drop": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "dial_pin": "extremely quiet and soft, close-up, dry, no reverb, no music, no voice",
    "rotate_grab": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "rotate_release": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "bell_note": "clean, close-up, dry, no reverb, no music, no voice",
    "tab_switch": "playful and friendly, close-up, dry, no reverb, no music, no voice",
    "tab_new": "playful and friendly, close-up, short, no music, no voice",
    "tab_new_b": "playful and friendly, close-up, short, no music, no voice",
    "tab_new_c": "playful and friendly, close-up, short, no music, no voice",
    "tab_duplicate": "playful and friendly, close-up, dry, no reverb, no music, no voice",
    "tab_close": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "tab_edge_grab": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "tab_edge_snap": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "tab_edge_drop": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "tab_edge_dock": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "group_new": "playful and friendly, close-up, short, no music, no voice",
    "group_panel_off": "soft and gentle, close-up, dry, no reverb, no music, no voice",
    "group_panel_on": "soft and gentle, close-up, dry, no reverb, no music, no voice",
}

# Semitones a cue is shifted by before trimming, so twin buttons sound related but distinct
PITCH = {"mode_angle": 2}

# Pitch variants written next to each processed take: one recording, mirrored up and down
PITCH_VARIANTS = {"stepper_tick": [("stepper_plus", 2), ("stepper_minus", -2)]}

# Colour variants derived from approved sounds in src/sounds by the `variants` command,
# so every toggle of one colour plays the same file and colours differ only slightly
COLOR_VARIANTS = {
    "toggle_blue_on": ("ui_toggle_on", -2),
    "toggle_blue_off": ("ui_toggle_off", -2),
    "toggle_green_on": ("ui_toggle_on", 2),
    "toggle_green_off": ("ui_toggle_off", 2),
    # Level rows: close cousins of the layer button's click and hover
    "level_select": ("layer_select", -2),
    "level_fold": ("layer_select", 2),
    "hover_level": ("hover_layer", -2),
    "hover_level_fold": ("hover_layer", 2),
    # A dropdown's arrow section: the Settings hover, pitched apart from the buttons
    "hover_combo": ("hover_settings", 2),
    # The small icon buttons on a document tab (duplicate, close, +): the tab hover, pitched apart from it
    "hover_tab_button": ("hover_tab", 2),
    # The level right-click menus: close cousins of the other menus
    "menu_open_level": ("menu_open", -2),
    "hover_menu_level": ("hover_menu", -2),
    "menu_pick_level": ("ui_click", -2),
    # Rotate mode's quarter pins (0, 90, 180, -90 degrees): the same take as the other pins for now
    "dial_pin_quarter": ("dial_pin", 0),
}

# Off sounds made by playing an approved on sound backwards and lower, written by the `variants` command
REVERSED = {"mode_view_off": ("mode_view", -5), "mode_select_off": ("mode_select", -5),
            "tab_edge_unsnap": ("tab_edge_snap", -3)}
REVERSED_PEAK_DB = -17

# Hovers made from an approved click played very quietly and shifted, written by the `variants` command:
# name -> (source, semitones, peak dBFS)
ECHOES = {"hover_strand": ("strand_select", -2, -24)}

# Final peak (dBFS) of each sound, set by the `levels` command after everything else so the levels
# can be tuned apart from the prompts' target peaks above. Each is the earlier peak plus a trim of
# 1 to 7 dB. Sounds not listed (attach_complete, drag_drop, rotate_release) keep the peak they
# were generated with.
FINAL_PEAKS = {
    "hover_toolbar": -19, "hover_panel_top": -19, "hover_panel_bottom": -19, "hover_layer": -20,
    "hover_level": -20.3, "hover_level_fold": -19.2, "hover_group": -20, "hover_tab": -22,
    "hover_tab_button": -23.8, "hover_dialog": -22, "hover_settings": -20, "hover_menu": -21,
    "hover_menu_group": -21, "hover_menu_level": -21, "hover_combo": -20.9, "hover_dropdown": -20,
    "hover_strand": -20, "hover_agent": -19, "agent_click": -11, "agent_send": -12, "agent_toggle_on": -12, "agent_toggle_off": -12, "agent_menu_open": -17, "agent_panel_on": -13, "agent_panel_off": -13, "hover_attach_point": -22, "hover_move_point": -22, "hover_rotate_point": -15,
    "dial_pin": -20, "dial_pin_quarter": -20, "snap_grid": -21, "menu_open": -17, "menu_open_level": -17.8,
    "dialog_open": -17, "dialog_close": -18, "save_done": -13, "denied": -14, "ui_click": -11,
    "right_click": -15, "ui_toggle_on": -12, "ui_toggle_off": -12, "toggle_blue_on": -13.5,
    "toggle_blue_off": -14.8, "toggle_green_on": -13.2, "toggle_green_off": -13.6, "toggle_shadow_on": -14,
    "toggle_tabs_on": -13, "toggle_shadow_off": -15, "toggle_tabs_off": -13, "layer_state_on": -13,
    "layer_state_off": -14, "toggle_points_on": -13, "toggle_points_off": -15, "toolbar_action": -13,
    "toolbar_image": -14, "toolbar_settings": -13, "mode_view": -15, "mode_select": -13,
    "mode_attach": -17, "mode_move": -11, "mode_rotate": -13, "mode_angle": -13, "mode_view_off": -15,
    "mode_select_off": -11, "mode_attach_off": -12, "layer_select": -13, "level_select": -14.2,
    "level_fold": -13.9, "new_strand": -13, "delete": -16, "group_new": -12, "group_panel_on": -14,
    "group_panel_off": -13, "tab_switch": -13, "tab_new": -12, "tab_duplicate": -13, "tab_close": -14,
    "undo": -13, "redo": -13, "dropdown_pick": -11, "menu_pick_level": -10.4, "stepper_plus": -14.3,
    "stepper_minus": -14.3, "strand_select": -12, "strand_deselect": -13, "attach_start": -14,
    "drag_pickup": -11, "rotate_grab": -12,
}

# Two-note cues built from one generated bell strike, retuned to exact pitches.
# A synthesized bell is added as an extra take so there is always a clean option.
NOTE_HZ = {"C6": 1046.50, "E6": 1318.51}
TWO_NOTE_SOURCE = "bell_note"
TWO_NOTE = {"undo": ("C6", "E6"), "redo": ("E6", "C6")}
NOTE_GAP_MS = 90



def generate(raw_dir, takes, only, prompt_influence):
    headers = {"Content-Type": "application/json", "Accept": "audio/mpeg"}
    api_key = os.environ.get("ELEVENLABS_API_KEY")
    if api_key:
        headers["xi-api-key"] = api_key

    for cue_id, _ms, _peak, prompt in CUES:
        if cue_id in TWO_NOTE or (only and cue_id not in only):
            continue
        cue_dir = os.path.join(raw_dir, cue_id)
        os.makedirs(cue_dir, exist_ok=True)
        for take in range(1, takes + 1):
            path = os.path.join(cue_dir, f"take{take}.mp3")
            if os.path.exists(path):
                continue
            body = json.dumps({
                "text": prompt if cue_id in AS_WRITTEN else f"{prompt}. {STYLE_OVERRIDE.get(cue_id, STYLE)}",
                # API minimum, trimmed to the target length later; a whole chord needs a second
                "duration_seconds": 1.0 if cue_id in AS_WRITTEN else 0.5,
                "prompt_influence": prompt_influence,
            }).encode("utf-8")
            request = urllib.request.Request(API_URL, data=body, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(request, timeout=120) as response:
                    audio = response.read()
            except urllib.error.HTTPError as e:
                sys.exit(f"{cue_id} take {take}: HTTP {e.code} {e.read().decode('utf-8', 'replace')}")
            with open(path, "wb") as f:
                f.write(audio)
            print(f"generated {cue_id} take {take}")
            time.sleep(0.3)


def decode(path, lowpass=None):
    """Decode any audio file to mono float32 at SAMPLE_RATE, optionally low-passed."""
    filters = ["-af", f"lowpass=f={lowpass}:poles=2,lowpass=f={lowpass}:poles=2"] if lowpass else []
    pcm = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, *filters, "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "f32le", "-"],
        check=True, capture_output=True,
    ).stdout
    return np.frombuffer(pcm, dtype=np.float32).copy()


# Cues sent exactly as written, with no style added, over one second (run with --prompt-influence 0.8)
AS_WRITTEN = {"agent_panel_on", "agent_panel_off"}

# Cues whose takes start already loud: a longer, smooth fade-in so they do not pop at the start
FADE_IN_MS = {"agent_panel_on": 8, "agent_panel_off": 8}


def shape(samples, target_ms, peak_db, fade_in_ms=1):
    """Trim leading silence, cut to target length with a smooth fade-out and normalize the peak."""
    if not samples.size or np.max(np.abs(samples)) == 0:
        return samples
    level = np.abs(samples)
    onset = int(np.argmax(level > 0.1 * level.max()))
    start = max(0, onset - int(0.002 * SAMPLE_RATE))
    length = int(target_ms / 1000 * SAMPLE_RATE)
    out = samples[start:start + length].astype(np.float64)

    fade_in = min(int(fade_in_ms / 1000 * SAMPLE_RATE), out.size)
    if fade_in_ms > 1:
        out -= out.mean()
        out[:fade_in] *= np.sin(np.linspace(0.0, np.pi / 2, fade_in)) ** 2
    else:
        out[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    fade_out = min(max(int(0.005 * SAMPLE_RATE), out.size // 4), out.size)
    out[-fade_out:] *= 0.5 * (1 + np.cos(np.linspace(0, np.pi, fade_out)))

    peak = np.max(np.abs(out))
    if peak > 0:
        out *= (10 ** (peak_db / 20)) / peak
    return out


def tonal_only(samples, noise_keep=0.0, margin=1.0, n_fft=2048, hop=256, width=17):
    """Split a sound into its tonal part (steady partials, e.g. a chime) and its noisy
    part (hiss, crackle, clicks) by median filtering the spectrogram along time and
    frequency, then keep the tonal part plus noise_keep of the noisy part."""
    window = np.hanning(n_fft)
    padded = np.concatenate([np.zeros(n_fft), samples, np.zeros(n_fft)])
    frames = np.lib.stride_tricks.sliding_window_view(padded, n_fft)[::hop] * window
    spec = np.fft.rfft(frames, axis=1)
    mag = np.abs(spec)
    half = width // 2

    def median(a, axis):
        a = np.moveaxis(a, axis, -1)
        a = np.pad(a, [(0, 0)] * (a.ndim - 1) + [(half, half)], mode="edge")
        return np.moveaxis(np.median(np.lib.stride_tricks.sliding_window_view(a, width, axis=-1), axis=-1), -1, axis)

    steady = median(mag, 0)   # smooth over time: what stays put is tonal
    spread = median(mag, 1)   # smooth over frequency: what is broadband is noise
    tonal_mask = steady ** 2 / (steady ** 2 + (margin * spread) ** 2 + 1e-12)
    mask = tonal_mask + noise_keep * (1 - tonal_mask)
    frames_out = np.fft.irfft(spec * mask, n=n_fft, axis=1) * window
    out = np.zeros(padded.size)
    norm = np.zeros(padded.size)
    for i, frame in enumerate(frames_out):
        out[i * hop:i * hop + n_fft] += frame
        norm[i * hop:i * hop + n_fft] += window ** 2
    out = out / np.maximum(norm, 1e-8)
    return out[n_fft:n_fft + samples.size]


def soften(samples, lowpass_hz, treble_db, attack_ms):
    """Take the edge off a sound without changing its pitch: a high-frequency cut
    plus a slower attack. Runs before shape(), which trims and normalizes."""
    filters = [f"treble=g={treble_db}:f=4000"] if treble_db else []
    if lowpass_hz:
        filters.append(f"lowpass=f={lowpass_hz}:poles=2")
    if filters:
        pcm = subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SAMPLE_RATE), "-ac", "1", "-i", "-",
             "-af", ",".join(filters), "-f", "f32le", "-"],
            input=samples.astype(np.float32).tobytes(), check=True, capture_output=True,
        ).stdout
        samples = np.frombuffer(pcm, dtype=np.float32).astype(np.float64)
    onset = int(np.argmax(np.abs(samples) > 0.1 * np.max(np.abs(samples))))
    ramp = int(attack_ms / 1000 * SAMPLE_RATE)
    if ramp:
        start = max(0, onset - int(0.002 * SAMPLE_RATE))
        end = min(samples.size, start + ramp)
        samples = samples.copy()
        samples[start:end] *= np.sin(np.linspace(0, np.pi / 2, end - start)) ** 2
    return samples


def write_wav(path, samples):
    data = np.clip(np.round(samples * 32767), -32768, 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(data.tobytes())


def pitch_shift(samples, semitones):
    """Resample to shift pitch (and length) by the given number of semitones."""
    return retune(samples, 1.0, 2 ** (semitones / 12))


def strongest_pitch(samples):
    """Frequency of the loudest partial in the first 200 ms after the attack."""
    onset = int(np.argmax(np.abs(samples) > 0.1 * np.max(np.abs(samples))))
    window = samples[onset:onset + int(0.2 * SAMPLE_RATE)]
    window = window * np.hanning(window.size)
    spectrum = np.abs(np.fft.rfft(window, n=1 << 16))
    freqs = np.fft.rfftfreq(1 << 16, 1 / SAMPLE_RATE)
    band = (freqs > 300) & (freqs < 5000)
    return float(freqs[band][np.argmax(spectrum[band])])


def retune(samples, from_hz, to_hz):
    """Resample so the from_hz partial lands on to_hz."""
    factor = to_hz / from_hz
    positions = np.arange(0, samples.size - 1, factor)
    return np.interp(positions, np.arange(samples.size), samples)


def synth_bell(hz, seconds=0.35):
    """A soft glockenspiel-like strike: a few slightly inharmonic partials with fast decay."""
    t = np.arange(int(seconds * SAMPLE_RATE)) / SAMPLE_RATE
    partials = [(1.0, 1.0, 9), (2.76, 0.35, 16), (5.40, 0.15, 24), (8.93, 0.06, 32)]
    tone = sum(a * np.sin(2 * np.pi * hz * r * t) * np.exp(-d * t) for r, a, d in partials)
    return tone * np.minimum(1.0, t / 0.002)


def two_notes(note_a, note_b, gap_ms):
    """Mix two strikes, the second starting gap_ms after the first."""
    gap = int(gap_ms / 1000 * SAMPLE_RATE)
    out = np.zeros(max(note_a.size, gap + note_b.size))
    out[:note_a.size] += note_a
    out[gap:gap + note_b.size] += note_b
    return out


def process_two_note(raw_dir, out_dir):
    src_dir = os.path.join(raw_dir, TWO_NOTE_SOURCE)
    takes = []
    for name in sorted(os.listdir(src_dir)):
        if name.endswith(".mp3"):
            strike = decode(os.path.join(src_dir, name)).astype(np.float64)
            onset = int(np.argmax(np.abs(strike) > 0.1 * np.max(np.abs(strike))))
            takes.append((name[len("take"):-len(".mp3")], strike[onset:], strongest_pitch(strike)))
    synth_take = str(len(takes) + 1)
    for cue_id, (first, second) in TWO_NOTE.items():
        _, ms, peak_db, _ = CUE_BY_ID[cue_id]
        for take, strike, hz in takes:
            mixed = two_notes(retune(strike, hz, NOTE_HZ[first]), retune(strike, hz, NOTE_HZ[second]), NOTE_GAP_MS)
            write_wav(os.path.join(out_dir, f"{cue_id}_{take}.wav"), shape(mixed, ms, peak_db))
            print(f"processed {cue_id} take {take} (bell at {hz:.0f} Hz -> {first} {second})")
        mixed = two_notes(synth_bell(NOTE_HZ[first]), synth_bell(NOTE_HZ[second]), NOTE_GAP_MS)
        write_wav(os.path.join(out_dir, f"{cue_id}_{synth_take}.wav"), shape(mixed, ms, peak_db))
        print(f"processed {cue_id} take {synth_take} (synthesized bell {first} {second})")


def process(raw_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    for cue_id, ms, peak_db, _prompt in CUES:
        cue_dir = os.path.join(raw_dir, cue_id)
        if cue_id in TWO_NOTE or not os.path.isdir(cue_dir):
            continue
        for name in sorted(os.listdir(cue_dir)):
            if not name.endswith(".mp3"):
                continue
            take = name[len("take"):-len(".mp3")]
            samples = decode(os.path.join(cue_dir, name), LOWPASS.get(cue_id))
            if cue_id in PITCH:
                samples = pitch_shift(samples, PITCH[cue_id])
            shaped = shape(samples, ms, peak_db, FADE_IN_MS.get(cue_id, 1))
            write_wav(os.path.join(out_dir, f"{cue_id}_{take}.wav"), shaped)
            print(f"processed {cue_id} take {take}")
            for name, semitones in PITCH_VARIANTS.get(cue_id, []):
                write_wav(os.path.join(out_dir, f"{name}_{take}.wav"), pitch_shift(shaped, semitones))
    if os.path.isdir(os.path.join(raw_dir, TWO_NOTE_SOURCE)):
        process_two_note(raw_dir, out_dir)


def pick(takes_dir, choices):
    os.makedirs(SOUNDS_DIR, exist_ok=True)
    for choice in choices:
        cue_id, _, take = choice.partition("=")
        variant_names = {name for variants in PITCH_VARIANTS.values() for name, _ in variants}
        if (cue_id not in CUE_BY_ID and cue_id not in variant_names) or not take:
            sys.exit(f"bad choice {choice!r}, expected cue_id=take")
        # a cue with pitch variants ships as its variants, e.g. stepper_tick -> stepper_plus, stepper_minus
        names = [name for name, _ in PITCH_VARIANTS.get(cue_id, [])] or [cue_id]
        for name in names:
            shutil.copyfile(os.path.join(takes_dir, f"{name}_{take}.wav"), os.path.join(SOUNDS_DIR, f"{name}.wav"))
            print(f"{name}.wav <- take {take}")


def soften_take(raw_mp3, cue_id, out_path, lowpass_hz, treble_db, attack_ms, peak_db=None,
                tonal=False, noise_keep=0.0, margin=1.0):
    """Write a softened version of one raw take, trimmed and normalized like process()."""
    _, ms, cue_peak, _ = CUE_BY_ID[cue_id]
    samples = decode(raw_mp3).astype(np.float64)
    if tonal:
        samples = tonal_only(samples, noise_keep, margin)
    samples = soften(samples, lowpass_hz, treble_db, attack_ms)
    write_wav(out_path, shape(samples, ms, cue_peak if peak_db is None else peak_db))


def reverse(samples, semitones, peak_db):
    """Play a sound backwards and shift its pitch: trim the silence that ends up in front,
    add tiny fades, normalize."""
    out = samples[::-1].astype(np.float64)
    loud = np.nonzero(np.abs(out) > 0.02 * np.max(np.abs(out)))[0]
    out = out[loud[0]:loud[-1] + 1].copy()
    if semitones:
        out = pitch_shift(out, semitones)
    fade_in, fade_out = int(0.002 * SAMPLE_RATE), int(0.003 * SAMPLE_RATE)
    out[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    out[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)
    return out / np.max(np.abs(out)) * 10 ** (peak_db / 20)


def variants():
    for name, (source, semitones) in COLOR_VARIANTS.items():
        samples = decode(os.path.join(SOUNDS_DIR, f"{source}.wav")).astype(np.float64)
        write_wav(os.path.join(SOUNDS_DIR, f"{name}.wav"), pitch_shift(samples, semitones))
        print(f"{name}.wav <- {source}.wav ({semitones:+d} semitones)")
    for name, (source, semitones) in REVERSED.items():
        samples = decode(os.path.join(SOUNDS_DIR, f"{source}.wav")).astype(np.float64)
        write_wav(os.path.join(SOUNDS_DIR, f"{name}.wav"), reverse(samples, semitones, REVERSED_PEAK_DB))
        print(f"{name}.wav <- {source}.wav reversed, {semitones:+d} semitones")
    for name, (source, semitones, peak_db) in ECHOES.items():
        samples = pitch_shift(decode(os.path.join(SOUNDS_DIR, f"{source}.wav")).astype(np.float64), semitones)
        write_wav(os.path.join(SOUNDS_DIR, f"{name}.wav"), samples / np.max(np.abs(samples)) * 10 ** (peak_db / 20))
        print(f"{name}.wav <- {source}.wav, {semitones:+d} semitones, peak {peak_db} dBFS")


def levels():
    """Scale each sound in FINAL_PEAKS to its final peak (safe to run again)."""
    for name, peak_db in FINAL_PEAKS.items():
        path = os.path.join(SOUNDS_DIR, f"{name}.wav")
        samples = decode(path).astype(np.float64)
        write_wav(path, samples / np.max(np.abs(samples)) * 10 ** (peak_db / 20))
        print(f"{name}.wav peak {peak_db} dBFS")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate", help="call the ElevenLabs API")
    g.add_argument("--raw", default="sounds_raw")
    g.add_argument("--takes", type=int, default=4)
    g.add_argument("--only", nargs="*", help="cue ids to generate (default: all)")
    g.add_argument("--prompt-influence", type=float, default=0.7)

    p = sub.add_parser("process", help="trim raw takes into WAVs")
    p.add_argument("--raw", default="sounds_raw")
    p.add_argument("--out", default="sounds_takes")

    k = sub.add_parser("pick", help="copy chosen takes into src/sounds")
    k.add_argument("--takes-dir", default="sounds_takes")
    k.add_argument("choices", nargs="+", help="cue_id=take, e.g. ui_click=2")

    sub.add_parser("variants", help="derive colour variants from approved sounds in src/sounds")
    sub.add_parser("levels", help="set the final peak of each tuned sound in src/sounds")

    f = sub.add_parser("soften", help="soften one raw take: high cut and slower attack, same pitch")
    f.add_argument("raw_mp3")
    f.add_argument("cue_id")
    f.add_argument("out")
    f.add_argument("--lowpass", type=int, default=0, help="low-pass cutoff in Hz (0 = none)")
    f.add_argument("--treble", type=float, default=0, help="high-shelf gain in dB above 4 kHz, e.g. -6")
    f.add_argument("--attack-ms", type=float, default=0)
    f.add_argument("--peak", type=float, default=None, help="peak in dBFS (default: the cue's)")
    f.add_argument("--tonal", action="store_true", help="remove the noisy part, keep the tonal part")
    f.add_argument("--noise-keep", type=float, default=0.0, help="with --tonal: share of the noise to keep, 0-1")
    f.add_argument("--margin", type=float, default=1.0, help="with --tonal: higher removes more")

    args = parser.parse_args()
    if args.command == "generate":
        generate(args.raw, args.takes, set(args.only or []), args.prompt_influence)
    elif args.command == "process":
        process(args.raw, args.out)
    elif args.command == "soften":
        soften_take(args.raw_mp3, args.cue_id, args.out, args.lowpass, args.treble, args.attack_ms, args.peak,
                    args.tonal, args.noise_keep, args.margin)
    elif args.command == "pick":
        pick(args.takes_dir, args.choices)
    elif args.command == "levels":
        levels()
    else:
        variants()


if __name__ == "__main__":
    main()
