<p align="center"><img src="branding/logo-320.png" width="96" alt="Pen Plotter logo"></p>

# Pen Plotter

![The Pen Plotter tab with a short text on an A5 sheet](docs/images/tab-drawing.png)

Write on paper with your 3D printer. Type a label or a short note in OrcaSlicer, place it on the sheet, and open it as a job that moves a pen instead of printing plastic. The job switches the heaters off and extrudes nothing.

**Experimental: nobody has drawn on paper with it yet.** On a real printer, only the start moves (lower the bed, home) have been run, on a Bambu Lab X1 Carbon. The pause, the printable pen holder and every move with a pen are untried. Every other printer is untried from the first move. If you go first, watch every run, ready to switch the printer off.

See [How to Use](docs/HOW_TO_USE.md) for a step-by-step guide, settings reference, and troubleshooting.

## The first run is a rehearsal with nothing fitted

Nobody has seen yet whether a printer waits at the pause, so the first run is an empty one. The tab makes no job with a pen before you have done it.

Before it, follow **Pen setup** in the tab from the top: **1. Print a pen holder**, **2. Measure the pen**, **3. Choose the paper**. Measure the pen first: until its measurement is saved, **Open the rehearsal** in step 4 stays off. Then take the pen and holder off again, and rehearse:

1. **Leave everything off.** No pen, no holder and no paper, for the whole run. Empty the bed and let the printer cool.
2. **Print plate.** If the send window offers bed leveling, flow calibration or timelapse, turn them off. Keep your hands out from here to the end.
3. **Fit nothing. Watch the pause.** The printer should home, stop over the bed and say that it is paused. Wait two minutes, then resume. If it goes on before you resume, switch the printer off.
4. **Say what it did.** Watch the run to its end, then answer the question in the tab, under Pen setup, step 4. Two minutes are a first look, not a proof: with a pen, too, watch the screen before you reach in.

## At the printer, for every job with the pen

Only after the rehearsal. The tab then shows these steps instead of the ones above.

1. **Pen and holder off.** Empty the bed and let the printer cool. The printer homes first, and a fitted pen would hit the bed.
2. **Print plate.** If the send window offers bed leveling, flow calibration or timelapse, turn them off. Keep your hands out while the printer homes, moves over the bed and pauses.
3. **Fit the pen, then resume.** Go on only if the printer says it is paused and waits for you to resume. If you are not sure, cancel the job and fit nothing. Tape the paper flat where the tab's preview shows it, then put the holder back at your tape mark. The job asks the printer to stop with the pen over the paper, near its front edge. Nobody has seen yet where it really stops. If the tip hangs over the paper, it must be about 10 mm above it. If it is clearly closer, take the holder off, cancel the job and measure again. If it hangs anywhere else, you cannot check the height: take the holder off, cancel the job and do not draw. Otherwise take your hands out and resume. Stay and watch.
4. **Take it all off.** When the job has ended and nothing moves, remove the pen, holder, paper and tape before anything else runs on the printer.

[The guide](docs/PLUGIN.md) leads from the holder to a first drawing.

![The pen setup, step by step](docs/images/tab-pen-setup.png)

Requires OrcaSlicer 2.5.0 or later. To install, subscribe to Pen Plotter on Orca Cloud, sign in to OrcaSlicer with the same account and activate it on the Plugins tab. Your first drawing step by step, the settings and what has been checked are in [docs/PLUGIN.md](docs/PLUGIN.md).

## License and credits

Free and open source, GPL-3.0-or-later. See [LICENSE](LICENSE).

- **Pen holder.** Designed for this plugin and shipped with it under the same license. Nobody has printed or fitted one yet. Its fit follows sizes measured on a community model of the X1 Carbon's front cover, [Printables 768880](https://www.printables.com/model/768880) by chenwei, which is in the public domain. No part of that model is copied.
- **Fonts.** The Hershey Fonts were originally created by Dr. A. V. Hershey while working at the U. S. National Bureau of Standards. The format of the font data in this distribution was originally created by James Hurt, Cognition, Inc., 900 Technology Park Drive, Billerica, MA 01821. The full terms are in [LICENSE-hershey.txt](src/pen_plotter/core/font_data/LICENSE-hershey.txt).
