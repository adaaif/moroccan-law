"""No malformed request answers 500 at any address of apps.notes (OP53 of the open-source audit): the shapes and the
walk over every route are `knock` and `malformed` in back/conftest.py."""


def test_no_malformed_request_answers_500(knock, malformed):
    assert knock('notes', malformed) == []
