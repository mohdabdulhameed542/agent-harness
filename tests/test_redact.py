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
        "BEARER_TOKEN": " ".join(("Bearer", "opaque" + "-value")),
        "JWT": ".".join(("ey" + "JhbGci", "cGF5bG9hZA", "c2lnbmF0dXJl")),
        "CLOUD_ACCESS_KEY": "".join(("AK", "IA", "A" * 16)),
        "EMAIL": "@".join(("contact", "example.com")),
    }
    findings: Counter[str] = Counter()
    original = "\n".join(shapes.values())
    scrubbed = Redactor().text(original, findings)

    assert scrubbed == "\n".join(f"[{kind}]" for kind in shapes)
    assert findings == {kind: 1 for kind in shapes}
    assert Redactor().text(scrubbed, Counter()) == scrubbed
