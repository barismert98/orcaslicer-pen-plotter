### What it does

Pen Plotter converts single-line lettering into toolhead paths. Z moves lower and lift the pen. Each printer and pen combination keeps its own calibration.

### Safety

- **Watch the entire first run.** Stop if the pen drags, the holder shifts, or the toolhead approaches an obstruction.
- Start every job, including calibration, with the pen removed and the bed clear. Wait for the printer to home, park, and pause before fitting the pen and taping down the paper. Keep clear during motion.
- **Remove the pen before normal printing** and clear the paper and tape.
- Only the X1 Carbon start sequence has been tested. The holder fit, touch test, and full drawing workflow remain unverified on hardware. Other printers use an untested start sequence.

### Quick Start

1. Select your printer and pen. With the printer cool and stationary, measure **Tip below nozzle** in millimeters. Save the value and remove the pen.
2. Choose the paper size and position. Select **Draw touch test**, review the job, and use **Print plate**. Follow the pause procedure above.
3. Enter the number of the first line that left a mark. Use **Draw offset cross** to fine-tune placement.
4. Type the text, choose a font, and check that the strokes fit the paper.
5. Select **Open in OrcaSlicer**, check the preview, and select **Print plate**. Fit the pen and tape down the paper at the pause, then resume on the printer.

### Settings and modes

- **Lettering** — Hershey Script or Simplex, height, spacing, and alignment.
- **Paper** — A4, A5, A6, postcard, or custom.
- **Pen** — Adjust offset, spring travel, press depth, and lift. Repeat the touch test after changing the tip measurement.

### Requirements and limitations

Requires OrcaSlicer 2.5.0 or later, a secure holder, and a printer preset with a working pause command. Direct job opening uses Windows.

The Hershey Fonts were originally created by Dr. A. V. Hershey while working at the U. S. National Bureau of Standards. The format of the font data in this distribution was originally created by James Hurt, Cognition, Inc. See `font_data/LICENSE-hershey.txt` for the font terms.

### License

GPL-3.0-or-later.
