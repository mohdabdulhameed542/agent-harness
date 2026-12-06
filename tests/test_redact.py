from collections import Counter

from agent_harness.redact import Redactor


def test_redactor_replaces_supported_shapes() -> None:
    shapes = {
        "PRIVATE_KEY": "\n".join(
            (
                "-----BEGIN " + "PRIVATE KEY-----",
                "placeholder",
                "-----END " + "PRIVATE KEY-----",
            )
        ),
        "CONNECTION_STRING": "".join(
            ("postgres://", "account", ":", "passphrase", "@", "example.com/data")
        ),
        "CONNECTION_PASSWORD": "".join(("Pwd=", "'", "pass phrase", "'")),
        "BEARER_TOKEN": " ".join(("Bearer", "opaque" + "-value-0123456789")),
        "JWT": ".".join(("ey" + "JhbGci", "cGF5bG9hZA", "c2lnbmF0dXJl")),
        "BASIC_AUTH": "Authorization: " + "Basic " + "dXNlcjpwYXNzd29yZA==",
        "API_KEY": "sk" + "-proj-" + "a1B2c3D4e5F6g7H8i9J0",
        "GITHUB_TOKEN": "ghp" + "_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8",
        "SLACK_TOKEN": "xoxb" + "-1234567890-abcdefghij",
        "CLOUD_ACCESS_KEY": "".join(("AK", "IA", "A" * 16)),
        "EMAIL": "@".join(("contact", "example.com")),
    }
    findings: Counter[str] = Counter()
    original = "\n".join(shapes.values())
    scrubbed = Redactor().text(original, findings)

    assert scrubbed == "\n".join(f"[{kind}]" for kind in shapes)
    assert findings == {kind: 1 for kind in shapes}
    assert Redactor().text(scrubbed, Counter()) == scrubbed


def test_redactor_leaves_ordinary_prose_alone() -> None:
    prose = "\n".join(
        (
            "the bearer of bad news",
            "Bearer shortval",
            "eyebrow.is.up and eyes.are.blue",
            "a basic understanding of authorization",
            "ghp_short and sk-short and xoxb-1",
        )
    )
    findings: Counter[str] = Counter()
    assert Redactor().text(prose, findings) == prose
    assert not findings


def test_jwt_requires_eyj_prefix_and_three_parts() -> None:
    token = ".".join(("eyJhbGciOiJIUzI1NiJ9", "eyJzdWIiOiIxIn0", "c2ln"))
    findings: Counter[str] = Counter()
    assert Redactor().text(f"jwt {token} end", findings) == "jwt [JWT] end"
    assert Redactor().text("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0", Counter()) == (
        "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0"
    )
