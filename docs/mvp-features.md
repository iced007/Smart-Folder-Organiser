# Core Features (MVP)

1. ~~Scan directory:~~
   ~~Ignore folders and list all files.~~
2. ~~Categorize by extension:~~

```json
{
  "Images": [".jpg", ".png", ".jpeg"],
  "Documents": [".pdf", ".docx"],
  "Code": [".py", ".js"],
  "Videos": [".mp4"]
}
```

3. ~~Move files into folders:~~
   ~~Create folders if they do not exist and move files safely.~~
4. ~~Dry-run mode:~~
   ~~Very important. Show what would happen without actually moving files until the user gives permission.~~
5. ~~Rename `untitled` files intelligently:~~
   ~~If a file is named `untitled`, read enough of the file to determine what kind of file it is, then rename it to something more descriptive based on its contents and file type.~~
6. ~~Ask before grouping similar files:~~
   ~~Before creating folders for similar files and moving them together, ask the user if they want those folders created.~~
7. ~~Add undo support for the last organize run:~~
   ~~Save a move log so the user can reverse the most recent set of renames and moves safely.~~
8. ~~Add duplicate detection by content hash:~~
   ~~Detect exact duplicate files before moving and ask the user whether to keep both or group duplicates separately.~~
9. ~~Add ignored paths and patterns:~~
   ~~Recommend the user to skip folders such as `.git`, `node_modules`, archives, or custom patterns from the CLI.~~
10. ~~Add a summary report:~~
   ~~Show how many files were renamed, grouped, skipped, or flagged as duplicates after each run. Use blue colors for renamed, green for grouped, white for skipped, and red for flagged duplicates.~~
