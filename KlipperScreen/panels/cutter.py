import logging
import gi
import functools

from ks_includes.screen_panel import ScreenPanel
from ks_includes.KlippyGcodes import KlippyGcodes
#from ks_includes.widgets.keypad import Keypad
from ks_includes.widgets.numeric_keypad import NumericKeypad

from gi.repository import Gtk

gi.require_version("Gtk", "3.0")


class Panel(ScreenPanel):
    def __init__(self, screen, title, **kwargs):
        super().__init__(screen, title or "CUT Panel")
        self.test_flag = True
        self.labels = {}
        self.settings = {
            "cut_speed": 10,
            "cut_accel": 500,
            "cut_distance": 1
        }
        self.numpad_visible = False

        self.grid = Gtk.Grid(row_homogeneous=True, column_homogeneous=True)
        if self._screen.vertical_mode:
            self.grid.attach(self.create_main_panel(), 0, 0, 1, 3)
            self.grid.attach(self.create_right_panel(), 0, 3, 1, 2)
        else:
            self.grid.attach(self.create_main_panel(), 0, 0, 1, 1)
            self.grid.attach(self.create_right_panel(), 1, 0, 1, 1)

        self.content.add(self.grid)

    def create_main_panel(self):
        self.labels["move_menu"] = Gtk.Grid()

        btn_pos = self._gtk.Button("arrow-right", "CUT+", "color2")
        btn_neg = self._gtk.Button("arrow-left", "CUT-", "color3")
        btn_cutter_home = self._gtk.Button("home", "Cutter Home", "color3")

        btn_pos.connect("clicked", self.move_relative, 1)
        btn_neg.connect("clicked", self.move_relative, -1)
        btn_cutter_home.connect("clicked", self.cutter_homing)

        self.labels["move_menu"].attach(btn_pos, 2, 1, 2, 1)
        self.labels["move_menu"].attach(btn_neg, 0, 1, 2, 1)
        self.labels["move_menu"].attach(btn_cutter_home, 0, 4, 4, 1)

        # Add labels below for distance, speed, accel
        self.labels["cut_distance"] = Gtk.Label(label=f"D={self.settings['cut_distance']}")
        self.labels["cut_speed"] = Gtk.Label(label=f"S={self.settings['cut_speed']}")
        self.labels["cut_accel"] = Gtk.Label(label=f"A={self.settings['cut_accel']}")

        self.labels["move_menu"].attach(self.labels["cut_distance"], 0, 2, 1, 1)
        self.labels["move_menu"].attach(self.labels["cut_speed"], 1, 2, 1, 1)
        self.labels["move_menu"].attach(self.labels["cut_accel"], 2, 2, 1, 1)
        
        self.labels["cut_pos"] = Gtk.Label(label="Position: 0.00")
        self.labels["move_menu"].attach(self.labels["cut_pos"], 0, 3, 3, 1)  # 3칸 폭으로 중앙 정렬


        return self.labels["move_menu"]

    def create_right_panel(self):
        btn_speed = self._gtk.Button("CUT S=", "Speed", "color11")
        btn_accel = self._gtk.Button("CUT A=", "Accel", "color11")
        btn_distance = self._gtk.Button("CUT D=", "Distance", "color11")

        btn_speed.connect("clicked", self.show_keypad, "speed")
        btn_accel.connect("clicked", self.show_keypad, "accel")
        btn_distance.connect("clicked", self.show_keypad, "distance")

        btn_rel = self._gtk.Button("CUT R", "Relative Move", "color12")
        btn_abs = self._gtk.Button("CUT D", "Absolute Move", "color12")

        btn_rel.connect("clicked", self.move_relative, 1)
        btn_abs.connect("clicked", self.send_cut_absolute_move_btn)

        right = Gtk.Grid(row_homogeneous=True, column_homogeneous=True)

        right.attach(btn_speed, 2, 0, 2, 1)
        right.attach(btn_accel, 4, 0, 2, 1)
        right.attach(btn_distance, 0, 0, 2, 1)

        right.attach(btn_rel, 0, 1, 3, 1)
        right.attach(btn_abs, 3, 1, 3, 1)

        return right

    def update_setting_labels(self):
        self.labels["cut_distance"].set_text(f"D={self.settings['cut_distance']}")
        self.labels["cut_speed"].set_text(f"S={self.settings['cut_speed']}")
        self.labels["cut_accel"].set_text(f"A={self.settings['cut_accel']}")

        
    def show_keypad(self, widget, param_type):
        def on_value_entered(value):
            self.settings[f"cut_{param_type}"] = value
            self.hide_keypad()
            self.update_setting_labels()

        if "keypad" in self.labels:
            self.grid.remove(self.labels["keypad"])

        self.labels["keypad"] = NumericKeypad(self._screen, on_value_entered, self.hide_keypad)

        if self._screen.vertical_mode:
            top = self.grid.get_child_at(0, 0)
            bottom = self.grid.get_child_at(0, 3)
            self.grid.remove(top)
            self.grid.remove(bottom)
            self.grid.attach(top, 0, 0, 1, 2)
            self.grid.attach(self.labels["keypad"], 0, 2, 1, 2)
        else:
            self.grid.remove_column(1)
            self.grid.attach(self.labels["keypad"], 1, 0, 1, 1)

        self.grid.show_all()
        self.numpad_visible = True

    def hide_keypad(self, widget=None):
        if self.numpad_visible:
            self.grid.remove(self.labels["keypad"])
            self.grid.attach(self.create_right_panel(), 1, 0, 1, 1)
            self.grid.show_all()
            self.numpad_visible = False

    def move_relative(self, widget, direction):
        distance = self.settings.get("cut_distance", 1)
        spd = self.settings.get("cut_speed", 10)
        acc = self.settings.get("cut_accel", 500)
        cmd = f"CUT R={distance * direction} S={spd} A={acc}"
        self._screen._ws.klippy.gcode_script(cmd)
        #self.update_position_label()

    def send_cut_absolute_move_btn(self, widget):
        value = self.settings.get("cut_distance", 1)
        self.send_cut_absolute_move(value)

    def send_cut_absolute_move(self, value):
        spd = self.settings.get("cut_speed", 10)
        acc = self.settings.get("cut_accel", 500)
        cmd = f"CUT D={value} S={spd} A={acc}"
        self._screen._ws.klippy.gcode_script(cmd)
        #self.update_position_label()
    
    def cutter_homing(self, widget):
        script = "CUT HOME=1\nCUT HOME=1"
        self._screen._ws.klippy.gcode_script(script)

    def update_position_label(self):
        try:
            cutter_pos = self._printer.get_stat("gcode_macro _EXT_AXIS_STA", "cutter_pos")
            self.labels["cut_pos"].set_text(f"Position: {cutter_pos:.2f}")
        except Exception as e:
            self.labels["cut_pos"].set_text("Position: --")
            
    def process_update(self, action, data):
        if action != "notify_status_update":
            return
        if "gcode_macro _EXT_AXIS_STA" in data and "cutter_pos" in data["gcode_macro _EXT_AXIS_STA"]:
            cutter_pos = data["gcode_macro _EXT_AXIS_STA"]["cutter_pos"]
            self.labels["cut_pos"].set_text(f"Position: {cutter_pos:.2f}")
            #logging.info(f"Cutter position updated: {cutter_pos:.2f}")