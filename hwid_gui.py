#!/usr/bin/env python3
"""Double-clickable HWID profile generator and one-click filler.

Works with the GUI of https://github.com/FiYHer/EASY-HWID-SPOOFER.
This program only generates test data and sends window messages; it does not
include, load, or install any driver.
"""

from __future__ import annotations

import json
import random
import string
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

import hwid_fill

FIELDS = (
    "disk_identify_serial", "disk_product", "disk_revision", "disk_no_hook_serial",
    "bios_vendor", "bios_version", "bios_date", "bios_manufacturer",
    "bios_product_name", "bios_serial_number", "gpu_uuid",
    "mac_permanent", "mac_current",
)

BIOS_VENDORS = (
    "American Megatrends Inc.", "Award Software International, Inc.",
    "Phoenix Technologies LTD", "Insyde Corp.", "AMI",
)
MOTHERBOARDS = (
    ("Micro-Star International Co., Ltd.", "MS-7C37"),
    ("Micro-Star International Co., Ltd.", "MS-7D25"),
    ("ASUSTeK COMPUTER INC.", "ROG STRIX B550-F"),
    ("Gigabyte Technology Co., Ltd.", "B660 AORUS"),
    ("ASRock", "B550M Pro4"),
)
DISKS = (
    ("ST2000DM008-2FR1", "0001"), ("WDC WD10EZEX-00BN5A0", "80.00A80"),
    ("Samsung SSD 870 EVO 1TB", "SVT02B6Q"), ("Kingston SA2000M81000G", "S11T"),
    ("Crucial CT1000MX500SSD1", "M3CR046"), ("HP SSD EX900 1TB", "2B2EX9P1"),
)

LABELS = {
    "disk_identify_serial": "硬盘序列号", "disk_product": "硬盘型号",
    "disk_revision": "固件版本", "disk_no_hook_serial": "无HOOK序列号",
    "bios_vendor": "BIOS供应商", "bios_version": "BIOS版本",
    "bios_date": "BIOS日期", "bios_manufacturer": "BIOS制作商",
    "bios_product_name": "主板型号", "bios_serial_number": "主板序列号",
    "gpu_uuid": "GPU UUID", "mac_permanent": "物理MAC", "mac_current": "当前MAC",
}


def _mac(rng: random.Random) -> str:
    first = rng.choice("2A6E")
    return ":".join(
        [first + rng.choice("0123456789ABCDEF")]
        + ["".join(rng.choice("0123456789ABCDEF") for _ in range(2)) for _ in range(5)]
    )


def generate_profile(rng: random.Random) -> dict[str, str]:
    manufacturer, board = rng.choice(MOTHERBOARDS)
    disk, fw = rng.choice(DISKS)
    serial = "".join(rng.choice(string.ascii_uppercase + string.digits) for _ in range(12))
    uuid = "-".join(
        "".join(rng.choice("0123456789abcdef") for _ in range(n))
        for n in (8, 4, 4, 4, 12)
    )
    mac = _mac(rng)
    return {
        "disk_identify_serial": "".join(rng.choice(string.ascii_uppercase + string.digits) for _ in range(8)),
        "disk_product": disk,
        "disk_revision": fw,
        "disk_no_hook_serial": f"WDWX{serial[:8]}",
        "bios_vendor": rng.choice(BIOS_VENDORS),
        "bios_version": f"{rng.choice('ABCDEF')}.{rng.randint(1, 30):02d}",
        "bios_date": f"{rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/{rng.randint(2019, 2025)}",
        "bios_manufacturer": manufacturer,
        "bios_product_name": board,
        "bios_serial_number": serial,
        "gpu_uuid": uuid,
        "mac_permanent": mac,
        "mac_current": mac,
    }


def clamp_profile(profile: dict[str, str], current: dict[str, str]) -> dict[str, str]:
    return {k: v[:len(current[k])] if current.get(k) else v for k, v in profile.items()}


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.rng = random.Random()
        self.profile: dict[str, str] = {}
        self.vars: dict[str, tk.StringVar] = {}
        self.clamp = tk.BooleanVar(value=False)

        root.title("HWID 档案生成器")
        root.geometry("760x620")
        root.minsize(700, 520)

        top = ttk.Frame(root, padding=10)
        top.pack(fill="x")
        ttk.Button(top, text="生成新档案", command=self.generate).pack(side="left")
        ttk.Button(top, text="从文件导入", command=self.import_profile).pack(side="left", padx=6)
        ttk.Button(top, text="保存档案", command=self.save_profile).pack(side="left")
        ttk.Checkbutton(top, text="按当前界面值裁剪长度", variable=self.clamp).pack(side="right")

        cols = ("field", "value")
        frame = ttk.Frame(root, padding=(10, 0))
        frame.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("field", text="字段")
        self.tree.heading("value", text="生成值")
        self.tree.column("field", width=150, anchor="w")
        self.tree.column("value", width=560, anchor="w")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self.edit_value)

        bottom = ttk.Frame(root, padding=10)
        bottom.pack(fill="x")
        ttk.Button(bottom, text="只填充（不点击按钮）", command=lambda: self.apply(False)).pack(side="left")
        ttk.Button(bottom, text="一键填充并应用", command=lambda: self.apply(True)).pack(side="left", padx=8)
        ttk.Label(bottom, text="需先打开原程序并加载驱动", foreground="#666").pack(side="right")

        self.generate()

    def generate(self) -> None:
        profile = generate_profile(self.rng)
        if self.clamp.get():
            try:
                current = hwid_fill.read_current()
                profile = clamp_profile(profile, current)
            except hwid_fill.FillError as exc:
                messagebox.showwarning("无法读取当前值", f"{exc}\n将使用未裁剪的档案。")
        self.profile = profile
        self.refresh()

    def refresh(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for key in FIELDS:
            self.tree.insert("", "end", values=(LABELS[key], self.profile.get(key, "")))

    def edit_value(self, _event) -> None:
        item = self.tree.focus()
        if not item:
            return
        field, value = self.tree.item(item, "values")
        key = next((k for k, label in LABELS.items() if label == field), None)
        if not key:
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("编辑")
        dialog.geometry("460x100")
        dialog.transient(self.root)
        var = tk.StringVar(value=value)
        ttk.Entry(dialog, textvariable=var, width=60).pack(padx=12, pady=12)
        ttk.Button(dialog, text="保存", command=lambda: self._save_edit(dialog, key, var)).pack()

    def _save_edit(self, dialog: tk.Toplevel, key: str, var: tk.StringVar) -> None:
        self.profile[key] = var.get()
        dialog.destroy()
        self.refresh()

    def import_profile(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("JSON files", "*.json *.txt"), ("All files", "*.*")])
        if not path:
            return
        try:
            lines = [line for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip().startswith("{")]
            if not lines:
                raise ValueError("文件中没有档案")
            profile = json.loads(lines[0])
            missing = [k for k in FIELDS if k not in profile]
            if missing:
                raise ValueError(f"缺少字段：{', '.join(missing)}")
            self.profile = profile
            self.refresh()
        except Exception as exc:
            messagebox.showerror("导入失败", str(exc))

    def save_profile(self) -> None:
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON files", "*.json")])
        if not path:
            return
        Path(path).write_text(json.dumps(self.profile, ensure_ascii=False, indent=2), encoding="utf-8")
        messagebox.showinfo("已保存", path)

    def apply(self, click_buttons: bool) -> None:
        if not self.profile:
            messagebox.showwarning("无档案", "请先生成或导入档案")
            return
        try:
            applied = hwid_fill.fill(self.profile, click_buttons=click_buttons)
            messagebox.showinfo(
                "完成",
                f"已写入并回读确认 {len(applied)} 个字段。"
                + ("已触发应用按钮。" if click_buttons else "未触发应用按钮。"),
            )
        except Exception as exc:
            messagebox.showerror("填充失败", str(exc))


def main() -> None:
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
