#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import os
import subprocess
import tempfile
import xml.etree.ElementTree as ET

import pytest

import sympa_lists

REMOTE = "/tmp/create-team.xml"
SYMPA = ["exec", "-i", "sympa-app", "runuser", "-u", "sympa", "--", "sympa"]


class FakePodman:
    """Records each podman command. The copy and the removal of a file in the container are kept."""

    def __init__(self):
        self.commands = []
        self.remote = set()
        self.local_paths = []
        self.sent = {}
        self.answers = []
        self.exploding = []

    def answer(self, word, stdout="", stderr="", code=0):
        self.answers.append((word, code, stdout, stderr))

    def explode(self, word):
        self.exploding.append(word)

    def run(self, argv, input=None, capture_output=False, text=False):
        if argv[0] != "podman" or not (capture_output and text):
            pytest.fail(f"unexpected call: {argv}")
        args = argv[1:]
        self.commands.append(args)
        if args[0] == "cp":
            self.local_paths.append(args[1])
        for word in self.exploding:
            if word in args:
                raise OSError("podman is gone")
        for word, code, stdout, stderr in self.answers:
            if word in args:
                if code == 0:
                    self._effects(args)
                return subprocess.CompletedProcess(argv, code, stdout, stderr)
        if args[0] in ("cp", "exec") and set(args) & {"cp", "chmod", "rm", "create"}:
            self._effects(args)
            return subprocess.CompletedProcess(argv, 0, "", "")
        pytest.fail(f"podman command not faked by this test: {args}")

    def _effects(self, args):
        if args[0] == "cp":
            local, target = args[1], args[2]
            with open(local) as fp:
                self.sent[target.removeprefix("sympa-app:")] = fp.read()
            self.remote.add(target.removeprefix("sympa-app:"))
        elif args[:4] == ["exec", "sympa-app", "rm", "-f"]:
            self.remote.discard(args[4])


@pytest.fixture
def podman(monkeypatch, tmp_path):
    fake = FakePodman()
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    # Every temporary file of the library lands here, so a leftover is seen
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    monkeypatch.setattr(subprocess, "run", fake.run)
    fake.scratch = scratch
    return fake


def create(**changes):
    args = {"name": "team", "domain": "example.org", "subject": "Team", "list_type": "discussion_list",
            "owners": ["boss@example.org"], "description": "Chat of the team"}
    args.update(changes)
    return sympa_lists.create_list(**args)


def sent_xml(podman):
    return ET.fromstring(podman.sent[REMOTE])


def assert_no_file_left(podman):
    assert podman.local_paths
    assert not any(os.path.exists(path) for path in podman.local_paths)
    assert list(podman.scratch.iterdir()) == []
    assert podman.remote == set()


TEXTS = [
    "Tom & Jerry",
    "<b>bold</b>",
    'He said "hi"',
    "it's 5 > 3 < 9",
    "&amp; stays a text",
    "a ]]> b",
]


@pytest.mark.parametrize("text", TEXTS)
def test_create_xml_keeps_the_subject_and_the_description(podman, text):
    create(subject=text, description=text + " (d)")
    root = sent_xml(podman)
    assert root.findtext("subject") == text
    assert root.findtext("description") == text + " (d)"


def test_create_xml_keeps_the_owners_with_special_characters(podman):
    create(owners=["a&b@example.org", "o'brien@example.org"])
    emails = [owner.findtext("email") for owner in sent_xml(podman).findall("owner")]
    assert emails == ["a&b@example.org", "o'brien@example.org"]


def test_create_xml_holds_every_field(podman):
    create(list_type="news-letter", owners=["one@example.org", "two@example.org"])
    root = sent_xml(podman)
    assert root.tag == "list"
    assert root.findtext("listname") == "team"
    assert root.findtext("type") == "news-letter"
    assert root.findtext("subject") == "Team"
    assert root.findtext("description") == "Chat of the team"
    assert root.findtext("status") == "open"
    assert root.findtext("topic") == "other"
    assert [o.get("multiple") for o in root.findall("owner")] == ["1", "1"]


def test_create_xml_without_owner_has_no_owner_element(podman):
    create(owners=[])
    assert sent_xml(podman).findall("owner") == []


def test_create_xml_starts_with_the_declaration(podman):
    create()
    assert podman.sent[REMOTE].startswith('<?xml version="1.0" ?>\n<list>')


def test_create_runs_the_commands_in_order(podman):
    podman.answer("create", stdout="List created\n")
    assert create() == (True, "List created")
    assert [c[0] for c in podman.commands] == ["cp", "exec", "exec", "exec"]
    assert podman.commands[0][2] == f"sympa-app:{REMOTE}"
    assert podman.commands[1:] == [
        ["exec", "sympa-app", "chmod", "0644", REMOTE],
        SYMPA[:-1] + ["sympa", "create", f"--input-file={REMOTE}", "example.org"],
        ["exec", "sympa-app", "rm", "-f", REMOTE],
    ]


def test_create_returns_the_output_of_sympa(podman):
    podman.answer("create", stdout="done\n", stderr="warning\n")
    assert create() == (True, "done\nwarning")


def test_create_removes_both_files_after_a_success(podman):
    create()
    assert podman.sent[REMOTE]
    assert_no_file_left(podman)


def test_create_reports_a_failed_create_and_removes_both_files(podman):
    podman.answer("create", stderr="List already exists\n", code=1)
    assert create() == (False, "List already exists")
    assert_no_file_left(podman)


def test_create_reports_a_failed_copy_and_removes_both_files(podman):
    podman.answer("cp", stderr="no such container\n", code=125)
    assert create() == (False, "no such container")
    assert [c[0] for c in podman.commands] == ["cp", "exec"]
    assert podman.commands[1] == ["exec", "sympa-app", "rm", "-f", REMOTE]
    assert_no_file_left(podman)


def test_create_removes_both_files_when_the_sympa_command_breaks(podman):
    podman.explode("create")
    with pytest.raises(OSError):
        create()
    assert_no_file_left(podman)


def test_subjects_of_normal_lists(podman):
    podman.answer("sh", stdout=(
        "/var/lib/sympa/list_data/team/config:subject The team\n"
        "/var/lib/sympa/list_data/news/config:subject  Weekly news \n"))
    assert sympa_lists._list_subjects() == {"team": "The team", "news": "Weekly news"}
    assert podman.commands == [[
        "exec", "sympa-app", "sh", "-c", "grep -sH '^subject ' /var/lib/sympa/list_data/*/config"]]


def test_subjects_keep_a_colon_inside_the_subject(podman):
    podman.answer("sh", stdout="/var/lib/sympa/list_data/team/config:subject Re: plans: 2026\n")
    assert sympa_lists._list_subjects() == {"team": "Re: plans: 2026"}


def test_subjects_keep_the_word_subject_inside_the_subject(podman):
    podman.answer("sh", stdout="/var/lib/sympa/list_data/team/config:subject the subject :subject x\n")
    assert sympa_lists._list_subjects() == {"team": "the subject :subject x"}


def test_subjects_keep_the_first_line_of_a_list(podman):
    podman.answer("sh", stdout=(
        "/var/lib/sympa/list_data/team/config:subject First\n"
        "/var/lib/sympa/list_data/team/config:subject Second\n"))
    assert sympa_lists._list_subjects() == {"team": "First"}


def test_subjects_without_a_list(podman):
    # grep exits 1 and prints nothing when no config matches
    podman.answer("sh", code=1)
    assert sympa_lists._list_subjects() == {}


def test_get_lists_gives_subject_status_and_subscribers(podman):
    podman.answer("psql", stdout="news\tclosed\t0\nteam\topen\t12\n")
    podman.answer("sh", stdout=(
        "/var/lib/sympa/list_data/team/config:subject The team\n"
        "/var/lib/sympa/list_data/news/config:subject News\n"))
    assert sympa_lists.get_lists("example.org") == [
        {"name": "news", "subject": "News", "status": "closed", "subscribers": 0},
        {"name": "team", "subject": "The team", "status": "open", "subscribers": 12},
    ]
    assert podman.commands[0][:9] == ["exec", "postgresql-app", "psql", "-U", "sympa", "-d", "sympa", "-At", "-F"]
    assert "WHERE l.robot_list = 'example.org'" in podman.commands[0][-1]
    assert len(podman.commands) == 2


def test_get_lists_gives_an_empty_subject_to_a_list_without_one(podman):
    podman.answer("psql", stdout="team\topen\t3\nnews\topen\t1\n")
    podman.answer("sh", stdout="/var/lib/sympa/list_data/news/config:subject News\n")
    lists = sympa_lists.get_lists("example.org")
    assert [(item["name"], item["subject"]) for item in lists] == [("team", ""), ("news", "News")]


def test_get_lists_counts_an_empty_total_as_zero(podman):
    podman.answer("psql", stdout="team\topen\t\n")
    podman.answer("sh")
    assert sympa_lists.get_lists("example.org")[0]["subscribers"] == 0


def test_get_lists_without_list_runs_no_second_command(podman):
    podman.answer("psql", stdout="")
    assert sympa_lists.get_lists("example.org") == []
    assert len(podman.commands) == 1


def test_get_lists_keeps_the_lists_when_the_subject_read_fails(podman):
    podman.answer("psql", stdout="team\topen\t3\n")
    podman.answer("sh", stderr="no container", code=125)
    assert sympa_lists.get_lists("example.org") == [
        {"name": "team", "subject": "", "status": "open", "subscribers": 3}]


def test_get_lists_raises_when_the_database_fails(podman):
    podman.answer("psql", stderr="connection refused\n", code=2)
    with pytest.raises(RuntimeError, match="connection refused"):
        sympa_lists.get_lists("example.org")
    assert len(podman.commands) == 1


def test_psql_raises_with_the_error_text(podman):
    podman.answer("psql", stderr="  ERROR: no table\n", code=1)
    with pytest.raises(RuntimeError) as exc:
        sympa_lists.psql("SELECT 1")
    assert str(exc.value) == "ERROR: no table"


def test_psql_splits_the_columns_and_skips_empty_lines(podman):
    podman.answer("psql", stdout="a\tb\n\nc\td\n")
    assert sympa_lists.psql("SELECT 1") == [["a", "b"], ["c", "d"]]


def test_count_lists_is_zero_when_the_volume_is_missing(podman):
    podman.answer("volume", stderr="no such volume", code=125)
    assert sympa_lists.count_lists() == 0
    assert podman.commands == [["volume", "inspect", "sympa-data", "--format", "{{.Mountpoint}}"]]


def test_count_lists_is_zero_without_the_list_folder(podman, tmp_path):
    podman.answer("volume", stdout=f"{tmp_path}\n")
    assert sympa_lists.count_lists() == 0


def test_count_lists_counts_the_folders_only(podman, tmp_path):
    (tmp_path / "list_data" / "team").mkdir(parents=True)
    (tmp_path / "list_data" / "news").mkdir()
    (tmp_path / "list_data" / "stray.txt").write_text("x")
    podman.answer("volume", stdout=f"{tmp_path}\n")
    assert sympa_lists.count_lists() == 2


def test_count_lists_is_zero_with_an_empty_list_folder(podman, tmp_path):
    (tmp_path / "list_data").mkdir()
    (tmp_path / "list_data" / "stray.txt").write_text("x")
    podman.answer("volume", stdout=f"{tmp_path}\n")
    assert sympa_lists.count_lists() == 0


def test_purge_list_closes_the_list_in_purge_mode(podman):
    podman.answer("close", stdout="purged\n")
    assert sympa_lists.purge_list("team", "example.org") == (True, "purged")
    assert podman.commands == [SYMPA + ["close", "--mode=purge", "team@example.org"]]


def test_purge_list_reports_a_failure(podman):
    podman.answer("close", stdout="out\n", stderr="unknown list\n", code=1)
    assert sympa_lists.purge_list("team", "example.org") == (False, "out\nunknown list")
