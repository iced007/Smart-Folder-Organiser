# Critical Engineering Details

## Duplicate Handling

If a file already exists, rename safely:

`photo.jpg` -> `photo (1).jpg`

## Safety Constraints

Never:

- Delete files
- Overwrite silently

## Path Handling

Use:

```python
from pathlib import Path
```

Do not use raw string paths.

## User Confirmation

Ask the user before creating category folders for similar files and moving files into those folders.

## Content-Aware Rename

If a file is named `untitled`, inspect the file safely and use its contents plus file type to generate a more meaningful filename.
