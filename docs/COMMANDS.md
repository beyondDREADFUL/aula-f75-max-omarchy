# Commands and settings

## Looks and the theme

```bash
f75ctl theme looks                            # the looks; * marks the current one
f75ctl theme look sunset                      # show one, and keep it
f75ctl theme save-look "My desk"              # save what the keys show now
f75ctl theme apply --color '#FF0000'          # a colour until the next theme change
f75ctl theme reset                            # back to the theme's colour
f75ctl theme status                           # the theme, its colour and the keyboard's state
```

The main colour is the theme's accent; the second, third and soft ones are picked from the rest of
its palette to go with it. Strong accents are used as they are, muted ones get more saturation, and
grey or pale ones become a soft white.

**Another colour for a theme:** add it under `[theme_overrides]` in
`~/.config/omarchy/aula-f75/config.toml`. [config.example.toml](../config.example.toml) lists the
bundled themes and every setting, such as showing the accent as an effect
(`[lighting] effect = "breath"`) or syncing the LCD clock.

## Light

```bash
f75ctl light breath -c 00ffff                 # any effect and colour; -b brightness, -s speed
f75ctl demo                                   # step through all the effects
f75ctl keycolors esc=ff0000 w=00ff00 --default 202020   # until the next theme change
f75ctl music --background 202020              # music bars (cable, needs cava); Ctrl+C stops
```

## Keys

```bash
f75ctl remap capslock=esc f1=a,b,c f2=ctrl+c  # remaps and macros
f75ctl reset-keymap                           # the default keys again
f75ctl keys                                   # the key names
```

Each `remap` or `macro` command **replaces the whole layer**, so give all of a layer's remaps and
macros in one command.

## LCD and keyboard

```bash
f75ctl gif cat.gif                            # picture or animation (cable, needs python-pillow)
f75ctl clock                                  # set the LCD clock (cable)
f75ctl settings --sleep 5 --debounce 3        # sleep after 1, 5 or 30 min, or never; debounce 1-5
f75ctl battery                                # dongle only
f75ctl reset-keyboard --yes                   # clear the remaps (dongle only)
f75ctl factory-reset --yes                    # clear everything (dongle only)
```

`f75ctl --dry-run ...` prints what would be sent and sends nothing. Every option is in
[HANDBOOK.md](HANDBOOK.md) §11. Commands for key bindings are in [WIDGET.md](WIDGET.md#keys).
