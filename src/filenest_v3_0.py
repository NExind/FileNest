import customtkinter as ctk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
import shutil
import json
from datetime import datetime
import os
import hashlib


APP_NAME = "FileNest v3.0"
LOG_FILE = Path.home() / "FileNest_last_action.json"
HISTORY_FILE = Path.home() / "FileNest_action_history.json"
SETTINGS_FILE = Path.home() / "FileNest_settings.json"
CUSTOM_RULES_FILE = Path.home() / "FileNest_custom_rules.json"
README_FILE = Path.home() / "FileNest_README.txt"

MAX_HISTORY_ACTIONS = 25

FILE_ATTRIBUTE_HIDDEN = 0x02
FILE_ATTRIBUTE_SYSTEM = 0x04


FILE_CATEGORIES = {
    "Images": [".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg", ".ico"],
    "Videos": [".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm"],
    "Music": [".mp3", ".wav", ".aac", ".flac", ".ogg", ".m4a"],
    "PDFs": [".pdf"],
    "Documents": [".txt", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".csv"],
    "Archives": [".zip", ".rar", ".7z", ".tar", ".gz"],
    "Installers": [".exe", ".msi", ".msix", ".appx"],
    "Code": [
        ".py", ".js", ".html", ".css", ".java", ".c", ".cpp",
        ".cs", ".php", ".json", ".xml", ".sql", ".bat", ".ps1"
    ],
}

CATEGORY_NAMES = list(FILE_CATEGORIES.keys()) + ["Others"]
REVIEW_FOLDER_NAME = "FileNest_Duplicates_Review"
MANAGED_FOLDER_NAMES = CATEGORY_NAMES + [REVIEW_FOLDER_NAME]


def get_file_category(file_path: Path) -> str:
    extension = file_path.suffix.lower()

    for category, extensions in FILE_CATEGORIES.items():
        if extension in extensions:
            return category

    return "Others"


def format_file_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"

    size_kb = size_bytes / 1024
    if size_kb < 1024:
        return f"{size_kb:.2f} KB"

    size_mb = size_kb / 1024
    if size_mb < 1024:
        return f"{size_mb:.2f} MB"

    size_gb = size_mb / 1024
    return f"{size_gb:.2f} GB"


class FileNestApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title(APP_NAME)
        self.geometry("980x720")
        self.minsize(860, 620)

        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self.selected_folder: Path | None = None
        self.scan_results = []
        self.category_counts = {}
        self.category_sizes = {}
        self.ignored_category_folders = 0
        self.settings = self.load_app_settings()

        self.scan_type_var = ctk.StringVar(
            value=self.settings.get("scan_type", "Loose files only")
        )

        self.skip_hidden_system_var = ctk.BooleanVar(
            value=self.settings.get("skip_hidden_system", True)
        )

        self.custom_rules = self.load_custom_rules()

        self.build_ui()
    
    def load_app_settings(self) -> dict:
        default_settings = {
            "scan_type": "Loose files only",
            "skip_hidden_system": True
        }

        if not SETTINGS_FILE.exists():
            return default_settings

        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as settings_file:
                loaded_settings = json.load(settings_file)

            scan_type = loaded_settings.get("scan_type", "Loose files only")
            skip_hidden_system = loaded_settings.get("skip_hidden_system", True)

            if scan_type not in ["Loose files only", "Include subfolders"]:
                scan_type = "Loose files only"

            if not isinstance(skip_hidden_system, bool):
                skip_hidden_system = True

            return {
                "scan_type": scan_type,
                "skip_hidden_system": skip_hidden_system
            }

        except Exception:
            return default_settings


    def save_app_settings(self):
        settings = {
            "scan_type": self.scan_type_var.get(),
            "skip_hidden_system": self.skip_hidden_system_var.get()
        }

        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as settings_file:
                json.dump(settings, settings_file, indent=4)

            self.set_status("Settings saved.")

        except Exception:
            self.set_status("Could not save settings.")


    def on_scan_type_changed(self, selected_value: str):
        self.save_app_settings()
    
    def sanitize_folder_name(self, folder_name: str) -> str:
        """
        Makes a custom rule name safe to use as a Windows folder name.
        """
        invalid_chars = '<>:"/\\|?*'
        cleaned_name = "".join("_" if char in invalid_chars else char for char in folder_name)
        cleaned_name = cleaned_name.strip().strip(".")

        if not cleaned_name:
            return "Custom"

        return cleaned_name[:80]


    def normalize_extensions(self, extensions) -> list[str]:
        normalized = []

        if not isinstance(extensions, list):
            return normalized

        for extension in extensions:
            if not isinstance(extension, str):
                continue

            extension = extension.strip().lower()

            if not extension:
                continue

            if not extension.startswith("."):
                extension = "." + extension

            normalized.append(extension)

        return sorted(set(normalized))


    def normalize_keywords(self, keywords) -> list[str]:
        normalized = []

        if not isinstance(keywords, list):
            return normalized

        for keyword in keywords:
            if not isinstance(keyword, str):
                continue

            keyword = keyword.strip().lower()

            if keyword:
                normalized.append(keyword)

        return sorted(set(normalized))


    def create_default_custom_rules_file(self) -> list[dict]:
        starter_rules = [
            {
                "name": "College",
                "extensions": [".pdf", ".docx", ".pptx"],
                "keywords": ["assignment", "notes", "lab"],
                "enabled": False
            }
        ]

        try:
            with open(CUSTOM_RULES_FILE, "w", encoding="utf-8") as rules_file:
                json.dump(starter_rules, rules_file, indent=4)
        except Exception:
            pass

        return starter_rules


    def load_custom_rules(self) -> list[dict]:
        """
        Loads custom rules from FileNest_custom_rules.json.

        Rule format:
        {
            "name": "College",
            "extensions": [".pdf", ".docx"],
            "keywords": ["assignment", "notes"],
            "enabled": true
        }
        """
        if not CUSTOM_RULES_FILE.exists():
            return self.create_default_custom_rules_file()

        try:
            with open(CUSTOM_RULES_FILE, "r", encoding="utf-8") as rules_file:
                loaded_rules = json.load(rules_file)

        except Exception:
            return []

        if not isinstance(loaded_rules, list):
            return []

        cleaned_rules = []

        for rule in loaded_rules:
            if not isinstance(rule, dict):
                continue

            raw_name = rule.get("name", "")
            if not isinstance(raw_name, str):
                continue

            safe_name = self.sanitize_folder_name(raw_name)

            extensions = self.normalize_extensions(rule.get("extensions", []))
            keywords = self.normalize_keywords(rule.get("keywords", []))
            enabled = rule.get("enabled", True)

            if not isinstance(enabled, bool):
                enabled = True

            cleaned_rules.append({
                "name": safe_name,
                "extensions": extensions,
                "keywords": keywords,
                "enabled": enabled
            })

        return cleaned_rules


    def save_custom_rules(self):
        try:
            with open(CUSTOM_RULES_FILE, "w", encoding="utf-8") as rules_file:
                json.dump(self.custom_rules, rules_file, indent=4)

            self.set_status("Custom rules saved.")

        except Exception:
            self.set_status("Could not save custom rules.")


    def get_enabled_custom_rules(self) -> list[dict]:
        return [rule for rule in self.custom_rules if rule.get("enabled", True)]


    def get_custom_category_names(self) -> list[str]:
        names = []

        for rule in self.get_enabled_custom_rules():
            rule_name = rule.get("name", "")

            if rule_name and rule_name not in names:
                names.append(rule_name)

        return names


    def get_all_category_names(self) -> list[str]:
        """
        Custom rule folders first, then default folders.
        """
        all_names = []

        for name in self.get_custom_category_names() + CATEGORY_NAMES:
            if name not in all_names:
                all_names.append(name)

        return all_names


    def get_managed_folder_names(self) -> set[str]:
        """
        Folders FileNest should treat as managed during organize scans.
        """
        return set(self.get_all_category_names() + [REVIEW_FOLDER_NAME])


    def custom_rule_matches_file(self, rule: dict, file_path: Path) -> bool:
        if not rule.get("enabled", True):
            return False

        extensions = rule.get("extensions", [])
        keywords = rule.get("keywords", [])

        file_extension = file_path.suffix.lower()
        file_name_lower = file_path.name.lower()

        has_extension_condition = bool(extensions)
        has_keyword_condition = bool(keywords)

        if not has_extension_condition and not has_keyword_condition:
            return False

        if has_extension_condition and file_extension not in extensions:
            return False

        if has_keyword_condition:
            keyword_found = any(keyword in file_name_lower for keyword in keywords)

            if not keyword_found:
                return False

        return True


    def get_matching_custom_rule(self, file_path: Path):
        """
        Returns the first enabled custom rule that matches a file.
        Returns None if no custom rule matches.
        """
        for rule in self.get_enabled_custom_rules():
            if self.custom_rule_matches_file(rule, file_path):
                return rule

        return None


    def get_file_category_with_custom_rules(self, file_path: Path) -> str:
        """
        Custom rules run first.
        Default categories are used only if no custom rule matches.
        """
        matched_rule = self.get_matching_custom_rule(file_path)

        if matched_rule:
            return matched_rule["name"]

        return get_file_category(file_path)

    def open_custom_rules_manager(self):
        self.custom_rules = self.load_custom_rules()

        rules_window = ctk.CTkToplevel(self)
        rules_window.title("FileNest Custom Rules Manager")
        rules_window.geometry("900x620")
        rules_window.minsize(760, 520)

        rules_window.grid_columnconfigure(0, weight=1)
        rules_window.grid_rowconfigure(1, weight=1)

        header_frame = ctk.CTkFrame(rules_window, corner_radius=14)
        header_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")

        title_label = ctk.CTkLabel(
            header_frame,
            text="Custom Rules Manager",
            font=ctk.CTkFont(size=24, weight="bold")
        )
        title_label.pack(anchor="w", padx=18, pady=(14, 2))

        info_label = ctk.CTkLabel(
            header_frame,
            text="Custom rules run before default categories. Example: assignment.pdf can go to College instead of PDFs.",
            font=ctk.CTkFont(size=14),
            anchor="w"
        )
        info_label.pack(anchor="w", padx=18, pady=(0, 14))

        tree_frame = ctk.CTkFrame(rules_window, corner_radius=14)
        tree_frame.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        tree_frame.grid_columnconfigure(0, weight=1)
        tree_frame.grid_rowconfigure(0, weight=1)

        style = ttk.Style(rules_window)
        style.configure(
            "FileNestRules.Treeview",
            font=("Segoe UI", 11),
            rowheight=30
        )
        style.configure(
            "FileNestRules.Treeview.Heading",
            font=("Segoe UI", 12, "bold")
        )

        rules_tree = ttk.Treeview(
            tree_frame,
            columns=("enabled", "extensions", "keywords"),
            style="FileNestRules.Treeview"
        )
        rules_tree.grid(row=0, column=0, padx=(12, 0), pady=12, sticky="nsew")

        rules_tree.heading("#0", text="Rule Name / Folder", anchor="w")
        rules_tree.heading("enabled", text="Enabled", anchor="w")
        rules_tree.heading("extensions", text="Extensions", anchor="w")
        rules_tree.heading("keywords", text="Keywords", anchor="w")

        rules_tree.column("#0", width=220, stretch=True)
        rules_tree.column("enabled", width=90, stretch=False)
        rules_tree.column("extensions", width=230, stretch=True)
        rules_tree.column("keywords", width=300, stretch=True)

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=rules_tree.yview)
        scrollbar.grid(row=0, column=1, padx=(0, 12), pady=12, sticky="ns")
        rules_tree.configure(yscrollcommand=scrollbar.set)

        details_box = ctk.CTkTextbox(rules_window, height=90)
        details_box.grid(row=2, column=0, padx=20, pady=(0, 10), sticky="ew")
        details_box.insert(
            "1.0",
            "Select a rule to see details.\n\n"
            "Rule logic: extensions and keywords both apply if both are filled. "
            "If only extensions are filled, extension match is enough. If only keywords are filled, keyword match is enough."
        )
        details_box.configure(state="disabled")

        def refresh_rules_tree():
            rules_tree.delete(*rules_tree.get_children())
            self.custom_rules = self.load_custom_rules()

            for index, rule in enumerate(self.custom_rules):
                enabled_text = "Yes" if rule.get("enabled", True) else "No"
                extensions_text = ", ".join(rule.get("extensions", [])) or "Any"
                keywords_text = ", ".join(rule.get("keywords", [])) or "Any"

                rules_tree.insert(
                    "",
                    "end",
                    iid=str(index),
                    text=rule.get("name", "Custom"),
                    values=(enabled_text, extensions_text, keywords_text)
                )

        def show_selected_rule_details(event=None):
            selected_items = rules_tree.selection()

            if not selected_items:
                return

            try:
                selected_index = int(selected_items[0])
            except ValueError:
                return

            if selected_index < 0 or selected_index >= len(self.custom_rules):
                return

            rule = self.custom_rules[selected_index]

            detail_text = (
                f"Rule Name / Folder: {rule.get('name', 'Custom')}\n"
                f"Enabled: {'Yes' if rule.get('enabled', True) else 'No'}\n"
                f"Extensions: {', '.join(rule.get('extensions', [])) or 'Any'}\n"
                f"Keywords: {', '.join(rule.get('keywords', [])) or 'Any'}"
            )

            details_box.configure(state="normal")
            details_box.delete("1.0", "end")
            details_box.insert("1.0", detail_text)
            details_box.configure(state="disabled")

        def open_add_rule_dialog():
            add_window = ctk.CTkToplevel(rules_window)
            add_window.title("Add Custom Rule")
            add_window.geometry("560x430")
            add_window.minsize(500, 380)

            add_window.grid_columnconfigure(1, weight=1)

            title = ctk.CTkLabel(
                add_window,
                text="Add Custom Rule",
                font=ctk.CTkFont(size=22, weight="bold")
            )
            title.grid(row=0, column=0, columnspan=2, padx=20, pady=(20, 12), sticky="w")

            name_label = ctk.CTkLabel(add_window, text="Rule Name / Folder:")
            name_label.grid(row=1, column=0, padx=20, pady=10, sticky="w")

            name_entry = ctk.CTkEntry(add_window, placeholder_text="Example: College")
            name_entry.grid(row=1, column=1, padx=20, pady=10, sticky="ew")

            extensions_label = ctk.CTkLabel(add_window, text="Extensions:")
            extensions_label.grid(row=2, column=0, padx=20, pady=10, sticky="w")

            extensions_entry = ctk.CTkEntry(add_window, placeholder_text=".pdf, .docx, .pptx")
            extensions_entry.grid(row=2, column=1, padx=20, pady=10, sticky="ew")

            keywords_label = ctk.CTkLabel(add_window, text="Filename Keywords:")
            keywords_label.grid(row=3, column=0, padx=20, pady=10, sticky="w")

            keywords_entry = ctk.CTkEntry(add_window, placeholder_text="assignment, notes, lab")
            keywords_entry.grid(row=3, column=1, padx=20, pady=10, sticky="ew")

            enabled_var = ctk.BooleanVar(value=True)

            enabled_checkbox = ctk.CTkCheckBox(
                add_window,
                text="Enabled",
                variable=enabled_var
            )
            enabled_checkbox.grid(row=4, column=1, padx=20, pady=10, sticky="w")

            help_label = ctk.CTkLabel(
                add_window,
                text=(
                    "Tip: Leave keywords empty to match only by extension.\n"
                    "Leave extensions empty to match only by filename keyword."
                ),
                justify="left",
                anchor="w"
            )
            help_label.grid(row=5, column=0, columnspan=2, padx=20, pady=(5, 12), sticky="ew")

            def parse_csv_text(text: str) -> list[str]:
                return [part.strip() for part in text.split(",") if part.strip()]

            def save_new_rule():
                raw_name = name_entry.get().strip()
                raw_extensions = parse_csv_text(extensions_entry.get())
                raw_keywords = parse_csv_text(keywords_entry.get())

                if not raw_name:
                    messagebox.showwarning("Missing Rule Name", "Please enter a rule name.")
                    return

                safe_name = self.sanitize_folder_name(raw_name)
                extensions = self.normalize_extensions(raw_extensions)
                keywords = self.normalize_keywords(raw_keywords)

                if not extensions and not keywords:
                    messagebox.showwarning(
                        "Missing Conditions",
                        "Please enter at least one extension or one filename keyword."
                    )
                    return

                existing_names = [rule.get("name", "").lower() for rule in self.custom_rules]

                if safe_name.lower() in existing_names:
                    messagebox.showwarning(
                        "Duplicate Rule Name",
                        "A custom rule with this name already exists."
                    )
                    return

                new_rule = {
                    "name": safe_name,
                    "extensions": extensions,
                    "keywords": keywords,
                    "enabled": enabled_var.get()
                }

                self.custom_rules.append(new_rule)
                self.save_custom_rules()
                refresh_rules_tree()

                add_window.destroy()
                self.set_status(f"Custom rule added: {safe_name}")

            button_frame = ctk.CTkFrame(add_window, fg_color="transparent")
            button_frame.grid(row=6, column=0, columnspan=2, padx=20, pady=(10, 20), sticky="e")

            save_button = ctk.CTkButton(button_frame, text="Save Rule", command=save_new_rule)
            save_button.pack(side="left", padx=(0, 10))

            cancel_button = ctk.CTkButton(button_frame, text="Cancel", command=add_window.destroy)
            cancel_button.pack(side="left")

            try:
                add_window.transient(rules_window)
                add_window.lift()
                add_window.focus_force()
                add_window.attributes("-topmost", True)
                add_window.after(300, lambda: add_window.attributes("-topmost", False))
            except Exception:
                pass

        def open_edit_rule_dialog():
            selected_items = rules_tree.selection()

            if not selected_items:
                messagebox.showinfo("No Rule Selected", "Please select a rule first.")
                return

            try:
                selected_index = int(selected_items[0])
            except ValueError:
                return

            if selected_index < 0 or selected_index >= len(self.custom_rules):
                return

            original_rule = self.custom_rules[selected_index]

            edit_window = ctk.CTkToplevel(rules_window)
            edit_window.title("Edit Custom Rule")
            edit_window.geometry("560x430")
            edit_window.minsize(500, 380)

            edit_window.grid_columnconfigure(1, weight=1)

            title = ctk.CTkLabel(
                edit_window,
                text="Edit Custom Rule",
                font=ctk.CTkFont(size=22, weight="bold")
            )
            title.grid(row=0, column=0, columnspan=2, padx=20, pady=(20, 12), sticky="w")

            name_label = ctk.CTkLabel(edit_window, text="Rule Name / Folder:")
            name_label.grid(row=1, column=0, padx=20, pady=10, sticky="w")

            name_entry = ctk.CTkEntry(edit_window, placeholder_text="Example: College")
            name_entry.grid(row=1, column=1, padx=20, pady=10, sticky="ew")
            name_entry.insert(0, original_rule.get("name", "Custom"))

            extensions_label = ctk.CTkLabel(edit_window, text="Extensions:")
            extensions_label.grid(row=2, column=0, padx=20, pady=10, sticky="w")

            extensions_entry = ctk.CTkEntry(edit_window, placeholder_text=".pdf, .docx, .pptx")
            extensions_entry.grid(row=2, column=1, padx=20, pady=10, sticky="ew")
            extensions_entry.insert(0, ", ".join(original_rule.get("extensions", [])))

            keywords_label = ctk.CTkLabel(edit_window, text="Filename Keywords:")
            keywords_label.grid(row=3, column=0, padx=20, pady=10, sticky="w")

            keywords_entry = ctk.CTkEntry(edit_window, placeholder_text="assignment, notes, lab")
            keywords_entry.grid(row=3, column=1, padx=20, pady=10, sticky="ew")
            keywords_entry.insert(0, ", ".join(original_rule.get("keywords", [])))

            enabled_var = ctk.BooleanVar(value=original_rule.get("enabled", True))

            enabled_checkbox = ctk.CTkCheckBox(
                edit_window,
                text="Enabled",
                variable=enabled_var
            )
            enabled_checkbox.grid(row=4, column=1, padx=20, pady=10, sticky="w")

            help_label = ctk.CTkLabel(
                edit_window,
                text=(
                    "Tip: Leave keywords empty to match only by extension.\n"
                    "Leave extensions empty to match only by filename keyword."
                ),
                justify="left",
                anchor="w"
            )
            help_label.grid(row=5, column=0, columnspan=2, padx=20, pady=(5, 12), sticky="ew")

            def parse_csv_text(text: str) -> list[str]:
                return [part.strip() for part in text.split(",") if part.strip()]

            def save_edited_rule():
                raw_name = name_entry.get().strip()
                raw_extensions = parse_csv_text(extensions_entry.get())
                raw_keywords = parse_csv_text(keywords_entry.get())

                if not raw_name:
                    messagebox.showwarning("Missing Rule Name", "Please enter a rule name.")
                    return

                safe_name = self.sanitize_folder_name(raw_name)
                extensions = self.normalize_extensions(raw_extensions)
                keywords = self.normalize_keywords(raw_keywords)

                if not extensions and not keywords:
                    messagebox.showwarning(
                        "Missing Conditions",
                        "Please enter at least one extension or one filename keyword."
                    )
                    return

                existing_names = [
                    rule.get("name", "").lower()
                    for index, rule in enumerate(self.custom_rules)
                    if index != selected_index
                ]

                if safe_name.lower() in existing_names:
                    messagebox.showwarning(
                        "Duplicate Rule Name",
                        "Another custom rule already uses this name."
                    )
                    return

                self.custom_rules[selected_index] = {
                    "name": safe_name,
                    "extensions": extensions,
                    "keywords": keywords,
                    "enabled": enabled_var.get()
                }

                self.save_custom_rules()
                refresh_rules_tree()

                try:
                    rules_tree.selection_set(str(selected_index))
                    rules_tree.focus(str(selected_index))
                    show_selected_rule_details()
                except Exception:
                    pass

                edit_window.destroy()
                self.set_status(f"Custom rule edited: {safe_name}")

            button_frame = ctk.CTkFrame(edit_window, fg_color="transparent")
            button_frame.grid(row=6, column=0, columnspan=2, padx=20, pady=(10, 20), sticky="e")

            save_button = ctk.CTkButton(button_frame, text="Save Changes", command=save_edited_rule)
            save_button.pack(side="left", padx=(0, 10))

            cancel_button = ctk.CTkButton(button_frame, text="Cancel", command=edit_window.destroy)
            cancel_button.pack(side="left")

            try:
                edit_window.transient(rules_window)
                edit_window.lift()
                edit_window.focus_force()
                edit_window.attributes("-topmost", True)
                edit_window.after(300, lambda: edit_window.attributes("-topmost", False))
            except Exception:
                pass

        def toggle_selected_rule():
            selected_items = rules_tree.selection()

            if not selected_items:
                messagebox.showinfo("No Rule Selected", "Please select a rule first.")
                return

            try:
                selected_index = int(selected_items[0])
            except ValueError:
                return

            if selected_index < 0 or selected_index >= len(self.custom_rules):
                return

            current_value = self.custom_rules[selected_index].get("enabled", True)
            self.custom_rules[selected_index]["enabled"] = not current_value

            self.save_custom_rules()
            refresh_rules_tree()
            self.set_status("Custom rule enabled/disabled state changed.")

        def delete_selected_rule():
            selected_items = rules_tree.selection()

            if not selected_items:
                messagebox.showinfo("No Rule Selected", "Please select a rule first.")
                return

            try:
                selected_index = int(selected_items[0])
            except ValueError:
                return

            if selected_index < 0 or selected_index >= len(self.custom_rules):
                return

            rule_name = self.custom_rules[selected_index].get("name", "Custom")

            confirm = messagebox.askyesno(
                "Delete Custom Rule",
                f"Delete this custom rule?\n\n{rule_name}\n\nThis will not delete any files or folders."
            )

            if not confirm:
                return

            self.custom_rules.pop(selected_index)
            self.save_custom_rules()
            refresh_rules_tree()
            self.set_status(f"Custom rule deleted: {rule_name}")

        rules_tree.bind("<<TreeviewSelect>>", show_selected_rule_details)

        button_frame = ctk.CTkFrame(rules_window, fg_color="transparent")
        button_frame.grid(row=3, column=0, padx=20, pady=(5, 20), sticky="e")

        add_button = ctk.CTkButton(button_frame, text="Add Rule", command=open_add_rule_dialog)
        add_button.pack(side="left", padx=(0, 10))

        edit_button = ctk.CTkButton(button_frame, text="Edit Rule", command=open_edit_rule_dialog)
        edit_button.pack(side="left", padx=(0, 10))

        toggle_button = ctk.CTkButton(button_frame, text="Enable / Disable", command=toggle_selected_rule)
        toggle_button.pack(side="left", padx=(0, 10))

        delete_button = ctk.CTkButton(button_frame, text="Delete Rule", command=delete_selected_rule)
        delete_button.pack(side="left", padx=(0, 10))

        close_button = ctk.CTkButton(button_frame, text="Close", command=rules_window.destroy)
        close_button.pack(side="left")

        refresh_rules_tree()

        try:
            rules_window.transient(self)
            rules_window.lift()
            rules_window.focus_force()
            rules_window.attributes("-topmost", True)
            rules_window.after(600, lambda: rules_window.attributes("-topmost", False))
        except Exception:
            pass

        self.set_status("Custom Rules Manager opened.")

    def build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)

        # v2.7.1 UI polish: keep the scrollable layout from v2.7,
        # but restore the shaded card-style sections from earlier versions.
        app_bg_color = ("gray94", "gray10")
        card_color = ("gray88", "gray17")

        self.configure(fg_color=app_bg_color)

        self.main_scroll_frame = ctk.CTkScrollableFrame(
            self,
            corner_radius=0,
            fg_color=app_bg_color,
            scrollbar_button_color=("gray70", "gray30"),
            scrollbar_button_hover_color=("gray60", "gray40")
        )
        self.main_scroll_frame.grid(row=0, column=0, sticky="nsew")
        self.main_scroll_frame.grid_columnconfigure(0, weight=1)

        content_frame = self.main_scroll_frame

        header_frame = ctk.CTkFrame(content_frame, corner_radius=18, fg_color=card_color)
        header_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")

        title_label = ctk.CTkLabel(
            header_frame,
            text="FileNest",
            font=ctk.CTkFont(size=30, weight="bold")
        )
        title_label.pack(anchor="w", padx=20, pady=(16, 0))

        subtitle_label = ctk.CTkLabel(
            header_frame,
            text="Clean. Sort. Organize.",
            font=ctk.CTkFont(size=15)
        )
        subtitle_label.pack(anchor="w", padx=20, pady=(0, 16))

        folder_frame = ctk.CTkFrame(content_frame, corner_radius=18, fg_color=card_color)
        folder_frame.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
        folder_frame.grid_columnconfigure(0, weight=1)

        self.folder_label = ctk.CTkLabel(
            folder_frame,
            text="Selected Folder: No folder selected",
            anchor="w"
        )
        self.folder_label.grid(row=0, column=0, padx=20, pady=15, sticky="ew")

        select_button = ctk.CTkButton(
            folder_frame,
            text="Select Folder",
            command=self.select_folder,
            width=140
        )
        select_button.grid(row=0, column=1, padx=(10, 20), pady=15)

        scan_button = ctk.CTkButton(
            folder_frame,
            text="Scan Files",
            command=self.scan_files,
            width=140
        )
        scan_button.grid(row=0, column=2, padx=(0, 20), pady=15)

        scan_type_label = ctk.CTkLabel(
            folder_frame,
            text="Scan Type:"
        )
        scan_type_label.grid(row=1, column=0, padx=20, pady=(0, 15), sticky="w")

        scan_type_menu = ctk.CTkOptionMenu(
            folder_frame,
            values=["Loose files only", "Include subfolders"],
            variable=self.scan_type_var,
            command=self.on_scan_type_changed,
            width=190
        )
        scan_type_menu.grid(row=1, column=1, padx=(10, 20), pady=(0, 15), sticky="w")

        skip_hidden_checkbox = ctk.CTkCheckBox(
            folder_frame,
            text="Skip hidden/system files",
            variable=self.skip_hidden_system_var,
            command=self.save_app_settings
        )
        skip_hidden_checkbox.grid(row=1, column=2, padx=(0, 20), pady=(0, 15), sticky="w")

        summary_frame = ctk.CTkFrame(content_frame, corner_radius=18, fg_color=card_color)
        summary_frame.grid(row=2, column=0, padx=20, pady=10, sticky="ew")

        summary_title = ctk.CTkLabel(
            summary_frame,
            text="Scan Summary",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        summary_title.pack(anchor="w", padx=20, pady=(15, 8))

        self.summary_textbox = ctk.CTkTextbox(summary_frame, height=145)
        self.summary_textbox.pack(fill="x", padx=20, pady=(0, 15))
        self.summary_textbox.insert("1.0", "No scan yet.")
        self.summary_textbox.configure(state="disabled")

        preview_frame = ctk.CTkFrame(content_frame, corner_radius=18, fg_color=card_color)
        preview_frame.grid(row=3, column=0, padx=20, pady=10, sticky="nsew")
        preview_frame.grid_rowconfigure(1, weight=1)
        preview_frame.grid_columnconfigure(0, weight=1)

        preview_title = ctk.CTkLabel(
            preview_frame,
            text="Move Plan",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        preview_title.grid(row=0, column=0, padx=20, pady=(15, 8), sticky="w")

        self.preview_textbox = ctk.CTkTextbox(preview_frame, height=320)
        self.preview_textbox.grid(row=1, column=0, padx=20, pady=(0, 15), sticky="nsew")
        self.preview_textbox.insert("1.0", "Move plan will appear here after scanning.")
        self.preview_textbox.configure(state="disabled")

        bottom_frame = ctk.CTkFrame(content_frame, corner_radius=18, fg_color=card_color)
        bottom_frame.grid(row=4, column=0, padx=20, pady=(10, 20), sticky="ew")

        for column_index in range(3):
            bottom_frame.grid_columnconfigure(column_index, weight=1)

        action_buttons = [
            ("Preview Move Plan", self.preview_organization),
            ("Visual Folder Preview", self.open_visual_preview),
            ("Custom Rules", self.open_custom_rules_manager),

            ("Find Duplicates", self.find_duplicates),
            ("Open Review Folder", self.open_review_folder),
            ("Organize Files", self.organize_files),

            ("Export Report", self.export_scan_report),
            ("Open Folder", self.open_selected_folder),
            ("More / Tools", self.open_tools_window),

            ("Undo History", self.open_undo_history_viewer),
            ("Undo Last Action", self.undo_last_action),
        ]

        for index, (button_text, button_command) in enumerate(action_buttons):
            row_index = index // 3
            column_index = index % 3

            button = ctk.CTkButton(
                bottom_frame,
                text=button_text,
                command=button_command
            )
            button.grid(
                row=row_index,
                column=column_index,
                padx=10,
                pady=8,
                sticky="ew"
            )

        self.status_label = ctk.CTkLabel(
            self,
            text="Ready.",
            anchor="w"
        )
        self.status_label.grid(row=1, column=0, padx=24, pady=(6, 12), sticky="ew")

    def set_status(self, text: str):
        self.status_label.configure(text=text)
        self.update_idletasks()
    
    def bring_toplevel_to_front(self, window):
        """
        Brings a normal popup/window to the front of the main FileNest window.
        Useful for non-modal preview/result windows.
        """
        try:
            window.transient(self)
        except Exception:
            pass

        def raise_window():
            try:
                window.lift()
                window.focus_force()
                window.attributes("-topmost", True)
                window.after(250, lambda: window.attributes("-topmost", False))
            except Exception:
                pass

        window.after(50, raise_window)

    def make_window_modal(self, window):
        """
        Makes an important popup stay in front until it is closed.
        Used for Undo History so it does not go behind the main app.
        """
        def close_window():
            try:
                window.grab_release()
            except Exception:
                pass

            try:
                window.destroy()
            except Exception:
                pass

        window.protocol("WM_DELETE_WINDOW", close_window)

        try:
            window.transient(self)
        except Exception:
            pass

        def force_front():
            try:
                window.lift()
                window.focus_force()
                window.grab_set()
                window.attributes("-topmost", True)
                window.after(1000, lambda: window.attributes("-topmost", False))
            except Exception:
                pass

        window.after(100, force_front)

    def is_risky_folder(self, folder: Path) -> bool:
        folder_text = str(folder).lower()
        home_text = str(Path.home()).lower()

        risky_names = [
            "c:\\windows",
            "c:\\program files",
            "c:\\program files (x86)",
            "c:\\programdata",
        ]

        if folder_text in ["c:\\", "c:/"]:
            return True

        if folder_text in risky_names:
            return True

        if folder_text == home_text:
            return True

        return False

    def select_folder(self):
        folder = filedialog.askdirectory(title="Select a folder to organize")

        if folder:
            selected_path = Path(folder)

            if self.is_risky_folder(selected_path):
                confirm = messagebox.askyesno(
                    "Careful",
                    "This looks like a system or very broad folder.\n\n"
                    "For safety, FileNest is best used on folders like Downloads, Desktop test folders, or custom folders.\n\n"
                    "Do you still want to select this folder?"
                )

                if not confirm:
                    self.set_status("Folder selection cancelled for safety.")
                    return

            self.selected_folder = selected_path
            self.folder_label.configure(text=f"Selected Folder: {self.selected_folder}")

            self.scan_results = []
            self.category_counts = {}
            self.category_sizes = {}
            self.ignored_category_folders = 0

            self.update_summary("No scan yet.")
            self.update_preview("Move plan will appear here after scanning.")
            self.set_status("Folder selected. Ready to scan.")

    def is_inside_category_folder(self, path: Path) -> bool:
        if not self.selected_folder:
            return False

        try:
            relative_parts = path.relative_to(self.selected_folder).parts
        except ValueError:
            return False

        managed_names = self.get_managed_folder_names()
        return any(part in managed_names for part in relative_parts[:-1])
    
    def is_hidden_or_system_path(self, path: Path) -> bool:
        """
        Checks whether a file/folder is hidden or system-related.
        Works mainly for Windows file attributes.
        Also treats dot-prefixed names as hidden-style files.
        """
        if path.name.startswith("."):
            return True

        try:
            attributes = path.stat().st_file_attributes
        except AttributeError:
            return False
        except OSError:
            return True

        is_hidden = bool(attributes & FILE_ATTRIBUTE_HIDDEN)
        is_system = bool(attributes & FILE_ATTRIBUTE_SYSTEM)

        return is_hidden or is_system


    def iter_scan_items(self, scan_type: str):
        """
        Generates files/folders for scanning.

        Loose files only:
        - scans only direct children

        Include subfolders:
        - walks recursively
        - skips FileNest category folders
        - skips hidden/system folders when option is enabled
        """
        if not self.selected_folder:
            return

        skip_hidden_system = self.skip_hidden_system_var.get()
        managed_names = self.get_managed_folder_names()

        if scan_type == "Loose files only":
            for item in self.selected_folder.iterdir():
                yield item
            return

        for root, dirnames, filenames in os.walk(self.selected_folder):
            root_path = Path(root)

            kept_dirnames = []

            for dirname in dirnames:
                folder_path = root_path / dirname

                if dirname in managed_names:
                    self.ignored_category_folders += 1
                    continue

                if skip_hidden_system and self.is_hidden_or_system_path(folder_path):
                    self.skipped_hidden_system_count += 1
                    continue

                kept_dirnames.append(dirname)

            dirnames[:] = kept_dirnames

            for filename in filenames:
                yield root_path / filename

    def scan_files(self, show_recursive_warning=True):
        if not self.selected_folder:
            messagebox.showwarning("No Folder Selected", "Please select a folder first.")
            self.set_status("No folder selected.")
            return

        self.custom_rules = self.load_custom_rules()

        scan_type = self.scan_type_var.get()
        skip_hidden_system = self.skip_hidden_system_var.get()

        if scan_type == "Include subfolders" and show_recursive_warning:
            confirm = messagebox.askyesno(
                "Recursive Scan Warning",
                "Include subfolders will scan files inside subfolders too.\n\n"
                "FileNest will organize them into category folders in the selected main folder.\n\n"
                "Files already inside FileNest category folders will be skipped safely.\n\n"
                "Do you want to continue?"
            )

            if not confirm:
                self.set_status("Recursive scan cancelled.")
                return

        self.set_status("Scanning folder...")

        self.scan_results.clear()
        self.ignored_category_folders = 0
        self.skipped_hidden_system_count = 0
        
        all_categories = self.get_all_category_names()

        self.category_counts = {category: 0 for category in all_categories}
        self.category_sizes = {category: 0 for category in all_categories}

        try:
            for item in self.iter_scan_items(scan_type):
                if item.is_dir() and item.name in self.get_managed_folder_names():
                    self.ignored_category_folders += 1
                    continue

                if not item.is_file():
                    continue

                if scan_type == "Include subfolders" and self.is_inside_category_folder(item):
                    continue

                if skip_hidden_system and self.is_hidden_or_system_path(item):
                    self.skipped_hidden_system_count += 1
                    continue

                matched_rule = self.get_matching_custom_rule(item)

                if matched_rule:
                    category = matched_rule["name"]
                    matched_rule_name = matched_rule["name"]
                else:
                    category = get_file_category(item)
                    matched_rule_name = None

                try:
                    file_size = item.stat().st_size
                except OSError:
                    file_size = 0

                self.scan_results.append({
                    "file": item,
                    "category": category,
                    "size": file_size,
                    "matched_rule": matched_rule_name,
                    "target_folder": self.selected_folder / category,
                    "target_path": self.selected_folder / category / item.name
                })

                self.category_counts[category] += 1
                self.category_sizes[category] += file_size

        except PermissionError:
            messagebox.showerror(
                "Permission Error",
                "FileNest does not have permission to scan this folder."
            )
            self.set_status("Permission error while scanning.")
            return

        total_files = len(self.scan_results)
        total_size = sum(self.category_sizes.values())
        custom_rule_match_count = sum(
            1 for result in self.scan_results if result.get("matched_rule")
        )

        hidden_status = "On" if skip_hidden_system else "Off"

        summary_lines = [
            f"Scan type: {scan_type}",
            f"Skip hidden/system files: {hidden_status}",
            f"Enabled custom rules: {len(self.get_enabled_custom_rules())}",
            f"Files matched by custom rules: {custom_rule_match_count}",
            f"Total files found: {total_files}",
            f"Total size to organize: {format_file_size(total_size)}",
            f"Existing FileNest category folders ignored: {self.ignored_category_folders}",
            f"Hidden/system items skipped: {self.skipped_hidden_system_count}",
            "",
        ]

        for category in all_categories:
            count = self.category_counts.get(category, 0)
            size = self.category_sizes.get(category, 0)
            summary_lines.append(f"{category}: {count} files — {format_file_size(size)}")

        self.update_summary("\n".join(summary_lines))

        if total_files == 0:
            self.update_preview("No files found for the selected scan type.\n\nThis folder may already be organized.")
            self.set_status("Scan complete. No files found.")
        else:
            self.preview_organization()
            self.set_status(
                f"Scan complete. {total_files} files found, total size {format_file_size(total_size)}."
            )

    def path_key(self, path: Path) -> str:
        return os.path.normcase(str(path.absolute()))

    def get_safe_target_path(self, target_path: Path) -> Path:
        if not target_path.exists():
            return target_path

        stem = target_path.stem
        suffix = target_path.suffix
        parent = target_path.parent

        counter = 1

        while True:
            new_path = parent / f"{stem} ({counter}){suffix}"

            if not new_path.exists():
                return new_path

            counter += 1

    def get_safe_preview_target_path(self, target_path: Path, reserved_targets: set[str]) -> Path:
        if not target_path.exists() and self.path_key(target_path) not in reserved_targets:
            return target_path

        stem = target_path.stem
        suffix = target_path.suffix
        parent = target_path.parent

        counter = 1

        while True:
            new_path = parent / f"{stem} ({counter}){suffix}"

            if not new_path.exists() and self.path_key(new_path) not in reserved_targets:
                return new_path

            counter += 1

    def build_preview_plan(self):
        all_categories = self.get_all_category_names()
        grouped_files = {category: [] for category in all_categories}
        reserved_targets = set()

        sorted_results = sorted(
            self.scan_results,
            key=lambda result: (result["category"], str(result["file"]).lower())
        )

        for result in sorted_results:
            source_path = result["file"]
            category = result["category"]

            target_folder = self.selected_folder / category
            target_path = target_folder / source_path.name
            safe_preview_path = self.get_safe_preview_target_path(target_path, reserved_targets)

            reserved_targets.add(self.path_key(safe_preview_path))

            grouped_files[category].append({
                "source": source_path,
                "preview_target": safe_preview_path,
                "size": result.get("size", 0),
                "matched_rule": result.get("matched_rule")
            })

        return grouped_files

    def preview_organization(self):
        if not self.selected_folder:
            messagebox.showwarning("No Folder Selected", "Please select a folder first.")
            self.set_status("No folder selected.")
            return

        if not self.scan_results:
            messagebox.showinfo("No Scan Results", "Please scan the folder first.")
            self.set_status("No scan results available.")
            return

        self.set_status("Building move plan...")

        grouped_files = self.build_preview_plan()

        all_categories = self.get_all_category_names()

        lines = []
        lines.append("MOVE PLAN")
        lines.append("-" * 60)

        for category in all_categories:
            files = grouped_files.get(category, [])

            for file_info in files:
                source_path = file_info["source"]
                source_relative = source_path.relative_to(self.selected_folder)
                preview_target = file_info["preview_target"]
                relative_target = preview_target.relative_to(self.selected_folder)
                size_text = format_file_size(file_info.get("size", 0))

                detail_tags = []

                matched_rule = file_info.get("matched_rule")
                if matched_rule:
                    detail_tags.append(f"matched rule: {matched_rule}")

                if source_path.name != preview_target.name:
                    detail_tags.append("renamed safely")

                detail_text = f"  [{' | '.join(detail_tags)}]" if detail_tags else ""
                lines.append(f"{source_relative} ({size_text})  →  {relative_target}{detail_text}")

        self.update_preview("\n".join(lines))
        self.set_status("Move plan ready.")

    def open_visual_preview(self):
        if not self.selected_folder:
            messagebox.showwarning("No Folder Selected", "Please select a folder first.")
            self.set_status("No folder selected.")
            return

        if not self.scan_results:
            messagebox.showinfo("No Scan Results", "Please scan the folder first.")
            self.set_status("No scan results available.")
            return

        grouped_files = self.build_preview_plan()
        all_categories = self.get_all_category_names()

        preview_window = ctk.CTkToplevel(self)
        preview_window.title("FileNest Visual Folder Preview")
        preview_window.geometry("760x600")
        preview_window.minsize(650, 500)

        preview_window.grid_columnconfigure(0, weight=1)
        preview_window.grid_rowconfigure(1, weight=1)

        header_frame = ctk.CTkFrame(preview_window, corner_radius=14)
        header_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")

        title_label = ctk.CTkLabel(
            header_frame,
            text="Visual Folder Preview",
            font=ctk.CTkFont(size=24, weight="bold")
        )
        title_label.pack(anchor="w", padx=18, pady=(14, 2))

        info_label = ctk.CTkLabel(
            header_frame,
            text="Expand or collapse folders to see where files will be placed.",
            font=ctk.CTkFont(size=14),
            anchor="w"
        )
        info_label.pack(anchor="w", padx=18, pady=(0, 14))

        tree_frame = ctk.CTkFrame(preview_window, corner_radius=14)
        tree_frame.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        tree_frame.grid_columnconfigure(0, weight=1)
        tree_frame.grid_rowconfigure(0, weight=1)

        style = ttk.Style(preview_window)
        style.configure(
            "FileNest.Treeview",
            font=("Segoe UI", 12),
            rowheight=30
        )
        style.configure(
            "FileNest.Treeview.Heading",
            font=("Segoe UI", 13, "bold")
        )

        tree = ttk.Treeview(
            tree_frame,
            style="FileNest.Treeview"
        )
        tree.grid(row=0, column=0, padx=(12, 0), pady=12, sticky="nsew")

        tree.heading("#0", text="Planned Folder Structure", anchor="w")
        tree.column("#0", width=620, stretch=True)

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        scrollbar.grid(row=0, column=1, padx=(0, 12), pady=12, sticky="ns")
        tree.configure(yscrollcommand=scrollbar.set)

        folder_name = self.selected_folder.name or str(self.selected_folder)
        root_node = tree.insert("", "end", text=f"{folder_name}/", open=True)

        for category in all_categories:
            files = grouped_files.get(category, [])

            if not files:
                continue

            category_folder = self.selected_folder / category
            folder_status = "existing folder" if category_folder.exists() else "new folder"

            category_node = tree.insert(
                root_node,
                "end",
                text=f"{category}/ [{folder_status}]",
                open=True
            )

            for file_info in files:
                source_name = file_info["source"].name
                target_name = file_info["preview_target"].name
                size_text = format_file_size(file_info.get("size", 0))

                detail_tags = []

                matched_rule = file_info.get("matched_rule")
                if matched_rule:
                    detail_tags.append(f"matched rule: {matched_rule}")

                if source_name != target_name:
                    detail_tags.append(f"renamed safely from {source_name}")

                detail_text = f"  [{' | '.join(detail_tags)}]" if detail_tags else ""
                file_text = f"{target_name} ({size_text}){detail_text}"

                tree.insert(category_node, "end", text=file_text)

        close_button = ctk.CTkButton(
            preview_window,
            text="Close Preview",
            command=preview_window.destroy
        )
        close_button.grid(row=2, column=0, padx=20, pady=(5, 20), sticky="e")

        self.bring_toplevel_to_front(preview_window)

        self.set_status("Visual preview opened.")

    def open_selected_folder(self):
        if not self.selected_folder:
            messagebox.showwarning(
                "No Folder Selected",
                "Please select a folder first."
            )
            self.set_status("No folder selected.")
            return

        if not self.selected_folder.exists():
            messagebox.showerror(
                "Folder Not Found",
                "The selected folder no longer exists."
            )
            self.set_status("Selected folder was not found.")
            return

        try:
            os.startfile(str(self.selected_folder))
            self.set_status("Opened selected folder in File Explorer.")

        except Exception as e:
            messagebox.showerror(
                "Open Folder Error",
                f"FileNest could not open the selected folder:\n{e}"
            )
            self.set_status("Could not open selected folder.")

    def collect_source_folders_for_cleanup(self, source_path: Path, cleanup_folders: set[Path]):
        if not self.selected_folder:
            return

        current_folder = source_path.parent

        while current_folder != self.selected_folder:
            try:
                current_folder.relative_to(self.selected_folder)
            except ValueError:
                break

            cleanup_folders.add(current_folder)
            current_folder = current_folder.parent

    def remove_empty_source_folders(self, cleanup_folders: set[Path]) -> list[str]:
        """
        Deletes empty source folders more deeply.

        It removes:
        - empty folders that directly contained moved files
        - empty folders inside those source folders
        - parent folders that become empty after inner folders are removed

        It never deletes the selected main folder.
        It only works inside folders FileNest touched.
        """
        removed_folders = []
        removed_set = set()

        folders_to_check = set()

        for folder_path in cleanup_folders:
            if not self.selected_folder:
                continue

            if folder_path == self.selected_folder:
                continue

            try:
                folder_path.relative_to(self.selected_folder)
            except ValueError:
                continue

            if not folder_path.exists() or not folder_path.is_dir():
                continue

            # Add all subfolders inside this touched folder.
            try:
                for child in folder_path.rglob("*"):
                    if child.is_dir():
                        folders_to_check.add(child)
            except OSError:
                pass

            # Add the touched folder itself.
            folders_to_check.add(folder_path)

        sorted_folders = sorted(
            folders_to_check,
            key=lambda folder: len(folder.parts),
            reverse=True
        )

        for folder_path in sorted_folders:
            if folder_path == self.selected_folder:
                continue

            try:
                folder_path.relative_to(self.selected_folder)
            except ValueError:
                continue

            try:
                if folder_path.exists() and folder_path.is_dir():
                    folder_path.rmdir()

                    folder_text = str(folder_path)
                    if folder_text not in removed_set:
                        removed_folders.append(folder_text)
                        removed_set.add(folder_text)

            except OSError:
                # Folder still contains something, so keep it safely.
                pass

        return removed_folders
    
    def move_extra_duplicates_to_review(self, duplicate_groups, results_window=None):
        if not self.selected_folder:
            messagebox.showwarning("No Folder Selected", "Please select a folder first.")
            self.set_status("No folder selected.")
            return

        if not duplicate_groups:
            messagebox.showinfo("No Duplicates", "No duplicate groups are available to move.")
            self.set_status("No duplicate groups available.")
            return

        total_extra_files = sum(max(len(group["files"]) - 1, 0) for group in duplicate_groups)

        if total_extra_files == 0:
            messagebox.showinfo("Nothing to Move", "There are no extra duplicate copies to move.")
            self.set_status("No extra duplicate copies to move.")
            return

        confirm = messagebox.askyesno(
            "Move Extra Duplicates",
            f"FileNest will keep one file from each duplicate group and move the extra copies to:\n\n"
            f"{REVIEW_FOLDER_NAME}\n\n"
            f"Extra duplicate files to move: {total_extra_files}\n\n"
            "Nothing will be deleted. You can undo this action.\n\n"
            "Do you want to continue?"
        )

        if not confirm:
            self.set_status("Move duplicates cancelled.")
            return

        self.set_status("Moving extra duplicates to review folder...")

        review_folder = self.selected_folder / REVIEW_FOLDER_NAME

        action_log = {
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "selected_folder": str(self.selected_folder),
            "action_type": "move_duplicates_to_review",
            "review_folder": str(review_folder),
            "created_folders": [],
            "removed_empty_source_folders": [],
            "moves": []
        }

        moved_count = 0
        skipped_count = 0

        try:
            review_folder_was_missing = not review_folder.exists()
            review_folder.mkdir(exist_ok=True)

            if review_folder_was_missing:
                action_log["created_folders"].append(str(review_folder))

            for group_index, group in enumerate(duplicate_groups, start=1):
                files = sorted(group["files"], key=lambda path: str(path).lower())

                if len(files) < 2:
                    continue

                kept_file = files[0]
                extra_files = files[1:]

                group_folder = review_folder / f"Group_{group_index:03d}"
                group_folder_was_missing = not group_folder.exists()
                group_folder.mkdir(exist_ok=True)

                if group_folder_was_missing:
                    action_log["created_folders"].append(str(group_folder))

                for source_path in extra_files:
                    if not source_path.exists():
                        skipped_count += 1
                        continue

                    target_path = group_folder / source_path.name
                    safe_target_path = self.get_safe_target_path(target_path)

                    shutil.move(str(source_path), str(safe_target_path))

                    action_log["moves"].append({
                        "from": str(source_path),
                        "to": str(safe_target_path),
                        "kept_file": str(kept_file)
                    })

                    moved_count += 1

            if moved_count == 0:
                messagebox.showinfo(
                    "Nothing Moved",
                    f"No duplicate files were moved.\nSkipped files: {skipped_count}"
                )
                self.set_status("No duplicate files moved.")
                return

            self.add_action_to_history(action_log)

            if results_window is not None:
                try:
                    results_window.destroy()
                except Exception:
                    pass

            self.scan_files(show_recursive_warning=False)

            messagebox.showinfo(
                "Duplicates Moved",
                f"Moved extra duplicate files: {moved_count}\n"
                f"Skipped files: {skipped_count}\n\n"
                f"Review folder:\n{review_folder}\n\n"
                "Undo history saved."
            )

            self.set_status(f"Moved {moved_count} extra duplicate files to review folder.")

        except PermissionError:
            messagebox.showerror(
                "Permission Error",
                "FileNest does not have permission to move one or more duplicate files."
            )
            self.set_status("Permission error while moving duplicates.")

        except Exception as e:
            messagebox.showerror(
                "Move Duplicates Error",
                f"Something went wrong while moving duplicates:\n{e}"
            )
            self.set_status("Error while moving duplicate files.")

    def iter_duplicate_scan_files(self):
        """
        Generates files for duplicate scanning.

        Uses the current Scan Type:
        - Loose files only: scans direct files only
        - Include subfolders: scans all files inside subfolders too

        It does NOT skip FileNest category folders, because duplicate finder
        should be able to check already-organized files too.
        """
        if not self.selected_folder:
            return

        scan_type = self.scan_type_var.get()
        skip_hidden_system = self.skip_hidden_system_var.get()

        if scan_type == "Loose files only":
            for item in self.selected_folder.iterdir():
                if not item.is_file():
                    continue

                if skip_hidden_system and self.is_hidden_or_system_path(item):
                    continue

                yield item

            return

        for root, dirnames, filenames in os.walk(self.selected_folder):
            root_path = Path(root)

            kept_dirnames = []

            for dirname in dirnames:
                folder_path = root_path / dirname

                if skip_hidden_system and self.is_hidden_or_system_path(folder_path):
                    continue

                kept_dirnames.append(dirname)

            dirnames[:] = kept_dirnames

            for filename in filenames:
                file_path = root_path / filename

                if skip_hidden_system and self.is_hidden_or_system_path(file_path):
                    continue

                yield file_path


    def calculate_file_hash(self, file_path: Path) -> str | None:
        """
        Calculates SHA-256 hash for exact duplicate detection.
        Returns None if the file cannot be read.
        """
        sha256_hash = hashlib.sha256()

        try:
            with open(file_path, "rb") as file:
                for chunk in iter(lambda: file.read(1024 * 1024), b""):
                    sha256_hash.update(chunk)

            return sha256_hash.hexdigest()

        except OSError:
            return None


    def find_duplicates(self):
        if not self.selected_folder:
            messagebox.showwarning("No Folder Selected", "Please select a folder first.")
            self.set_status("No folder selected.")
            return

        scan_type = self.scan_type_var.get()
        skip_hidden_system = self.skip_hidden_system_var.get()
        hidden_status = "On" if skip_hidden_system else "Off"

        if scan_type == "Include subfolders":
            confirm = messagebox.askyesno(
                "Duplicate Scan",
                "Duplicate Finder uses the current Scan Type setting.\n\n"
                f"Current Scan Type: {scan_type}\n"
                f"Skip hidden/system files: {hidden_status}\n\n"
                "This will check files inside subfolders too.\n"
                "This can take longer for large folders.\n\n"
                "Do you want to continue?"
            )

            if not confirm:
                self.set_status("Duplicate scan cancelled.")
                return

        self.set_status(f"Scanning for duplicate files using scan type: {scan_type}...")

        size_groups = {}
        scanned_count = 0
        skipped_count = 0

        try:
            for file_path in self.iter_duplicate_scan_files():
                try:
                    file_size = file_path.stat().st_size
                except OSError:
                    skipped_count += 1
                    continue

                size_groups.setdefault(file_size, []).append(file_path)
                scanned_count += 1

        except PermissionError:
            messagebox.showerror(
                "Permission Error",
                "FileNest does not have permission to scan this folder for duplicates."
            )
            self.set_status("Permission error while scanning duplicates.")
            return

        duplicate_groups = []

        for file_size, files in size_groups.items():
            if len(files) < 2:
                continue

            hash_groups = {}

            for file_path in files:
                file_hash = self.calculate_file_hash(file_path)

                if not file_hash:
                    skipped_count += 1
                    continue

                hash_groups.setdefault(file_hash, []).append(file_path)

            for file_hash, matching_files in hash_groups.items():
                if len(matching_files) > 1:
                    duplicate_groups.append({
                        "size": file_size,
                        "hash": file_hash,
                        "files": matching_files
                    })

        if not duplicate_groups:
            messagebox.showinfo(
                "No Duplicates Found",
                f"No exact duplicate files were found.\n\n"
                f"Scan Type: {scan_type}\n"
                f"Files scanned: {scanned_count}\n"
                f"Skipped files: {skipped_count}\n\n"
                "Tip: Use 'Include subfolders' if you want Duplicate Finder to check files inside folders too."
            )
            self.set_status(
                f"Duplicate scan complete. No duplicates found. Scan type: {scan_type}. Files scanned: {scanned_count}."
            )
            return

        self.open_duplicate_results_window(
            duplicate_groups,
            scanned_count,
            skipped_count,
            scan_type,
            hidden_status
        )

        total_duplicate_files = sum(len(group["files"]) for group in duplicate_groups)

        self.set_status(
            f"Duplicate scan complete. Found {len(duplicate_groups)} groups, "
            f"{total_duplicate_files} duplicate files. Scan type: {scan_type}."
        )


    def open_duplicate_results_window(
        self,
        duplicate_groups,
        scanned_count: int,
        skipped_count: int,
        scan_type: str,
        hidden_status: str
    ):
        results_window = ctk.CTkToplevel(self)
        results_window.title("FileNest Duplicate Finder")
        results_window.geometry("880x650")
        results_window.minsize(740, 520)

        results_window.grid_columnconfigure(0, weight=1)
        results_window.grid_rowconfigure(1, weight=1)

        header_frame = ctk.CTkFrame(results_window, corner_radius=14)
        header_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")

        title_label = ctk.CTkLabel(
            header_frame,
            text="Duplicate Finder Results",
            font=ctk.CTkFont(size=24, weight="bold")
        )
        title_label.pack(anchor="w", padx=18, pady=(14, 2))

        total_duplicate_files = sum(len(group["files"]) for group in duplicate_groups)

        info_label = ctk.CTkLabel(
            header_frame,
            text=(
                f"Files scanned: {scanned_count}   |   "
                f"Duplicate groups: {len(duplicate_groups)}   |   "
                f"Duplicate files: {total_duplicate_files}   |   "
                f"Skipped: {skipped_count}"
            ),
            font=ctk.CTkFont(size=14),
            anchor="w"
        )
        info_label.pack(anchor="w", padx=18, pady=(0, 4))

        scan_note_label = ctk.CTkLabel(
            header_frame,
            text=(
                f"Scan Type used: {scan_type}   |   "
                f"Skip hidden/system files: {hidden_status}"
            ),
            font=ctk.CTkFont(size=14),
            anchor="w"
        )
        scan_note_label.pack(anchor="w", padx=18, pady=(0, 4))

        tip_label = ctk.CTkLabel(
            header_frame,
            text="Note: Duplicate Finder uses the current Scan Type setting. Use 'Include subfolders' to check files inside folders too.",
            font=ctk.CTkFont(size=13),
            anchor="w"
        )
        tip_label.pack(anchor="w", padx=18, pady=(0, 14))

        tree_frame = ctk.CTkFrame(results_window, corner_radius=14)
        tree_frame.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        tree_frame.grid_columnconfigure(0, weight=1)
        tree_frame.grid_rowconfigure(0, weight=1)

        style = ttk.Style(results_window)
        style.configure(
            "FileNestDuplicate.Treeview",
            font=("Segoe UI", 11),
            rowheight=28
        )
        style.configure(
            "FileNestDuplicate.Treeview.Heading",
            font=("Segoe UI", 12, "bold")
        )

        tree = ttk.Treeview(
            tree_frame,
            columns=("size", "path"),
            style="FileNestDuplicate.Treeview"
        )

        tree.grid(row=0, column=0, padx=(12, 0), pady=12, sticky="nsew")

        tree.heading("#0", text="Duplicate Group / File", anchor="w")
        tree.heading("size", text="Size", anchor="w")
        tree.heading("path", text="Location", anchor="w")

        tree.column("#0", width=260, stretch=True)
        tree.column("size", width=110, stretch=False)
        tree.column("path", width=460, stretch=True)

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        scrollbar.grid(row=0, column=1, padx=(0, 12), pady=12, sticky="ns")
        tree.configure(yscrollcommand=scrollbar.set)

        for index, group in enumerate(duplicate_groups, start=1):
            size_text = format_file_size(group["size"])
            files = group["files"]

            group_node = tree.insert(
                "",
                "end",
                text=f"Group {index} — {len(files)} matching files",
                values=(size_text, ""),
                open=True
            )

            for file_path in files:
                try:
                    relative_path = file_path.relative_to(self.selected_folder)
                except ValueError:
                    relative_path = file_path

                tree.insert(
                    group_node,
                    "end",
                    text=file_path.name,
                    values=(size_text, str(relative_path))
                )

        note_label = ctk.CTkLabel(
            results_window,
            text="Safe mode: FileNest is showing duplicates. Use the review-folder option to move extras safely; nothing is deleted.",
            anchor="w"
        )
        note_label.grid(row=2, column=0, padx=24, pady=(0, 8), sticky="ew")

        button_frame = ctk.CTkFrame(results_window, fg_color="transparent")
        button_frame.grid(row=3, column=0, padx=20, pady=(5, 20), sticky="e")

        move_button = ctk.CTkButton(
            button_frame,
            text="Move Extras to Review Folder",
            command=lambda: self.move_extra_duplicates_to_review(duplicate_groups, results_window)
        )
        move_button.pack(side="left", padx=(0, 10))

        close_button = ctk.CTkButton(
            button_frame,
            text="Close",
            command=results_window.destroy
        )
        close_button.pack(side="left")

        results_window.transient(self)
        results_window.focus()
    
    def load_action_history(self) -> list[dict]:
        """
        Loads FileNest undo history.

        New system:
        - FileNest_action_history.json stores multiple actions.

        Old system compatibility:
        - If FileNest_last_action.json exists, it is treated as one history item.
        """
        if HISTORY_FILE.exists():
            try:
                with open(HISTORY_FILE, "r", encoding="utf-8") as history_file:
                    loaded_history = json.load(history_file)

                if isinstance(loaded_history, list):
                    return loaded_history

                if isinstance(loaded_history, dict):
                    return [loaded_history]

            except Exception:
                return []

        if LOG_FILE.exists():
            try:
                with open(LOG_FILE, "r", encoding="utf-8") as log_file:
                    legacy_log = json.load(log_file)

                if isinstance(legacy_log, dict):
                    return [legacy_log]

            except Exception:
                return []

        return []

    def save_action_history(self, history: list[dict]):
        """
        Saves undo history and keeps only the latest MAX_HISTORY_ACTIONS.
        """
        trimmed_history = history[-MAX_HISTORY_ACTIONS:]

        try:
            if trimmed_history:
                with open(HISTORY_FILE, "w", encoding="utf-8") as history_file:
                    json.dump(trimmed_history, history_file, indent=4)
            else:
                if HISTORY_FILE.exists():
                    HISTORY_FILE.unlink()

            # Remove old single-log file after history system is active.
            if LOG_FILE.exists():
                LOG_FILE.unlink()

        except Exception:
            self.set_status("Could not save undo history.")

    def add_action_to_history(self, action_log: dict):
        history = self.load_action_history()
        history.append(action_log)
        self.save_action_history(history)

    def get_last_action_from_history(self):
        history = self.load_action_history()

        if not history:
            return None

        return history[-1]

    def remove_last_action_from_history(self):
        history = self.load_action_history()

        if not history:
            return

        history.pop()
        self.save_action_history(history)

    def get_action_display_name(self, action_type: str) -> str:
        names = {
            "organize_files": "Organize Files",
            "move_duplicates_to_review": "Move Duplicates to Review Folder",
        }

        return names.get(action_type, "FileNest Action")

    def open_review_folder(self):
        if not self.selected_folder:
            messagebox.showwarning(
                "No Folder Selected",
                "Please select a folder first."
            )
            self.set_status("No folder selected.")
            return

        review_folder = self.selected_folder / REVIEW_FOLDER_NAME

        if not review_folder.exists():
            messagebox.showinfo(
                "Review Folder Not Found",
                "No FileNest duplicate review folder exists for the selected folder yet."
            )
            self.set_status("Review folder not found.")
            return

        try:
            os.startfile(str(review_folder))
            self.set_status("Opened duplicate review folder in File Explorer.")

        except Exception as e:
            messagebox.showerror(
                "Open Review Folder Error",
                f"FileNest could not open the review folder:\n{e}"
            )
            self.set_status("Could not open review folder.")

    def organize_files(self):
        if not self.selected_folder:
            messagebox.showwarning("No Folder Selected", "Please select a folder first.")
            self.set_status("No folder selected.")
            return

        if not self.scan_results:
            messagebox.showinfo("No Scan Results", "Please scan the folder first.")
            self.set_status("No scan results available.")
            return

        scan_type = self.scan_type_var.get()

        confirm = messagebox.askyesno(
            "Confirm Organization",
            f"FileNest will organize {len(self.scan_results)} files.\n\n"
            f"Scan type: {scan_type}\n\n"
            "Empty source folders that become empty will also be removed safely.\n\n"
            "Do you want to continue?"
        )

        if not confirm:
            self.set_status("Organization cancelled.")
            return

        self.set_status("Organizing files...")

        action_log = {
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "selected_folder": str(self.selected_folder),
            "action_type": "organize_files",
            "scan_type": scan_type,
            "created_folders": [],
            "removed_empty_source_folders": [],
            "moves": []
        }

        moved_count = 0
        skipped_count = 0
        cleanup_folders = set()

        try:
            for result in self.scan_results:
                source_path = result["file"]

                if not source_path.exists():
                    skipped_count += 1
                    continue

                self.collect_source_folders_for_cleanup(source_path, cleanup_folders)

                category = result["category"]
                target_folder = self.selected_folder / category

                folder_was_missing = not target_folder.exists()
                target_folder.mkdir(exist_ok=True)

                if folder_was_missing:
                    action_log["created_folders"].append(str(target_folder))

                target_path = target_folder / source_path.name
                safe_target_path = self.get_safe_target_path(target_path)

                shutil.move(str(source_path), str(safe_target_path))

                action_log["moves"].append({
                    "from": str(source_path),
                    "to": str(safe_target_path)
                })

                moved_count += 1

            removed_empty_folders = self.remove_empty_source_folders(cleanup_folders)
            action_log["removed_empty_source_folders"] = removed_empty_folders

            self.add_action_to_history(action_log)

            self.set_status(
                f"Organization complete. Moved {moved_count} files. "
                f"Removed {len(removed_empty_folders)} empty source folders."
            )

            messagebox.showinfo(
                "Organization Complete",
                f"Moved files: {moved_count}\n"
                f"Skipped files: {skipped_count}\n"
                f"Empty source folders removed: {len(removed_empty_folders)}\n\n"
                "Undo history saved."
            )

            self.scan_files(show_recursive_warning=False)

        except PermissionError:
            messagebox.showerror(
                "Permission Error",
                "FileNest does not have permission to move one or more files."
            )
            self.set_status("Permission error while organizing.")

        except Exception as e:
            messagebox.showerror(
                "Error",
                f"Something went wrong:\n{e}"
            )
            self.set_status("Error while organizing files.")
        
    def build_action_summary_text(self, action_log: dict) -> str:
        action_type = action_log.get("action_type", "unknown")
        action_name = self.get_action_display_name(action_type)

        moves = action_log.get("moves", [])
        created_folders = action_log.get("created_folders", [])
        removed_source_folders = action_log.get("removed_empty_source_folders", [])

        return (
            f"{action_name} | "
            f"Files moved: {len(moves)} | "
            f"Folders created: {len(created_folders)} | "
            f"Empty folders removed: {len(removed_source_folders)}"
        )

    def open_undo_history_viewer(self):
        history = self.load_action_history()

        if not history:
            messagebox.showinfo(
                "No Undo History",
                "No previous FileNest actions are available to view."
            )
            self.set_status("No undo history found.")
            return

        history_window = ctk.CTkToplevel(self)
        history_window.title("FileNest Undo History")
        history_window.geometry("900x600")
        history_window.minsize(760, 500)

        history_window.grid_columnconfigure(0, weight=1)
        history_window.grid_rowconfigure(1, weight=1)

        header_frame = ctk.CTkFrame(history_window, corner_radius=14)
        header_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")

        title_label = ctk.CTkLabel(
            header_frame,
            text="Undo History",
            font=ctk.CTkFont(size=24, weight="bold")
        )
        title_label.pack(anchor="w", padx=18, pady=(14, 2))

        info_label = ctk.CTkLabel(
            header_frame,
            text=(
                f"Saved undo actions: {len(history)}   |   "
                "Newest action is shown at the top."
            ),
            font=ctk.CTkFont(size=14),
            anchor="w"
        )
        info_label.pack(anchor="w", padx=18, pady=(0, 14))

        tree_frame = ctk.CTkFrame(history_window, corner_radius=14)
        tree_frame.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        tree_frame.grid_columnconfigure(0, weight=1)
        tree_frame.grid_rowconfigure(0, weight=1)

        style = ttk.Style(history_window)
        style.configure(
            "FileNestHistory.Treeview",
            font=("Segoe UI", 11),
            rowheight=30
        )
        style.configure(
            "FileNestHistory.Treeview.Heading",
            font=("Segoe UI", 12, "bold")
        )

        tree = ttk.Treeview(
            tree_frame,
            columns=("time", "action", "files", "folder"),
            style="FileNestHistory.Treeview"
        )
        tree.grid(row=0, column=0, padx=(12, 0), pady=12, sticky="nsew")

        tree.heading("#0", text="#", anchor="w")
        tree.heading("time", text="Time", anchor="w")
        tree.heading("action", text="Action", anchor="w")
        tree.heading("files", text="Files", anchor="w")
        tree.heading("folder", text="Selected Folder", anchor="w")

        tree.column("#0", width=45, stretch=False)
        tree.column("time", width=160, stretch=False)
        tree.column("action", width=230, stretch=False)
        tree.column("files", width=80, stretch=False)
        tree.column("folder", width=360, stretch=True)

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        scrollbar.grid(row=0, column=1, padx=(0, 12), pady=12, sticky="ns")
        tree.configure(yscrollcommand=scrollbar.set)

        reversed_history = list(reversed(history))

        for display_index, action_log in enumerate(reversed_history, start=1):
            action_type = action_log.get("action_type", "unknown")
            action_name = self.get_action_display_name(action_type)
            action_time = action_log.get("time", "Unknown time")
            selected_folder = action_log.get("selected_folder", "Unknown folder")
            moves = action_log.get("moves", [])

            tree.insert(
                "",
                "end",
                text=str(display_index),
                values=(
                    action_time,
                    action_name,
                    len(moves),
                    selected_folder
                )
            )

        details_box = ctk.CTkTextbox(history_window, height=95)
        details_box.grid(row=2, column=0, padx=20, pady=(0, 10), sticky="ew")
        details_box.insert(
            "1.0",
            "Select an action above to see details.\n\n"
            "Undo works like a stack: the newest action is undone first."
        )
        details_box.configure(state="disabled")

        def show_selected_action_details(event=None):
            selected_items = tree.selection()

            if not selected_items:
                return

            selected_item = selected_items[0]
            display_number_text = tree.item(selected_item, "text")

            try:
                display_number = int(display_number_text)
            except ValueError:
                return

            action_log = reversed_history[display_number - 1]
            summary_text = self.build_action_summary_text(action_log)

            selected_folder = action_log.get("selected_folder", "Unknown folder")
            action_time = action_log.get("time", "Unknown time")
            scan_type = action_log.get("scan_type", "N/A")

            detail_text = (
                f"{summary_text}\n"
                f"Time: {action_time}\n"
                f"Scan Type: {scan_type}\n"
                f"Folder: {selected_folder}"
            )

            details_box.configure(state="normal")
            details_box.delete("1.0", "end")
            details_box.insert("1.0", detail_text)
            details_box.configure(state="disabled")

        tree.bind("<<TreeviewSelect>>", show_selected_action_details)

        note_label = ctk.CTkLabel(
            history_window,
            text="Note: FileNest only undoes the latest action first. Older actions become undoable after newer actions are undone.",
            anchor="w"
        )
        note_label.grid(row=3, column=0, padx=24, pady=(0, 8), sticky="ew")

        button_frame = ctk.CTkFrame(history_window, fg_color="transparent")
        button_frame.grid(row=4, column=0, padx=20, pady=(5, 20), sticky="e")

        def close_history_window():
            try:
                history_window.grab_release()
            except Exception:
                pass

            history_window.destroy()

        def undo_latest_from_history_window():
            close_history_window()
            self.undo_last_action()

        undo_latest_button = ctk.CTkButton(
            button_frame,
            text="Undo Latest Action",
            command=undo_latest_from_history_window
        )
        undo_latest_button.pack(side="left", padx=(0, 10))

        close_button = ctk.CTkButton(
            button_frame,
            text="Close",
            command=close_history_window
        )
        close_button.pack(side="left")

        self.make_window_modal(history_window)
        self.set_status("Undo history opened.")

    def undo_last_action(self):
        action_log = self.get_last_action_from_history()

        if not action_log:
            messagebox.showinfo(
                "No Undo History",
                "No previous FileNest action was found to undo."
            )
            self.set_status("No undo history found.")
            return

        moves = action_log.get("moves", [])

        if not moves:
            remove_broken = messagebox.askyesno(
                "Broken Undo History",
                "The latest undo history item does not contain any moved files.\n\n"
                "Do you want FileNest to remove this broken undo history item?"
            )

            if remove_broken:
                self.remove_last_action_from_history()
                self.set_status("Broken undo history item removed.")
            else:
                self.set_status("Broken undo history item kept.")

            return

        action_type = action_log.get("action_type", "unknown")
        action_name = self.get_action_display_name(action_type)

        ready_to_restore = []
        missing_or_changed = []
        invalid_entries = []

        for move in moves:
            current_text = move.get("to")
            original_text = move.get("from")

            if not current_text or not original_text:
                invalid_entries.append(move)
                continue

            current_path = Path(current_text)
            original_path = Path(original_text)

            if current_path.exists() and current_path.is_file():
                ready_to_restore.append((current_path, original_path))
            else:
                missing_or_changed.append((current_path, original_path))

        ready_count = len(ready_to_restore)
        missing_count = len(missing_or_changed)
        invalid_count = len(invalid_entries)
        total_problem_count = missing_count + invalid_count

        if ready_count == 0:
            remove_broken = messagebox.askyesno(
                "Undo Cannot Restore Files",
                f"FileNest checked the latest action:\n\n"
                f"{action_name}\n\n"
                f"Files ready to restore: {ready_count}\n"
                f"Files missing or changed outside FileNest: {missing_count}\n"
                f"Invalid history entries: {invalid_count}\n\n"
                "None of the saved files are available at their expected locations.\n"
                "This usually means the folder was changed outside FileNest.\n\n"
                "Do you want to remove this broken undo history item?"
            )

            if remove_broken:
                self.remove_last_action_from_history()
                self.set_status("Broken undo history item removed.")
            else:
                self.set_status("Undo cancelled. Broken undo history item kept.")

            return

        if total_problem_count > 0:
            confirm = messagebox.askyesno(
                "Undo Safety Check",
                f"FileNest checked the latest action before undoing:\n\n"
                f"{action_name}\n\n"
                f"Files ready to restore: {ready_count}\n"
                f"Files missing or changed outside FileNest: {missing_count}\n"
                f"Invalid history entries: {invalid_count}\n\n"
                "FileNest can safely restore the available files and skip the missing/changed ones.\n\n"
                "After this undo, this action will be removed from undo history.\n\n"
                "Do you want to continue?"
            )
        else:
            confirm = messagebox.askyesno(
                "Confirm Undo",
                f"FileNest will undo the latest action:\n\n"
                f"{action_name}\n\n"
                f"Files to restore: {ready_count}\n\n"
                "Original folders will be recreated if needed.\n\n"
                "Do you want to continue?"
            )

        if not confirm:
            self.set_status("Undo cancelled.")
            return

        self.set_status(f"Undoing: {action_name}...")

        moved_back_count = 0
        skipped_missing_count = 0
        skipped_error_count = 0
        conflict_count = 0

        try:
            # Recreate empty source folders removed during organize.
            removed_source_folders = action_log.get("removed_empty_source_folders", [])

            for folder_text in sorted(
                removed_source_folders,
                key=lambda text: len(Path(text).parts)
            ):
                try:
                    Path(folder_text).mkdir(parents=True, exist_ok=True)
                except OSError:
                    pass

            # Move files back in reverse order.
            for move in reversed(moves):
                current_text = move.get("to")
                original_text = move.get("from")

                if not current_text or not original_text:
                    skipped_error_count += 1
                    continue

                current_path = Path(current_text)
                original_path = Path(original_text)

                if not current_path.exists() or not current_path.is_file():
                    skipped_missing_count += 1
                    continue

                try:
                    original_path.parent.mkdir(parents=True, exist_ok=True)

                    restore_path = original_path

                    if restore_path.exists():
                        restore_path = self.get_safe_target_path(original_path)
                        conflict_count += 1

                    shutil.move(str(current_path), str(restore_path))
                    moved_back_count += 1

                except PermissionError:
                    skipped_error_count += 1
                    continue

                except OSError:
                    skipped_error_count += 1
                    continue

                except Exception:
                    skipped_error_count += 1
                    continue

            # Remove folders FileNest created for that action, only if empty.
            created_folders = action_log.get("created_folders", [])
            removed_folder_count = 0

            for folder_text in sorted(
                set(created_folders),
                key=lambda text: len(Path(text).parts),
                reverse=True
            ):
                folder_path = Path(folder_text)

                try:
                    if folder_path.exists() and folder_path.is_dir():
                        folder_path.rmdir()
                        removed_folder_count += 1

                except OSError:
                    pass

            # If nothing was restored even though the pre-check looked okay,
            # ask before removing history.
            if moved_back_count == 0:
                remove_broken = messagebox.askyesno(
                    "Undo Could Not Restore Files",
                    f"FileNest could not restore any files for:\n\n"
                    f"{action_name}\n\n"
                    f"Missing/changed files skipped: {skipped_missing_count}\n"
                    f"Files skipped due to errors: {skipped_error_count}\n\n"
                    "Do you want to remove this undo history item?"
                )

                if remove_broken:
                    self.remove_last_action_from_history()
                    self.set_status("Broken undo history item removed.")
                else:
                    self.set_status("Undo could not restore files. History item kept.")

                return

            # Remove only the latest action from history after undo is done.
            self.remove_last_action_from_history()

            selected_folder_text = action_log.get("selected_folder")

            if selected_folder_text:
                restored_selected_folder = Path(selected_folder_text)

                if restored_selected_folder.exists():
                    self.selected_folder = restored_selected_folder
                    self.folder_label.configure(text=f"Selected Folder: {self.selected_folder}")
                    self.scan_files(show_recursive_warning=False)

            remaining_undo_actions = len(self.load_action_history())

            total_skipped = skipped_missing_count + skipped_error_count

            self.set_status(
                f"Undo complete. Restored {moved_back_count} files. "
                f"Skipped {total_skipped}. Remaining undo actions: {remaining_undo_actions}."
            )

            messagebox.showinfo(
                "Undo Complete",
                f"Undone action: {action_name}\n\n"
                f"Files restored: {moved_back_count}\n"
                f"Missing/changed files skipped: {skipped_missing_count}\n"
                f"Files skipped due to errors: {skipped_error_count}\n"
                f"Name conflicts handled safely: {conflict_count}\n"
                f"Empty FileNest-created folders removed: {removed_folder_count}\n\n"
                f"Remaining undo actions: {remaining_undo_actions}"
            )

        except Exception as e:
            messagebox.showerror(
                "Undo Error",
                f"Something unexpected went wrong while undoing:\n{e}\n\n"
                "The undo history item was kept so you can try again or remove it manually."
            )
            self.set_status("Unexpected error while undoing. History item kept.")

    def get_readme_text(self) -> str:
        return f"""FileNest
=======

Version: {APP_NAME}
Developer: Palugula Tharun Kumar

Overview
--------
FileNest is a local Windows file-organization utility. It helps organize loose files into category folders, preview the move plan before changing anything, find exact duplicate files, move duplicate extras into a review folder, and undo FileNest actions safely.

Main Features
-------------
- Scan loose files only or include subfolders.
- Skip hidden/system files for safer scanning.
- Preview the organization plan before moving files.
- Visual Folder Preview with expandable folders.
- Custom Rules Manager for user-defined folders and matching rules.
- Exact Duplicate Finder using file size + SHA-256 content hashing.
- Move extra duplicates to FileNest_Duplicates_Review without deleting them.
- Undo History stack for multiple FileNest actions.
- Undo Safety pre-check when files were changed outside FileNest.
- Export scan summary and move plan as a text report.

Important Safety Notes
----------------------
- FileNest does not delete user files during organization.
- Duplicate handling moves extra copies to a review folder instead of deleting them.
- Undo depends on FileNest action history. If files are manually deleted, renamed, or moved outside FileNest, Undo may skip those changed files safely.
- Always test new rules on a small sample folder before using them on important folders.

Files Saved in Your User Folder
-------------------------------
FileNest stores settings and history in your user folder:

- FileNest_settings.json
- FileNest_custom_rules.json
- FileNest_action_history.json
- FileNest_README.txt

Recommended First Test
----------------------
1. Create a small test folder.
2. Add a few sample files like .pdf, .png, .docx, .zip.
3. Open FileNest and select the test folder.
4. Click Scan Files.
5. Check the Move Plan and Visual Folder Preview.
6. Click Organize Files only after checking the preview.
7. Try Undo Last Action to confirm restoration.

Custom Rules Example
--------------------
Rule Name / Folder: College
Extensions: .pdf, .docx, .pptx
Filename Keywords: assignment, notes, lab

This can route files like lab_notes.pdf to the College folder before default PDF sorting.

Support / Troubleshooting
-------------------------
If Undo history becomes outdated because files were changed manually outside FileNest, use:

More / Tools -> Clear Undo History

This clears FileNest's saved undo history only. It does not delete your actual files.
"""

    def ensure_readme_file(self) -> bool:
        try:
            with open(README_FILE, "w", encoding="utf-8") as readme_file:
                readme_file.write(self.get_readme_text())
            return True
        except Exception as e:
            messagebox.showerror(
                "README Error",
                f"FileNest could not create the README file:\n{e}"
            )
            self.set_status("Could not create README file.")
            return False

    def open_path_in_file_explorer(self, path: Path, error_title: str):
        try:
            os.startfile(str(path))
        except Exception as e:
            messagebox.showerror(
                error_title,
                f"FileNest could not open this location:\n{path}\n\n{e}"
            )

    def show_about_window(self):
        messagebox.showinfo(
            "About FileNest",
            f"{APP_NAME}\n\n"
            "Developer: Palugula Tharun Kumar\n\n"
            "FileNest is a local Windows file organization utility with safe preview, "
            "custom rules, duplicate review, report export, and undo history.\n\n"
            f"Config folder:\n{Path.home()}"
        )
        self.set_status("About FileNest shown.")

    def open_config_folder(self):
        self.open_path_in_file_explorer(Path.home(), "Open Config Folder Error")
        self.set_status("Opened FileNest config folder.")

    def open_custom_rules_file(self):
        self.custom_rules = self.load_custom_rules()
        if not CUSTOM_RULES_FILE.exists():
            self.save_custom_rules()

        self.open_path_in_file_explorer(CUSTOM_RULES_FILE, "Open Custom Rules File Error")
        self.set_status("Opened custom rules file.")

    def open_settings_file(self):
        if not SETTINGS_FILE.exists():
            self.save_app_settings()

        self.open_path_in_file_explorer(SETTINGS_FILE, "Open Settings File Error")
        self.set_status("Opened settings file.")

    def open_undo_history_file(self):
        if not HISTORY_FILE.exists():
            messagebox.showinfo(
                "No Undo History File",
                "No FileNest_action_history.json file exists yet. It will be created after FileNest performs an undoable action."
            )
            self.set_status("No undo history file found.")
            return

        self.open_path_in_file_explorer(HISTORY_FILE, "Open Undo History File Error")
        self.set_status("Opened undo history file.")

    def open_readme_file(self):
        if self.ensure_readme_file():
            self.open_path_in_file_explorer(README_FILE, "Open README Error")
            self.set_status("Opened FileNest README.")

    def clear_undo_history(self):
        has_history = HISTORY_FILE.exists() or LOG_FILE.exists()

        if not has_history:
            messagebox.showinfo(
                "No Undo History",
                "There is no FileNest undo history to clear."
            )
            self.set_status("No undo history found.")
            return

        confirm = messagebox.askyesno(
            "Clear Undo History",
            "This will clear FileNest's saved undo history.\n\n"
            "It will NOT delete or move any actual files.\n\n"
            "After clearing history, previous FileNest actions cannot be undone from the app.\n\n"
            "Do you want to continue?"
        )

        if not confirm:
            self.set_status("Clear undo history cancelled.")
            return

        removed_count = 0

        for history_path in [HISTORY_FILE, LOG_FILE]:
            try:
                if history_path.exists():
                    history_path.unlink()
                    removed_count += 1
            except Exception:
                pass

        messagebox.showinfo(
            "Undo History Cleared",
            "FileNest undo history was cleared successfully.\n\n"
            "Your actual files were not changed."
        )
        self.set_status(f"Undo history cleared. Files removed: {removed_count}.")

    def open_tools_window(self):
        tools_window = ctk.CTkToplevel(self)
        tools_window.title("FileNest More / Tools")
        tools_window.geometry("640x560")
        tools_window.minsize(560, 480)

        tools_window.grid_columnconfigure(0, weight=1)
        tools_window.grid_rowconfigure(1, weight=1)

        header_frame = ctk.CTkFrame(tools_window, corner_radius=14)
        header_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")

        title_label = ctk.CTkLabel(
            header_frame,
            text="More / Tools",
            font=ctk.CTkFont(size=24, weight="bold")
        )
        title_label.pack(anchor="w", padx=18, pady=(14, 2))

        info_label = ctk.CTkLabel(
            header_frame,
            text="Release-readiness tools, config files, README, and safety options.",
            font=ctk.CTkFont(size=14),
            anchor="w"
        )
        info_label.pack(anchor="w", padx=18, pady=(0, 14))

        body_frame = ctk.CTkFrame(tools_window, corner_radius=14)
        body_frame.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")

        for column_index in range(2):
            body_frame.grid_columnconfigure(column_index, weight=1)

        tool_buttons = [
            ("About FileNest", self.show_about_window),
            ("Open Config Folder", self.open_config_folder),
            ("Open Custom Rules File", self.open_custom_rules_file),
            ("Open Settings File", self.open_settings_file),
            ("Open Undo History File", self.open_undo_history_file),
            ("Create / Open README", self.open_readme_file),
            ("Clear Undo History", self.clear_undo_history),
        ]

        for index, (button_text, button_command) in enumerate(tool_buttons):
            row_index = index // 2
            column_index = index % 2

            button = ctk.CTkButton(
                body_frame,
                text=button_text,
                command=button_command
            )
            button.grid(
                row=row_index,
                column=column_index,
                padx=12,
                pady=10,
                sticky="ew"
            )

        note_textbox = ctk.CTkTextbox(body_frame, height=120)
        note_textbox.grid(
            row=4,
            column=0,
            columnspan=2,
            padx=12,
            pady=(10, 12),
            sticky="ew"
        )
        note_textbox.insert(
            "1.0",
            "Tip: Use Clear Undo History if files were changed manually outside FileNest and old undo entries are no longer useful. "
            "This clears only FileNest history files, not your actual files."
        )
        note_textbox.configure(state="disabled")

        button_frame = ctk.CTkFrame(tools_window, fg_color="transparent")
        button_frame.grid(row=2, column=0, padx=20, pady=(5, 20), sticky="e")

        def close_tools_window():
            try:
                tools_window.grab_release()
            except Exception:
                pass
            tools_window.destroy()

        close_button = ctk.CTkButton(
            button_frame,
            text="Close",
            command=close_tools_window
        )
        close_button.pack(side="left")

        self.make_window_modal(tools_window)
        self.set_status("More / Tools opened.")

    def export_scan_report(self):
        if not self.selected_folder:
            messagebox.showwarning(
                "No Folder Selected",
                "Please select a folder first."
            )
            self.set_status("No folder selected.")
            return

        if not self.scan_results:
            messagebox.showinfo(
                "No Scan Results",
                "Please scan the folder before exporting a report."
            )
            self.set_status("No scan results available to export.")
            return

        try:
            self.preview_organization()
        except Exception:
            pass

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        filename_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        try:
            summary_text = self.summary_textbox.get("1.0", "end").strip()
            move_plan_text = self.preview_textbox.get("1.0", "end").strip()
        except Exception:
            summary_text = "Scan summary could not be read."
            move_plan_text = "Move plan could not be read."

        default_filename = f"FileNest_Report_{filename_timestamp}.txt"

        save_path = filedialog.asksaveasfilename(
            title="Export FileNest Report",
            initialdir=str(self.selected_folder),
            initialfile=default_filename,
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )

        if not save_path:
            self.set_status("Export cancelled.")
            return

        report_lines = [
            "FileNest Scan Report",
            "=" * 70,
            f"Generated: {timestamp}",
            f"Selected Folder: {self.selected_folder}",
            f"App Version: {APP_NAME}",
            "",
            "Scan Summary",
            "-" * 70,
            summary_text,
            "",
            "Move Plan",
            "-" * 70,
            move_plan_text,
            "",
            "Safety Note",
            "-" * 70,
            "This report is only a preview/export. Exporting does not move, delete, or modify files."
        ]

        try:
            with open(save_path, "w", encoding="utf-8") as report_file:
                report_file.write("\n".join(report_lines))

            messagebox.showinfo(
                "Report Exported",
                f"FileNest report exported successfully:\n\n{save_path}"
            )
            self.set_status("Scan report exported successfully.")

        except Exception as e:
            messagebox.showerror(
                "Export Error",
                f"FileNest could not export the report:\n{e}"
            )
            self.set_status("Could not export scan report.")

    def update_summary(self, text: str):
        self.summary_textbox.configure(state="normal")
        self.summary_textbox.delete("1.0", "end")
        self.summary_textbox.insert("1.0", text)
        self.summary_textbox.configure(state="disabled")

    def update_preview(self, text: str):
        self.preview_textbox.configure(state="normal")
        self.preview_textbox.delete("1.0", "end")
        self.preview_textbox.insert("1.0", text)
        self.preview_textbox.configure(state="disabled")


if __name__ == "__main__":
    app = FileNestApp()
    app.mainloop()
