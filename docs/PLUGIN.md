# Pen Plotter

Experimental: turn your 3D printer into a pen plotter. Type a label or a short note, place it on the sheet, and open it as a job that moves a pen.
Nobody has drawn on paper with it yet. The job switches the heaters off and extrudes nothing. Read "What has been tried" first.

### Safety
- **Take the pen and holder off before every pen job.** The printer homes first, and a fitted pen would hit the bed.
- **Never reach in until the printer says it is paused and waits for you to resume.** The job asks for a pause; whether your printer obeys is not known. The first run, with nothing fitted, is there to find out (step 4 below), and you look again at every pause.
- **Watch every run, ready to switch the printer off** if the pen presses hard, the holder shifts or anything comes near the frame. Cancel on the screen only while nothing is fitted: a canceled job may move the toolhead by itself, and nobody has seen what it does with a holder on.
- **Remove the pen, holder, paper and tape before normal printing.**

### What has been tried
- On a real printer, only the start moves (lower the bed, home) have been run, on a Bambu Lab X1 Carbon.
- The pause, where the printer stops for it, the printable pen holder, the touch test, the offset cross and a whole drawing have not been tried on any printer.
- Every other printer is untried from the first move. The tab says so and asks you to tick a box before it makes a job. Sending a pen job from OrcaSlicer has not been tried with any printer.
- On December 26, 2026, ten scripted checks of 0.3.0 passed inside OrcaSlicer 2.5.3 with an X1 Carbon profile: the pen jobs opened with Print plate on, and the holder model opened and sliced.

### How to install
Subscribe to Pen Plotter on Orca Cloud, sign in to OrcaSlicer 2.5.0 or later with the same account, then activate the plugin on the Plugins tab. The **Pen Plotter** tab then appears.

### Your first drawing
Select your printer in OrcaSlicer, then open the Pen Plotter tab and choose **Pen setup** if it is not already selected.

1. **Print a pen holder.** On an X1 Carbon, press **Open the holder model**. If OrcaSlicer asks how to open it, choose **Import geometry only**. Print it as it lies, in PLA, without supports. Tie the pen into its groove with two rubber bands or cable ties. Leave the holder off the printer until step 2. For another printer you need a holder of your own that keeps the pen still, lets it spring up by 1.5 mm or more and comes off by hand.
2. **Measure the pen.** Select your pen under **Pen**: the measurements are kept for that pen and printer preset.
   - With the pen and holder still off, lower the bed far enough to clear the pen, let the printer cool and switch it off.
   - Slide the holder onto the toolhead's front cover, just above where its front starts to curve. The pen sits on the right.
   - Move the toolhead slowly by hand into all four corners. The pen and the holder must not touch the lid, the door or the frame. If the pen comes near the lid, take the lid off.
   - Measure how far the pen tip sits below the nozzle tip, type it under **Tip below nozzle (mm)** and press **Save**. With a holder of your own, also enter where the pen tip sits from the nozzle, under **More pen settings**.
   - Mark where the holder sits with a strip of tape. Then take the holder off again.
3. **Choose the paper.** Set **Size** and **Orientation** to the sheet you will use. The whole sheet must lie flat on the bed, or the tab makes no job. A5 fits the X1 Carbon, A4 does not. Both tests draw in the middle of the sheet.
4. **Rehearse with nothing fitted.** Nobody has seen yet whether a printer waits at the pause. This run is your first look at yours: no pen, no holder and no paper for the whole run.

   In OrcaSlicer:
   - Save your open project first. The rehearsal takes its place, and OrcaSlicer may not offer to save it.
   - Press **Open the rehearsal** in the tab. It stays off until the measurement of step 2 is saved. If OrcaSlicer asks how to open the file, choose **Open as project**, then OK.
   - On Windows, wait until the tab says that the rehearsal is open. If it says that it has not opened, do not press Print plate. Elsewhere, open the file that the tab names with File > Open Project.
   - The plate in the Preview looks empty. That is normal.

   At the printer, for the rehearsal:
   1. **Leave everything off.** No pen, no holder and no paper, for the whole run. Empty the bed and let the printer cool.
   2. **Print plate.** If the send window offers bed leveling, flow calibration or timelapse, turn them off. Keep your hands out from here to the end.
   3. **Fit nothing. Watch the pause.** The printer should home, stop over the bed and say that it is paused. Wait two minutes, then resume. If it goes on before you resume, switch the printer off.
   4. **Say what it did.** Watch the run to its end, then answer the question in the tab, under Pen setup, step 4. Two minutes are a first look, not a proof: with a pen, too, watch the screen before you reach in.

   Back in the tab:
   - The question is whether the printer stopped, said that it is paused, and waited until you resumed. Answer after you have printed the rehearsal; the tab cannot see whether you did.
   - You can answer once the tab has seen the rehearsal open in OrcaSlicer. If it cannot read OrcaSlicer's window, which is always so outside Windows, it cannot see the opening either: it says so, and the answer is your own.
   - **Yes, it waited**: go on with step 5. Until you give this answer, the tab makes no job with a pen.
   - **No, or not sure**: do not fit a pen in this printer.
   - The answer is kept for the printer preset. The tab cannot tell machines apart: for a second printer with the same preset, open the rehearsal again.
5. **Draw the touch test.** Press **Open the touch test** and follow "At the printer, for every job with the pen" below. It draws ten short lines, each 0.15 mm lower than the last, with 1 to 10 small ticks beside them. If line 1 already marks, the holder shifts or the pen presses hard, switch the printer off. Otherwise, let it finish, choose the first line that left a mark and press **Use this line**.
   - **Did the test fail?** Choose **Line 1**, or **No line marked, or test stopped**, and press **Use this line**. That clears the touch height saved before, so that nothing is drawn with it.
   - **No line marked?** Do not lower the pen until it writes. Take the holder off and check that the pen writes by hand, that the holder sat firmly at your tape mark and that the paper was in the right place. Then measure again, save and repeat. Saving a measurement always asks for a new touch test, even when the number is the same.
   - **Line 1 already marked?** It marked above the height you measured, and the tab cannot know why. Take the holder off, check that it sat at your tape mark and the pen had not slipped, and measure again. If the number is the same, add 1 mm to it: the next test then starts higher. Save and repeat.
6. **Draw the offset cross.** Where the pen sits beside the nozzle is an estimate until you do this. Press **Open the offset cross** and follow the same steps at the printer. Place the paper as exactly as you can: an error there ends up in the correction. The job draws a cross in a 40 mm square, with a short line outside the square on the side at the front of the printer.
   - Take the paper off, fold it in half both ways and unfold it. Lay it with the drawing up and the short line toward you.
   - Type how far the center of the cross is from where the folds meet, in mm: X is positive to the right, Y is positive away from you, 0 if it is on the fold. Press **Correct the offset**.
   - Draw the cross once more on a new sheet to check it.
7. **Write.** Go to **Drawing** and type your text. A blue drawing fits. A red one cannot be made into a job, and the tab says why.
8. **Send it.** Press **Open in OrcaSlicer** and follow the steps for a job with the pen again.

### In OrcaSlicer, for every pen job
- Save your open project first. The pen job takes its place, and OrcaSlicer may not offer to save it.
- With a model on the plate, the tab asks before it goes on. If OrcaSlicer then asks how to open the file, choose **Open as project**, then OK. **Import geometry only** does not open a pen job. If it asks whether to save your project, answer that too.
- On Windows, wait until the tab says that the job is open. If it says that the job has not opened, do not press Print plate.
- The plate in OrcaSlicer's Preview looks empty, because OrcaSlicer does not draw pen lines. That is normal: the picture of the drawing is in the Pen Plotter tab. The window's title names the job that is open, such as pen_touch_calibration.gcode.

### At the printer, for every job with the pen
1. **Pen and holder off.** Empty the bed and let the printer cool. The printer homes first, and a fitted pen would hit the bed.
2. **Print plate.** If the send window offers bed leveling, flow calibration or timelapse, turn them off. Keep your hands out while the printer homes, moves over the bed and pauses.
3. **Fit the pen, then resume.** Go on only if the printer says it is paused and waits for you to resume. If you are not sure, cancel the job and fit nothing. Tape the paper flat where the tab's preview shows it, then put the holder back at your tape mark. The job asks the printer to stop with the pen over the paper, near its front edge. Nobody has seen yet where it really stops. If the tip hangs over the paper, it must be about 10 mm above it. If it is clearly closer, take the holder off, cancel the job and measure again. If it hangs anywhere else, you cannot check the height: take the holder off, cancel the job and do not draw. Otherwise take your hands out and resume. Stay and watch.
4. **Take it all off.** When the job has ended and nothing moves, remove the pen, holder, paper and tape before anything else runs on the printer.

Use tape, not clips: the pen travels low over the paper, 2 mm by default.

### Back to normal printing
Check that the toolhead and the bed are empty. In OrcaSlicer, press **Prepare**. It warns that the pen job will be closed: answer Yes, and you get a new, empty project. Then add your model, slice and print as usual.

### What it does
- Two single-line fonts, Script and Simplex, so the pen draws each letter once instead of outlining it. Turkish letters are included. A character the font lacks is left as a space, and the tab names it.
- Height, line spacing, alignment, margin and drawing speed. Long lines wrap.
- A4, A5, A6, postcard or custom paper, moved on the bed in 5 mm steps, as long as the whole sheet lies on it. The tab shows the bed from above, an estimate of where the pen can reach, where the pen tip should be at the pause, and how far the paper's corner is from the bed's corner.
- A list of common pens, none of them tried yet. Each pen keeps its own measurements for each printer preset. Two printers with one preset share them, so measure again when you change machines, or give each its own preset.
- A check of the job before the file is written, against your printer preset and your pen settings. It refuses heating and extrusion, homing after the pause for the pen, a pause with the pen's place beside the bed, sideways moves faster than your drawing speed while the pen is low, slanted moves into the paper, and places or heights outside your settings.
- It cannot see the printer. It does not know whether a pen is fitted, whether your measurements are right, how hard the pen presses, or whether the holder will hit anything.
- It cannot always see OrcaSlicer. It learns from the title of OrcaSlicer's window whether a job has opened. It can never read that title outside Windows, and on Windows it cannot if it does not find the window. Then it cannot tell whether the rehearsal opened. It says so and lets you answer all the same, so the answer is your own: say yes only if you opened the rehearsal, printed it and saw the printer wait. On no system can it see whether the rehearsal was printed.

### The pen holder
- A clip for the X1 Carbon's magnetic front cover, with a V-groove designed for round, hexagonal and triangular barrels of 7.5 to 13.5 mm, and two thin printed beams that act as a spring.
- Nobody has printed or fitted one yet. The grip, the groove and the 1.5 mm of spring travel are design values.
- OrcaSlicer 2.5.3 estimated 24 minutes and 6.9 g of PLA for an X1 Carbon with 0.20 mm layers, 7 of those minutes for preparation.
- Designed for this plugin and shipped under the same license, GPL-3.0-or-later. Its fit follows sizes measured on a community model of the cover, [Printables 768880](https://www.printables.com/model/768880) by chenwei, which is in the public domain. No part of that model is copied. The cover on your printer can differ. Do not draw with a holder that sits loose or shifts.

### Notes
- Text only. It does not import SVG files or pictures.
- The printer's preset must contain a pause command, or the tab refuses to make a job. It accepts M400 U1, M25, M601, PAUSE, and M0 or M1 standing alone. A pause with a time, such as M0 S10, is refused, because the printer would go on by itself. Some firmware ignores even a plain M0: that is what the rehearsal is for. The tab asks for a new one when the printer preset or its pause command changes. It does not notice another machine with the same preset.
- The touch test spans 1.35 mm from line 1 to line 10, and the holder is designed for 1.5 mm of spring travel. No printed holder has been measured, so watch the pen on every line.
- **Coming from 0.2.1 or earlier?** Pens saved there have to be set up again. Those versions could save a touch height nobody had measured, and correcting the offset doubled the error.
- The touch height belongs to one pen in one position. Fit the pen at another height and you need a new measurement and a new touch test.
- The job runs no bed leveling. The touch height is measured in the middle of the paper, so a large sheet on an uneven bed can come out fainter at one side.
- If OrcaSlicer is set to always import only the geometry of a 3MF file, a pen job cannot open. The tab then says that it has not opened: in its Preferences, let OrcaSlicer ask how to open such files, and press the button again.
- The job opens in OrcaSlicer by itself on Windows only. Elsewhere, the tab shows the file to open with File > Open Project. That way has not been tried.
- Nothing is uploaded: the text and the job stay on your computer until you send the job to your printer.
- Free and open source, GPL-3.0-or-later. Source, issues and releases on GitHub: [barismert98/orcaslicer-pen-plotter](https://github.com/barismert98/orcaslicer-pen-plotter)
- Fonts: the Hershey Fonts were originally created by Dr. A. V. Hershey while working at the U. S. National Bureau of Standards. The format of the font data was originally created by James Hurt, Cognition, Inc. The full terms ship with the plugin.

Drew something? Leave a comment with a photo, your printer and your pen. It helps to know what works.
