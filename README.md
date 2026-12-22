<h1 align="center">AULA F75 Max for Omarchy</h1>

<p align="center"><b>Your keyboard, in the colours of your desktop.</b></p>

<p align="center"><img src="docs/hero.webp" width="880" alt="The keyboard changing from one look to the next: Sunset, Ocean, Aurora, Candy, Spectrum"></p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#first-steps">First steps</a> ·
  <a href="#cable-or-dongle">Cable or dongle</a> ·
  <a href="#command-line">Command line</a> ·
  <a href="#when-something-is-wrong">Help</a>
</p>

Pick a look from the bar, paint your own, or let the keys follow your [Omarchy](https://omarchy.org) theme. It replaces the vendor app, works over the USB cable and the 2.4 GHz dongle, and leaves nothing running once your keys are lit.

> [!IMPORTANT]
> For the **F75 Max** only. The plain F75 and other AULA keyboards speak a different language.

## Install

```bash
git clone https://github.com/beyondDREADFUL/aula-f75-max-omarchy
cd aula-f75-max-omarchy
./install.sh
```

It asks for your password once. Then **log out and back in**, and click the new keyboard icon in the bar.

<details>
<summary>What it needs, updating and uninstalling</summary>

**Needs:** Omarchy (tested on 4.6), Python 3.11 or newer, and `jq`. Two extras are optional: `cava` for the music bars and `python-pillow` for pictures on the LCD.

**Update:** `git pull`, then `./install.sh` again. Your looks and settings stay.

**Uninstall:** `./uninstall.sh`, then `omarchy restart shell`. Your looks and settings stay unless you add `--purge`.

**See it first:** `./install.sh --dry-run` prints every command and runs none. sudo is for a udev rule, a systemd unit and a group called `aula`, which let you use the keyboard without root. [What goes where](docs/HANDBOOK.md#121-what-goes-where)

</details>

## It follows your theme

Change the theme and the keys change with it. This is one look, *Layers*, on six themes:

<p align="center"><img src="docs/themes.webp" width="880" alt="The look Layers on Tokyo Night, Gruvbox, Catppuccin, Retro 82, Everforest and Hackerman"></p>

## Make it yours

Start from one of twelve looks, or paint single keys, groups and fades and save them under a name. Point at anything to see it on the drawn keyboard before your keys change.

<p align="center"><img src="docs/panel.webp" width="880" alt="The panel: choosing a look on the left, painting keys on the right"></p>

## Set it in motion

All the keyboard's own effects, in one colour or in rainbow, and bars that move to whatever you're playing.

<p align="center"><img src="docs/motions.webp" width="880" alt="Four motions: Rolling, Falling, Ripples and the music bars"></p>

## First steps

| On the bar icon | It does |
|---|---|
| **Click** | Opens the panel |
| **Scroll** | Brighter or dimmer |
| **Right-click** | Back to the theme's colour |

In the panel, use the mouse, or the arrows and Enter. A look stays until you choose another.

Want a key for it? Add a line like this to `~/.config/hypr/bindings.lua`:

```lua
o.bind("SUPER + SHIFT + K", "Next keyboard look", "omarchy-shell beyond.aula-f75 nextLook")
```

[Everything the panel can do](docs/WIDGET.md)

## Cable or dongle

Looks, effects, painting, remaps and macros work on both. The rest depends on the connection:

| | USB cable | 2.4 GHz dongle |
|---|:---:|:---:|
| Animated change between looks | ✓ | |
| Music bars | ✓ | |
| Clock and pictures on the LCD | ✓ | |
| Remaps on the Fn layer | ✓ | |
| Battery level | | ✓ |
| Reset the keyboard | | ✓ |

## Command line

`f75ctl` does everything the panel does, and more:

```bash
f75ctl theme look sunset             # show a look
f75ctl remap capslock=esc            # remap a key
f75ctl gif cat.gif                   # a picture or animation on the LCD
f75ctl battery
```

[All commands](docs/COMMANDS.md)

## When something is wrong

| You see | Try |
|---|---|
| `permission denied` | Log out and back in once after installing. |
| `keyboard not found` | Use a USB cable that carries data, or switch the keyboard to 2.4G. |
| "keyboard busy" | Turn the music bars off, or stop the other `f75ctl` command. |
| The keys don't follow the theme | Choose a look under **Changes with the theme**. Still nothing? Look in `~/.local/state/omarchy/aula-f75/theme.log`. |
| Colours set with the Fn keys disappear | The keyboard doesn't report them, so the next change replaces them. Set them in the panel. |

[More help](docs/HANDBOOK.md#13-troubleshooting)

## Go deeper

[Panel](docs/WIDGET.md) · [Commands and settings](docs/COMMANDS.md) · [How it works, and the keyboard's protocol](docs/HANDBOOK.md) · [Changes](CHANGELOG.md) · [MIT license](LICENSE)

<sub>The keyboards on this page are drawn, not photographed. Their colours and movements come from the plugin's own code.</sub>
