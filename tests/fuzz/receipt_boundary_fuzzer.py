"""Coverage-guided synthetic receipt campaign; fail on unexpected exceptions."""

import json
import sys

import atheris

with atheris.instrument_imports():
    import receipt_boundary


def test_one_input(data):
    receipt_boundary.exercise(data)


def main():
    # This must execute in the packaged binary too: a missing schema must not
    # turn the campaign into a successful loop that rejects every input.
    print(json.dumps({"event": "packaged-harness-self-test",
                      **receipt_boundary.self_test()}, sort_keys=True), flush=True)
    atheris.Setup(sys.argv, test_one_input)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
