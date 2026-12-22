# The bar widget

A keyboard icon in the bar, and a panel that shows the keyboard as it is lit.

- **Left-click** opens the panel, **right-click** returns the keys to the theme's colour, and the
  **wheel** changes the brightness one step per notch. The tooltip names what the keys show, the
  brightness and the connection. While music plays, right-click and the wheel change nothing.
- The icon dims when no keyboard is connected. With **Hide when disconnected** (Setup › Plugins,
  `hideWhenDisconnected`) it leaves the bar instead.

## Looks

A *look* says how colour is spread over the 80 keys: one colour, a colour for each group of keys,
or a fade across the board, each with keys painted on top. Its colours are your own, or the
theme's (main, second, third, soft, dim). A look made of theme colours changes with the theme; your
own colours stay.

**A look stays until you choose another**, through theme changes, logins and unplugging.

| In the panel | What it does |
|---|---|
| Changes with the theme | Theme, Two-tone, Layers, Theme fade, Focus, Arena |
| Same on every theme | White, Sunset, Ocean, Aurora, Candy, Spectrum |
| Yours | the looks you saved, with the motion they were saved with, and "Not saved" while the keys show something you haven't kept. The pencil and the bin on a selected look rename and delete it |

### Changing a look

**Change this look**, `e` or a click on the drawn keyboard starts from what the keys show. Pick a
colour and:

- **Single keys**: click or drag over keys; the eraser gives them back what is underneath.
- **Groups**: click a group on the keyboard or by name.
- **Whole keyboard**: one colour for all.
- **Fade**: two to five colours, and a direction.

The colours are the theme's, ten fixed ones, or any from the colour field or typed as a hex code.
Every step shows on the keys at once. **Undo** takes back a step, **Cancel** all of them.
**Save to yours** keeps the look under a name; an existing name is replaced. Esc, or closing the
panel, keeps the work as "Not saved".

## Previews

Point at a look, a motion, a way to change or a kind of bars, and the drawn keyboard plays it. The
arrows do it in the gallery. The keys change only when you click. Motions are drawn from recordings
of the keyboard; the ones that react to typing get made-up key presses, and the music bars move by
themselves rather than to your sound. With reduced motion on, previews are still pictures.

## Motion

The firmware's own effects, their speed, and its rainbow. An effect can show only one colour, so
the keys take the look's main colour; **Still** brings the look back. For still looks over the
cable, "Going from one look to the next" picks how the keys change: like the look (a fade that runs
down comes in from the top, one that runs out comes from the middle), a fade, a burst, or at once. Small edits are never animated, because the animation begins with a short dark moment
([HANDBOOK.md](HANDBOOK.md) §4.4).

## Music

Bars that follow the system sound (needs the USB cable and `cava`). Pick the bars and what shows
behind them; while music plays, the rest is locked. The look comes back when it stops.

## Keys

| Key | In the panel |
|---|---|
| arrows, Enter | pick a look |
| Tab | next section |
| `+` `-` | brightness |
| `e`, `u` | change this look, undo |
| `m` | music on or off |
| Esc | back, then close |

For your own key bindings:

```bash
omarchy-shell beyond.aula-f75 toggle        # open or close the panel (also open, close)
omarchy-shell beyond.aula-f75 look sunset   # any look's id; `f75ctl theme looks` lists them
omarchy-shell beyond.aula-f75 nextLook      # or previousLook
omarchy-shell beyond.aula-f75 brighter      # or dimmer, or brightness 3
omarchy-shell beyond.aula-f75 music         # music on or off
omarchy-shell beyond.aula-f75 reset         # back to the theme's colour
```

## How it stays current

No polling. The widget asks its helper for the status when it loads, when the panel opens and
after each action, and watches two files in `~/.local/state/omarchy/aula-f75`: `state.json`,
rewritten by every change to the keyboard, and `devices`, rewritten on every plug and unplug. So
the copies on other monitors, and changes made with `f75ctl`, show too. The battery is read only
when the panel opens over 2.4G.

It shows what was last sent, not changes made with the keyboard's own Fn keys: the keyboard
doesn't report them (HANDBOOK.md §5.3). A brightness set with Fn+Up/Down shows after the next
apply over the cable.

## Files

- `AulaF75.qml`: the bar icon, the commands and the window.
- `ui/LooksPanel.qml`: the panel, given a status and asking for commands; the other files in `ui/`
  are its parts. `ui/Looks.js` draws looks before the keyboard has answered, in the same way as
  `theme/looks.py`; `tests/test_panel.py` compares the two.
- `bin/aula-f75`, `theme/widget.py`: the helper. Every command prints one line of JSON: the full
  status, or `{"ok": false, "error": ...}`. `theme/widget.py` lists the commands.
- `dev/render ui/LooksPanel.qml out.png --set status=@FILE.json`: draws the panel off screen from
  a saved `bin/aula-f75 status`.
