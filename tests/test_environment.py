"""环境门（G0）：缺依赖直接失败，不允许静默 skip。"""


def test_jsonschema_installed():
    import jsonschema

    assert jsonschema.__version__


def test_referencing_installed():
    import referencing

    assert hasattr(referencing, "Registry")


def test_draft_2020_12_metaschema_available():
    from jsonschema import Draft202012Validator

    assert Draft202012Validator.META_SCHEMA["$id"].endswith("2020-12/schema")
