import logging
import gi
import functools

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Pango
from ks_includes.widgets.autogrid import AutoGrid
from ks_includes.KlippyGtk import find_widget

from ks_includes.screen_panel import ScreenPanel
from ks_includes.KlippyGcodes import KlippyGcodes
#from ks_includes.widgets.keypad import Keypad
from ks_includes.widgets.numeric_keypad import NumericKeypad

from gi.repository import Gtk

gi.require_version("Gtk", "3.0")


class Panel(ScreenPanel):
    def __init__(self, screen, title, **kwargs):
        super().__init__(screen, title or "Extruder Cal. Panel")
        self.labels = {}
        self.current_extruder = self._printer.get_stat("toolhead", "extruder")
        macros = self._printer.get_config_section_list("gcode_macro ")
        self.load_filament = any("LOAD_FILAMENT" in macro.upper() for macro in macros)
        self.unload_filament = any("UNLOAD_FILAMENT" in macro.upper() for macro in macros)
        self.extrude_cnt = 0
        
        self.settings = {
            "calibration_spd": 10,
            #"cut_accel": 500,
            "calibration_dist": 1,
            "calibration_toolnum": 0,
            "calibration_lengcmd": 10,
            "calibration_lengact": 10,
            "calibration_currentrev": 0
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

        btn_pos.connect("clicked", self.move_relative, 1)
        btn_neg.connect("clicked", self.move_relative, -1)

        #self.labels["move_menu"].attach(btn_pos, 2, 1, 2, 1)
        #self.labels["move_menu"].attach(btn_neg, 0, 1, 2, 1)

        # Add labels below for distance, speed, accel
        self.labels["calibration_dist"] = Gtk.Label(label=f"D={self.settings['calibration_dist']}")
        self.labels["calibration_spd"] = Gtk.Label(label=f"S={self.settings['calibration_spd']}")
        #self.labels["cut_accel"] = Gtk.Label(label=f"A={self.settings['cut_accel']}")

        self.labels["move_menu"].attach(self.labels["calibration_dist"], 0, 2, 1, 1)
        self.labels["move_menu"].attach(self.labels["calibration_spd"], 1, 2, 1, 1)
        #self.labels["move_menu"].attach(self.labels["cut_accel"], 2, 2, 1, 1)
        
        self.labels["calibration_pos"] = Gtk.Label(label="Extrude Count: 0.00")
        self.labels["move_menu"].attach(self.labels["calibration_pos"], 0, 3, 3, 1)  # 3칸 폭으로 중앙 정렬

        # 압출 패널 추가 (row 4부터 시작)
        extrude_box = self.create_extrude_panel()
        self.labels["move_menu"].attach(extrude_box, 0, 4, 4, 2)

        return self.labels["move_menu"]
    
    def create_extrude_panel(self):
        extrude_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        button_box = Gtk.Box(spacing=5)

        self.buttons = {
            'extrude': self._gtk.Button("extrude", _("Extrude"), "color4"),
            'retract': self._gtk.Button("retract", _("Retract"), "color1"),
            'temperature': self._gtk.Button("heat-up", _("Temperature"), "color4"),
        }
        self.buttons['extrude'].connect("clicked", self.check_min_temp, "extrude", "+")
        self.buttons['retract'].connect("clicked", self.check_min_temp, "extrude", "-")
        self.buttons['temperature'].connect("clicked", self.menu_item_clicked, {"panel": "temperature"})

        # 버튼 UI 배치
        for key in ['extrude', 'retract', 'temperature']:
            button_box.pack_start(self.buttons[key], True, True, 0)

        extrude_box.pack_start(button_box, False, False, 0)


        # 익스트루더 선택 (T0, T1 등)
        tool_box = Gtk.Box(spacing=5)
            
        self.extruder_buttons = {}  # 딕셔너리로 초기화

        for extruder in self._printer.get_tools():
            if self._printer.extrudercount == 1:
                extruder_btn = self._gtk.Button("extruder", "")
            else:
                n = self._printer.get_tool_number(extruder)
                extruder_btn = self._gtk.Button(f"extruder-{n}", f"T{n}")
                extruder_btn.connect("clicked", self.change_extruder, extruder)

            if extruder == self.current_extruder:
                extruder_btn.get_style_context().add_class("button_active")

            tool_box.pack_start(extruder_btn, True, True, 0)
            self.extruder_buttons[extruder] = extruder_btn  # 저장
            
            

        extrude_box.pack_start(tool_box, False, False, 0)
        return extrude_box

    def create_right_panel(self):
        right = Gtk.Grid()
        right.set_row_spacing(3)
        right.set_column_spacing(3)

        btns = [
            self._gtk.Button("CUT D=", "Distance", "color1", scale=0.2),
            self._gtk.Button("CUT S=", "Speed", "color1", scale=0.2),
            self._gtk.Button("CUT D=", "Tool", "color1", scale=0.2),
            self._gtk.Button("CUT D=", "CMD", "color1", scale=0.2),
            self._gtk.Button("CUT D=", "Act", "color1", scale=0.2),
            self._gtk.Button("CUT R", "Relative Move", "color12"),
            self._gtk.Button("CUT D", "Absolute Move", "color12"),
            self._gtk.Button("CUT D=", "cr rev", "color1", scale=0.2),
            self._gtk.Button("CUT D=", "apply", "color1", scale=0.2),
        ]
                
        self.labels["calibration_toolnum"] = Gtk.Label(label=f"T: {self.settings['calibration_toolnum']}")
        self.labels["calibration_lengcmd"] = Gtk.Label(label=f"cmd: {self.settings['calibration_lengcmd']}")
        self.labels["calibration_lengact"] = Gtk.Label(label=f"act: {self.settings['calibration_lengact']}")
        self.labels["calibration_currentrev"] = Gtk.Label(label=f"{self.settings['calibration_currentrev']}")

        # 이벤트 연결은 각 버튼 따로
        btns[0].connect("clicked", self.show_keypad, "distance")
        btns[1].connect("clicked", self.show_keypad, "speed")
        btns[2].connect("clicked", self.show_keypad, "toolnumber")
        btns[3].connect("clicked", self.show_keypad, "cmdlength")
        btns[4].connect("clicked", self.show_keypad, "actlength")
        btns[5].connect("clicked", self.move_relative, 1)
        btns[6].connect("clicked", self.send_cut_absolute_move_btn)
        btns[7].connect("clicked", self.send_current_rotation_distance)
        btns[8].connect("clicked", self.send_rotation_dist)

        # 3열씩 나열
        #for i, btn in enumerate(btns):
        #    col = i % 3
        #    row = i // 3
        #    right.attach(btn, col, row, 1, 1)
        right.attach(btns[0], 0, 0, 2, 1) #distance
        right.attach(btns[1], 2, 0, 2, 1) #speed
        right.attach(btns[2], 0, 1, 2, 1) #tool
        right.attach(btns[3], 2, 1, 2, 1) #cmd
        right.attach(btns[4], 4, 1, 2, 1) #actual
        #right.attach(btns[5], 0, 2, 2, 1) #rel
        #right.attach(btns[6], 2, 2, 2, 1) #abs
        
        right.attach(self.labels["calibration_toolnum"], 0, 3, 2, 1)
        right.attach(self.labels["calibration_lengcmd"], 2, 3, 2, 1)
        right.attach(self.labels["calibration_lengact"], 4, 3, 2, 1)
        
        right.attach(btns[7], 0, 4, 2, 1) #actual
        right.attach(btns[8], 4, 4, 2, 1) #apply
        right.attach(self.labels["calibration_currentrev"], 2, 4, 2, 1)

        return right

    def update_setting_labels(self):
        self.labels["calibration_dist"].set_text(f"D={self.settings['calibration_dist']}")
        self.labels["calibration_spd"].set_text(f"S={self.settings['calibration_spd']}")
        self.labels["calibration_toolnum"].set_text(f"T: {self.settings['calibration_toolnum']}")
        self.labels["calibration_lengcmd"].set_text(f"cmd: {self.settings['calibration_lengcmd']}")
        self.labels["calibration_lengact"].set_text(f"act: {self.settings['calibration_lengact']}")
        #self.labels["cut_accel"].set_text(f"A={self.settings['cut_accel']}")

        
    def show_keypad(self, widget, param_type):
        def on_value_entered(value):
            if param_type == "speed":
                self.settings["calibration_spd"] = value
            elif param_type == "distance":
                self.settings["calibration_dist"] = value
            elif param_type == "toolnumber":
                self.settings["calibration_toolnum"] = value
            elif param_type == "cmdlength":
                self.settings["calibration_lengcmd"] = value
            elif param_type == "actlength":
                self.settings["calibration_lengact"] = value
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
        distance = self.settings.get("calibration_dist", 1)
        spd = self.settings.get("calibration_spd", 10)
        #acc = self.settings.get("cut_accel", 500)
        cmd = f"CUT R={distance * direction} S={spd}"
        self._screen._ws.klippy.gcode_script(cmd)
        self.update_position_label()

    def send_cut_absolute_move_btn(self, widget):
        value = self.settings.get("calibration_dist", 1)
        self.send_cut_absolute_move(value)

    def send_cut_absolute_move(self, value):
        spd = self.settings.get("calibration_spd", 10)
        #acc = self.settings.get("cut_accel", 500)
        cmd = f"CUT D={value} S={spd}"# A={acc}"
        self._screen._ws.klippy.gcode_script(cmd)
        self.update_position_label()

    def update_position_label(self):
        try:
            #cutter_pos = self._printer.get_stat("gcode_macro _EXT_AXIS_STA", "cutter_pos")
            self.labels["calibration_pos"].set_text(f"Extrude Count: {self.extrude_cnt:.2f}")
        except Exception as e:
            self.labels["calibration_pos"].set_text("Extrude Count: --")
            
            
    def check_min_temp(self, widget, method, direction):
        temp = float(self._printer.get_stat(self.current_extruder, 'temperature'))
        target = float(self._printer.get_stat(self.current_extruder, 'target'))
        min_extrude_temp = float(self._printer.config[self.current_extruder].get('min_extrude_temp', 170))
        if temp < min_extrude_temp:
            if target > min_extrude_temp:
                self._screen._send_action(
                    widget, "printer.gcode.script",
                    {"script": f"M109 S{target}"}
                )
        if method == "extrude":
            self.extrude(widget, direction)
            
    def change_extruder(self, widget, extruder):
        logging.info(f"Changing extruder to {extruder}")
        for tool in self._printer.get_tools():
            logging.info(f"tool:{tool}")
            self.labels[tool].get_style_context().remove_class("button_active")
        logging.info(f"self.labels:{self.labels}")
        self.labels[extruder].get_style_context().add_class("button_active")
        self._screen._send_action(widget, "printer.gcode.script",
                                  {"script": f"T{self._printer.get_tool_number(extruder)}"})
        
    def extrude(self, widget, direction):
        distance = self.settings.get("calibration_dist", 1)
        speed = self.settings.get("calibration_spd", 10)
        feedrate = int(speed * 60)
        self._screen._ws.klippy.gcode_script(KlippyGcodes.EXTRUDE_REL)
        self._screen._send_action(widget, "printer.gcode.script",
                                  {"script": f"G1 E{direction}{distance} F{feedrate}"})

        sign = 1 if direction == "+" else -1
        self.extrude_cnt += sign * distance
        self.update_position_label()

    def enable_buttons(self, enable):
        for button in self.buttons:
            if button in ("pressure", "retraction", "spoolman", "temperature"):
                continue
            self.buttons[button].set_sensitive(enable)

    def activate(self):
        self.enable_buttons(self._printer.state in ("ready", "paused"))
        
    def process_update(self, action, data):
        if action == "notify_gcode_response":
            logging.info(f"######### response action:{action}, data:{data}")
            if "action:cancel" in data or "action:paused" in data:
                self.enable_buttons(True)
            elif "action:resumed" in data:
                self.enable_buttons(False)
            return
        if action != "notify_status_update":
            return
        for x in self._printer.get_tools():
            if x in data:
                self.update_temp(
                    x,
                    self._printer.get_stat(x, "temperature"),
                    self._printer.get_stat(x, "target"),
                    self._printer.get_stat(x, "power"),
                )
        if "current_extruder" in self.labels:
            self.labels["current_extruder"].set_label(self.labels[self.current_extruder].get_label())
        
        if ("toolhead" in data and "extruder" in data["toolhead"] and
                data["toolhead"]["extruder"] != self.current_extruder):
            for extruder in self._printer.get_tools():
                self.extruder_buttons[extruder].get_style_context().remove_class("button_active")
            self.current_extruder = data["toolhead"]["extruder"]
            self.extruder_buttons[self.current_extruder].get_style_context().add_class("button_active")
            if "current_extruder" in self.labels:
                self.labels["current_extruder"].set_label(
                    find_widget(self.extruder_buttons[self.current_extruder], Gtk.Label).get_text()
                )


    def update_temp(self, extruder, temp, target, power):
        if not temp:
            return
        new_label_text = f"{temp or 0:.0f}"
        if target:
            new_label_text += f"/{target:.0f}"
        new_label_text += "°\n"
        if self._show_heater_power and power:
            new_label_text += f" {power * 100:.0f}%"
        find_widget(self.extruder_buttons[extruder], Gtk.Label).set_text(new_label_text)
        
    def send_rotation_dist(self, widget):
        toolnum = self.settings["calibration_toolnum"]
        cmdleng = self.settings['calibration_lengcmd']
        actleng = self.settings['calibration_lengact']
        tool_number = f"Tool number:\t\t{toolnum}\n"
        command_length = f"Command length:\t{cmdleng}\n"
        actual_length = f"Actual length:\t\t{actleng}\n"

            
        script = f"CHANGE_ROTATION_DISTANCE TOOLNUM={toolnum} CMDDIST={cmdleng} REALDIST={actleng}"
        #logging.info(f"############## no xyz~~ {script}")
    
        test3 = self._screen._confirm_send_action(
            widget,
            _("\tApply?") + f"\n\nChange Extruder Rotation\n\n" + tool_number + command_length + actual_length,
            "printer.gcode.script",
            {"script": script}
        )
        
    def send_current_rotation_distance(self, widget):
        #current_rotation = self._printer.get_stat("gcode_macro _USER_VARIABLE", "rot_dist_t0")
        current_rotation = self._printer.get_stat("save_variables", "variables").get('rot_dist_t0')
        self.labels["calibration_currentrev"].set_text(f"{current_rotation:.2f}")
        #logging.info(f"Current rotation distance for T0: {current_rotation}")
