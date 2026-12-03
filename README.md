# Synth Patch Knob Range Index

Compare synthetic synthesizer patches to declared knob ranges and summarize changed parameters across presets.

![Terminal capture of the synthetic sample](docs/demo.webp)

## Run

Use Python 3.11 or later. From the project directory, run the sample and its checks.

```sh
python app.py sample.json
python check.py
```

Add the `--json` option for structured output.

## Input and interpretation

Define the minimum, maximum, and default for each parameter. An optional positive step describes the legal values counted from the minimum. Knob values in a patch use the exact names in the parameter list. An omitted knob inherits its documented default. Unknown, out-of-range, and off-step settings are reported separately.

Valid changes are signed differences from defaults. The overall index uses valid effective values, including inherited defaults, to compare the minimum and maximum used in the patches. Its span percentage relates that spread to the full documented range. Use JSON numbers with up to eight decimal places.
