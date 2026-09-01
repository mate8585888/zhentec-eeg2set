# Contributing to eeg2set

Thank you for helping improve eeg2set. Small, focused contributions are welcome.

## Before opening an issue

- Confirm that the input matches one of the layouts documented in the README.
- Include the command, Python version, MNE version, and complete error message.
- Describe the column count, sampling rate, and device/software version when known.
- Never upload identifiable participant data or clinical recordings. Reproduce the issue with synthetic or fully de-identified metadata.

## Development setup

```bash
python -m pip install -e ".[test]"
python -m pytest -q
```

Pull requests should address one behavior at a time and include a regression test for code changes. Do not add preprocessing, filtering, re-referencing, channel rejection, or device layouts without a documented source and explicit scope discussion.

## Scientific boundaries

Describe only behavior supported by code, tests, and documented file layouts. Do not present a descriptive conversion result as clinical validation or device-wide compatibility.
