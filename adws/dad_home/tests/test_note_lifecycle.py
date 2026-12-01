"""Lifecycle against the local store, with no service, model or real notes."""
import tempfile
import unittest
from pathlib import Path
from dad_home.operations import SaveNote
from dad_home.stores import FileNoteStore

class NotesLifecycle(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = FileNoteStore(Path(self.temp.name) / 'dad-notes')
        self.command = SaveNote(self.store)
    def run_note(self, **args):
        context = {'args': args}
        for step in self.command.steps(): step.act(context)
        return context['data']
    def test_lifecycle(self):
        first = self.run_note(title='Acceptance', text='own words')['note']
        nid = first['note_id']
        self.assertEqual(self.run_note(action='read', note_id=nid)['note'], first)
        updated = self.run_note(note_id=nid, expected_revision=first['revision'], text='new words')['note']
        renamed = self.run_note(note_id=nid, expected_revision=updated['revision'], title='Renamed')['note']
        self.assertEqual(renamed['text'], 'new words')
        self.run_note(action='trash', note_id=nid, expected_revision=renamed['revision'])
        self.assertEqual(self.run_note(action='list'), {'notes': []})
        self.assertEqual(self.run_note(action='restore', note_id=nid)['note'], renamed)
    def test_stale_write_and_delete(self):
        note = self.store.create('one', 'before')
        current = self.store.save(note.model_copy(update={'text': 'after'}), note.revision)
        with self.assertRaises(ValueError): self.run_note(note_id=note.note_id, text='stale', expected_revision=note.revision)
        with self.assertRaises(ValueError): self.run_note(action='trash', note_id=note.note_id, expected_revision=note.revision)
        self.assertEqual(self.store.read(note.note_id), current)
    def test_append_preserves_text_and_rejects_a_retried_revision(self):
        first = self.store.create('one', 'before')
        args = dict(action='append', note_id=first.note_id, text='\nafter')
        with self.assertRaises(ValueError):
            self.run_note(**args)
        appended = self.run_note(**args, expected_revision=first.revision)['note']
        self.assertEqual(appended['text'], 'before\nafter')
        with self.assertRaises(ValueError):
            self.run_note(**args, expected_revision=first.revision)
        self.assertEqual(self.store.read(first.note_id).model_dump(), appended)

    def test_append_checks_the_combined_note_length(self):
        first = self.store.create('one', 'a' * 500_000)
        with self.assertRaises(ValueError):
            self.run_note(action='append', note_id=first.note_id, text='b', expected_revision=first.revision)
        self.assertEqual(self.store.read(first.note_id), first)
    def test_reject_cross_store_paths_and_targets(self):
        for args in ({'note_id': '../owner-notes'}, {'title': 'x', 'machine': 'SQMC'}, {'action': 'trash', 'note_id': '20261129-120000-abcd'}):
            with self.assertRaises(ValueError): self.run_note(**args)
        self.assertEqual(self.store.list(), [])
    def test_independent_stores(self):
        owner = FileNoteStore(Path(self.temp.name) / 'owner-notes')
        note = owner.create('private', 'owner only')
        self.assertEqual(self.run_note(action='list'), {'notes': []})
        with self.assertRaises(FileNotFoundError): self.run_note(action='read', note_id=note.note_id)
        self.assertEqual(owner.read(note.note_id).text, 'owner only')
