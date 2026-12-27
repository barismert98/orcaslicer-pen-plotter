# Changelog

## 0.3.0
Experimental: nobody has drawn on paper with this plugin yet. Version 1.0.0 waits for that: a printed holder, a pause that waits, both tests and one whole drawing, seen on a real printer.

If you used 0.2.1 or earlier
- Pens saved by those versions have to be set up again. They could save a touch height that nobody had measured.
- Fixed: **Correct the offset** moved the pen the wrong way and doubled the error.

Safer at the printer
- A pause that ends by itself, such as M0 S10, is refused, and so is a plain M400, which does not stop the printer.
- The first run is a rehearsal with nothing fitted, to see whether the printer waits at the pause. It has its own button and its own steps. The tab shows the steps for fitting a pen, and makes jobs with one, only after the rehearsal has opened in OrcaSlicer and you have said that the printer waited. Where the tab cannot read OrcaSlicer's window, which is always so outside Windows, it cannot see the opening: it says so, and the answer is yours. The answer is kept for the printer preset.
- The steps at the printer have a fixed place under the preview, and read the same in the tab and in every text.
- The job asks the printer to pause with the pen over the front of the paper, where you can see the gap. Before, the pen of the X1 Carbon holder would have hung in front of the bed. Where a printer really stops has not been seen yet.
- The whole sheet must lie on the bed, also on a round one. Before, the tab accepted A4 on an X1 Carbon, and placed A5 landscape 8 mm over the edge.
- A failed touch test clears the touch height saved before, and so does measuring the pen again, even when the number is the same.
- The touch test steps are 0.15 mm instead of 0.2 mm, 1.35 mm from the first line to the last. The holder is designed for 1.5 mm of spring travel; no printed one has been measured.
- When no line marks, the tab tells you to check the pen, the holder and the paper and to measure again, not to go lower.
- The check before a file is written is stricter. It also refuses sideways moves at travel speed while the pen is low, slanted moves into the paper, drawing and travel moves before homing, a pause with the pen's place beside the bed, a job that ends with the pen down, and a touch height that does not belong to your measurement.
- A printer other than the X1 Carbon that does not report its bed size is refused, and you tick a box before the tab makes a job for one.
- Fixed: the touch test could run with a placeholder height before you had measured your pen.

Clearer in OrcaSlicer
- The tab says a job is open only after OrcaSlicer's window names it, and tells you what to do when it has not opened.
- With a model on the plate, the tab first explains what OrcaSlicer may ask and which answer opens the job.
- The way back to normal printing: press Prepare and answer Yes.
- Fixed: after you selected another printer in OrcaSlicer, the tab could go on showing the first one.

Setup and preview
- The tab leads to a first drawing in order: print a holder, measure the pen, choose the paper, rehearse, draw the touch test, draw the offset cross, write.
- **Open the holder model** puts the X1 Carbon pen holder into OrcaSlicer. Until now it was not reachable from the tab.
- The offset cross has a short line on the side at the front of the printer, so a sheet turned around cannot reverse the correction.
- The preview shows an estimate of where the pen can reach, also on round beds, where the pen tip should be at the pause, which side is the front, and how far the paper's corner is from the bed's corner.
- Fixed: tracing the paper outline was refused on round beds, and elsewhere it could leave the paper's edge. It now follows the edge as far as the pen reaches and goes straight on to the next part.

## 0.2.1
- First public release, with the GPL-3.0-or-later license.
- New logo.

## 0.2.0
- A pen list, grouped by barrel diameter. Each pen keeps its own calibration on each printer.
- A pen holder for the X1 Carbon's front cover, and starting values that match it.
- The paper starts in the middle of the area that both the pen and the nozzle can reach.

## 0.1.1
- Pen calibration is easier to find in the tab.

## 0.1.0
- Text in two single-line fonts, Script and Simplex, with Turkish letters.
- Paper sizes and placement on the bed.
- A pause to fit the pen after homing, a touch test and an offset cross.
