FileNest
=======

Version: FileNest v2.8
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
