SideKit

An editor for Selenium scripts

**What this GUI lets you do**

* **Create / open / save** .side projects
* **Edit project info** (name, base URL)
* **Add / rename / delete tests**
* **Add / edit / delete commands** (command, target, value, comment)
* **Create & inspect suites** (pick tests, flags for parallel/persist)
* **Validate** suite/test references
* Tracks **unsaved changes** (• indicator in window title)

Note: This application is tuned for Python 3.14.2

**Key changes from previous version**

* Uses the *new style* type parameters where appropriate (PEP 695).
* Drops legacy typing names (List, Dict, etc.) in favor of built‑ins (list, dict, etc.).
* Enables postponed evaluation of annotations (default in 3.14).
* Uses a safer CLI pattern avoiding deprecated behaviors.
* Maintains JSON compatibility with Selenium IDE .side format.