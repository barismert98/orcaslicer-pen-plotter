# How to Use Pen Plotter — v0.3.0

## Safety & Limitations

> **Watch the first run and every run after it. Start with a cool, empty bed and no pen or holder attached. Remove the pen, holder, paper, and tape before normal printing.**
>
> Only the startup moves (lowering the bed and homing) have been tested on a Bambu Lab X1 Carbon. The pause, holder fit, tests, and drawing remain unverified on hardware. Other printers are untested from the first move.

- Never reach in during motion. Fit anything only after the printer explicitly reports a pause and waits for you to resume. The first rehearsal stays completely empty.
- Be ready to switch off power if the holder shifts, the pen presses hard, or anything approaches the frame. Cancel from the screen only with the holder and pen off. Cancellation may move the head.
- The job turns off the nozzle and bed heaters and extrudes nothing. The plugin checks moves against your settings. It cannot detect a slipping pen, a bad measurement, or a collision.

## What You Need

Use OrcaSlicer 2.5.0+, a printer preset with a supported manual pause, paper, tape, a pen, a millimeter ruler, and a removable spring-loaded holder. The supplied clip-on X1 Carbon holder needs PLA and two rubber bands or cable ties. Other printers need their own holder with at least 1.5 mm of spring travel.

## Install from OrcaCloud or GitHub Release

- **OrcaCloud** — Find Pen Plotter in the [plugin hub](https://cloud.orcaslicer.com/app/plugins/plugin-hub), press **Subscribe**, sign in to OrcaSlicer with the same account, and activate it on the **Plugins** tab.
- **GitHub** — Download the 0.3.0 `.whl` file from [Releases](https://github.com/barismert98/orcaslicer-pen-plotter/releases). Use OrcaSlicer's **Plugins** menu to install the local file, then activate Pen Plotter.

## Step-by-Step Quick Start

Select your printer in Prepare. Save your project before opening a model or job. Open **Pen Plotter** > **Pen setup**.

1. **Print a pen holder.** On the X1 Carbon, press **Open the holder model** and choose **Import geometry only** if prompted. Print flat as supplied in PLA without supports. Secure the pen in the groove. Leave the assembly off the printer.
2. **Measure the pen.** Select **Pen**. Lower the bed for clearance, let the printer cool, and switch it off. Clip the holder onto the front cover just above the curve, pen on the right. Slowly move the head by hand to all four corners. Check clearance from the lid, door, and frame. Stop if anything catches or shifts.
3. Enter how far the tip extends below the nozzle in **Tip below nozzle (mm)**. For a custom holder, enter both offsets under **More pen settings** too. Press **Save**, mark the holder position with tape, then remove the holder and pen.
4. **Choose the paper.** Set **Size** and **Orientation**. Try A5 on the X1 Carbon. A4 is too large. Match the preview when placing the sheet later.
5. **Open the rehearsal** and follow the job instructions below. Leave everything off for the entire run. Watch for a reported pause, wait two minutes, then resume. If it continues on its own, switch off power. After the run, choose **Yes, it waited** only if you witnessed that behavior. Otherwise choose **No, or not sure** and do not fit a pen.
6. **Open the touch test**. Follow the job instructions below with the pen. Each of ten lines is 0.15 mm lower than the last. **Switch off immediately if line 1 marks.** After a successful run, select the **First line that left a mark** by counting its ticks and press **Use this line**.
7. **Open the offset cross** and run it the same way. Fold the finished sheet in half both ways, unfold it, and face the short reference line toward you. Enter the cross center's displacement from the folds in millimeters, positive right for X and away for Y. Press **Correct the offset**. Repeat on fresh paper to verify.
8. Select **Drawing**, enter a short line of text, and check that the preview is blue. Press **Open in OrcaSlicer** and follow the same job instructions.

### How to run each job

1. Save your project. For the rehearsal, tests, and drawing, choose **Open as project**. Outside Windows, use **File** > **Open Project** with the indicated file. Confirm the job opened before sending. An empty Preview is normal.
2. Start with no pen, holder, or paper. Press **Print plate**. Turn off bed leveling, flow calibration, and timelapse if offered. Keep hands clear during homing.
3. **Rehearsal only** — fit nothing. **Tests and drawings** — wait for a confirmed manual pause. Tape the sheet flat at the preview offsets, then fit the holder at your mark. The tip should be over the paper about 10 mm above it. If you cannot verify clearance, remove the holder while paused, cancel, and recheck setup.
4. Withdraw your hands before resuming. Watch to the end. Once motion stops, remove everything. To return to printing, press **Prepare**, confirm with **Yes**, and reopen your project.

## Controls, Modes & Options

- **Pen** stores separate measurements per pen and printer preset. These are calibration slots. None of the listed pens has been verified in the holder. Repeat setup and rehearsal if another machine shares the preset.
- **More pen settings** includes **Offset X (mm)**, **Offset Y (mm)**, **Spring travel (mm)**, **Press depth (mm)**, and **Lift between strokes (mm)**. Saving a measurement requires a fresh touch test.
- **Font** offers **Script** and **Simplex**, both single-line fonts. Set **Height (mm)**, **Line spacing**, and **Align** (**Left**, **Center**, **Right**). Long lines wrap. Unsupported characters leave spaces. Only text is supported.
- **Paper** offers **A4**, **A5**, **A6**, **Postcard**, or **Custom** with **Width (mm)** and **Height (mm)**. Choose **Portrait** or **Landscape** and set **Margin (mm)**. Use the arrows, **Back**, or **Front** to move the sheet in 5 mm steps. **Reset** restores placement.
- **Draw speed (mm/s)** ranges from 5 to 100. **Trace the paper's edge first, pen up, as far as the pen reaches** adds a raised-pen pass.

### Pen calibration list

| Barrel group | Choices under **Pen** |
| --- | --- |
| 7.5–9 mm | BIC Cristal, Stabilo point 88, Stabilo Pen 68, Sakura Pigma Micron, Staedtler pigment liner, Staedtler triplus fineliner |
| 9–10.5 mm | Pilot V5 / V7 Hi-Tecpoint, uni-ball Eye, uni-ball Signo UM-151, Faber-Castell Ecco Pigment, Pilot G2 |
| 10.5–13.5 mm | Sharpie Fine Point |
| Check the fit yourself | Edding fineliner or marker, Faber-Castell PITT artist pen, Other pen |

## Troubleshooting

- **Rehearsal unavailable.** Save the measured tip distance and check that the preset has a supported manual pause. A timed pause is rejected.
- **Line 1 marked or the test failed.** Select **Line 1** or **No line marked, or test stopped**, then **Use this line** to clear the old height. Check the pen by hand, verify the mount and paper, and measure again. Never lower the pen by guesswork.
- **Red preview.** Read the warning. Move the sheet into reach, reduce letter height, or shorten the text.
- **Job fails to open.** Let OrcaSlicer ask how to handle 3MF files in Preferences. Choose **Open as project** for jobs. Geometry import is for the holder.

## License

[GPL-3.0-or-later](../LICENSE).

## Screenshots

![Pen Plotter drawing tab](images/tab-drawing.png)

![Pen setup and calibration](images/tab-pen-setup.png)

![Clip-on pen holder sliced](images/holder-sliced.png)
