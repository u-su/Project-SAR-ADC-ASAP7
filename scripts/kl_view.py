# KLayout viewer macro: klayout -e -rm scripts/kl_view.py
#   KL_GDS  layout to open
#   KL_BOX  optional zoom box x1,y1,x2,y2 in um
# Opens the layout with the ASAP7 layer colours, maximised, all hierarchy levels visible.
import os
import pya
tech = os.path.join(os.environ.get("PDK_ROOT", "/foss/pdks"), "asap7", "libs.tech", "klayout", "tech")
mw = pya.Application.instance().main_window()
mw.showMaximized()
view = mw.load_layout(os.environ["KL_GDS"], 1).view()
view.load_layer_props(os.path.join(tech, "asap7.lyp"))
view.max_hier()
box = os.environ.get("KL_BOX")
if box:
    x1, y1, x2, y2 = [float(t) for t in box.split(",")]
    view.zoom_box(pya.DBox(x1, y1, x2, y2))
else:
    view.zoom_fit()
