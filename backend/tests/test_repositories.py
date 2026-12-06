import pytest

from kairo.exceptions import RepositoryError, RepositoryNotApprovedError
from kairo.repositories.manager import RepositoryManager, normalize_url


def test_three_approved_repositories(settings):
    repos = RepositoryManager(settings).list_approved()
    assert {r.repo_id for r in repos} == {"click", "zod", "jsoncpp"}
    assert [r.repo_id for r in repos if r.is_initial_target] == ["click"]


def test_resolve_url_normalizes(settings):
    m = RepositoryManager(settings)
    assert m.resolve_url("https://github.com/pallets/click.git/").repo_id == "click"


def test_unapproved_url_rejected(settings):
    with pytest.raises(RepositoryNotApprovedError):
        RepositoryManager(settings).resolve_url("https://github.com/evil/repo")


def test_unapproved_id_rejected(settings):
    with pytest.raises(RepositoryNotApprovedError):
        RepositoryManager(settings).get_approved("../etc")


def test_bad_commit_rejected_before_any_git_call(settings):
    with pytest.raises(RepositoryError):
        RepositoryManager(settings).clone("click", commit="--upload-pack=x")


def test_normalize_url():
    assert normalize_url("HTTPS://GitHub.com/A/B.git/") == "https://github.com/a/b"
