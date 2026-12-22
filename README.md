# AULA F75 Max for Omarchy

Your **AULA F75 Max** in the colours of your [Omarchy](https://omarchy.org) theme, or painted key by key, and everything the vendor app does works on Linux, over the USB cable or the 2.4 GHz dongle.

<img src="docs/widget.png" alt="The bar widget panel: the gallery of looks, and a fade being changed" width="860">

> **AULA F75 Max only** (cable `0c45:800a`, dongle `05ac:024f`). Other AULA keyboards, the plain F75 included, use different protocols.

## Features

- **Looks.** A colour for every key: all in one, by groups of keys, fading across the board, or painted by hand. Pick one of the twelve that come with it, or make and save your own.
- **Your theme on the keys.** Looks made of theme colours change with the theme, at every theme change, login and plug-in, adjusted to look right on the LEDs. Looks in your own colours stay as they are.
- **A bar widget.** A picture of your keyboard as it is lit, the looks, a colour picker you paint with, brightness, the firmware's effects and the music visualiser, in one panel. Point at a look or an effect to see it play before the keys change.
- **Music visualiser.** Spectrum bars from your system sound, in the bar colour and background you pick.
- **`f75ctl`**, a command line for the rest: per-key colours, key remaps and macros, the LCD clock and images, sleep and debounce, resets and the battery level.
- **Nothing runs while idle.** No daemon and no polling: the keyboard keeps its colour, and a theme change costs about 0.1 s of CPU.

## Install

You need:
- an AULA F75 Max and Omarchy (tested on Omarchy 4.6; on 4.0.6 only the panel's contents have been, not the whole widget)
- `/usr/bin/python3` 3.11 or newer, and `jq` for `install.sh` to enable the widget
- optionally [`cava`](https://github.com/karlstav/cava) for the music visualiser and `python-pillow` for LCD images (`install.sh` says which are missing)

```bash
git clone https://github.com/beyondDREADFUL/aula-f75-max-omarchy
cd aula-f75-max-omarchy
./install.sh
```

`install.sh` asks for sudo once, to add a udev rule, a systemd one-shot unit and an `aula` group. The first time, it also enables the bar widget and restarts the shell, if `omarchy` and `jq` are installed; later only when the widget has changed. `./install.sh --dry-run` prints every command without running any of them.

Log out and back in once so the `aula` group applies. The keyboard then follows your theme. To apply it right away:

```bash
f75ctl theme apply
```

**Updating:** `git pull` and run `./install.sh` again. Your config and state are kept.

**Uninstalling:** `./uninstall.sh` removes everything except your config, saved state and the backup Omarchy makes of the widget; `--purge` removes those too, and `--dry-run` shows what it would do. The `aula` group stays (`sudo groupdel aula` removes it). Run `omarchy restart shell` afterwards to drop the widget.

## The widget

A keyboard icon in the bar: **left-click** opens the panel, **right-click** returns the keys to the theme's colour, and **scrolling** changes the brightness. The icon dims when no keyboard is connected; **Hide when disconnected** in Setup › Plugins removes it instead.

| Part | What it does |
|---|---|
| Top | what the keys show, the connection and, over 2.4G, the battery; the keyboard drawn as it is lit. Click it to change the look |
| Looks | the looks that change with the theme, the ones that are the same on every theme, and yours |
| Motion | the firmware's effects, their speed and the rainbow, and how one still look turns into the next over the cable (by itself the way the new look runs: Sunset from the top, Candy from the middle). An effect shows only one colour; the look comes back with **Still** |
| Music | the visualiser switch (USB cable only), the bars and what shows behind them |
| **Change this look** | paint single keys, groups or the whole keyboard, or fade between colours, with the theme's colours, fixed ones, or any colour from the field or as a hex code. Save it under a name to keep it |

A look stays until you choose another. Every choice applies at once. While you paint, **Undo** goes back a step and **Cancel** goes back to where you started; closing the panel keeps your work as "not saved".

With the panel open: arrows and Enter pick a look, Tab changes section, `+` and `-` set the brightness, `e` changes the look, `u` undoes, `m` turns music on or off, Esc goes back.

To bind keys, for example with `bindd` in `~/.config/hypr/bindings.conf`:

```bash
omarchy-shell beyond.aula-f75 toggle     # open or close the panel
omarchy-shell beyond.aula-f75 nextLook   # or previousLook, or look sunset
omarchy-shell beyond.aula-f75 brighter   # or dimmer, or brightness 3
omarchy-shell beyond.aula-f75 music      # music on or off
omarchy-shell beyond.aula-f75 reset      # back to the theme's colour
```

More in [docs/WIDGET.md](docs/WIDGET.md).

## The theme colours

The main colour is the theme's accent; the second, third and soft ones are picked from the rest of its palette to go with it. Saturated accents are used as they are, muted ones get more saturation, and grey or pale ones become a soft white. To choose the main colour for a theme yourself, add it under `[theme_overrides]` in `~/.config/omarchy/aula-f75/config.toml`. [config.example.toml](config.example.toml) lists the bundled themes and every setting, such as showing the accent as an effect (`[lighting] effect = "breath"`) or syncing the LCD clock.

```bash
f75ctl theme status                           # the theme, its colour and the keyboard's state
f75ctl theme looks                            # the looks; `look sunset` shows one
f75ctl theme save-look "My desk"              # save what the keys show now
f75ctl theme apply --color '#FF0000'          # a colour until the next theme change
f75ctl theme reset                            # back to the theme's colour
```

## Command line

```bash
# lighting
f75ctl light breath -c 00ffff                 # any effect and colour; -b brightness, -s speed
f75ctl demo                                   # step through all 19 effects
f75ctl keycolors esc=ff0000 w=00ff00 --default 202020   # until the next theme change

# keys
f75ctl remap capslock=esc f1=a,b,c f2=ctrl+c  # remaps and macros, one layer per command
f75ctl reset-keymap

# LCD and music
f75ctl gif cat.gif                            # LCD image or animation (needs pillow)
f75ctl music --background 202020              # spectrum bars; Ctrl+C returns to the theme

# keyboard
f75ctl settings --sleep 5 --debounce 3        # sleep after 1, 5 or 30 min (or never); debounce 1-5
f75ctl battery                                # 2.4 GHz only
f75ctl reset-keyboard --yes                   # clear the remaps (factory-reset: everything); 2.4 GHz
```

`f75ctl --dry-run ...` prints the packets instead of sending them. Each `remap` or `macro` command replaces the whole layer, so give a layer's remaps and macros in one command. `f75ctl keys` lists the key names.

### Cable or dongle

| Feature | USB cable | 2.4 GHz dongle |
|---|---|---|
| Looks, effects, brightness | yes | yes |
| Animated change from one look to the next | yes | no |
| Per-key colours | yes | yes |
| Remaps and macros, base layer | yes | yes |
| Fn layer | yes | no |
| LCD clock and images | yes | no |
| Music visualiser | yes | no |
| Sleep and debounce (`settings`) | yes | yes |
| Battery level, `reset-keyboard`, `factory-reset` | no | yes |

Changes made with the keyboard's own Fn keys (colour, effect, speed) don't show in the widget, and the next theme change replaces them: the keyboard doesn't report them. A brightness set with the Fn keys is read back over the cable while the keys are still.

## Troubleshooting

| Symptom | Check |
|---|---|
| The keyboard doesn't follow the theme | `tail ~/.local/state/omarchy/aula-f75/theme.log`; `result=deferred` means music or `f75ctl` held the keyboard |
| The widget says "keyboard busy" | music or another `f75ctl` command is using the keyboard; stop it and try again |
| `keyboard not found` | `lsusb \| grep -iE '0c45:800a\|05ac:024f'`; the USB cable must carry data |
| `permission denied` | `id \| grep aula`; log out and back in after installing |

More in [docs/HANDBOOK.md](docs/HANDBOOK.md) §13.

## How it works

Theme changes and logins run an Omarchy hook; plugging in the cable or the dongle starts a one-shot systemd unit from udev. Each runs one apply, and every program takes the same lock on the keyboard, so they never interleave packets. The protocol, how each part was verified and the design are in [docs/HANDBOOK.md](docs/HANDBOOK.md).

| Path | Installs to | Purpose |
|---|---|---|
| `aula_f75/` | `~/.local/share/aula-f75` | The protocol library (Python standard library only) |
| `theme/` | `~/.local/share/aula-f75` | `f75ctl theme`: the looks, the theme's colours, and setting the keyboard |
| `bin/f75ctl` | `~/.local/bin` | The command line |
| `bin/f75ctl-theme-queue` | `~/.local/bin` | Debounced dispatch, so switching themes never waits on the keyboard |
| `hooks/aula-f75.sh` | `~/.config/omarchy/hooks/{theme-set.d,post-boot.d}` | Runs the queue on a theme change and at login |
| `system/` | `/etc/udev/rules.d`, `/etc/systemd/system` | Access to the keyboard, and an apply on plug and unplug |
| `config.example.toml` | `~/.config/omarchy/aula-f75/config.toml` | Settings; never overwritten |
| `manifest.json`, `AulaF75.qml`, `ui/`, `bin/aula-f75` | `~/.config/omarchy/plugins/beyond.aula-f75` | The bar widget |

**Resources:** nothing runs in everyday use. A theme change, login or plug-in costs about 0.1 s of CPU and is done in about 1.5 s with the animation, 0.6 s without. The music visualiser with cava uses about 4 % of one CPU core while it plays.

**Security:**
- The udev rule opens only the keyboard's command and LCD interfaces, to the `aula` group and the logged-in user. The dongle must also report its product name, because its USB id belongs to Apple.
- The systemd unit runs as you, sandboxed: read-only home except its state folder, hidraw devices only, no new privileges.
- The keyboard lock and state live in a private folder in your home.
- Anyone in the `aula` group can send commands to the keyboard, so keep the group to yourself.

**Tests:** `python3 -m unittest discover tests` covers the packet builders against bytes verified on the keyboard, the looks, the colour choice and calibration, the controller, the widget's helper, and the panel by clicking through it off screen. `dev/render` draws the panel to a picture without a running shell. `f75ctl theme apply --verify` checks the keys on the hardware.

<details>
<summary>Upgrading from older versions</summary>

**From version 2:** run `./install.sh` again. A colour you kept with **Keep when the theme changes** becomes your look; the effect, speed and brightness stay.

**From the `omarchy-keyboard-accent` names** (before 2026-10-24): run `./install.sh` again. It moves your config and state to `~/.config/omarchy/aula-f75` and `~/.local/state/omarchy/aula-f75`, keeps the widget in its place in the bar under its new id `beyond.aula-f75`, and removes the old commands, hooks, plugin and service. `omarchy-keyboard-accent ...` is now `f75ctl theme ...`; keybindings that call `omarchy-shell beyond.keyboard-accent ...` need the new id.

**From v1:** run `./install.sh` again; it installs its libraries to `~/.local/share/aula-f75`. Your `config.toml` keeps working; `underglow_correction`, `match_direct_zone` and `wireless_color_order` are ignored now. Colours from `[theme_overrides]` are unchanged; accents without an override can look slightly different, because v1 lowered green and blue to correct an underglow the keyboard doesn't have ([docs/HANDBOOK.md](docs/HANDBOOK.md) §14).

</details>

## License

MIT, see [LICENSE](LICENSE). The history of changes is in [CHANGELOG.md](CHANGELOG.md).
