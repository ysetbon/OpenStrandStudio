# OpenStrand Studio

OpenStrand Studio is an interactive tool for creating and manipulating strand-based designs. It provides a canvas where users can draw, connect, and modify strands to create complex patterns or structures. The software offers various modes for attaching, moving, and customizing strands, making it versatile for different design needs.

Created by Yonatan Setbon, owner of the YouTube channel LanYarD.

## Key Features:
- Attach Mode: Create new strands and connect them
- Move Mode: Adjust the position and shape of existing strands
- Layer Panel: Manage and organize your strands
- Color Customization: Change colors of individual strands or sets
- Grid System: Snap strands to a grid for precise placement

## IMPORTANT: Control Button Functionality

The Control button enables a crucial feature in OpenStrand Studio: the ability to create masked layers. When you hold down the Control key, you enter "Masked Mode". In this mode, you can select two existing layers, and the software will create a new masked layer that represents the intersection of these two layers. This powerful feature allows for complex designs and interactions between different parts of your strand structure.

To use this feature:
1. Hold down the Control key
2. Click on two different layers in your design
3. Release the Control key to create the masked layer

The masked layer feature is essential for creating intricate, overlapping designs and is one of the most powerful tools in OpenStrand Studio. Make sure to experiment with this functionality to unlock the full potential of your strand designs!

------

## Version 2.1 (Released: 11/12/2026)

### New Features and Improvements:

1. **Levels:**
   - Put strands on levels with New Level.
   - A mask never cuts a strand on a higher level.
   - The new Levels & Masks page in Settings shows when you need one.

2. **Stretch Group:**
   - Pull a group's strands tight like a real knot.
   - Every crossing keeps its over and under.

3. **Strand Style:**
   - Shade strands with a lit and a shaded edge: Bevel, Tube, Soft or your own.
   - Set it for a whole set or one layer from the right-click menu, or for the project in Settings, under Strands & Style.

4. **Bigger Samples Page:**
   - 139 designs with pictures, found by any of their names.
   - Many knots come with their tying steps.

5. **Tabs:**
   - Tabs now fit the bar, scroll when there are many and can be dragged into a new order.
   - Several tabs can be saved together in one file.

6. **OpenStrand Agent:**
   - Describe a design and the agent draws it for you, or draws a knot step by step.
   - Choose a model and add your key in Settings, under Models.

7. **Interface Sounds:**
   - Buttons, menus, tabs and modes now play short sounds.
   - Change them or turn them off in General Settings.

8. **Rotate Mode:**
   - Triangles mark the ends you can rotate, and a dial shows how far you have turned.

9. **Projects Keep Their Look:**
   - A project now saves its drawing settings, so it opens the way you saved it.

------

## Version 2.0 (Released: 04/10/2026)

Why 2.0? Masks now feel much more natural to use. Weaving is key to tying knots, and masks are a big part of weaving, so this is a major step for OpenStrand Studio.

### New Features and Improvements:

1. **Strands and Masks Tabs:**
   - The layer list is now split into two tabs, Strands and Masks, with a switch just above Draw Names.
   - The Masks tab has its own New Mask, Delete Mask, Deselect All and Delete All buttons, and New Mask replaces the Mask button in the toolbar.
   - Delete All on this tab removes only the masks, after a confirmation, in one undo step.
   - Masks are now always kept above all strands, so where a mask sits in the list no longer matters, and selecting a layer from the other tab opens that tab for you.

2. **Fixed Shadow Issues:**
   - Fixed shadow issues from older versions.
   - Shadows for masks now behave more naturally.

3. **Seven New Samples:**
   - In Settings, under Samples, you will find seven new projects to open and learn from: Straight Weave 12×12, Curved Weave 6×6, Plait, Thick and Thin, Bridge, Twisted Pairs and Kagome Weave.
   - The sample buttons now sit two to a row, so the whole list fits on the page.

------

## Version 1.112 (Released: 27/09/2026)

### New Features and Improvements:

1. **Strands and Masks Tabs:**
   - The layer list is now split into two tabs, Strands and Masks, with a switch just above Draw Names.
   - The Masks tab has its own New Mask, Delete Mask, Deselect All and Delete All buttons, and New Mask replaces the Mask button in the toolbar.
   - Delete All on this tab removes only the masks, after a confirmation, in one undo step.
   - Masks are now always kept above all strands, so where a mask sits in the list no longer matters, and selecting a layer from the other tab opens that tab for you.

2. **Fixed Shadow Issues:**
   - Fixed shadow issues from older versions.
   - Shadows for masks now behave more naturally.

3. **Seven New Samples:**
   - In Settings, under Samples, you will find seven new projects to open and learn from: Straight Weave 12×12, Curved Weave 6×6, Plait, Thick and Thin, Bridge, Twisted Pairs and Kagome Weave.
   - The sample buttons now sit two to a row, so the whole list fits on the page.

------

## Version 1.111 (Released: 22/09/2026)

### New Features and Improvements:

1. **Stylize End Side:**
   - Right-click a layer with a free end and pick Stylize End Side, just under Close the Knot.
   - A dialog lets you choose how the strand ends: Straight, Angled, Rounded, Pointed, Notched or Concave.
   - You can also set the tilt and depth, extend or trim the end, and add a side line with its own thickness and color.
   - The preview is live on the canvas.
   - The shadow, side line and masks all follow the new shape.
   - End styles are saved with your project and work with undo and redo.

2. **Right Size on Scaled Screens:**
   - On high-resolution screens with display scaling turned on, the buttons and text used to look too small.
   - The app now follows your display scale.
   - Toolbar labels no longer get cut off, and the toolbar moves onto two rows when the window is narrow.
   - The layer panel can be dragged narrower than before.
   - The OpenStrand Studio logo now appears on every window and in the taskbar.

3. **Dialogs Fit Small Screens:**
   - The Settings dialog can now be made smaller, so its Apply and OK buttons always stay on screen.
   - The same goes for Edit Shadow, the group shadow editor, Create Mask Grid, Edit Strand Angles, Change Width and the video player.
   - A dialog never opens larger than your screen, and it keeps the size you give it.

4. **Smoother Dragging:**
   - The canvas stays sharp while you drag, even on scaled displays or with supersampling on.
   - Move mode shows a closed hand while dragging a point.
   - View mode can now pan with the left mouse button too.
   - The Refresh button's tooltip now says what it does: reload layers and reset the view.

------

## Version 1.110 (Released: 26/08/2026)

### New Features and Improvements:

1. **Layer-Only Colors and Set-Wide Stroke Color:**
   - The layer menu now pairs every color option with a layer-only version: Change Color / Change Color (This Layer Only) and Change Stroke Color / Change Stroke Color (This Layer Only), matching the existing width entries.
   - Change Stroke Color now recolors the whole set just like Change Color, while the layer-only entries repaint only the clicked layer.
   - Per-layer exceptions are saved with your project and survive undo/redo, tab switching and group operations; changing the set color again resets them.

2. **Undo/Redo History That Says What You Did:**
   - Every undo and redo step now records what produced it — the mode you were using, or the panel, dialog or menu entry — together with the layers it touched and when it happened.
   - The Undo and Redo buttons name the action they will reverse or replay, and Settings → History gains a “Recorded actions” list showing this session's activity or the steps of a past session.
   - The record travels inside each saved state, so it survives a restart, history export/import and session recovery.

3. **Collapsible Group Column:**
   - The group column on the right of the layer panel can now get out of the way: a small chevron at its bottom collapses it from 140 px to a 40 px rail, and the canvas takes the room.
   - The rail keeps a G tile that opens the usual Create Group flow, plus one tile per group showing the first letter of its name; clicking a tile expands the column with that group in view.
   - Ctrl+G (Cmd+G on Mac) toggles it, and the choice is remembered between sessions.

------

## Version 1.109 (Released: 21/07/2026)

### New Features and Improvements:

1. **Lock Mode Redesigned:**
   - Each layer button now shows a small padlock in lock mode: click the padlock to lock/unlock, clicking the layer simply selects it.
   - Locked strands can be selected but not moved or attached to; New Strand / Delete Strand remain available (delete is blocked only for locked layers).
   - The lock state is remembered through undo/redo, save/load, and tab switching.

2. **Per-Layer Hide Shadow Option:**
   - Right-click a layer to stop it from casting shadow onto other strands.
   - The setting is saved with your project and survives undo/redo and group operations.

3. **Arrow Customization in the Layer Menu:**
   - Right-click a layer to style its arrows in place: start/end arrows, full arrow with color, transparency, texture, shaft style, arrow head and shadow.
   - A new Arrow Sizes dropdown adjusts all numeric arrow dimensions.

4. **Copy & Paste Strand Data:**
   - In multi-select mode, copy selected properties of a strand (start/end points, control points, width, strand and stroke colors) and paste them onto several layers at once, anchored from the start or end point.
   - A copy badge and one-click paste chips appear right on the layer buttons.

5. **Mask Shadows in the Shadow Editor:**
   - Shadows cast through a mask now appear in the over-strand's Shadow Editor, so you can turn them on or off like any other shadow.

6. **Automatic Shadow Correction for Woven Masks:**
   - Incorrect shadow marks at mask crossings are now hidden automatically; your manual Shadow Editor settings are always respected.

7. **More Accurate Strand Selection:**
   - Clicking now selects exactly what you see: strand edges, end caps, and mask outlines are all clickable, the topmost strand is always picked, and the hover highlight always matches what a click will select.

8. **Control Point Visibility Fix:**
   - "Show control points only for the selected strand" now hides only control points; other strands keep their endpoint squares and remain movable.
   - Dragging an endpoint no longer makes an untouched control point appear.

9. **Shadow Settings Preserved:**
   - A layer's hidden-shadow state is no longer reset by group move or duplicate operations.

10. **Improved Drawing Stability:**
    - Fixed internal painting issues that could corrupt the canvas after a drawing error.

------

## Version 1.108 (Released: 11/06/2026)

### New Features and Improvements:

1. **Multi-Tab Workspace:**
   - A new Tabs button opens a draggable tab edge that magnet-snaps to the side of the canvas.
   - Each tab is an independent session with its own strands, groups, and undo/redo history.
   - You are warned before quitting when a tab still has unsaved changes.

2. **View Mode Toggles in Settings:**
   - New settings let you hide the selection highlight and hide control points while in View mode.
   - Gives you a clean, capture-ready canvas without changing your actual selection.

3. **Unfolded Start Edge by Default:**
   - A new Layer Panel setting makes every newly attached strand begin with an unfolded (transparent) start edge automatically.
   - You no longer have to set it strand by strand from the layer button menu.

4. **Per-Layer Width Control:**
   - A new "Change Width (This Layer Only)" option in the layer button menu resizes a single strand independently of its set.
   - Sets the stroke thickness directly in pixels, supports fractional grid sizes, and offers a match-connected-strand elliptical end-cap.

5. **Elliptical End-Cap Fix:**
   - Fixed the closed-knot and attached-strand end caps so a widened strand with the elliptical option renders a flat ellipse instead of a protruding semicircle, including inside masked strands and shadows.

------

## Version 1.107 (Released: 20/04/2026)

### New Features and Improvements:

1. **Group Shadow Editor:**
   - Shadows can now be edited for entire groups, giving you full control over how group strands cast shadows on the canvas.

2. **Shadow Editor Fixes & Masked Strand Support:**
   - Shadow subtraction logic is unified between the main renderer and the shadow preview.
   - Masked strands can now be edited through the shadow editor dialog with smart defaults.

3. **Selected Strand Settings:**
   - New "Selected Strand" category in Settings gathers options that apply only to the currently selected strand — move-only, control-points-only, shadow-only, and a customizable selection highlight color.

4. **Group Creation Stability:**
   - Fixed unexpected crashes caused by orphan hidden group dialogs when creating groups or exiting the application.

5. **Hebrew Right-to-Left Alignment:**
   - The main window, settings dialog, group context menu, and group panel are now mirrored right-to-left in Hebrew for a natural reading order.

6. **View Button:**
   - New View button in the main window that hides all mode indicators (Move, Attach, etc.) so you can see your design clearly without any UI overlays.

------

## Version 1.106 (Released: 04/01/2026)

### New Features and Improvements:

1. **Hover Highlight in Select and Mask Modes:**
   - Strands now highlight when hovering over them in Select mode
   - Strands also highlight when hovering in Mask mode
   - Provides better visual feedback for strand selection

2. **Main Buttons Responsiveness:**
   - Fixed main window buttons (at the top of the canvas) to display correctly on any screen size and aspect ratio
   - Improved button layout for better compatibility across different displays

------

## Version 1.105 (Released: 06/12/2025)

### New Features and Improvements:

1. **Mask Grid:**
   - Quickly create multiple strand masks using a visual N×N grid interface in group functionalities

2. **Keyboard Shortcuts:**
   - Space: Hold to quickly pan/unpan the canvas
   - Z: Undo your last action
   - X: Redo what you just undid
   - N: New Strand
   - 1: Draw Names
   - L: Lock Layers
   - D: Delete Strand
   - A: Deselect All

3. **Fixed Selection & Zoom:**
   - Selection in move, select, and attach modes now remains accurate at all zoom levels

4. **Smoother Knot Connections:**
   - Fixed a rendering issue where "closed knots" (loops) would sometimes show visible seams or gaps at the connection point
   - Strands now merge seamlessly for a cleaner look

------

## Version 1.104 (Released: 02/11/2025)

### New Features and Improvements:

1. **Enhanced Control Point System:**
   - Improved UX for control point movement and activation behavior
   - Better visual feedback when working with control points
   - Smoother interaction during control point manipulation
   - Fixed control point movement area and starting control point behavior

2. **Endpoint Properties Management:**
   - Save samples and duplicate endpoint properties functionality
   - Streamlined workflow for managing endpoint configurations
   - Ability to copy endpoint settings between different strands

3. **Advanced Shadow Editor:**
   - Fixed dialog layout with proper multi-language support
   - Added subtraction operations for shadow effects
   - Improved history table for better shadow management
   - Enhanced shadow dialog window columns layout

4. **User Settings Persistence:**
   - Save and load functionality for user settings
   - Preferences are now maintained across sessions
   - Automatic restoration of workspace configuration

5. **Rendering Improvements:**
   - Fixed side line of strand rendering issues
   - Enhanced undo/redo functionality for more reliable operations
   - Improved visual output consistency
   - Fixed rendering for attached strands

6. **Control Point Constraints:**
   - Center and bias controls cannot move when starting control point is not activated
   - Improved logical flow for control point manipulation
   - Better prevention of invalid control point states

------

## Version 1.103 (Released: 30/09/2025)

### Improvements and Bug Fixes:

1. **Fixed Group Duplication Issues:**
   - Control point visibility now correctly preserved when duplicating groups
   - Fixed zoom behavior for duplicated groups - strands now zoom properly
   - Resolved canvas reference issues in duplicated group widgets

2. **Full Arrow Drawing Fix:**
   - Fixed full arrow rendering for attached strands in zoomed/panned views
   - Arrow now displays correctly in both normal and direct drawing modes

3. **Code Cleanup:**
   - Removed debug logging statements for cleaner console output
   - Eliminated arrow-related debug messages from production code

4. **Improved Stability:**
   - Better handling of group creation and duplication workflows
   - Fixed duplicate strand additions to canvas during group operations

------

## Version 1.102 (Released: 09/09/2025)

### Improvements and New Features:

1. **Attached Strand Improvements:**
   - Fixed painting issues for attached strands that were similar to regular strands
   - Resolved movement issues when everything is disabled with control points
   - Fixed initial movement behavior when only ending control point is enabled

2. **Control Point Enhancements:**
   - Improved handling of disabled third control point to allow only ending control point movement
   - Better control point behavior during initial strand manipulation

3. **Build System Optimization:**
   - Optimized build process for smaller executable size using virtual environment
   - Removed unnecessary scientific library dependencies from main application
   - Improved build consistency between Windows and macOS platforms

4. **Performance Improvements:**
   - Reduced application size by excluding unused Anaconda scientific packages
   - Faster application startup with leaner executable

------

## Version 1.101 (Released: 13/08/2025)

### Improvements and New Features:

1. **Improved Layer Management:**
   - Enhanced `StateLayerManager` structure for better handling of knot connections and strand relationships, providing more reliable layer operations and improved performance.

2. **Group Duplication:**
   - You can now duplicate entire groups with all their strands by right-clicking on a group header and selecting "Duplicate Group". The duplicated group maintains all strand properties and automatically generates unique layer names.

3. **Hide Mode:**
   - New hide mode accessible via the monkey button (🙉/🙈) allows you to quickly hide multiple layers at once. Click the button to enter hide mode, then click on layers to hide them. Exit hide mode to apply changes.

4. **Center View:**
   - Instantly center all strands in your view with the new target button (🎯). This automatically adjusts the canvas position to show all your work centered on screen.

5. **Quick Knot Closing:**
   - Right-click on any strand or attached strand with one free end to quickly close the knot. The system automatically finds and connects to the nearest compatible strand with a free end.

6. **Language Support:**
   - Added German (🇩🇪). Switch in Settings → Change Language.

7. **Samples:**
   - New Samples category in Settings → Samples to load ready-to-use projects. Selecting a sample will close the dialog and load the sample.

------

## Version 1.100 (Released: 7/6/2025)

### Improvements and New Features:

1.  **Strand Width Control:**
    *   Dynamically adjust the width of individual strands for more design flexibility.

2.  **Zoom In/Out Functionality:**
    *   Navigate designs with new zoom controls for detailed views or full canvas overview.

3.  **Pan Tool:**
    *   Drag smoothly around your canvas with the new pan functionality.

4.  **Shadow-Only Mode:**
    *   You can now hide a layer while still showing its shadows and highlights by right-clicking on a layer button and selecting "Shadow Only". This helps visualize shadow effects without the visual clutter.

5.  **Initial Setup:**
    *   When first starting the application, click "New Strand" to begin creating your first strand.

6.  **General Fixes:**
    *   Fixed several bugs and issues from previous versions, such as undo/redo buttons creating temporary windows and not providing a smooth user experience.

7.  **Higher Quality Rendering:**
    *   Improved canvas display quality and 4x higher resolution image export for crisp, professional results.

8.  **Removed Extended Mask Option:**
    *   The extended mask option from the general layer has been removed since it was only needed as a backup for shader issues in older versions (1.09x). With greatly improved shading, this option is no longer necessary.

------

## Version 1.092 (Released: 3/05/2025)

### Improvements and New Features:

1.  **Persistent Undo/Redo History:**
    *   Undo/Redo history is now saved with your project for persistent session support.

2.  **Customizable Dashed Lines and Arrowheads:**
    *   Configure dashed line patterns and arrowhead styles on strands for clearer visuals.

3.  **Improved Control Point Visuals:**
    *   Larger handles and enhanced highlighting for more accurate control point manipulation.

4.  **Mask Extension Options:**
    *   Fine-tune mask extension behavior with additional control settings.

5.  **Enhanced Shading Algorithm:**
    *   Produces smoother, more natural shadow effects on strands.

6.  **Upgraded Layer Panel:**
    *   Added drag-and-drop reordering of layers and quick visibility toggles in the panel.

------

## Version 1.091 (Released: 9/04/2025)

### Improvements and New Features:

1.  **Undo/Redo Functionality:**
    *   Easily undo and redo your actions using dedicated buttons.

2.  **History Tab:**
    *   Added a "History" tab in the Settings dialog to view and load past action sessions.

3.  **Bug Fixes:**
    *   Improved visual drawing of strands and control points in move mode.
    *   Corrected drawing issues when connecting an attached strand to the starting point of a main strand.

4.  **Language Support:**
    *   Added support for the following languages: Italian, Spanish, Portuguese, and Hebrew.

------

## Version 1.090 (Released: 16/03/2025)

### Improvements and New Features:

1. **UI Enhancement:**
   - Improved UI for move and attached modes
   - Faster calculation when handling many strands

2. **Bug Fixes:**
   - Fixed various bugs in main window
   - Fixed connection of strands that lost information

3. **New Feature:**
   - Added shading option for improved visual appearance

These updates focus on performance improvements and visual enhancements to provide a smoother and more efficient design experience.

------

## Version 1.081 (Released: 28/01/2025)

### Improvements and New Features:

1. **Save/Load Improvements:**
   - Maintains correct layer order when loading from JSON
   - More reliable project file handling

2. **Mask Editing:**
   - Better rotation handling based on group center
   - Improved mask manipulation with groups

3. **Additional Improvements:**
   - Transparent circle stroke visualization during right-click
   - Better font rendering in settings dialog
   - Updated attachment point visualization when deleting strands

------

## Version 1.080 (Released: 16/01/2025)

### Improvements:

1. **Enhanced Move and Attach Mode:**
   - Made the move and attach functionality more intuitive and user-friendly
   - Clearer visual indicators for available actions
   - Improved user guidance for strand manipulation

2. **Group Management Fixes:**
   - Resolved attachment issues that occurred after creating groups
   - Fixed problems with strand attachments when using the angle strand dialog

3. **UI Enhancement:**
   - Improved colors and styling of buttons in the main window
   - Better visual consistency across the application
   - Enhanced user interface elements for better clarity

4. **Save/Load Functionality Improvements:**
   - Enhanced layer loading to maintain correct creation order from JSON saves
   - More reliable and consistent project file handling

5. **Mask Editing Enhancements:**
   - Improved mask editing behavior when working with groups
   - Better rotation handling of edited masks based on group center
   - Enhanced overall mask manipulation (work in progress but functional)

These updates focus on improving the user experience by making the interface more intuitive and fixing key functionality issues with groups and attachments.

------

## Version 1.073 (Released: 7/11/2024)

### Improvements:

1. **JSON File Handling:**
   - Fixed JSON loading and saving functionality
   - More reliable project file handling

2. **Layer Panel Enhancement:**
   - Fixed layer deletion in the layer panel
   - Improved layer management stability

------

## Version 1.072 (Released: 5/11/2024)

### Improvements:

1. **Enhanced Group Management:**
   - Groups now correctly update when new strands are attached
   - Ensures proper movement, rotation, and angle adjustments for grouped elements

2. **Improved Mask Functionality:**
   - Edited masks now properly update their position when moving associated strands
   - Enhanced attached strand visualization with properly masked half-circles

------

## Version 1.071 (Released: 27/10/2024)

### New Features:

1. **Enhanced Mask Creation:**
   - Improved visual feedback during mask creation
   - First strand selection is now highlighted in red for better clarity
   - Right-click on masked layers to edit or reset the mask intersection

2. **Improved Attached Strand Visualization:**
   - Better implementation of attached strand circles
   - Half-circles are now properly masked when intersecting with other strands

These updates enhance the masking workflow and improve the visual quality of attached strands, making the design process more intuitive and visually accurate.

------

## Version 1.070 (Released: 10/25/2024)

### Major New Features:

1. **Complete Bezier Curve Implementation:**
   - Revolutionary improvement in strand manipulation and control
   - Smoother and more precise strand creation and editing
   - Enhanced visual quality of all strands
   - More natural and fluid strand behavior

2. **Enhanced Save/Load System:**
   - New comprehensive save/load system that includes group data
   - Improved project persistence and reliability
   - Better handling of complex designs

This version represents a significant leap forward in OpenStrand Studio's capabilities, particularly with the implementation of Bezier curves. Users will notice immediately improved control and smoother appearance of all strands, making the design process more intuitive and professional.

------

## Version 1.064 (Released: 10/07/2024)

### New Features and Improvements:

1. **Enhanced Group Colors:**
   - When setting a new theme, group colors now appear correctly.

2. **Improved JSON File Loading:**
   - When loading a JSON file, the order of importing layers is now correct, including masked layers.

These updates enhance the visual experience when changing themes and ensure better accuracy when loading projects.

------

## Version 1.063 (Released: 10/01/2024)

### New Features:

1. **Refresh Button for Layer Panel:**
   - Added a refresh button to align the layers to the bottom of the layer panel.

2. **Automatic Group Deletion:**
   - When attaching a new strand related to an attached strand from a group, the group is automatically deleted to prevent issues.

3. **Save Functionality Update:**
   - Saving now excludes groups to resolve previous issues.

4. **Theme Setting Improvements:**
   - After setting a new theme, please reopen the application to ensure the theme is properly applied to the group window.

5. **Video Tutorials Included:**
   - Included video tutorials to provide better user guidance.

6. **About Section Added:**
   - Added "About Open Strand" section in settings for more information about the application.

### Important Note for this version:
- It is recommended to close the application when the theme settings are changed to ensure that the theme affects the group panel.

------

## Version 1.062 (Released: 9/25/2024)

### New Features:

1. **User Settings:**
   - **Persistent Preferences:** User preferences are now automatically saved, ensuring that your settings remain consistent every time you open the application. This enhancement eliminates the need to reconfigure your preferences with each session, providing a more seamless and personalized user experience.

2. **Group Management:**
   - **Proper Group Creation:** Groups are now created correctly, allowing for effective organization and management of multiple strands within your design.
   - **Adding Strands to Groups:** When adding more strands to an existing group, please ensure to delete and recreate the group. This ensures that all strands are properly integrated and that the group's functionality remains intact. This will be fixed in later version to work automatically, for now you'll need to delete and create on your own.

------

## Version 1.061 (Released: 9/23/2024)

### New Features:

1. Settings Dialog:
   - Introduced a new settings dialog with the following options:
     - Theme customization: Users can now change the color theme of the application windows.
     - Language selection: Added support for French language interface.

2. Upcoming Features:
   - A comprehensive tutorial for beginners is planned for inclusion in the settings dialog in the next version.

------

## version 1.06 (Released: 9/20/2024)

### Fixed Features:

1. Fixed group issues.
2. Now saving and loading takes into consideration the groups.
3. Masks are better drawn.

------

## version 1.05 (Released: 9/12/2024)

Fixed Features:

1. Masking layers now take into consideration the circle of attached strands.
2. Enhanced typography for canvas overlay buttons.
3. Angle adjust now disables strands that cannot have new strands attached, simplifying the process.
4. Better overall functionality for angle adjust, improving user experience and precision.

------

## version 1.04 (Released 9/1/2024)

New Features:

1. Group Function: Create and manage groups of strands.
2. Group Panel: Organize and edit groups easily.
3. Group Operations: Move, rotate, or scale entire groups at once.
4. Group Properties: Apply changes to all strands in a group simultaneously.

------
**HIGHLIGHTED FEATURE:**

> **Group Functionality: Efficiently handle complex designs by grouping and manipulating multiple strands as a single unit**

------

## version 1.03 (Released 8/25/2024)

New Features:

1. Save Image Button: Export designs as image files.
2. Mask Mode Button: Quick access to masking functionality.
3. Select Strand Button: Improved strand selection tool.
4. Angle Adjustment Update: Strands automatically deselect after angle adjustment.

------
**HIGHLIGHTED FEATURE:**

> **Sample Projects: Download and load sample projects from the provided folder to explore different design techniques and possibilities**

------

## Version 1.02 (Released: 8/18/2024)

We're thrilled to announce further improvements and new features in this update:

### Improvements and New Features:

1. Delete Option Enhancement:
   - Fixed issues with the delete functionality
   - More reliable and consistent strand deletion

2. Angle Adjust Mode:
   - New mode for precise angle adjustments of strands
   - Easily fine-tune the angles of your designs

3. Save and Load Functionality:
   - Now you can save your projects and load them later
   - Seamlessly continue your work across sessions

### How to Use:

- Angle Adjust Mode: Select a strand and enter this mode to adjust its angle
- Save: Click the 'Save' button to store your current project
- Load: Use the 'Load' button to open a previously saved project

These updates aim to provide a smoother, more flexible design experience. The improved delete option, new angle adjustment capabilities, and project persistence features should significantly enhance your workflow in OpenStrand Studio.

Enjoy creating with OpenStrand Studio!

------

## Version 1.01 (Released: 8/11/2024)

We're excited to introduce new features to enhance your design experience:

### New Features:

1. Lock Button:
   - Prevents accidental movement of strands
   - Useful for securing parts of your design while working on others
   - Toggle lock/unlock for individual strands

2. Delete Button (Beta):
   - Allows removal of specific strands
   - Only works on strands that don't have two attached strands
   - For main strands (x_1), it deletes the entire branch (all attached strands)

### How to Use:

- Lock Button: Click to toggle lock/unlock on selected strands
- Delete Button: Select a strand and click delete. Remember:
  - Works only on strands with 0 or 1 attached strands
  - Use caution with main strands as it will remove all connected strands

Note: The delete function is in beta.

------------------------------------------------------------------------------------------
# OpenStrand Studio - Français

OpenStrand Studio est un outil interactif pour créer et manipuler des designs basés sur des brins. Il offre un canevas où les utilisateurs peuvent dessiner, connecter et modifier des brins pour créer des motifs ou des structures complexes. Le logiciel propose divers modes pour attacher, déplacer et personnaliser les brins, le rendant polyvalent pour différents besoins de conception.

Créé par Yonatan Setbon, propriétaire de la chaîne YouTube LanYarD.

## Fonctionnalités clés :
- Mode Attache : Créez de nouveaux brins et connectez-les
- Mode Déplacement : Ajustez la position et la forme des brins existants
- Panneau de Calques : Gérez et organisez vos brins
- Personnalisation des Couleurs : Changez les couleurs des brins individuels ou des ensembles
- Système de Grille : Alignez les brins sur une grille pour un placement précis

## IMPORTANT : Fonctionnalité du bouton Contrôle

Le bouton Contrôle active une fonctionnalité cruciale dans OpenStrand Studio : la capacité de créer des calques masqués. Lorsque vous maintenez la touche Contrôle enfoncée, vous entrez en "Mode Masque". Dans ce mode, vous pouvez sélectionner deux calques existants, et le logiciel créera un nouveau calque masqué qui représente l'intersection de ces deux calques. Cette puissante fonctionnalité permet des designs complexes et des interactions entre différentes parties de votre structure de brins.

Pour utiliser cette fonctionnalité :
1. Maintenez la touche Contrôle enfoncée
2. Cliquez sur deux calques différents dans votre design
3. Relâchez la touche Contrôle pour créer le calque masqué

La fonctionnalité de calque masqué est essentielle pour créer des designs complexes et superposés et c'est l'un des outils les plus puissants d'OpenStrand Studio. Assurez-vous d'expérimenter avec cette fonctionnalité pour libérer tout le potentiel de vos designs de brins !

------

## Version 2.1 (Sortie : 11/12/2026)

### Nouvelles Fonctionnalités et Améliorations :

1. **Niveaux:**
   - Placez les brins sur des niveaux avec Nouv. Niveau.
   - Un masque ne coupe jamais un brin d'un niveau plus haut.
   - La nouvelle page Niveaux et masques des Paramètres montre quand en ajouter un.

2. **Étirer le groupe:**
   - Serrez les brins d'un groupe comme un vrai nœud.
   - Chaque croisement garde son dessus et son dessous.

3. **Style du brin:**
   - Ombrez les brins d'un bord éclairé et d'un bord ombré : Biseau, Tube, Doux ou le vôtre.
   - Réglez-le pour un ensemble ou un calque par le clic droit, ou pour le projet dans les Paramètres, sous Brins et style.

4. **Page Exemples agrandie:**
   - 139 motifs avec image, trouvés par n'importe lequel de leurs noms.
   - Beaucoup de nœuds viennent avec leurs étapes.

5. **Onglets:**
   - Les onglets tiennent dans la barre, défilent quand ils sont nombreux et se réordonnent par glisser.
   - Plusieurs onglets peuvent être enregistrés ensemble dans un seul fichier.

6. **Agent OpenStrand:**
   - Décrivez un motif et l'agent le dessine pour vous, ou dessine un nœud étape par étape.
   - Choisissez un modèle et ajoutez votre clé dans les Paramètres, sous Modèles.

7. **Sons de l'interface:**
   - Boutons, menus, onglets et modes jouent maintenant de courts sons.
   - Réglez-les ou coupez-les dans les Paramètres généraux.

8. **Mode Pivoter:**
   - Des triangles marquent les extrémités que vous pouvez faire pivoter, et un cadran montre de combien vous avez tourné.

9. **Des projets fidèles:**
   - Un projet enregistre maintenant ses réglages de dessin et s'ouvre tel que vous l'avez enregistré.

------

## Version 2.0 (Sortie : 04/10/2026)

Pourquoi 2.0 ? Les masques sont maintenant beaucoup plus naturels à utiliser. Le tissage est essentiel pour faire des nœuds, et les masques en sont une grande partie : c'est une étape majeure pour OpenStrand Studio.

### Nouvelles Fonctionnalités et Améliorations :

1. **Onglets Brins et Masques:**
   - La liste des calques est maintenant séparée en deux onglets, Brins et Masques, avec un sélecteur juste au-dessus de Afficher les noms.
   - L'onglet Masques a ses propres boutons Nouveau masque, Supprimer le masque, Tout désélectionner et Tout supprimer, et Nouveau masque remplace le bouton Masque de la barre d'outils.
   - Tout supprimer sur cet onglet ne supprime que les masques, après confirmation, en une seule étape d'annulation.
   - Les masques restent toujours au-dessus de tous les brins, donc leur place dans la liste n'a plus d'importance, et sélectionner un calque de l'autre onglet ouvre cet onglet pour vous.

2. **Ombres corrigées:**
   - Des problèmes d'ombres des versions précédentes ont été corrigés.
   - Les ombres des masques se comportent maintenant de façon plus naturelle.

3. **Sept nouveaux exemples:**
   - Dans Paramètres, sous Exemples, vous trouverez sept nouveaux projets à ouvrir et à étudier : Tissage droit 12×12, Tissage courbe 6×6, Natte, Épais et fin, Pont, Paires torsadées et Tissage kagome.
   - Les boutons des exemples sont maintenant deux par ligne, pour que toute la liste tienne sur la page.

------

## Version 1.112 (Sortie : 27/09/2026)

### Nouvelles Fonctionnalités et Améliorations :

1. **Onglets Brins et Masques:**
   - La liste des calques est maintenant séparée en deux onglets, Brins et Masques, avec un sélecteur juste au-dessus de Afficher les noms.
   - L'onglet Masques a ses propres boutons Nouveau masque, Supprimer le masque, Tout désélectionner et Tout supprimer, et Nouveau masque remplace le bouton Masque de la barre d'outils.
   - Tout supprimer sur cet onglet ne supprime que les masques, après confirmation, en une seule étape d'annulation.
   - Les masques restent toujours au-dessus de tous les brins, donc leur place dans la liste n'a plus d'importance, et sélectionner un calque de l'autre onglet ouvre cet onglet pour vous.

2. **Ombres corrigées:**
   - Des problèmes d'ombres des versions précédentes ont été corrigés.
   - Les ombres des masques se comportent maintenant de façon plus naturelle.

3. **Sept nouveaux exemples:**
   - Dans Paramètres, sous Exemples, vous trouverez sept nouveaux projets à ouvrir et à étudier : Tissage droit 12×12, Tissage courbe 6×6, Natte, Épais et fin, Pont, Paires torsadées et Tissage kagome.
   - Les boutons des exemples sont maintenant deux par ligne, pour que toute la liste tienne sur la page.

------

## Version 1.111 (Sortie : 22/09/2026)

### Nouvelles Fonctionnalités et Améliorations :

1. **Styliser le côté d'extrémité:**
   - Faites un clic droit sur un calque ayant une extrémité libre et choisissez Styliser le côté d'extrémité, juste sous Fermer le Nœud.
   - Une boîte de dialogue vous laisse choisir la forme de l'extrémité du brin : Droite, Inclinée, Arrondie, Pointue, Entaillée ou Concave.
   - Vous pouvez aussi régler l'inclinaison et la profondeur, allonger ou raccourcir l'extrémité, et ajouter une ligne latérale avec sa propre épaisseur et sa propre couleur.
   - L'aperçu est en direct sur le canevas.
   - L'ombre, la ligne latérale et les masques suivent tous la nouvelle forme.
   - Les styles d'extrémité sont enregistrés avec votre projet et fonctionnent avec annuler et rétablir.

2. **La bonne taille sur les écrans mis à l'échelle:**
   - Sur les écrans haute résolution avec une mise à l'échelle de l'affichage, les boutons et le texte paraissaient trop petits.
   - L'application suit désormais l'échelle de votre écran.
   - Les libellés de la barre d'outils ne sont plus coupés, et la barre d'outils passe sur deux lignes quand la fenêtre est étroite.
   - Le panneau des calques peut être réduit plus qu'avant.
   - Le logo OpenStrand Studio apparaît maintenant sur chaque fenêtre et dans la barre des tâches.

3. **Des boîtes de dialogue adaptées aux petits écrans:**
   - La boîte de dialogue Paramètres peut désormais être réduite, de sorte que ses boutons Appliquer et OK restent toujours à l'écran.
   - Il en va de même pour Modifier l'ombre, l'éditeur d'ombre de groupe, Créer Grille de Masque, Modifier les angles des brins, Changer largeur et le lecteur vidéo.
   - Une boîte de dialogue ne s'ouvre jamais plus grande que votre écran, et elle garde la taille que vous lui donnez.

4. **Un glissement plus fluide:**
   - Le canevas reste net pendant que vous faites glisser, même sur les écrans mis à l'échelle ou avec le suréchantillonnage activé.
   - Le mode déplacement affiche une main fermée pendant le glissement d'un point.
   - Le mode vue peut maintenant aussi se déplacer avec le bouton gauche de la souris.
   - L'info-bulle du bouton Actualiser indique désormais ce qu'il fait : recharger les calques et réinitialiser la vue.

------

## Version 1.110 (Sortie : 26/08/2026)

### Nouvelles Fonctionnalités et Améliorations :

1. **Couleurs par calque et couleur du trait pour tout l'ensemble :**
   - Le menu des calques associe désormais à chaque option de couleur une version pour un seul calque : Changer la couleur / Changer la couleur (ce calque seulement) et Changer la couleur du trait / Changer la couleur du trait (ce calque seulement), comme les entrées de largeur existantes.
   - Changer la couleur du trait recolore maintenant tout l'ensemble comme le fait Changer la couleur, tandis que les entrées « ce calque seulement » ne repeignent que le calque cliqué.
   - Les exceptions par calque sont enregistrées avec votre projet et survivent aux annulations/rétablissements, au changement d'onglet et aux opérations de groupe ; changer à nouveau la couleur de l'ensemble les réinitialise.

2. **Un historique qui dit ce que vous avez fait:**
   - Chaque étape d'annulation et de rétablissement enregistre désormais ce qui l'a produite — le mode utilisé, ou le panneau, la boîte de dialogue ou l'entrée de menu — ainsi que les calques concernés et le moment.
   - Les boutons Annuler et Refaire nomment l'action qu'ils vont annuler ou refaire, et Paramètres → Historique gagne une liste « Actions enregistrées » montrant l'activité de cette session ou les étapes d'une session passée.
   - L'enregistrement voyage à l'intérieur de chaque état sauvegardé : il survit à un redémarrage, à l'export/import de l'historique et à la récupération de session.

3. **Colonne des groupes repliable:**
   - La colonne des groupes à droite du panneau des calques peut désormais s'effacer : un petit chevron en bas la replie de 140 px à une barre de 40 px, et le canevas récupère la place.
   - La barre conserve une tuile G qui ouvre le flux habituel Créer Groupe, plus une tuile par groupe affichant la première lettre de son nom ; un clic sur une tuile déplie la colonne avec ce groupe en vue.
   - Ctrl+G (Cmd+G sur Mac) bascule l'état, et le choix est mémorisé d'une session à l'autre.

------

## Version 1.109 (Sortie : 21/07/2026)

### Nouvelles Fonctionnalités et Améliorations :

1. **Mode verrouillage repensé :**
   - Chaque bouton de calque affiche désormais un petit cadenas en mode verrouillage : cliquez sur le cadenas pour verrouiller/déverrouiller, cliquer sur le calque le sélectionne simplement.
   - Les brins verrouillés peuvent être sélectionnés mais ni déplacés ni utilisés pour l'attache ; Nouveau brin / Supprimer le brin restent disponibles (la suppression n'est bloquée que pour les calques verrouillés).
   - L'état de verrouillage est conservé lors des annulations/rétablissements, de l'enregistrement/du chargement et du changement d'onglet.

2. **Option Masquer l'ombre par calque :**
   - Faites un clic droit sur un calque pour l'empêcher de projeter une ombre sur les autres brins.
   - Le réglage est enregistré avec votre projet et survit aux annulations/rétablissements et aux opérations de groupe.

3. **Personnalisation des flèches dans le menu des couches :**
   - Faites un clic droit sur une couche pour styliser ses flèches sur place : flèches de début/fin, flèche complète avec couleur, transparence, texture, style de hampe, pointe et ombre.
   - Un nouveau menu Tailles de la flèche règle toutes les dimensions numériques.

4. **Copier & coller les données de brin :**
   - En mode multi-sélection, copiez les propriétés choisies d'un brin (points de départ/fin, points de contrôle, largeur, couleurs du brin et du contour) et collez-les sur plusieurs couches à la fois, ancrées au point de départ ou de fin.
   - Un badge de copie et des pastilles de collage en un clic apparaissent directement sur les boutons de couches.

5. **Ombres de masque dans l'éditeur d'ombres :**
   - Les ombres projetées à travers un masque apparaissent désormais dans l'éditeur d'ombres du brin supérieur, vous pouvez donc les activer ou les désactiver comme n'importe quelle autre ombre.

6. **Correction automatique des ombres pour les masques tissés :**
   - Les marques d'ombre incorrectes aux croisements des masques sont désormais masquées automatiquement ; vos réglages manuels dans l'éditeur d'ombres sont toujours respectés.

7. **Sélection de brins plus précise :**
   - Un clic sélectionne désormais exactement ce que vous voyez : les bords des brins, les extrémités et les contours des masques sont tous cliquables, le brin le plus haut est toujours choisi, et la surbrillance au survol correspond toujours à ce qu'un clic sélectionnera.

8. **Correction de l'affichage des points de contrôle :**
   - « Afficher les points de contrôle uniquement pour le brin sélectionné » ne masque plus que les points de contrôle ; les autres brins conservent leurs carrés d'extrémité et restent déplaçables.
   - Faire glisser une extrémité ne fait plus apparaître un point de contrôle jamais utilisé.

9. **Réglages d'ombre préservés :**
   - L'état « ombre masquée » d'un calque n'est plus réinitialisé par un déplacement ou une duplication de groupe.

10. **Stabilité de dessin améliorée :**
    - Correction de problèmes internes de rendu qui pouvaient corrompre le canevas après une erreur de dessin.

------

## Version 1.108 (Sortie : 11/06/2026)

### Nouvelles Fonctionnalités et Améliorations :

1. **Espace de travail multi-onglets :**
   - Un nouveau bouton Onglets ouvre un bord d'onglets déplaçable qui s'aimante sur le côté du canevas.
   - Chaque onglet est une session indépendante avec ses propres brins, groupes et historique d'annulation/rétablissement.
   - Vous êtes averti avant de quitter lorsqu'un onglet contient encore des modifications non enregistrées.

2. **Options du mode Vue dans les Paramètres :**
   - De nouveaux paramètres permettent de masquer la surbrillance de sélection et de masquer les points de contrôle en mode Vue.
   - Vous offre un canevas épuré et prêt pour la capture sans modifier votre sélection réelle.

3. **Bord de départ déplié par défaut :**
   - Un nouveau paramètre du panneau des calques fait commencer automatiquement chaque nouveau brin attaché avec un bord de départ déplié (transparent).
   - Vous n'avez plus besoin de le définir brin par brin depuis le menu du bouton de calque.

4. **Contrôle de largeur par calque :**
   - Une nouvelle option « Modifier la largeur (ce calque uniquement) » dans le menu du bouton de calque redimensionne un seul brin indépendamment de son ensemble.
   - Définit l'épaisseur du contour directement en pixels, prend en charge des tailles de grille fractionnaires et propose une extrémité elliptique « adapter au brin connecté ».

5. **Correction des extrémités elliptiques :**
   - Correction des extrémités de nœud fermé et de brin attaché afin qu'un brin élargi avec l'option elliptique affiche une ellipse plate au lieu d'un demi-cercle saillant, y compris dans les brins masqués et les ombres.

------

## Version 1.107 (Sortie : 20/04/2026)

### Nouvelles Fonctionnalités et Améliorations :

1. **Éditeur d'ombres de groupe :**
   - Les ombres peuvent désormais être modifiées pour des groupes entiers, vous offrant un contrôle total sur la façon dont les brins d'un groupe projettent leurs ombres sur le canevas.

2. **Corrections de l'éditeur d'ombres et prise en charge des brins masqués :**
   - La logique de soustraction des ombres est unifiée entre le rendu principal et l'aperçu des ombres.
   - Les brins masqués peuvent maintenant être modifiés via la boîte de dialogue de l'éditeur d'ombres avec des valeurs par défaut intelligentes.

3. **Paramètres du brin sélectionné :**
   - Une nouvelle catégorie « Brin Sélectionné » dans les paramètres regroupe des options qui ne s'appliquent qu'au brin actuellement sélectionné — déplacement seul, points de contrôle seuls, ombre seule, et une couleur de surbrillance de sélection personnalisable.

4. **Stabilité de la création de groupes :**
   - Correction des plantages inattendus causés par des boîtes de dialogue de groupe cachées orphelines lors de la création de groupes ou de la fermeture de l'application.

5. **Alignement de droite à gauche pour l'hébreu :**
   - La fenêtre principale, la boîte de dialogue des paramètres, le menu contextuel de groupe et le panneau de groupe sont désormais mis en miroir de droite à gauche en hébreu pour un ordre de lecture naturel.

6. **Bouton Vue :**
   - Nouveau bouton Vue dans la fenêtre principale qui masque tous les indicateurs de mode (Bouger, Lier, etc.) pour que vous puissiez voir votre conception clairement, sans aucune superposition d'interface.

------

## Version 1.106 (Sortie : 04/01/2026)

### Nouvelles Fonctionnalités et Améliorations :

1. **Surbrillance au survol dans les modes Sélection et Masque :**
   - Les brins sont maintenant mis en surbrillance lorsque vous passez la souris dessus en mode Sélection
   - Les brins sont également mis en surbrillance lors du survol en mode Masque
   - Offre un meilleur retour visuel pour la sélection des brins

2. **Réactivité des boutons principaux :**
   - Correction des boutons de la fenêtre principale (en haut du canevas) pour qu'ils s'affichent correctement sur toute taille d'écran et tout rapport d'aspect
   - Amélioration de la disposition des boutons pour une meilleure compatibilité avec différents écrans

------

## Version 1.105 (Sortie : 06/12/2025)

### Nouvelles Fonctionnalités et Améliorations :

1. **Grille de Masques :**
   - Créez rapidement plusieurs masques de brins à l'aide d'une interface de grille visuelle N×N dans les fonctionnalités de groupe

2. **Raccourcis Clavier :**
   - Espace : Maintenez pour panoramiquer/dé-panoramiquer rapidement le canevas
   - Z : Annuler votre dernière action
   - X : Rétablir ce que vous venez d'annuler
   - N : Nouveau Brin
   - 1 : Dessiner les Noms
   - L : Verrouiller les Calques
   - D : Supprimer le Brin
   - A : Désélectionner Tout

3. **Sélection et Zoom Corrigés :**
   - La sélection dans les modes déplacement, sélection et attache reste maintenant précise à tous les niveaux de zoom

4. **Connexions de Nœuds Plus Fluides :**
   - Correction d'un problème de rendu où les "nœuds fermés" (boucles) affichaient parfois des coutures ou des espaces visibles au point de connexion
   - Les brins fusionnent maintenant de manière homogène pour un aspect plus propre

------

## Version 1.104 (Sortie : 02/11/2025)

### Nouvelles Fonctionnalités et Améliorations :

1. **Système de points de contrôle amélioré :**
   - Interface utilisateur améliorée pour le mouvement des points de contrôle et le comportement d'activation
   - Meilleur retour visuel lors du travail avec les points de contrôle
   - Interaction plus fluide lors de la manipulation des points de contrôle
   - Correction de la zone de déplacement des points de contrôle et du comportement du point de contrôle de départ

2. **Gestion des propriétés des extrémités :**
   - Fonctionnalité de sauvegarde d'échantillons et de duplication des propriétés des extrémités
   - Flux de travail optimisé pour la gestion des configurations d'extrémités
   - Possibilité de copier les paramètres d'extrémité entre différents brins

3. **Éditeur d'ombres avancé :**
   - Disposition de dialogue corrigée avec prise en charge multilingue appropriée
   - Ajout d'opérations de soustraction pour les effets d'ombre
   - Table d'historique améliorée pour une meilleure gestion des ombres
   - Amélioration de la disposition des colonnes de la fenêtre de dialogue d'ombre

4. **Persistance des paramètres utilisateur :**
   - Fonctionnalité de sauvegarde et de chargement des paramètres utilisateur
   - Les préférences sont maintenant maintenues d'une session à l'autre
   - Restauration automatique de la configuration de l'espace de travail

5. **Améliorations du rendu :**
   - Correction des problèmes de rendu des lignes latérales des brins
   - Fonctionnalité annuler/rétablir améliorée pour des opérations plus fiables
   - Amélioration de la cohérence de la sortie visuelle
   - Correction du rendu pour les brins attachés

6. **Contraintes des points de contrôle :**
   - Les contrôles de centre et de biais ne peuvent pas bouger lorsque le point de contrôle de départ n'est pas activé
   - Flux logique amélioré pour la manipulation des points de contrôle
   - Meilleure prévention des états de points de contrôle invalides

------

## Version 1.103 (Sortie : 30/09/2025)

### Améliorations et Corrections de Bugs :

1. **Correction des problèmes de duplication de groupe :**
   - La visibilité des points de contrôle est maintenant correctement préservée lors de la duplication de groupes
   - Correction du comportement du zoom pour les groupes dupliqués - les brins zooment maintenant correctement
   - Résolution des problèmes de référence de canevas dans les widgets de groupe dupliqués

2. **Correction de l'affichage des flèches complètes :**
   - Correction du rendu des flèches complètes pour les brins attachés dans les vues zoomées/déplacées
   - Les flèches s'affichent maintenant correctement dans les modes de dessin normal et direct

3. **Nettoyage du code :**
   - Suppression des messages de débogage pour une sortie console plus propre
   - Élimination des messages de débogage liés aux flèches du code de production

4. **Stabilité améliorée :**
   - Meilleure gestion des flux de travail de création et de duplication de groupes
   - Correction des ajouts de brins dupliqués au canevas pendant les opérations de groupe

------

## Version 1.102 (Sortie : 09/09/2025)

### Améliorations et Nouvelles Fonctionnalités :

1. **Améliorations des brins attachés :**
   - Correction des problèmes de peinture pour les brins attachés similaires aux brins réguliers
   - Résolution des problèmes de mouvement lorsque tout est désactivé avec les points de contrôle
   - Correction du comportement de mouvement initial lorsque seul le point de contrôle de fin est activé

2. **Améliorations des points de contrôle :**
   - Meilleure gestion du troisième point de contrôle désactivé pour permettre uniquement le mouvement du point de contrôle de fin
   - Meilleur comportement des points de contrôle lors de la manipulation initiale des brins

3. **Optimisation du système de construction :**
   - Processus de construction optimisé pour une taille d'exécutable réduite en utilisant un environnement virtuel
   - Suppression des dépendances de bibliothèques scientifiques inutiles de l'application principale
   - Amélioration de la cohérence de construction entre les plateformes Windows et macOS

4. **Améliorations des performances :**
   - Taille d'application réduite en excluant les packages scientifiques Anaconda non utilisés
   - Démarrage plus rapide de l'application avec un exécutable plus léger

------

## Version 1.101 (Sortie : 13/08/2025)

### Améliorations et Nouvelles Fonctionnalités :

1. **Gestion améliorée des couches :**
   - Structure `StateLayerManager` améliorée pour une meilleure gestion des connexions de nœuds et des relations entre brins, offrant des opérations de couches plus fiables et de meilleures performances.

2. **Duplication de groupe :**
   - Vous pouvez maintenant dupliquer des groupes entiers avec tous leurs brins en faisant un clic droit sur l'en-tête d'un groupe et en sélectionnant « Dupliquer le groupe ». Le groupe dupliqué conserve toutes les propriétés des brins et génère automatiquement des noms de couches uniques.

3. **Mode masquage :**
   - Nouveau mode masquage accessible via le bouton singe (🙉/🙈) permettant de masquer rapidement plusieurs couches à la fois. Cliquez sur le bouton pour entrer en mode masquage, puis cliquez sur les couches à masquer. Quittez le mode masquage pour appliquer les changements.

4. **Centrer la vue :**
   - Centrez instantanément tous les brins dans votre vue avec le nouveau bouton cible (🎯). La position du canevas est automatiquement ajustée pour afficher tout votre travail centré à l'écran.

5. **Fermeture rapide de nœud :**
   - Cliquez avec le bouton droit sur n'importe quel brin ou brin attaché avec une extrémité libre pour fermer rapidement le nœud. Le système trouve et connecte automatiquement le brin compatible le plus proche avec une extrémité libre.

6. **Support de langue :**
   - Ajout de l'allemand (🇩🇪). Sélectionnez-la dans Paramètres → Changer la langue.

7. **Exemples :**
   - Nouvelle catégorie Exemples dans Paramètres → Exemples pour charger des projets prêts à l'emploi. Le choix d'un exemple fermera la boîte de dialogue et chargera l'exemple.

------

## Version 1.100 (Sortie : 06/07/2025)

### Améliorations et Nouvelles Fonctionnalités :

1.  **Contrôle de la Largeur des Brins :**
    *   Ajustez dynamiquement la largeur des brins individuels pour plus de flexibilité dans la conception.

2.  **Fonction de Zoom Avant/Arrière :**
    *   Naviguez dans vos créations avec les nouveaux contrôles de zoom pour des vues détaillées ou une vue d'ensemble complète du canevas.

3.  **Outil de Panoramique :**
    *   Faites glisser en douceur sur votre canevas avec la nouvelle fonction de panoramique.

4.  **Mode ombre uniquement :**
    *   Vous pouvez maintenant masquer une couche tout en affichant ses ombres et reflets en faisant un clic droit sur un bouton de couche et en sélectionnant "Ombre uniquement". Cela aide à visualiser les effets d'ombre sans l'encombrement visuel.

5.  **Configuration Initiale :**
    *   Au premier démarrage de l'application, cliquez sur "Nouveau Brin" pour commencer à créer votre premier brin.

6.  **Corrections générales :**
    *   Correction de plusieurs bugs et problèmes des versions précédentes, comme les boutons annuler/refaire qui créaient des fenêtres temporaires et ne fournissaient pas une expérience utilisateur fluide.

7.  **Rendu de qualité supérieure :**
    *   Amélioration de la qualité d'affichage du canevas et export d'images en résolution 4x plus élevée pour des résultats nets et professionnels.

8.  **Suppression de l'option masque étendu :**
     *   L'option masque étendu de la couche générale a été supprimée car elle était uniquement nécessaire comme solution de secours pour les problèmes de shader dans les anciennes versions (1.09x). Avec l'ombrage grandement amélioré, cette option n'est plus nécessaire.

------

## Version 1.092 (Sortie : 03/05/2025)

### Améliorations et Nouvelles Fonctionnalités :

1.  **Historique Annuler/Rétablir Persistant :**
    *   L'historique Annuler/Rétablir est désormais enregistré avec votre projet pour une prise en charge de session persistante.

2.  **Lignes et Flèches en Pointillés Personnalisables :**
    *   Configurez les motifs de lignes pointillées et les styles de flèches sur les brins pour des visuels plus clairs.

3.  **Visuels des Points de Contrôle Améliorés :**
    *   Poignées plus grandes et mise en évidence améliorée pour une manipulation plus précise des points de contrôle.

4.  **Options d'Extension de Masque :**
    *   Affinez le comportement d'extension de masque avec des paramètres de contrôle supplémentaires.

5.  **Algorithme d'Ombrage Amélioré :**
    *   Produit des effets d'ombre plus lisses et plus naturels sur les brins.

6.  **Panneau des Calques Amélioré :**
    *   Ajout du réordonnancement par glisser-déposer des calques et de bascules rapides de visibilité dans le panneau.

------

## Version 1.091 (Sortie : 10/04/2025)

### Améliorations et Nouvelles Fonctionnalités :

1.  **Fonctionnalité Annuler/Rétablir :**
    *   Annulez et rétablissez facilement vos actions à l'aide des boutons dédiés.

2.  **Onglet Historique :**
    *   Ajout d'un onglet "Historique" dans la boîte de dialogue Paramètres pour visualiser et charger les sessions d'actions passées.

3.  **Corrections de Bugs :**
    *   Amélioration du dessin visuel des brins et des points de contrôle en mode déplacement.
    *   Correction des problèmes de dessin lors de la connexion d'un brin attaché au point de départ d'un brin principal.

4.  **Support des Langues :**
    *   Ajout de la prise en charge des langues suivantes : Italien, Espagnol, Portugais et Hébreu.

------

## Version 1.090 (Sortie : 16/03/2025)

### Améliorations et Nouvelles Fonctionnalités :

1. **Amélioration de l'Interface Utilisateur :**
   - Interface améliorée pour les modes de déplacement et d'attachement
   - Calcul plus rapide lors de la manipulation de nombreux brins

2. **Corrections de Bugs :**
   - Correction de divers bugs dans la fenêtre principale
   - Correction de la connexion des brins qui avaient perdu des informations

3. **Nouvelle Fonctionnalité :**
   - Ajout d'une option d'ombrage pour une meilleure apparence visuelle

Ces mises à jour se concentrent sur les améliorations de performance et les améliorations visuelles pour offrir une expérience de conception plus fluide et efficace.

------

## Version 1.081 (Sortie : 28/01/2025)

### Améliorations et Nouvelles Fonctionnalités :

1. **Améliorations Sauvegarde/Chargement :**
   - Maintien de l'ordre correct des calques lors du chargement JSON
   - Gestion plus fiable des fichiers de projet

2. **Édition des Masques :**
   - Meilleure gestion de la rotation basée sur le centre du groupe
   - Manipulation améliorée des masques avec groupes

3. **Autres Améliorations :**
   - Visualisation du contour de cercle transparent lors du clic droit
   - Meilleur rendu des polices dans les paramètres
   - Mise à jour de la visualisation des points d'attache lors de la suppression

------

## Version 1.080 (Sortie : 16/01/2025)

### Améliorations :

1. **Mode Déplacement et Attachement Amélioré :**
   - Fonctionnalité de déplacement et d'attachement plus intuitive et conviviale
   - Indicateurs visuels plus clairs pour les actions disponibles
   - Meilleure orientation de l'utilisateur pour la manipulation des brins

2. **Corrections de la Gestion des Groupes :**
   - Résolution des problèmes d'attachement survenant après la création de groupes
   - Correction des problèmes d'attachement des brins lors de l'utilisation du dialogue d'angle des brins

3. **Amélioration de l'Interface Utilisateur :**
   - Amélioration des couleurs et du style des boutons dans la fenêtre principale
   - Meilleure cohérence visuelle dans toute l'application
   - Éléments d'interface utilisateur améliorés pour plus de clarté

4. **Améliorations de la Sauvegarde/Chargement :**
   - Chargement amélioré des calques pour maintenir l'ordre de création correct depuis les sauvegardes JSON
   - Gestion des fichiers de projet plus fiable et cohérente

5. **Améliorations de l'Édition des Masques :**
   - Amélioration du comportement d'édition des masques lors du travail avec des groupes
   - Meilleure gestion de la rotation des masques édités basée sur le centre du groupe
   - Amélioration globale de la manipulation des masques (en développement mais fonctionnel)

Ces mises à jour se concentrent sur l'amélioration de l'expérience utilisateur en rendant l'interface plus intuitive et en corrigeant les problèmes clés de fonctionnalité avec les groupes et les attachements.

------

## Version 1.073 (Sortie : 07/11/2024)

### Améliorations :

1. **Gestion des Fichiers JSON :**
   - Correction des bugs de chargement et de sauvegarde des fichiers JSON
   - Gestion plus fiable des fichiers de projet

2. **Amélioration du Panneau de Calques :**
   - Correction de la suppression des calques dans le panneau des calques
   - Amélioration de la stabilité de la gestion des calques

------

## Version 1.072 (Sortie : 05/11/2024)

### Améliorations :

1. **Gestion des Groupes Améliorée :**
   - Les groupes se mettent à jour correctement lors de l'attachement de nouveaux brins
   - Assure des mouvements, rotations et ajustements d'angles appropriés pour les éléments groupés

2. **Fonctionnalité de Masque Améliorée :**
   - Les masques édités mettent à jour correctement leur position lors du déplacement des brins associés
   - Amélioration de la visualisation des brins attachés avec des demi-cercles correctement masqués

------

## Version 1.071 (Sortie : 27/10/2024)

### Nouvelles Fonctionnalités :

1. **Création de Masques Améliorée :**
   - Meilleur retour visuel pendant la création de masques
   - La sélection du premier brin est maintenant mise en évidence en rouge pour plus de clarté
   - Clic droit sur les calques masqués pour éditer ou réinitialiser l'intersection du masque

2. **Visualisation Améliorée des Brins Attachés :**
   - Meilleure implémentation des cercles des brins attachés
   - Les demi-cercles sont maintenant correctement masqués lors de l'intersection avec d'autres brins

Ces mises à jour améliorent le flux de travail du masquage et la qualité visuelle des brins attachés, rendant le processus de design plus intuitif et visuellement précis.

------

## Version 1.070 (Sortie : 25/10/2024)

### Nouvelles Fonctionnalités Majeures :

1. **Implémentation Complète des Courbes de Bézier :**
   - Amélioration révolutionnaire dans la manipulation et le contrôle des brins
   - Création et édition des brins plus fluide et précise
   - Qualité visuelle améliorée pour tous les brins
   - Comportement des brins plus naturel et fluide

2. **Système de Sauvegarde/Chargement Amélioré :**
   - Nouveau système complet de sauvegarde/chargement incluant les données de groupe
   - Persistance et fiabilité des projets améliorées
   - Meilleure gestion des designs complexes

Cette version représente une avancée significative dans les capacités d'OpenStrand Studio, particulièrement avec l'implémentation des courbes de Bézier. Les utilisateurs remarqueront immédiatement un contrôle amélioré et une apparence plus fluide de tous les brins, rendant le processus de design plus intuitif et professionnel.

------

## Version 1.064 (Sortie : 07/10/2024)

### Nouvelles Fonctionnalités et Améliorations :

1. **Amélioration des Couleurs de Groupe :**
   - Lors du changement de thème, les couleurs des groupes apparaissent maintenant correctement.

2. **Amélioration du Chargement de Fichiers JSON :**
   - Lors du chargement d'un fichier JSON, l'ordre d'importation des couches est désormais correct, y compris pour les couches masquées.

Ces mises à jour améliorent l'expérience visuelle lors du changement de thème et assurent une meilleure précision lors du chargement de projets.

------

## Version 1.063 (Sortie : 10/01/2025)

### Nouvelles Fonctionnalités :

1. **Bouton de Rafraîchissement pour le Panneau de Calques :**
   - Ajout d'un bouton de rafraîchissement pour aligner les calques en bas du panneau de calques.

2. **Suppression Automatique des Groupes :**
   - Lors de l'attachement d'un nouveau brin lié à un brin attaché d'un groupe, le groupe est automatiquement supprimé pour éviter des problèmes.

3. **Mise à Jour de la Fonctionnalité de Sauvegarde :**
   - La sauvegarde exclut désormais les groupes pour résoudre les problèmes précédents.

4. **Améliorations des Paramètres de Thème :**
   - Après avoir défini un nouveau thème, veuillez rouvrir l'application pour vous assurer que le thème est correctement appliqué à la fenêtre des groupes.

5. **Tutoriels Vidéo Inclus :**
   - Ajout de tutoriels vidéo pour une meilleure orientation des utilisateurs.

6. **Section À Propos Ajoutée :**
   - Ajout de la section "À propos d'Open Strand" dans les paramètres pour plus d'informations sur l'application.

### Note Importante :
- Il est recommandé de fermer l'application lorsque les paramètres de thème sont changés pour s'assurer que les effets de thème s'appliquent également au panneau de groupes.

------

## Version 1.062 (Sortie : 25/09/2024)

### Nouvelles Fonctionnalités :

1. **Paramètres Utilisateur :**
   - **Préférences Persistantes :** Les préférences utilisateur sont désormais enregistrées automatiquement, garantissant que vos paramètres restent cohérents à chaque ouverture de l'application. Cette amélioration élimine le besoin de reconfigurer vos préférences à chaque session, offrant une expérience utilisateur plus fluide et personnalisée.

2. **Gestion des Groupes :**
   - **Création Correcte des Groupes :** Les groupes sont désormais créés correctement, permettant une organisation et une gestion efficaces de plusieurs brins au sein de votre design.
   - **Ajout de Brins aux Groupes :** Lors de l'ajout de nouveaux brins à un groupe existant, veuillez vous assurer de supprimer et recréer le groupe. Cela garantit que tous les brins sont correctement intégrés et que la fonctionnalité du groupe reste intacte. Cela sera corrigé dans les versions ultérieures pour fonctionner automatiquement ; pour l'instant, vous devrez supprimer et recréer le groupe vous-même.

------

## Version 1.061 (Sortie : 23/09/2024)

### Nouvelles Fonctionnalités :

1. Dialogue de Paramètres :
   - Introduction d'un nouveau dialogue de paramètres avec les options suivantes :
     - Personnalisation du thème : Les utilisateurs peuvent maintenant changer le thème de couleur des fenêtres de l'application.
     - Sélection de la langue : Ajout du support pour l'interface en langue française.

2. Fonctionnalités à Venir :
   - Un tutoriel complet pour les débutants est prévu pour être inclus dans le dialogue des paramètres dans la prochaine version.

------

## Version 1.06 (Sortie : 20/09/2024)

### Fonctionnalités Corrigées :

1. Correction des problèmes de groupe.
2. La sauvegarde et le chargement prennent maintenant en compte les groupes.
3. Les masques sont mieux dessinés.

------

## Version 1.05 (Sortie : 12/09/2024)

Fonctionnalités Corrigées :

1. Les calques de masquage prennent maintenant en compte le cercle des brins attachés.
2. Typographie améliorée pour les boutons de superposition du canevas.
3. L'ajustement d'angle désactive maintenant les brins qui ne peuvent pas avoir de nouveaux brins attachés, simplifiant le processus.
4. Meilleure fonctionnalité globale pour l'ajustement d'angle, améliorant l'expérience utilisateur et la précision.

------

## Version 1.04 (Sortie : 01/09/2024)

Nouvelles Fonctionnalités :

1. Fonction de Groupe : Créez et gérez des groupes de brins.
2. Panneau de Groupe : Organisez et modifiez facilement les groupes.
3. Opérations de Groupe : Déplacez, faites pivoter ou redimensionnez des groupes entiers en une seule fois.
4. Propriétés de Groupe : Appliquez des changements à tous les brins d'un groupe simultanément.

------
**FONCTIONNALITÉ MISE EN AVANT :**

> **Fonctionnalité de Groupe : Gérez efficacement des designs complexes en groupant et manipulant plusieurs brins comme une seule unité**

------

## Version 1.03 (Sortie : 25/08/2024)

Nouvelles Fonctionnalités :

1. Bouton de Sauvegarde d'Image : Exportez les designs sous forme de fichiers image.
2. Bouton de Mode Masque : Accès rapide à la fonctionnalité de masquage.
3. Bouton de Sélection de Brin : Outil de sélection de brin amélioré.
4. Mise à jour de l'Ajustement d'Angle : Les brins se désélectionnent automatiquement après l'ajustement de l'angle.

------
**FONCTIONNALITÉ MISE EN AVANT :**

> **Projets Exemples : Téléchargez et chargez des projets exemples à partir du dossier fourni pour explorer différentes techniques et possibilités de design**

------

## Version 1.02 (Sortie : 18/08/2024)

Nous sommes ravis d'annoncer de nouvelles améliorations et fonctionnalités dans cette mise à jour :

### Améliorations et Nouvelles Fonctionnalités :

1. Amélioration de l'Option de Suppression :
   - Correction des problèmes avec la fonctionnalité de suppression
   - Suppression de brins plus fiable et cohérente

2. Mode d'Ajustement d'Angle :
   - Nouveau mode pour des ajustements précis des angles des brins
   - Affinez facilement les angles de vos designs

3. Fonctionnalité de Sauvegarde et de Chargement :
   - Vous pouvez maintenant sauvegarder vos projets et les charger plus tard
   - Continuez votre travail sans interruption entre les sessions

### Comment utiliser :

- Mode d'Ajustement d'Angle : Sélectionnez un brin et entrez dans ce mode pour ajuster son angle
- Sauvegarder : Cliquez sur le bouton 'Sauvegarder' pour stocker votre projet actuel
- Charger : Utilisez le bouton 'Charger' pour ouvrir un projet précédemment sauvegardé

Ces mises à jour visent à fournir une expérience de design plus fluide et flexible. L'option de suppression améliorée, les nouvelles capacités d'ajustement d'angle et les fonctionnalités de persistance de projet devraient améliorer significativement votre flux de travail dans OpenStrand Studio.

Profitez de la création avec OpenStrand Studio !

------

## Version 1.01 (Sortie : 11/08/2024)

Nous sommes ravis d'introduire de nouvelles fonctionnalités pour améliorer votre expérience de design :

### Nouvelles Fonctionnalités :

1. Bouton de Verrouillage :
   - Empêche le mouvement accidentel des brins
   - Utile pour sécuriser des parties de votre design pendant que vous travaillez sur d'autres
   - Basculez entre verrouillage/déverrouillage pour les brins individuels

2. Bouton de Suppression (Bêta) :
   - Permet la suppression de brins spécifiques
   - Fonctionne uniquement sur les brins qui n'ont pas deux brins attachés
   - Pour les brins principaux (x_1), il supprime toute la branche (tous les brins attachés)

### Comment utiliser :

- Bouton de Verrouillage : Cliquez pour basculer entre verrouillage/déverrouillage sur les brins sélectionnés
- Bouton de Suppression : Sélectionnez un brin et cliquez sur supprimer. Rappelez-vous :
  - Fonctionne uniquement sur les brins avec 0 ou 1 brin attaché
  - Utilisez avec précaution sur les brins principaux car cela supprimera tous les brins connectés

Note : La fonction de suppression est en version bêta.

------
