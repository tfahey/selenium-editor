# SideKit & SideKit GUI

SideKit is a lightweight Python toolkit for **creating, editing, validating, and managing Selenium IDE `.side` project files**.

It includes:

- **sidekit.py** — a pure‑Python library + CLI for working with `.side` files  
- **sidekit_gui.py** — a cross‑platform GUI built with Tkinter for editing projects visually  

SideKit runs on **macOS**, **Linux**, and **Windows**, and requires no external dependencies.

---

## ✨ Purpose

Selenium IDE uses `.side` files (JSON‑based project files) to store recorded browser actions, tests, and suites.  
SideKit provides a clean Python API and GUI that allow you to:

- Build `.side` test suites programmatically  
- Add or modify commands in bulk  
- Validate test suite structure and references  
- Inspect and refine `.side` files visually  
- Serve as a companion to Selenium IDE for power users and automation engineers  

SideKit does **not** execute Selenium tests; it focuses on **editing, structuring, and generating `.side` files**.

---

## 🚀 Features

### **sidekit.py (Core Library & CLI)**
- Create new `.side` projects
- Add/remove/rename tests
- Add/edit/delete commands
- Create and manage suites
- Validate references between tests and suites
- Clean JSON output compatible with Selenium IDE and `selenium-side-runner`

### **sidekit_gui.py (Graphical Editor)**
- Full `.side` project explorer  
- Test list & command list with inline editing  
- Suite creation and inspection  
- Visual command editor  
- Cross‑platform (Tkinter)  
- No dependencies outside the Python standard library  

---

## 📦 Installation

### 1. Clone or download this repository
git clone https://github.com/your/repo.git

cd sidekit

### 2. Ensure Python 3.14+ is installed  
You can check with:

python3 --version

### 3. (macOS) Make sure Tkinter is installed  
Homebrew Python includes it:

brew install python
python3 -m tkinter

On Ubuntu/Debian:

sudo apt install python3-tk

Windows users: Tkinter is already included with python.org installers.

---

## 🧰 Usage

### ▶ Using the CLI (`sidekit.py`)

Show help:

python3 sidekit.py --help

Create a project:

python3 sidekit.py create demo.side --name "Demo Project" --base-url https://example.com

Add a test:

python3 sidekit.py add-test demo.side --name "Open Home"

Add a command:

python3 sidekit.py add-command demo.side --test-name "Open Home" --command open --target "/"

Validate:

python3 sidekit.py validate demo.side

---

### 🖥 Running the GUI (`sidekit_gui.py`)

Start the GUI editor:

python3 sidekit_gui.py

From there you can visually:

- open/create `.side` projects  
- add and edit tests  
- add/edit/delete commands  
- create suites  
- save or export projects  

---

## 📁 Project Structure


sidekit.py        # Core JSON model + CLI

sidekit_gui.py    # Tkinter GUI editor

README.md         # This file

---

## 👤 User Information

### **User Name**  

THOMAS FAHEY

---

## © Copyright

Copyright (c) 2026 Thomas Fahey
All rights reserved.

---

## 📝 License

# MIT License ![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

---

## Notes

"Selenium" is a trademark of the Selenium project. This tool is not affiliated with or endorsed by Selenium.

---

## 💬 Support / Contributions

If you'd like help extending SideKit (e.g., runners, exporters, dark mode, bulk locator tools), feel free to open an issue or request enhancements.

Happy testing!