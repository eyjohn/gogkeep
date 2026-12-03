import json
import unittest
from unittest.mock import MagicMock, patch

import gkeepapi
from click.testing import CliRunner

from gogkeep.cli import main


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.runner = CliRunner()

    @patch("gogkeep.cli.get_keep")
    @patch("gogkeep.cli.list_notes")
    def test_list_command(self, mock_list_notes, mock_get_keep):
        # Mock note object
        mock_note = MagicMock()
        mock_note.id = "abc123"
        mock_note.title = "Test Note"
        mock_note.timestamps.updated.isoformat.return_value = "2024-01-01T00:00:00Z"
        mock_note.trashed = False

        mock_list_notes.return_value = [mock_note]

        result = self.runner.invoke(main, ["-a", "test@example.com", "list"])

        self.assertEqual(result.exit_code, 0)
        self.assertIn("NAME", result.output)
        self.assertIn("TITLE", result.output)
        self.assertIn("UPDATED", result.output)
        self.assertIn("notes/abc123", result.output)
        self.assertIn("Test Note", result.output)

    @patch("gogkeep.cli.get_keep")
    @patch("gogkeep.cli.get_note")
    def test_get_command(self, mock_get_note, mock_get_keep):
        # Mock note object
        mock_note = MagicMock()
        mock_note.id = "abc123"
        mock_note.title = "Test Note"
        mock_note.timestamps.created.isoformat.return_value = "2024-01-01T00:00:00Z"
        mock_note.timestamps.updated.isoformat.return_value = "2024-01-02T00:00:00Z"
        mock_note.text = "Hello World"
        mock_note.trashed = False
        mock_note.images = []
        mock_note.drawings = []
        mock_note.audio = []

        mock_get_note.return_value = mock_note

        result = self.runner.invoke(main, ["-a", "test@example.com", "get", "abc123"])

        self.assertEqual(result.exit_code, 0)
        self.assertIn("name\tnotes/abc123", result.output)
        self.assertIn("title\tTest Note", result.output)
        self.assertIn("Hello World", result.output)

    @patch("gogkeep.cli.get_keep")
    @patch("gogkeep.cli.create_note")
    def test_create_command(self, mock_create_note, mock_get_keep):
        # Mock note object
        mock_note = MagicMock()
        mock_note.id = "new123"
        mock_note.title = "New Note"
        mock_note.timestamps.created.isoformat.return_value = "2024-01-01T00:00:00Z"

        mock_create_note.return_value = mock_note

        result = self.runner.invoke(
            main, ["-a", "test@example.com", "create", "--title", "New Note", "--text", "content"]
        )

        self.assertEqual(result.exit_code, 0)
        self.assertIn("name\tnotes/new123", result.output)
        self.assertIn("title\tNew Note", result.output)
        self.assertIn("created\t2024-01-01T00:00:00Z", result.output)


class TestUpdate(unittest.TestCase):
    def invoke_update(self, keep, note_id, *args, dry_run=False):
        flags = ['-n'] if dry_run else []
        with patch('gogkeep.cli.get_keep', return_value=keep), patch.object(keep, 'sync') as sync:
            result = CliRunner().invoke(main, ['-a', 'test@example.com', '-j', *flags, 'update', note_id, *args])
        return result, sync

    def test_title_update_preserves_body(self):
        keep = gkeepapi.Keep()
        note = keep.createNote('Old title', 'Body')
        result, sync = self.invoke_update(keep, note.id, '--title', 'New title')
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(json.loads(result.output)['title'], 'New title')
        self.assertEqual(note.text, 'Body')
        sync.assert_called_once_with()

    def test_explicit_empty_body_clears_text(self):
        keep = gkeepapi.Keep()
        note = keep.createNote('Title', 'Body')
        result, _ = self.invoke_update(keep, note.id, '--text', '')
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual((note.title, note.text), ('Title', ''))

    def test_dry_run_does_not_change_note_or_sync(self):
        keep = gkeepapi.Keep()
        note = keep.createNote('Old title', 'Body')
        result, sync = self.invoke_update(keep, note.id, '--title', 'New title', dry_run=True)
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertTrue(json.loads(result.output)['dry_run'])
        self.assertEqual(note.title, 'Old title')
        sync.assert_not_called()

    def test_rejects_text_on_checklist_without_changing_title(self):
        keep = gkeepapi.Keep()
        note = keep.createList('Checklist', [('Item', True)])
        result, sync = self.invoke_update(keep, note.id, '--title', 'New title', '--text', 'Body')
        self.assertNotEqual(result.exit_code, 0)
        self.assertIn('checklist', result.output)
        self.assertEqual(note.title, 'Checklist')
        self.assertEqual([(i.text, i.checked) for i in note.items], [('Item', True)])
        sync.assert_not_called()

    def test_checklist_rename_preserves_items(self):
        keep = gkeepapi.Keep()
        note = keep.createList('Checklist', [('Item', True)])
        result, _ = self.invoke_update(keep, note.id, '--title', 'New title')
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(note.title, 'New title')
        self.assertEqual([(i.text, i.checked) for i in note.items], [('Item', True)])

    def test_requires_existing_note_and_at_least_one_field(self):
        keep = gkeepapi.Keep()
        for args, message in [((), 'provide --title or --text'), (('--title', 'X'), 'Note not found')]:
            with self.subTest(args=args):
                result, sync = self.invoke_update(keep, 'missing', *args)
                self.assertNotEqual(result.exit_code, 0)
                self.assertIn(message, result.output)
                sync.assert_not_called()


if __name__ == "__main__":
    unittest.main()
