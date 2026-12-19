"""Optional Tk settings editor. Only the Save button persists changes."""

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import settings


class Panel:
    def __init__(self, root):
        self.root = root
        root.title("Local Delegate  /  Settings")
        root.minsize(660, 500)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)
        self.initial = settings.load()
        self.vars = {k: tk.StringVar(value=str(v)) for k, v in self.initial.items()}
        self.enabled = tk.BooleanVar(value=self.initial["enabled"])
        self.categories = {
            k: tk.BooleanVar(value=k in self.initial["categories"])
            for k in settings.DEFAULTS["categories"]
        }
        top = ttk.Frame(root, padding=(20, 14))
        top.grid(sticky="ew")
        ttk.Label(top, text="Local Delegate", font=("TkDefaultFont", 16, "bold")).pack(
            side="left"
        )
        ttk.Checkbutton(top, text="Enable delegation", variable=self.enabled).pack(
            side="right"
        )
        tabs = ttk.Notebook(root)
        tabs.grid(row=1, column=0, sticky="nsew", padx=20)
        runtime = ttk.Frame(tabs, padding=16)
        policy = ttk.Frame(tabs, padding=16)
        tabs.add(runtime, text="  Selected model  ")
        tabs.add(policy, text="  Routing policy  ")
        runtime.columnconfigure(1, weight=1)
        self.summary = tk.StringVar(
            value="Choose one GGUF file and a running llama.cpp endpoint. Evaluation is optional.\nWithout it, the first delegated prompts calibrate speed."
        )
        ttk.Label(runtime, textvariable=self.summary, wraplength=590).grid(
            columnspan=3, sticky="w", pady=(0, 12)
        )
        self.boxes = {}
        for i, (key, label) in enumerate(
            [
                ("model", "GGUF model"),
                ("endpoint", "Act Base URL"),
                ("context", "Context tokens"),
            ],
            1,
        ):
            ttk.Label(runtime, text=label).grid(
                row=i, column=0, sticky="w", pady=5, padx=(0, 12)
            )
            widget = ttk.Entry if key in ("model", "endpoint") else ttk.Combobox
            box = widget(runtime, textvariable=self.vars[key], width=56)
            self.boxes[key] = box
            box.grid(row=i, column=1, sticky="ew", pady=5)
            if key == "model":
                ttk.Button(
                    runtime, text="Browse…", command=lambda k=key: self.browse(k)
                ).grid(row=i, column=2, padx=(8, 0))
        self.boxes["context"]["values"] = ["4096", "8192", "16384", "32768"]
        self.status = tk.StringVar()
        ttk.Label(runtime, textvariable=self.status, wraplength=570).grid(
            row=6, columnspan=3, sticky="w", pady=8
        )
        self.evaluate_button = ttk.Button(
            runtime, text="Run model evaluation", command=self.evaluate
        )
        self.evaluate_button.grid(row=7, column=0, columnspan=3, sticky="w")
        self.running = False
        self.status.set("Tests the current selection without saving changes.")
        root.protocol("WM_DELETE_WINDOW", self.close)
        fields = [
            ("max_tokens", "Output token limit"),
            ("budget_scale", "Time budget multiplier"),
            ("deadline_s", "Generation deadline (seconds)"),
            ("startup_s", "Endpoint check timeout (seconds)"),
            ("min_trials", "Minimum verified trials"),
            ("min_success", "Minimum success score (0–1)"),
            ("cooldown_hours", "Lead takeover (hours)"),
        ]
        supervision = ttk.Frame(tabs, padding=16)
        tabs.add(supervision, text="  Act supervision  ")
        for i, (key, label) in enumerate(
            [
                ("max_handbacks", "Automatic handback limit"),
                ("act_turns", "Maximum tool calls"),
                ("stall_s", "Minimum stall window (seconds)"),
                ("active_s", "Minimum task budget (seconds)"),
                ("repeat_limit", "Failure limit"),
                ("cycle_limit", "Cycle limit"),
            ]
        ):
            ttk.Label(supervision, text=label).grid(
                row=i, column=0, sticky="w", pady=5, padx=(0, 16)
            )
            ttk.Entry(supervision, textvariable=self.vars[key], width=12).grid(
                row=i, column=1
            )
        self.auto_switch = tk.BooleanVar(value=self.initial["auto_switch"])
        ttk.Checkbutton(
            supervision,
            text="Automatic mode switches after plan approval (native adapter)",
            variable=self.auto_switch,
        ).grid(row=7, columnspan=2, sticky="w")
        ttk.Label(
            supervision,
            text="The worker uses the selected model at the configured endpoint. Speed measurements can extend the two time windows. Native mode also times generation between tools.",
            wraplength=510,
        ).grid(row=8, columnspan=2, pady=10, sticky="w")
        for i, (key, label) in enumerate(fields):
            ttk.Label(policy, text=label).grid(
                row=i, column=0, sticky="w", pady=4, padx=(0, 18)
            )
            ttk.Entry(policy, textvariable=self.vars[key], width=12).grid(
                row=i, column=1, sticky="w"
            )
        group = ttk.LabelFrame(policy, text="Eligible tasks", padding=10)
        group.grid(row=0, column=2, rowspan=7, padx=18, sticky="ns")
        for name, var in self.categories.items():
            ttk.Checkbutton(group, text=name.capitalize(), variable=var).pack(
                anchor="w", pady=4
            )
        ttk.Label(
            policy,
            text="Timeouts hand work to the lead without reducing the skill score.",
            wraplength=560,
        ).grid(row=7, columnspan=3, sticky="w", pady=12)
        bottom = ttk.Frame(root, padding=(20, 14))
        bottom.grid(row=2, sticky="ew")
        ttk.Button(bottom, text="Save settings", command=self.save).pack(side="right")
        ttk.Button(bottom, text="Cancel", command=self.close).pack(side="right", padx=8)

    def close(self):
        if self.running:
            messagebox.showinfo(
                "Evaluation running",
                "Wait for the evaluation to finish before closing.",
            )
        else:
            self.root.destroy()

    def browse(self, key):
        path = filedialog.askopenfilename(title="Select a trusted local file")
        if path:
            self.vars[key].set(path)

    def selection(self, evaluating=False):
        values = dict(
            self.initial,
            enabled=self.enabled.get(),
            auto_switch=self.auto_switch.get(),
            categories=[k for k, v in self.categories.items() if v.get()],
        )
        for key in (*settings.BOUNDS, "model", "endpoint"):
            text = self.vars[key].get().strip()
            if key in settings.BOUNDS:
                values[key] = type(settings.DEFAULTS[key])(text)
            else:
                values[key] = text
        if evaluating or values["enabled"]:
            settings.endpoint_url(values["endpoint"])
            with Path(values["model"]).expanduser().open("rb") as f:
                if f.read(4) != b"GGUF":
                    raise ValueError("Choose a GGUF model.")
        return settings.validate(values)

    def evaluate(self):
        if self.running:
            return
        try:
            values = self.selection(evaluating=True)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Check selection", str(exc))
            return
        self.running = True
        name = Path(values["model"]).name
        self.status.set(f"Checking endpoint for {name}...")
        replies = queue.Queue()

        def compute():
            try:
                from . import engine

                engine.configure(values)
                result = engine.interview(
                    lambda n, total: replies.put(
                        ("step", f"{name}   |   Check {n} of {total}")
                    )
                )
                replies.put(("complete", result))
            except Exception as exc:
                replies.put(("error", str(exc) or type(exc).__name__))

        def disable(parent):
            for child in parent.winfo_children():
                if isinstance(child, (ttk.Button, ttk.Checkbutton, ttk.Entry)):
                    child.state(["disabled"])
                    controls.append(child)
                disable(child)

        controls = []
        disable(self.root)

        def poll():
            while not replies.empty():
                event, data = replies.get()
                if event == "step":
                    self.status.set(data)
                    continue
                self.running = False
                for control in controls:
                    control.state(["!disabled"])
                if event == "error":
                    self.status.set(f"Evaluation stopped. {data}")
                    return
                score = data["interview"].count("pass")
                pp = data["evaluation_prompt_tps"]
                gen = data["evaluation_decode_tps"]
                self.status.set(
                    f"{name}   |   {score}/4 passed   |   Endpoint check {data['connection_s']} s\n"
                    f"Prompt {pp or 'unavailable'} tok/s   |   Generation {gen or 'unavailable'} tok/s"
                )
                return
            self.root.after(100, poll)

        threading.Thread(target=compute, daemon=True).start()
        self.root.after(100, poll)

    def save(self):
        if self.running:
            return
        try:
            if settings.load() != self.initial:
                raise ValueError("Settings changed elsewhere. Reopen this window.")
            values = self.selection()
            settings.save(values)
        except (OSError, ValueError) as e:
            messagebox.showerror("Settings unchanged", str(e))
            return
        if any(values[k] != self.initial[k] for k in ("deadline_s", "startup_s")):
            messagebox.showinfo(
                "Settings saved",
                "Run python delegate.py install-cline to update Cline's outer timeout. Preserve --tools-only if used.",
            )
        self.root.destroy()


def main():
    root = tk.Tk()
    try:
        Panel(root)
    except (OSError, ValueError) as exc:
        messagebox.showerror("Cannot open settings", str(exc))
        root.destroy()
        return
    root.mainloop()
