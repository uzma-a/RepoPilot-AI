from app.retrieval.bm25 import tokenize


def test_identifiers_are_split_and_kept_whole():
    assert tokenize("validate_user") == ["validate_user", "validate", "user"]
    assert tokenize("validateUser") == ["validateuser", "validate", "user"]
    assert tokenize("parseHTTPResponse(x)")[:4] == ["parsehttpresponse", "parse", "http", "response"]
