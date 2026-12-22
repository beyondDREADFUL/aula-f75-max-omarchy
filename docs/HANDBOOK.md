# AULA F75 Max on Omarchy: handbook

How the keyboard is controlled, what is known about its protocol and how sure we are,
and how the accent controller and `f75ctl` use it.

- Keyboard: AULA F75 Max, wired `0c45:800a` and 2.4 GHz dongle `05ac:024f`
- Platform: Omarchy on Arch (Hyprland), Linux hidraw
- Last verified: 2026-10-27, cable and dongle, on the reference keyboard (settings, resets,
  Right Alt and the rainbow flag on 2026-10-26; the audit fixes on 2026-10-27)

Every protocol statement is marked by how it was established:

| Mark | Meaning |
|---|---|
| **seen** | checked by eye on the keyboard |
| **read** | read back from the keyboard (LED table, acks, battery) |
| **sent** | the keyboard accepted it (ack) but the effect was not looked at |
| **assumed** | not checked; treat as a hypothesis |

Measurements come from one keyboard. Other units or firmware may differ, especially in
calibration (§5) and timing (§3.4).

---

## 1. Overview

```
theme change ──> hooks/theme-set.d ──┐
login        ──> hooks/post-boot.d ──┼─> f75ctl-theme-queue (debounce)
plug/unplug  ──> udev ─> systemd ────┘            │
                                                  ▼
bar widget ──> bin/aula-f75 ──> the theme controller   (theme/)
                                                  │
you ──> f75ctl light|keycolors|remap|music|... ───┤                    (aula_f75/cli.py)
                                                  ▼
                                        aula_f75 library, one lock
                                          │                 │
                                   cable 0c45:800a     dongle 05ac:024f
```

| Part | Role |
|---|---|
| `aula_f75/` | Protocol library, standard library only. `hidraw.py` (find nodes, ioctls), `device.py` (cable and dongle behind one interface, the lock), `layout.py`, `lighting.py`, `keymap.py`, `lcd.py`, `music.py`, `transition.py`, `cli.py` (`f75ctl`) |
| `theme/` | Looks and theme colours to keyboard: `looks.py` (what a look is and the colour of each key), `color.py` (colour choice), `config.py` (config, state, saved looks, theme), `controller.py` (the `f75ctl theme` command), `widget.py` (the widget's helper) |
| `bin/` | Thin entry points: `f75ctl` (with `f75ctl theme`), `f75ctl-theme-queue` (hooks), `aula-f75` (widget helper) |
| `AulaF75.qml`, `ui/`, `manifest.json` | Bar widget (docs/WIDGET.md) |
| `hooks/`, `system/` | Omarchy hooks, udev rule, one-shot systemd unit |

Nothing runs in the background. The theme hook, login hook and udev events each start one
apply; `f75ctl music` runs only while you run it.

---

## 2. Hardware

### 2.1 Cable (`0c45:800a`)

| Interface | Usage page | Use |
|---|---|---|
| 0, 1 | keyboard, consumer | normal input, never opened |
| 2 | `0xFF68` | LCD image upload: 4096-byte output reports |
| 3 | `0xFF13` | commands: 64-byte feature reports |

### 2.2 Dongle (`05ac:024f`, masquerades as an Apple keyboard)

| Interface | Usage page | Use |
|---|---|---|
| 0-2, 4 | keyboard, mouse, consumer, `0xFF59` | input, never opened |
| 3 | `0xFF60` | commands: 32-byte output reports, input-report replies |

Nodes are found through sysfs: `HID_ID` in `device/uevent` and `bInterfaceNumber` of the
parent USB interface. No hidapi, no descriptor parsing.

### 2.3 The LED table and the 80 keys

The keyboard keeps one table of 144 slots, 4 bytes each: `[slot, R, G, B]` (9 pages of 64
bytes).

| Slots | What they are | How we know |
|---|---|---|
| the 80 slots in `layout.KEYS` (Esc = 1 ... Right = 102) | the only visible LEDs, one per key | **seen**: live frames on them light exactly those keys |
| 95, 110, 111 | written by effects, nothing lights up | **read** + **seen** (streamed red, blue, yellow: nothing visible anywhere) |
| the other 61 | empty: never written by effects, nothing lights up | **read** + **seen** |

There is no separate underglow on this keyboard. Slot numbers, HID usages and the 6 x 15
grid positions come from the vendor's `layouts/rgb-keyboard.xml`, except Right Alt: the
vendor file says slot 95, which lights nothing, and the key is slot 98, right of Space
(**seen**). Fn is slot 96 and sends no key event (**seen**). There is no right Ctrl.

---

## 3. Cable protocol

### 3.1 Framing

All commands are 64-byte feature reports with report ID 0:

```
04 18                     begin            (04 19 for macros)
04 <cmd> 00*6 <n>         header: n = number of 64-byte data packets
<n data packets>
04 02                     end
04 f0                     apply (after lighting and keymap commands)
```

The keyboard echoes each packet as the next feature report. For `04 ..` packets it sets
byte 3 (after the report ID) to `01` when accepted (**read**). Data packets are echoed but
never flagged. The keyboard sometimes rejects a transaction right after a large write; a
retry after 0.5 s is then enough. A transaction that stops half way (a lost data packet, a
killed program) is worse: the keyboard takes the next packet as the missing data (`04 18`
answered `00 00`) and then answers every `04 18` with `00 ff` for about 2.2 s (**read**,
2026-12-22), so a rejected transaction is repeated for up to 6 s. A packet that fails with `EPIPE` or
`ETIMEDOUT` counts as rejected.

After a settings write (`17`) the reply to `04 02` is `04 02 00 01 SS NN`: `SS` is the 8-bit
sum of the data packet the keyboard received, `NN` the number of packets (**seen**). The
settings data packet must not be read back: the keyboard then rejects the end packet with
`ff` (**seen**).

### 3.2 Commands

| Cmd | Data | What it does | Status |
|---|---|---|---|
| `13` | 1 packet: effect payload (§4.1) | set the lighting effect | **seen**, all 19 modes |
| `23` | 9 packets: 576-byte colour table (§4.2) | per-key colours, shown with mode `0x80` | **seen** |
| `11` | 9 packets: layer table (§6) | base-layer keymap | **seen** |
| `27` | same as `11` | Fn-layer keymap | **seen** |
| `15` | macro blob (§6.2), begin `04 19`, no `04 f0` | macro store | **seen** |
| `28` | `00 01 5a YY MM DD hh mm ss 00 wd` (Sunday = 0), no `04 f0` | LCD clock | **seen** |
| `17` | 1 packet: settings block (header byte 2 = 01; the firmware ignores it), no `04 f0`, no read-back of the data packet | sleep timer (byte 6: 0 never, 1 = 1 min, 2 = 5 min, 3 = 30 min) and debounce (byte 8: level 1-5); bytes 2-5 (Win lock, Alt+F4, Alt+Tab, Fn switch) are accepted but ignored by firmware 106 | **seen** (sleep 0 and 1 timed; debounce accepted, effect not measured) |
| `72` | header byte 2 = frames, bytes 8-9 = chunk count (LE); no data packets | LCD image upload (§7) | **seen** |
| `20` | up to 8 packets of `[slot, R, G, B]`; no `04 18` / `04 f0` | live frame (§4.3) | **seen** |
| `F5` | header byte 8 = pages; then read that many feature reports | read the LED table | **read** |

A battery query (`04 ..` form of `20 01`) is answered with `ff`: the cable does not report
the battery (**read**).

### 3.3 Reading the LED table

`04 18`, `04 F5 00 00 00 00 00 00 <pages>`, then one feature read per page (25 ms apart),
then `04 02`. Page 0 holds slots 0-15, which includes Esc and F1-F12; that is enough to
learn the brightness (§5.2).

### 3.4 Timing on Linux

| Wait | Value | Why |
|---|---|---|
| after each command packet, before reading its echo | 35 ms | the vendor app's `cmd_delaytime`; faster was not needed |
| between table pages | 25 ms | **read** reliably |
| after each live-frame packet | 3 ms | without it the ack comes back `00`/`ff` instead of `01` and the display freezes after ~3 s; 3 ms gave 200/200 clean frames (**read**, **seen**) |
| between LCD chunks | 150 ms | the vendor app sends one about every 160 ms |

The Linux `ioctl` returns before the keyboard has processed a packet, which is why the
live-frame pause is needed on Linux and not on Windows.

---

## 4. Lighting

### 4.1 Effects (`13`, dongle `05`)

16-byte payload: `mode, R, G, B, 0*4, rainbow, brightness 0-5, speed 0-5, direction 0/1,
0, 0, aa, 55`. With no colour, effects run as rainbow (`ff0000` + rainbow flag), as the
vendor app sends them. Byte 8 = 1 sets the rainbow for any effect; confirmed on the keyboard
with static (a still rainbow across the keys, against one colour with the flag off).

Modes (names from the vendor's language file, **seen** with `f75ctl demo`):
`off 00, static 01, single-on 02, single-off 03, glittering 04, falling 05, colourful 06,
breath 07, spectrum 08, outward 09, scrolling 0A, rolling 0B, rotating 0C, explode 0D,
launch 0E, ripples 0F, flowing 10, pulsating 11, tilt 12, shuttle 13, custom 80`.

Which effects use the single colour has not been checked for every mode (**assumed**
for most).

### 4.2 Per-key colours (`23` + mode `0x80`)

The 576-byte table is `[slot, R, G, B]` at offset `slot x 4` for each key slot, `aa 55` in
the last two bytes. Then an effect command with mode `0x80` shows it. Over the dongle the
same table goes as command `14` (§8).

Measured over the cable (**read**, 2026-12-22): writing the table takes 0.64 s at the normal
pacing and 0.083 s at live-frame pacing (§4.4), which the keyboard also stores correctly while
frames arrive. The table stays stored behind a static effect: sending only the effect command with
mode `0x80` (0.18 s) brings the pattern back, or shows it at another brightness.

### 4.3 Live frames (`20`)

What is known (**seen** unless noted):

- A frame patches the slots it names in the LED table, raw (uncalibrated, §5). Entries are
  addressed by their slot byte, not their position in the frame: an entry for slot 94
  placed first lit Space, not Esc.
- **It only shows while frames keep arriving.** One frame shows nothing; a stream shows,
  and the running effect returns when the stream stops.
- The host must read the feature-report ack after the header and after `04 02`, or the
  keyboard stops taking frames after one or two.
- Frame size and order do not matter: 9 pages sorted by slot and 8 packets in grid order
  both work.
- Patched slots keep their values in the table after the stream stops and reappear in the
  next stream until an effect command rewrites them (**read**).

Live frames are used by the music visualiser (§9) and by colour transitions (§4.4).

### 4.4 Colour transitions

A change from one still look to another over the cable can animate, each key from its own old colour to its own new one: `fade`,
`explode` (out from the middle) or `wave`, which follows the new look: `looks.sweep` gives every key
its place along the look's own fade, or area by area, largest first, for a look of areas; one colour
has no direction and fades. The front has a soft edge (`aula_f75/transition.py`; `ui/Looks.js` draws
the same in the panel, and `tests/test_panel.py` compares the two). The order was found by trying the alternatives
(**seen**):

1. One live frame in the old colour, so the keyboard shows live frames.
2. The new effect (for a pattern the table, then the effect), sent at live-frame pacing (4 ms per packet instead of 35 ms) so it fits
   between two frames. The keyboard accepts it (`04 18`, `04 13`, `04 02` ack `01`;
   `04 f0` may not have acked yet, but the effect is set).
3. The animation, about 20 frames per second.

When the frames stop, the keyboard is already on the new effect. Setting the effect after
the animation flashed the old colour at the end; setting it before at the normal pacing
flashed the new colour at the start. The keys still go dark for a moment as the animation
starts, with or without the page-0 read; this looks like the firmware switching to live
frames and has not been avoided. A look sent by the panel's editor, and any change of 8 keys or
fewer, is therefore written without animation.

### 4.5 What the effects look like

The LED table (§3.3) follows a running effect, so it was read over and over while each one ran
(**read**, white, level 5; 3 reads a second for all keys, 7 for the F row alone). `ui/Motions.js`
draws the panel's previews from these numbers; replayed against the recordings the mean error is
1-6 % of full light, most of it from the clock drifting over ten seconds.

- These are amounts of light. The drawing raises them to 1/2.2 for the screen; without that a trail
  looks lit for 0.2 s instead of 0.3 s, and the motion too fast.
- One speed scale fits all: 1, 0.86, 0.72, 0.58, 0.44, 0.29 times the time at speed 0.
- **Waves** (scrolling, outward, rolling, rotating): all keys dim to 10 % and back; a cycle takes
  3.0 s (scrolling, outward) or 2.4 s at speed 0. Under the rainbow they keep full light and only
  the hue moves.
- **Trails** (tilt, falling, shuttle, flowing, pulsating): a key is lit fully at its step of a
  6, 7, 17, 83 or 14 step cycle and loses 257 % a second, at every speed. The rainbow gives each
  hit a colour of its own.
- breath: 9.5 s at speed 0, light = x^1.75. glittering: every key fades straight down over 23.5 s
  and starts again. colourful and spectrum turn through the hues and ignore the colour.
- **Reactive**: single-on lights the key for 3 s, single-off puts it out for 3 s; explode runs along
  the row of the key only, ripples in a diamond, launch sends two lines one key wide to the sides.
  They were recorded with one key (G); how they lean from row to row for other keys is a guess, as is
  the speed scale for launch, single-on and single-off.
- Not recorded: `direction = 1`.

---

## 5. Colour calibration

### 5.1 The firmware's white balance

Effects and per-key colours are stored scaled per channel and by brightness; both store
identical values (**read**):

| Requested | Level 5 | Level 3 |
|---|---|---|
| `ff0000` | `a80000` | `6e0000` |
| `ffffff` | `a8fdfd` | `6ea6a6` |
| `f34820` | `a0471f` | `692f14` |
| `0000ff` | `0000fd` | `0000a6` |

Model (`lighting.calibrate`), within about 1 per channel of every measurement:

```
stored = round(colour x GAIN x BRIGHTNESS[level])
GAIN       = (0.6575, 0.9911, 0.9885)            R, G, B
BRIGHTNESS = (0.1805, 0.3750, 0.6598, 0.7848, 1.0)   levels 1-5
```

Side by side, raw white from a live frame looks warm and the calibrated white looks
neutral (**seen**). **The red gain is a correct white balance**, so:

- effects and per-key colours are sent as the intended colour, with no correction;
- live frames bypass it, so the music visualiser runs every colour through `calibrate()`
  to look the same as an effect.

### 5.2 Brightness read-back

Over the cable the apply reads page 0 of the table (Esc and F1-F12) and finds the level at which
the colours last applied to those keys are stored as those values (`lighting.infer_level`). This keeps a level set with the keyboard's own keys
(**read**: set 3, next apply kept 3). Music leaves its last frame in the table at full
brightness, so the apply that ends it uses the stored level instead (`--stored-brightness`;
before, level 2 came back as 5: **read**). It only reads back after a still look: an animated
effect dims the keys part of the time, which read as level 1 (**read**). If nothing fits, or those keys are dark in the look, the stored level is used. The dongle has no read-back; it reuses the
stored level.

### 5.3 Changes made with the keyboard's Fn keys

Fn+Tab (colour), Fn+* (effect, Danish layout), Fn+Up/Down (brightness) and Fn+Left/Right
(speed) change the lighting on the keyboard itself. Tested 2026-10-24 to let the widget
follow them; the feature was built, tried and removed again (below).

- **The keyboard reports nothing.** Listening on every cable interface (0-3) and, as
  root, every dongle interface (0-4) while pressing each combination gave no report except
  ordinary key reports (**read**). Over 2.4G the only vendor report was `05 a6 ff 01` on
  dongle interface 2 around unplugging the cable. A listener can't help.
- **The LED table is what the keys show at that moment**, not the stored settings
  (**read**). Three reads 0.15-0.25 s apart tell:
  - a static colour: uniform and unchanged, colour and level exact through §5.1;
  - a still rainbow: unchanged but not uniform;
  - an animated effect: values change between reads. A rainbow reaches the full value of
    its level in every read (`c6` green/blue = level 4, `a6` = 3, `5f` = 2), a single-colour
    effect gives its hue but its level only by chance;
  - dark: off, or a reactive effect such as single-on while no key is pressed.
  Which effect runs and its speed are not in the table.
- **Fn+Tab in static mode** steps through `ff0000, ff8000, ffff00, 00ff00, 00ffff,
  0000ff, ff0080, ffffff`, a still rainbow, then red again (**read** + **seen**; `ffff00`
  looks light green). In an animated rainbow effect it makes the effect single-coloured.
- A table read right after a Fn key was once rejected (`04 02` answered `00 ff`); a retry
  after 0.5 s works (**read**).
- The dongle has no read-back (§8), so over 2.4G nothing about a Fn change can be learnt.
- No "read settings" command was probed: unknown commands on this Sonix firmware may write
  flash or enter the bootloader, for no more than an effect name.

Removed: the widget read the keys when its panel opened and showed `FN KEYS` with the
colour, "animated" or "dark", and an apply kept the level of a rainbow effect. The reads
take about 0.9 s, so the panel showed the old state first, and "animated" without a name
or speed was judged too vague to be worth it. What stays is §5.2: a theme change sets the
theme colour again and keeps a level set with Fn+Up/Down when the keys showed a static
colour.

---

## 6. Keymaps and macros

### 6.1 Layers (`11` base, `27` Fn; dongle `03`)

144 entries of 4 bytes, indexed by LED slot: `[2, 0, usage, 0]` remaps a key, `[6, macro
slot, 0, 0]` binds a macro, all zero keeps the default. **Writing a layer replaces all of
it**, so every remap and macro for a layer goes in one command (`f75ctl remap capslock=esc
f1=a,b,c`). The Fn layer can only be written over the cable.

### 6.2 Macros (`15`; dongle `09`)

```
100 slots of [offset u16, 0, 0]          first macro at offset 400
per macro: [word count u16, 0*6]         8-byte header
per event: [0, 0, usage, b0 press | 30 release] [delay ms u16, 00, 50]
aa 55 at the end; sized to whole 64-byte packets plus one
```

A step like `ctrl+c` presses its keys in order and releases them in reverse (**seen**:
`shift+h,i` types "Hi", `ctrl+a` selects all). The macro store seems to be shared by both
layers, so writing macros for one layer probably replaces those bound on the other
(**assumed**).

---

## 7. LCD (cable only)

- Clock: command `28` (§3.2). The accent controller sets it on every wired apply.
- Image: command `72`, then the image as 4096-byte output reports on interface 2, then
  `04 02`. The image is a 256-byte header `[frame count, delay per frame in 2 ms units,
  ff...]` plus 128 x 128 RGB565 little-endian frames, padded with `ff` to whole chunks
  (**seen**: a 40-frame GIF at 250 ms per frame plays at 250 ms; 321 chunks in 69 s).
- The vendor app sets neither over the dongle, and neither does this.

---

## 8. Dongle protocol

Every message is a 32-byte output report: `[cmd, len, offset, data..., checksum]` with
byte 31 = sum of bytes 0-30 & `ff`. On Linux it is written as 33 bytes with report ID 0
first. There is no begin/end framing and no commit packet (**seen**: everything below
works without the `0F` packet v1 sent first; `0F` is the factory reset, see the table).

| Cmd | Offset | Data | Status |
|---|---|---|---|
| `05` | 0 | the 16-byte effect payload (§4.1), colour as R, G, B | **seen** |
| `14` | chunk number | the 576-byte colour table in 28-byte chunks; then `05` with mode `80` | **seen** |
| `03` | key slot | one 4-byte layer entry; to restore a key send `[2, 0, own usage, 0]` | **seen** |
| `09` | chunk number | the macro blob, trimmed to used bytes plus one spare chunk, `aa 55` at the end | **seen** |
| `20 01` | | battery query, answered `20 01 00 <percent>` | **read** |
| `07` | 0 | the same 16-byte settings block as cable `17` (§3.2) | **seen**: acked `07 10 00 00` |
| `1f` | 0 | no data; clears the remaps, keeps the lighting | **seen**: acked `1f 00 00 00` |
| `0f` | 0 | no data; factory reset: clears the remaps, the lighting and the settings | **seen**: acked |
| `0c` | | the clock, same payload as cable `28` | **read** (decoded from the vendor program, not tried) |
| `0b` | | music: `0b 1c 00 fore back bg_brightness` and 15 bar heights 0-6, drawn by the keyboard | **read** (decoded from the vendor program, not tried) |
| `7f`, `80` | | LCD image in 28-byte chunks | **read** (decoded from the vendor program, not tried) |

Acks for `03` (`[03, 04, slot, status]`) arrive several messages late, so only a non-zero
status is treated as an error. `05` is answered `05 10 00 00` in about 22 ms, or 0.4 s when
the keyboard was idle; 1-2 % of the answers get lost, and with the keyboard not on 2.4G none
comes (**read**). So `light` sends it up to three times, then asks for the battery level, and
reports the keyboard as not answering only when that is silent too. The last chunk's `len` covers only the used bytes, but all
28 are sent, like the vendor app.

---

## 9. Music visualiser (`f75ctl music`)

15 columns of bars, one per grid column, streamed as live frames at up to 20 fps
(**seen**: 19.6-20.0 fps).

- Levels from **cava** (raw 8-bit output, 15 mono bars; only the newest frame is used so it
  never lags). cava is required for music; without it `music` stops with "music needs
  cava".
- Backgrounds: a named or hex colour at a chosen brightness, a hue cycle, or `theme`: the
  look's main colour now at full
  brightness, which the widget uses. `theme` is read at start and again on SIGHUP.
- Cost (**read**, 15 s each, one core = 100 %): cava with any background about 4 %, 32 MiB;
  the test pattern 3 %. Two alternatives were tried and removed: a built-in numpy FFT via
  `soundcard` (about 8 %, `soundcard` is not packaged for Arch, and it once fell ~20 s
  behind by reading a fixed amount of audio per frame), and an "ambilight" background
  (screen colour via `grim`: 44-74 %, and an ordinary desktop averaged to near grey,
  which showed as white).
- Holds the keyboard lock while running. When `music.background` says `theme`, `apply` (from
  a theme change or a new look) sends SIGHUP to the pid in `music.pid` and returns at
  once (logged `result=music background`); the bars' background changes on the next frame
  (**seen**). Otherwise a theme change waits up to 15 s, then is deferred. Either way
  `music` applies the look when it stops (`--after theme`, default).
- Ctrl+C, SIGTERM and SIGHUP only set a flag that the loop checks between frames; the
  handlers are set before cava starts, so an early SIGHUP doesn't end the process. Stopping inside a
  frame left the keyboard waiting for the rest of it, and it then rejected the theme apply
  (`04 18` answered `00 ff`) until it timed out by itself (**read**, **seen**).

---

## 10. The theme controller

### 10.1 Apply

1. Resolve the theme's main colour: `fixed` mode, else a `[theme_overrides]` entry (as written),
   else the theme accent through the automatic choice (§10.2). The other roles come from the
   theme's palette (`looks.roles`). Then the look (`look.json`, or `--color` for this once) gives
   the colour of each key. With an effect or the rainbow on, only the look's main colour counts.
2. Take the keyboard lock (wait up to 15 s; if busy, log `deferred` and stop), then read the
   files and work it all out again: another apply may have run in the meantime.
3. Cable: read page 0 for the brightness (§5.2), then a transition (§4.4) when both
   the old and the new look are still and enough keys change, or the table and the effect command
   (one effect command when all keys have one colour, or when only the brightness of the pattern in
   the table changes); then the LCD clock. Dongle: one `05` message, or the table (`14`), with the stored brightness. A table that is
   showing changes row by row for 0.7 s as it arrives (**seen**), so between two patterns the look's main
   colour is shown (static) until the new table is there. When the
   keyboard doesn't answer (§8) the apply is logged as `result=skipped` and saves no state.
4. Save state and log one line.

Over the cable (**read**): 1.6 s with a 1 s transition, 0.9 s for a pattern without one, 0.6 s for
one colour, an effect or a brightness. One colour over the dongle takes 0.1 s, a pattern 0.8 s. Theme changes don't wait for it: the hook only queues the apply.
`--verify` reads the table and checks each key against `calibrate(colour, level)` within 18.

### 10.2 Automatic colour choice

Saturated accents (saturation >= 0.80) are kept; muted ones keep their hue with saturation
`saturation_floor + saturation_gain x s` (at most 0.95); grey and pale accents become a
soft white that keeps their hue (warm if none); lightness is held in
`min_lightness`-`max_lightness`. Nothing compensates for the LEDs (§5.1).

### 10.3 Files

| Path | Content |
|---|---|
| `~/.config/omarchy/aula-f75/config.toml` | config (`config.example.toml` documents every key); never overwritten by install |
| `~/.local/state/omarchy/aula-f75/state.json` | last apply: theme, accent, source, target, `target_rgb`, brightness, effect, `rainbow`, `picked` (a colour shown for now), transport, `keys` (what each key was given) and `table` (whether the keyboard should still hold that pattern) |
| `.../look.json` | the current look and its id. A `pin.json` from version 2 is turned into one |
| `~/.config/omarchy/aula-f75/looks.json` | the saved looks, at most 40. A file that can't be read is copied to `looks.json.bad` first |
| `.../effect.json` | effect, speed, `rainbow` (bool, any effect except off and custom) and `transition` chosen in the widget (override `[lighting]`) |
| `.../music.pid`, `music.log`, `music.background`, `music.bars` | the visualiser started from the widget: `music.pid` holds `PID STARTTIME` (both checked against the live process); `music.background` and `music.bars` are its two dropdown choices |
| `.../devices` | connected transports (`wired`, `wireless`, both or `none`), written by every apply and watched by the widget |
| `.../theme.log` | one line per apply |
| `.../choices.lock`, `music.lock` | held while a choice is read and rewritten, and while music is started or stopped |
| `.../device.lock` | the keyboard lock, shared by the session and the systemd service; refused if the state folder is not a private directory owned by you |

---

## 11. Commands

```bash
f75ctl theme apply [--color HEX [--exact] [--pin] | --unpin] [--brightness N | --stored-brightness] [--verify] [--strict] [--dry-run]
f75ctl theme looks [--json]        the looks; * marks the current one
f75ctl theme look [ID|JSON]        show a look and keep it; without one, print the current look
f75ctl theme save-look NAME | rename-look ID NAME | delete-look ID
f75ctl theme reset                 the look `theme`, without the rainbow
f75ctl theme unpin | status [--json] [--read-table] | read | set-brightness N
f75ctl theme choices [--json]      effect, bar and background names (JSON; the widget's lists)
f75ctl theme set-rainbow on|off [--speed N]   rainbow flag on the current effect, or off
f75ctl theme set-effect NAME|default [--speed N]   widget's effect, over the config's
f75ctl theme set-speed 0-5
f75ctl theme set-transition none|fade|wave|explode
f75ctl theme palette    the theme's colours as the keys would show them

`--strict` (on apply, reset, set-effect, set-rainbow, set-brightness) exits 3 when the
keyboard was not connected or busy, so nothing was applied. Without it those cases exit 0,
so the theme hook and the systemd service never fail. `--pin` makes the
colour the look; `unpin`, and `--unpin` after an apply that worked, go back to the look `theme` if
the look is a single colour of your own, and leave any other look alone.

f75ctl light <mode> [-c RRGGBB] [-b 0-5] [-s 0-5] [-d 0|1]
f75ctl demo | keycolors esc=ff0000 ... [--default RRGGBB]
f75ctl remap capslock=esc f1=a,b,c f2=ctrl+c [--fn-layer] | macro ... | reset-keymap [--fn-layer]
f75ctl clock | gif FILE | battery | keys
f75ctl settings --sleep never|1|5|30 --debounce 1-5
f75ctl reset-keyboard --yes | factory-reset --yes   (2.4G dongle only)
f75ctl music [--color ...] [--background NAME|RRGGBB|theme] [--test]
f75ctl --dry-run ...       print cable packets, send nothing
f75ctl --dongle ...        use the dongle when the cable is also plugged in
```

Required: Python 3.11+, and `jq` for `install.sh` to enable the bar widget. Optional: `cava` for `music`, pillow
for `gif`. `install.sh` stops on an older Python and lists the optional ones that are
missing.

---

## 12. Install, access and verification

`install.sh` copies `aula_f75/` and `theme/` to `~/.local/share/aula-f75/`,
the commands to `~/.local/bin`, the hooks and the widget; with sudo it adds the `aula`
group, the udev rule (cable interfaces 2 and 3, dongle interface 3) and the one-shot unit.
`uninstall.sh` removes all of it (`--purge` also config and state) and re-runs the udev
rules so the keyboard loses the `aula` group access at once.

Plugging in starts the unit through `SYSTEMD_WANTS`. systemd ignores that property when a
device leaves (**seen**: no start in the journal after any unplug), so the `remove` rules run
`systemctl start` themselves. That apply updates the `devices` file the widget watches.

The systemd unit runs sandboxed: the home directory is read-only except the state
directory, no new privileges, and only hidraw devices are allowed. It has a 60 s timeout.
The dongle rule also requires the USB product string `2.4G Dongle`, because `05ac:024f`
is an Apple id that other devices reuse; `f75ctl` checks the same string and the vendor
usage page 0xFF60 on the dongle's command interface.

Checks:

```bash
python3 -m unittest discover tests          # packets, calibration, looks, helper, panel
f75ctl theme apply --verify      # cable: keys match the expected stored colour
f75ctl --dry-run light static -c 00ff00     # see the packets
f75ctl music --test --seconds 5             # bars must move the whole time
```

### 12.1 What goes where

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

The first install enables the widget and restarts the shell, if `omarchy` and `jq` are there; later
ones restart it only when the widget has changed. Uninstalling leaves the `aula` group
(`sudo groupdel aula` removes it) and the backup Omarchy makes of the widget.

**Resources:** a theme change, login or plug-in costs about 0.1 s of CPU and is done in about 1.5 s
with the animation, 0.6 s without. The music bars with cava use about 4 % of one CPU core while
they play.

**Security:** the udev rule opens only the keyboard's command and LCD interfaces, to the `aula`
group and the logged-in user. Anyone in that group can send commands to the keyboard, so keep it to
yourself. The keyboard lock and state live in a private folder in your home.

### 12.2 Upgrading from older versions

Run `./install.sh` again.

- **From version 2:** a colour kept with **Keep when the theme changes** becomes your look; the
  effect, speed and brightness stay.
- **From the `omarchy-keyboard-accent` names** (before 2026-10-24): config and state move to
  `~/.config/omarchy/aula-f75` and `~/.local/state/omarchy/aula-f75`, the widget keeps its place in
  the bar under its new id `beyond.aula-f75`, and the old commands, hooks, plugin and service are
  removed. `omarchy-keyboard-accent ...` is now `f75ctl theme ...`; key bindings that call
  `omarchy-shell beyond.keyboard-accent ...` need the new id.
- **From v1:** `config.toml` keeps working; `underglow_correction`, `match_direct_zone` and
  `wireless_color_order` are ignored. Accents without an override can look slightly different (§14).

### 12.3 Pictures

`dev/render` draws the panel to a picture without a running shell. `dev/pictures/make` draws the
README's keyboards from the panel's own code.

---

## 13. Troubleshooting

| Symptom | Check |
|---|---|
| nothing happens on theme change | `tail ~/.local/state/omarchy/aula-f75/theme.log`; `result=deferred` means another program held the keyboard, `result=skipped` that it isn't connected or doesn't answer over 2.4G |
| `keyboard not found` | `lsusb | grep -iE '0c45:800a|05ac:024f'`; the cable must carry data |
| permission denied | `id | grep aula` (log in again after install); `ls -l /dev/hidraw*` |
| `keyboard rejected 04 ..` | close any other program using the keyboard (the vendor app on Windows polls constantly) |
| music bars freeze | the live-frame pause (§3.4) may need raising on other hardware |
| colour differs cable vs dongle | both should match; report it, since the dongle colour order was only checked on one unit |
| wrong colour for a new theme | add a line under `[theme_overrides]` |

---

## 14. Corrections to v1

v1 (2026-10-21/22) was built on a wrong model of the LED table. Corrected in v2:

| v1 said | Actually |
|---|---|
| 83 "effect/underglow" slots + 61 "direct/key" slots | the 80 keys are among the 83; the 61 are empty; there is no separate underglow (§2.3) |
| keys show the colour exactly, the underglow is calibrated | keys are calibrated, and the calibration is a correct white balance (§5.1) |
| `underglow_correction` lowers green and blue | it shifted the keys; removed |
| the direct per-key frame paints the keys | it wrote to empty slots; as a live frame it only shows while streamed (§4.3) |
| "per-key wave not visible" | same cause: written to empty slots, and not streamed |
| dongle: static colour only, no per-key | per-key colours, remaps and macros work (§8) |
| dongle needs a `0F` commit first | not needed |
| apply = page-0 read + direct frame + static + cache | page-0 read + one effect command |

v1's experiments with cross-fades between theme colours (about 10 steps per second before
the keyboard merges updates) still stand as an observation about effect commands; they
were not repeated.
