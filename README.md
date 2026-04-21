# Smart Folder Organiser

Smart Folder Organiser is a safe command-line app for cleaning up messy folders without blindly shuffling files around. It scans the current directory, detects file types from both extensions and file contents, groups related items together, plans a dry run first, and only applies changes after confirmation.

The project is designed for everyday folders such as downloads, client asset folders, screenshots, project drop folders, and mixed-content desktop directories. It aims to be useful without being destructive: files are never silently overwritten, duplicate names are handled safely, and recent runs can be undone.

## What It Does

- Scans a target folder and ignores directories while building a move plan.
- Categorizes files using extensions, MIME guesses, and lightweight content inspection.
- Renames `untitled` files by reading enough content to suggest a better name.
- Groups related files into shared folders before sorting into broad categories such as `Documents`, `Images`, or `Videos`.
- Detects exact duplicates by content hash and can group them into a separate `Duplicates` area.
- Supports a dry-run workflow so you can review all planned changes before anything moves.
- Saves the last run so it can be undone.
- Supports global installation and tracked-source updates from the terminal.

## Safety Rules

- Never deletes files.
- Never overwrites files silently.
- Adds suffixes like `(1)` when a target name already exists.
- Shows a plan before applying changes unless you explicitly auto-confirm.
- Keeps update and organize behavior local to your machine and does not require an online service.

## Install

You can install the app in two normal ways.

From a cloned copy of the repository:

```bash
bash install.sh
```

Or by downloading only `install.sh` and running it. The installer can bootstrap the rest of the app from GitHub on its own.

Example:

```bash
curl -fsSL https://raw.githubusercontent.com/iced007/Smart-Folder-Organiser/main/install.sh -o install.sh
bash install.sh
```

After installation, run the app from any folder with:

```bash
smart-organize
```

To refresh the installed app from GitHub from anywhere:

```bash
smart-organize --update
```

## Usage

Organize the folder you are currently inside:

```bash
smart-organize
```

Organize a specific folder:

```bash
smart-organize /path/to/folder
```

Undo the last organize run for that folder:

```bash
smart-organize --undo
```

Skip specific files or folders:

```bash
smart-organize --ignore node_modules --ignore "*.zip"
```

## Command Options

- `--group-similar yes|no|ask`: control whether similar files are grouped into folders.
- `--duplicate-mode ask|keep|group`: decide how exact duplicates are handled.
- `--ignore pattern`: skip matching files or folders. Can be passed multiple times.
- `--undo`: reverse the last organize run for the selected folder.
- `--update`: update the installed app from the tracked GitHub source.
- `--yes`: auto-confirm prompts.

## How Sorting Works

Sorting happens in layers:

1. The app identifies each file type from extension, signatures, MIME hints, and text previews.
2. It uses a lightweight local scoring system to detect files that belong together, such as notes, images, and videos from the same project or topic.
3. It groups related files into a shared folder.
4. Inside that folder, it sorts files into category subfolders like `Documents`, `Images`, `Videos`, `Code`, `Notes`, `Data`, or `Configs`.

This keeps related project assets together instead of scattering everything into top-level media buckets too early.

## Project Structure

```text
.
├── main.py
├── smart-organize
├── install.sh
├── organizer/
│   ├── history.py
│   ├── mover.py
│   ├── rules.py
│   ├── scanner.py
│   ├── updater.py
│   └── utils.py
├── tests/
└── docs/
```

## Development

Run the test suite:

```bash
python3 -m unittest discover -s tests -v
```

Run the app without installing it globally:

```bash
python3 main.py
```

## Notes Before Publishing

- Generated cache folders such as `__pycache__` should not be committed.
- The repository now includes a `.gitignore` for common Python cache files and local organizer state.
- No obvious hard-coded secrets were found in the project files during this cleanup pass.
- A previous README example contained a user-specific absolute path; that has been removed to avoid leaking personal machine details.
