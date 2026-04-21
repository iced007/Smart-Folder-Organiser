from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from organizer.history import load_last_run, save_last_run
from organizer.mover import execute_actions
from organizer.rules import DEFAULT_CATEGORIES, categorize_file, derive_related_key, infer_related_clusters, plan_actions
from organizer.scanner import scan_directory
from organizer.updater import github_archive_urls, github_raw_main_url, normalize_repo_url
from organizer.utils import CompletedAction


class OrganizerTests(unittest.TestCase):
    def test_scan_directory_ignores_directories_and_collects_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "nested").mkdir()
            (root / "nested" / "notes.txt").write_text("hello", encoding="utf-8")
            (root / "image.png").write_bytes(b"\x89PNG\r\n\x1a\nmore")

            scan_result = scan_directory(root)
            files = scan_result.files

            self.assertEqual(len(files), 2)
            self.assertEqual([file.path.name for file in files], ["image.png", "notes.txt"])

    def test_categorize_file_uses_extension_mapping(self) -> None:
        self.assertEqual(categorize_file(Path("script.py"), DEFAULT_CATEGORIES), "Code")
        self.assertEqual(categorize_file(Path("movie.mp4"), DEFAULT_CATEGORIES), "Videos")
        self.assertEqual(categorize_file(Path("unknown.bin"), DEFAULT_CATEGORIES), "Other")

    def test_categorize_file_uses_content_for_plain_text_notes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "logfile"
            path.write_text("Meeting notes\nAction items\nTodo", encoding="utf-8")

            self.assertEqual(categorize_file(path, DEFAULT_CATEGORIES), "Notes")

    def test_categorize_file_uses_content_for_data_files_without_extension(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "export"
            path.write_text("id,name\n1,Alice\n2,Bob", encoding="utf-8")

            self.assertEqual(categorize_file(path, DEFAULT_CATEGORIES), "Data")

    def test_derive_related_key_uses_filename_and_preview(self) -> None:
        key = derive_related_key(Path("Project Phoenix Notes.txt"), "Sprint summary")
        self.assertEqual(key, "project-phoenix")

    def test_updater_normalizes_github_repo_urls(self) -> None:
        self.assertEqual(
            normalize_repo_url("iced007/Smart-Folder-Organiser"),
            "https://github.com/iced007/Smart-Folder-Organiser",
        )
        self.assertEqual(
            normalize_repo_url("https://github.com/iced007/Smart-Folder-Organiser"),
            "https://github.com/iced007/Smart-Folder-Organiser",
        )

    def test_updater_builds_github_urls(self) -> None:
        archive_urls = github_archive_urls("iced007/Smart-Folder-Organiser", preferred_branch="main")
        self.assertEqual(
            archive_urls[0],
            ("main", "https://github.com/iced007/Smart-Folder-Organiser/archive/refs/heads/main.tar.gz"),
        )
        self.assertEqual(
            github_raw_main_url("iced007/Smart-Folder-Organiser", "main"),
            "https://raw.githubusercontent.com/iced007/Smart-Folder-Organiser/main/main.py",
        )

    def test_plan_actions_renames_untitled_files_from_content(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            untitled = root / "untitled.md"
            untitled.write_text("# Sprint Notes\nPlanning details", encoding="utf-8")

            files = scan_directory(root).files
            actions, _, _ = plan_actions(files, root, create_category_folders=False)

            self.assertEqual(len(actions), 1)
            self.assertEqual(actions[0].destination.name, "sprint-notes.md")

    def test_plan_actions_renames_case_variants_of_untitled_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            upper = root / "Untitled.TXT"
            numbered = root / "UNTITLED_2.md"
            upper.write_text("Meeting notes", encoding="utf-8")
            numbered.write_text("# Product Brief", encoding="utf-8")

            files = scan_directory(root).files
            actions, _, _ = plan_actions(files, root, create_category_folders=False)
            destinations = sorted(action.destination.name for action in actions)

            self.assertEqual(destinations, ["meeting-notes.txt", "product-brief.md"])

    def test_execute_actions_avoids_overwriting_existing_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "untitled.txt"
            source.write_text("hello", encoding="utf-8")
            target_dir = root / "Documents"
            target_dir.mkdir()
            (target_dir / "hello.txt").write_text("existing", encoding="utf-8")

            files = scan_directory(root).files
            actions, _, _ = plan_actions(files, root, create_category_folders=True)
            completed = execute_actions(actions)

            self.assertEqual(len(completed), 1)
            self.assertTrue((target_dir / "hello (1).txt").exists())
            self.assertFalse(source.exists())

    def test_scan_directory_supports_ignore_patterns(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "node_modules").mkdir()
            (root / "node_modules" / "package.json").write_text("{}", encoding="utf-8")
            (root / "keep.txt").write_text("keep", encoding="utf-8")

            scan_result = scan_directory(root, ignore_patterns=("node_modules",))

            self.assertEqual([file.path.name for file in scan_result.files], ["keep.txt"])
            self.assertEqual([path.name for path in scan_result.skipped_paths], ["package.json"])

    def test_plan_actions_can_group_duplicates_separately(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "a.txt").write_text("same", encoding="utf-8")
            (root / "b.txt").write_text("same", encoding="utf-8")

            files = scan_directory(root).files
            actions, duplicate_groups, summary = plan_actions(
                files,
                root,
                create_category_folders=False,
                duplicate_mode="group",
            )

            self.assertEqual(len(duplicate_groups), 1)
            self.assertEqual(summary.duplicates_flagged, 1)
            self.assertTrue(any(action.destination.parent.name == "Documents" for action in actions))
            self.assertTrue(
                any(action.destination.parts[-2] == "Documents" and action.destination.parts[-3] == "Duplicates" for action in actions)
            )

    def test_plan_actions_groups_related_files_before_category_sorting(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "project-phoenix-notes.txt").write_text("brief", encoding="utf-8")
            (root / "project-phoenix-shot.png").write_bytes(b"\x89PNG\r\n\x1a\nmore")

            files = scan_directory(root).files
            actions, _, _ = plan_actions(files, root, create_category_folders=True)
            destinations = {action.source.name: action.destination.relative_to(root).as_posix() for action in actions}

            self.assertEqual(destinations["project-phoenix-notes.txt"], "project-phoenix/Documents/project-phoenix-notes.txt")
            self.assertEqual(destinations["project-phoenix-shot.png"], "project-phoenix/Images/project-phoenix-shot.png")

    def test_basic_ai_clusters_related_files_with_shared_context(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "launch-plan.txt").write_text("Phoenix campaign overview", encoding="utf-8")
            (root / "phoenix-banner.png").write_bytes(b"\x89PNG\r\n\x1a\nmore")
            (root / "random-receipt.txt").write_text("groceries", encoding="utf-8")

            files = scan_directory(root).files
            clusters = [sorted(file.path.name for file in cluster) for cluster in infer_related_clusters(files) if len(cluster) > 1]

            self.assertIn(["launch-plan.txt", "phoenix-banner.png"], clusters)

    def test_basic_ai_names_cluster_from_shared_tokens(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "travel-brief.txt").write_text("Istanbul itinerary", encoding="utf-8")
            (root / "istanbul-map.jpg").write_bytes(b"\xff\xd8\xffdata")

            files = scan_directory(root).files
            actions, _, _ = plan_actions(files, root, create_category_folders=True)
            destinations = {action.source.name: action.destination.relative_to(root).as_posix() for action in actions}

            self.assertEqual(destinations["travel-brief.txt"], "istanbul/Documents/travel-brief.txt")
            self.assertEqual(destinations["istanbul-map.jpg"], "istanbul/Images/istanbul-map.jpg")

    def test_plan_actions_avoids_file_directory_name_collisions(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "logo").write_text("existing file", encoding="utf-8")
            (root / "logo-banner.txt").write_text("logo campaign", encoding="utf-8")
            (root / "logo-shot.png").write_bytes(b"\x89PNG\r\n\x1a\nmore")

            files = scan_directory(root).files
            actions, _, _ = plan_actions(files, root, create_category_folders=True)
            destinations = {action.source.name: action.destination.relative_to(root).as_posix() for action in actions}

            self.assertEqual(destinations["logo-banner.txt"], "logo-folder/Documents/logo-banner.txt")
            self.assertEqual(destinations["logo-shot.png"], "logo-folder/Images/logo-shot.png")

    def test_save_and_load_last_run_history(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            completed = [
                CompletedAction(
                    source=root / "a.txt",
                    destination=root / "Documents" / "a.txt",
                    category="Documents",
                    reasons=("move into Documents folder",),
                )
            ]

            save_last_run(root, completed)
            loaded = load_last_run(root)

            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].destination, root / "Documents" / "a.txt")


if __name__ == "__main__":
    unittest.main()
