import tkinter as tk   #gui lib
from tkinter import ttk, filedialog, simpledialog   #button(widgets),fileopen,inputpopup
from tkinter.scrolledtext import ScrolledText    
import time, os, copy    #os=filepath


# MIPS SIMULATOR

class MIPSSimulator:
    def __init__(self):
         
        self.reset()

    def reset(self):
        self.registers = {f"$t{i}": 0 for i in range(10)}
        self.registers.update({f"$s{i}": 0 for i in range(8)})
        self.registers.update({"$v0": 0, "$a0": 0})
        self.pc = 0
        self.program = []
        self.output = []
        self.trace = []
        self.breakpoints = set()
        self.pipeline = {"IF": None, "ID": None, "EX": None, "MEM": None, "WB": None}
        self.history = []

    def load_program(self, text: str):
        self.program = [
            ln.strip()
            for ln in text.splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        self.pc = 0
        self.output = []
        self.trace = []
        self.history = []
        self.pipeline = {"IF": None, "ID": None, "EX": None, "MEM": None, "WB": None}

    def _save_state(self):
        self.history.append(
            {
                "pc": self.pc,
                "registers": copy.deepcopy(self.registers), #independent copy
                "trace_len": len(self.trace),
                "output_len": len(self.output),
                "pipeline": copy.deepcopy(self.pipeline),
            }
        )

    def step_back(self):
        if not self.history:
            return False
        s = self.history.pop()
        self.pc = s["pc"]
        self.registers = s["registers"]
        self.trace = self.trace[: s["trace_len"]]
        self.output = self.output[: s["output_len"]]
        self.pipeline = s["pipeline"]
        return True

    def _advance_pipeline(self, ins):
        self.pipeline["WB"] = self.pipeline["MEM"]
        self.pipeline["MEM"] = self.pipeline["EX"]
        self.pipeline["EX"] = self.pipeline["ID"]
        self.pipeline["ID"] = self.pipeline["IF"]
        self.pipeline["IF"] = ins

    def step(self):
        if self.pc >= len(self.program):
            return False
        if self.pc in self.breakpoints:
            return False
        self._save_state()
        ins = self.program[self.pc]
        self._advance_pipeline(ins)
        self.trace.append(f"PC {self.pc}: {ins}")
        self.execute(ins)
        self.pc += 1
        return True

    def toggle_breakpoint(self, lineno: int):
        if lineno in self.breakpoints:
            self.breakpoints.remove(lineno)
        else:
            self.breakpoints.add(lineno)

    def execute(self, ins_line: str):
        parts = ins_line.replace(",", " ").split()
        if not parts:
            return
        op = parts[0]
        try:
            if op == "li":
                reg, val = parts[1], int(parts[2])
                self.registers[reg] = val
            elif op == "add":
                rd, rs, rt = parts[1], parts[2], parts[3]
                self.registers[rd] = self.registers[rs] + self.registers[rt]
            elif op == "addi":
                rd, rs, imm = parts[1], parts[2], int(parts[3])
                self.registers[rd] = self.registers[rs] + imm
            elif op == "sub":
                rd, rs, rt = parts[1], parts[2], parts[3]
                self.registers[rd] = self.registers[rs] - self.registers[rt]
            elif op == "print":
                self.output.append(str(self.registers.get(parts[1], 0)))
            elif op == "sys_print":
                txt = ins_line.split(" ", 1)[1].strip()
                if txt.startswith('"') and txt.endswith('"'):
                    self.output.append(txt[1:-1])
                else:
                    self.output.append(txt)
            elif op == "jmp":
                t = int(parts[1])
                if 0 <= t < len(self.program):
                    self.pc = t - 1
            else:
                self.output.append(f"Unknown MIPS op: {op}")
        except Exception as e:
            self.output.append(f"Error executing '{ins_line}': {e}")

# --------------------------
# 8085 SIMULATOR (PATCHED)
# --------------------------
class Sim8085:
    def __init__(self):
        self.reset()

    def reset(self):
        self.registers = {r: 0 for r in ["A", "B", "C", "D", "E", "H", "L"]}
        self.flags = {"Z": 0, "S": 0, "CY": 0}
        self.memory = [0] * 0x10000     #64kb mem
        self.io_ports = {}
        self.pc = 0
        self.program = []
        self.output = []
        self.trace = []
        self.breakpoints = set()
        self.history = []

    def load_program(self, text: str):
        self.program = [
            ln.strip()
            for ln in text.splitlines()
            if ln.strip() and not ln.strip().startswith(";")
        ]
        self.pc = 0
        self.output = []
        self.trace = []
        self.io_ports = {}
        self.history = []

    def _save_state(self):
        self.history.append(
            {
                "pc": self.pc,
                "registers": copy.deepcopy(self.registers),
                "flags": copy.deepcopy(self.flags),
                "memory": self.memory[:],
                "io_ports": copy.deepcopy(self.io_ports),
                "output_len": len(self.output),
                "trace_len": len(self.trace),
            }
        )

    def step_back(self):
        if not self.history:
            return False
        s = self.history.pop()
        self.pc = s["pc"]
        self.registers = s["registers"]
        self.flags = s["flags"]
        self.memory = s["memory"]
        self.io_ports = s["io_ports"]
        self.output = self.output[: s["output_len"]]
        self.trace = self.trace[: s["trace_len"]]
        return True

    def step(self):
        if self.pc >= len(self.program):
            return False
        if self.pc in self.breakpoints:
            return False
        self._save_state()
        ln = self.program[self.pc]
        self.trace.append(f"PC {self.pc}: {ln}")
        self.execute(ln)
        self.pc += 1
        return True

    def set_flags_from_a(self):
        a = self.registers["A"] & 0xFF
        self.flags["Z"] = 1 if a == 0 else 0
        self.flags["S"] = 1 if (a & 0x80) != 0 else 0

    def toggle_breakpoint(self, lineno: int):
        if lineno in self.breakpoints:
            self.breakpoints.remove(lineno)
        else:
            self.breakpoints.add(lineno)

    def execute(self, ins_line: str):
        # strip inline comments
        clean = ins_line.split(";")[0].strip()
        if not clean:
            return
        p = clean.replace(",", " ").split()
        if not p:
            return
        op = p[0].upper()

        try:
            if op == "MVI":
                reg = p[1].upper()
                val = int(p[2])
                self.registers[reg] = val & 0xFF

            elif op == "MOV":
                self.registers[p[1].upper()] = self.registers[p[2].upper()]

            elif op == "ADD":
                r = p[1].upper()
                res = self.registers["A"] + self.registers[r]
                self.flags["CY"] = 1 if res > 0xFF else 0
                self.registers["A"] = res & 0xFF
                self.set_flags_from_a()

            elif op == "ADI":
                val = int(p[1])
                res = self.registers["A"] + val
                self.flags["CY"] = 1 if res > 0xFF else 0
                self.registers["A"] = res & 0xFF
                self.set_flags_from_a()

            elif op == "SUB":
                r = p[1].upper()
                res = self.registers["A"] - self.registers[r]
                self.flags["CY"] = 1 if res < 0 else 0
                self.registers["A"] = res & 0xFF
                self.set_flags_from_a()

            elif op == "OUT":
                token = p[1].upper().rstrip("H")
                port = int(token, 16)
                self.io_ports[port] = self.registers["A"]

            elif op == "IN":
                token = p[1].upper().rstrip("H")
                port = int(token, 16)
                self.registers["A"] = self.io_ports.get(port, 0)

            elif op == "STA":
                token = p[1].upper().rstrip("H")
                addr = int(token, 16)
                self.memory[addr] = self.registers["A"]

            elif op == "LDA":
                token = p[1].upper().rstrip("H")
                addr = int(token, 16)
                self.registers["A"] = self.memory[addr]

            elif op == "PRINT":
                if len(p) >= 2 and p[1].upper() == "A":
                    self.output.append(str(self.registers["A"]))
                else:
                    rest = clean.split(" ", 1)[1].strip()
                    if rest.startswith('"') and rest.endswith('"'):
                        self.output.append(rest[1:-1])
                    else:
                        self.output.append(rest)

            elif op == "JMP":
                t = int(p[1])
                if 0 <= t < len(self.program):
                    self.pc = t - 1

            else:
                self.output.append(f"Unknown 8085 op: {op}")

        except Exception as e:
            self.output.append(f"Error executing '{ins_line}': {e}")

# GUI APPLICATION

class DualSimulatorApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Simulator Suite — MIPS & 8085 (Application Mode)")
        self.geometry("1250x800")

        self.mips = MIPSSimulator()
        self.x85 = Sim8085()

        # Elevator application
        self.elev_sim = Sim8085()
        self.elev_current_floor = 0
        self.elev_target_floor = 0
        self.elev_door_open = True
        self.elev_moving = False
        self.elev_max_floor = 3

        self.create_widgets()
        self.create_menu()
        self.current_file = None

    def create_widgets(self):
        self.tab = ttk.Notebook(self)
        self.tab.pack(fill="both", expand=True)

        self.create_mips_tab()
        self.create_8085_tab()
        self.create_elevator_tab()

        bottom = ttk.Frame(self)
        bottom.pack(fill="x")
        ttk.Label(bottom, text="Log:").pack(anchor="w")
        self.log_txt = ScrolledText(bottom, height=6)
        self.log_txt.pack(fill="x")
        self.status_var = tk.StringVar(value="Ready")
        status_bar = ttk.Label(
            self, textvariable=self.status_var, relief="sunken", anchor="w"
        )
        status_bar.pack(fill="x")

    def create_menu(self):
        menubar = tk.Menu(self)

        filem = tk.Menu(menubar, tearoff=0)
        filem.add_command(label="New MIPS", command=self.new_mips)
        filem.add_command(label="New 8085", command=self.new_8085)
        filem.add_command(label="Open...", command=self.open_file)
        filem.add_command(label="Save", command=self.save_file)
        filem.add_command(label="Export Trace...", command=self.export_trace)
        filem.add_separator()
        filem.add_command(label="Exit", command=self.quit)
        menubar.add_cascade(label="File", menu=filem)

        runm = tk.Menu(menubar, tearoff=0)
        runm.add_command(label="Run MIPS", command=self.mips_run)
        runm.add_command(label="Step MIPS", command=self.mips_step)
        runm.add_command(label="Step Back MIPS", command=self.mips_step_back)
        runm.add_separator()
        runm.add_command(label="Run 8085", command=self.x85_run)
        runm.add_command(label="Step 8085", command=self.x85_step)
        runm.add_command(label="Step Back 8085", command=self.x85_step_back)
        menubar.add_cascade(label="Run", menu=runm)

        templ = tk.Menu(menubar, tearoff=0)
        templ.add_command(label="Traffic Light (MIPS)", command=self.load_mips_traffic)
        templ.add_command(label="Traffic Light (8085)", command=self.load_x85_traffic)
        templ.add_command(label="Caesar Cipher (MIPS)", command=self.load_mips_caesar)
        menubar.add_cascade(label="Templates", menu=templ)

        self.config(menu=menubar)

    # ------------- MIPS TAB -------------
    def create_mips_tab(self):
        frame = ttk.Frame(self.tab)
        self.tab.add(frame, text="MIPS")

        left = ttk.Frame(frame)
        left.pack(side="left", fill="both", expand=True)

        ttk.Label(left, text="MIPS Code:").pack(anchor="nw")
        self.mips_code = ScrolledText(left)
        self.mips_code.pack(fill="both", expand=True)

        btns = ttk.Frame(left)
        btns.pack(fill="x")
        ttk.Button(btns, text="Load", command=self.mips_load).pack(side="left")
        ttk.Button(btns, text="Run", command=self.mips_run).pack(side="left")
        ttk.Button(btns, text="Step", command=self.mips_step).pack(side="left")
        ttk.Button(btns, text="Step Back", command=self.mips_step_back).pack(
            side="left"
        )
        ttk.Button(btns, text="Toggle BP", command=self.mips_toggle_bp).pack(
            side="left"
        )
        ttk.Button(btns, text="Reset", command=self.mips_reset).pack(side="left")

        right = ttk.Frame(frame, width=360)
        right.pack(side="right", fill="y")

        ttk.Label(right, text="Registers:").pack(anchor="nw")
        self.mips_regs = ScrolledText(right, height=12)
        self.mips_regs.pack(fill="x")

        ttk.Label(right, text="Output:").pack(anchor="nw")
        self.mips_out = ScrolledText(right, height=6)
        self.mips_out.pack(fill="x")

        ttk.Label(right, text="Trace (recent):").pack(anchor="nw")
        self.mips_trace = ScrolledText(right, height=6)
        self.mips_trace.pack(fill="x")

        ttk.Label(right, text="Pipeline (IF → ID → EX → MEM → WB):").pack(anchor="nw")
        self.mips_pipeline = ScrolledText(right, height=6)
        self.mips_pipeline.pack(fill="x")

        self.mips_code.insert(
            "1.0",
            "# Sample MIPS program\n"
            "li $t0, 5\n"
            "li $t1, 7\n"
            "add $t2, $t0, $t1\n"
            "print $t2\n",
        )
        self.update_mips_views()

    def mips_load(self):
        self.mips.load_program(self.mips_code.get("1.0", "end"))
        self.log("MIPS program loaded")
        self.update_mips_views()

    def mips_reset(self):
        self.mips.reset()
        self.update_mips_views()
        self.log("MIPS reset")

    def mips_toggle_bp(self):
        lineno = simpledialog.askinteger("Breakpoint", "Enter line number (0-based)")
        if lineno is None:
            return
        self.mips.toggle_breakpoint(lineno)
        self.log(f"MIPS toggled breakpoint @ {lineno}")
        self.update_mips_views()

    def update_mips_views(self):
        self.mips_regs.config(state="normal")
        self.mips_regs.delete("1.0", "end")
        for k, v in sorted(self.mips.registers.items()):
            self.mips_regs.insert("end", f"{k}: {v}\n")
        self.mips_regs.insert(
            "end",
            f"PC: {self.mips.pc}\nBreakpoints: {sorted(self.mips.breakpoints)}\n",
        )
        self.mips_regs.config(state="disabled")

        self.mips_out.config(state="normal")
        self.mips_out.delete("1.0", "end")
        for ln in self.mips.output:
            self.mips_out.insert("end", ln + "\n")
        self.mips_out.config(state="disabled")

        self.mips_trace.config(state="normal")
        self.mips_trace.delete("1.0", "end")
        for ln in self.mips.trace[-20:]:
            self.mips_trace.insert("end", ln + "\n")
        self.mips_trace.config(state="disabled")

        self.mips_pipeline.config(state="normal")
        self.mips_pipeline.delete("1.0", "end")
        for st in ["IF", "ID", "EX", "MEM", "WB"]:
            ins = self.mips.pipeline.get(st)
            txt = ins if ins is not None else "-"
            self.mips_pipeline.insert("end", f"{st}: {txt}\n")
        self.mips_pipeline.config(state="disabled")

    # ------------- 8085 TAB -------------
    def create_8085_tab(self):
        frame = ttk.Frame(self.tab)
        self.tab.add(frame, text="8085")

        left = ttk.Frame(frame)
        left.pack(side="left", fill="both", expand=True)

        ttk.Label(left, text="8085 Code:").pack(anchor="nw")
        self.x85_code = ScrolledText(left)
        self.x85_code.pack(fill="both", expand=True)

        btns = ttk.Frame(left)
        btns.pack(fill="x")
        ttk.Button(btns, text="Load", command=self.x85_load).pack(side="left")
        ttk.Button(btns, text="Run", command=self.x85_run).pack(side="left")
        ttk.Button(btns, text="Step", command=self.x85_step).pack(side="left")
        ttk.Button(btns, text="Step Back", command=self.x85_step_back).pack(
            side="left"
        )
        ttk.Button(btns, text="Toggle BP", command=self.x85_toggle_bp).pack(
            side="left"
        )
        ttk.Button(btns, text="Reset", command=self.x85_reset).pack(side="left")

        right = ttk.Frame(frame, width=380)
        right.pack(side="right", fill="y")

        ttk.Label(right, text="Registers:").pack(anchor="nw")
        self.x85_regs = ScrolledText(right, height=8)
        self.x85_regs.pack(fill="x")

        ttk.Label(right, text="Flags:").pack(anchor="nw")
        self.x85_flags = ScrolledText(right, height=3)
        self.x85_flags.pack(fill="x")

        ttk.Label(right, text="IO Ports (raw values):").pack(anchor="nw")
        self.x85_ports = ScrolledText(right, height=4)
        self.x85_ports.pack(fill="x")

        ttk.Label(right, text="IO Dashboard (Traffic Lights):").pack(anchor="nw")
        self.x85_led_canvas = tk.Canvas(right, height=80)
        self.x85_led_canvas.pack(fill="x")
        self.led_red = self.x85_led_canvas.create_oval(10, 10, 40, 40, fill="gray")
        self.x85_led_canvas.create_text(25, 55, text="01H")
        self.led_yellow = self.x85_led_canvas.create_oval(60, 10, 90, 40, fill="gray")
        self.x85_led_canvas.create_text(75, 55, text="02H")
        self.led_green = self.x85_led_canvas.create_oval(110, 10, 140, 40, fill="gray")
        self.x85_led_canvas.create_text(125, 55, text="03H")

        ttk.Label(right, text="Output / Trace:").pack(anchor="nw")
        self.x85_out = ScrolledText(right, height=8)
        self.x85_out.pack(fill="x")

        ttk.Label(
            right, text="Memory View (non-zero or first few addresses):"
        ).pack(anchor="nw")
        self.x85_mem = ScrolledText(right, height=10)
        self.x85_mem.pack(fill="both", expand=True)

        sample = (
            "; Traffic light simple example for 8085\n"
            "MVI A, 01\n"
            "OUT 01H  ; Red on\n"
            "MVI A, 00\n"
            "OUT 01H\n"
            "MVI A, 01\n"
            "OUT 02H  ; Yellow on\n"
            "MVI A, 00\n"
            "OUT 02H\n"
            "MVI A, 01\n"
            "OUT 03H  ; Green on\n"
            "MVI A, 00\n"
            "OUT 03H\n"
        )
        self.x85_code.insert("1.0", sample)
        self.update_x85_views()

    def x85_load(self):
        self.x85.load_program(self.x85_code.get("1.0", "end"))
        self.log("8085 program loaded")
        self.update_x85_views()

    def x85_reset(self):
        self.x85.reset()
        self.update_x85_views()
        self.log("8085 reset")

    def x85_toggle_bp(self):
        lineno = simpledialog.askinteger("Breakpoint", "Enter line number (0-based)")
        if lineno is None:
            return
        self.x85.toggle_breakpoint(lineno)
        self.log(f"8085 toggled breakpoint @ {lineno}")
        self.update_x85_views()

    def update_x85_views(self):
        self.x85_regs.config(state="normal")
        self.x85_regs.delete("1.0", "end")
        for k, v in self.x85.registers.items():
            self.x85_regs.insert("end", f"{k}: {v}\n")
        self.x85_regs.insert("end", f"PC: {self.x85.pc}\n")
        self.x85_regs.config(state="disabled")

        self.x85_flags.config(state="normal")
        self.x85_flags.delete("1.0", "end")
        for k, v in self.x85.flags.items():
            self.x85_flags.insert("end", f"{k}: {v} ")
        self.x85_flags.config(state="disabled")

        self.x85_ports.config(state="normal")
        self.x85_ports.delete("1.0", "end")
        for p, v in sorted(self.x85.io_ports.items()):
            self.x85_ports.insert("end", f"{hex(p)}: {v}\n")
        self.x85_ports.config(state="disabled")

        red_val = self.x85.io_ports.get(0x01, 0)
        yellow_val = self.x85.io_ports.get(0x02, 0)
        green_val = self.x85.io_ports.get(0x03, 0)
        self.x85_led_canvas.itemconfig(
            self.led_red, fill="red" if red_val else "gray"
        )
        self.x85_led_canvas.itemconfig(
            self.led_yellow, fill="yellow" if yellow_val else "gray"
        )
        self.x85_led_canvas.itemconfig(
            self.led_green, fill="green" if green_val else "gray"
        )

        self.x85_out.config(state="normal")
        self.x85_out.delete("1.0", "end")
        for ln in self.x85.output + self.x85.trace[-20:]:
            self.x85_out.insert("end", ln + "\n")
        self.x85_out.config(state="disabled")

        self.x85_mem.config(state="normal")
        self.x85_mem.delete("1.0", "end")
        max_lines = 256
        lines = 0
        for addr, val in enumerate(self.x85.memory):
            if addr < 64 or val != 0:
                self.x85_mem.insert("end", f"{addr:04X}: {val:02X}\n")
                lines += 1
                if lines >= max_lines:
                    self.x85_mem.insert("end", "...\n")
                    break
        self.x85_mem.config(state="disabled")

    # ------------- ELEVATOR TAB -------------
    def create_elevator_tab(self):
        frame = ttk.Frame(self.tab)
        self.tab.add(frame, text="Elevator (8085 App)")

        left = ttk.Frame(frame)
        left.pack(side="left", fill="both", expand=True)

        ttk.Label(left, text="Elevator 8085 Code:").pack(anchor="nw")
        self.elev_code = ScrolledText(left)
        self.elev_code.pack(fill="both", expand=True)

        btns = ttk.Frame(left)
        btns.pack(fill="x")
        ttk.Button(btns, text="Load", command=self.elev_load).pack(side="left")
        ttk.Button(btns, text="Run", command=self.elev_run).pack(side="left")
        ttk.Button(btns, text="Step", command=self.elev_step).pack(side="left")
        ttk.Button(btns, text="Reset", command=self.elev_reset).pack(side="left")

        sample = (
            "; Elevator demo: go to 3rd floor and open door\n"
            "MVI A, 03\n"
            "OUT 01H     ; target floor = 3\n"
            "MVI A, 00\n"
            "OUT 02H     ; 0 = door closed\n"
            "; some delay or other logic here...\n"
            "MVI A, 01\n"
            "OUT 02H     ; 1 = door open\n"
        )
        self.elev_code.insert("1.0", sample)

        right = ttk.Frame(frame, width=320)
        right.pack(side="right", fill="y")

        ttk.Label(right, text="Elevator Visualization:").pack(anchor="nw")
        self.elev_canvas = tk.Canvas(right, width=220, height=300, bg="white")
        self.elev_canvas.pack(padx=5, pady=5)

        self.elev_info = ttk.Label(
            right, text="Floor: 0  |  Target: 0  |  Door: OPEN"
        )
        self.elev_info.pack(anchor="nw", padx=5, pady=(0, 5))

        ttk.Label(right, text="IO Ports (01H=floor, 02H=door):").pack(anchor="nw")
        self.elev_ports = ScrolledText(right, height=5)
        self.elev_ports.pack(fill="x")

        self._elev_draw()
        self.update_elev_views()

    def elev_load(self):
        self.elev_sim.load_program(self.elev_code.get("1.0", "end"))
        self.elev_sim.io_ports = {}
        self.elev_current_floor = 0
        self.elev_target_floor = 0
        self.elev_door_open = True
        self.elev_moving = False
        self.log("Elevator 8085 program loaded")
        self.update_elev_views()

    def elev_step(self):
        if not self.elev_sim.program:
            self.elev_load()
        ok = self.elev_sim.step()
        if not ok:
            self.log("Elevator 8085 finished or breakpoint")
        self.update_elev_views()

    def elev_run(self):
        if not self.elev_sim.program:
            self.elev_load()
        self.log("Elevator 8085 run started")
        while True:
            ok = self.elev_sim.step()
            self.update_elev_views()
            self.update_idletasks()
            self.update()
            time.sleep(0.05)
            if not ok:
                break
        self.log("Elevator 8085 run finished")
        self.update_elev_views()

    def elev_reset(self):
        self.elev_sim.reset()
        self.elev_current_floor = 0
        self.elev_target_floor = 0
        self.elev_door_open = True
        self.elev_moving = False
        self.log("Elevator 8085 reset")
        self.update_elev_views()

    def _elev_draw(self):
        c = self.elev_canvas
        c.delete("all")

        c.create_rectangle(80, 20, 140, 280, outline="black")
        floor_height = 60
        for f in range(self.elev_max_floor + 1):
            y = 260 - f * floor_height
            c.create_line(80, y, 140, y)
            c.create_text(60, y, text=f"F{f}")

        y_top = 260 - self.elev_current_floor * floor_height - 40
        y_bottom = y_top + 40
        c.create_rectangle(85, y_top, 135, y_bottom, fill="lightgray")
        door_color = "green" if self.elev_door_open else "red"
        c.create_rectangle(90, y_top + 5, 130, y_bottom - 5, outline=door_color)

    def update_elev_views(self):
        ports = self.elev_sim.io_ports

        if 0x01 in ports:
            desired = ports[0x01]
            if isinstance(desired, int):
                self.elev_target_floor = max(
                    0, min(self.elev_max_floor, desired)
                )

        if 0x02 in ports:
            self.elev_door_open = ports[0x02] != 0

        if (not self.elev_moving) and (
            self.elev_current_floor != self.elev_target_floor
        ):
            self._elev_start_motion()

        self._elev_draw()
        self.elev_info.config(
            text=(
                f"Floor: {self.elev_current_floor}  |  "
                f"Target: {self.elev_target_floor}  |  "
                f"Door: {'OPEN' if self.elev_door_open else 'CLOSED'}"
            )
        )

        self.elev_ports.config(state="normal")
        self.elev_ports.delete("1.0", "end")
        for p, v in sorted(ports.items()):
            self.elev_ports.insert("end", f"{hex(p)}: {v}\n")
        self.elev_ports.config(state="disabled")

    def _elev_start_motion(self):
        self.elev_moving = True
        self._elev_move_step()

    def _elev_move_step(self):
        if self.elev_current_floor < self.elev_target_floor:
            self.elev_current_floor += 1
        elif self.elev_current_floor > self.elev_target_floor:
            self.elev_current_floor -= 1

        self._elev_draw()
        self.elev_info.config(
            text=(
                f"Floor: {self.elev_current_floor}  |  "
                f"Target: {self.elev_target_floor}  |  "
                f"Door: {'OPEN' if self.elev_door_open else 'CLOSED'}"
            )
        )

        if self.elev_current_floor != self.elev_target_floor:
            self.after(500, self._elev_move_step)
        else:
            self.elev_moving = False

    # ------------- FILE + TEMPLATES + RUNNERS -------------
    def new_mips(self):
        self.mips_code.delete("1.0", "end")
        self.mips.reset()
        self.update_mips_views()
        self.log("New MIPS project")

    def new_8085(self):
        self.x85_code.delete("1.0", "end")
        self.x85.reset()
        self.update_x85_views()
        self.log("New 8085 project")

    def open_file(self):
        fp = filedialog.askopenfilename(
            filetypes=[("Assembly", "*.asm;*.mips;*.txt;*.8085"), ("All", "*.*")]
        )
        if not fp:
            return
        with open(fp, "r", encoding="utf8") as f:
            data = f.read()

        if "MVI" in data or "OUT" in data:
            self.x85_code.delete("1.0", "end")
            self.x85_code.insert("1.0", data)
            self.x85.load_program(data)
            self.update_x85_views()
            self.log(f"Opened 8085 file: {os.path.basename(fp)}")
        else:
            self.mips_code.delete("1.0", "end")
            self.mips_code.insert("1.0", data)
            self.mips.load_program(data)
            self.update_mips_views()
            self.log(f"Opened MIPS file: {os.path.basename(fp)}")
        self.current_file = fp

    def save_file(self):
        if self.current_file:
            fp = self.current_file
        else:
            fp = filedialog.asksaveasfilename(
                defaultextension=".asm",
                filetypes=[("Assembly", "*.asm;*.mips;*.txt;*.8085")],
            )
            if not fp:
                return
            self.current_file = fp

        if self.tab.index(self.tab.select()) == 0:
            data = self.mips_code.get("1.0", "end")
        else:
            data = self.x85_code.get("1.0", "end")
        with open(fp, "w", encoding="utf8") as f:
            f.write(data)
        self.log(f"Saved: {fp}")

    def export_trace(self):
        fp = filedialog.asksaveasfilename(
            defaultextension=".txt", filetypes=[("Text", "*.txt")]
        )
        if not fp:
            return
        lines = []
        lines.append("--- MIPS Trace ---")
        lines += self.mips.trace
        lines.append("--- 8085 Trace ---")
        lines += self.x85.trace
        with open(fp, "w", encoding="utf8") as f:
            f.write("\n".join(lines))
        self.log(f"Exported trace to {fp}")

    def load_mips_traffic(self):
        code = (
            "# Traffic Light (MIPS simulated)\n"
            "# Each OUT simulated by sys_print for demo\n"
            'li $t0, 1\nsys_print "RED ON"\n'
            'li $t0, 0\nsys_print "RED OFF"\n'
            'li $t0, 1\nsys_print "YELLOW ON"\n'
            'li $t0, 0\nsys_print "YELLOW OFF"\n'
            'li $t0, 1\nsys_print "GREEN ON"\n'
            'li $t0, 0\nsys_print "GREEN OFF"\n'
        )
        self.mips_code.delete("1.0", "end")
        self.mips_code.insert("1.0", code)
        self.log("Loaded MIPS traffic template")

    def load_x85_traffic(self):
        code = (
            "; Traffic Light for 8085 with OUT to ports 01H/02H/03H\n"
            "MVI A, 01\nOUT 01H ; RED ON\n"
            "MVI A, 00\nOUT 01H ; RED OFF\n"
            "MVI A, 01\nOUT 02H ; YELLOW ON\n"
            "MVI A, 00\nOUT 02H\n"
            "MVI A, 01\nOUT 03H ; GREEN ON\n"
            "MVI A, 00\nOUT 03H\n"
        )
        self.x85_code.delete("1.0", "end")
        self.x85_code.insert("1.0", code)
        self.log("Loaded 8085 traffic template")

    def load_mips_caesar(self):
        code = (
            "# Caesar Cipher sample (MIPS educational)\n"
            "# Not a full string handler, just demo numeric shifts\n"
            "li $t0, 65  # A\n"
            "li $t1, 3   # shift\n"
            "add $t2, $t0, $t1\n"
            'sys_print "Encrypted char code:"\n'
            "print $t2\n"
        )
        self.mips_code.delete("1.0", "end")
        self.mips_code.insert("1.0", code)
        self.log("Loaded MIPS caesar template")

    def log(self, msg: str):
        t = time.strftime("%H:%M:%S")
        self.log_txt.insert("end", f"[{t}] {msg}\n")
        self.log_txt.see("end")
        self.status_var.set(msg)

    def mips_step(self):
        if not self.mips.program:
            self.mips_load()
        ok = self.mips.step()
        if not ok:
            self.log("MIPS finished or breakpoint")
        self.update_mips_views()

    def mips_step_back(self):
        if self.mips.step_back():
            self.log("MIPS step-back executed")
        else:
            self.log("MIPS cannot step back further")
        self.update_mips_views()

    def mips_run(self):
        self.mips_load()
        self.log("MIPS run...")
        while True:
            ok = self.mips.step()
            self.update_mips_views()
            self.update_idletasks()
            self.update()
            time.sleep(0.05)
            if not ok:
                break
        self.log("MIPS run complete")
        self.update_mips_views()

    def x85_step(self):
        if not self.x85.program:
            self.x85_load()
        ok = self.x85.step()
        if not ok:
            self.log("8085 finished or breakpoint")
        self.update_x85_views()

    def x85_step_back(self):
        if self.x85.step_back():
            self.log("8085 step-back executed")
        else:
            self.log("8085 cannot step back further")
        self.update_x85_views()

    def x85_run(self):
        self.x85_load()
        self.log("8085 run...")
        while True:
            ok = self.x85.step()
            self.update_x85_views()
            self.update_idletasks()
            self.update()
            time.sleep(0.05)
            if not ok:
                break
        self.log("8085 run complete")
        self.update_x85_views()

# --------------------------
# ENTRY
# --------------------------
if __name__ == "__main__":
    app = DualSimulatorApp()

    app.mainloop()


