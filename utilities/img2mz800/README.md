# img2mz800

Convert any image to Sharp MZ-800 320x200 16-colour screen data, plus a Z80
loader that shows it.

## Setup

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
make            # build/image_loader.mzf and the build/colourbars.mzt test tape (needs sjasmplus)
make test
```

## Converting

```
.venv/bin/python -m mz800img photo.jpg -o photo.mzf --preview photo.png
```

writes `photo.mzf` (tape file), `photo.png` (320x200) and `photo_x3.png`
(3x upscale). Previews are decoded from the data actually written, so they
show exactly what the MZ-800 will display.

Try settings without writing data:

```
.venv/bin/python -m mz800img photo.jpg --contrast 1.2 --saturation 1.3 \
    --preview /tmp/p.png --compare /tmp/c.png --preview-only
```

`--compare` writes the fitted original beside the conversion.

| Option | Default | |
|---|---|---|
| `-o PATH` | | Data file, format from extension: `.mzf`, `.bin` (32000 bytes) or `.pl0` (writes `.pl0`-`.pl3`, 8000 bytes each). Repeatable. |
| `--name NAME` | input file name | MZF file name, up to 16 characters. |
| `--fit` | `letterbox` | `letterbox`, `crop` (fill and centre-crop) or `stretch`. |
| `--letterbox-colour INDEX` | `0` | Palette index 0-15 for the padding. |
| `--dither` | `fs` | `fs` (Floyd-Steinberg) or `none`. |
| `--lab` | off | Match colours in Lab space instead of RGB. |
| `--brightness`, `--contrast`, `--saturation` | `1.0` | 1.0 = unchanged. |
| `--sharpen` | `0` | 1.0 = noticeably sharper. |
| `--preview PNG`, `--compare PNG` | | Preview images. |
| `--scale N` | `3` | Upscale for `_xN` and compare previews. |
| `--aspect RATIO` | `1.0` | Pixel width/height applied to upscaled previews. |
| `--preview-only` | | Write previews only. |

## Data format

Four bitplanes, I to IV, 8000 bytes each, joined in that order for `.bin`
and the MZF body. Byte address = y * 40 + x / 8; bit 0 is the leftmost
pixel; plane n holds bit n-1 of the pixel's colour index. Index = IGRB colour
code (palette in `mz800img/palette.py`, from mz800emu).

The MZF is type 01, loads at 2100h, size 32000. Its exec address is 0000h so
booting it by mistake resets the machine.

## Loading on the MZ-800

The tape is the loader followed by one or more images:

```
cat build/image_loader.mzf photo.mzf another.mzf > photo.mzt
```

Load `photo.mzt` in mz800emu (or play it to a real machine) and boot from
tape. The loader reads the next file, sets 320x200 16-colour mode and an
identity palette, and copies the planes to VRAM. Press N to read the next
image from the tape. A red border means a tape
error; yellow means the file was not 32000 bytes.

## Reference samples

`tests/samples/sweep.png` converts to `sweep-rgb.bin` (defaults) and
`sweep-lab.bin` (`--lab`); `tests/test_samples.py` compares byte for byte.
After a deliberate change to the output, check the previews and regenerate:

```
.venv/bin/python -m mz800img tests/samples/sweep.png -o tests/samples/sweep-rgb.bin --preview build/sweep-rgb.png
.venv/bin/python -m mz800img tests/samples/sweep.png --lab -o tests/samples/sweep-lab.bin --preview build/sweep-lab.png
```
